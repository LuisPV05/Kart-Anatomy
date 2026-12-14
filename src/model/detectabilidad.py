"""Cuanto ruido hay de vuelta a vuelta y que efectos de pieza se podrian notar en pista.

El ruido sale de la propia tanda: desviacion tipica de las vueltas de cada piloto (sin la vuelta de
salida y sin incidentes: fuera lo que se aleje mas de 3 MAD de su mediana), y la mediana entre pilotos.
Para comparar dos setups con n vueltas cada uno (potencia 80 %, nivel 5 %):
        n = 2 * (1.96 + 0.84)^2 * sigma^2 / delta^2  =  15.7 * sigma^2 / delta^2
Es una cota optimista: supone vueltas independientes y condiciones estables, y no lo son.

Uso: python src/model/detectabilidad.py [--circuito campillos] [--tipo kc_4t]
"""
import argparse
import math
import statistics as st
import sys
from pathlib import Path

import pandas as pd

sys.path.append(str(Path(__file__).resolve().parent))
import fisica as fi   # noqa: E402
import tandas as ta   # noqa: E402


def ruido_por_piloto(vueltas):
    r = vueltas[1:]                                  # fuera la vuelta de salida
    if len(r) < 4:
        return None
    med = st.median(r)
    mad = st.median([abs(x - med) for x in r]) * 1.4826
    limpias = [x for x in r if abs(x - med) <= 3 * max(mad, 0.3)]
    return st.stdev(limpias) if len(limpias) >= 3 else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--circuito", default="campillos")
    ap.add_argument("--tipo", default="kc_4t")
    a = ap.parse_args()

    sds = [s for s in (ruido_por_piloto(f["vueltas"]) for f in ta.cargar_tandas(a.circuito)) if s is not None]
    sigma = st.median(sds)
    q = sorted(sds)
    print(f"Ruido de vuelta a vuelta ({len(sds)} pilotos): mediana {sigma:.2f} s | cuartiles {q[len(q) // 4]:.2f} - {q[3 * len(q) // 4]:.2f} s")

    tipos, efectos, fis, _ = fi.cargar_todo()
    R = fi.discretizar(pd.read_csv(fi.RAW / f"circuito_{a.circuito}_linea.csv"))
    base = fi.simular(fi.parametros(a.tipo, {}, tipos, efectos, fis), R)["tiempo_s"]

    filas = []
    for r in efectos.itertuples():
        d = fi.simular(fi.parametros(a.tipo, {r.componente: r.opcion}, tipos, efectos, fis), R)["tiempo_s"] - base
        filas.append((f"{r.componente} {r.opcion}", d, r.confianza))
    filas.sort(key=lambda x: -abs(x[1]))

    print(f"\nEfecto de cada pieza en el modelo ({a.tipo}, {a.circuito}, trazada ideal) y vueltas por setup para notarlo:")
    print(f"  {'cambio':<24}{'efecto':>9}  {'confianza':<10}{'vueltas por setup':>18}")
    for nom, d, c in filas:
        n = math.ceil(15.7 * sigma ** 2 / d ** 2) if abs(d) > 0.005 else None
        print(f"  {nom:<24}{d:>+8.2f}s  {c:<10}{(str(n) if n else 'inalcanzable'):>18}")
    notables = sum(1 for _, d, _ in filas if abs(d) > 0.005 and math.ceil(15.7 * sigma ** 2 / d ** 2) <= 30)
    print(f"\nPiezas cuyo efecto se notaria en una sesion normal (<= 30 vueltas por setup): {notables} de {len(filas)}")
    print("El resto solo se puede comprobar con experimentos controlados (mismo piloto, setups alternados, muchas vueltas")
    print("o telemetria por curva), no con tiempos de vuelta sueltos.")


if __name__ == "__main__":
    main()
