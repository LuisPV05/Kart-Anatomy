"""Modelo fisico de vuelta (cuasi-estacionario).

Convierte los efectos cualitativos de data/raw/efectos.csv en modificadores
fisicos, y simula una vuelta punto a punto (1 m de paso):
  1. velocidad maxima en curva  v = sqrt(mu * g * R)
  2. pasada hacia atras: la frenada limita la velocidad antes de cada curva
  3. pasada hacia delante: la aceleracion (motor, traccion, aire) limita la salida
  4. tiempo = suma de ds / v

SUPUESTOS (todos editables, ver COEF y las constantes de abajo):
  - un punto de efecto vale lo que dice COEF; hay que calibrarlo con datos reales
  - el equilibrio delante/detras penaliza: un kart descompensado no usa todo el agarre
  - la 'estabilidad' sube o baja el agarre aprovechable (frenada y curva); a calibrar
"""
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.append(str(Path(__file__).resolve().parent))
from efectos import cargar, METRICAS   # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
RAW = RAIZ / "data" / "raw"

G = 9.81            # m/s2
RHO = 1.2           # kg/m3, aire
CRR = 0.02          # resistencia a la rodadura
ETA = 0.85          # rendimiento de la transmision
REPARTO_TRAS = 0.58 # fraccion del peso sobre el eje trasero (traccion)
K_FRENO = 0.75      # frenada base: fraccion del agarre usada (solo freno trasero)
K_EQUILIBRIO = 0.10 # penalizacion por diferencia de agarre delante/detras

# cuanto vale 1 punto de efecto (fraccion). A CALIBRAR con datos reales.
COEF = {"vel_max": 0.04, "acel": 0.04, "agarre_del": 0.03,
        "agarre_tras": 0.03, "frenada": 0.06, "estabilidad": 0.02}
R_CURVA = 100.0     # por debajo de este radio (m) un punto cuenta como "curva"

# incertidumbre relativa de cada efecto segun su confianza (para Monte Carlo)
SIGMA = {"alta": 0.15, "media": 0.35, "baja": 0.60}


def cargar_todo():
    tipos, efectos = cargar()
    fis = pd.read_csv(RAW / "fisica_tipos.csv")
    circ = pd.read_csv(RAW / "circuito_ejemplo.csv")
    return tipos, efectos, fis, circ


def efectos_totales(efectos, config, rng=None):
    """Suma los efectos de la config. Con rng, cada efecto se perturba segun su confianza."""
    tot = dict.fromkeys(METRICAS, 0.0)
    for comp, opc in config.items():
        if not opc:
            continue
        fila = efectos[(efectos.componente == comp) & (efectos.opcion == opc)]
        if fila.empty:
            raise ValueError(f"No existe {comp}/{opc}")
        fila = fila.iloc[0]
        for m in METRICAS:
            v = float(fila[m])
            if rng is not None and v != 0:
                v *= 1 + SIGMA[fila["confianza"]] * rng.standard_normal()
            tot[m] += v
    return tot


def parametros(tipo_id, config, tipos, efectos, fis, rng=None):
    t = tipos[tipos.id == tipo_id].iloc[0]
    f = fis[fis.id == tipo_id].iloc[0]
    ef = efectos_totales(efectos, config, rng)
    return {
        "m": f.masa_kart_kg + f.piloto_kg + ef["masa_kg"],
        "P": t.potencia_cv * 735.5 * ETA,
        "vmax": f.vmax_kmh / 3.6 * (1 + COEF["vel_max"] * ef["vel_max"]),
        "Fmax": f.fuerza_max_N * (1 + COEF["acel"] * ef["acel"]),
        "mu_f": f.mu_base * (1 + COEF["agarre_del"] * ef["agarre_del"]),
        "mu_r": f.mu_base * (1 + COEF["agarre_tras"] * ef["agarre_tras"]),
        "kfreno": K_FRENO + COEF["frenada"] * ef["frenada"],
        "cda": f.cda_m2,
        "est": 1 + COEF["estabilidad"] * ef["estabilidad"],
    }


def discretizar(circ, ds=1.0):
    """Radio en cada punto de la vuelta (inf en recta).
    Acepta dos formatos: por tramos (tipo,longitud_m,radio_m,angulo_deg)
    o por puntos, uno por metro (x_m,y_m,radio_m,sentido)."""
    if "x_m" in circ.columns:
        return np.where(circ["radio_m"].notna(), circ["radio_m"], math.inf).astype(float)
    R = []
    for r in circ.itertuples():
        if r.tipo == "recta":
            R += [math.inf] * max(1, round(r.longitud_m / ds))
        else:
            n = max(1, round(r.radio_m * math.radians(r.angulo_deg) / ds))
            R += [float(r.radio_m)] * n
    return np.array(R)


def _circulo(v, R, mu):
    """Fraccion de agarre que queda para acelerar/frenar al ir girando."""
    if not math.isfinite(R):
        return 1.0
    f = min((v * v / R) / (mu * G), 1.0)
    return math.sqrt(1.0 - f * f)


def simular(p, R, ds=1.0):
    m = p["m"]
    mu = (0.5 * (p["mu_f"] + p["mu_r"]) - K_EQUILIBRIO * abs(p["mu_f"] - p["mu_r"])) * p["est"]
    n = len(R)
    f_roll = CRR * m * G
    drag = lambda v: 0.5 * RHO * p["cda"] * v * v

    vlim = np.minimum(p["vmax"], np.sqrt(mu * G * R))      # limite en curva
    vlim = np.where(np.isfinite(R), vlim, p["vmax"])

    for _ in range(2):                                     # frenada (hacia atras)
        for i in range(n - 1, -1, -1):
            j = (i + 1) % n
            v1 = vlim[j]
            a = (p["kfreno"] * mu * G * _circulo(v1, R[j], mu)
                 + (drag(v1) + f_roll) / m)
            vlim[i] = min(vlim[i], math.sqrt(v1 * v1 + 2 * a * ds))

    v = vlim.copy()
    for _ in range(2):                                     # aceleracion (hacia delante)
        for i in range(n):
            j = (i + 1) % n
            vi = v[i]
            f = min(p["Fmax"], p["P"] / max(vi, 1.0),
                    p["mu_r"] * m * G * REPARTO_TRAS) * _circulo(vi, R[i], mu)
            a = (f - drag(vi) - f_roll) / m
            v[j] = min(vlim[j], math.sqrt(max(vi * vi + 2 * a * ds, 0.0)))

    vn = np.roll(v, -1)
    dt = 2 * ds / (v + vn)
    t = float(np.sum(dt))
    return {"tiempo_s": t, "v": v, "dt": dt, "vmax_kmh": float(v.max() * 3.6),
            "vmedia_kmh": float(len(v) * ds / t * 3.6), "mu_eff": mu}


def sectores(base, act, R):
    """Donde se gana o se pierde tiempo: (segundos en rectas, segundos en curvas, dt por metro)."""
    dd = act["dt"] - base["dt"]
    curva = R < R_CURVA
    return float(dd[~curva].sum()), float(dd[curva].sum()), dd


def vuelta(tipo_id, config, datos=None, rng=None):
    tipos, efectos, fis, circ = datos or cargar_todo()
    p = parametros(tipo_id, config, tipos, efectos, fis, rng)
    return simular(p, discretizar(circ))


if __name__ == "__main__":
    datos = cargar_todo()
    R = discretizar(datos[3])
    print(f"Circuito: {len(R)} m, {np.isfinite(R).sum()} m en curva\n")
    print(f"{'tipo':<12}{'tiempo':>8}{'v.max':>9}{'v.media':>9}")
    for t in datos[0].itertuples():
        r = vuelta(t.id, {}, datos)
        print(f"{t.id:<12}{r['tiempo_s']:>7.2f}s{r['vmax_kmh']:>7.0f}km/h{r['vmedia_kmh']:>6.0f}km/h")
