// Ayudante de tests/test_paridad_js.py (no es una prueba): lee casos por stdin y escribe los tiempos de fisica.js.
import fs from 'node:fs';
import { simular, parametros, radiosDe, sectores } from '../js/fisica.js';

const leer = ruta => JSON.parse(fs.readFileSync(new URL(ruta, import.meta.url), 'utf8'));
const datos = leer('../assets/efectos.json'), fis = leer('../assets/fisica.json');
const totales = cfg => {
  const t = Object.fromEntries(datos.metricas.map(m => [m, 0]));
  for (const [c, o] of Object.entries(cfg)) { if (!o) continue; for (const m of datos.metricas) t[m] += datos.componentes[c][o][m]; }
  return t;
};

const casos = JSON.parse(fs.readFileSync(0, 'utf8'));
const salida = casos.map(c => {
  const tipo = datos.tipos.find(t => t.id === c.tipo);
  const R = radiosDe(fis.circuitos.find(x => x.id === c.circuito));
  const base = simular(parametros(fis, tipo, totales({})), R);
  const act = simular(parametros(fis, tipo, totales(c.cfg)), R);
  const s = sectores(base, act, R);
  return { tiempo: act.tiempo_s, rectas: s.rectas, curvas: s.curvas };
});
console.log(JSON.stringify(salida));
