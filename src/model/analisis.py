"""Analisis del modelo fisico: sensibilidad por pieza (con incertidumbre) y telemetria.

Uso:  python src/model/analisis.py [tipo_id] [n_montecarlo]
Genera docs/sensibilidad.png y docs/telemetria.png
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

sys.path.append(str(Path(__file__).resolve().parent))
import fisica as fi   # noqa: E402

TIPO = sys.argv[1] if len(sys.argv) > 1 else "x30_2t"
N = int(sys.argv[2]) if len(sys.argv) > 2 else 200
datos = fi.cargar_todo()
tipos, efectos, fis, circ = datos
rng = np.random.default_rng(42)

base = fi.vuelta(TIPO, {}, datos)
print(f"{TIPO}: vuelta base {base['tiempo_s']:.2f} s | v.max {base['vmax_kmh']:.0f} km/h\n")

filas = []
for r in efectos.itertuples():
    cfg = {r.componente: r.opcion}
    t0 = base["tiempo_s"]
    det = fi.vuelta(TIPO, cfg, datos)["tiempo_s"] - t0
    mc = np.array([fi.vuelta(TIPO, cfg, datos, rng)["tiempo_s"] - t0 for _ in range(N)])
    filas.append((f"{r.componente} {r.opcion}", det, *np.percentile(mc, [5, 95]), r.confianza))

filas.sort(key=lambda x: x[1])
print(f"{'cambio':<24}{'delta (s)':>10}{'rango 90%':>20}  confianza")
for nom, d, lo, hi, c in filas:
    print(f"{nom:<24}{d:>+9.2f}s   [{lo:>+6.2f}, {hi:>+6.2f}]  {c}")

# --- grafica de sensibilidad ---
fig, ax = plt.subplots(figsize=(9, 6))
y = np.arange(len(filas))
d = np.array([f[1] for f in filas]); lo = np.array([f[2] for f in filas]); hi = np.array([f[3] for f in filas])
col = ["tab:green" if x < 0 else "tab:red" for x in d]
ax.barh(y, d, color=col, alpha=0.8)
ax.errorbar(d, y, xerr=[d - lo, hi - d], fmt="none", ecolor="black", capsize=3)
ax.set_yticks(y, [f[0] for f in filas]); ax.axvline(0, color="black", lw=0.8)
ax.set_xlabel("Cambio en el tiempo por vuelta (s)  ← mejor | peor →")
ax.set_title(f"Sensibilidad por pieza · {TIPO} · barras = rango 90% (Monte Carlo, n={N})")
plt.tight_layout(); plt.savefig(fi.RAIZ / "docs" / "sensibilidad.png", dpi=150); plt.close()

# --- telemetria: base contra un setup ---
cfg2 = {"neumatico": "blando", "pinon": "grande", "freno": "delantero"}
alt = fi.vuelta(TIPO, cfg2, datos)
s = np.arange(len(base["v"]))
fig, ax = plt.subplots(2, 1, figsize=(10, 6), sharex=True, gridspec_kw={"height_ratios": [3, 1]})
ax[0].plot(s, base["v"] * 3.6, label=f"Base {base['tiempo_s']:.2f} s")
ax[0].plot(s, alt["v"] * 3.6, label=f"Blando+piñón grande+freno del. {alt['tiempo_s']:.2f} s")
ax[0].set_ylabel("km/h"); ax[0].legend(); ax[0].set_title(f"Velocidad a lo largo de la vuelta · {TIPO}")
R = fi.discretizar(circ)
ax[1].fill_between(s, np.where(np.isfinite(R), 1, 0), step="mid", color="gray")
ax[1].set_yticks([0, 1], ["recta", "curva"]); ax[1].set_xlabel("distancia (m)")
plt.tight_layout(); plt.savefig(fi.RAIZ / "docs" / "telemetria.png", dpi=150); plt.close()
print("\nGuardado: docs/sensibilidad.png y docs/telemetria.png")
