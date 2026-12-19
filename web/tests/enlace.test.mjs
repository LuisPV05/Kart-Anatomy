import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { hashDeEstado, estadoDeHash } from '../js/enlace.js';

const leer = ruta => JSON.parse(fs.readFileSync(new URL(ruta, import.meta.url), 'utf8'));
const datos = leer('../assets/efectos.json'), fis = leer('../assets/fisica.json');
const base = { tipo: datos.tipos[0].id, circuito: fis.circuitos[0].id };
const valido = e => datos.tipos.some(t => t.id === e.tipo) && fis.circuitos.some(c => c.id === e.circuito) &&
  Object.entries(e.cfg).every(([c, o]) => Object.prototype.hasOwnProperty.call(datos.componentes[c], o));

test('ida y vuelta: lo que se guarda se lee igual', () => {
  const sel = { tipo: 'kc_4t', circuito: fis.circuitos[0].id, cfg: { neumatico: 'blando', pinon: 'grande', lastre: '' } };
  const e = estadoDeHash(hashDeEstado(sel), datos, fis, base);
  assert.equal(e.tipo, 'kc_4t');
  assert.equal(e.circuito, sel.circuito);
  assert.deepEqual(e.cfg, { neumatico: 'blando', pinon: 'grande' });      // lo vacio no se guarda
});

test('el enlace no lleva caracteres que puedan inyectar HTML', () => {
  const h = hashDeEstado({ tipo: 'kc_4t', circuito: base.circuito, cfg: { neumatico: 'blando' } });
  assert.doesNotMatch(h, /[<>"']/);
});

test('un hash vacio deja el estado base', () => {
  for (const h of ['', '#', undefined, null]) {
    const e = estadoDeHash(h, datos, fis, base);
    assert.deepEqual(e, { ...base, cfg: {} });
  }
});

test('valores que no existen se ignoran (tipo, circuito y opciones)', () => {
  const e = estadoDeHash('#tipo=no_existe&circ=tampoco&neumatico=ultrablando&pinon=<script>alert(1)</script>', datos, fis, base);
  assert.deepEqual(e, { ...base, cfg: {} });
});

test('nombres heredados de Object.prototype NO cuelan como opciones (constructor, __proto__...)', () => {
  const e = estadoDeHash('#neumatico=constructor&pinon=__proto__&caster=toString&lastre=hasOwnProperty&freno=valueOf', datos, fis, base);
  assert.deepEqual(e.cfg, {});
});

test('claves raras y basura no rompen nada y el estado siempre es valido', () => {
  for (const h of ['#__proto__=1&constructor=2&tipo[]=kc_4t', '#%%%&&&===&', '#tipo=', '#=&=&=', '#' + 'a=b&'.repeat(5000)]) {
    assert.ok(valido(estadoDeHash(h, datos, fis, base)), h.slice(0, 40));
  }
});

test('un enlace con varios cambios se lee entero', () => {
  const e = estadoDeHash('#tipo=mini_2t&neumatico=duro&via_trasera=ancha', datos, fis, base);
  assert.equal(e.tipo, 'mini_2t');
  assert.deepEqual(e.cfg, { neumatico: 'duro', via_trasera: 'ancha' });
});
