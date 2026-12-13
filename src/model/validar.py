"""Compara el modelo con tiempos reales (data/raw/tiempos_reales.csv).

Con pocos datos NO se puede calibrar todo a la vez. Esta herramienta hace lo que si se puede:
  1. cuantifica el error del modelo (tiempo y velocidad media)
  2. dice cuanto habria que cambiar CADA parametro, por separado, para reproducir el tiempo real
  3. muestra la compatibilidad entre dos parametros (trazada y agarre): con un solo dato
     hay muchas combinaciones validas, y eso es lo que hay que decir, no elegir una a ojo

Uso: python src/model/validar.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.append(str(Path(__file__).resolve().parent))
import fisica as fi   # noqa: E402

# factor multiplicativo sobre cada parametro (f > 1 = mas)
AJUSTES = {
    "agarre (mu_base)":   lambda p, R, f: ({**p, "mu_f": p["mu_f"] * f, "mu_r": p["mu_r"] * f}, R),
    "trazada (radio)":    lambda p, R, f: (p, R * f),   # la trazada ideal abre las curvas
    "velocidad maxima":   lambda p, R, f: ({**p, "vmax": p["vmax"] * f}, R),
    "potencia":           lambda p, R, f: ({**p, "P": p["P"] * f}, R),
    "fuerza maxima":      lambda p, R, f: ({**p, "Fmax": p["Fmax"] * f}, R),
    "masa":               lambda p, R, f: ({**p, "m": p["m"] * f}, R),
}
# rango que consideraria razonable para cada factor (criterio mio: a discutir)
RAZONABLE = {"agarre (mu_base)": (0.85, 1.25), "trazada (radio)": (1.0, 1.5), "velocidad maxima": (0.9, 1.15),
             "potencia": (0.85, 1.15), "fuerza maxima": (0.8, 1.25), "masa": (0.9, 1.1)}


def tiempo(p, R):
    return fi.simular(p, R)["tiempo_s"]


def resolver(f_t, objetivo, lo=0.4, hi=3.0):
    """Factor f tal que f_t(f) = objetivo (biseccion). None si ningun f lo consigue."""
    tlo, thi = f_t(lo), f_t(hi)
    if not min(tlo, thi) <= objetivo <= max(tlo, thi):
        return None
    for _ in range(60):
        mid = (lo + hi) / 2
        tm = f_t(mid)
        if (tm - objetivo) * (tlo - objetivo) > 0:
            lo, tlo = mid, tm
        else:
            hi = mid
    return (lo + hi) / 2


def main():
    tipos, efectos, fis, _ = fi.cargar_todo()
    reales = pd.read_csv(fi.RAW / "tiempos_reales.csv")
    for r in reales.itertuples():
        R0 = fi.discretizar(pd.read_csv(fi.RAW / f"{r.circuito}.csv"))
        p0 = fi.parametros(r.tipo, {}, tipos, efectos, fis)
        res = fi.simular(p0, R0)
        t_mod, t_real = res["tiempo_s"], float(r.tiempo_s)
        media_real = len(R0) / t_real * 3.6
        linea = r.circuito.endswith("_linea")     # trazada ideal: el factor de trazada que falte ya es pequeño
        razon = {**RAZONABLE, "trazada (radio)": (0.9, 1.15)} if linea else RAZONABLE
        print(f"\n=== {r.tipo} en {r.circuito} ({r.fuente}) ===")
        print(f"  real   {t_real:7.3f} s   velocidad media {media_real:5.1f} km/h")
        print(f"  modelo {t_mod:7.3f} s   velocidad media {res['vmedia_kmh']:5.1f} km/h   (v.max {res['vmax_kmh']:.0f}, limite {p0['vmax']*3.6:.0f})")
        print(f"  error  {t_mod - t_real:+.2f} s  ({(t_mod / t_real - 1) * 100:+.1f} %)  ->  el modelo es {'LENTO' if t_mod > t_real else 'RAPIDO'}")

        print("\n  Cambio necesario EN CADA PARAMETRO (uno cada vez) para reproducir el tiempo real:")
        print(f"  {'parametro':<20}{'factor':>8}   {'valor actual':>14} -> {'necesario':<12} razonable?")
        for nombre, aj in AJUSTES.items():
            f = resolver(lambda x: tiempo(*aj(p0, R0, x)), t_real)
            actual = {"agarre (mu_base)": p0["mu_f"], "velocidad maxima": p0["vmax"] * 3.6, "potencia": p0["P"] / 735.5 / 0.85,
                      "fuerza maxima": p0["Fmax"], "masa": p0["m"], "trazada (radio)": 1.0}[nombre]
            if f is None:
                print(f"  {nombre:<20}{'--':>8}   ningun valor entre x0.4 y x3 lo consigue (no es el limite en este circuito)")
                continue
            lo, hi = razon[nombre]
            print(f"  {nombre:<20}{f:>7.2f}x   {actual:>14.2f} -> {actual * f:<12.2f} {'SI' if lo <= f <= hi else 'no (fuera de ' + str(lo) + '-' + str(hi) + ')'}")

        print("\n  Compatibilidad trazada / agarre (con un solo dato hay muchas combinaciones validas):")
        print(f"  {'trazada (radio)':<18}{'agarre necesario':>18}")
        aj_t, aj_m = AJUSTES["trazada (radio)"], AJUSTES["agarre (mu_base)"]
        for ft in ((0.9, 1.0, 1.1, 1.2) if linea else (1.0, 1.15, 1.3, 1.45, 1.6)):
            R1 = aj_t(p0, R0, ft)[1]
            fm = resolver(lambda x: tiempo(*aj_m(p0, R1, x)), t_real)
            txt = "--" if fm is None else f"x{fm:.2f}  (mu {p0['mu_f'] * fm:.2f})"
            print(f"  {'x' + format(ft, '.2f'):<18}{txt:>18}")
        print("\n  Para separar estos efectos hacen falta MAS datos: vueltas de otros karts, o una vuelta con velocidad medida.")


if __name__ == "__main__":
    main()
