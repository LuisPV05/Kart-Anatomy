"""Exporta el modelo fisico a web/assets/fisica.json para que lo use el visor.
Lee fisica.py (constantes), fisica_tipos.csv y todos los data/raw/circuito_*.csv
Uso: python src/model/exportar_fisica.py
"""
import json
import math
import sys
from pathlib import Path

import pandas as pd

sys.path.append(str(Path(__file__).resolve().parent))
import fisica as fi   # noqa: E402

SALIDA = fi.RAIZ / "web" / "assets" / "fisica.json"
CONSTANTES = ["G", "RHO", "CRR", "ETA", "REPARTO_TRAS", "K_FRENO", "K_EQUILIBRIO"]


def nombre_circuito(stem):
    base = stem.replace("circuito_", "")
    if base.endswith("_linea"):
        return base[:-6].replace("_", " ").capitalize() + " (trazada ideal)"
    if (fi.RAW / f"{stem}_linea.csv").exists():
        return base.replace("_", " ").capitalize() + " (línea central)"
    return base.replace("_", " ").capitalize()


def calibrados():
    """Tipos calibrados con datos reales (data/raw/calibracion.csv): el visor lo dice en pantalla."""
    ruta = fi.RAW / "calibracion.csv"
    if not ruta.exists():
        return {}
    df = pd.read_csv(ruta)
    return {t: {"parametro": g.iloc[-1]["parametro"], "fecha": str(g.iloc[-1]["fecha"]),
                "objetivo_s": float(g.iloc[-1]["objetivo_s"]), "tandas": str(g.iloc[-1]["tandas"])}
            for t, g in df.groupby("tipo")}


def circuitos():
    res = []
    for f in sorted(fi.RAW.glob("circuito_*.csv"), key=lambda f: (not f.stem.endswith("_linea"), f.stem)):
        df = pd.read_csv(f)
        item = {"id": f.stem,
                "nombre": nombre_circuito(f.stem),
                "longitud_m": int(len(fi.discretizar(df)))}
        if "x_m" in df.columns:        # trazado real por puntos (1 m): radios + mapa
            R = fi.discretizar(df)
            item["radios"] = [None if not math.isfinite(r) else float(r) for r in R]
            item["xy"] = [[float(x), float(y)] for x, y in zip(df.x_m, df.y_m)]
        else:                          # circuito esquematico por tramos
            seg = []
            for r in df.itertuples():
                if r.tipo == "recta":
                    seg.append({"tipo": "recta", "longitud_m": float(r.longitud_m)})
                else:
                    seg.append({"tipo": "curva", "radio_m": float(r.radio_m),
                                "angulo_deg": float(r.angulo_deg)})
            item["segmentos"] = seg
        res.append(item)
    return res


def exportar():
    fis = pd.read_csv(fi.RAW / "fisica_tipos.csv")
    tipos = {r["id"]: {k: v for k, v in r.items() if k != "id"}
             for r in json.loads(fis.to_json(orient="records"))}
    salida = {
        "constantes": {k: getattr(fi, k) for k in CONSTANTES},
        "coef": fi.COEF,
        "sigma": fi.SIGMA,
        "calibrados": calibrados(),
        "tipos": tipos,
        "circuitos": circuitos(),
    }
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    SALIDA.write_text(json.dumps(salida, indent=1, ensure_ascii=False), encoding="utf-8")
    print("Guardado:", SALIDA, "|", [c["nombre"] + " " + str(c["longitud_m"]) + " m" for c in salida["circuitos"]])


if __name__ == "__main__":
    exportar()
