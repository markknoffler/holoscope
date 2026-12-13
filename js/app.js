import * as THREE from 'three';
import { shared, hologramize } from './holo.js';
import { details, parseSpecs } from './enrich.js';
import { importUrl, importBuffer, EXTS } from './importers.js';

/* ------------------------------------------------------------------ config */
const HOLD_MS = 3000;
const DBL_MS = 290;
const EXPLODE_MS = 5600, AWAY_MS = 4000;
const LIBRARY = [
  { name: 'AETHER-X7 Survey Drone', file: 'models/aether_x7.glb', tag: 'SYSTEM', note: '31 assemblies · 530+ parts' },
  { name: 'VORTEX-V9 FPGA Board', file: 'models/vortex_v9_fpga.glb', tag: 'ELECTRONIC', note: 'FCBGA · DDR4 · MIPI' },
  { name: 'NOVA-N5 Companion SBC', file: 'models/nova_n5_sbc.glb', tag: 'ELECTRONIC', note: '8-core SoC · NPU · LPDDR5' },
  { name: 'Flight Controller', file: 'models/flight_controller.glb', tag: 'ELECTRONIC', note: 'STM32H7 · 3× IMU' },
  { name: 'Power Distribution Board', file: 'models/power_distribution_board.glb', tag: 'ELECTRONIC', note: '4× ESC feed · rails' },
  { name: 'Motor Pod + ESC', file: 'models/motor_pod.glb', tag: 'MECH + ELEC', note: 'Outrunner · prop · driver' },
  { name: 'SPIN-360 Lidar', file: 'models/spin360_lidar.glb', tag: 'SENSOR', note: '32-ch · 1550 nm' },
  { name: 'Gimbal Camera', file: 'models/gimbal_camera.glb', tag: 'SENSOR', note: '1″ CMOS · 3-axis' },
  { name: 'Thermal Camera', file: 'models/thermal_camera.glb', tag: 'SENSOR', note: '640×512 LWIR' },
  { name: 'Battery Pack 6S2P', file: 'models/battery_pack.glb', tag: 'POWER', note: '12× 21700 · BMS' },
  { name: 'GNSS-RTK Mast', file: 'models/gnss_rtk_mast.glb', tag: 'SENSOR', note: 'Quad-band patch' },
  { name: 'Radio Module', file: 'models/radio_module.glb', tag: 'RF', note: 'LoRa · 5G · antennas' },
];
const imported = []; // {name, buffer}

/* ------------------------------------------------------------------ dom */
const $ = (id) => document.getElementById(id);
const canvas = $('gl');
const el = { card: $('card'), detail: $('detail'), crumbs: $('crumbs'), ring: $('ring'), ringFg: $('ringFg'), ringTxt: $('ringTxt'), toast: $('toast'),
  leaderPath: $('leaderPath'), leaderDot: $('leaderDot'), leaderPulse: $('leaderPulse'), loading: $('loading'), loadTxt: $('loadTxt'), loadBar: $('loadBar'), libList: $('libList') };

/* ------------------------------------------------------------------ three */
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: 'high-performance' });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.setClearColor(0x000000, 0);
const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(38, 1, 0.0005, 500);
const pivot = new THREE.Group(); scene.add(pivot);
const HOME_Q = new THREE.Quaternion().setFromEuler(new THREE.Euler(0.52, -0.62, 0));
pivot.quaternion.copy(HOME_Q);
const model = new THREE.Group(); pivot.add(model);

// quiet reference floor: faint grid + two thin rings
const pedestal = new THREE.Mesh(new THREE.PlaneGeometry(2, 2).rotateX(-Math.PI / 2), new THREE.ShaderMaterial({
  uniforms: { uTime: shared.uTime }, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide,
  vertexShader: 'varying vec2 vP; void main(){ vP = position.xz; gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0);}',
  fragmentShader: `varying vec2 vP; uniform float uTime;
    void main(){
      float r = length(vP);
      float ring = smoothstep(0.008, 0.0, abs(r - 0.98)) * 0.7 + smoothstep(0.006, 0.0, abs(r - 0.62)) * 0.3;
      float grid = (smoothstep(0.012, 0.0, abs(fract(vP.x * 8.0) - 0.5) - 0.488) + smoothstep(0.012, 0.0, abs(fract(vP.y * 8.0) - 0.5) - 0.488)) * 0.16;
      float fade = smoothstep(1.0, 0.25, r);
      gl_FragColor = vec4(vec3(0.62, 0.3, 1.0), (ring + grid * fade) * step(r, 1.0));
    }`,
}));
pedestal.renderOrder = 0; scene.add(pedestal);

/* ------------------------------------------------------------------ state */
const S = {
  root: null, current: null, selected: null, hovered: null, nodes: [], leaves: [], history: [], meta: { unitToMM: 1000 }, s: 1,
  view: { center: new THREE.Vector3(), r: 1, tCenter: new THREE.Vector3(), tR: 1, zoom: 1, tZoom: 1, pan: new THREE.Vector2(), shift: 0, occ: 0.1, occV: 0, ex: 0 },
  spin: new THREE.Vector2(), autoSpin: true, pickables: [], tweens: new Set(), dirty: true, libIndex: 0, selSet: new Set(), hovSet: new Set(),
};
window.__holo = { S, pivot, camera, scene };

/* ------------------------------------------------------------------ util */
const clamp = (x, a, b) => Math.min(b, Math.max(a, x));
const ease = (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
const smooth = (a, b, x) => { const t = clamp((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };
const hash = (s) => { let x = 2166136261; for (let i = 0; i < s.length; i++) { x ^= s.charCodeAt(i); x = Math.imul(x, 16777619); } return x >>> 0; };
const pretty = (s) => (s || 'Part').replace(/[_]+/g, ' ').replace(/\.\d+$/, '').replace(/([a-z])([A-Z])/g, '$1 $2').trim();
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
let toastT = 0;
function toast(msg, ms = 2600) { el.toast.textContent = msg; el.toast.classList.remove('hidden'); clearTimeout(toastT); toastT = setTimeout(() => el.toast.classList.add('hidden'), ms); }
const setLoad = (t, p) => { el.loadTxt.textContent = t; if (p != null) el.loadBar.style.width = p * 100 + '%'; };
const nextFrame = () => new Promise((r) => requestAnimationFrame(() => r()));

/* ------------------------------------------------------------------ hierarchy */
function makeNode(obj, parent) {
  const ud = obj.userData || {};
  return {
    id: -1, obj, parent, children: [], name: obj.name || 'Part', label: ud.label || pretty(obj.name), kind: ud.kind || 'part', desc: ud.desc || '', userData: ud,
    specs: parseSpecs(ud), direct: [], meshes: [], leaf: false, home: obj.position.clone(), expl: 0, away: 0, tw: {}, eLocal: new THREE.Vector3(), aLocal: new THREE.Vector3(),
    delay: 0, C: new THREE.Vector3(), size: [0, 0, 0], r: 0, tris: 0, meshCount: 0, effAlpha: 1, vis: { sel: 0, hov: 0, dim: 0 }, mats: [], depth: 0,
  };
}

function buildLabelled(top) {
  let root = null;
  const walk = (obj, parent) => {
    let cur = parent;
    if (obj.userData && obj.userData.label !== undefined) { cur = makeNode(obj, parent); if (parent) parent.children.push(cur); else root = cur; }
    for (const ch of obj.children) walk(ch, cur);
    if (obj.isMesh && cur) cur.direct.push(obj);
  };
  walk(top, null);
  return root;
}

function buildGeneric(top) {
  const walk = (obj, parent) => {
    if (obj.isMesh) { const n = makeNode(obj, parent); n.direct.push(obj); return n; }
    const kids = [];
    const n = makeNode(obj, parent);
    for (const ch of obj.children) { const c = walk(ch, n); if (c) kids.push(c); }
    if (!kids.length) return null;
    n.children = kids;
    // multi-primitive group: all children are meshes sharing a name -> one part
    if (kids.every((k) => k.obj.isMesh) && kids.length > 1 && kids.every((k) => k.name === kids[0].name || k.name.startsWith(n.name))) {
      n.direct = kids.flatMap((k) => k.direct); n.children = [];
    }
    return n;
  };
  const root = walk(top, null);
  if (!root) return null;
  const squash = (n) => {
    for (let i = 0; i < n.children.length; i++) {
      let c = n.children[i];
      while (c.children.length === 1 && !c.direct.length) { c = c.children[0]; }
      c.parent = n; n.children[i] = c; squash(c);
    }
  };
  squash(root);
  let r = root;
  while (r.children.length === 1 && !r.direct.length) { r = r.children[0]; }
  r.parent = null;
  return r;
}

function finalizeTree(root) {
  S.nodes = []; S.leaves = [];
  const dfs = (n, depth) => {
    n.id = S.nodes.length; n.depth = depth; S.nodes.push(n);
    n.leaf = n.children.length === 0;
    if (n.leaf) S.leaves.push(n);
    for (const c of n.children) { c.parent = n; dfs(c, depth + 1); }
  };
  dfs(root, 0);
  // meshes per node (all descendants)
  for (let i = S.nodes.length - 1; i >= 0; i--) {
    const n = S.nodes[i];
    n.meshes = n.direct.slice();
    for (const c of n.children) n.meshes.push(...c.meshes);
    n.meshCount = n.meshes.length;
    n.tris = n.meshes.reduce((a, m) => a + (m.geometry.index ? m.geometry.index.count : m.geometry.attributes.position.count) / 3, 0);
  }
  for (const l of S.leaves) for (const m of l.direct) m.userData.part = l;
}

/* ------------------------------------------------------------------ model mounting */
const _b = new THREE.Box3(), _v = new THREE.Vector3(), _m3 = new THREE.Matrix3(), _m4 = new THREE.Matrix4();
// direction expressed in pivot-local ("model") space -> direction in obj's own local frame (independent of how the pivot is rotated)
function rotationInverse(obj) {
  pivot.updateMatrixWorld(true);
  _m4.copy(pivot.matrixWorld).invert().multiply(obj.matrixWorld).invert();
  return _m3.setFromMatrix4(_m4).clone();
}

function mountModel(obj, meta, label) {
  // clear
  for (const c of [...model.children]) { model.remove(c); c.traverse((o) => { if (o.geometry) o.geometry.dispose(); if (o.material) (Array.isArray(o.material) ? o.material : [o.material]).forEach((m) => m.dispose()); }); }
  pivot.quaternion.identity(); pivot.position.set(0, 0, 0); model.scale.setScalar(1); model.position.set(0, 0, 0);
  S.history = []; S.selected = null; S.hovered = null; S.selSet = new Set(); S.hovSet = new Set(); S.tweens.clear();
  model.add(obj); model.updateMatrixWorld(true);

  const hasLabels = (() => { let f = false; obj.traverse((o) => { if (o.userData && o.userData.label !== undefined) f = true; }); return f; })();
  const root = (hasLabels ? buildLabelled(obj) : null) || buildGeneric(obj);
  if (!root) throw new Error('No geometry found in this file');
  finalizeTree(root);

  // normalise size
  _b.setFromObject(obj); const size = _b.getSize(new THREE.Vector3()); const c = _b.getCenter(new THREE.Vector3());
  const rad = Math.max(size.length() / 2, 1e-9); const s = 1 / rad;
  model.scale.setScalar(s); model.position.copy(c).multiplyScalar(-s); model.updateMatrixWorld(true);
  S.s = s; S.meta = { ...meta, label };

  for (const n of S.nodes) {
    _b.setFromObject(n.obj); // includes descendants
    // include meshes of squashed chains
    n.C.copy(_b.getCenter(_v)); const sz = _b.getSize(new THREE.Vector3()); n.size = [sz.x, sz.y, sz.z]; n.r = Math.max(sz.length() / 2, 1e-7);
  }
  // explode vectors
  for (const n of S.nodes) {
    n.home.copy(n.obj.position);
    if (!n.parent) continue;
    const P = n.parent;
    const v = n.C.clone().sub(P.C); const mag = v.length();
    let dir;
    if (mag < 0.06 * P.r) { const h = hash(n.name + n.id); const a = (h % 628) / 100; dir = new THREE.Vector3(Math.cos(a), 0.35 + ((h >> 8) % 60) / 100, Math.sin(a)).normalize(); }
    else dir = v.clone().divideScalar(mag);
    const rel = Math.min(1, mag / P.r);
    const amount = P.r * (0.16 + 0.78 * rel);
    n.delay = 0.38 * rel;
    n.eLocal.copy(dir.multiplyScalar(amount)).applyMatrix3(rotationInverse(n.obj.parent));
  }

  // hologram
  const pairs = hologramize(obj, 32);
  const byMesh = new Map(pairs.map((p) => [p.mesh, p]));
  for (const l of S.leaves) for (const m of l.direct) { const p = byMesh.get(m); if (!p) continue; l.mats.push(m.material); if (p.edge) l.mats.push(p.edge.material); }
  for (const n of S.nodes) if (!n.leaf) { /* non-leaf directly-attached meshes (rare) */ for (const m of n.direct) { const p = byMesh.get(m); if (p) { n.mats.push(m.material); if (p.edge) n.mats.push(p.edge.material); } } }

  S.root = root; S.current = root; S.camNode = root; clearTimeout(camTimer);
  S.view.center.copy(root.C); S.view.tCenter.copy(root.C); S.view.r = S.view.tR = root.r; S.view.zoom = S.view.tZoom = 1; S.view.pan.set(0, 0);
  rebuildPickables(); renderCrumbs(); hideCard(); renderDetail();
  $('btnBack').disabled = true;
  pivot.quaternion.copy(HOME_Q); pivot.updateMatrixWorld(true);
  S.dirty = true;
}

/* ------------------------------------------------------------------ tweens & animation of the hierarchy */
function tween(n, key, to, dur, delay = 0) {
  const cur = n[key];
  if (Math.abs(cur - to) < 1e-4) { n[key] = to; if (n.tw[key]) delete n.tw[key]; return; }
  n.tw[key] = { from: cur, to, t0: performance.now() + delay, dur: dur * (0.35 + 0.65 * Math.abs(to - cur)) };
  S.tweens.add(n);
}
function stepTweens(now) {
  if (S.tweens.size) S.dirty = true; // so the final frame of every tween still gets applied
  for (const n of S.tweens) {
    for (const k of Object.keys(n.tw)) {
      const t = n.tw[k]; const p = clamp((now - t.t0) / t.dur, 0, 1);
      n[k] = t.from + (t.to - t.from) * (k === 'expl' ? p * p * p * (p * (6 * p - 15) + 10) : ease(p));
      if (p >= 1) { n[k] = t.to; delete n.tw[k]; }
    }
    if (!Object.keys(n.tw).length) S.tweens.delete(n);
  }
}
const _p = new THREE.Vector3();
function applyPositions() {
  for (const n of S.nodes) {
    const P = n.parent; if (!P) continue;
    let f = 0; if (P.expl > 0.0001) { const p = clamp((P.expl - n.delay) / (1 - n.delay), 0, 1); f = ease(p); }
    _p.copy(n.home);
    if (f) _p.addScaledVector(n.eLocal, f);
    if (n.away > 0.0001) _p.addScaledVector(n.aLocal, ease(n.away));
    n.obj.position.copy(_p);
    n.effAlpha = P.effAlpha * (1 - smooth(0.4, 0.95, n.away));
  }
  S.root.effAlpha = 1;
  // push alpha to materials + visibility
  for (const l of S.leaves) {
    const vis = l.effAlpha > 0.01;
    for (const m of l.direct) { m.visible = vis; }
    for (const mat of l.mats) mat.uniforms.uAlpha.value = l.effAlpha;
  }
}

/* ------------------------------------------------------------------ states: explode / focus / back */
function snapshot() { return { current: S.current, st: S.nodes.map((n) => [n.tw.expl ? n.tw.expl.to : n.expl, n.tw.away ? n.tw.away.to : n.away]) }; }
const PULLBACK_MS = 1500;   // going back: the camera pulls out first, then the parts return
function restore(s) {
  const wait = s.current !== S.current ? PULLBACK_MS : 0;
  S.nodes.forEach((n, i) => { tween(n, 'expl', s.st[i][0], EXPLODE_MS, wait); tween(n, 'away', s.st[i][1], AWAY_MS, wait); });
  setCurrent(s.current);
}
let camTimer = 0;
function setCurrent(n, camDelay = 0) {
  S.current = n; select(null);
  clearTimeout(camTimer);
  const aim = () => { S.camNode = n; S.view.tCenter.copy(n.C); S.view.tR = n.r; S.view.pan.set(0, 0); renderDetail(); };
  if (camDelay > 0) {   // focusing: the other parts fly away first, then the camera moves in
    el.detail.classList.add('hidden'); S.detailOpen = false;
    camTimer = setTimeout(aim, camDelay);
  } else aim();
  rebuildPickables(); renderCrumbs();
  $('btnBack').disabled = S.history.length === 0;
}
function rebuildPickables() { S.pickables = S.current.meshes; }

function toggleOpen() {
  const n = S.current;
  if (!n.children.length) { toast('This is a single solid — nothing inside to open'); return; }
  S.history.push(snapshot());
  const target = (n.tw.expl ? n.tw.expl.to : n.expl) > 0.5 ? 0 : 1;
  tween(n, 'expl', target, EXPLODE_MS);
  select(null);
  $('btnBack').disabled = false;
  toast(target ? 'Opening — ' + n.label : 'Closing — ' + n.label, 1800);
}

function focusNode(n) {
  if (!n || n === S.current || n.parent !== S.current) return;
  const P = S.current;
  S.history.push(snapshot());
  tween(P, 'expl', 0, EXPLODE_MS * 0.9);
  const far = P.r * 2.6 + S.root.r * 0.6;
  for (const sib of P.children) {
    if (sib === n) continue;
    const v = sib.C.clone().sub(n.C); let d = v.length();
    const dir = d < 1e-7 ? new THREE.Vector3(1, 0.3, 0.2).normalize() : v.divideScalar(d);
    sib.aLocal.copy(dir.multiplyScalar(far)).applyMatrix3(rotationInverse(sib.obj.parent));
    tween(sib, 'away', 1, AWAY_MS);
  }
  tween(n, 'away', 0, AWAY_MS * 0.5);
  setCurrent(n, AWAY_MS * 0.78);
  toast('Focus — ' + n.label, 1600);
}
function goBack() {
  if (S.history.length) { restore(S.history.pop()); $('btnBack').disabled = S.history.length === 0; toast('Stepped back', 1200); }
  else if (S.selected) select(null);
  else toast('Already at the top level', 1400);
}
function goTo(n) {
  if (n === S.current) return;
  const i = S.history.findIndex((h) => h.current === n);
  if (i < 0) return;
  const s = S.history[i]; S.history.length = i; restore(s); $('btnBack').disabled = S.history.length === 0;
}
function resetView() {
  S.view.pan.set(0, 0); S.view.tZoom = 1; pivot.quaternion.copy(HOME_Q); S.spin.set(0, 0);
}

/* ------------------------------------------------------------------ selection + hover */
function leavesUnder(n, set = new Set()) { if (n.leaf) set.add(n); else { for (const d of n.direct) { /* direct meshes on groups */ } for (const c of n.children) leavesUnder(c, set); } return set; }
function select(n) {
  S.selected = n;
  S.selSet = n ? leavesUnder(n) : new Set();
  if (n) showCard(n); else hideCard();
}
function setHover(n) {
  if (n === S.hovered) return;
  S.hovered = n; S.hovSet = n ? leavesUnder(n) : new Set(); canvas.classList.toggle('hot', !!n);
}
function stepVisuals(dt) {
  const k = 1 - Math.exp(-dt * 11);
  const dimming = !!S.selected;
  const approach = (cur, t) => { if (cur === t) return cur; const d = t - cur; return Math.abs(d) < 0.003 ? t : cur + d * k; };
  for (const l of S.leaves) {
    const v = l.vis;
    const tSel = S.selSet.has(l) ? 1 : 0, tHov = S.hovSet.has(l) ? 1 : 0, tDim = dimming && !tSel ? 1 : 0;
    if (v.sel === tSel && v.hov === tHov && v.dim === tDim) continue;
    v.sel = approach(v.sel, tSel); v.hov = approach(v.hov, tHov); v.dim = approach(v.dim, tDim);
    for (const m of l.mats) { const u = m.uniforms; u.uSel.value = v.sel; u.uHov.value = v.hov; u.uDim.value = v.dim; }
  }
}

/* ------------------------------------------------------------------ picking */
const ray = new THREE.Raycaster(); const ndc = new THREE.Vector2();
function pick(cx, cy) {
  const r = canvas.getBoundingClientRect();
  ndc.set(((cx - r.left) / r.width) * 2 - 1, -((cy - r.top) / r.height) * 2 + 1);
  ray.setFromCamera(ndc, camera);
  const hits = ray.intersectObjects(S.pickables, false);
  for (const h of hits) {
    if (!h.object.visible) continue;
    let p = h.object.userData.part; if (!p) continue;
    while (p && p.parent !== S.current && p !== S.current) p = p.parent;
    if (p) return p;
  }
  return null;
}

/* ------------------------------------------------------------------ HUD: callout + detail */
const kindChip = (k) => `<span class="chip ${k === 'electronic' ? 'e' : k === 'sensor' ? 's' : k === 'mech' || k === 'part' ? 'm' : ''}">${esc((k || 'part'))}</span>`;
const ctx = (n) => { let sw = null; for (let p = n.parent; p; p = p.parent) if (p.userData.sw) { sw = p.userData.sw; break; } return { unitToMM: S.meta.unitToMM / S.s, inheritedSw: sw }; };

function showCard(n) {
  const d = details(n, ctx(n));
  const rows = (d.headline.length ? d.headline : d.physical.slice(0, 3)).slice(0, 4).map((r) => `<div class="kv"><span>${esc(r.k)}</span><b>${esc(r.v)}</b></div>`).join('');
  el.card.innerHTML = `<div class="k-top"><b>${esc(n.kind || 'part')}</b><span>${n.children.length ? n.children.length + ' sub-parts' : 'single part'}</span></div>
    <div class="ct">${esc(n.label)}</div>${rows}<div class="ch">Double-click · focus</div>`;
  el.card.classList.remove('hidden');
  el.card.style.animation = 'none'; void el.card.offsetWidth; el.card.style.animation = '';
  S.cardW = 244;
}
function hideCard() { el.card.classList.add('hidden'); el.leaderPath.setAttribute('d', ''); el.leaderDot.setAttribute('r', 0); el.leaderPulse.setAttribute('r', 0); }

const _c = new THREE.Vector3();
function updateLeader() {
  if (!S.selected) return;
  _b.setFromObject(S.selected.obj); _b.getCenter(_c); _c.project(camera);
  const W = innerWidth, H = innerHeight;
  const ax = (_c.x * 0.5 + 0.5) * W, ay = (-_c.y * 0.5 + 0.5) * H;
  const cw = 244, ch = el.card.offsetHeight || 150;
  const rightMargin = S.detailOpen && !narrow() ? rightOcc() : 20, leftMargin = 96;
  let cx = ax + 90; if (cx + cw > W - rightMargin) cx = ax - 90 - cw;
  cx = clamp(cx, leftMargin, Math.max(leftMargin, W - rightMargin - cw));
  let cy = clamp(ay - 120, 70, H - ch - 70);
  el.card.style.left = cx + 'px'; el.card.style.top = cy + 'px';
  const edgeX = ax < cx ? cx : cx + cw; const ey = cy + 24;
  const kx = ax < cx ? edgeX - 26 : edgeX + 26;
  el.leaderPath.setAttribute('d', `M${ax},${ay} L${kx},${ey} L${edgeX},${ey}`);
  for (const d of [el.leaderDot, el.leaderPulse]) { d.setAttribute('cx', ax); d.setAttribute('cy', ay); }
  el.leaderDot.setAttribute('r', 3.5); el.leaderPulse.setAttribute('r', 3.5);
}

const splitNum = (s) => { const m = String(s).match(/^([−-]?\d[\d.,]*)\s*(.*)$/); return m ? [m[1], m[2]] : null; };
const kpiCell = (label, v, bar) => { const p = splitNum(v); return `<div class="kpi"><span class="lbl9">${esc(label)}</span>${p && p[1].length < 10 && p[0].length < 8 ? `<b>${esc(p[0])}<small>${esc(p[1])}</small></b>` : `<b class="txt">${esc(v)}</b>`}${bar != null ? `<span class="meter"><i style="width:${Math.round(bar * 100)}%"></i></span>` : ''}</div>`; };
const cells = (rows) => { let col = 0; const w = rows.map((r, i) => { let wide = String(r.v).length > 26; if (!wide && col === 0 && i === rows.length - 1) wide = true; col = wide ? 0 : (col + 1) % 2; return wide; }); return `<div class="grid">${rows.map((r, i) => `<div class="c${w[i] ? ' w' : ''}"><span class="lbl9">${esc(r.k)}</span><b>${esc(r.v)}</b>${r.bar != null ? `<span class="meter"><i style="width:${Math.round(r.bar * 100)}%"></i></span>` : ''}</div>`).join('')}</div>`; };
let detailTab = 'ov';
let detailCollapsed = false;
const narrow = () => innerWidth <= 720;
const rightOcc = () => (!S.detailOpen || narrow() ? 16 : detailCollapsed ? 56 : el.detail.offsetWidth + 32);
function setCollapsed(v) {
  detailCollapsed = v; el.detail.classList.toggle('collapsed', v);
  const f = el.detail.querySelector('.fold'); if (f) f.title = v ? 'Expand data sheet' : 'Collapse data sheet';
}
function renderDetail() {
  const n = S.current;
  if (n === S.root && !S.root.leaf) { el.detail.classList.add('hidden'); S.detailOpen = false; return; }
  const d = details(n, ctx(n));
  const path = []; for (let p = n; p; p = p.parent) path.unshift(p.label);
  const get = (arr, k) => (arr || []).find((r) => r.k === k);
  const id = (k) => get(d.identity, k)?.v || '—';
  const mass = get(d.physical, 'Est. mass')?.v || '—';
  const dims = (get(d.physical, 'Bounding box')?.v || '').replace(' mm', '').split(' × ').map(parseFloat).filter((x) => x === x);
  const kp = d.electrical
    ? [kpiCell('Supply', get(d.electrical, 'Supply')?.v || '—'), (get(d.electrical, 'Typ. power') ? kpiCell('Power', get(d.electrical, 'Typ. power').v, get(d.electrical, 'Typ. power').bar) : kpiCell('Tolerance', get(d.electrical, 'Tolerance')?.v || '—')), kpiCell('Mass', mass)]
    : [kpiCell('Mass', mass), kpiCell('Longest', dims.length ? Math.max(...dims).toFixed(Math.max(...dims) >= 100 ? 0 : 1) + ' mm' : '—'), kpiCell('Sub-parts', String(n.children.length))];
  const tabs = [['ov', 'Overview']];
  if (d.electrical) tabs.push(['el', 'Electrical']);
  if (d.mechanical) tabs.push(['me', 'Mechanical']);
  tabs.push(['sw', 'Software'], ['so', 'Sourcing']);
  if (n.children.length) tabs.push(['pa', `Parts · ${n.children.length}`]);
  if (!tabs.some((t) => t[0] === detailTab)) detailTab = 'ov';
  const kids = n.children.map((c, i) => `<a data-i="${c.id}"><i>${String(i + 1).padStart(2, '0')}</i><span>${esc(c.label)}</span><em>${c.children.length ? c.children.length + ' ▸' : 'part'}</em></a>`).join('');
  const kc = n.kind === 'electronic' ? 'e' : n.kind === 'sensor' ? 's' : '';
  const warn = /nrnd/i.test(id('Lifecycle'));
  const pane = (k, html) => `<section class="pane${detailTab === k ? ' on' : ''}" data-p="${k}">${html}</section>`;
  el.detail.innerHTML = `
    <div class="d-top"><span class="pn">PN · ${esc(id('Part number'))}</span><span class="st"><i class="${warn ? 'warn' : ''}"></i>${esc(id('Lifecycle'))} · ${esc(id('Revision'))}</span><button class="fold" aria-label="Collapse data sheet" title="Collapse data sheet"><svg viewBox="0 0 12 12" width="12" height="12"><path d="M4 2l4 4-4 4" fill="none" stroke="currentColor" stroke-width="1.6"/></svg></button></div>
    <div class="d-head"><div class="tg"><span class="${kc}">${esc(n.kind || 'part')}</span><span>${esc(d.cls)}</span></div>
      <h2>${esc(d.title)}</h2><div class="path">${esc(path.join('  ›  '))}</div><p>${esc(d.desc)}</p></div>
    <div class="kpis">${kp.join('')}</div>
    <nav class="tabs">${tabs.map(([k, t]) => `<button data-t="${k}" class="${detailTab === k ? 'on' : ''}">${esc(t)}</button>`).join('')}</nav>
    <div class="d-body">
      ${pane('ov', `${d.specs.length ? `<div class="sec">Specifications</div>${cells(d.specs)}` : ''}
        ${d.interfaces.length ? `<div class="sec">Interfaces</div><div class="tags">${d.interfaces.map((i) => `<span>${esc(i)}</span>`).join('')}</div>` : ''}
        <div class="sec">Identity</div>${cells(d.identity)}`)}
      ${d.electrical ? pane('el', `<div class="sec">Electrical</div>${cells(d.electrical)}`) : ''}
      ${d.mechanical ? pane('me', `<div class="sec">Mechanical</div>${cells(d.mechanical)}`) : ''}
      ${pane('sw', `<div class="sec">Software stack</div><div class="stack">${d.software.map(([a, b]) => `<div class="layer"><span class="lbl9">${esc(a)}</span><b>${esc(b)}</b></div>`).join('')}</div>`)}
      ${pane('so', `<div class="sec">Sourcing</div>${cells(d.sourcing)}<div class="sec">Physical</div>${cells(d.physical)}`)}
      ${n.children.length ? pane('pa', `<div class="sec">Contains</div><div class="parts">${kids}</div>`) : ''}
    </div>
    <div class="d-foot"><span>Hold 3 s · open into sub-parts</span><span>Triple-click · back</span></div>
    <button class="handle" aria-label="Expand data sheet"><svg viewBox="0 0 12 12" width="12" height="12"><path d="M8 2L4 6l4 4" fill="none" stroke="currentColor" stroke-width="1.6"/></svg><span>Data sheet</span></button>`;
  const wasHidden = el.detail.classList.contains('hidden');
  el.detail.classList.remove('hidden'); el.detail.classList.remove('in');
  if (wasHidden && !detailCollapsed) { void el.detail.offsetWidth; el.detail.classList.add('in'); }
  S.detailOpen = true; setCollapsed(detailCollapsed);
  el.detail.querySelector('.fold').addEventListener('click', () => setCollapsed(true));
  el.detail.querySelector('.handle').addEventListener('click', () => setCollapsed(false));
  el.detail.querySelectorAll('.tabs button').forEach((b) => b.addEventListener('click', () => {
    detailTab = b.dataset.t;
    el.detail.querySelectorAll('.tabs button').forEach((x) => x.classList.toggle('on', x === b));
    el.detail.querySelectorAll('.pane').forEach((x) => x.classList.toggle('on', x.dataset.p === detailTab));
    el.detail.querySelector('.d-body').scrollTop = 0;
  }));
  el.detail.querySelectorAll('.parts a').forEach((a) => a.addEventListener('click', () => { const t = S.nodes[+a.dataset.i]; if (t && t.parent === S.current) { select(t); } }));
}
function renderCrumbs() {
  const path = []; for (let p = S.current; p; p = p.parent) path.unshift(p);
  el.crumbs.innerHTML = path.map((p, i) => i === path.length - 1 ? `<a class="cur">${esc(p.label)}</a>` : `<a data-i="${p.id}">${esc(p.label)}</a><span>›</span>`).join('');
  el.crumbs.querySelectorAll('a[data-i]').forEach((a) => a.addEventListener('click', () => goTo(S.nodes[+a.dataset.i])));
}

/* ------------------------------------------------------------------ pointer interaction */
const ptr = { down: null, moved: false, holdFired: false, drag: false, pointers: new Map(), pinch: 0, lastMove: 0, clickCount: 0, clickTimer: 0, lastHit: null, hoverT: 0 };
canvas.addEventListener('contextmenu', (e) => e.preventDefault());
canvas.addEventListener('pointerdown', (e) => {
  try { canvas.setPointerCapture(e.pointerId); } catch (_) {} ptr.pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
  S.autoSpin = false; $('btnSpin').classList.remove('on');
  if (ptr.pointers.size === 2) { ptr.down = null; ptr.pinch = pinchDist(); return; }
  const hit = pick(e.clientX, e.clientY);
  ptr.down = { x: e.clientX, y: e.clientY, t: performance.now(), button: e.button, hit, lx: e.clientX, ly: e.clientY, pan: e.button === 2 || e.shiftKey };
  ptr.moved = false; ptr.holdFired = false; S.spin.set(0, 0);
  clearTimeout(ptr.holdTimer);
  if (hit && e.button === 0 && !e.shiftKey) ptr.holdTimer = setTimeout(fireHold, HOLD_MS);
});
function fireHold() {
  const d = ptr.down; if (!d || ptr.moved || ptr.holdFired || !d.hit) return;
  ptr.holdFired = true; hideRing(); toggleOpen();
}
const pinchDist = () => { const a = [...ptr.pointers.values()]; return a.length < 2 ? 0 : Math.hypot(a[0].x - a[1].x, a[0].y - a[1].y); };
canvas.addEventListener('pointermove', (e) => {
  if (ptr.pointers.has(e.pointerId)) ptr.pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
  if (ptr.pointers.size === 2) { const d = pinchDist(); if (ptr.pinch) S.view.tZoom = clamp(S.view.tZoom * (ptr.pinch / d), 0.1, 4); ptr.pinch = d; return; }
  const d = ptr.down;
  if (!d) {
    const now = performance.now(); if (now - ptr.hoverT > 45) { ptr.hoverT = now; setHover(pick(e.clientX, e.clientY)); }
    return;
  }
  const dx = e.clientX - d.lx, dy = e.clientY - d.ly; d.lx = e.clientX; d.ly = e.clientY;
  if (!ptr.moved && Math.hypot(e.clientX - d.x, e.clientY - d.y) > 6) { ptr.moved = true; clearTimeout(ptr.holdTimer); canvas.classList.add('drag'); }
  if (!ptr.moved) return;
  if (d.pan) { const s = S.view.r * S.view.zoom * 0.0021; S.view.pan.x += dx * s; S.view.pan.y -= dy * s; }
  else { rotateBy(dx * 0.0058, dy * 0.0058); S.spin.set(dx * 0.0058, dy * 0.0058); }
});
const qa = new THREE.Quaternion(), qb = new THREE.Quaternion(), AX = new THREE.Vector3(1, 0, 0), AY = new THREE.Vector3(0, 1, 0);
function rotateBy(dx, dy) { qa.setFromAxisAngle(AY, dx); qb.setFromAxisAngle(AX, dy); pivot.quaternion.premultiply(qb).premultiply(qa); }
function endPointer(e) {
  ptr.pointers.delete(e.pointerId); if (ptr.pointers.size < 2) ptr.pinch = 0;
  const d = ptr.down; canvas.classList.remove('drag'); clearTimeout(ptr.holdTimer);
  if (!d) return; ptr.down = null; hideRing();
  if (ptr.moved || ptr.holdFired || d.button === 2) { if (!ptr.holdFired) { /* keep inertia */ } return; }
  onClick(pick(e.clientX, e.clientY));
}
canvas.addEventListener('pointerup', endPointer);
canvas.addEventListener('pointercancel', (e) => { ptr.pointers.delete(e.pointerId); ptr.down = null; clearTimeout(ptr.holdTimer); hideRing(); });
canvas.addEventListener('pointerleave', () => { if (!ptr.down) setHover(null); });
canvas.addEventListener('wheel', (e) => { e.preventDefault(); S.view.tZoom = clamp(S.view.tZoom * Math.exp(e.deltaY * 0.0011), 0.08, 4); S.autoSpin = false; $('btnSpin').classList.remove('on'); }, { passive: false });

function onClick(hit) {
  ptr.clickCount++; ptr.lastHit = hit || ptr.lastHit;
  clearTimeout(ptr.clickTimer);
  if (ptr.clickCount === 1) { ptr.lastHit = hit; if (hit) select(hit); else if (S.selected) select(null); }
  if (ptr.clickCount === 2) ptr.lastHit = hit || ptr.lastHit;
  ptr.clickTimer = setTimeout(() => {
    const c = ptr.clickCount; ptr.clickCount = 0;
    if (c === 2 && ptr.lastHit) { if (ptr.lastHit === S.current) toast('Already focused — hold 3 s to open it'); else focusNode(ptr.lastHit); }
    else if (c >= 3) goBack();
  }, DBL_MS);
}

/* hold ring */
function showRing(x, y, p, txt) {
  el.ring.classList.remove('hidden'); el.ring.style.left = x + 'px'; el.ring.style.top = y + 'px';
  el.ringFg.style.strokeDashoffset = 213.6 * (1 - p); el.ringTxt.textContent = txt;
}
function hideRing() { el.ring.classList.add('hidden'); shared.uCharge.value = 0; }
function stepHold(now) {
  const d = ptr.down;
  if (!d || ptr.moved || ptr.holdFired || !d.hit || d.button !== 0) { if (!d || ptr.moved) hideRing(); return; }
  const t = now - d.t; if (t < 260) return;
  const p = clamp(t / HOLD_MS, 0, 1);
  const opening = !(S.current.expl > 0.5);
  showRing(d.x, d.y, p, S.current.children.length ? (opening ? 'Opening' : 'Closing') : 'Solid');
  shared.uCharge.value = p * p;
  if (p >= 1) fireHold();
}

/* ------------------------------------------------------------------ keyboard & buttons */
addEventListener('keydown', (e) => {
  if (e.key === 'Escape') { if (!$('help').classList.contains('hidden')) $('help').classList.add('hidden'); else goBack(); }
  if (e.key === 'o' || e.key === 'O') toggleOpen();
  if (e.key === 'r' || e.key === 'R') resetView();
});
$('btnBack').addEventListener('click', goBack);
$('btnOpen').addEventListener('click', toggleOpen);
$('btnReset').addEventListener('click', resetView);
$('btnSpin').addEventListener('click', (e) => { S.autoSpin = !S.autoSpin; e.currentTarget.classList.toggle('on', S.autoSpin); });
$('btnHelp').addEventListener('click', () => $('help').classList.remove('hidden'));
$('helpClose').addEventListener('click', () => $('help').classList.add('hidden'));

/* ------------------------------------------------------------------ library & import */
function renderLibrary() {
  const items = [...LIBRARY.map((m, i) => ({ ...m, i })), ...imported.map((m, k) => ({ name: m.name, tag: 'IMPORTED', note: (m.buffer.byteLength / 1024).toFixed(0) + ' KB', i: LIBRARY.length + k }))];
  el.libList.innerHTML = items.map((m) => { const t = m.tag.toLowerCase().split(' ')[0]; return `<li data-i="${m.i}" class="t-${esc(t)}${m.i === S.libIndex ? ' sel' : ''}" title="${esc(m.name)}"><span class="ix"><b>${String(m.i + 1).padStart(2, '0')}</b></span><span class="meta"><em>${esc(m.tag.toLowerCase())}</em><b>${esc(m.name)}</b><small>${esc(m.note)}</small></span></li>`; }).join('');
  $('libCount').textContent = items.length;
  el.libList.querySelectorAll('li').forEach((li) => li.addEventListener('click', () => { if (narrow()) $('lib').classList.remove('open'); loadIndex(+li.dataset.i); }));
}
async function present(res, name, idx) {
  setLoad('Building model', 0.6); el.loading.classList.remove('done'); await nextFrame();
  mountModel(res.object, { unitToMM: res.unitToMM }, name);
  S.libIndex = idx; renderLibrary();
  // intro: the model assembles itself from an exploded state
  S.root.expl = 1; tween(S.root, 'expl', 0, 6200); S.dirty = true;
  setLoad('Ready', 1); el.loading.classList.add('done');
  if (S.root.children.length) toast('Hold 3 s on the model to open it. Click a part to inspect it.', 4200);
}
async function loadIndex(i) {
  try {
    setLoad('Loading model', 0.2); el.loading.classList.remove('done');
    let res; let name;
    if (i < LIBRARY.length) { res = await importUrl(LIBRARY[i].file, LIBRARY[i].file); name = LIBRARY[i].name; }
    else { const m = imported[i - LIBRARY.length]; res = await importBuffer(m.name, m.buffer.slice(0)); name = m.name; }
    await present(res, name, i);
  } catch (err) { console.error(err); el.loading.classList.add('done'); toast('Import failed — ' + err.message, 5200); }
}
async function importFiles(files) {
  for (const f of files) {
    const e = f.name.split('.').pop().toLowerCase();
    if (!EXTS.includes(e)) { toast('Unsupported file: .' + e); continue; }
    try {
      setLoad('Importing ' + f.name, 0.3); el.loading.classList.remove('done');
      const buf = await f.arrayBuffer(); imported.push({ name: f.name, buffer: buf });
      const res = await importBuffer(f.name, buf.slice(0));
      await present(res, f.name, LIBRARY.length + imported.length - 1);
    } catch (err) { console.error(err); imported.pop(); el.loading.classList.add('done'); toast('Import failed — ' + err.message, 5200); }
  }
}
$('file').addEventListener('change', (e) => { importFiles([...e.target.files]); e.target.value = ''; });
let dragDepth = 0;
addEventListener('dragenter', (e) => { e.preventDefault(); dragDepth++; $('drop').classList.remove('hidden'); });
addEventListener('dragleave', () => { if (--dragDepth <= 0) { dragDepth = 0; $('drop').classList.add('hidden'); } });
addEventListener('dragover', (e) => e.preventDefault());
addEventListener('drop', (e) => { e.preventDefault(); dragDepth = 0; $('drop').classList.add('hidden'); importFiles([...e.dataTransfer.files]); });

/* ------------------------------------------------------------------ render loop */
function resize() {
  const w = innerWidth, h = innerHeight; renderer.setSize(w, h, false); camera.aspect = w / h; camera.updateProjectionMatrix();
}
addEventListener('resize', resize); resize();

let last = performance.now(); const _cen = new THREE.Vector3();
function frame(now) {
  const dt = Math.min(0.05, (now - last) / 1000); last = now;
  shared.uTime.value = now / 1000;
  stepTweens(now); stepHold(now);
  if (S.dirty) { applyPositions(); S.dirty = S.tweens.size > 0; }
  stepVisuals(dt);

  // rotation: inertia + auto spin
  if (!ptr.down || !ptr.moved) {
    if (S.spin.lengthSq() > 1e-9) { rotateBy(S.spin.x * 0.6, S.spin.y * 0.6); S.spin.multiplyScalar(Math.pow(0.9, dt * 60)); if (S.spin.lengthSq() < 1e-9) S.spin.set(0, 0); }
    else if (S.autoSpin && !S.selected) rotateBy(dt * 0.16, 0);
  }

  // camera framing (smooth)
  const v = S.view, k = 1 - Math.exp(-dt * 2.2);
  v.center.lerp(v.tCenter, k); v.r += (v.tR - v.r) * k; v.zoom += (v.tZoom - v.zoom) * (1 - Math.exp(-dt * 5));
  v.ex += ((S.camNode ? S.camNode.expl : 0) - v.ex) * (1 - Math.exp(-dt * 2.2));
  const rEff = v.r * (1 + 1.25 * v.ex);
  const fovV = THREE.MathUtils.degToRad(camera.fov), fovH = 2 * Math.atan(Math.tan(fovV / 2) * camera.aspect);
  v.occ += (((76 + rightOcc()) / innerWidth) - v.occ) * (1 - Math.exp(-dt * 4));
  const free = Math.max(0.4, 1 - v.occ);
  const sheetPx = narrow() && S.detailOpen ? (detailCollapsed ? 44 : el.detail.offsetHeight) + 40 : 0;
  v.occV += ((sheetPx / innerHeight) - v.occV) * (1 - Math.exp(-dt * 4));
  const freeV = Math.max(0.3, 1 - v.occV);
  const dist = rEff * Math.max(1 / (Math.sin(fovV / 2) * freeV), 1 / (Math.sin(fovH / 2) * free)) * v.zoom;
  camera.position.set(0, 0, dist); camera.lookAt(0, 0, 0);
  const halfW = dist * Math.tan(fovV / 2) * camera.aspect;
  const shiftT = ((76 - rightOcc()) / innerWidth); v.shift += (shiftT - v.shift) * (1 - Math.exp(-dt * 4));
  _cen.copy(v.center).applyQuaternion(pivot.quaternion).negate();
  const ox = v.pan.x + v.shift * halfW, oy = v.pan.y + v.occV * dist * Math.tan(fovV / 2);
  pivot.position.set(_cen.x + ox, _cen.y + oy, _cen.z);
  camera.near = Math.max(dist * 0.01, 1e-5); camera.far = 600; camera.updateProjectionMatrix();

  // scan + pedestal
  shared.uScanW.value = rEff * 0.055; shared.uLine.value = 38 / Math.max(rEff, 1e-5);
  shared.uScanY.value = Math.sin(now / 1000 * 0.75) * rEff * 1.05 + oy;
  pedestal.scale.setScalar(rEff * 1.6); pedestal.position.set(ox, oy - rEff * 1.02, 0);

  updateLeader();
  renderer.render(scene, camera);
  requestAnimationFrame(frame);
}

/* ------------------------------------------------------------------ boot */
renderLibrary();
(async function boot() {
  try { setLoad('Loading model', 0.3); const res = await importUrl(LIBRARY[0].file, LIBRARY[0].file); await present(res, LIBRARY[0].name, 0); }
  catch (e) { console.error(e); setLoad('FAILED: ' + e.message, 0); toast('Could not load the demo model: ' + e.message, 8000); el.loading.classList.add('done'); }
  requestAnimationFrame(frame);
})();

Object.assign(window.__holo, { renderer, pick, focusNode, toggleOpen, select, goBack, goTo, tween, ptr });

document.querySelector('.rail-h').addEventListener('click', () => $('lib').classList.toggle('open'));
addEventListener('keydown', (e) => { if (e.key === ']' && S.detailOpen) setCollapsed(!detailCollapsed); });
