// Estado del visor <-> URL (#tipo=...&circ=...&pieza=opcion). Sin DOM: se puede probar con Node.
const tiene = (obj, clave) => Object.prototype.hasOwnProperty.call(obj, clave);

// Estado -> "#tipo=kc_4t&circ=...&neumatico=blando"
export function hashDeEstado(sel) {
  const p = new URLSearchParams();
  p.set('tipo', sel.tipo);
  p.set('circ', sel.circuito);
  for (const [c, o] of Object.entries(sel.cfg)) if (o) p.set(c, o);
  return '#' + p.toString();
}

// "#..." -> estado. La URL es entrada externa: solo se aceptan valores que existan en las tablas.
// Lo que falte o no sea valido se queda como en `base`.
export function estadoDeHash(hash, datos, fis, base) {
  const p = new URLSearchParams(String(hash || '').replace(/^#/, ''));
  const tipo = p.get('tipo'), circ = p.get('circ');
  const cfg = {};
  for (const [c, ops] of Object.entries(datos.componentes)) {
    const o = p.get(c);
    if (o && tiene(ops, o)) cfg[c] = o;
  }
  return {
    tipo: datos.tipos.some(t => t.id === tipo) ? tipo : base.tipo,
    circuito: fis.circuitos.some(c => c.id === circ) ? circ : base.circuito,
    cfg,
  };
}
