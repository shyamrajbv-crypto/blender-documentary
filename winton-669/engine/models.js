// Helpers for bringing downloaded models into a scene.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

// Load a GLB. Old Sketchfab files store colour in an extension three no longer reads; without this they load plain white.
export async function loadGLB(url) {
  const g = await new GLTFLoader().loadAsync(url), seen = new Set(), jobs = [];
  g.scene.traverse(o => { if (o.isMesh) for (const m of [].concat(o.material)) { if (seen.has(m)) continue; seen.add(m); const e = m.userData.gltfExtensions?.KHR_materials_pbrSpecularGlossiness; if (!e) continue; m.metalness = 0; m.roughness = .75; m.color.setRGB(...(e.diffuseFactor || [1, 1, 1]).slice(0, 3)); if (e.diffuseTexture) jobs.push(g.parser.getDependency('texture', e.diffuseTexture.index).then(t => { t.colorSpace = 'srgb'; t.needsUpdate = true; m.map = t; m.needsUpdate = true; })); } });
  await Promise.all(jobs); return g;
}

// Flatten to plain meshes in metres, sitting on y = 0 and centred. `size` scales the longest side to that many metres.
export function bake(scene, { scale, size, axis } = {}) {
  scene.updateMatrixWorld(true); const box = new THREE.Box3().setFromObject(scene, true), s = box.getSize(new THREE.Vector3());
  const k = scale ?? (size ? size / (axis ? s[axis] : Math.max(s.x, s.y, s.z)) : 1), c = box.getCenter(new THREE.Vector3()), M = new THREE.Matrix4().makeScale(k, k, k).multiply(new THREE.Matrix4().makeTranslation(-c.x, -box.min.y, -c.z)), out = [];
  scene.traverse(o => { if (o.isMesh && !o.isSkinnedMesh) out.push({ name: o.name, mat: o.material, geo: o.geometry.clone().applyMatrix4(new THREE.Matrix4().multiplyMatrices(M, o.matrixWorld)) }); });
  out.size = s.multiplyScalar(k); return out;
}

// Split one merged mesh into loose parts and sort them: pick(box, reach) returns a group name, or null to delete the part.
// This is how wheels get free of a one-piece vehicle so they can spin. `reach(y, z)` is how far the part's farthest
// vertex lies from an axle at (y, z). Use it, not the box alone: a mudguard bracket fits the box around a wheel
// and would fly round with the tyre.
export function splitParts(geo, pick) {
  const p = geo.attributes.position, id = geo.index ? geo.index.array : Uint32Array.from({ length: p.count }, (_, i) => i), key = new Map(), w = new Uint32Array(p.count);
  for (let i = 0; i < p.count; i++) { const k = p.getX(i).toFixed(4) + ',' + p.getY(i).toFixed(4) + ',' + p.getZ(i).toFixed(4); if (!key.has(k)) key.set(k, i); w[i] = key.get(k); }
  const par = Uint32Array.from({ length: p.count }, (_, i) => i), fd = x => { while (par[x] !== x) { par[x] = par[par[x]]; x = par[x]; } return x; };
  for (let i = 0; i < id.length; i += 3) { const a = fd(w[id[i]]); par[fd(w[id[i + 1]])] = a; par[fd(w[id[i + 2]])] = fd(a); }
  const box = new Map(), v = new THREE.Vector3(); for (let i = 0; i < id.length; i++) { const r = fd(w[id[i]]); if (!box.has(r)) box.set(r, new THREE.Box3()); box.get(r).expandByPoint(v.fromBufferAttribute(p, id[i])); }
  const vs = new Map(); for (let i = 0; i < id.length; i++) { const r = fd(w[id[i]]); if (!vs.has(r)) vs.set(r, []); vs.get(r).push(id[i]); }
  const cls = new Map(), out = {}, res = {}; for (const [r, b] of box) cls.set(r, pick(b, (y, z) => { let m = 0; for (const i of vs.get(r)) m = Math.max(m, Math.hypot(p.getY(i) - y, p.getZ(i) - z)); return m; })); for (let i = 0; i < id.length; i += 3) { const c = cls.get(fd(w[id[i]])); if (c != null) (out[c] ??= []).push(id[i], id[i + 1], id[i + 2]); }
  for (const c in out) { const g = geo.clone(); g.setIndex(out[c]); res[c] = g; } return res;
}

// ---- posing a rigged person (Mixamo / Ready Player Me skeletons) by inverse kinematics
const q1 = new THREE.Quaternion(), q2 = new THREE.Quaternion(), wp = b => new THREE.Vector3().setFromMatrixPosition(b.matrixWorld);
export function bones(root) { const B = {}; root.traverse(o => { if (o.isBone) { const m = o.name.replace(/^mixamorig:?/, '').match(/^([A-Za-z]+\d?)(?:_0*\d+)?$/); if (m) B[m[1]] = o; } }); return B; }
export function turn(bone, q) { bone.getWorldQuaternion(q2).premultiply(q); bone.quaternion.copy(bone.parent.getWorldQuaternion(new THREE.Quaternion()).invert().multiply(q2)); bone.updateWorldMatrix(false, true); }
export const turnAxis = (bone, axis, angle) => turn(bone, new THREE.Quaternion().setFromAxisAngle(axis.clone().normalize(), angle));
export function aim(bone, child, dir) { bone.updateWorldMatrix(true, true); q1.setFromUnitVectors(wp(child).sub(wp(bone)).normalize(), dir.clone().normalize()); turn(bone, q1); }
// Reach `target` with a two-bone limb; `pole` is the way the knee or elbow should point.
export function reach(upper, lower, end, target, pole) {
  upper.updateWorldMatrix(true, true); const A = wp(upper), l1 = A.distanceTo(wp(lower)), l2 = wp(lower).distanceTo(wp(end)), d = target.clone().sub(A), L = Math.min(d.length(), (l1 + l2) * .998); d.normalize();
  const x = (l1 * l1 - l2 * l2 + L * L) / (2 * L), h = Math.sqrt(Math.max(0, l1 * l1 - x * x)), po = pole.clone().addScaledVector(d, -pole.dot(d)).normalize(); aim(upper, lower, d.clone().multiplyScalar(x).addScaledVector(po, h)); lower.updateWorldMatrix(true, true); aim(lower, end, A.addScaledVector(d, L).sub(wp(lower)));
}

// A tuft of real curved blades (no transparency, so it is cheap and never haloes)
export function grassTuft(r, blades = 11) {
  const pos = [], nor = [], col = [], idx = [], mix = (a, b, t) => a + (b - a) * t;
  for (let b = 0; b < blades; b++) { const a = r() * 6.283, l = .22 + .34 * r(), w = .006 + .006 * r(), q = .1 * r(), bx = Math.cos(a * 3) * q, bz = Math.sin(a * 3) * q, lean = .12 + .35 * r(), cx = Math.cos(a), cz = Math.sin(a), o = pos.length / 3, t = r();
    for (let k = 0; k <= 3; k++) { const u = k / 3, f = lean * u * u * l * 1.6, y = l * u * (1 - .25 * u * lean), ww = w * (1 - u * .92) * 1.6, g = mix(.28, 1, u); for (const e of [-1, 1]) { pos.push(bx + cx * f - cz * ww * e, y, bz + cz * f + cx * ww * e); nor.push(cx * .35, .9, cz * .35); col.push(g * mix(.42, .72, t * u), g * mix(.6, .66, t), g * mix(.2, .26, t)); } }
    for (let k = 0; k < 3; k++) { const p = o + k * 2; idx.push(p, p + 1, p + 2, p + 1, p + 3, p + 2); } }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3)); g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3)); g.setIndex(idx); return g;
}
