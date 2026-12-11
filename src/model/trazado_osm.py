"""Convierte el trazado REAL de un circuito en data/raw/circuito_<nombre>.csv
(un punto por metro: x, y, radio de curva, sentido).

Fuentes (elige una):
  python src/model/trazado_osm.py                       descarga de OpenStreetMap (Overpass)
  python src/model/trazado_osm.py --osm_json f.json     usa una respuesta de Overpass ya guardada
  python src/model/trazado_osm.py --geojson f.geojson   trazado dibujado a mano (p.ej. en geojson.io)

Por defecto: Karting Campillos (Malaga). Datos oficiales usados para escalar y validar:
  longitud 1588 m, recta principal 168 m, 12 curvas a derechas y 7 a izquierdas.
"""
import argparse
import json
import math
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[2]
RAW = RAIZ / "data" / "raw"

LAT0, LON0 = 37.036075, -4.917982     # Campillos (ficha tecnica del circuito)
R_RECTA = 150.0     # curvas con radio mayor se tratan como recta (m)
R_MIN = 5.0         # radio minimo admitido (m)
SIGMA_TRAZADO = 4.0  # suavizado del trazado (m): quita el ruido de OpenStreetMap
SIGMA_CURV = 3.0     # suavizado de la curvatura (m)
LONG_MIN_CURVA = 8   # una curva dura al menos 8 m


# ---------- entrada ----------
def descargar(lat, lon, radio=1200):
    q = (f'[out:json][timeout:60];('
         f'way(around:{radio},{lat},{lon})["highway"="raceway"];'
         f'way(around:{radio},{lat},{lon})["leisure"="track"]["sport"~"kart"];'
         f');out geom;')
    req = urllib.request.Request("https://overpass-api.de/api/interpreter",
                                 data=urllib.parse.urlencode({"data": q}).encode(),
                                 headers={"User-Agent": "kart-anatomy-tfg"})
    return json.load(urllib.request.urlopen(req, timeout=90))


def tramos_osm(js):
    return [[(p["lon"], p["lat"]) for p in e["geometry"]]
            for e in js.get("elements", []) if e.get("type") == "way" and e.get("geometry")]


def tramos_geojson(js):
    feats = js["features"] if js.get("type") == "FeatureCollection" else [js]
    res = []
    for f in feats:
        g = f.get("geometry", f)
        if g["type"] == "LineString":
            res.append([tuple(c[:2]) for c in g["coordinates"]])
        elif g["type"] == "Polygon":
            res.append([tuple(c[:2]) for c in g["coordinates"][0]])
    return res


# ---------- geometria ----------
def a_metros(lonlat, lat0=LAT0, lon0=LON0):
    lon, lat = np.array(lonlat, dtype=float).T
    return np.c_[(lon - lon0) * math.cos(math.radians(lat0)) * 111320.0,
                 (lat - lat0) * 110574.0]


def unir(tramos, tol=2.0):
    """Une tramos que comparten extremos (OSM suele partir la pista en varias vias)."""
    pend = [np.asarray(t, dtype=float) for t in tramos]
    cadenas = []
    while pend:
        c = pend.pop(0)
        cambio = True
        while cambio:
            cambio = False
            for k, t in enumerate(pend):
                for cand in (t, t[::-1]):
                    if np.hypot(*(c[-1] - cand[0])) < tol:
                        c = np.vstack([c, cand[1:]]); pend.pop(k); cambio = True; break
                    if np.hypot(*(c[0] - cand[-1])) < tol:
                        c = np.vstack([cand[:-1], c]); pend.pop(k); cambio = True; break
                if cambio:
                    break
        cadenas.append(c)
    return cadenas


def longitud(xy):
    return float(np.sum(np.hypot(*np.diff(xy, axis=0).T)))


def cerrado(xy, tol=6.0):
    return np.hypot(*(xy[0] - xy[-1])) < tol


def remuestrear(xy, n):
    """n puntos equiespaciados sobre un lazo cerrado."""
    xy = np.vstack([xy, xy[:1]]) if not np.allclose(xy[0], xy[-1]) else xy
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(xy, axis=0).T))]
    si = np.linspace(0, s[-1], n, endpoint=False)
    return np.c_[np.interp(si, s, xy[:, 0]), np.interp(si, s, xy[:, 1])]


def suavizar(a, sigma):
    """Gaussiana periodica por FFT (paso 1 m)."""
    f = np.fft.fftfreq(len(a))
    return np.real(np.fft.ifft(np.fft.fft(a) * np.exp(-2 * (np.pi * sigma * f) ** 2)))


def curvatura(xy):
    """Curvatura con signo (1/m): positiva = izquierda, negativa = derecha."""
    x, y = suavizar(xy[:, 0], SIGMA_TRAZADO), suavizar(xy[:, 1], SIGMA_TRAZADO)
    dx = (np.roll(x, -1) - np.roll(x, 1)) / 2
    dy = (np.roll(y, -1) - np.roll(y, 1)) / 2
    th = np.arctan2(dy, dx)
    dth = np.angle(np.exp(1j * (np.roll(th, -1) - np.roll(th, 1)))) / 2
    return suavizar(dth, SIGMA_CURV), np.c_[x, y]


def corridas(mask):
    """Tramos consecutivos (circulares) donde mask es True -> [(inicio, largo)]."""
    n = len(mask)
    if mask.all():
        return [(0, n)]
    if not mask.any():
        return []
    k = int(np.argmin(mask))
    m = np.roll(mask, -k)
    res, i = [], 0
    while i < n:
        if m[i]:
            j = i
            while j < n and m[j]:
                j += 1
            res.append(((i + k) % n, j - i)); i = j
        else:
            i += 1
    return res


def curvas_de(kappa):
    cur = []
    for ini, ln in corridas(np.abs(kappa) > 1 / R_RECTA):
        if ln >= LONG_MIN_CURVA:
            idx = (ini + np.arange(ln)) % len(kappa)
            cur.append((ini, ln, 1 if kappa[idx].mean() > 0 else -1))
    return cur


def procesar(xy_osm, largo_oficial):
    n = int(round(largo_oficial))
    xy = remuestrear(xy_osm, n)
    escala = n / longitud(np.vstack([xy, xy[:1]]))       # paso exactamente 1 m
    xy = xy * escala
    kap, xy = curvatura(xy)
    cur = curvas_de(kap)
    der = sum(1 for c in cur if c[2] < 0)
    if der < len(cur) - der:                              # el sentido de marcha con mas derechas
        xy = xy[::-1]
        kap, xy = curvatura(xy)
        cur = curvas_de(kap)
    rectas = corridas(np.abs(kap) <= 1 / R_RECTA)
    ini = max(rectas, key=lambda r: r[1])[0] if rectas else 0   # salida = inicio de la recta mas larga
    xy, kap = np.roll(xy, -ini, axis=0), np.roll(kap, -ini)
    cur = curvas_de(kap)
    mask = np.abs(kap) > 1 / R_RECTA
    R = np.where(mask, np.clip(1 / np.maximum(np.abs(kap), 1e-9), R_MIN, None), np.nan)
    sentido = np.where(mask, np.sign(kap), 0).astype(int)
    xy = xy - xy.mean(axis=0)
    info = {"puntos": n, "escala_osm": escala, "curvas": len(cur),
            "derechas": sum(1 for c in cur if c[2] < 0), "izquierdas": sum(1 for c in cur if c[2] > 0),
            "recta_max": max((r[1] for r in corridas(~mask)), default=0),
            "radio_min": float(np.nanmin(R)) if mask.any() else float("nan")}
    return xy, R, sentido, info


# ---------- main ----------
def elegir(cadenas_xy, largo_oficial, indice=None):
    cands = [(i, c) for i, c in enumerate(cadenas_xy) if cerrado(c) and longitud(c) > 300]
    print("Trazados cerrados encontrados:")
    for i, c in cands:
        print(f"  [{i}] {longitud(c):7.0f} m")
    if not cands:
        raise SystemExit("No hay ningun trazado cerrado. Prueba --geojson con un trazado dibujado a mano.")
    if indice is not None:
        return dict(cands)[indice]
    return min(cands, key=lambda ic: abs(longitud(ic[1]) - largo_oficial))[1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nombre", default="campillos")
    ap.add_argument("--longitud", type=float, default=1588.0, help="longitud oficial (m)")
    ap.add_argument("--osm_json")
    ap.add_argument("--geojson")
    ap.add_argument("--indice", type=int, help="si hay varios trazados, cual usar")
    a = ap.parse_args()

    if a.geojson:
        tramos = tramos_geojson(json.loads(Path(a.geojson).read_text(encoding="utf-8")))
    else:
        if a.osm_json:
            js = json.loads(Path(a.osm_json).read_text(encoding="utf-8"))
        else:
            js = descargar(LAT0, LON0)
            guardado = RAW / "trazados" / f"{a.nombre}_osm.json"
            guardado.parent.mkdir(parents=True, exist_ok=True)
            guardado.write_text(json.dumps(js), encoding="utf-8")
            print("Respuesta guardada en", guardado)
        tramos = tramos_osm(js)
    if not tramos:
        raise SystemExit("OpenStreetMap no devolvio ninguna via. Usa --geojson (ver instrucciones).")

    cadenas = unir([a_metros(t) for t in tramos])
    xy_osm = elegir(cadenas, a.longitud, a.indice)
    L_osm = longitud(xy_osm)
    xy, R, sentido, info = procesar(xy_osm, a.longitud)

    df = pd.DataFrame({"x_m": xy[:, 0].round(1), "y_m": xy[:, 1].round(1),
                       "radio_m": np.round(R, 1), "sentido": sentido})
    salida = RAW / f"circuito_{a.nombre}.csv"
    df.to_csv(salida, index=False)

    print(f"\nGuardado: {salida}")
    print(f"Longitud en el mapa: {L_osm:.0f} m (oficial {a.longitud:.0f} m) -> escala x{info['escala_osm']:.3f}")
    print(f"Curvas detectadas: {info['curvas']} ({info['derechas']} derechas, {info['izquierdas']} izquierdas)"
          f"  | oficial: 12 D / 7 I (segun la fuente se cuentan 17-22)")
    print(f"Recta mas larga: {info['recta_max']} m  | oficial: 168 m")
    print(f"Radio minimo: {info['radio_min']:.1f} m")
    if abs(info["escala_osm"] - 1) > 0.08:
        print("AVISO: el mapa difiere mas de un 8% de la longitud oficial; revisa que sea el trazado correcto.")


if __name__ == "__main__":
    main()
