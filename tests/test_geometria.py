"""Extraccion de radios desde un trazado y trazada ideal."""
import unittest

import numpy as np
import pandas as pd

import _comun as c
import fisica as fi
import trazada_optima as tz
import trazado_osm as to

R_REAL, RECTA_REAL = 40.0, 168


def circuito_desde(xy):
    """Pasa una polilinea por el mismo proceso que el circuito real y devuelve el DataFrame (x, y, radio, sentido)."""
    xy2, R, sent, info = to.procesar(xy, to.longitud(np.vstack([xy, xy[:1]])))
    df = pd.DataFrame({"x_m": xy2[:, 0].round(1), "y_m": xy2[:, 1].round(1), "radio_m": np.round(R, 1), "sentido": sent})
    return df, info


class TestTrazado(unittest.TestCase):
    def test_unir_junta_vias_partidas(self):
        xy = c.ovalo(30, 100)
        mitad = len(xy) // 2
        cadenas = to.unir([xy[:mitad + 1], xy[mitad:]])
        self.assertEqual(len(cadenas), 1)
        self.assertTrue(to.cerrado(cadenas[0]))

    def medir(self, xy):
        largo = to.longitud(np.vstack([xy, xy[:1]]))
        _, R, sentido, info = to.procesar(xy, largo)
        k = np.where(np.isfinite(R), sentido / np.where(np.isfinite(R), R, 1), 0.0)
        radios = [float(np.nanmedian(R[(i + np.arange(n)) % len(R)])) for i, n, _ in to.curvas_de(k)]
        return radios, info, largo

    def test_ovalo_sin_ruido_se_mide_casi_exacto(self):
        radios, info, largo = self.medir(c.ovalo(R_REAL, RECTA_REAL, paso=4.0))
        self.assertEqual(len(radios), 2)
        for r in radios:
            self.assertAlmostEqual(r / R_REAL, 1.0, delta=0.03)
        self.assertEqual(info["puntos"], round(largo))

    def test_ovalo_con_ruido_realista(self):
        """Nodos cada 4 m y 0.4 m de ruido (como OpenStreetMap). Medido a mano: radios 3-6 % altos, recta ~5 % corta."""
        radios, info, _ = self.medir(c.ovalo(R_REAL, RECTA_REAL, ruido=0.4, paso=4.0))
        self.assertEqual(len(radios), 2)
        for r in radios:
            self.assertTrue(0.95 * R_REAL <= r <= 1.12 * R_REAL, f"radio medido {r:.1f} m, real {R_REAL}")
        self.assertTrue(0.85 * RECTA_REAL <= info["recta_max"] <= 1.02 * RECTA_REAL, f"recta {info['recta_max']} m")

    def test_el_sentido_de_marcha_es_el_de_mas_curvas_a_derechas(self):
        """El ovalo se recorre a izquierdas; se gira para que las curvas sean a derechas (como en Campillos)."""
        _, _, _, info = to.procesar(c.ovalo(R_REAL, RECTA_REAL, paso=4.0), 2 * RECTA_REAL + 2 * np.pi * R_REAL)
        self.assertEqual((info["derechas"], info["izquierdas"]), (2, 0))


class TestTrazadaOptima(unittest.TestCase):
    """Dos ovalos: uno suave y otro de curvas cerradas (como las horquillas de Campillos), donde los sesgos se notan mas."""

    @classmethod
    def setUpClass(cls):
        cls.tipos, cls.efectos, cls.fis, _ = fi.cargar_todo()
        cls.p = fi.parametros("kc_4t", {}, cls.tipos, cls.efectos, cls.fis)
        cls.pistas = {}
        for nombre, (r, recta) in {"suave": (30, 120), "cerrado": (12, 80)}.items():
            df, _ = circuito_desde(c.ovalo(r, recta, paso=4.0))
            xy = df[["x_m", "y_m"]].to_numpy()
            cls.pistas[nombre] = (df, xy, len(xy) / to.longitud(np.vstack([xy, xy[:1]])))

    def tiempo(self, R):
        return fi.simular(self.p, np.where(np.isnan(R), np.inf, R))["tiempo_s"]

    def radio_medio(self, R):
        return float(np.mean(R[np.isfinite(R)]))

    def test_la_trazada_respeta_el_ancho_de_la_pista(self):
        for nombre, (_, xy, _) in self.pistas.items():
            u, _ = tz.desplazamientos(xy, 4.0)
            self.assertLessEqual(np.abs(u).max(), 4.0 + 1e-9, nombre)

    def test_alfa_cero_conserva_la_longitud(self):
        """Fallo real: sin pasar a metros oficiales la central reprocesada perdia filas y salia ~1-2 % mas rapida."""
        for nombre, (df, xy, escala) in self.pistas.items():
            _, R, _ = tz.a_circuito(xy, escala)
            self.assertEqual(len(R), len(xy), f"{nombre}: la linea central reprocesada cambio de longitud")

    def test_alfa_cero_no_abre_las_curvas_de_mas(self):
        """Fallo real: suavizar la posicion dos veces abria los radios (~6 % en curvas cerradas; con el arreglo, ~4 %)."""
        df, xy, escala = self.pistas["cerrado"]
        _, R, _ = tz.a_circuito(xy, escala)
        ratio = self.radio_medio(np.where(np.isnan(R), np.inf, R)) / self.radio_medio(fi.discretizar(df))
        self.assertTrue(0.97 <= ratio <= 1.05, f"radio medio {ratio:.3f}x el de la central")

    def test_alfa_cero_da_un_tiempo_cercano_al_de_la_central(self):
        for nombre, (df, xy, escala) in self.pistas.items():
            _, R, _ = tz.a_circuito(xy, escala)
            self.assertAlmostEqual(self.tiempo(R) / self.tiempo(fi.discretizar(df)), 1.0, delta=0.015, msg=nombre)

    def test_la_trazada_ideal_es_mas_corta_y_mas_rapida(self):
        for nombre, (df, xy, escala) in self.pistas.items():
            u, N = tz.desplazamientos(xy, 4.0)
            _, R0, _ = tz.a_circuito(xy, escala)
            _, R1, _ = tz.a_circuito(xy + N * u[:, None], escala)
            self.assertLess(len(R1), len(R0), f"{nombre}: cortar curvas debe acortar la vuelta")
            self.assertLess(self.tiempo(R1), self.tiempo(R0), nombre)


if __name__ == "__main__":
    unittest.main()
