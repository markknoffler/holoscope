// Format importers. Every importer returns { object: THREE.Object3D, unitToMM: number }.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { OBJLoader } from 'three/addons/loaders/OBJLoader.js';
import { STLLoader } from 'three/addons/loaders/STLLoader.js';
import { PLYLoader } from 'three/addons/loaders/PLYLoader.js';
import { FBXLoader } from 'three/addons/loaders/FBXLoader.js';
import { ColladaLoader } from 'three/addons/loaders/ColladaLoader.js';

export const EXTS = ['glb', 'gltf', 'obj', 'stl', 'ply', 'fbx', 'dae', 'step', 'stp', 'iges', 'igs', 'brep', 'brp'];
const ext = (name) => (name.split('.').pop() || '').toLowerCase();

function loadScript(src) {
  return new Promise((res, rej) => {
    const s = document.createElement('script'); s.src = src; s.onload = res; s.onerror = () => rej(new Error('Failed to load ' + src));
    document.head.appendChild(s);
  });
}
let occtPromise = null;
async function occt() {
  if (!occtPromise) {
    occtPromise = (async () => {
      await loadScript('vendor/occt/occt-import-js.js');
      return await window.occtimportjs({ locateFile: (f) => 'vendor/occt/' + f });
    })();
  }
  return occtPromise;
}

function fromOcct(res, fname) {
  const mats = new Map();
  const meshes = res.meshes.map((m, i) => {
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(m.attributes.position.array, 3));
    if (m.attributes.normal) g.setAttribute('normal', new THREE.Float32BufferAttribute(m.attributes.normal.array, 3));
    g.setIndex(Array.from(m.index.array));
    if (!m.attributes.normal) g.computeVertexNormals();
    const col = m.color ? new THREE.Color(m.color[0], m.color[1], m.color[2]) : new THREE.Color('#cccccc');
    const key = col.getHexString();
    if (!mats.has(key)) mats.set(key, new THREE.MeshBasicMaterial({ color: col }));
    const mesh = new THREE.Mesh(g, mats.get(key));
    mesh.name = m.name || `Body ${i + 1}`;
    return mesh;
  });
  const build = (n) => {
    const o = new THREE.Object3D();
    o.name = n.name || 'Component';
    for (const mi of n.meshes || []) { const c = meshes[mi].clone(); o.add(c); }
    for (const ch of n.children || []) o.add(build(ch));
    return o;
  };
  const root = build(res.root);
  root.name = res.root.name && res.root.name !== 'Root' ? res.root.name : fname.replace(/\.[^.]+$/, '');
  return root;
}

/** split a single big mesh into its disconnected solids so there is something to explode */
function splitConnected(mesh, maxParts = 400) {
  const g = mesh.geometry;
  const pos = g.attributes.position;
  const idx = g.index;
  const tris = idx ? idx.count / 3 : pos.count / 3;
  if (tris > 450000 || tris < 8) return null;
  const q = 1e4; const keyMap = new Map(); const rep = new Int32Array(pos.count);
  for (let i = 0; i < pos.count; i++) {
    const k = Math.round(pos.getX(i) * q) + ',' + Math.round(pos.getY(i) * q) + ',' + Math.round(pos.getZ(i) * q);
    let r = keyMap.get(k); if (r === undefined) { r = keyMap.size; keyMap.set(k, r); } rep[i] = r;
  }
  const parent = new Int32Array(keyMap.size).map((_, i) => i);
  const find = (a) => { while (parent[a] !== a) { parent[a] = parent[parent[a]]; a = parent[a]; } return a; };
  const vi = (t, c) => (idx ? idx.getX(t * 3 + c) : t * 3 + c);
  for (let t = 0; t < tris; t++) {
    const a = find(rep[vi(t, 0)]), b = find(rep[vi(t, 1)]), c = find(rep[vi(t, 2)]);
    parent[b] = a; parent[find(c)] = find(a);
  }
  const groups = new Map();
  for (let t = 0; t < tris; t++) { const r = find(rep[vi(t, 0)]); if (!groups.has(r)) groups.set(r, []); groups.get(r).push(t); }
  if (groups.size < 2 || groups.size > maxParts) return null;
  const norm = g.attributes.normal;
  const out = new THREE.Object3D(); out.name = mesh.name || 'Model';
  let n = 0;
  for (const list of groups.values()) {
    const p = new Float32Array(list.length * 9);
    list.forEach((t, k) => { for (let c = 0; c < 3; c++) { const v = vi(t, c); p[k * 9 + c * 3] = pos.getX(v); p[k * 9 + c * 3 + 1] = pos.getY(v); p[k * 9 + c * 3 + 2] = pos.getZ(v); } });
    const ng = new THREE.BufferGeometry(); ng.setAttribute('position', new THREE.BufferAttribute(p, 3));
    if (norm) {
      const nn = new Float32Array(list.length * 9);
      list.forEach((t, k) => { for (let c = 0; c < 3; c++) { const v = vi(t, c); nn[k * 9 + c * 3] = norm.getX(v); nn[k * 9 + c * 3 + 1] = norm.getY(v); nn[k * 9 + c * 3 + 2] = norm.getZ(v); } });
      ng.setAttribute('normal', new THREE.BufferAttribute(nn, 3));
    } else ng.computeVertexNormals();
    const m = new THREE.Mesh(ng, mesh.material); m.name = `Solid ${++n}`;
    out.add(m);
  }
  out.applyMatrix4(mesh.matrix);
  return out;
}

function maybeSplit(root) {
  let meshCount = 0, only = null;
  root.traverse((o) => { if (o.isMesh) { meshCount++; only = o; } });
  if (meshCount === 1) {
    const s = splitConnected(only);
    if (s) { if (only === root) return s; only.parent.add(s); only.parent.remove(only); }
  }
  return root;
}

export async function importBuffer(name, buffer) {
  const e = ext(name);
  const base = name.replace(/\.[^.]+$/, '');
  if (e === 'glb' || e === 'gltf') {
    const gltf = await new Promise((res, rej) => new GLTFLoader().parse(buffer, '', res, rej));
    const scene = gltf.scene;
    const top = scene.children.length === 1 ? scene.children[0] : scene;
    if (!top.name) top.name = base;
    return { object: maybeSplit(top), unitToMM: 1000 };
  }
  if (e === 'obj') {
    const o = new OBJLoader().parse(new TextDecoder().decode(buffer)); o.name = base;
    return { object: maybeSplit(o), unitToMM: 1 };
  }
  if (e === 'stl') {
    const g = new STLLoader().parse(buffer); const m = new THREE.Mesh(g, new THREE.MeshBasicMaterial({ color: 0xcccccc })); m.name = base;
    return { object: maybeSplit(m), unitToMM: 1 };
  }
  if (e === 'ply') {
    const g = new PLYLoader().parse(buffer); const m = new THREE.Mesh(g, new THREE.MeshBasicMaterial({ color: 0xcccccc })); m.name = base;
    return { object: maybeSplit(m), unitToMM: 1 };
  }
  if (e === 'fbx') { const o = new FBXLoader().parse(buffer, ''); o.name = base; return { object: maybeSplit(o), unitToMM: 10 }; }
  if (e === 'dae') { const d = new ColladaLoader().parse(new TextDecoder().decode(buffer), ''); d.scene.name = base; return { object: maybeSplit(d.scene), unitToMM: 1000 }; }
  if (['step', 'stp', 'iges', 'igs', 'brep', 'brp'].includes(e)) {
    const o = await occt(); const u8 = new Uint8Array(buffer);
    const res = (e === 'step' || e === 'stp') ? o.ReadStepFile(u8, null) : (e === 'iges' || e === 'igs') ? o.ReadIgesFile(u8, null) : o.ReadBrepFile(u8, null);
    if (!res.success) throw new Error('Could not read CAD file (' + e.toUpperCase() + ')');
    return { object: maybeSplit(fromOcct(res, name)), unitToMM: 1 };
  }
  throw new Error('Unsupported format .' + e);
}

export async function importUrl(url, name) {
  const r = await fetch(url); if (!r.ok) throw new Error('HTTP ' + r.status + ' for ' + url);
  return importBuffer(name || url, await r.arrayBuffer());
}
export async function importFile(file) { return importBuffer(file.name, await file.arrayBuffer()); }
