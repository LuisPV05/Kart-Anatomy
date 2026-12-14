import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { Cotas } from './cotas.js';
import { Piezas, PIEZAS } from './explosion.js';
import { simular, parametros, radiosDe, sectores } from './fisica.js';
import { montecarlo } from './incertidumbre.js';

const datos = await (await fetch('assets/efectos.json')).json();
const fis = await (await fetch('assets/fisica.json')).json();

const NOMBRES = { pinon: 'Piñón', neumatico: 'Neumático', eje_trasero: 'Eje trasero',
                  caster: 'Caster', convergencia: 'Convergencia', lastre: 'Lastre',
                  via_trasera: 'Vía trasera', barra_torsion: 'Barra de torsión',
                  freno: 'Freno', presion: 'Presión neumático' };
const METR = { vel_max: 'Velocidad punta', acel: 'Aceleración', agarre_del: 'Agarre delantero',
               agarre_tras: 'Agarre trasero', estabilidad: 'Estabilidad', frenada: 'Frenada' };

// ---------- escena ----------
const cont = document.getElementById('visor');
const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.setPixelRatio(devicePixelRatio);
cont.appendChild(renderer.domElement);

const scene = new THREE.Scene();
scene.background = new THREE.Color(0x0b1117);
const camera = new THREE.PerspectiveCamera(40, 1, 0.01, 50);
const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;

scene.add(new THREE.HemisphereLight(0xcfe8ff, 0x223344, 1.2));
const sol = new THREE.DirectionalLight(0xffffff, 2.2);
sol.position.set(2, 4, 3);
scene.add(sol);
scene.add(new THREE.GridHelper(6, 24, 0x2a6f8f, 0x16303d));
const cotas = new Cotas(scene, cont);
const piezas = new Piezas(PIEZAS);

function ajustar() {
  const w = cont.clientWidth, h = cont.clientHeight;
  renderer.setSize(w, h);
  cotas.ajustar(w, h);
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
}
new ResizeObserver(ajustar).observe(cont);
ajustar();

// ---------- vistas ----------
const VISTAS = { '3d': [1.8, 1.1, 2.2], lateral: [0, 0.45, 3.2], planta: [0, 3.4, 0.001],
                 frontal: [3.2, 0.45, 0], trasera: [-3.2, 0.45, 0] };
function vista(n) {
  camera.position.set(...VISTAS[n]);
  controls.target.set(0, 0.2, 0);
  controls.update();
}
document.querySelectorAll('[data-v]').forEach(b => b.onclick = () => vista(b.dataset.v));
vista('3d');

// ---------- modelos (Blender -> GLB) ----------
// Generados con kart_builder.py. El kart mira hacia +X.
const loader = new GLTFLoader();
const MODELOS = {};
for (const c of ['2t', '4t']) {
  try { MODELOS[c] = (await loader.loadAsync(`assets/models/kart_${c}.glb`)).scene; }
  catch (e) { console.error(`Falta assets/models/kart_${c}.glb`, e); }
}

// ---------- piezas extra (no vienen del .blend) ----------
const BARRA_X = 0.32, BARRA_Y = 0.16;   // posicion de la barra de torsion (m)
const GEO_BARRA = new THREE.CylinderGeometry(0.011, 0.011, 0.62, 16);
const GEO_DISCO = new THREE.CylinderGeometry(0.085, 0.085, 0.008, 32);
const MAT_BARRA = new THREE.MeshStandardMaterial({ color: 0xe67e22, metalness: 0.6, roughness: 0.35 });
const MAT_DISCO = new THREE.MeshStandardMaterial({ color: 0x9aa3ab, metalness: 0.9, roughness: 0.3 });

function construirKart(tipo, cfg) {
  const base = MODELOS[tipo.modelo || (tipo.ciclo === '4T' ? '4t' : '2t')];
  if (!base) return new THREE.Group();
  const k = base.clone(true);               // comparte geometría y materiales
  const g = n => k.getObjectByName(n);

  // Tamaño del kart y de las ruedas según el tipo
  const esc = tipo.escala || 1, sr = tipo.escala_rueda || 1;
  const p = cfg.presion === 'alta' ? 1.025 : cfg.presion === 'baja' ? 0.975 : 1;
  k.scale.setScalar(esc);
  k.position.y = (sr * p - 1) * 0.132 * esc;   // ruedas mas grandes: el chasis sube

  // Convergencia (ruedas delanteras, giro en Y)
  const toe = cfg.convergencia === 'cerrada' ? 0.12 : cfg.convergencia === 'abierta' ? -0.12 : 0;
  for (const s of ['L', 'R']) {
    const r = g('RuedaDel_' + s);
    if (r) r.rotation.y = (s === 'L' ? 1 : -1) * toe;
  }

  // Caster (inclinación de la columna)
  const col = g('Volante');
  if (col) col.rotation.z = cfg.caster === 'alto' ? 0.17 : cfg.caster === 'bajo' ? -0.17 : 0;

  // Eje trasero (grosor)
  const dv = cfg.via_trasera === 'ancha' ? 0.025 : cfg.via_trasera === 'estrecha' ? -0.025 : 0;
  for (const [s, sg] of [['L', 1], ['R', -1]]) {
    const r = g('RuedaTras_' + s);
    if (r) r.position.z += sg * dv;
  }
  const eje = g('EjeTrasero');
  if (eje) {
    const q = cfg.eje_trasero === 'rigido' ? 1.26 : cfg.eje_trasero === 'flexible' ? 0.74 : 1;
    eje.scale.set(q, q, 1 + 2 * dv / 0.98);
  }

  // Neumáticos (ancho + color de goma)
  const blando = cfg.neumatico === 'blando', duro = cfg.neumatico === 'duro';
  const f = blando ? 1.15 : duro ? 0.9 : 1;
  for (const s of ['L', 'R']) {
    for (const n of ['RuedaTras_', 'RuedaDel_']) { const r = g(n + s); if (r) r.scale.set(sr * p, sr * p, sr * f); }
  }
  const colorGoma = blando ? 0x0a0a0a : duro ? 0x2e3236 : 0x15171a;
  k.traverse(o => {
    if (o.isMesh && o.name.startsWith('Goma')) {
      o.material = o.material.clone();
      o.material.color.setHex(colorGoma);
      o.userData.propio = true;
    }
  });

  // Piñón
  const pin = g('Pinon');
  if (pin) {
    const q = cfg.pinon === 'grande' ? 1.27 : cfg.pinon === 'pequeno' ? 0.73 : 1;
    pin.scale.set(q, q, 1);
  }

  // Lastre
  const las = g('Lastre');
  if (las) las.visible = cfg.lastre === 'mas';

  // Barra de torsión
  if (cfg.barra_torsion === 'con') {
    const b = new THREE.Mesh(GEO_BARRA, MAT_BARRA);
    b.rotation.x = Math.PI / 2;
    b.position.set(BARRA_X, BARRA_Y, 0);
    b.name = 'BarraTorsion';
    k.add(b);
  }

  // Frenos delanteros: disco en la cara interior de cada rueda
  if (cfg.freno === 'delantero') {
    for (const [s, sg] of [['L', 1], ['R', -1]]) {
      const r = g('RuedaDel_' + s);
      if (!r) continue;
      const d = new THREE.Mesh(GEO_DISCO, MAT_DISCO);
      d.rotation.x = Math.PI / 2;
      d.position.z = -sg * 0.078;
      d.name = 'DiscoFreno_' + s;
      r.add(d);
    }
  }

  // Motor (escala con la cilindrada) y radiador
  const es4 = tipo.ciclo === '4T';
  const mot = g('Motor');
  if (mot) mot.scale.setScalar(Math.cbrt(tipo.cilindrada_cc / (es4 ? 270 : 125)));

  return k;
}

// ---------- estado ----------
const sel = { tipo: datos.tipos[0].id, cfg: {}, circuito: fis.circuitos[0].id };
let kart = null;

function pintarKart() {
  if (kart) {
    scene.remove(kart);
    kart.traverse(o => { if (o.userData.propio) o.material.dispose(); });   // solo lo clonado
  }
  kart = construirKart(datos.tipos.find(t => t.id === sel.tipo), sel.cfg);
  scene.add(kart);
  cotas.actualizar(kart);
  piezas.preparar(kart, datos.tipos.find(t => t.id === sel.tipo).escala || 1);
  cotas.visible($('chkCotas').checked && piezas.t < 0.02);
}

function totales() {
  const t = Object.fromEntries(datos.metricas.map(m => [m, 0]));
  for (const [c, o] of Object.entries(sel.cfg)) {
    if (!o) continue;
    for (const m of datos.metricas) t[m] += datos.componentes[c][o][m];
  }
  return t;
}

// ---------- panel ----------
const $ = id => document.getElementById(id);

$('tipo').innerHTML = datos.tipos.map(t => `<option value="${t.id}">${t.nombre}</option>`).join('');
$('tipo').onchange = ev => { sel.tipo = ev.target.value; refrescar(); };

$('componentes').innerHTML = Object.entries(datos.componentes).map(([c, ops]) =>
  `<label>${NOMBRES[c] || c}<select data-c="${c}"><option value="">Estándar</option>` +
  Object.keys(ops).map(o => `<option value="${o}">${o}</option>`).join('') + `</select></label>`
).join('');
document.querySelectorAll('[data-c]').forEach(s => s.onchange = () => { sel.cfg[s.dataset.c] = s.value; refrescar(); });

// ---------- tiempo por vuelta (modelo de fisica.js, igual que fisica.py) ----------
const RCACHE = {};
function totalesDe(cfg) {
  const t = Object.fromEntries(datos.metricas.map(m => [m, 0]));
  for (const [c, o] of Object.entries(cfg)) {
    if (!o) continue;
    for (const m of datos.metricas) t[m] += datos.componentes[c][o][m];
  }
  return t;
}

// Mapa del circuito: verde = tu setup gana tiempo ahi, rojo = lo pierde
function mapaSVG(circ, dd) {
  if (!circ.xy) return '<p class="aviso">Circuito esquemático: sin mapa.</p>';
  const xy = circ.xy, n = xy.length, W = 300, H = 200, M = 12;
  let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
  for (const [x, y] of xy) { x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); }
  const k = Math.min((W - 2 * M) / (x1 - x0), (H - 2 * M) / (y1 - y0));
  const ox = (W - k * (x1 - x0)) / 2, oy = (H - k * (y1 - y0)) / 2;
  const P = ([x, y]) => [(ox + (x - x0) * k).toFixed(1), (H - oy - (y - y0) * k).toFixed(1)];
  const paso = 8, tramos = [];
  let dmax = 0;
  for (let i = 0; i < n; i += paso) {
    let sum = 0;
    for (let j = 0; j < paso; j++) sum += dd[(i + j) % n];
    tramos.push([i, sum]);
    dmax = Math.max(dmax, Math.abs(sum));
  }
  let svg = `<svg class="mapa" viewBox="0 0 ${W} ${H}">` +
    `<polyline points="${[...xy, xy[0]].map(q => P(q).join(',')).join(' ')}" fill="none" stroke="#22313d" stroke-width="7" stroke-linejoin="round"/>`;
  for (const [i, sum] of tramos) {
    if (dmax < 1e-4 || Math.abs(sum) < dmax * 0.05) continue;
    const pts = [];
    for (let j = 0; j <= paso; j++) pts.push(P(xy[(i + j) % n]).join(','));
    svg += `<polyline points="${pts.join(' ')}" fill="none" stroke="${sum < 0 ? '#2ecc71' : '#e74c3c'}" ` +
           `stroke-opacity="${(0.3 + 0.7 * Math.min(1, Math.abs(sum) / dmax)).toFixed(2)}" stroke-width="5" stroke-linecap="round"/>`;
  }
  const [sx, sy] = P(xy[0]);
  return svg + `<circle cx="${sx}" cy="${sy}" r="4" fill="#fff"/></svg>` +
         `<p class="aviso">Verde: gana tiempo · Rojo: pierde · Punto: salida</p>`;
}

// ---------- incertidumbre del efecto (Monte Carlo, ver incertidumbre.js) ----------
let tIncert = null;

function htmlIncertidumbre(r) {
  const f = x => (x > 0 ? '+' : '') + x.toFixed(2);
  const pm = r.pMejora;
  const sinEfecto = Math.max(...r.deltas.map(Math.abs)) < 0.005;
  const [clase, texto] = sinEfecto ? ['neutro', 'Sin efecto en el tiempo']
    : pm >= 0.9 ? ['bueno', 'Mejora casi seguro']
    : pm >= 0.6 ? ['bueno', 'Probablemente mejora']
    : pm > 0.4 ? ['neutro', 'Sin diferencia clara']
    : pm > 0.1 ? ['malo', 'Probablemente empeora']
    : ['malo', 'Empeora casi seguro'];

  let histo = '';
  if (!sinEfecto) {
    const W = 300, H = 46, NB = 16;
    const lo = Math.min(...r.deltas), hi = Math.max(...r.deltas), ancho = (hi - lo) || 1;
    const cuenta = new Array(NB).fill(0);
    for (const d of r.deltas) cuenta[Math.min(NB - 1, Math.floor((d - lo) / ancho * NB))]++;
    const mx = Math.max(...cuenta), bw = W / NB;
    const barras = cuenta.map((c, i) => {
      const h = c / mx * (H - 4), centro = lo + (i + 0.5) * ancho / NB;
      return `<rect x="${(i * bw + 1).toFixed(1)}" y="${(H - h).toFixed(1)}" width="${(bw - 2).toFixed(1)}" ` +
             `height="${h.toFixed(1)}" fill="${centro < 0 ? '#2ecc71' : '#e74c3c'}" opacity=".75"/>`;
    }).join('');
    const x0 = (0 - lo) / ancho * W;
    const cero = x0 >= 0 && x0 <= W
      ? `<line x1="${x0.toFixed(1)}" y1="0" x2="${x0.toFixed(1)}" y2="${H}" stroke="#fff" stroke-dasharray="3 3"/>` : '';
    histo = `<svg class="histo" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none">${barras}${cero}</svg>` +
            `<p class="aviso">Verde: simulaciones en las que mejora · Rojo: en las que empeora</p>`;
  }
  return `<h4 class="sub">Incertidumbre del efecto · ${r.n} simulaciones</h4>` +
    `<div class="fila"><span>Cambio central</span><b>${f(r.delta)} s</b></div>` +
    `<div class="fila"><span>Rango 90 %</span><b>[${f(r.p05)}, ${f(r.p95)}] s</b></div>` +
    `<div class="fila ${clase}"><span>Probabilidad de mejorar</span><b>${Math.round(pm * 100)} %</b></div>` +
    `<p class="veredicto ${clase}">${texto}</p>` + histo +
    `<p class="aviso">Cada efecto se perturba según su confianza (alta ±15 %, media ±35 %, baja ±60 %).</p>`;
}

function programarIncertidumbre(tipo, R) {
  clearTimeout(tIncert);
  const el = $('incert');
  if (!el) return;
  if (!Object.values(sel.cfg).some(Boolean)) {
    el.innerHTML = '<p class="aviso">Cambia alguna pieza para ver la incertidumbre de su efecto.</p>';
    return;
  }
  el.innerHTML = '<p class="aviso">Calculando incertidumbre…</p>';
  const cfg = { ...sel.cfg };
  tIncert = setTimeout(() => {
    const destino = $('incert');
    if (destino) destino.innerHTML = htmlIncertidumbre(montecarlo({ datos, fis, tipo, cfg, R, n: 200 }));
  }, 120);
}

function pintarTiempo() {
  const tipo = datos.tipos.find(t => t.id === sel.tipo);
  if (!fis.tipos[tipo.id]) { $('tiempo').textContent = 'Sin datos físicos para este tipo.'; return; }
  const circ = fis.circuitos.find(c => c.id === sel.circuito);
  const R = (RCACHE[circ.id] ??= radiosDe(circ));
  const base = simular(parametros(fis, tipo, totalesDe({})), R);
  const act = simular(parametros(fis, tipo, totalesDe(sel.cfg)), R);
  const sec = sectores(base, act, R);
  const d = act.tiempo_s - base.tiempo_s;
  const clase = x => (x < -0.005 ? 'bueno' : x > 0.005 ? 'malo' : 'neutro');
  const flecha = x => (x < -0.005 ? `▲ ${x.toFixed(2)} s` : x > 0.005 ? `▼ +${x.toFixed(2)} s` : '— 0.00 s');

  // perfil de velocidad: gris = base, naranja = tu setup
  const W = 300, H = 64, n = R.length;
  const vtop = Math.max(...base.v, ...act.v);
  const linea = v => Array.from(v, (x, i) =>
    `${(i / n * W).toFixed(1)},${(H - 4 - x / vtop * (H - 8)).toFixed(1)}`).join(' ');

  $('tiempo').innerHTML =
    `<div class="fila"><span>Vuelta base</span><b>${base.tiempo_s.toFixed(2)} s</b></div>` +
    `<div class="fila ${clase(d)}"><span>Con tu setup</span><b>${act.tiempo_s.toFixed(2)} s &nbsp; ${flecha(d)}</b></div>` +
    `<div class="fila ${clase(sec.rectas)}"><span>· En rectas</span><b>${flecha(sec.rectas)}</b></div>` +
    `<div class="fila ${clase(sec.curvas)}"><span>· En curvas</span><b>${flecha(sec.curvas)}</b></div>` +
    `<p class="masa">Vel. máx ${act.vmax_kmh.toFixed(0)} km/h · media ${act.vmedia_kmh.toFixed(0)} km/h</p>` +
    `<div id="incert"></div>` +
    mapaSVG(circ, sec.dd) +
    `<svg class="perfil" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none">` +
    `<polyline points="${linea(base.v)}" fill="none" stroke="#6b7a88" stroke-width="1.2"/>` +
    `<polyline points="${linea(act.v)}" fill="none" stroke="#e67e22" stroke-width="1.4"/></svg>` +
    `<p class="aviso">${circ.xy ? 'Trazado real (OpenStreetMap), radios estimados.' : 'Circuito esquemático de ejemplo.'} ` +
    `${fis.calibrados && fis.calibrados[tipo.id] ? 'Agarre calibrado con una tanda real (' + fis.calibrados[tipo.id].tandas + '): fija el nivel, no valida el efecto de las piezas.' : 'Parámetros sin calibrar.'} ` +
    `Sirve para comparar cambios, no para predecir el cronómetro.</p>`;
  programarIncertidumbre(tipo, R);
}

$('circuito').innerHTML = fis.circuitos.map(c => `<option value="${c.id}">${c.nombre} · ${c.longitud_m} m</option>`).join('');
$('circuito').onchange = ev => { sel.circuito = ev.target.value; pintarTiempo(); guardarHash(); };

function refrescar() {
  pintarKart();
  pintarTiempo();
  const t = datos.tipos.find(x => x.id === sel.tipo);
  $('info').textContent = `${t.ciclo} · ${t.cilindrada_cc} cc · ${t.potencia_cv} cv · ${t.rpm_max} rpm · ${t.cambio} · ${t.uso}`;

  const tot = totales();
  $('efectos').innerHTML = Object.entries(METR).map(([m, nombre]) => {
    const v = tot[m];
    const clase = v > 0 ? 'bueno' : v < 0 ? 'malo' : 'neutro';
    const txt = v > 0 ? `▲ +${v}` : v < 0 ? `▼ ${v}` : '— 0';
    return `<div class="fila ${clase}"><span>${nombre}</span><b>${txt}</b>` +
           `<div class="barra"><i style="width:${Math.min(Math.abs(v) * 16, 100)}%"></i></div></div>`;
  }).join('') + `<p class="masa">Masa extra: ${tot.masa_kg > 0 ? '+' : ''}${tot.masa_kg} kg</p>`;

  $('notas').innerHTML = Object.entries(sel.cfg).filter(([, o]) => o)
    .map(([c, o]) => `<li>${NOMBRES[c] || c} ${o}: confianza ${datos.componentes[c][o].confianza}</li>`).join('');
  guardarHash();
}

// ---------- enlace al setup: el estado vive en la URL (#tipo=...&circ=...&pieza=opcion) ----------
const tiene = (obj, clave) => Object.prototype.hasOwnProperty.call(obj, clave);

function guardarHash() {
  const p = new URLSearchParams();
  p.set('tipo', sel.tipo);
  p.set('circ', sel.circuito);
  for (const [c, o] of Object.entries(sel.cfg)) if (o) p.set(c, o);
  history.replaceState(null, '', '#' + p.toString());
}

// La URL es entrada externa: solo se aceptan valores que existan en las tablas.
function aplicarHash() {
  const p = new URLSearchParams(location.hash.slice(1));
  const tipo = p.get('tipo'), circ = p.get('circ');
  if (datos.tipos.some(t => t.id === tipo)) sel.tipo = tipo;
  if (fis.circuitos.some(c => c.id === circ)) sel.circuito = circ;
  sel.cfg = {};
  for (const [c, ops] of Object.entries(datos.componentes)) {
    const o = p.get(c);
    if (o && tiene(ops, o)) sel.cfg[c] = o;
  }
  $('tipo').value = sel.tipo;
  $('circuito').value = sel.circuito;
  document.querySelectorAll('select[data-c]').forEach(s => { s.value = sel.cfg[s.dataset.c] || ''; });
}

$('enlace').onclick = async () => {
  guardarHash();
  const b = $('enlace');
  try {
    await navigator.clipboard.writeText(location.href);
    b.textContent = '¡Enlace copiado!';
  } catch (e) {
    window.prompt('Copia este enlace:', location.href);
  }
  setTimeout(() => { b.textContent = 'Copiar enlace'; }, 1800);
};

$('reiniciar').onclick = () => {
  sel.cfg = {};
  document.querySelectorAll('select[data-c]').forEach(s => { s.value = ''; });
  piezas.elegir(null);
  mostrarPieza(null);
  refrescar();
};

window.addEventListener('hashchange', () => { aplicarHash(); refrescar(); });

aplicarHash();
refrescar();

// ---------- explosion y detalle de piezas ----------
const MET_CORTO = { vel_max: 'Vel. punta', acel: 'Aceleración', agarre_del: 'Agarre del.',
                    agarre_tras: 'Agarre tras.', estabilidad: 'Estabilidad', frenada: 'Frenada', masa_kg: 'Masa' };

function chips(efecto) {
  return datos.metricas.filter(m => efecto[m]).map(m => {
    const v = efecto[m];
    const txt = m === 'masa_kg' ? `${v > 0 ? '+' : ''}${v} kg` : `${v > 0 ? '▲ +' : '▼ '}${v}`;
    const bueno = m === 'masa_kg' ? v < 0 : v > 0;
    return `<i class="${bueno ? 'bueno' : 'malo'}">${MET_CORTO[m] || m} ${txt}</i>`;
  }).join('');
}

function tablaOpciones(c) {
  const ops = datos.componentes[c];
  if (!ops) return '';
  const actual = sel.cfg[c] || '';
  const fila = (o, e) => `<button class="opc ${actual === o ? 'act' : ''}" data-comp="${c}" data-opc="${o}">` +
    `<b>${o || 'Estándar'}</b>${e ? chips(e) : '<i class="neutro">sin cambios</i>'}` +
    `${e ? `<small>confianza ${e.confianza}</small>` : ''}</button>`;
  return `<h4>${NOMBRES[c] || c}</h4>` + fila('', null) +
         Object.entries(ops).map(([o, e]) => fila(o, e)).join('');
}

function mostrarPieza(id) {
  const el = $('pieza');
  if (!id) { el.hidden = true; el.innerHTML = ''; return; }
  const p = PIEZAS[id], tipo = datos.tipos.find(t => t.id === sel.tipo);
  const txt = v => (typeof v === 'function' ? v(tipo) : v);
  el.innerHTML = `<button class="cerrar" aria-label="Cerrar">×</button><h3>${p.nombre}</h3>` +
    `<p>${txt(p.desc)}</p><h4>Qué hace</h4><p>${txt(p.hace)}</p>` +
    `<h4>Efecto en el kart</h4><p>${txt(p.efecto)}</p>` +
    (p.comps || []).map(tablaOpciones).join('') +
    (p.nota ? `<p class="aviso">${p.nota}</p>` : '');
  el.hidden = false;
}

function encuadrar() {
  const caja = new THREE.Box3().setFromObject(kart);
  const c = caja.getCenter(new THREE.Vector3());
  const r = caja.getSize(new THREE.Vector3()).length() / 2;
  const dist = r / Math.sin(THREE.MathUtils.degToRad(camera.fov / 2));
  const dir = camera.position.clone().sub(controls.target).normalize();
  controls.target.copy(c);
  camera.position.copy(c).addScaledVector(dir, dist);
  controls.update();
}

$('explosion').oninput = e => {
  piezas.explotar(e.target.value / 100);
  cotas.visible($('chkCotas').checked && piezas.t < 0.02);   // las cotas solo valen con el kart montado
};
$('explosion').onchange = () => { if (piezas.t > 0.02) encuadrar(); };
$('chkCotas').onchange = e => cotas.visible(e.target.checked && piezas.t < 0.02);

// clic en una pieza (no cuenta si el raton se arrastro para girar la camara)
const rayo = new THREE.Raycaster(), puntero = new THREE.Vector2();
let pulsado = null;
renderer.domElement.addEventListener('pointerdown', e => { pulsado = [e.clientX, e.clientY, performance.now()]; });
renderer.domElement.addEventListener('pointerup', e => {
  if (!pulsado) return;
  const mov = Math.hypot(e.clientX - pulsado[0], e.clientY - pulsado[1]), ms = performance.now() - pulsado[2];
  pulsado = null;
  if (e.button !== 0 || mov > 5 || ms > 500) return;
  const r = renderer.domElement.getBoundingClientRect();
  puntero.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
  rayo.setFromCamera(puntero, camera);
  const id = piezas.pick(rayo);
  piezas.elegir(id);
  mostrarPieza(id);
});

// botones de la tarjeta: cerrar y probar una opcion de la pieza
$('pieza').onclick = e => {
  if (e.target.closest('.cerrar')) { piezas.elegir(null); mostrarPieza(null); return; }
  const b = e.target.closest('[data-comp]');
  if (!b) return;
  const c = b.dataset.comp, o = b.dataset.opc;
  sel.cfg[c] = o;
  const s = document.querySelector(`select[data-c="${c}"]`);
  if (s) s.value = o;
  refrescar();
  mostrarPieza(piezas.sel);
};

(function bucle() {
  requestAnimationFrame(bucle);
  controls.update();
  renderer.render(scene, camera);
  cotas.render(camera);
})();