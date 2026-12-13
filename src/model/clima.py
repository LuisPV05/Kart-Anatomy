"""Clima de una tanda: temperatura, humedad, nubes, viento y lluvia previa.

Fuente: Open-Meteo, API historica (reanalisis ERA5). OJO: es una rejilla de ~25 km, NO una estacion
del circuito, y la temperatura del asfalto no es la del aire. Sirve para saber si hacia calor o frio
y si habia llovido, no para medir el agarre.

Uso: python src/model/clima.py --fecha 2026-10-01 --hora 18:45 [--tanda t1 --guardar]
Con --guardar rellena temperatura_c, humedad_pct y lluvia_24h_mm en data/raw/tandas_<circuito>_meta.csv
"""
import argparse
import json
import sys
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd

sys.path.append(str(Path(__file__).resolve().parent))
import trazado_osm as to   # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
RAW = RAIZ / "data" / "raw"
URL = "https://archive-api.open-meteo.com/v1/archive"
VARIABLES = "temperature_2m,relative_humidity_2m,precipitation,cloud_cover,wind_speed_10m"


def descargar(lat, lon, fecha):
    """Pide el dia anterior y el dia de la tanda (hace falta para la lluvia de las 24 h previas)."""
    d = date.fromisoformat(fecha)
    q = urllib.parse.urlencode({"latitude": lat, "longitude": lon, "start_date": (d - timedelta(days=1)).isoformat(),
                                "end_date": d.isoformat(), "hourly": VARIABLES, "timezone": "Europe/Madrid"})
    req = urllib.request.Request(f"{URL}?{q}", headers={"User-Agent": "kart-anatomy-tfg"})
    return json.load(urllib.request.urlopen(req, timeout=60))


def resumen(js, fecha, hora):
    h = js["hourly"]
    t = datetime.fromisoformat(f"{fecha}T{hora}")
    i = h["time"].index(t.replace(minute=0).strftime("%Y-%m-%dT%H:%M"))
    f = t.minute / 60.0                                   # interpolacion lineal entre horas
    interp = lambda v: h[v][i] * (1 - f) + h[v][i + 1] * f if f and i + 1 < len(h[v]) else h[v][i]
    p = h["precipitation"]
    return {
        "temperatura_c": round(interp("temperature_2m"), 1),
        "humedad_pct": round(interp("relative_humidity_2m")),
        "nubes_pct": round(interp("cloud_cover")),
        "viento_kmh": round(interp("wind_speed_10m"), 1),
        "lluvia_3h_mm": round(sum(x or 0 for x in p[i - 2:i + 1]), 1),
        "lluvia_24h_mm": round(sum(x or 0 for x in p[i - 23:i + 1]), 1),
        "t_min_24h": round(min(h["temperature_2m"][i - 23:i + 1]), 1),
        "t_max_24h": round(max(h["temperature_2m"][i - 23:i + 1]), 1),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fecha", required=True, help="AAAA-MM-DD")
    ap.add_argument("--hora", default="18:00", help="HH:MM, hora local")
    ap.add_argument("--circuito", default="campillos")
    ap.add_argument("--tanda", default=None)
    ap.add_argument("--guardar", action="store_true")
    a = ap.parse_args()

    js = descargar(to.LAT0, to.LON0, a.fecha)
    (RAW / "trazados").mkdir(parents=True, exist_ok=True)
    (RAW / "trazados" / f"clima_{a.fecha}.json").write_text(json.dumps(js), encoding="utf-8")
    r = resumen(js, a.fecha, a.hora)

    print(f"Clima en Campillos el {a.fecha} a las {a.hora} (Open-Meteo, reanalisis ERA5; rejilla ~25 km, no estacion)")
    print(f"  temperatura del aire {r['temperatura_c']} C (en las 24 h previas: {r['t_min_24h']} a {r['t_max_24h']} C)")
    print(f"  humedad {r['humedad_pct']} % | nubes {r['nubes_pct']} % | viento {r['viento_kmh']} km/h")
    print(f"  lluvia: {r['lluvia_3h_mm']} mm en las 3 h previas, {r['lluvia_24h_mm']} mm en las 24 h previas")
    print(f"  -> pista {'probablemente SECA' if r['lluvia_24h_mm'] < 0.2 else 'posiblemente HUMEDA: revisa la tanda'}")

    if a.guardar:
        if not a.tanda:
            raise SystemExit("--guardar necesita --tanda (p.ej. --tanda t1)")
        ruta = RAW / f"tandas_{a.circuito}_meta.csv"
        meta = pd.read_csv(ruta, dtype=str)
        fila = meta["tanda"] == a.tanda
        if not fila.any():
            raise SystemExit(f"La tanda {a.tanda} no esta en {ruta.name}")
        meta.loc[fila, ["temperatura_c", "humedad_pct", "lluvia_24h_mm", "fuente_clima"]] = [
            str(r["temperatura_c"]), str(r["humedad_pct"]), str(r["lluvia_24h_mm"]), "Open-Meteo ERA5"]
        meta.to_csv(ruta, index=False)
        print(f"\nGuardado en {ruta}")


if __name__ == "__main__":
    main()
