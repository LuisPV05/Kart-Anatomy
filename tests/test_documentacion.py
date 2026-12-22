"""La documentacion no se puede desfasar del codigo sin que las pruebas lo noten."""
import re
import unittest

import _comun as c
import fisica as fi
import trazado_osm as to

DOC = c.RAIZ / "docs" / "metodologia.md"
MODULOS = {"fisica": fi, "trazado_osm": to}
FILA = re.compile(r"^\| `([a-z_]+)\.([A-Za-z_.]+)` \| ([0-9.]+) \|", re.M)


def valor_en_codigo(modulo, ruta):
    v = MODULOS[modulo]
    for parte in ruta.split("."):
        v = v[parte] if isinstance(v, dict) else getattr(v, parte)
    return v


class TestDocumentacion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.texto = DOC.read_text(encoding="utf-8")
        cls.filas = FILA.findall(cls.texto)

    def test_los_parametros_del_documento_coinciden_con_el_codigo(self):
        self.assertGreater(len(self.filas), 15, "no se encontro la tabla de parametros")
        for modulo, ruta, valor in self.filas:
            self.assertEqual(float(valor), float(valor_en_codigo(modulo, ruta)),
                             f"{modulo}.{ruta}: el documento dice {valor} y el codigo {valor_en_codigo(modulo, ruta)}")

    def test_estan_todas_las_constantes_del_modelo(self):
        esperadas = {f"fisica.{n}" for n in ("G", "RHO", "CRR", "ETA", "REPARTO_TRAS", "K_FRENO", "K_EQUILIBRIO", "R_CURVA")}
        esperadas |= {f"fisica.COEF.{k}" for k in fi.COEF} | {f"fisica.SIGMA.{k}" for k in fi.SIGMA}
        esperadas |= {f"trazado_osm.{n}" for n in ("R_RECTA", "R_MIN", "SIGMA_TRAZADO", "SIGMA_CURV", "LONG_MIN_CURVA")}
        en_doc = {f"{m}.{r}" for m, r, _ in self.filas}
        self.assertEqual(sorted(esperadas - en_doc), [], "constantes del codigo que no estan en la tabla del documento")

    def test_las_tablas_estan_bien_formadas(self):
        bloque, bloques = [], []
        for linea in self.texto.splitlines():
            if linea.startswith("|"):
                bloque.append(linea)
            elif bloque:
                bloques.append(bloque)
                bloque = []
        if bloque:
            bloques.append(bloque)
        self.assertGreater(len(bloques), 8)
        for b in bloques:
            columnas = {l.count("|") for l in b}
            self.assertEqual(len(columnas), 1, f"filas con distinto numero de columnas en la tabla que empieza por: {b[0][:60]}")

    def test_el_recuento_de_pruebas_del_documento_es_real(self):
        py = sum(len(re.findall(r"^\s+def test_\w+", f.read_text(encoding="utf-8"), re.M)) for f in (c.RAIZ / "tests").glob("test_*.py"))
        js = sum(len(re.findall(r"^test\(", f.read_text(encoding="utf-8"), re.M)) for f in (c.RAIZ / "web" / "tests").glob("*.test.mjs"))
        self.assertTrue(f"**{py} pruebas de Python**" in self.texto,
                        f"docs/metodologia.md (seccion 9) debe decir '**{py} pruebas de Python**': hay {py}")
        self.assertTrue(f"**{js} de JavaScript**" in self.texto,
                        f"docs/metodologia.md (seccion 9) debe decir '**{js} de JavaScript**': hay {js}")


if __name__ == "__main__":
    unittest.main()
