// Incertidumbre del efecto de un setup: Monte Carlo en el navegador.
// Mismo metodo que src/model/analisis.py: cada efecto de efectos.csv se perturba
// segun su confianza (fis.sigma) y se vuelve a simular la vuelta.
import { simular, parametros } from './fisica.js';

// generador con semilla: el mismo setup da siempre el mismo intervalo
function mulberry32(a) {
  return () => {
    a |= 0; a = (a + 0x6D2B79F5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
const gauss = rnd => {
  let u = 0;
  while (u === 0) u = rnd();
  return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * rnd());
};

function totalesRuido(datos, sigma, cfg, rnd) {
  const t = Object.fromEntries(datos.metricas.map(m => [m, 0]));
  for (const [c, o] of Object.entries(cfg)) {
    if (!o) continue;
    const e = datos.componentes[c][o];
    for (const m of datos.metricas) {
      let v = e[m];
      if (v !== 0) v *= 1 + sigma[e.confianza] * gauss(rnd);
      t[m] += v;
    }
  }
  return t;
}

function totales(datos, cfg) {
  const t = Object.fromEntries(datos.metricas.map(m => [m, 0]));
  for (const [c, o] of Object.entries(cfg)) {
    if (!o) continue;
    for (const m of datos.metricas) t[m] += datos.componentes[c][o][m];
  }
  return t;
}

// igual que numpy.percentile (interpolacion lineal); q entre 0 y 1
export function cuantil(ordenado, q) {
  const i = (ordenado.length - 1) * q, lo = Math.floor(i), hi = Math.ceil(i);
  return ordenado[lo] + (ordenado[hi] - ordenado[lo]) * (i - lo);
}

// Cambio de tiempo por vuelta (s) del setup frente al kart base: valor central,
// rango 90 % y probabilidad de que de verdad mejore (delta < 0).
export function montecarlo({ datos, fis, tipo, cfg, R, n = 150, semilla = 42 }) {
  const rnd = mulberry32(semilla);
  const t0 = simular(parametros(fis, tipo, totales(datos, {})), R).tiempo_s;
  const delta = simular(parametros(fis, tipo, totales(datos, cfg)), R).tiempo_s - t0;
  const deltas = [];
  for (let i = 0; i < n; i++) {
    deltas.push(simular(parametros(fis, tipo, totalesRuido(datos, fis.sigma, cfg, rnd)), R).tiempo_s - t0);
  }
  const ord = Float64Array.from(deltas).sort();
  return {
    n, delta, deltas,
    p05: cuantil(ord, 0.05), p50: cuantil(ord, 0.5), p95: cuantil(ord, 0.95),
    pMejora: deltas.filter(d => d < 0).length / n,
  };
}
