import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';

const datos = await (await fetch('assets/efectos.json')).json();

const NOMBRES = { pinon: 'Piñón', neumatico: 'Neumático', eje_trasero: 'Eje trasero',
                  caster: 'Caster', convergencia: 'Convergencia', lastre: 'Lastre' };
const METR = { vel_max: 'Velocidad punta', acel: 'Aceleración', agarre_del: 'Agarre delantero',
               agarre_tras: 'Agarre trasero', estabilidad: 'Estabilidad' };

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

function ajustar() {
  const w = cont.clientWidth, h = cont.clientHeight;
  renderer.setSize(w, h);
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

// ---------- piezas ----------
const mat = (c, m = 0.4, r = 0.5) => new THREE.MeshStandardMaterial({ color: c, metalness: m, roughness: r });

function caja(g, w, h, d, m, x, y, z, nombre = '') {
  const o = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), m);
  o.position.set(x, y, z); o.name = nombre; g.add(o); return o;
}
function cil(g, r, l, m, x, y, z, nombre = '') {   // eje a lo largo de Z
  const o = new THREE.Mesh(new THREE.CylinderGeometry(r, r, l, 32), m);
  o.rotation.x = Math.PI / 2; o.position.set(x, y, z); o.name = nombre; g.add(o); return o;
}

// El kart mira hacia +X. Unidades: metros.
function construirKart(tipo, cfg) {
  const k = new THREE.Group();
  const rojo = mat(0xc0392b, 0.5, 0.4), gris = mat(0x8a949e, 0.8, 0.35), negro = mat(0x1a1d21, 0.1, 0.9);

  // Chasis
  const ch = new THREE.Group(); ch.name = 'Chasis'; k.add(ch);
  caja(ch, 1.3, 0.035, 0.035, rojo, 0, 0.12, 0.3);
  caja(ch, 1.3, 0.035, 0.035, rojo, 0, 0.12, -0.3);
  caja(ch, 0.035, 0.035, 0.63, rojo, 0.65, 0.12, 0);
  caja(ch, 0.035, 0.035, 0.63, rojo, -0.55, 0.12, 0);
  caja(ch, 0.035, 0.035, 0.63, rojo, 0.1, 0.12, 0);
  caja(ch, 0.8, 0.015, 0.55, mat(0x333a42), 0.05, 0.1, 0, 'Suelo');
  caja(ch, 0.04, 0.07, 0.9, rojo, 0.68, 0.17, 0, 'Paragolpes');
  caja(ch, 0.25, 0.07, 0.55, rojo, 0.5, 0.17, 0, 'Morro');
  caja(ch, 0.5, 0.1, 0.1, rojo, 0.1, 0.17, 0.42, 'PodDer');
  caja(ch, 0.5, 0.1, 0.1, rojo, 0.1, 0.17, -0.42, 'PodIzq');

  // Eje trasero
  const rig = cfg.eje_trasero === 'rigido', flex = cfg.eje_trasero === 'flexible';
  cil(k, rig ? 0.034 : flex ? 0.02 : 0.027, 1.3, gris, -0.52, 0.14, 0, 'EjeTrasero');

  // Neumáticos
  const blando = cfg.neumatico === 'blando', duro = cfg.neumatico === 'duro';
  const f = blando ? 1.15 : duro ? 0.9 : 1;
  const goma = mat(blando ? 0x0a0a0a : duro ? 0x2e3236 : 0x15171a, 0, 0.95);
  for (const s of [-1, 1]) {
    cil(k, 0.14, 0.21 * f, goma, -0.52, 0.14, s * 0.6, 'RuedaTras');
    cil(k, 0.085, 0.215 * f, gris, -0.52, 0.14, s * 0.6, 'LlantaTras');
  }

  // Ruedas delanteras (convergencia)
  const toe = cfg.convergencia === 'cerrada' ? 0.12 : cfg.convergencia === 'abierta' ? -0.12 : 0;
  for (const s of [-1, 1]) {
    const p = new THREE.Group();
    p.name = 'RuedaDel';
    p.position.set(0.52, 0.13, s * 0.5);
    p.rotation.y = s * toe;
    k.add(p);
    cil(p, 0.13, 0.13 * f, goma, 0, 0, 0);
    cil(p, 0.08, 0.135 * f, gris, 0, 0, 0);
  }
  cil(k, 0.015, 1.0, gris, 0.52, 0.13, 0, 'EjeDel');

  // Columna y volante (caster)
  const ang = cfg.caster === 'alto' ? 0.55 : cfg.caster === 'bajo' ? 0.2 : 0.38;
  const col = new THREE.Group();
  col.name = 'Volante'; col.position.set(0.3, 0.12, 0); col.rotation.z = ang; k.add(col);
  const tubo = new THREE.Mesh(new THREE.CylinderGeometry(0.014, 0.014, 0.5, 16), gris);
  tubo.position.y = 0.25; col.add(tubo);
  const aro = new THREE.Mesh(new THREE.TorusGeometry(0.13, 0.014, 12, 32), negro);
  aro.rotation.x = Math.PI / 2; aro.position.y = 0.5; col.add(aro);

  // Asiento
  const asiento = mat(0x22262b, 0.1, 0.8);
  caja(k, 0.38, 0.04, 0.4, asiento, -0.2, 0.2, -0.12, 'Asiento');
  caja(k, 0.04, 0.34, 0.4, asiento, -0.4, 0.36, -0.12, 'Respaldo').rotation.z = 0.2;

  // Motor (cambia con el tipo)
  const es4 = tipo.ciclo === '4T';
  const e = Math.cbrt(tipo.cilindrada_cc / (es4 ? 270 : 125));
  const bl = es4 ? [0.3, 0.26, 0.26] : [0.2, 0.2, 0.2];
  const motor = new THREE.Group();
  motor.name = 'Motor'; motor.position.set(-0.38, 0.12, 0.27); k.add(motor);
  caja(motor, bl[0] * e, bl[1] * e, bl[2] * e, mat(0x5b6670, 0.7, 0.4), 0, bl[1] * e / 2 + 0.03, 0, 'Bloque');
  if (es4) {
    caja(motor, 0.14 * e, 0.1 * e, 0.2 * e, rojo, 0, bl[1] * e + 0.08, 0, 'Culata');
  } else {
    const cono = new THREE.Mesh(new THREE.ConeGeometry(0.07, 0.55, 24), mat(0xb8bec4, 0.9, 0.3));
    cono.rotation.z = -Math.PI / 2;
    cono.position.set(0.28 + 0.1 * e - 0.1, 0.1, 0);   // relativo al motor
    cono.name = 'Escape';
    motor.add(cono);
  }
  if (tipo.cambio.includes('marchas')) caja(k, 0.04, 0.22, 0.3, mat(0x2c3e50), 0.43, 0.26, 0, 'Radiador');

  // Piñón y corona
  const rp = cfg.pinon === 'grande' ? 0.042 : cfg.pinon === 'pequeno' ? 0.024 : 0.033;
  cil(k, rp, 0.03, mat(0xe67e22, 0.8, 0.3), -0.38, 0.17, 0.46, 'Pinon');
  cil(k, 0.09, 0.03, gris, -0.52, 0.14, 0.46, 'Corona');

  // Lastre
  if (cfg.lastre === 'mas') caja(k, 0.28, 0.07, 0.28, mat(0xe67e22, 0.6, 0.5), -0.12, 0.15, -0.12, 'Lastre');

  return k;
}

// ---------- estado ----------
const sel = { tipo: datos.tipos[0].id, cfg: {} };
let kart = null;

function pintarKart() {
  if (kart) {
    scene.remove(kart);
    kart.traverse(o => { if (o.geometry) o.geometry.dispose(); if (o.material) o.material.dispose(); });
  }
  kart = construirKart(datos.tipos.find(t => t.id === sel.tipo), sel.cfg);
  scene.add(kart);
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

function refrescar() {
  pintarKart();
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
}

refrescar();

(function bucle() {
  requestAnimationFrame(bucle);
  controls.update();
  renderer.render(scene, camera);
})();
