import json
from pathlib import Path
import pandas as pd

RAIZ = Path(__file__).resolve().parents[2]
RAW = RAIZ / "data" / "raw"
SALIDA = RAIZ / "web" / "assets" / "efectos.json"
METRICAS = ["vel_max", "acel", "agarre_del", "agarre_tras", "estabilidad", "frenada", "masa_kg"]


def cargar():
    tipos = pd.read_csv(RAW / "tipos_kart.csv")
    efectos = pd.read_csv(RAW / "efectos.csv")
    return tipos, efectos


def calcular(efectos, config):
    """config = {"pinon": "grande", "neumatico": "blando"}"""
    total = dict.fromkeys(METRICAS, 0)
    for comp, opc in config.items():
        fila = efectos[(efectos.componente == comp) & (efectos.opcion == opc)]
        if fila.empty:
            raise ValueError(f"No existe {comp}/{opc}")
        for m in METRICAS:
            total[m] += int(fila.iloc[0][m])
    return total


def exportar():
    tipos, efectos = cargar()
    componentes = {}
    for comp, grupo in efectos.groupby("componente"):
        componentes[comp] = {}
        for r in grupo.itertuples():
            datos = {m: int(getattr(r, m)) for m in METRICAS}
            datos["confianza"] = r.confianza
            componentes[comp][r.opcion] = datos
    salida = {
        "metricas": METRICAS,
        "tipos": json.loads(tipos.to_json(orient="records")),
        "componentes": componentes,
    }
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    SALIDA.write_text(json.dumps(salida, indent=2, ensure_ascii=False), encoding="utf-8")
    print("Guardado:", SALIDA)


if __name__ == "__main__":
    _, ef = cargar()
    print("Prueba: piñón grande + neumático blando")
    print(calcular(ef, {"pinon": "grande", "neumatico": "blando"}))
    exportar()
