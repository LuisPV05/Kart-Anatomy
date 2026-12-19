import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { simular, parametros, radiosDe, discretizar, sectores } from '../js/fisica.js';

const leer = ruta => JSON.parse(fs.readFileSync(new URL(ruta, import.meta.url), 'utf8'));
const datos = leer('../assets/efectos.json'), fis = leer('../assets/fisica.json');
const cero = Object.fromEntries(datos.metricas.map(m => [m, 0]));
const kc = datos.tipos.find(t => t.id === 'kc_4t');
const R = radiosDe(fis.circuitos.find(c => c.id === 'circuito_ejemplo'));

test('round() de Python redondea los .5 al par: discretizar debe hacer lo mismo', () => {
  const n = longitud => discretizar([{ tipo: 'recta', longitud_m: longitud }]).length;
  assert.equal(n(2.5), 2);      // Python: round(2.5) = 2
  assert.equal(n(3.5), 4);      // Python: round(3.5) = 4
  assert.equal(n(0.4), 1);      // al menos un punto
});

test('un arco mide radio x angulo', () => {
  assert.equal(discretizar([{ tipo: 'curva', radio_m: 10, angulo_deg: 90 }]).length, 16);   // 15.7 m
});

test('el tiempo es positivo y la velocidad no supera la maxima', () => {
  const p = parametros(fis, kc, cero), r = simular(p, R);
  assert.ok(r.tiempo_s > 5);
  assert.ok(Math.max(...r.v) <= p.vmax + 1e-9);
});

test('mas agarre es mas rapido y mas masa es mas lento', () => {
  const p = parametros(fis, kc, cero), t0 = simular(p, R).tiempo_s;
  assert.ok(simular({ ...p, mu_f: p.mu_f * 1.1, mu_r: p.mu_r * 1.1 }, R).tiempo_s < t0);
  assert.ok(simular({ ...p, m: p.m * 1.1 }, R).tiempo_s > t0);
});

test('los sectores (rectas + curvas) suman la diferencia total', () => {
  const base = simular(parametros(fis, kc, cero), R);
  const act = simular(parametros(fis, kc, { ...cero, masa_kg: 5, estabilidad: 1, vel_max: -1 }), R);
  const s = sectores(base, act, R);
  assert.ok(Math.abs(s.rectas + s.curvas - (act.tiempo_s - base.tiempo_s)) < 1e-9);
});
