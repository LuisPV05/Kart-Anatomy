"""Modelo fisico, herramientas de validacion, clima y sincronizacion de los JSON con los CSV."""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import pandas as pd

import _comun as c
import clima
import efectos as mod_efectos
import exportar_fisica
import fisica as fi
import validar as va


class TestFisica(unittest.TestCase):
    def setUp(self):
        self.tipos, self.efectos, self.fis, _ = fi.cargar_todo()
        self.R = fi.discretizar(pd.read_csv(fi.RAW / "circuito_ejemplo.csv"))
        self.p = fi.parametros("kc_4t", {}, self.tipos, self.efectos, self.fis)

    def test_mas_agarre_es_mas_rapido(self):
        mejor = {**self.p, "mu_f": self.p["mu_f"] * 1.1, "mu_r": self.p["mu_r"] * 1.1}
        self.assertLess(va.tiempo(mejor, self.R), va.tiempo(self.p, self.R))

    def test_mas_masa_es_mas_lento(self):
        self.assertGreater(va.tiempo({**self.p, "m": self.p["m"] * 1.1}, self.R), va.tiempo(self.p, self.R))

    def test_tiempos_positivos_en_todos_los_tipos_y_circuitos(self):
        for f in sorted(fi.RAW.glob("circuito_*.csv")):
            R = fi.discretizar(pd.read_csv(f))
            for t in self.tipos.id:
                r = fi.simular(fi.parametros(t, {}, self.tipos, self.efectos, self.fis), R)
                self.assertGreater(r["tiempo_s"], 5, f"{t} en {f.name}")
                self.assertTrue(r["v"].min() > 0, f"{t} en {f.name}: velocidad no positiva")

    def test_la_velocidad_respeta_los_limites(self):
        r = fi.simular(self.p, self.R)
        mu = 0.5 * (self.p["mu_f"] + self.p["mu_r"]) * self.p["est"]
        self.assertLessEqual(r["v"].max(), self.p["vmax"] + 1e-9)
        en_curva = (self.R < 1e9)
        limite = (mu * fi.G * self.R[en_curva]) ** 0.5
        self.assertTrue((r["v"][en_curva] <= limite * (1 + 1e-9)).all(), "se supera la velocidad maxima de curva")

    def test_sectores_suman_el_total(self):
        base = fi.simular(self.p, self.R)
        act = fi.simular(fi.parametros("kc_4t", {"neumatico": "blando", "lastre": "mas"}, self.tipos, self.efectos, self.fis), self.R)
        rect, curv, _ = fi.sectores(base, act, self.R)
        self.assertAlmostEqual(rect + curv, act["tiempo_s"] - base["tiempo_s"], places=9)

    def test_efectos_nulos_siguen_nulos_con_ruido(self):
        rng = __import__("numpy").random.default_rng(1)
        tot = fi.efectos_totales(self.efectos, {"pinon": "grande"}, rng)
        self.assertEqual(tot["frenada"], 0.0)            # el piñon no afecta a la frenada: ruido * 0 = 0
        self.assertNotEqual(tot["vel_max"], 2.0)         # el que si afecta se perturba

    def test_la_incertidumbre_sigue_a_la_confianza(self):
        """Dispersion relativa de un efecto de confianza alta (+-15 %) frente a otro de confianza baja (+-60 %)."""
        import numpy as np
        rng = np.random.default_rng(2)
        def dispersion(config, metrica, valor):
            x = np.array([fi.efectos_totales(self.efectos, config, rng)[metrica] for _ in range(4000)])
            return x.std() / abs(valor)
        alta = dispersion({"neumatico": "blando"}, "agarre_del", 2)        # confianza alta
        baja = dispersion({"barra_torsion": "con"}, "agarre_del", 1)       # confianza baja
        self.assertAlmostEqual(alta, fi.SIGMA["alta"], delta=0.02)
        self.assertAlmostEqual(baja, fi.SIGMA["baja"], delta=0.04)


class TestValidar(unittest.TestCase):
    def test_resolver_recupera_un_factor_conocido(self):
        tipos, efectos, fis, _ = fi.cargar_todo()
        R = fi.discretizar(pd.read_csv(fi.RAW / "circuito_ejemplo.csv"))
        p = fi.parametros("kc_4t", {}, tipos, efectos, fis)
        aj = va.AJUSTES["agarre (mu_base)"]
        real = va.tiempo(*aj(p, R, 1.2))
        self.assertAlmostEqual(va.resolver(lambda x: va.tiempo(*aj(p, R, x)), real), 1.2, places=3)

    def test_resolver_dice_que_no_cuando_es_imposible(self):
        self.assertIsNone(va.resolver(lambda x: 100.0 - 0.1 * x, 1.0))


class TestClima(unittest.TestCase):
    def respuesta(self, lluvia=None):
        import math
        horas = [f"2026-09-30T{h:02d}:00" for h in range(24)] + [f"2026-10-01T{h:02d}:00" for h in range(24)]
        temp = [round(14 + 9 * math.sin((i % 24 - 9) / 24 * 2 * math.pi), 1) for i in range(48)]
        p = [0.0] * 48
        for i, v in (lluvia or {}).items():
            p[i] = v
        return {"hourly": {"time": horas, "temperature_2m": temp, "relative_humidity_2m": [60] * 48,
                           "precipitation": p, "cloud_cover": [10] * 48, "wind_speed_10m": [8.0] * 48}}, temp

    def test_interpola_la_temperatura_entre_horas(self):
        js, temp = self.respuesta()
        self.assertEqual(clima.resumen(js, "2026-10-01", "18:45")["temperatura_c"], round(temp[42] * 0.25 + temp[43] * 0.75, 1))

    def test_la_lluvia_solo_cuenta_las_24_horas_previas(self):
        js, _ = self.respuesta({30: 1.2})                          # 06:00 del dia 1: dentro
        self.assertEqual(clima.resumen(js, "2026-10-01", "18:45")["lluvia_24h_mm"], 1.2)
        js, _ = self.respuesta({17: 5.0})                          # 17:00 del dia anterior: fuera
        self.assertEqual(clima.resumen(js, "2026-10-01", "18:45")["lluvia_24h_mm"], 0.0)

    def test_la_ultima_hora_del_dia_no_se_sale_del_rango(self):
        js, temp = self.respuesta()
        self.assertEqual(clima.resumen(js, "2026-10-01", "23:30")["temperatura_c"], temp[47])


class TestSincronizacion(unittest.TestCase):
    """Los JSON del visor salen de los CSV. Si cambias un CSV y no vuelves a exportar, la web se queda desfasada."""
    AYUDA = "Ejecuta: python src/model/efectos.py && python src/model/exportar_fisica.py"
    maxDiff = 300

    @staticmethod
    def distintas(a, b):
        return sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))

    def test_efectos_json_esta_al_dia(self):
        with tempfile.TemporaryDirectory() as d:
            salida = Path(d) / "efectos.json"
            with mock.patch.object(mod_efectos, "SALIDA", salida), contextlib.redirect_stdout(io.StringIO()):
                mod_efectos.exportar()
            nuevo = json.loads(salida.read_text(encoding="utf-8"))
        actual = json.loads((c.RAIZ / "web" / "assets" / "efectos.json").read_text(encoding="utf-8"))
        self.assertEqual(nuevo, actual, "web/assets/efectos.json esta desfasado en " + str(self.distintas(nuevo, actual)) + ". " + self.AYUDA)

    def test_fisica_json_esta_al_dia(self):
        with tempfile.TemporaryDirectory() as d:
            salida = Path(d) / "fisica.json"
            with mock.patch.object(exportar_fisica, "SALIDA", salida), contextlib.redirect_stdout(io.StringIO()):
                exportar_fisica.exportar()
            nuevo = json.loads(salida.read_text(encoding="utf-8"))
        actual = json.loads((c.RAIZ / "web" / "assets" / "fisica.json").read_text(encoding="utf-8"))
        self.assertEqual(nuevo, actual, "web/assets/fisica.json esta desfasado en " + str(self.distintas(nuevo, actual)) + ". " + self.AYUDA)


if __name__ == "__main__":
    unittest.main()
