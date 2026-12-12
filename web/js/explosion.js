import * as THREE from 'three';

// Piezas del kart. Cada una agrupa nodos del GLB y dice cuanto se separa al explotar:
// [nombre del nodo, desplazamiento en metros]. Ejes del kart: x adelante, y arriba,
// z lateral (+z = lado L). Los desplazamientos se calcularon con las posiciones reales
// del modelo para que ninguna pieza se solape con otra. Si cambias el modelo, ajustalos.
export const PIEZAS = {
  chasis: {
    nombre: 'Chasis tubular',
    nodos: [['Main Frame', [0, 0.12, 0]], ['Frame', [-0.15, 0.12, -0.45]], ['Front Frame', [0.40, 0.12, 0]]],
    desc: 'Estructura de tubos de acero que une todas las piezas del kart.',
    hace: 'Un kart no tiene amortiguadores ni diferencial: el chasis flexa y hace de suspensión, repartiendo el peso entre las ruedas al girar.',
    efecto: 'Más rígido: respuesta más directa, mejor con mucho agarre. Más flexible: más agarre en pista resbaladiza. No se puede cambiar aquí; se aproxima con la barra de torsión.',
    comps: ['barra_torsion'],
  },
  direccion: {
    nombre: 'Dirección delantera',
    nodos: [['Front stearing', [0, 0.12, -0.10]]],
    desc: 'Conjunto de soportes y bieletas que sujetan las ruedas delanteras.',
    hace: 'Permite girar las ruedas y fija su alineación (convergencia).',
    efecto: 'Una convergencia abierta ayuda a meter el kart en la curva; una cerrada da más estabilidad en recta.',
    comps: ['convergencia'],
  },
  suelo: {
    nombre: 'Suelo (bandeja)',
    nodos: [['Chassis floor', [0.22, 0.06, 0]]],
    desc: 'Chapa sobre la que el piloto apoya los pies.',
    hace: 'Protege al piloto de la pista y rigidiza un poco la parte delantera del chasis.',
    efecto: 'Casi no cambia el rendimiento; solo aporta algo de peso a baja altura.',
  },
  paragolpes: {
    nombre: 'Paragolpes y pontones',
    nodos: [['Bumpers', [0, 0, 0]]],
    desc: 'Protecciones de plástico rígido que rodean el kart.',
    hace: 'Absorben golpes y evitan que las ruedas de dos karts se enganchen.',
    efecto: 'Son seguridad: no cambian el tiempo por vuelta. Añaden algo de masa.',
  },
  carenado: {
    nombre: 'Carenado delantero (morro)',
    nodos: [['Front Faring', [0.60, 0.30, 0]], ['Faring fixing', [0.30, 0.25, 0.30]]],
    desc: 'Panel frontal, con su soporte, que cubre la parte delantera.',
    hace: 'Protege los pies del piloto y lleva el número de carrera; la normativa lo exige.',
    efecto: 'A estas velocidades influye muy poco en la aerodinámica.',
  },
  volante: {
    nombre: 'Volante',
    nodos: [['stearing wheel', [0.50, 0.60, 0]]],
    desc: 'Aro con el que el piloto gira las ruedas delanteras.',
    hace: 'Transmite el giro del piloto a la columna de dirección.',
    efecto: 'No cambia el tiempo; lo que cuenta es la inclinación de la columna (caster).',
  },
  columna: {
    nombre: 'Columna de dirección',
    nodos: [['Stearing colum', [0.35, 0.45, 0]]],
    desc: 'Tubo que une el volante con las ruedas delanteras.',
    hace: 'Transmite el giro. Su inclinación se relaciona con el caster, que da estabilidad en recta y carga la rueda exterior al girar.',
    efecto: 'Caster alto: más agarre delantero en curva pero menos estabilidad. Caster bajo: lo contrario.',
    comps: ['caster'],
  },
  asiento: {
    nombre: 'Asiento',
    nodos: [['seat', [-0.15, 0.40, 0]]],
    desc: 'Soporte rígido en el que va sentado el piloto.',
    hace: 'Sujeta al piloto y transmite su peso al chasis.',
    efecto: 'Su posición reparte el peso entre el eje delantero y el trasero, y con él el equilibrio de agarre. Aquí no es ajustable.',
  },
  deposito: {
    nombre: 'Depósito de gasolina',
    nodos: [['petrol container', [0.10, 0.40, 0]], ['petrol cap', [0.10, 0.58, 0]]],
    desc: 'Almacena el combustible (con su tapón).',
    hace: 'Alimenta el motor.',
    efecto: 'Su peso baja durante la carrera: el kart se aligera y cambia ligeramente el equilibrio.',
  },
  motor: {
    nombre: 'Motor',
    nodos: [['Engine', [-0.20, 0.35, 0.40]], ['Engine cap', [-0.15, 0.35, 0.70]]],
    desc: t => `Motor ${t.ciclo} de ${t.cilindrada_cc} cc, ${t.potencia_cv} cv y hasta ${t.rpm_max} rpm.`,
    hace: 'Genera la potencia que mueve el kart a través del piñón y la cadena. El 2T gira mucho más alto y rinde más por cilindrada; el 4T es más suave y duradero.',
    efecto: 'La relación potencia / peso decide la aceleración y la velocidad punta. El tamaño del motor del modelo escala con su cilindrada.',
  },
  escape: {
    nombre: 'Escape',
    nodos: [['Exaust', [-0.50, 0.25, 0]]],
    desc: 'Tubo que evacúa los gases del motor.',
    hace: 'En un 2T, la forma del escape (cámara de expansión) ayuda a que el motor rinda a muchas revoluciones.',
    efecto: 'Condiciona en qué rango de rpm entrega más potencia. No se modela por separado.',
  },
  radiador: {
    nombre: 'Radiador',
    nodos: [['Radator', [-0.05, 0.35, -0.55]], ['Radator cap', [-0.05, 0.58, -0.60]]],
    desc: 'Intercambiador que enfría el líquido refrigerante del motor.',
    hace: 'Mantiene el motor a temperatura estable.',
    efecto: 'Si el motor se calienta de más, pierde potencia. En este modelo solo lo llevan los 2T.',
  },
  pinon: {
    nombre: 'Piñón (pieza provisional)',
    nodos: [['Pinon', [-0.20, 0.50, 0.25]]],
    desc: 'Rueda dentada del motor que mueve la cadena hacia el eje trasero.',
    hace: 'Junto con la corona, fija la relación de transmisión.',
    efecto: 'Piñón grande: más velocidad punta y menos aceleración. Piñón pequeño: lo contrario.',
    comps: ['pinon'],
    nota: 'El modelo 3D original no trae piñón: esta pieza es un marcador.',
  },
  eje: {
    nombre: 'Eje trasero',
    nodos: [['Rear axil', [-0.45, 0.12, 0]]],
    desc: 'Barra de acero que une las dos ruedas traseras y recibe la potencia de la cadena.',
    hace: 'No hay diferencial: las dos ruedas giran igual, así que en curva la rueda interior se levanta o patina.',
    efecto: 'Un eje más rígido carga más la parte delantera y suelta antes la trasera; uno flexible hace lo contrario. La vía trasera cambia el reparto de agarre.',
    comps: ['eje_trasero', 'via_trasera'],
  },
  ruedas_del: {
    nombre: 'Ruedas delanteras',
    nodos: [['RuedaDel_L', [0.30, 0.12, 0.55]], ['RuedaDel_R', [0.30, 0.12, -0.55]]],
    desc: 'Llanta y neumático de las ruedas que giran con el volante.',
    hace: 'Guían el kart: su agarre decide cuánto gira al entrar en curva.',
    efecto: 'Neumático, presión y convergencia cambian el agarre delantero.',
    comps: ['neumatico', 'presion', 'convergencia'],
  },
  ruedas_tras: {
    nombre: 'Ruedas traseras',
    nodos: [['RuedaTras_L', [-0.30, 0.12, 0.55]], ['RuedaTras_R', [-0.30, 0.12, -0.55]]],
    desc: 'Llanta y neumático de las ruedas motrices, más anchas que las delanteras.',
    hace: 'Reciben la potencia y sujetan el kart al salir de la curva.',
    efecto: 'Neumático, presión y vía trasera cambian el agarre trasero y la tracción.',
    comps: ['neumatico', 'presion', 'via_trasera'],
  },
  freno: {
    nombre: 'Discos de freno delanteros',
    nodos: [['DiscoFreno_L', [0, 0, -0.18]], ['DiscoFreno_R', [0, 0, 0.18]]],
    desc: 'Discos y pinzas que frenan las ruedas delanteras.',
    hace: 'Añaden frenada en el eje delantero. De serie el kart solo frena con el eje trasero.',
    efecto: 'Más potencia de frenada y algo más de masa; si se abusa, el kart pierde estabilidad al frenar.',
    comps: ['freno'],
  },
  barra: {
    nombre: 'Barra de torsión',
    nodos: [['BarraTorsion', [0.25, 0.20, 0]]],
    desc: 'Barra transversal que se añade al chasis para ajustar su rigidez.',
    hace: 'Controla cuánto flexa el chasis en curva.',
    efecto: 'Efecto de baja confianza (es una hipótesis): mira la tabla de abajo.',
    comps: ['barra_torsion'],
  },
  lastre: {
    nombre: 'Lastre',
    nodos: [['Lastre', [-0.30, 0.20, -0.20]]],
    desc: 'Placas de plomo que se atornillan al chasis.',
    hace: 'Sirven para llegar al peso mínimo del reglamento y para ajustar el reparto de pesos.',
    efecto: 'Más peso: más lento en recta y al frenar; la estabilidad que aporta ayuda en curva.',
    comps: ['lastre'],
    nota: 'Solo se ve con "Lastre: mas" en Componentes.',
  },
};

const buscar = (k, nombre) => k.getObjectByName(nombre) || k.getObjectByName(nombre.replace(/ /g, '_'));

export class Piezas {
  constructor(defs) { this.defs = defs; this.nodos = []; this.t = 0; this.sel = null; this.kart = null; }

  // Localiza los nodos de cada pieza y calcula cuanto se mueven (en el sistema local de cada nodo)
  preparar(kart, esc = 1) {
    this.kart = kart;
    this.nodos = [];
    if (this.sel && !this.defs[this.sel]) this.sel = null;
    kart.updateMatrixWorld(true);
    const faltan = [];
    for (const [id, def] of Object.entries(this.defs)) {
      for (const [nombre, off] of def.nodos) {
        const o = buscar(kart, nombre);
        if (!o) { faltan.push(nombre); continue; }
        o.userData.parte = id;
        const w0 = o.getWorldPosition(new THREE.Vector3());
        const w1 = w0.clone().add(new THREE.Vector3(off[0], off[1], off[2]).multiplyScalar(esc));
        const p = o.parent;
        const d = p.worldToLocal(w1.clone()).sub(p.worldToLocal(w0.clone()));
        this.nodos.push({ o, base: o.position.clone(), d });
      }
    }
    console.info(`Piezas: ${this.nodos.length} nodos localizados. No encontrados: ${faltan.join(', ') || 'ninguno'}`);
    this.aplicar();
    this.elegir(this.sel);
  }

  aplicar() {
    for (const n of this.nodos) n.o.position.copy(n.base).addScaledVector(n.d, this.t);
  }

  explotar(t) { this.t = t; this.aplicar(); }

  parteDe(o) {
    for (let p = o; p; p = p.parent) if (p.userData && p.userData.parte) return p.userData.parte;
    return null;
  }

  // pieza bajo el rayo (ignora lo oculto)
  pick(rayo) {
    if (!this.kart) return null;
    for (const h of rayo.intersectObject(this.kart, true)) {
      let visible = true;
      for (let p = h.object; p; p = p.parent) if (!p.visible) { visible = false; break; }
      if (!visible) continue;
      const id = this.parteDe(h.object);
      if (id) return id;
    }
    return null;
  }

  _brillo(m, on) {
    if (!m.isMesh) return;
    if (on && !m.userData.matBase) {
      m.userData.matBase = m.material;
      m.userData.propioAntes = !!m.userData.propio;
      const c = m.material.clone();            // un clon por malla: los materiales del GLB se comparten
      if (c.emissive) { c.emissive = new THREE.Color(0xe67e22); c.emissiveIntensity = 0.55; }
      m.material = c;
      m.userData.propio = true;                // main.js libera los materiales clonados al reconstruir
    } else if (!on && m.userData.matBase) {
      m.material.dispose();
      m.material = m.userData.matBase;
      m.userData.propio = m.userData.propioAntes;
      delete m.userData.matBase;
      delete m.userData.propioAntes;
    }
  }

  // marca la pieza elegida con un brillo naranja (null = quitar)
  elegir(id) {
    this.sel = id;
    if (!this.kart) return;
    this.kart.traverse(m => this._brillo(m, false));
    if (!id) return;
    this.kart.traverse(m => { if (m.isMesh && this.parteDe(m) === id) this._brillo(m, true); });
  }
}
