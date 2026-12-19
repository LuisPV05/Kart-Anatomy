import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { radiosDe } from '../js/fisica.js';
import { montecarlo, cuantil } from '../js/incertidumbre.js';

const leer = ruta => JSON.parse(fs.readFileSync(new URL(ruta, import.meta.url), 'utf8'));
const datos = leer('../assets/efectos.json'), fis = leer('../assets/fisica.json');
const tipo = datos.tipos.find(t => t.id === 'x30_2t');
const R = radiosDe(fis.circuitos.find(c => c.id === 'circuito_ejemplo'));
const mc = cfg => montecarlo({ datos, fis, tipo, cfg, R, n: 200 });

test('cuantil coincide con numpy.percentile', () => {
  const v = [1, 2, 3, 4, 5];
  assert.equal(cuantil(v, 0.5), 3);
  assert.ok(Math.abs(cuantil(v, 0.05) - 1.2) < 1e-12);
  assert.ok(Math.abs(cuantil(v, 0.95) - 4.8) < 1e-12);
});

test('con semilla fija el resultado es siempre el mismo, y con otra semilla cambia', () => {
  const a = mc({ neumatico: 'blando' }), b = mc({ neumatico: 'blando' });
  assert.deepEqual(a.deltas, b.deltas);
  const c = montecarlo({ datos, fis, tipo, cfg: { neumatico: 'blando' }, R, n: 200, semilla: 7 });
  assert.notDeepEqual(a.deltas, c.deltas);
});

test('los cuantiles estan ordenados y hay n simulaciones', () => {
  const r = mc({ lastre: 'mas' });
  assert.equal(r.deltas.length, 200);
  assert.ok(r.p05 <= r.p50 && r.p50 <= r.p95);
  assert.ok(r.pMejora >= 0 && r.pMejora <= 1);
});

test('un cambio claramente bueno mejora casi seguro y uno claramente malo empeora casi seguro', () => {
  assert.ok(mc({ neumatico: 'blando' }).pMejora > 0.95);
  assert.ok(mc({ neumatico: 'duro' }).pMejora < 0.05);
});

test('sin ningun cambio no hay efecto ni incertidumbre', () => {
  const r = mc({});
  assert.equal(r.delta, 0);
  assert.ok(r.deltas.every(d => d === 0));
});
