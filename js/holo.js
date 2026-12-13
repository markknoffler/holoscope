// Hologram materials: fresnel rim + scanlines + sweep, with per-part selection / hover / dim / fade.
import * as THREE from 'three';

export const shared = {
  uTime: { value: 0 },
  uCharge: { value: 0 },
  uScanY: { value: 0 },
  uScanW: { value: 0.1 },
  uLine: { value: 46 },
};

const ROLE_TINT = {
  carbon: '#8a4cff', alu: '#eadcff', dark_alu: '#b394f5', pcb: '#9a66ff', chip: '#c08aff',
  gold: '#ffd2ae', copper: '#ff9cc4', glass: '#c6e8ff', rubber: '#9270e6', ceramic: '#efcfff',
  solder: '#f4eeff', plastic: '#a590f2', white: '#ffffff', violet: '#c46bff', silk: '#ffffff',
  led_cyan: '#52f4ff', led_pink: '#ff55b4', led_red: '#ff5468', led_green: '#62ffa0', led_violet: '#c47cff',
};
const THEME_LO = new THREE.Color('#8a4cff');
const THEME_HI = new THREE.Color('#eadcff');

export function tintFor(matName, base) {
  if (matName && ROLE_TINT[matName]) return new THREE.Color(ROLE_TINT[matName]);
  const c = base ? base.clone() : new THREE.Color('#cccccc');
  const lum = 0.2126 * c.r + 0.7152 * c.g + 0.0722 * c.b;
  const t = THREE.MathUtils.clamp(lum * 1.2, 0, 1);
  const themed = THEME_LO.clone().lerp(THEME_HI, t);
  return themed.lerp(c, 0.16);
}
export const isEmissiveRole = (n) => !!n && n.startsWith('led_');

const VERT = /* glsl */`
varying vec3 vN; varying vec3 vV; varying vec3 vW;
void main(){
  vec4 mv = modelViewMatrix * vec4(position, 1.0);
  vV = -mv.xyz;
  vN = normalize(normalMatrix * normal);
  vW = (modelMatrix * vec4(position, 1.0)).xyz;
  gl_Position = projectionMatrix * mv;
}`;

const FRAG = /* glsl */`
uniform vec3 uColor; uniform float uEmit, uSel, uHov, uDim, uAlpha;
uniform float uTime, uCharge, uScanY, uScanW, uLine;
varying vec3 vN; varying vec3 vV; varying vec3 vW;
void main(){
  vec3 n = normalize(vN); vec3 v = normalize(vV);
  float ndv = abs(dot(n, v));
  float fres = pow(1.0 - ndv, 2.2);
  float lines = pow(0.5 + 0.5 * sin(vW.y * uLine - uTime * 1.6), 9.0);
  float sweep = exp(-pow((vW.y - uScanY) / uScanW, 2.0));
  float key = abs(dot(n, normalize(vec3(0.35, 0.8, 0.5))));
  vec3 col = uColor * (0.34 + 0.5 * key) + uColor * 1.15 * fres + vec3(1.0, 0.9, 1.0) * sweep * 0.5;
  float a = 0.085 + 0.36 * fres + 0.06 * lines + 0.33 * sweep;
  col = mix(col, uColor * 2.4, uEmit);
  a = mix(a, 0.95, uEmit);
  float hl = clamp(uSel + uHov * 0.6, 0.0, 1.0);
  float pulse = 0.78 + 0.22 * sin(uTime * 4.2);
  col = mix(col, vec3(1.0, 0.74, 0.96) * 1.25, hl * (0.2 + 0.4 * pulse));
  a += hl * 0.2 + uCharge * 0.07;
  col += uCharge * 0.22;
  a *= uAlpha * mix(1.0, 0.32, uDim);
  gl_FragColor = vec4(col, a);
}`;

const LVERT = /* glsl */`
varying vec3 vW;
void main(){
  vW = (modelMatrix * vec4(position, 1.0)).xyz;
  gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
}`;
const LFRAG = /* glsl */`
uniform vec3 uColor; uniform float uEmit, uSel, uHov, uDim, uAlpha;
uniform float uTime, uCharge, uScanY, uScanW;
varying vec3 vW;
void main(){
  float sweep = exp(-pow((vW.y - uScanY) / uScanW, 2.0));
  vec3 col = uColor * 1.25 + vec3(1.0, 0.9, 1.0) * sweep * 0.7;
  float a = 0.5 + 0.45 * sweep;
  col = mix(col, uColor * 2.4, uEmit);
  float hl = clamp(uSel + uHov * 0.6, 0.0, 1.0);
  col = mix(col, vec3(1.0, 0.86, 0.97) * 1.3, hl * 0.75);
  a = min(1.0, a + hl * 0.35 + uCharge * 0.1);
  col += uCharge * 0.2;
  a *= uAlpha * mix(1.0, 0.4, uDim);
  gl_FragColor = vec4(col, a);
}`;

function baseUniforms(color, emit) {
  return {
    uColor: { value: color }, uEmit: { value: emit ? 1 : 0 },
    uSel: { value: 0 }, uHov: { value: 0 }, uDim: { value: 0 }, uAlpha: { value: 1 },
    uTime: shared.uTime, uCharge: shared.uCharge, uScanY: shared.uScanY, uScanW: shared.uScanW, uLine: shared.uLine,
  };
}

export function makeHoloMaterial(color, emit) {
  return new THREE.ShaderMaterial({
    uniforms: baseUniforms(color, emit), vertexShader: VERT, fragmentShader: FRAG,
    transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending,
  });
}
export function makeEdgeMaterial(color, emit) {
  return new THREE.ShaderMaterial({
    uniforms: baseUniforms(color, emit), vertexShader: LVERT, fragmentShader: LFRAG,
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
  });
}

/** Turn every mesh of an imported object into hologram surface + edge lines. Returns list of {mesh, edge}. */
export function hologramize(root, edgeAngle = 32) {
  const meshes = [];
  root.traverse((o) => { if (o.isMesh) meshes.push(o); });
  const out = [];
  for (const m of meshes) {
    const g = m.geometry;
    if (!g.attributes.normal) g.computeVertexNormals();
    const mats = Array.isArray(m.material) ? m.material : [m.material];
    const first = mats[0] || {};
    const emit = isEmissiveRole(first.name);
    const color = tintFor(first.name, first.color);
    m.material = makeHoloMaterial(color.clone(), emit);
    m.renderOrder = 1;
    let edge = null;
    try {
      const eg = new THREE.EdgesGeometry(g, edgeAngle);
      if (eg.attributes.position && eg.attributes.position.count > 0) {
        edge = new THREE.LineSegments(eg, makeEdgeMaterial(color.clone(), emit));
        edge.renderOrder = 2; edge.userData.isEdge = true; edge.raycast = () => {};
        m.add(edge);
      }
    } catch (e) { /* ignore */ }
    out.push({ mesh: m, edge });
  }
  return out;
}
