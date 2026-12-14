"""Calibra el agarre (mu_base) de un tipo de kart con una tanda real.

Busca el mu_base con el que la vuelta del modelo, sobre la trazada ideal, iguala un objetivo sacado
de la tanda. Por defecto, la media de las 3 mejores vueltas (mas estable que una sola vuelta, y mas
cerca de una vuelta limite que la mediana). Sin --aplicar solo MUESTRA lo que haria.

QUE FIJA Y QUE NO: calibrar con una tanda fija el NIVEL de agarre de un kart en un dia. No valida
el efecto de ninguna pieza: eso sigue siendo una hipotesis (ver detectabilidad.py).

Uso: python src/model/calibrar.py [--circuito campillos] [--tipo kc_4t] [--criterio top3|mejor|mediana] [--aplicar]
"""
import argparse
import statistics as st
import sys
from datetime import date
from pathlib import Path

import pandas as pd

sys.path.append(str(Path(__file__).resolve().parent))
import fisica as fi   # noqa: E402
import validar as va  # noqa: E402
import tandas as ta   # noqa: E402

CRITERIOS = {"top3": lambda o: st.mean(o[:3]), "mejor": lambda o: o[0], "mediana": lambda o: st.median(o)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--circuito", default="campillos")
    ap.add_argument("--tipo", default="kc_4t")
    ap.add_argument("--criterio", default="top3", choices=CRITERIOS)
    ap.add_argument("--aplicar", action="store_true")
    a = ap.parse_args()

    tipos, efectos, fis, _ = fi.cargar_todo()
    p0 = fi.parametros(a.tipo, {}, tipos, efectos, fis)
    R = fi.discretizar(pd.read_csv(fi.RAW / f"circuito_{a.circuito}_linea.csv"))
    orden = sorted(min(f["vueltas"]) for f in ta.cargar_tandas(a.circuito))
    objetivo = CRITERIOS[a.criterio](orden)

    aj = va.AJUSTES["agarre (mu_base)"]
    f = va.resolver(lambda x: va.tiempo(*aj(p0, R, x)), objetivo)
    if f is None:
        raise SystemExit("Ningun agarre entre x0.4 y x3 reproduce ese tiempo: revisa los datos.")
    antes = float(fis.loc[fis.id == a.tipo, "mu_base"].iloc[0])
    despues = round(antes * f, 3)
    p1 = {**p0, "mu_f": despues, "mu_r": despues}
    print(f"Tipo {a.tipo} en {a.circuito} (trazada ideal), criterio '{a.criterio}': objetivo {objetivo:.3f} s")
    print(f"  mu_base {antes:.3f} -> {despues:.3f}  (x{despues / antes:.3f})")
    print(f"  vuelta del modelo: {va.tiempo(p0, R):.2f} s -> {va.tiempo(p1, R):.2f} s")
    print(f"  mediana de la tanda frente al modelo calibrado: {(st.median(orden) / va.tiempo(p1, R) - 1) * 100:+.1f} %"
          f"  (eso ya no es del kart: es el piloto)")
    if not 0.8 <= despues <= 1.5:
        print("  AVISO: ese agarre es poco creible para un kart de alquiler; algo mas esta fallando en el modelo.")

    if not a.aplicar:
        print("\n(No se ha cambiado nada. Usa --aplicar para escribirlo en data/raw/fisica_tipos.csv)")
        return
    if abs(despues - antes) < 1e-9:
        print("\nYa esta calibrado con este criterio: no se cambia nada ni se apunta nada.")
        return
    # se cambia SOLO la casilla del kart, conservando el formato del resto del archivo
    ruta = fi.RAW / "fisica_tipos.csv"
    with open(ruta, newline="", encoding="utf-8") as fh:
        lineas = fh.readlines()
    cab = lineas[0].strip().split(",")
    i_id, i_mu = cab.index("id"), cab.index("mu_base")
    for k in range(1, len(lineas)):
        fin = lineas[k][len(lineas[k].rstrip("\r\n")):]
        campos = lineas[k].rstrip("\r\n").split(",")
        if campos[i_id] == a.tipo:
            campos[i_mu] = f"{despues:g}"
            lineas[k] = ",".join(campos) + fin
    with open(ruta, "w", newline="", encoding="utf-8") as fh:
        fh.writelines(lineas)
    log = fi.RAW / "calibracion.csv"
    fila = pd.DataFrame([{"fecha": date.today().isoformat(), "tipo": a.tipo, "parametro": "mu_base",
                          "antes": antes, "despues": despues, "criterio": a.criterio, "objetivo_s": round(objetivo, 3),
                          "tandas": f"tandas_{a.circuito}.csv ({len(orden)} pilotos)",
                          "nota": "fija el nivel de agarre con una sola tanda; no valida las piezas"}])
    fila.to_csv(log, mode="a", header=not log.exists(), index=False)
    print(f"\nEscrito en {ruta.name} y registrado en {log.name}. Ahora: python src/model/exportar_fisica.py")


if __name__ == "__main__":
    main()
