"""Calibracion del agarre: cambia solo lo que debe, deja registro, y es repetible."""
import contextlib
import io
import re
import sys
import unittest
from unittest import mock

import pandas as pd

import _comun as c
import calibrar
import fisica as fi
import tandas as ta
import validar as va


def ejecutar(*args):
    salida = io.StringIO()
    with mock.patch.object(sys, "argv", ["calibrar.py", *args]), contextlib.redirect_stdout(salida):
        calibrar.main()
    return salida.getvalue()


def poner_mu(ruta, tipo, mu, crlf=False):
    """Deja el agarre de un tipo en un valor conocido (el repo puede estar ya calibrado)."""
    lineas = ruta.read_text(encoding="utf-8").splitlines()
    for i, l in enumerate(lineas):
        if l.startswith(tipo + ","):
            campos = l.split(",")
            campos[5] = str(mu)
            lineas[i] = ",".join(campos)
    ruta.write_bytes((("\r\n" if crlf else "\n").join(lineas) + ("\r\n" if crlf else "\n")).encode("utf-8"))


class TestCalibrar(unittest.TestCase):
    def test_sin_aplicar_no_cambia_nada(self):
        with c.datos_temporales() as raw:
            poner_mu(raw / "fisica_tipos.csv", "kc_4t", 1.0)
            antes = (raw / "fisica_tipos.csv").read_bytes()
            ejecutar("--circuito", "campillos", "--tipo", "kc_4t")
            self.assertEqual((raw / "fisica_tipos.csv").read_bytes(), antes)
            self.assertFalse((raw / "calibracion.csv").exists())

    def test_cambia_una_sola_linea_y_deja_registro(self):
        with c.datos_temporales() as raw:
            ruta = raw / "fisica_tipos.csv"
            poner_mu(ruta, "kc_4t", 1.0)
            antes = ruta.read_text(encoding="utf-8").splitlines()
            ejecutar("--circuito", "campillos", "--tipo", "kc_4t", "--aplicar")
            despues = ruta.read_text(encoding="utf-8").splitlines()
            distintas = [i for i, (a, b) in enumerate(zip(antes, despues)) if a != b]
            self.assertEqual(len(distintas), 1, "debe cambiar una sola linea")
            self.assertTrue(despues[distintas[0]].startswith("kc_4t,"))
            mu = float(despues[distintas[0]].split(",")[5])
            self.assertTrue(0.8 <= mu <= 1.5, f"agarre calibrado poco creible: {mu}")
            log = pd.read_csv(raw / "calibracion.csv")
            self.assertEqual(len(log), 1)
            self.assertEqual((log.tipo[0], log.parametro[0], log.antes[0]), ("kc_4t", "mu_base", 1.0))

    def test_el_modelo_calibrado_reproduce_el_objetivo(self):
        with c.datos_temporales() as raw:
            poner_mu(raw / "fisica_tipos.csv", "kc_4t", 1.0)
            ejecutar("--circuito", "campillos", "--tipo", "kc_4t", "--aplicar")
            tipos, efectos, fis, _ = fi.cargar_todo()
            R = fi.discretizar(pd.read_csv(raw / "circuito_campillos_linea.csv"))
            t = va.tiempo(fi.parametros("kc_4t", {}, tipos, efectos, fis), R)
            mejores = sorted(min(f["vueltas"]) for f in ta.cargar_tandas("campillos"))
            self.assertAlmostEqual(t, sum(mejores[:3]) / 3, delta=0.03)

    def test_repetirlo_no_hace_nada_ni_apunta_dos_veces(self):
        with c.datos_temporales() as raw:
            poner_mu(raw / "fisica_tipos.csv", "kc_4t", 1.0)
            ejecutar("--circuito", "campillos", "--tipo", "kc_4t", "--aplicar")
            tras_la_primera = (raw / "fisica_tipos.csv").read_bytes()
            texto = ejecutar("--circuito", "campillos", "--tipo", "kc_4t", "--aplicar")
            self.assertIn("Ya esta calibrado", texto)
            self.assertEqual((raw / "fisica_tipos.csv").read_bytes(), tras_la_primera)
            self.assertEqual(len(pd.read_csv(raw / "calibracion.csv")), 1)

    def test_respeta_los_finales_de_linea_de_windows(self):
        with c.datos_temporales() as raw:
            ruta = raw / "fisica_tipos.csv"
            poner_mu(ruta, "kc_4t", 1.0, crlf=True)
            ejecutar("--circuito", "campillos", "--tipo", "kc_4t", "--aplicar")
            datos = ruta.read_bytes()
            self.assertFalse(re.search(rb"(?<!\r)\n", datos), "aparecieron finales de linea LF sueltos")


if __name__ == "__main__":
    unittest.main()
