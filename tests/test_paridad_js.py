"""El modelo esta escrito dos veces (Python y JavaScript). Aqui se comprueba que dan lo mismo en todos los circuitos y tipos."""
import json
import random
import shutil
import subprocess
import unittest

import pandas as pd

import _comun as c
import fisica as fi

NODE = shutil.which("node")


@unittest.skipUnless(NODE, "Node no esta instalado: no se puede comprobar la paridad con JavaScript")
class TestParidad(unittest.TestCase):
    def test_python_y_javascript_dan_el_mismo_tiempo_y_reparto(self):
        tipos, efectos, fis, _ = fi.cargar_todo()
        comps = {k: list(g.opcion) for k, g in efectos.groupby("componente")}
        azar = random.Random(11)
        casos = []
        for f in sorted(fi.RAW.glob("circuito_*.csv")):
            for t in tipos.id:
                configs = [{}] + [{k: azar.choice(o + [""]) for k, o in comps.items()} for _ in range(4)]
                casos += [{"circuito": f.stem, "tipo": t, "cfg": cfg} for cfg in configs]

        pedido = json.dumps(casos)
        res = subprocess.run([NODE, str(c.RAIZ / "web" / "tests" / "calcular.mjs")], input=pedido, text=True,
                             capture_output=True, timeout=120)
        self.assertEqual(res.returncode, 0, res.stderr)
        js = json.loads(res.stdout)
        self.assertEqual(len(js), len(casos))

        peor = 0.0
        for caso, r in zip(casos, js):
            R = fi.discretizar(pd.read_csv(fi.RAW / f"{caso['circuito']}.csv"))
            base = fi.simular(fi.parametros(caso["tipo"], {}, tipos, efectos, fis), R)
            act = fi.simular(fi.parametros(caso["tipo"], caso["cfg"], tipos, efectos, fis), R)
            rect, curv, _ = fi.sectores(base, act, R)
            for py, valor in ((act["tiempo_s"], r["tiempo"]), (rect, r["rectas"]), (curv, r["curvas"])):
                peor = max(peor, abs(py - valor))
            self.assertAlmostEqual(act["tiempo_s"], r["tiempo"], places=6, msg=str(caso))
        self.assertLess(peor, 1e-6)


if __name__ == "__main__":
    unittest.main()
