'use strict';
/* Copa de España 2ª División · Castalia. Lee datos.json (lo genera copa/motor/build_web.py). */
const RAW = 'https://raw.githubusercontent.com/n4ch0p0/n4ch0p0.github.io/main/copa/datos.json';
const DIAS = ['Dom', 'Lun', 'Mar', 'Mié', 'Jue', 'Vie', 'Sáb'];
const FEDN = { AND: 'AND', ARA: 'ARA', CAN: 'CAN', CYL: 'CYL', CAT: 'CAT', CV: 'CV', GAL: 'GAL', MAD: 'MAD', MUR: 'MUR', PVN: 'PVN' };
const KIND = { R: 'resultado', I: 'inscripción', T: 'otra temporada', E: 'mejor marca (cambio de alineación o inscrito sin marca)' };
const LIMITE = { 1: 'Sáb 19/12 antes de las 15:30', 2: 'Dom 20/12 antes de las 8:30', 3: 'Dom 20/12 antes de las 15:00' };
let D = null;
let tab = 'nadadores';
let showAll = false;
let showAllP = false;

const $ = (s, el = document) => el.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const cs = t => Math.round(t * 100);

function fmt(t) {
  if (t == null) return '—';
  const c = cs(t), m = Math.floor(c / 6000), s = (c - m * 6000) / 100;
  return m ? `${m}:${s.toFixed(2).padStart(5, '0')}` : s.toFixed(2);
}
/* El teclado numérico del móvil no tiene «:», así que se aceptan también 1.55.30, 1,55,30, 1 55 30 y solo cifras
   como en un cronómetro (15530 = 1:55.30, 2434 = 24.34). Con dos cifras o menos sin separador son segundos. */
function parseT(x) {
  x = (x || '').trim();
  if (!x) return null;
  const p = x.split(/[^0-9]+/).filter(Boolean);
  if (!p.length || p.length > 3) return null;
  let m = 0, s = 0, c = 0;
  if (p.length === 3) { m = +p[0]; s = +p[1]; c = +('0.' + p[2]); }
  else if (p.length === 2) {
    if (/[:']/.test(x)) { m = +p[0]; s = +p[1]; }   // 1:55 → 1:55.00
    else { s = +p[0]; c = +('0.' + p[1]); }        // 55.30 o 55,30
  } else if (p[0].length >= 3) {                   // solo cifras: las 2 últimas son centésimas
    const d = p[0]; c = +d.slice(-2) / 100; s = +d.slice(-4, -2); m = +(d.slice(0, -4) || 0);
  } else s = +p[0];
  if ((m > 0 && s >= 60) || !Number.isFinite(m + s + c)) return null;
  return Math.round((m * 60 + s + c) * 100) / 100;
}
function ptsPlace(p, rel) {
  if (rel) return p > 32 ? 0 : ({ 1: 134, 2: 128, 3: 124 }[p] ?? 130 - 2 * p);
  return p > 64 ? 0 : ({ 1: 67, 2: 64, 3: 62 }[p] ?? 65 - p);
}
/* puesto y puntos que daría el tiempo t frente al campo nacional (sin Castalia) */
function placeFor(field, t, rel) {
  let better = 0, ties = 0;
  for (const f of field) { if (cs(f[0]) < cs(t)) better++; else if (cs(f[0]) === cs(t)) ties++; }
  const p = better + 1;
  let s = 0;
  for (let q = p; q <= p + ties; q++) s += ptsPlace(q, rel);
  return { place: p, pts: s / (ties + 1) };
}
const ptsTxt = v => (Math.round(v * 10) / 10).toLocaleString('es-ES');
function dia(f) {
  if (!f) return '';
  const [d, m, y] = f.split('/').map(Number);
  return `${DIAS[new Date(y, m - 1, d).getDay()]} ${d}/${m}`;
}
function hace(iso) {
  const min = Math.round((Date.now() - new Date(iso).getTime()) / 60000);
  if (min < 1) return 'ahora mismo';
  if (min < 60) return `hace ${min} min`;
  const h = Math.floor(min / 60);
  return h < 48 ? `hace ${h} h` : `hace ${Math.floor(h / 24)} días`;
}
const prog = n => D.programa.find(p => p.prueba === n);
const progIdx = n => D.programa.findIndex(p => p.prueba === n);
const niceName = n => n || '';

/* ------------------------------------------------------------------ C. Valenciana en directo, desde el navegador
   Desde los servidores de GitHub la API de natacion.app (live.swimrankings.net) devuelve un control anti-bots en vez de
   los datos, así que los resultados de nuestra fase se leen aquí, desde el navegador de quien mira la web (como hace la
   propia natacion.app), y se recalcula la clasificación igual que en build_web.py. */
const LSR_STROKE = { 1: 'FR', 2: 'BK', 3: 'BR', 4: 'FLY', 5: 'IM' };
const LV = { ev: null, ath: null, st: {}, res: {}, at: null, firma: '' };
const normTxt = s => String(s ?? '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toUpperCase().replace(/[^A-Z0-9]+/g, ' ').trim();
const getJ = u => fetch(u, { cache: 'no-store' }).then(r => { if (!r.ok) throw new Error(r.status); return r.json(); });
function apiT(x) {
  const m = /^(?:(\d+):)?(\d{1,2})[.,](\d{2})$/.exec(String(x || '').trim());
  return m ? Math.round(((+m[1] || 0) * 60 + +m[2] + +m[3] / 100) * 100) / 100 : null;
}
async function fetchLive(cfg) {
  const ses = await getJ(cfg.api + 'eventsBySession.json');
  if (!LV.ev) LV.ev = await getJ(cfg.api + 'events.json');
  if (!LV.ath) LV.ath = await getJ(cfg.api + 'athletes.json').catch(() => []);
  const st = {};
  (ses.sessions || []).forEach(s => (s.events || []).forEach(e => { st[e.id] = { s: +e.status || 0, fin: +e.status >= 5 || !!e.official }; }));
  // pruebas masculinas empezadas o terminadas; las que ya estaban terminadas y leídas no se vuelven a pedir
  const todo = Object.values(LV.ev).filter(e => e && e.distance && String(e.gender) === '1' && st[e.id] && st[e.id].s >= 3
    && !(LV.st[e.id] && LV.st[e.id].fin && LV.res[e.id]));
  await Promise.all(todo.map(e => getJ(`${cfg.api}results/${e.id}.json`).then(j => { LV.res[e.id] = j; }).catch(() => null)));
  LV.st = st;
  LV.at = new Date();
}
function liveRows(cfg) {
  const ath = {};
  (Array.isArray(LV.ath) ? LV.ath : []).forEach(a => { ath[a.id] = a; });
  const out = [];
  for (const [id, R] of Object.entries(LV.res)) {
    const e = LV.ev[id];
    const m = e && /^(?:(\d) x )?(\d+)m$/.exec(String(e.distance || '').trim());
    if (!m || !LSR_STROKE[e.stroke] || String(e.gender) !== '1') continue;
    const ev = (m[1] ? m[1] + 'x' : '') + m[2] + LSR_STROKE[e.stroke], rel = !!e.isrelay;
    const fin = !!(LV.st[id] && LV.st[id].fin);
    for (const ag of R.agegroups || []) for (const r of ag.results || []) {
      const t = apiT(r.swimtime);
      if (t == null || !(+r.place > 0) || /^(DSQ|DNS|DNF|DQ)$/.test(r.qualcode || '')) continue;
      // en los relevos no viene clubname: el club va en nametext con el número de equipo («Cst-Cst Costa Azahar 14»)
      const club = cfg.clubes[normTxt(String(r.clubname || (rel ? r.nametext : '') || '').replace(/\s+\d+$/, ''))];
      if (!club) continue;
      let who = null;
      if (!rel) {
        const a = ath[r.athleteid], k = a ? normTxt(a.lastname) : '';
        who = cfg.castalia[k] || Object.entries(cfg.castalia).map(([kk, v]) => (` ${normTxt(r.nametext)}`.endsWith(` ${kk}`) ? v : null)).find(Boolean) || null;
      }
      out.push({ ev, rel, club, t, fin, who });
    }
  }
  return out;
}
/* puntos de las pruebas evs con el campo nacional + Castalia (2 por club, 1 relevo; empates a partes iguales);
   con marca, apunta también puesto y puntos en las filas de Castalia */
function puntua(X, evs, marca) {
  const tot = {}, real = {}, kinds = {}, n = {}, KN = { R: 'result', I: 'entry', T: 'proxy', E: 'estimate' };
  X.ranking.forEach(r => { tot[r.club] = 0; real[r.club] = 0; kinds[r.club] = {}; n[r.club] = 0; });
  for (const ev of evs) {
    const rel = X.relevos_ev.includes(ev);
    const E = (X.campo[ev] || []).map(f => ({ t: f[0], club: f[1], k: f[3] })).concat(X.castalia.filter(e => e.ev === ev)
      .map(e => ({ t: e.t, club: X.club, k: e.tipo === 'result' ? 'R' : e.tipo === 'estimate' ? 'E' : 'I', row: e })));
    E.sort((a, b) => cs(a.t) - cs(b.t));
    for (let i = 0; i < E.length;) {
      let j = i, s = 0;
      while (j < E.length && cs(E[j].t) === cs(E[i].t)) j++;
      for (let q = i + 1; q <= j; q++) s += ptsPlace(q, rel);
      const pts = s / (j - i);
      for (const e of E.slice(i, j)) {
        tot[e.club] = (tot[e.club] || 0) + pts;
        if (e.k === 'R') real[e.club] = (real[e.club] || 0) + pts;
        const kd = (kinds[e.club] = kinds[e.club] || {});
        kd[KN[e.k]] = (kd[KN[e.k]] || 0) + 1;
        n[e.club] = (n[e.club] || 0) + 1;
        if (marca && e.row) { e.row.puesto = i + 1; e.row.pts = pts; }
      }
      i = j;
    }
  }
  return { tot, real, kinds, n };
}
const r1 = v => Math.round((v || 0) * 10) / 10;
const porPuntos = (a, b) => b.pts - a.pts || (a.club < b.club ? -1 : a.club > b.club ? 1 : 0);
function rescore(X) {
  const { tot, real, kinds } = puntua(X, X.orden, true);
  X.ranking = X.ranking.map(r => ({ ...r, pts: r1(tot[r.club]), reales: r1(real[r.club]), datos: kinds[r.club] || {} })).sort(porPuntos);
}
/* clasificación contando solo las pruebas que ya se han nadado en nuestra fase (Castellón) */
function rankingParcial(X) {
  const hechas = new Set(X.cv_hechas || []);
  X.castalia.forEach(e => { if (e.tipo === 'result') hechas.add(e.ev); });
  const evs = X.orden.filter(ev => hechas.has(ev));
  if (!evs.length) return null;
  const { tot, real, n } = puntua(X, evs, false);
  const R = X.ranking.filter(r => n[r.club]).map(r => ({ club: r.club, fed: r.fed, pts: r1(tot[r.club]), reales: r1(real[r.club]) })).sort(porPuntos);
  return { evs, R };
}
/* clasificación solo con resultados oficiales (ninguna marca de inscripción ni estimación). Los empates a puntos se
   deciden por el número de primeros puestos, luego de segundos, etc. (normativa): se cuentan 1º, 2º y 3º */
function rankingOficial(X) {
  const Y = { ...X, campo: {}, castalia: X.castalia.filter(e => e.tipo === 'result').map(e => ({ ...e })) };
  for (const ev of X.orden) Y.campo[ev] = (X.campo[ev] || []).filter(f => f[3] === 'R');
  const { tot, n } = puntua(Y, X.orden, true);
  const med = {};
  for (const ev of X.orden) {
    tablaPrueba(Y, ev).forEach(f => { if (f.puesto <= 3) (med[f.club] = med[f.club] || [0, 0, 0])[f.puesto - 1]++; });
  }
  const R = X.ranking.filter(r => n[r.club]).map(r => ({ club: r.club, fed: r.fed, pts: r1(tot[r.club]), med: med[r.club] || [0, 0, 0] }))
    .sort((a, b) => b.pts - a.pts || b.med[0] - a.med[0] || b.med[1] - a.med[1] || b.med[2] - a.med[2] || (a.club < b.club ? -1 : 1));
  const sinResultado = X.orden.reduce((a, ev) => a + (X.campo[ev] || []).filter(f => f[3] !== 'R').length, 0)
    + X.castalia.filter(e => e.tipo !== 'result').length;
  return { R, Y, sinResultado };
}
/* resultados de una prueba a nivel nacional (2 por club, 1 relevo): puesto (con empates), tiempo, club y puntos */
function tablaPrueba(X, ev) {
  const rel = X.relevos_ev.includes(ev);
  const E = (X.campo[ev] || []).map(f => ({ t: f[0], club: f[1], fed: f[2], k: f[3] }))
    .concat(X.castalia.filter(e => e.ev === ev).map(e => ({ t: e.t, club: X.club, fed: 'CV', k: e.tipo === 'result' ? 'R' : 'I', nadador: e.nadador })));
  E.sort((a, b) => cs(a.t) - cs(b.t) || (a.club < b.club ? -1 : 1));
  for (let i = 0; i < E.length;) {
    let j = i, s = 0;
    while (j < E.length && cs(E[j].t) === cs(E[i].t)) j++;
    for (let q = i + 1; q <= j; q++) s += ptsPlace(q, rel);
    for (let q = i; q < j; q++) { E[q].puesto = i + 1; E[q].pts = s / (j - i); E[q].empate = j - i > 1; }
    i = j;
  }
  return E;
}
/* aplica a una copia de los datos lo leído de natacion.app */
function withLive(base) {
  const cfg = base.cv_live;
  if (!cfg || !LV.at) return base;
  const X = JSON.parse(JSON.stringify(base));
  const g = {};
  liveRows(cfg).forEach(r => { (g[r.ev + '|' + r.club] = g[r.ev + '|' + r.club] || []).push(r); });
  const evs = new Set(), mine = {}, hechas = new Set();
  for (const [k, L] of Object.entries(g)) {
    const [ev, club] = k.split('|');
    // prueba en marcha: el club solo entra cuando han nadado todos sus inscritos (si no, se perdería su estimación)
    if (L.some(r => r.fin)) hechas.add(ev);
    if (!L.every(r => r.fin) && L.length < (cfg.esperados[k] || 0)) continue;
    evs.add(ev);
    L.sort((a, b) => a.t - b.t);
    const top = L.slice(0, L[0].rel ? 1 : 2);
    if (club === X.club) {
      mine[ev] = top;
      X.castalia = X.castalia.filter(e => e.ev !== ev).concat(top.map(r => ({ ev, nombre: X.eventos[ev], relevo: r.rel,
        nadador: r.rel ? null : (r.who ? r.who.nombre : 'Castalia'), t: r.t, puesto: 0, pts: 0, tipo: 'result', _who: r.who })));
    } else {
      X.campo[ev] = (X.campo[ev] || []).filter(f => f[1] !== club).concat(top.map(r => [r.t, club, 'CV', 'R'])).sort((a, b) => a[0] - b[0]);
    }
  }
  // prueba ya terminada: los clubes de la C. Valenciana sin resultado en ella (descalificados, bajas) no puntúan;
  // se les quita la marca de inscripción que traía el servidor
  for (const ev of hechas) {
    const con = new Set(Object.keys(g).filter(k => k.split('|')[0] === ev).map(k => k.split('|')[1]));
    const n0 = (X.campo[ev] || []).length;
    X.campo[ev] = (X.campo[ev] || []).filter(f => !(f[2] === 'CV' && f[3] !== 'R' && !con.has(f[1])));
    if (X.campo[ev].length !== n0) evs.add(ev);
    if (!con.has(X.club) && X.castalia.some(e => e.ev === ev && e.tipo !== 'result')) {
      X.castalia = X.castalia.filter(e => !(e.ev === ev && e.tipo !== 'result'));
      mine[ev] = [];
      evs.add(ev);
    }
  }
  if (!evs.size) return base;
  rescore(X);
  const res = e => ({ t: e.t, puesto: e.puesto, pts: e.pts });
  X.nadadores.forEach(s => s.pruebas.forEach(x => {
    const e = X.castalia.find(c => c.ev === x.ev && !c.relevo && c._who && c._who.id === s.id);
    if (e) x.resultado = res(e);
    else if (mine[x.ev]) x.resultado = null;   // la prueba ya está nadada y no puntúa (o no salió)
  }));
  X.relevos.forEach(r => { const e = X.castalia.find(c => c.ev === r.ev && c.relevo); if (e && mine[r.ev]) r.resultado = res(e); });
  X.federaciones.forEach(f => { if (f.fed === 'CV') { f.con_resultados = Math.max(f.con_resultados || 0, evs.size); f.directo = cfg.web; } });
  X.castalia.forEach(e => { delete e._who; });
  X.vivo_cv = LV.at.toISOString();
  X.cv_hechas = X.orden.filter(ev => hechas.has(ev));
  return X;
}

/* ------------------------------------------------------------------ carga */
let BASE = null;
async function load() {
  const urls = [location.hostname.endsWith('github.io') ? RAW : null, 'datos.json'].filter(Boolean);
  const got = await Promise.all(urls.map(u => fetch(`${u}?t=${Date.now()}`, { cache: 'no-store' })
    .then(r => (r.ok ? r.json() : null)).catch(() => null)));
  const best = got.filter(Boolean).sort((a, b) => (b.generado || '').localeCompare(a.generado || ''))[0] || BASE;
  if (!best) { $('#estado').textContent = 'No se han podido cargar los datos. Vuelve a intentarlo en un momento.'; return; }
  BASE = best;
  if (best.cv_live) {
    try { await fetchLive(best.cv_live); } catch (e) { /* si natacion.app no responde, se queda lo del servidor */ }
  }
  const firma = best.generado + '|' + JSON.stringify(LV.st) + '|' + Object.keys(LV.res).length;
  const changed = !D || firma !== LV.firma;
  LV.firma = firma;
  D = withLive(best);
  if (changed) render(); else estado();
}
function estado() {
  const n = D.federaciones.reduce((a, f) => a + (f.con_resultados || 0), 0);
  const t = new Date(D.generado);
  const vivo = D.vivo_cv ? ` · C. Valenciana en directo desde natacion.app (${new Date(D.vivo_cv).toLocaleTimeString('es-ES', { hour: '2-digit', minute: '2-digit' })})` : '';
  if (D.final) {
    $('#estado').innerHTML = `<b>Copa terminada:</b> resultados finales de las ${D.federaciones.length} fases (${n} pruebas con resultados),
      guardados el ${t.toLocaleDateString('es-ES', { day: 'numeric', month: 'numeric' })} a las
      ${t.toLocaleTimeString('es-ES', { hour: '2-digit', minute: '2-digit' })}. Ya no cambian.`;
    return;
  }
  $('#estado').innerHTML = `Datos de las ${t.toLocaleTimeString('es-ES', { hour: '2-digit', minute: '2-digit' })} del
    ${t.toLocaleDateString('es-ES', { day: 'numeric', month: 'numeric' })} (${hace(D.generado)}) · ${n} pruebas ya con resultados en España${vivo}
    · se actualiza sola cada minuto`;
}
function render() {
  estado();
  renderNadadores();
  renderDirecto();
  renderEquipo();
  renderResultados();
  $('#fuentes').innerHTML = `Fuentes: <a href="${esc(D.fuentes.series)}">series</a>, <a href="${esc(D.fuentes.horario)}">horario</a> e
    <a href="${esc(D.fuentes.inscritos)}">inscritos</a> de la FNCV · <a href="${esc(D.minimas_url)}">mínimas RFEN</a> ·
    resultados de las federaciones y de live.swimrankings.net.`;
}

/* ------------------------------------------------------------------ nadadores */
function selected() {
  const h = decodeURIComponent((location.hash.match(/n=([^&]+)/) || [])[1] || '');
  return h || localStorage.getItem('copa_nadador') || '';
}
function renderNadadores() {
  const el = $('#nadadores');
  const sel = selected();
  const chips = D.nadadores.map(s => `<button class="chip" data-n="${esc(s.id)}" aria-pressed="${s.id === sel}">${esc(s.nombre)}</button>`).join('')
    + `<button class="chip" data-n="relevos" aria-pressed="${sel === 'relevos'}">Relevos</button>`;
  let body = '';
  const s = D.nadadores.find(x => x.id === sel);
  if (s) {
    const pr = [...s.pruebas].sort((a, b) => progIdx(a.prueba) - progIdx(b.prueba));
    body = `<div class="card"><h2>${esc(s.nombre)}</h2>
      <div class="muted">${esc(D.categorias[s.categoria] || s.categoria)} · ${pr.length} prueba${pr.length > 1 ? 's' : ''}</div>
      <div class="muted small" style="margin-top:6px">Mínimas: tabla "B" (piscina de 25 m) del Campeonato de España Open/Junior P50
      (Sabadell, marzo de 2027), plazo hasta el 14/02/2027. La Copa es en 25 m con crono electrónico: lo que nades aquí vale para la mínima.</div></div>`
      + pr.map(x => evCard(x, false)).join('');
  } else if (sel === 'relevos') {
    body = [...D.relevos].sort((a, b) => progIdx(a.prueba) - progIdx(b.prueba)).map(x => evCard(x, true)).join('');
  } else {
    body = `<div class="card"><h2>Elige tu nombre</h2><p class="muted">Verás tus series y calles, tu mejor marca, la mínima de tu
      categoría para el Campeonato de España y lo que ya se ha nadado en el resto de España en cada una de tus pruebas.</p></div>`;
  }
  el.innerHTML = `<div class="chips">${chips}</div>${body}`;
  el.querySelectorAll('.chip').forEach(b => b.onclick = () => {
    localStorage.setItem('copa_nadador', b.dataset.n);
    history.replaceState(null, '', `#n=${encodeURIComponent(b.dataset.n)}`);
    renderNadadores();
    window.scrollTo({ top: 0 });
  });
  el.querySelectorAll('.whatif input').forEach(inp => inp.oninput = () => {
    const t = parseT(inp.value), out = inp.parentElement.querySelector('output');
    if (t == null) { out.textContent = ''; return; }
    const r = placeFor(D.campo[inp.dataset.ev] || [], t, inp.dataset.rel === '1');
    const rc = +inp.dataset.rec || 0, ra = +inp.dataset.recabs || 0;
    const rec = ra && t < ra ? ' · <b class="ok">¡récord absoluto del club!</b>'
      : rc && t < rc ? ` · <b class="ok">¡récord del club (${esc(inp.dataset.reccat)})!</b>` : '';
    out.innerHTML = `<span class="t">${fmt(t)}</span> → <b>${r.place}º</b> nacional · <b>${ptsTxt(r.pts)} pts</b>${rec}`;
  });
}

/* récord del club (25 m) de la categoría del nadador (y el absoluto si es de una categoría de edad) */
function recBox(x, ref, rel) {
  const r = x.record;
  if (!r) return '';
  const cat = r.cat === 'Absoluto' ? 'absoluto' : r.cat;
  const who = rec => `${esc(rec.nombres ? rec.nombres.join(' · ') : rec.nombre)} · ${esc((rec.fecha || '').slice(-4))}`;
  const man = rec => rec.manual ? ' <span class="muted small">(crono manual)</span>' : '';
  let st = '';
  if (r.tuyo) st = '<span class="ok">¡Es tuyo!</span>';
  else if (ref != null) {
    const b = x.mejor, conv = !rel && ((b && /50 m/.test(b.fuente || '')) || (x.insc_piscina === '50m' && (!b || b.t === x.insc25)));
    const d = ref - r.t, q = rel ? 'La marca de inscripción' : conv ? 'Tu mejor marca (pasada de 50 a 25 m)' : 'Tu mejor marca';
    st = d < 0 ? `<span class="ok">${q} ya lo mejora (${fmt(-d)} s)</span>` : `<span class="muted">${q} está a ${fmt(d)} s</span>`;
  }
  const a = x.record_abs;
  return `<div class="stat rec"><div class="k">Récord del club · ${esc(cat)} (25 m)</div>
    <div class="v">${fmt(r.t)}${man(r)}</div><div class="d">${who(r)}</div>${st ? `<div class="d">${st}</div>` : ''}
    ${a ? `<div class="d muted">Absoluto: ${fmt(a.t)}${a.manual ? ' (manual)' : ''} · ${who(a)}${a.tuyo ? ' · ¡es tuyo!' : ''}</div>` : ''}</div>`;
}

function evCard(x, rel) {
  const p = prog(x.prueba) || {};
  const field = D.campo[x.ev] || [];
  const name = D.eventos[x.ev] || x.ev;
  const best = rel ? null : x.mejor;
  const insc25 = rel ? x.insc : x.insc25;
  const heat = (p.series || [])[x.serie - 1];
  let h = `<div class="card"><div class="ev-head"><div>
      <p class="ev-name">${esc(name)}</p>
      <div class="when">${dia(p.fecha)} · ${esc(p.hora || '')} · sesión ${p.sesion || ''} · prueba ${x.prueba}</div></div>
      <div class="lane"><b>Calle ${x.calle}</b><span>Serie ${x.serie} de ${x.series}</span></div></div>`;
  if (x.sustituye && !x.resultado) {
    const si = x.sustituye;
    h += `<div class="banner warn"><b>Cambio:</b> entras por ${esc(si.nombre)} y nadas en su serie y calle. El club lo presenta
      ${esc(LIMITE[si.sesion] || 'antes de la sesión')}.</div>`;
  }
  if (x.resultado) {
    h += `<div class="banner ok">Resultado: ${fmt(x.resultado.t)} · ${x.resultado.puesto}º de España · ${ptsTxt(x.resultado.pts)} puntos</div>`;
  }
  // marcas
  const insTxt = x.sustituye ? '—' : x.insc == null ? 'Sin marca' : fmt(x.insc) + (x.insc_piscina === '50m' ? ' <span class="muted small">(50 m)</span>' : '');
  h += `<div class="grid"><div class="stat"><div class="k">Inscripción</div><div class="v">${insTxt}</div>
    ${x.insc_piscina === '50m' && insc25 ? `<div class="d muted">≈ ${fmt(insc25)} en 25 m</div>` : ''}
    ${x.sustituye ? `<div class="d muted">calle de ${esc(x.sustituye.nombre)} (${x.sustituye.insc == null ? 'NT' : fmt(x.sustituye.insc)})</div>` : ''}</div>`;
  if (!rel) {
    h += `<div class="stat"><div class="k">Mejor marca (25 m)</div><div class="v">${best ? fmt(best.t) : '—'}</div>
      <div class="d muted" title="${esc(best ? best.fuente : '')}">${best ? (best.tipo === 'estimada' ? 'estimada' : esc(best.fuente).slice(0, 48)) : 'sin datos'}</div></div>`;
  }
  const ref = best ? best.t : insc25;
  if (x.minima) {
    const diff = ref != null ? ref - x.minima : null;
    const st = diff == null ? '' : (diff <= 0 ? `<span class="ok">Conseguida (${fmt(-diff)} s por debajo)</span>` : `<span class="bad">Te faltan ${fmt(diff)} s</span>`);
    h += `<div class="stat"><div class="k">Mínima España${rel ? ' (abs.)' : ''}</div><div class="v">${fmt(x.minima)}</div><div class="d">${st}</div></div>`;
  } else {
    h += `<div class="stat"><div class="k">Mínima España</div><div class="v">—</div><div class="d muted">no hay en esta prueba</div></div>`;
  }
  h += '</div>';
  h += recBox(x, ref, rel);
  if (rel && x.componentes && x.componentes.length) {
    h += `<div class="small" style="margin-top:8px"><b>Orden:</b> ${x.componentes.map((c, i) =>
      `${i + 1}. ${esc(c.nombre)}${/IM$/.test(x.ev) ? ` <span class="muted">(${esc(c.estilo.toLowerCase())})</span>` : ''}`).join(' · ')}</div>`;
  }
  // nacional
  const preds = [];
  if (best) { const r = placeFor(field, best.t, rel); preds.push(`Con tu mejor marca: <b>${r.place}º</b> · <b>${ptsTxt(r.pts)} pts</b>`); }
  if (insc25) { const r = placeFor(field, insc25, rel); preds.push(`Con tu inscripción: <b>${r.place}º</b> · <b>${ptsTxt(r.pts)} pts</b>`); }
  const places = rel ? [1, 3, 8, 16, 24, 32] : [1, 3, 8, 16, 32, 48, 64];
  const rows = places.map(n => {
    const need = field[n - 1];
    return `<tr><td>Top ${n}</td><td class="r">${need ? 'bajar de ' + fmt(need[0]) : 'cualquier tiempo'}</td><td class="r">${ptsPlace(n, rel)} pts</td></tr>`;
  }).join('');
  const done = field.filter(f => f[3] === 'R');
  const byKind = { R: 0, I: 0, T: 0, E: 0 };
  field.forEach(f => { byKind[f[3]]++; });
  h += `<div class="nac"><h3>Clasificación nacional</h3><div class="pred">${preds.map(p => `<span class="pill">${p}</span>`).join('')}</div>
    <table><thead><tr><th>Para ser</th><th class="r">Tiempo</th><th class="r">Puntos</th></tr></thead><tbody>${rows}</tbody></table>
    <div class="whatif"><label class="small muted">¿Y si hago…?</label><input inputmode="decimal" placeholder="${esc(fmt(x.mejor?.t ?? x.insc25 ?? x.insc ?? 115.3).replace(':', '.'))}" data-ev="${esc(x.ev)}"
      data-rel="${rel ? 1 : 0}" data-rec="${x.record ? x.record.t : ''}" data-reccat="${x.record ? esc(x.record.cat === 'Absoluto' ? 'absoluto' : x.record.cat) : ''}"
      data-recabs="${x.record_abs ? x.record_abs.t : ''}" autocomplete="off" aria-describedby="wi-${esc(x.ev)}"><output class="small"></output>
      <span class="small muted" id="wi-${esc(x.ev)}" style="flex-basis:100%">Sin «:» vale 1.55.30, 1,55,30 o 15530.</span></div>
    <details><summary>Ya nadado en España (${done.length}) · inscritos que faltan (${byKind.I})</summary>
    ${done.length ? `<table><thead><tr><th>#</th><th class="r">Tiempo</th><th>Club</th></tr></thead><tbody>${done.slice(0, 15).map((f, i) =>
      `<tr><td>${field.indexOf(f) + 1}</td><td class="r t">${fmt(f[0])}</td><td>${esc(f[1])} <span class="fed">${FEDN[f[2]] || f[2]}</span></td></tr>`).join('')}</tbody></table>`
      : '<p class="muted small">Todavía no hay resultados de esta prueba en ninguna federación.</p>'}
    <p class="muted small">El "#" es el puesto en la tabla nacional completa (resultados e inscritos mezclados; sin datos de otras temporadas).
    Solo cuentan los 2 mejores de cada club.</p></details></div>`;
  if (heat) {
    h += `<details><summary>${rel ? 'Relevos en tu serie' : 'Tu serie'} (serie ${heat.n} de ${heat.de})</summary><table><tbody>${heat.calles.map(c =>
      `<tr class="${c.calle === x.calle ? 'me' : ''}"><td>${c.calle}</td><td>${esc(rel ? c.club : c.nombre)}${rel ? '' : `<div class="muted small">${esc(c.club)}</div>`}</td>
      <td class="r t">${c.t == null ? 'NT' : fmt(c.t)}${c.piscina === '50m' ? '<span class="muted small"> (50)</span>' : ''}</td></tr>`).join('')}</tbody></table></details>`;
  }
  return h + '</div>';
}

/* ------------------------------------------------------------------ directo */
function fedState(f) {
  if (f.con_resultados >= 23) return ['done', `Nadada · ${f.con_resultados}/23 con resultados`];
  if (f.con_resultados > 0) return ['live', `En directo · ${f.con_resultados}/23 pruebas`];
  if ((f.base || '').startsWith('entry')) return ['wait', 'Por nadar · marcas de inscripción'];
  return ['old', 'Sin datos de esta temporada · no cuenta'];
}
function sinDatos(r) {
  const f = D.federaciones.find(x => x.fed === r.fed);
  return !Object.keys(r.datos || {}).length && !!f && !f.con_resultados && !(f.base || '').startsWith('entry');
}
function renderDirecto() {
  const el = $('#directo');
  const R = D.ranking;
  const i = R.findIndex(r => r.club === D.club);
  const me = R[i], pos = i + 1;
  const six = R[5], seven = R[6];
  let gap;
  if (pos > 6) gap = `A <b>${ptsTxt(six.pts - me.pts)}</b> puntos del 6º (${esc(six.club)}), último puesto de ascenso`;
  else gap = `<b>${ptsTxt(me.pts - seven.pts)}</b> puntos por encima del 7º (${esc(seven.club)})`;
  const above = R[i - 1], below = R[i + 1];
  let h = `<div class="card"><div class="hero"><div class="big">${pos}º</div><div>
    <div style="font-size:18px;font-weight:700">Castalia · ${ptsTxt(me.pts)} puntos</div>
    <div class="muted">${gap}</div>
    <div class="muted small">${above ? `Por delante: ${esc(above.club)} (+${ptsTxt(above.pts - me.pts)})` : ''}${below ? ` · Por detrás: ${esc(below.club)} (−${ptsTxt(me.pts - below.pts)})` : ''}</div>
    </div></div>
    ${R.some(sinDatos) ? `<div class="muted small" style="margin-top:6px">Puesto provisional: faltan los clubes de las federaciones sin datos (abajo).</div>` : ''}
    <div class="muted small" style="margin-top:8px">Puntos ya conseguidos con resultados reales: <b>${ptsTxt(me.reales)}</b> de ${ptsTxt(me.pts)}</div>
    <div class="bar"><i style="width:${me.pts ? Math.min(100, 100 * me.reales / me.pts) : 0}%"></i></div></div>`;
  h += cardParcial();
  h += `<div class="card"><h2>Federaciones</h2><div class="feds">${D.federaciones.map(f => {
    const [cls, txt] = fedState(f);
    return `<div class="fedbox"><b><span class="dot ${cls}"></span>${esc(f.nombre)}</b><span class="muted small">${esc(f.fechas)} ${esc(f.lugar)}</span><br>${txt}${f.nota ? `<br><span class="muted small">${esc(f.nota)}</span>` : ''}
      ${f.directo ? `<br><a class="small" href="${esc(f.directo)}" target="_blank" rel="noopener">directo</a>` : ''}</div>`;
  }).join('')}</div></div>`;
  const RD = R.filter(r => !sinDatos(r)), SD = R.filter(sinDatos);
  const fedName = Object.fromEntries(D.federaciones.map(f => [f.fed, f.nombre]));
  const sdFeds = [...new Set(SD.map(r => fedName[r.fed] || r.fed))];
  const list = showAll ? RD : RD.filter((r, k) => k < 15 || r.club === D.club);
  h += `<div class="card"><h2>Clasificación nacional</h2><p class="muted small">Suben a 1ª División los 6 primeros. La barra verde es la parte de
    los puntos que ya es real (resultados); el resto sale de las marcas de inscripción. No se usan resultados de otras temporadas.</p>
    ${SD.length ? `<div class="banner warn small">Faltan <b>${SD.length} clubes</b> sin ningún dato de esta temporada (${esc(sdFeds.join(', '))}):
      no están en la tabla, así que el puesto es provisional y puede empeorar cuando salgan sus resultados.</div>` : ''}
    <table><thead><tr><th>#</th><th>Club</th><th class="r">Puntos</th></tr></thead><tbody>${list.map(r => {
      const k = R.indexOf(r) + 1;
      return `<tr class="${r.club === D.club ? 'me' : ''} ${k === 6 ? 'cut' : ''}"><td>${k}</td><td>${esc(r.club)} <span class="fed">${FEDN[r.fed] || r.fed}</span>
      <div class="bar"><i style="width:${r.pts ? Math.min(100, 100 * r.reales / r.pts) : 0}%"></i></div></td><td class="r t">${ptsTxt(r.pts)}</td></tr>`;
    }).join('')}</tbody></table>
    <p><button class="btn" id="all">${showAll ? 'Ver solo los 15 primeros' : `Ver los ${RD.length} clubes con datos`}</button></p>
    ${SD.length ? `<details><summary class="small">Clubes sin datos (${SD.length})</summary><p class="small muted">${SD.map(r =>
      `${esc(r.club)} <span class="fed">${FEDN[r.fed] || r.fed}</span>`).join(' · ')}</p></details>` : ''}</div>`;
  const byEv = {};
  D.castalia.forEach(e => { (byEv[e.ev] = byEv[e.ev] || []).push(e); });
  h += `<div class="card"><h2>Castalia prueba a prueba</h2><table class="tight"><thead><tr><th>Prueba</th><th>Quién</th><th class="r">Tiempo</th>
    <th class="r">Puesto</th><th class="r">Pts</th></tr></thead><tbody>${D.orden.map(ev => {
      const L = byEv[ev] || [];
      if (!L.length) return `<tr><td>${esc(D.eventos[ev])}</td><td class="muted" colspan="4">sin marca</td></tr>`;
      return L.map((e, j) => `<tr><td>${j ? '' : esc(D.eventos[ev])}</td><td>${e.relevo ? 'Relevo' : esc(niceName(e.nadador))}</td>
        <td class="r t">${fmt(e.t)}</td><td class="r">${e.puesto}º</td><td class="r"><span class="k-${e.tipo === 'result' ? 'R' : e.tipo === 'estimate' ? 'E' : 'I'}"
        title="${e.tipo === 'result' ? 'resultado real' : e.tipo === 'estimate' ? 'mejor marca (cambio de alineación o inscrito sin marca)' : 'marca de inscripción'}">${ptsTxt(e.pts)}</span></td></tr>`).join('');
    }).join('')}</tbody></table><p class="muted small"><span class="k-R">Verde</span>: resultado real ya nadado. Gris: marca de inscripción. <span class="k-E">Naranja</span>: mejor marca del nadador (cambio de alineación, o inscrito sin marca «NT» en el listado de series).</p></div>`;
  el.innerHTML = h;
  $('#all', el).onclick = () => { showAll = !showAll; renderDirecto(); };
  const ap = $('#allp', el);
  if (ap) ap.onclick = () => { showAllP = !showAllP; renderDirecto(); };
}
/* «Cómo vamos»: la clasificación solo con las pruebas que ya hemos nadado (se recalcula con cada actualización) */
function cardParcial() {
  const P = rankingParcial(D);
  if (!P || P.evs.length >= D.orden.length) return '';
  const R = P.R, i = R.findIndex(r => r.club === D.club);
  if (i < 0) return '';
  const me = R[i], up = R[i - 1], down = R[i + 1];
  const list = showAllP ? R : R.filter((r, k) => k < 10 || r.club === D.club);
  const est = R.filter(r => r.pts > r.reales).length;
  return `<div class="card"><h2>Cómo vamos: solo lo ya nadado</h2>
    <p class="muted small">Clasificación contando solo las <b>${P.evs.length} pruebas de ${D.orden.length}</b> que ya hemos nadado en Castellón:
    ${P.evs.map(ev => esc(D.eventos[ev])).join(', ')}. Las demás no cuentan aquí.</p>
    <div class="hero"><div class="big">${i + 1}º</div><div>
      <div style="font-size:18px;font-weight:700">Castalia · ${ptsTxt(me.pts)} puntos</div>
      <div class="muted small">${up ? `A ${ptsTxt(up.pts - me.pts)} del ${i}º (${esc(up.club)})` : 'Primeros'}${down ? ` · ${ptsTxt(me.pts - down.pts)} por delante del ${i + 2}º (${esc(down.club)})` : ''}</div>
    </div></div>
    <table><thead><tr><th>#</th><th>Club</th><th class="r">Puntos</th></tr></thead><tbody>${list.map(r => {
      const k = R.indexOf(r) + 1;
      return `<tr class="${r.club === D.club ? 'me' : ''} ${k === 6 ? 'cut' : ''}"><td>${k}</td><td>${esc(r.club)} <span class="fed">${FEDN[r.fed] || r.fed}</span>
      <div class="bar"><i style="width:${r.pts ? Math.min(100, 100 * r.reales / r.pts) : 0}%"></i></div></td><td class="r t">${ptsTxt(r.pts)}</td></tr>`;
    }).join('')}</tbody></table>
    <p class="muted small">${est ? `${est} club${est > 1 ? 'es' : ''} aún tiene${est > 1 ? 'n' : ''} alguna de estas pruebas sin nadar en su federación: ahí cuenta su marca de inscripción (parte gris de la barra). ` : 'Todo son ya resultados reales. '}Se actualiza sola.</p>
    <p><button class="btn" id="allp">${showAllP ? 'Ver solo los 10 primeros' : `Ver los ${R.length} clubes`}</button></p></div>`;
}

/* ------------------------------------------------------------------ equipo */
function renderEquipo() {
  const el = $('#equipo');
  let h = '<div class="card"><h2>Castalia por sesiones</h2><p class="muted small">Quién nada cada prueba, con serie y calle.</p>';
  let last = null;
  for (const p of D.programa) {
    const ind = [];
    D.nadadores.forEach(s => s.pruebas.forEach(x => { if (x.prueba === p.prueba) ind.push([s, x]); }));
    const rel = D.relevos.filter(r => r.prueba === p.prueba);
    if (!ind.length && !rel.length) continue;
    if (p.sesion !== last) { h += `<div class="sess">Sesión ${p.sesion} · ${dia(p.fecha)}</div>`; last = p.sesion; }
    h += `<table><tbody><tr><td style="width:50px" class="t muted">${esc(p.hora || '')}</td><td><b>${esc(p.nombre)}</b><div class="small">${
      ind.map(([s, x]) => `<a href="#n=${esc(s.id)}" data-n="${esc(s.id)}">${esc(s.nombre)}</a> <span class="muted">S${x.serie} C${x.calle}</span>${
        x.sustituye ? ` <span class="k-E">(cambio, entra por ${esc(x.sustituye.nombre)})</span>` : ''}`).join(' · ')
      || rel.map(r => `Relevo <span class="muted">C${r.calle} · insc. ${fmt(r.insc)}</span>${(r.componentes || []).length
        ? `<div class="muted">${r.componentes.map(c => esc(c.nombre)).join(' · ')}</div>` : ''}`).join('')}</div></td></tr></tbody></table>`;
  }
  el.innerHTML = h + '</div>';
  el.querySelectorAll('a[data-n]').forEach(a => a.onclick = ev => {
    ev.preventDefault();
    localStorage.setItem('copa_nadador', a.dataset.n);
    history.replaceState(null, '', `#n=${encodeURIComponent(a.dataset.n)}`);
    setTab('nadadores');
    renderNadadores();
    window.scrollTo({ top: 0 });
  });
}

/* ------------------------------------------------------------------ resultados oficiales */
let showAllO = false, showAllEv = false;
let evRes = localStorage.getItem('copa_ev_res') || '';
const medTxt = m => [['1º', m[0]], ['2º', m[1]], ['3º', m[2]]].filter(x => x[1]).map(x => `${x[0]} ×${x[1]}`).join(' · ');
function renderResultados() {
  const el = $('#resultados');
  const O = rankingOficial(D), R = O.R;
  const nEv = D.orden.length;
  const falta = D.federaciones.filter(f => (f.con_resultados || 0) < nEv);
  const i = R.findIndex(r => r.club === D.club);
  let h = '';
  if (falta.length || O.sinResultado) {
    h += `<div class="banner warn small">Aún no está todo nadado${falta.length ? ` (faltan resultados de ${esc(falta.map(f => f.nombre).join(', '))})` : ''}:
      esta clasificación solo cuenta los resultados que ya hay, sin marcas de inscripción. La estimación completa está en «En directo».</div>`;
  }
  if (i >= 0) {
    const me = R[i], pos = i + 1, six = R[5], seven = R[6];
    const linea = pos <= 6
      ? `En puesto de ascenso a 1ª División${seven ? ` · <b>${ptsTxt(me.pts - seven.pts)}</b> puntos por encima del 7º (${esc(seven.club)})` : ''}`
      : `A <b>${ptsTxt(six.pts - me.pts)}</b> puntos del 6º (${esc(six.club)}), último puesto de ascenso`;
    h += `<div class="card"><div class="hero"><div class="big">${pos}º</div><div>
      <div style="font-size:18px;font-weight:700">Castalia · ${ptsTxt(me.pts)} puntos</div>
      <div class="muted">${linea}</div>
      ${medTxt(me.med) ? `<div class="muted small">Podios: ${medTxt(me.med)}</div>` : ''}</div></div></div>`;
  }
  const list = showAllO ? R : R.filter((r, k) => k < 15 || r.club === D.club);
  h += `<div class="card"><h2>Clasificación final con los resultados oficiales</h2>
    <p class="muted small">Suben a 1ª División los 6 primeros. Calculada solo con los resultados oficiales de las ${D.federaciones.length} fases
    autonómicas (2 nadadores por club y prueba, 1 relevo), con la puntuación de la normativa; a igualdad de puntos manda el número de
    primeros puestos, luego de segundos, etc. La clasificación oficial definitiva la publica la RFEN cuando las federaciones suban sus
    resultados (plazo: 23 de diciembre); puede variar algún punto si hay reclamaciones o correcciones.</p>
    <table><thead><tr><th>#</th><th>Club</th><th class="r">Puntos</th></tr></thead><tbody>${list.map(r => {
      const k = R.indexOf(r) + 1;
      return `<tr class="${r.club === D.club ? 'me' : ''} ${k === 6 ? 'cut' : ''}"><td>${k}</td><td>${esc(r.club)} <span class="fed">${FEDN[r.fed] || r.fed}</span>
        ${medTxt(r.med) ? `<div class="muted small">${medTxt(r.med)}</div>` : ''}</td><td class="r t">${ptsTxt(r.pts)}</td></tr>`;
    }).join('')}</tbody></table>
    <p><button class="btn" id="allo">${showAllO ? 'Ver solo los 15 primeros' : `Ver los ${R.length} clubes`}</button></p></div>`;

  // Castalia
  const mine = D.orden.flatMap(ev => tablaPrueba(O.Y, ev).filter(f => f.club === D.club).map(f => ({ ...f, ev })));
  const tot = mine.reduce((a, f) => a + f.pts, 0);
  h += `<div class="card"><h2>Castalia: resultados oficiales</h2><table class="tight"><thead><tr><th>Prueba</th><th>Quién</th><th class="r">Tiempo</th>
    <th class="r">Pos.</th><th class="r">Pts</th></tr></thead><tbody>${D.orden.map(ev => {
      const L = mine.filter(f => f.ev === ev);
      if (!L.length) return `<tr><td>${esc(D.eventos[ev])}</td><td class="muted" colspan="4">sin resultado</td></tr>`;
      return L.map((f, j) => `<tr><td>${j ? '' : esc(D.eventos[ev])}</td><td>${D.relevos_ev.includes(ev) ? 'Relevo' : esc(niceName(f.nadador))}</td>
        <td class="r t">${fmt(f.t)}</td><td class="r">${f.puesto}º${f.empate ? '=' : ''}</td><td class="r">${ptsTxt(f.pts)}</td></tr>`).join('');
    }).join('')}<tr class="me"><td colspan="4">Total</td><td class="r t">${ptsTxt(tot)}</td></tr></tbody></table>
    <p class="muted small">El puesto es el de la clasificación nacional de cada prueba (todas las fases juntas).</p></div>`;

  // por prueba
  if (!D.orden.includes(evRes)) evRes = D.orden[0];
  const T = tablaPrueba(O.Y, evRes), rel = D.relevos_ev.includes(evRes);
  const TL = showAllEv ? T : T.filter((f, k) => k < 16 || f.club === D.club);
  h += `<div class="card"><h2>Resultados por prueba</h2>
    <p><select id="evsel" class="sel" aria-label="Prueba">${D.orden.map(ev => `<option value="${esc(ev)}"${ev === evRes ? ' selected' : ''}>${esc(D.eventos[ev])}</option>`).join('')}</select></p>
    <table><thead><tr><th>#</th><th class="r">Tiempo</th><th>Club</th><th class="r">Pts</th></tr></thead><tbody>${TL.map(f =>
      `<tr class="${f.club === D.club ? 'me' : ''}"><td>${f.puesto}${f.empate ? '=' : ''}</td><td class="r t">${fmt(f.t)}</td>
      <td>${f.club === D.club ? `Castalia${f.nadador ? ` · ${esc(niceName(f.nadador))}` : ''}` : esc(f.club)} <span class="fed">${FEDN[f.fed] || f.fed}</span></td>
      <td class="r t">${ptsTxt(f.pts)}</td></tr>`).join('')}</tbody></table>
    ${T.length > 16 ? `<p><button class="btn" id="allev">${showAllEv ? 'Ver solo los 16 primeros' : `Ver los ${T.length}`}</button></p>` : ''}
    <p class="muted small">Solo cuentan los ${rel ? 'relevos (1 por club)' : '2 mejores de cada club'}, que son los que puntúan. «=»: empate (se reparten los puntos).</p></div>`;

  // documentos oficiales
  h += `<div class="card"><h2>Resultados oficiales de cada fase</h2><p class="muted small">Las actas publicadas por cada federación, de donde salen estos datos.</p>
    <div class="feds">${D.federaciones.map(f => `<div class="fedbox"><b>${esc(f.nombre)}</b><span class="muted small">${esc(f.fechas)} · ${esc(f.lugar)}</span><br>
      ${(f.oficial || []).map(o => `<a class="small" href="${esc(o.url)}" target="_blank" rel="noopener">${esc(o.txt)}</a>`).join('<br>')
        || `<span class="muted small">${esc(f.oficial_nota || 'sin enlace')}</span>`}</div>`).join('')}</div></div>`;

  el.innerHTML = h;
  $('#allo', el).onclick = () => { showAllO = !showAllO; renderResultados(); };
  const ae = $('#allev', el);
  if (ae) ae.onclick = () => { showAllEv = !showAllEv; renderResultados(); };
  $('#evsel', el).onchange = e => { evRes = e.target.value; localStorage.setItem('copa_ev_res', evRes); showAllEv = false; renderResultados(); };
}

/* ------------------------------------------------------------------ pestañas */
function setTab(t) {
  tab = t;
  document.querySelectorAll('.tabs button').forEach(b => b.setAttribute('aria-selected', b.dataset.tab === t));
  document.querySelectorAll('.panel').forEach(p => { p.hidden = p.id !== t; });
  localStorage.setItem('copa_tab', t);
}
document.querySelectorAll('.tabs button').forEach(b => b.onclick = () => setTab(b.dataset.tab));
setTab(location.hash.includes('n=') ? 'nadadores' : (localStorage.getItem('copa_tab') || 'nadadores'));
window.addEventListener('hashchange', () => { if (D) { setTab('nadadores'); renderNadadores(); } });
load();
setInterval(load, 60000);
setInterval(() => { if (D) estado(); }, 30000);
