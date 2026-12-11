// Port de src/model/fisica.py. Si cambias uno, cambia el otro.
// Modelo cuasi-estacionario de vuelta: ver los supuestos en fisica.py.

// round() de Python redondea los .5 al par; Math.round no
const pyRound = x => {
  const f = Math.floor(x), d = x - f;
  return d < 0.5 ? f : d > 0.5 ? f + 1 : (f % 2 === 0 ? f : f + 1);
};

// Radio en cada metro de la vuelta (Infinity en recta)
export function discretizar(segmentos, ds = 1) {
  const R = [];
  for (const s of segmentos) {
    if (s.tipo === 'recta') {
      const n = Math.max(1, pyRound(s.longitud_m / ds));
      for (let i = 0; i < n; i++) R.push(Infinity);
    } else {
      const n = Math.max(1, pyRound(s.radio_m * s.angulo_deg * Math.PI / 180 / ds));
      for (let i = 0; i < n; i++) R.push(s.radio_m);
    }
  }
  return Float64Array.from(R);
}

// Radios de un circuito: por puntos (radios, null = recta) o por tramos (segmentos)
export function radiosDe(circ) {
  if (circ.radios) return Float64Array.from(circ.radios, r => (r === null ? Infinity : r));
  return discretizar(circ.segmentos);
}

// tot = suma de efectos de la config (vel_max, acel, agarre_del, ..., masa_kg)
export function parametros(fis, tipo, tot) {
  const c = fis.constantes, k = fis.coef, f = fis.tipos[tipo.id];
  return {
    c,
    m: f.masa_kart_kg + f.piloto_kg + tot.masa_kg,
    P: tipo.potencia_cv * 735.5 * c.ETA,
    vmax: f.vmax_kmh / 3.6 * (1 + k.vel_max * tot.vel_max),
    Fmax: f.fuerza_max_N * (1 + k.acel * tot.acel),
    mu_f: f.mu_base * (1 + k.agarre_del * tot.agarre_del),
    mu_r: f.mu_base * (1 + k.agarre_tras * tot.agarre_tras),
    kfreno: c.K_FRENO + k.frenada * tot.frenada,
    cda: f.cda_m2,
    est: 1 + k.estabilidad * tot.estabilidad,
  };
}

export function simular(p, R, ds = 1) {
  const c = p.c, m = p.m, G = c.G, n = R.length;
  const mu = (0.5 * (p.mu_f + p.mu_r) - c.K_EQUILIBRIO * Math.abs(p.mu_f - p.mu_r)) * p.est;
  const fRoll = c.CRR * m * G;
  const drag = v => 0.5 * c.RHO * p.cda * v * v;
  const circulo = (v, r) => {
    if (!isFinite(r)) return 1;
    const f = Math.min((v * v / r) / (mu * G), 1);
    return Math.sqrt(1 - f * f);
  };

  const vlim = new Float64Array(n);
  for (let i = 0; i < n; i++) {
    vlim[i] = isFinite(R[i]) ? Math.min(p.vmax, Math.sqrt(mu * G * R[i])) : p.vmax;
  }

  for (let pasada = 0; pasada < 2; pasada++) {            // frenada (hacia atras)
    for (let i = n - 1; i >= 0; i--) {
      const j = (i + 1) % n, v1 = vlim[j];
      const a = p.kfreno * mu * G * circulo(v1, R[j]) + (drag(v1) + fRoll) / m;
      vlim[i] = Math.min(vlim[i], Math.sqrt(v1 * v1 + 2 * a * ds));
    }
  }

  const v = Float64Array.from(vlim);
  for (let pasada = 0; pasada < 2; pasada++) {            // aceleracion (hacia delante)
    for (let i = 0; i < n; i++) {
      const j = (i + 1) % n, vi = v[i];
      const f = Math.min(p.Fmax, p.P / Math.max(vi, 1), p.mu_r * m * G * c.REPARTO_TRAS) * circulo(vi, R[i]);
      const a = (f - drag(vi) - fRoll) / m;
      v[j] = Math.min(vlim[j], Math.sqrt(Math.max(vi * vi + 2 * a * ds, 0)));
    }
  }

  let t = 0, vm = 0;
  const dt = new Float64Array(n);
  for (let i = 0; i < n; i++) { dt[i] = 2 * ds / (v[i] + v[(i + 1) % n]); t += dt[i]; vm = Math.max(vm, v[i]); }
  return { tiempo_s: t, v, dt, vmax_kmh: vm * 3.6, vmedia_kmh: n * ds / t * 3.6, mu_eff: mu };
}

// Donde se gana o se pierde tiempo: segundos en rectas, en curvas, y dt por metro
export function sectores(base, act, R, R_CURVA = 100) {
  let rectas = 0, curvas = 0;
  const dd = new Float64Array(R.length);
  for (let i = 0; i < R.length; i++) {
    dd[i] = act.dt[i] - base.dt[i];
    if (R[i] < R_CURVA) curvas += dd[i]; else rectas += dd[i];
  }
  return { rectas, curvas, dd };
}
