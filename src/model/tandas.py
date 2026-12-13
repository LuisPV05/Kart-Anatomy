"""Compara el modelo con una tanda real (data/raw/tandas_<circuito>.csv).

Formato del CSV: tanda,piloto,v1,v2,...  con tiempos "m:ss.mmm" y las vueltas vacias si no hubo.
Usa nombres falsos (P01, P02...): el repo es publico y son datos de personas.

El modelo calcula una vuelta LIMITE sobre la trazada ideal: ningun piloto la iguala. Por eso no se
compara con "el tiempo medio", sino con lo mas rapido de la tanda, y se muestra cuanto agarre haria
falta en cada caso. La separacion entre los pilotos es lo que no es del kart.

Uso: python src/model/tandas.py [--circuito campillos] [--tipo kc_4t] [--yo P07]
"""
import argparse
import statistics as st
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.append(str(Path(__file__).resolve().parent))
import fisica as fi   # noqa: E402
import validar as va  # noqa: E402


def segundos(txt):
    if pd.isna(txt) or str(txt).strip() == "":
        return None
    m, s = str(txt).split(":")
    return int(m) * 60 + float(s)


def cargar_tandas(circuito):
    df = pd.read_csv(fi.RAW / f"tandas_{circuito}.csv", dtype=str)
    cols = [c for c in df.columns if c.startswith("v")]
    filas = []
    for r in df.itertuples(index=False):
        d = r._asdict()
        vueltas = [segundos(d[c]) for c in cols]
        filas.append({"tanda": d["tanda"], "piloto": d["piloto"],
                      "vueltas": [v for v in vueltas if v is not None]})
    return filas


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--circuito", default="campillos")
    ap.add_argument("--tipo", default="kc_4t")
    ap.add_argument("--yo", default=None, help="tu codigo de piloto en el CSV, p.ej. P07")
    a = ap.parse_args()

    tipos, efectos, fis, _ = fi.cargar_todo()
    p0 = fi.parametros(a.tipo, {}, tipos, efectos, fis)
    R_c = fi.discretizar(pd.read_csv(fi.RAW / f"circuito_{a.circuito}.csv"))
    R_l = fi.discretizar(pd.read_csv(fi.RAW / f"circuito_{a.circuito}_linea.csv"))
    t_c, t_l = va.tiempo(p0, R_c), va.tiempo(p0, R_l)

    filas = cargar_tandas(a.circuito)
    mejores = {f["piloto"]: min(f["vueltas"]) for f in filas}
    orden = sorted(mejores.values())
    conocida = orden[0]
    ruta_reales = fi.RAW / "tiempos_reales.csv"
    if ruta_reales.exists():
        r = pd.read_csv(ruta_reales)
        r = r[r.circuito.str.startswith(f"circuito_{a.circuito}") & (r.tipo == a.tipo)]
        if len(r):
            conocida = min(conocida, float(r.tiempo_s.min()))

    ruta_meta = fi.RAW / f"tandas_{a.circuito}_meta.csv"
    if ruta_meta.exists():
        for m in pd.read_csv(ruta_meta, dtype=str).fillna("").itertuples():
            clima = f", {m.temperatura_c} C, lluvia 24 h: {m.lluvia_24h_mm} mm" if m.temperatura_c else ""
            print(f"Tanda {m.tanda}: {m.fecha} {m.hora}, kart {m.kart_tipo}{clima}")
            if m.kart_tipo and m.kart_tipo != a.tipo:
                print(f"  AVISO: la tanda es de {m.kart_tipo} y estas comparando con {a.tipo}")
    print(f"Tanda: {len(filas)} pilotos, {sum(len(f['vueltas']) for f in filas)} vueltas")
    print(f"Mejor vuelta de cada piloto: min {orden[0]:.3f} | media de las 3 mejores {st.mean(orden[:3]):.3f} | "
          f"mediana {st.median(orden):.3f} | max {orden[-1]:.3f} s  (rango {(orden[-1] / orden[0] - 1) * 100:.1f} %)")
    print(f"Mejor vuelta conocida (tanda + tiempos_reales.csv): {conocida:.3f} s")
    print(f"\nModelo {a.tipo}:  linea central {t_c:.2f} s | trazada ideal {t_l:.2f} s")
    print(f"  trazada ideal frente a la mejor conocida: {(t_l / conocida - 1) * 100:+.1f} %")
    print(f"  trazada ideal frente a la mediana de la tanda: {(t_l / st.median(orden) - 1) * 100:+.1f} %")

    objetivos = [("mejor vuelta conocida", conocida),
                 ("media de las 3 mejores de la tanda", st.mean(orden[:3])),
                 ("mediana de las mejores vueltas", st.median(orden))]
    if a.yo and a.yo in mejores:
        objetivos.insert(2, (f"tu mejor vuelta de la tanda ({a.yo})", mejores[a.yo]))
    aj = va.AJUSTES["agarre (mu_base)"]
    print(f"\nAgarre (mu) que haria falta en el modelo, sobre la trazada ideal (mu actual {p0['mu_f']:.2f}):")
    print(f"  {'objetivo':<42}{'tiempo':>9}{'factor':>9}{'mu':>7}")
    for nombre, t in objetivos:
        f = va.resolver(lambda x: va.tiempo(*aj(p0, R_l, x)), t)
        txt = "--" if f is None else f"{f:>8.2f}x{p0['mu_f'] * f:>7.2f}"
        print(f"  {nombre:<42}{t:>8.2f}s {txt}")
    print("  (a mas rapido el objetivo, mas agarre exige: un modelo de vuelta limite se compara con los mas rapidos)")

    # figura
    fig, ax = plt.subplots(figsize=(10, 5))
    pil = sorted(mejores, key=mejores.get)
    for i, p in enumerate(pil):
        ax.plot(i, mejores[p], "o", color="tab:orange" if p == a.yo else "tab:blue", ms=8)
        otras = [v for f in filas if f["piloto"] == p for v in f["vueltas"] if v != mejores[p]]
        ax.plot([i] * len(otras), otras, ".", color="lightgray", zorder=0)
    for t, c, et in ((t_c, "tab:red", "modelo, linea central"), (t_l, "tab:green", "modelo, trazada ideal"),
                     (conocida, "black", "mejor vuelta conocida")):
        ax.axhline(t, color=c, ls="--", lw=1.2, label=f"{et}: {t:.1f} s")
    ax.set_xticks(range(len(pil)), pil, rotation=60)
    ax.set_ylim(top=min(max(orden) + 10, 125))
    ax.set_ylabel("tiempo por vuelta (s)")
    ax.set_title(f"Tanda real contra el modelo · {a.tipo} · azul = mejor vuelta de cada piloto, gris = el resto")
    ax.legend(loc="upper left")
    plt.tight_layout()
    salida = fi.RAIZ / "docs" / f"tanda_{a.circuito}.png"
    plt.savefig(salida, dpi=150)
    print(f"\nGuardado: {salida}")


if __name__ == "__main__":
    main()
