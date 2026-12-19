"""Utilidades comunes de las pruebas: rutas, un ovalo de geometria conocida y una copia temporal de los datos."""
import contextlib
import math
import os
import shutil
import sys
import tempfile
from pathlib import Path
from unittest import mock

os.environ.setdefault("MPLBACKEND", "Agg")           # sin ventanas, tambien en el servidor
RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src" / "model"))

import numpy as np          # noqa: E402
import efectos as mod_efectos   # noqa: E402
import fisica as fi         # noqa: E402


def ovalo(R, largo_recta, ruido=0.0, semilla=3, paso=1.0):
    """Pista en forma de ovalo (2 rectas y 2 semicirculos de radio R), un punto cada `paso` m. Geometria exacta conocida."""
    pts = []
    for s in np.arange(0, largo_recta, paso):
        pts.append((s - largo_recta / 2, -R))
    for a in np.arange(-math.pi / 2, math.pi / 2, paso / R):
        pts.append((largo_recta / 2 + R * math.cos(a), R * math.sin(a)))
    for s in np.arange(0, largo_recta, paso):
        pts.append((largo_recta / 2 - s, R))
    for a in np.arange(math.pi / 2, 3 * math.pi / 2, paso / R):
        pts.append((-largo_recta / 2 + R * math.cos(a), R * math.sin(a)))
    pts = np.array(pts)
    if ruido:
        pts = pts + np.random.default_rng(semilla).normal(0, ruido, pts.shape)
    return pts


@contextlib.contextmanager
def datos_temporales():
    """Copia de data/raw en una carpeta temporal y apunta los modulos a ella: las pruebas nunca tocan tus datos."""
    with tempfile.TemporaryDirectory() as d:
        raw = Path(d) / "raw"
        shutil.copytree(RAIZ / "data" / "raw", raw, ignore=shutil.ignore_patterns("trazados", "calibracion.csv"))
        with mock.patch.object(fi, "RAW", raw), mock.patch.object(mod_efectos, "RAW", raw):
            yield raw
