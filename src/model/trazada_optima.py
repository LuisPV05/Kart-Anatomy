"""Trazada ideal dentro de la pista, a partir de la linea central.

El circuito de data/raw/circuito_<nombre>.csv es la LINEA CENTRAL. Un piloto no la sigue: entra
por fuera, roza el interior y sale por fuera, abriendo el radio de las curvas y acortando la vuelta.

Metodo: curvatura minima clasica (minimos cuadrados con limites):
    minimizar  sum |p[i+1] - 2 p[i] + p[i-1]|^2     con  p[i] = centro[i] + n[i] * u[i]
    sujeto a   |u[i]| <= ancho/2 - margen
Esa linea NO es la de minimo tiempo (en curvas largas prefiere un apice mas cerrado), asi que se
prueban mezclas  centro + alfa * (linea optima - centro)  y se elige la alfa que da la vuelta mas
rapida EN EL MODELO. alfa = 0 es la linea central: nunca sale peor que ella.

Escribe data/raw/circuito_<nombre>_linea.csv.
Uso: python src/model/trazada_optima.py --nombre campillos --ancho 10 [--margen 1.0] [--tipo kc_4t]
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import scipy.sparse as sp
from scipy.optimize import minimize

sys.path.append(str(Path(__file__).resolve().parent))
import trazado_osm as to   # noqa: E402
import fisica as fi        # noqa: E402

ALFAS = (0.0, 0.25, 0.5, 0.75, 1.0)


def normales(xy):
    """Normal izquierda unitaria en cada punto (tangente por diferencias centrales)."""
    x, y = to.suavizar(xy[:, 0], 2.0), to.suavizar(xy[:, 1], 2.0)
    dx, dy = (np.roll(x, -1) - np.roll(x, 1)) / 2, (np.roll(y, -1) - np.roll(y, 1)) / 2
    ln = np.hypot(dx, dy)
    return np.c_[-dy / ln, dx / ln]


def segunda_diferencia(n):
    D = sp.diags([1.0, -2.0, 1.0], [-1, 0, 1], shape=(n, n), format="lil")
    D[0, n - 1] = 1
    D[n - 1, 0] = 1
    return D.tocsr()


def desplazamientos(xy, semiancho):
    """u[i]: desplazamiento (m) de la linea optima respecto al centro, y las normales."""
    n = len(xy)
    N, D = normales(xy), segunda_diferencia(n)
    A = sp.vstack([D @ sp.diags(N[:, 0]), D @ sp.diags(N[:, 1])]).tocsr()
    b = -np.r_[D @ xy[:, 0], D @ xy[:, 1]]
    At = A.T.tocsr()

    def f(u):
        r = A @ u - b
        return 0.5 * r @ r, At @ r

    # L-BFGS-B: problema convexo con limites y matriz dispersa. bvls y trf se disparan con ~1500 puntos.
    u = minimize(f, np.zeros(n), jac=True, method="L-BFGS-B", bounds=[(-semiancho, semiancho)] * n,
                 options=dict(maxiter=5000, maxfun=10000, maxcor=30, ftol=1e-12, gtol=1e-9)).x
    return u, N


def a_circuito(xy, escala=1.0):
    """Remuestrea a 1 m exacto y calcula el radio de curva en cada punto (como trazado_osm.py).

    escala: pasa la geometria a metros OFICIALES. La linea central ya viene suavizada y su polilinea
    es algo mas corta que los metros que representa (p.ej. 1569 frente a 1588): si no se corrige,
    la linea sale artificialmente mas corta y rapida. Ademas no se vuelve a suavizar la posicion
    (la central ya lo esta), para que alfa = 0 reproduzca la linea central.
    """
    xy = xy * escala
    n = int(round(to.longitud(np.vstack([xy, xy[:1]]))))
    xy = to.remuestrear(xy, n)
    xy = xy * (n / to.longitud(np.vstack([xy, xy[:1]])))
    sigma = to.SIGMA_TRAZADO
    to.SIGMA_TRAZADO = 0.0
    try:
        kap, xy = to.curvatura(xy)
    finally:
        to.SIGMA_TRAZADO = sigma
    mask = np.abs(kap) > 1 / to.R_RECTA
    R = np.where(mask, np.clip(1 / np.maximum(np.abs(kap), 1e-9), to.R_MIN, None), np.nan)
    return xy, R, np.where(mask, np.sign(kap), 0).astype(int)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nombre", default="campillos")
    ap.add_argument("--ancho", type=float, default=10.0, help="ancho de la pista (m)")
    ap.add_argument("--margen", type=float, default=1.0, help="distancia a los bordes (m): medio kart + holgura")
    ap.add_argument("--tipo", default="kc_4t", help="tipo de kart con el que se elige la mezcla")
    a = ap.parse_args()

    centro = pd.read_csv(fi.RAW / f"circuito_{a.nombre}.csv")
    xy = centro[["x_m", "y_m"]].to_numpy()
    h = a.ancho / 2 - a.margen
    u, N = desplazamientos(xy, h)
    escala = len(xy) / to.longitud(np.vstack([xy, xy[:1]]))     # polilinea de la central -> metros oficiales

    tipos, efectos, fis, _ = fi.cargar_todo()
    prm = fi.parametros(a.tipo, {}, tipos, efectos, fis)
    print(f"Ancho {a.ancho:.1f} m, margen {a.margen:.1f} m -> desplazamiento maximo +-{h:.1f} m "
          f"(la linea optima usa hasta {np.abs(u).max():.1f} m, {(np.abs(u) > 0.98 * h).mean() * 100:.0f} % de la vuelta pegada al limite)")
    print(f"\n  {'alfa':>5} {'longitud':>9} {'radio min':>10} {'radio medio curva':>18} {'vuelta ' + a.tipo:>14}")
    cands = {}
    for al in ALFAS:
        xy2, R, sentido = a_circuito(xy + N * (al * u)[:, None], escala)
        t = fi.simular(prm, np.where(np.isnan(R), np.inf, R))["tiempo_s"]
        cands[al] = (t, xy2, R, sentido)
        print(f"  {al:>5.2f} {len(R):>7} m {np.nanmin(R):>8.1f} m {np.nanmean(R):>16.1f} m {t:>12.2f} s")
    al = min(cands, key=lambda k: cands[k][0])
    t, xy2, R, sentido = cands[al]
    print(f"\n  -> se elige alfa = {al:.2f} (la vuelta mas rapida en el modelo)")

    df = pd.DataFrame({"x_m": xy2[:, 0].round(1), "y_m": xy2[:, 1].round(1),
                       "radio_m": np.round(R, 1), "sentido": sentido})
    salida = fi.RAW / f"circuito_{a.nombre}_linea.csv"
    df.to_csv(salida, index=False)
    t0 = cands[0.0][0]
    print(f"  Guardado: {salida}")
    print(f"  Modelo {a.tipo}: linea central {t0:.2f} s -> trazada ideal {t:.2f} s ({t - t0:+.2f} s, {(t / t0 - 1) * 100:+.1f} %)")


if __name__ == "__main__":
    main()
