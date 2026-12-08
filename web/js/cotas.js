import * as THREE from 'three';
import { CSS2DRenderer, CSS2DObject } from 'three/addons/renderers/CSS2DRenderer.js';

const mm = v => Math.round(v * 1000) + ' mm';
const V = (x, y, z) => new THREE.Vector3(x, y, z);

export class Cotas {
  constructor(scene, cont) {
    this.scene = scene;
    this.grupo = new THREE.Group();
    scene.add(this.grupo);
    this.capa = new CSS2DRenderer();
    this.capa.domElement.className = 'cotas-capa';
    cont.appendChild(this.capa.domElement);
    this.ajustar(cont.clientWidth, cont.clientHeight);
  }

  ajustar(w, h) { this.capa.setSize(w, h); }

  visible(v) {
    this.grupo.visible = v;
    this.capa.domElement.style.display = v ? '' : 'none';
  }

  render(camera) { this.capa.render(this.scene, camera); }

  // Una cota: dos líneas de extensión + línea principal + etiqueta.
  // a y b = puntos medidos. La cota se dibuja 'off' metros hacia 'dir'.
  _cota(a, b, texto, color, dir, off) {
    const o = dir.clone().multiplyScalar(off);
    const a2 = a.clone().add(o), b2 = b.clone().add(o);
    const geo = new THREE.BufferGeometry().setFromPoints([a, a2, b, b2, a2, b2]);
    const linea = new THREE.LineSegments(geo,
      new THREE.LineBasicMaterial({ color, depthTest: false, transparent: true }));
    linea.renderOrder = 10;
    this.grupo.add(linea);

    const et = document.createElement('div');
    et.className = 'cota';
    et.textContent = texto;
    et.style.borderColor = '#' + color.toString(16).padStart(6, '0');
    const lab = new CSS2DObject(et);
    lab.position.copy(a2).lerp(b2, 0.5);
    this.grupo.add(lab);
  }

  actualizar(kart) {
    for (const o of [...this.grupo.children]) {
      this.grupo.remove(o);
      o.traverse(c => {
        if (c.geometry) c.geometry.dispose();
        if (c.material) c.material.dispose();
        if (c.element) c.element.remove();
      });
    }
    if (!kart || !kart.children.length) return;

    // Caja del kart (solo piezas visibles)
    kart.updateMatrixWorld(true);
    const caja = new THREE.Box3();
    kart.traverseVisible(o => {
      if (!o.isMesh) return;
      if (!o.geometry.boundingBox) o.geometry.computeBoundingBox();
      caja.union(o.geometry.boundingBox.clone().applyMatrix4(o.matrixWorld));
    });
    if (caja.isEmpty()) return;
    const { min, max } = caja;

    const pos = n => {
      const o = kart.getObjectByName(n);
      return o ? o.getWorldPosition(V(0, 0, 0)) : null;
    };
    const fL = pos('RuedaDel_L'), fR = pos('RuedaDel_R');
    const rL = pos('RuedaTras_L'), rR = pos('RuedaTras_R');
    const y0 = min.y + 0.01;

    // Largo total (lado +Z)
    this._cota(V(min.x, y0, max.z), V(max.x, y0, max.z),
      'Largo ' + mm(max.x - min.x), 0xffffff, V(0, 0, 1), 0.2);
    // Ancho total (atrás, en el suelo)
    this._cota(V(min.x, y0, min.z), V(min.x, y0, max.z),
      'Ancho ' + mm(max.z - min.z), 0x4fc3f7, V(-1, 0, 0), 0.35);
    // Alto total
    this._cota(V(max.x, min.y, min.z), V(max.x, max.y, min.z),
      'Alto ' + mm(max.y - min.y), 0x2ecc71, V(0, 0, -1), 0.2);

    if (fL && fR && rL && rR) {
      const lado = (a, b) => (a.z < b.z ? a : b);
      const f = lado(fL, fR), r = lado(rL, rR);
      // Batalla (entre ejes, lado -Z)
      this._cota(V(r.x, r.y, r.z), V(f.x, r.y, r.z),
        'Batalla ' + mm(Math.abs(f.x - r.x)), 0xe67e22, V(0, 0, -1), 0.3);
      // Vía delantera
      this._cota(fL, fR, 'Vía del. ' + mm(Math.abs(fL.z - fR.z)),
        0xf1c40f, V(1, 0, 0), (max.x + 0.12) - fL.x);
      // Vía trasera
      this._cota(rL, rR, 'Vía tras. ' + mm(Math.abs(rL.z - rR.z)),
        0xf1c40f, V(-1, 0, 0), rL.x - (min.x - 0.12));
    }
  }
}
