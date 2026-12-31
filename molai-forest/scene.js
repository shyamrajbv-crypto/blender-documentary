// MOLAI — The Forest Man of India (Jadav Payeng, 1979–Present)
// Powered by realistic-cinematic-3d Three.js engine + free_man.blend character exported to assets/hero_man.glb.
import * as THREE from 'three';
import { createStage, loadTextures, V, mix, clamp, smooth, handheld, rng } from './engine/stage.js';
import { wetGround, earth, foliage, weathered } from './engine/shaders.js';
import { grassTuft, loadGLB } from './engine/models.js';

const Q = new URLSearchParams(location.search);
const num = (k, d) => +(Q.get(k) ?? d);
const SHOT_ID = Q.get('shot') || '';

const [shotsSpec, audioEnv] = await Promise.all([
  fetch('./shots.json').then(r => r.json()),
  fetch('./audio/audio_env.json').then(r => r.json()),
]);
const SHOT = SHOT_ID ? shotsSpec.shots.find(s => s.id === SHOT_ID) : shotsSpec.shots[0];
if (!SHOT) throw new Error('Unknown shot: ' + SHOT_ID);

const LOOK_NAME = Q.get('look') || SHOT.look || 'dusk';
const RAIN_AMT = Q.has('rain') ? num('rain', 0) : (SHOT.rain ?? 0);
const MIST_AMT = Q.has('mist') ? num('mist', 1) : (SHOT.mist ?? 1);

const stage = await createStage({
  width: num('w', 540),
  height: num('h', 960),
  sub: num('sub', 1),
  fps: 24,
  look: LOOK_NAME,
  rain: RAIN_AMT,
  mist: MIST_AMT,
  reflections: true,
  shadowSize: 28,
});
const { scene, shared: S, look: L } = stage;
const tex = await loadTextures('./textures/');

const add = (geo, mat, x = 0, y = 0, z = 0, cast = true, recv = true) => {
  const m = new THREE.Mesh(geo, mat);
  m.position.set(x, y, z);
  m.castShadow = cast;
  m.receiveShadow = recv;
  scene.add(m);
  return m;
};

// ---- Noise helpers for sculpted Majuli Island sandbars & distant Assam hills
const h2 = (x, y) => { const n = Math.sin(x * 127.1 + y * 311.7) * 43758.5453; return n - Math.floor(n); };
const vn = (x, y) => {
  const i = Math.floor(x), j = Math.floor(y);
  const u = smooth(0, 1, x - i), v = smooth(0, 1, y - j);
  return mix(mix(h2(i, j), h2(i + 1, j), u), mix(h2(i, j + 1), h2(i + 1, j + 1), u), v);
};
const fbm = (x, y) => 0.55 * vn(x, y) + 0.28 * vn(x * 2.1 + 9, y * 2.1) + 0.17 * vn(x * 4.3, y * 4.3 + 5);

// ---- Wet river channel / silt path at y = 0 (mirror reflection needs y = 0)
const HW = 4.4;
const riverGround = add(
  new THREE.PlaneGeometry(HW * 2 + 1.2, 220).rotateX(-Math.PI / 2).translate(0, 0, -45),
  wetGround(tex, S, {
    wetness: LOOK_NAME === 'dusk' ? 0.85 : 1.0,
    puddles: LOOK_NAME === 'dusk' ? 0.42 : (LOOK_NAME === 'night' ? 0.65 : 0.52),
    markings: false,
    halfWidth: HW,
    tile: 1.8,
  }),
  0, 0, 0, false, true
);
stage.hideInMirror(riverGround);

// ---- Sculpted sandbar banks rising gently beside the wet Brahmaputra channel
const bankMat = earth(tex, {
  mossTint: LOOK_NAME === 'dusk' ? [0.78, 0.72, 0.56] : [0.85, 1.25, 0.62],
  rockTint: LOOK_NAME === 'dusk' ? [0.74, 0.64, 0.52] : [0.64, 0.56, 0.46],
  steep: 0.28,
});
function groundY(x, z) {
  const ax = Math.abs(x);
  if (ax <= HW) return 0;
  const d = ax - HW;
  const riverMeander = Math.sin(z * 0.045) * 0.35;
  return smooth(0, 3.2, d) * (0.45 + 1.35 * fbm(x * 0.08, z * 0.08)) +
         Math.max(0, d - 6.0) * 0.05 +
         (fbm(x * 0.28, z * 0.28) - 0.5) * smooth(0, 3.0, d) * 0.75 +
         riverMeander * smooth(0, 5, d) * 0.12;
}
function makeBank(x0, x1) {
  const g = new THREE.PlaneGeometry(Math.abs(x1 - x0), 220, 72, 160)
    .rotateX(-Math.PI / 2)
    .translate((x0 + x1) / 2, 0, -45);
  const p = g.attributes.position;
  for (let i = 0; i < p.count; i++) p.setY(i, groundY(p.getX(i), p.getZ(i)) - 0.03);
  g.computeVertexNormals();
  return g;
}
add(makeBank(HW - 0.25, 95), bankMat, 0, 0, 0, false, true);
add(makeBank(-95, -HW + 0.25), bankMat, 0, 0, 0, false, true);

// ---- Layered distant Assam hills separated by volumetric haze
const hillMat = earth(tex, {
  mossTint: LOOK_NAME === 'goldenHour' ? [0.95, 1.05, 0.55] : [0.55, 0.72, 0.62],
  rockTint: [0.52, 0.48, 0.44],
  steep: 0.35,
});
[[-60, -140, 22, 1], [40, -210, 48, 2], [-30, -320, 88, 3]].forEach(([x, z, top, s]) => {
  const g = new THREE.PlaneGeometry(680, 1, 260, 10);
  const p = g.attributes.position;
  for (let i = 0; i < p.count; i++) {
    const X = p.getX(i), v = p.getY(i) + 0.5;
    p.setXYZ(i, X, mix(-18, top * (0.35 + 0.95 * fbm(X * 0.008 + s * 7, s)) + (vn(X * 0.3, s) - 0.4) * 1.8, v ** 0.8), (1 - v) * 65);
  }
  g.computeVertexNormals();
  add(g, hillMat, x, 0, z, false, true);
});

// ---- Procedural sparse outward-normal leaf texture (from SKILL.md: prevents confetti discs!)
const R0 = rng(1979);
const leafTex = (() => {
  const c = document.createElement('canvas'); c.width = c.height = 256;
  const ctx = c.getContext('2d');
  for (let i = 0; i < 240; i++) {
    const a = R0() * 6.283, d = 110 * Math.sqrt(R0());
    ctx.save();
    ctx.translate(128 + Math.cos(a) * d, 128 + Math.sin(a) * d);
    ctx.rotate(R0() * 6.283);
    const hue = LOOK_NAME === 'goldenHour' ? (72 + 34 * R0()) : (88 + 30 * R0());
    const sat = 26 + 22 * R0();
    const lit = 19 + 23 * R0();
    ctx.fillStyle = `hsl(${hue},${sat}%,${lit}%)`;
    ctx.beginPath(); ctx.ellipse(0, 0, 9.0, 3.3, 0, 0, 7); ctx.fill();
    ctx.restore();
  }
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
})();

function makeLeafCards(n, radFn, y0, y1, size, seed) {
  const r = rng(seed);
  const pos = [], nor = [], uv = [], idx = [];
  const v = V(), q = new THREE.Quaternion(), e = new THREE.Euler();
  for (let i = 0; i < n; i++) {
    const u = r(), y = mix(y0, y1, u), rad = radFn(u) * Math.sqrt(r()), a = r() * 6.283;
    const cx = Math.cos(a) * rad, cz = Math.sin(a) * rad, s = size * (0.72 + 0.58 * r());
    q.setFromEuler(e.set(r() * 3.1, r() * 6.28, r() * 3.1));
    for (const [px, py] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) {
      v.set(px * s, py * s, 0).applyQuaternion(q);
      pos.push(cx + v.x, y + v.y, cz + v.z);
      v.set(cx, (y - (y0 + y1) / 2) * 0.72 + 0.45, cz).normalize();
      nor.push(v.x, v.y, v.z);
      uv.push(px * 0.5 + 0.5, py * 0.5 + 0.5);
    }
    const o = i * 4;
    idx.push(o, o + 1, o + 2, o, o + 2, o + 3);
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  g.setIndex(idx);
  return g;
}

const barkMat = new THREE.MeshStandardMaterial({
  map: tex.rock.map, normalMap: tex.rock.normalMap, roughnessMap: tex.rock.roughnessMap,
  color: 0x5c4b3c, roughness: 0.92, metalness: 0.0,
});
const bambooMat = new THREE.MeshStandardMaterial({
  color: 0x6b7f40, roughness: 0.55, metalness: 0.0,
});
const leafMat = foliage(new THREE.MeshStandardMaterial({
  map: leafTex, roughness: 0.62, metalness: 0.0,
}), S, L, { sway: 0.014, glow: LOOK_NAME === 'goldenHour' ? 1.15 : 0.65, alphaTest: 0.25 });

// ---- Story-reactive Growth System (InstancedMesh with deterministic birth threshold!)
const growthGroups = []; // { mesh, items: [{x,y,z,rot,scale,tilt,birth,col}], hasBase: bool }
function addInstancedGrowth(geo, mat, items, castShadow = true) {
  const mesh = new THREE.InstancedMesh(geo, mat, items.length);
  mesh.castShadow = castShadow;
  mesh.receiveShadow = true;
  mesh.frustumCulled = false;
  items.forEach((it, i) => mesh.setColorAt(i, it.col));
  if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
  scene.add(mesh);
  growthGroups.push({ mesh, items });
  return mesh;
}

const dummy = new THREE.Object3D();
function applyGrowth(g) {
  for (const grp of growthGroups) {
    const { mesh, items } = grp;
    for (let i = 0; i < items.length; i++) {
      const it = items[i];
      const f = clamp((g - it.birth) / 0.14);
      const s = f * f * (3 - 2 * f);
      if (s <= 0.004) {
        dummy.position.set(it.x, -50, it.z);
        dummy.scale.set(0.0001, 0.0001, 0.0001);
      } else {
        dummy.position.set(it.x, it.y, it.z);
        dummy.rotation.set(it.tx, it.ry, it.tz);
        dummy.scale.set(it.sx * mix(0.25, 1.0, s), it.sy * s, it.sz * mix(0.25, 1.0, s));
      }
      dummy.updateMatrix();
      mesh.setMatrixAt(i, dummy.matrix);
    }
    mesh.instanceMatrix.needsUpdate = true;
  }
}

// 1) Towering tropical canopy trees (680 instances)
{
  const r = rng(101);
  const trunkGeo = new THREE.CylinderGeometry(0.14, 0.34, 6.2, 8).translate(0, 3.0, 0);
  const crownGeo = makeLeafCards(26, u => mix(2.2, 1.15, Math.abs(u - 0.52) * 1.6), 3.6, 8.8, 1.35, 202);
  const trunks = [], crowns = [];
  for (let i = 0; i < 680; i++) {
    const side = r() < 0.5 ? -1 : 1;
    const dist = HW + 1.8 + Math.pow(r(), 1.45) * 44.0;
    const z = mix(-115, 24, r());
    // Keep narrow hero clearing around (0, -2) slightly framed, never blocking camera!
    const x = side * dist;
    if (Math.abs(z) < 7 && Math.abs(x) < HW + 3.2) continue;
    const y = groundY(x, z) - 0.18;
    const sc = 0.62 + r() * 1.15;
    const birth = r() < 0.12 ? mix(0.18, 0.35, r()) : mix(0.32, 0.90, r());
    const ry = r() * 6.283;
    const tx = (r() - 0.5) * 0.10, tz = (r() - 0.5) * 0.10;
    const cTrunk = new THREE.Color().setHSL(0.08 + (r() - 0.5) * 0.03, 0.18, 0.45 + r() * 0.28);
    const cLeaf = new THREE.Color().setHSL(0.26 + (r() - 0.5) * 0.09, 0.30 + r() * 0.20, 0.58 + r() * 0.32);
    trunks.push({ x, y, z, ry, tx, tz, sx: sc, sy: sc * (0.85 + r() * 0.38), sz: sc, birth, col: cTrunk });
    crowns.push({ x, y, z, ry, tx, tz, sx: sc, sy: sc * (0.85 + r() * 0.38), sz: sc, birth, col: cLeaf });
  }
  addInstancedGrowth(trunkGeo, barkMat, trunks, true);
  addInstancedGrowth(crownGeo, leafMat, crowns, true);
}

// 2) Tall Majuli Bamboo Groves (360 stalks — iconic Molai signature, first to sprout at growth 0.03!)
{
  const r = rng(303);
  const stalkGeo = new THREE.CylinderGeometry(0.032, 0.055, 5.8, 6).translate(0, 2.85, 0);
  const tuftGeo = makeLeafCards(8, u => 0.75 * (1 - u * 0.3), 2.8, 6.2, 0.55, 404);
  const stalks = [], tufts = [];
  for (let g = 0; g < 24; g++) {
    const side = g % 2 === 0 ? -1 : 1;
    const gx = side * (HW + 0.8 + Math.pow(r(), 1.3) * 14.0);
    const gz = mix(-48, 12, r());
    const clumpBirth = g < 3 ? mix(0.01, 0.06, r()) : mix(0.16, 0.48, r());
    for (let k = 0; k < 15; k++) {
      const a = r() * 6.283, rad = r() * 1.15;
      const x = gx + Math.cos(a) * rad, z = gz + Math.sin(a) * rad;
      const y = groundY(x, z) - 0.12;
      const sc = 0.65 + r() * 0.85;
      const cB = new THREE.Color().setHSL(0.22 + (r() - 0.5) * 0.04, 0.35, 0.50 + r() * 0.25);
      const cL = new THREE.Color().setHSL(0.25 + (r() - 0.5) * 0.06, 0.38, 0.60 + r() * 0.28);
      const tx = (r() - 0.5) * 0.22, tz = (r() - 0.5) * 0.22;
      stalks.push({ x, y, z, ry: r() * 6.28, tx, tz, sx: sc, sy: sc * (0.8 + r() * 0.45), sz: sc, birth: clumpBirth, col: cB });
      tufts.push({ x, y, z, ry: r() * 6.28, tx, tz, sx: sc, sy: sc * (0.8 + r() * 0.45), sz: sc, birth: clumpBirth, col: cL });
    }
  }
  addInstancedGrowth(stalkGeo, bambooMat, stalks, true);
  addInstancedGrowth(tuftGeo, leafMat, tufts, false);
}

// 3) Dense riverbank bushes (750 instances)
{
  const r = rng(505);
  const bushGeo = makeLeafCards(10, u => mix(0.85, 0.45, u), 0.15, 1.35, 0.65, 606);
  const bushes = [];
  for (let i = 0; i < 750; i++) {
    const side = r() < 0.5 ? -1 : 1;
    const x = side * (HW + 0.4 + Math.pow(r(), 1.6) * 24.0);
    const z = mix(-68, 18, r());
    const y = groundY(x, z) - 0.08;
    const sc = 0.6 + r() * 1.1;
    const birth = mix(0.20, 0.85, r());
    const col = new THREE.Color().setHSL(0.24 + (r() - 0.5) * 0.08, 0.32, 0.52 + r() * 0.30);
    bushes.push({ x, y, z, ry: r() * 6.28, tx: 0, tz: 0, sx: sc, sy: sc * (0.75 + r() * 0.5), sz: sc, birth, col });
  }
  addInstancedGrowth(bushGeo, leafMat, bushes, false);
}

// 4) Vertex-colored real grass blades (3,600 tufts along the banks — no alpha halo!)
// Bias extra density right along ±HW to organically break up the straight bank/river edge!
{
  const r = rng(707);
  const grassGeo = grassTuft(r, 9);
  const grassMat = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.72, side: THREE.DoubleSide });
  const tufts = [];
  for (let i = 0; i < 4400; i++) {
    const side = r() < 0.5 ? -1 : 1;
    const edgeCluster = i < 1200;
    const x = side * (edgeCluster
      ? (HW - 0.55 + r() * 2.1)
      : (HW - 0.25 + Math.pow(r(), 1.65) * 19.0));
    const z = mix(-56, 18, r());
    const y = groundY(x, z) - 0.04;
    const sc = edgeCluster ? (0.95 + r() * 1.45) : (0.75 + r() * 1.4);
    const birth = edgeCluster ? mix(0.08, 0.55, r()) : mix(0.14, 0.82, r());
    const col = new THREE.Color().setHSL(0.22 + (r() - 0.5) * 0.07, 0.26, 0.66 + r() * 0.30);
    tufts.push({ x, y, z, ry: r() * 6.28, tx: (r() - 0.5) * 0.14, tz: (r() - 0.5) * 0.14, sx: sc, sy: sc, sz: sc, birth, col });
  }
  addInstancedGrowth(grassGeo, grassMat, tufts, false);
}

// 5) Mossy riverbank boulders & smooth river stones breaking up the straight channel edge in all acts!
{
  const r = rng(808);
  const stoneGeo = new THREE.DodecahedronGeometry(0.45, 1);
  const stoneMat = new THREE.MeshStandardMaterial({
    map: tex.rock.map, normalMap: tex.rock.normalMap, roughnessMap: tex.rock.roughnessMap,
    color: 0x625a50, roughness: 0.84, metalness: 0.0,
  });
  const stones = new THREE.InstancedMesh(stoneGeo, stoneMat, 160);
  stones.castShadow = true; stones.receiveShadow = true;
  const dm = new THREE.Object3D();
  for (let i = 0; i < 160; i++) {
    const side = i % 2 === 0 ? -1 : 1;
    const x = side * (HW - 0.85 + r() * 2.8);
    const z = mix(-58, 16, r());
    const sc = 0.42 + r() * 1.15;
    dm.position.set(x, groundY(x, z) - 0.12 * sc, z);
    dm.rotation.set(r() * 3, r() * 6.28, r() * 3);
    dm.scale.set(sc * (0.8 + r() * 0.7), sc * (0.38 + r() * 0.32), sc * (0.8 + r() * 0.8));
    dm.updateMatrix();
    stones.setMatrixAt(i, dm.matrix);
    stones.setColorAt(i, new THREE.Color().setHSL(0.08 + (r() - 0.5) * 0.04, 0.12, 0.42 + r() * 0.30));
  }
  if (stones.instanceColor) stones.instanceColor.needsUpdate = true;
  scene.add(stones);
}

// 6) Hero close bamboo saplings visible right beside him in Acts 1-2 (the first seeds he planted!)
{
  const r = rng(1980);
  const sapGeo = new THREE.CylinderGeometry(0.018, 0.032, 2.3, 6).translate(0, 1.12, 0);
  const sapLeaf = makeLeafCards(5, u => 0.42 * (1 - u * 0.2), 1.0, 2.5, 0.32, 1981);
  const sapStalks = [], sapLeaves = [];
  for (const [cx, cz, b] of [[-1.35, -2.1, 0.01], [1.45, -2.8, 0.02], [-1.75, -3.5, 0.03], [1.95, -1.6, 0.05]]) {
    for (let k = 0; k < 5; k++) {
      const a = r() * 6.28, rad = r() * 0.45;
      const x = cx + Math.cos(a) * rad, z = cz + Math.sin(a) * rad;
      const sc = 0.65 + r() * 0.65;
      const tx = (r() - 0.5) * 0.24, tz = (r() - 0.5) * 0.24;
      sapStalks.push({ x, y: -0.05, z, ry: r() * 6.28, tx, tz, sx: sc, sy: sc, sz: sc, birth: b, col: new THREE.Color(0x6d8e3e) });
      sapLeaves.push({ x, y: -0.05, z, ry: r() * 6.28, tx, tz, sx: sc, sy: sc, sz: sc, birth: b, col: new THREE.Color(0x88b24c) });
    }
  }
  addInstancedGrowth(sapGeo, bambooMat, sapStalks, true);
  addInstancedGrowth(sapLeaf, leafMat, sapLeaves, false);
}

// ---- Handcrafted Story Props (Weathered Wood, Boat, Timber Bench Seat, Lantern Posts!)
const woodMat = weathered(tex, { color: 0x5f4632, metalness: 0.05, roughness: 0.84, kind: 'rust', amount: 0.35 });
const steelMat = weathered(tex, { color: 0x454a4d, metalness: 0.85, roughness: 0.42, kind: 'rust', amount: 0.65 });
const lanternGlassMat = new THREE.MeshStandardMaterial({
  color: 0xffffff, emissive: 0xffb35c, emissiveIntensity: LOOK_NAME === 'goldenHour' ? 4.0 : 16.0,
  roughness: 0.15,
});

// Wooden weathered bench/log seat (exact height y = 0.46m for `sit`, `seated`, `rise` clips!)
const benchGroup = new THREE.Group();
const benchTop = new THREE.Mesh(new THREE.BoxGeometry(1.18, 0.085, 0.48), woodMat);
benchTop.position.set(0, 0.4175, 0); benchTop.castShadow = benchTop.receiveShadow = true;
benchGroup.add(benchTop);
for (const lx of [-0.42, 0.42]) {
  const leg = new THREE.Mesh(new THREE.CylinderGeometry(0.062, 0.072, 0.41, 8), woodMat);
  leg.position.set(lx, 0.205, 0); leg.castShadow = leg.receiveShadow = true;
  benchGroup.add(leg);
}
benchGroup.visible = ['sit', 'seated', 'rise'].includes(SHOT.clip);
scene.add(benchGroup);
stage.contactShadow(benchGroup, { width: 1.28, length: 0.56, strength: 0.78, box: true });

// Traditional Majuli wooden river boat resting on the left bank
const boat = new THREE.Group();
const hullGeo = new THREE.CylinderGeometry(0.48, 0.34, 4.4, 12, 1, false, 0, Math.PI);
hullGeo.rotateZ(Math.PI / 2); hullGeo.rotateX(Math.PI / 2); hullGeo.scale(1, 0.65, 1);
const hull = new THREE.Mesh(hullGeo, woodMat); hull.position.y = 0.34; hull.castShadow = hull.receiveShadow = true;
boat.add(hull);
for (const sx of [-0.9, 0.0, 0.9]) {
  const plank = new THREE.Mesh(new THREE.BoxGeometry(0.24, 0.05, 0.86), woodMat);
  plank.position.set(sx, 0.32, 0); plank.castShadow = true; boat.add(plank);
}
boat.position.set(-2.95, -0.02, -5.8); boat.rotation.y = 0.48;
scene.add(boat);
stage.contactShadow(boat, { width: 4.5, length: 1.2, strength: 0.75, box: true });

// Hero timber hurricane lantern posts flanking the river trail (warm glow reflecting in puddles!)
const lanternPositions = [
  V(2.55, 0, -1.6),
  V(-2.75, 0, -9.8),
  V(2.85, 0, -19.5),
  V(-2.95, 0, -30.0),
];
const lanternBulbs = [];
const lanternLights = [];
for (let i = 0; i < lanternPositions.length; i++) {
  const lp = lanternPositions[i];
  const g = new THREE.Group();
  const post = new THREE.Mesh(new THREE.CylinderGeometry(0.055, 0.075, 2.35, 8), woodMat);
  post.position.y = 1.17; post.castShadow = true; g.add(post);
  const arm = new THREE.Mesh(new THREE.BoxGeometry(0.45, 0.045, 0.045), steelMat);
  arm.position.set(lp.x > 0 ? -0.20 : 0.20, 2.28, 0); g.add(arm);
  const cap = new THREE.Mesh(new THREE.ConeGeometry(0.11, 0.09, 8), steelMat);
  cap.position.set(lp.x > 0 ? -0.38 : 0.38, 2.22, 0); g.add(cap);
  const glass = new THREE.Mesh(new THREE.CylinderGeometry(0.068, 0.062, 0.20, 12), lanternGlassMat);
  glass.position.set(lp.x > 0 ? -0.38 : 0.38, 2.09, 0); g.add(glass);
  g.position.copy(lp);
  scene.add(g);
  const worldBulb = V(lp.x + (lp.x > 0 ? -0.38 : 0.38), 2.09, lp.z);
  lanternBulbs.push(worldBulb);
  if (i < 2) {
    const pt = new THREE.PointLight(0xffa855, LOOK_NAME === 'goldenHour' ? 4 : 22, 13, 1.6);
    pt.position.copy(worldBulb);
    scene.add(pt);
    lanternLights.push(pt);
  }
}

// Volumetric light beams (warm lantern cones at dusk/night, golden god-rays during goldenHour!)
const nearBeams = [
  stage.addBeam({ color: [1.0, 0.68, 0.32], strength: LOOK_NAME === 'goldenHour' ? 3.2 : 9.0, intensity: LOOK_NAME === 'goldenHour' ? 40 : 100, inner: 0.28, outer: 0.92, range: 9.5, falloff: 0.06, light: false }),
  stage.addBeam({ color: [1.0, 0.72, 0.38], strength: LOOK_NAME === 'goldenHour' ? 2.8 : 7.5, intensity: LOOK_NAME === 'goldenHour' ? 35 : 85, inner: 0.30, outer: 0.95, range: 9.5, falloff: 0.06, light: false }),
  stage.addBeam({ color: [1.0, 0.84, 0.56], strength: LOOK_NAME === 'goldenHour' ? 11.5 : 0.0, intensity: 0, inner: 0.14, outer: 0.42, range: 36, falloff: 0.03, light: false }),
  stage.addBeam({ color: [1.0, 0.80, 0.48], strength: LOOK_NAME === 'goldenHour' ? 9.5 : 0.0, intensity: 0, inner: 0.16, outer: 0.46, range: 34, falloff: 0.03, light: false }),
];

// Soft glowing fireflies drifting during calm night breakdown & dusk!
const ffCount = 140;
const ffPos = new Float32Array(ffCount * 3);
const ffSeeds = [];
const rff = rng(909);
for (let i = 0; i < ffCount; i++) {
  ffPos[i * 3] = (rff() - 0.5) * 14.0;
  ffPos[i * 3 + 1] = 0.45 + rff() * 3.8;
  ffPos[i * 3 + 2] = mix(-18, 6, rff());
  ffSeeds.push([rff() * 6.28, 0.6 + rff() * 1.4, rff() * 6.28]);
}
const ffGeo = new THREE.BufferGeometry();
ffGeo.setAttribute('position', new THREE.BufferAttribute(ffPos, 3));
// Soft radial bokeh glow sprite so fireflies never look like square pixels
const ffTex = (() => {
  const c = document.createElement('canvas'); c.width = c.height = 64;
  const ctx = c.getContext('2d');
  const g = ctx.createRadialGradient(32, 32, 1, 32, 32, 31);
  g.addColorStop(0.0, 'rgba(255,244,196,1.0)');
  g.addColorStop(0.28, 'rgba(255,202,96,0.85)');
  g.addColorStop(0.65, 'rgba(255,155,40,0.22)');
  g.addColorStop(1.0, 'rgba(255,120,20,0.0)');
  ctx.fillStyle = g; ctx.fillRect(0, 0, 64, 64);
  return new THREE.CanvasTexture(c);
})();
const ffMat = new THREE.PointsMaterial({
  map: ffTex, color: 0xffd27a, size: 0.22, transparent: true,
  opacity: LOOK_NAME === 'night' && RAIN_AMT < 0.2 ? 0.92 : 0.0,
  blending: THREE.AdditiveBlending, depthWrite: false,
});
const fireflies = new THREE.Points(ffGeo, ffMat);
scene.add(fireflies);

// ---- Load EXACT free_man.blend character + outfit + 12 baked Kimodo actions from hero_man.glb!
const heroGLTF = await loadGLB('./assets/hero_man.glb');
const manRoot = new THREE.Group();
const manInner = heroGLTF.scene;
manInner.traverse(o => {
  if (o.isMesh) {
    o.castShadow = true;
    o.receiveShadow = true;
    for (const m of [].concat(o.material)) {
      if (m.isMeshStandardMaterial) {
        m.envMapIntensity = 1.45;
        // Guard against exported metallic=1 turning cloth/skin dark; soften knitwear specular
        if (m.metalness > 0.4 && !/metal|shoe/i.test(m.name)) m.metalness = 0.04;
        if (/sweater|shirt|knit/i.test(m.name) || /sweater|shirt|knit/i.test(o.name)) {
          m.roughness = 0.94;
          m.color.multiplyScalar(0.76);
        } else if (/pant|trouser/i.test(m.name) || /pant|trouser/i.test(o.name)) {
          m.roughness = 0.92;
        }
        m.needsUpdate = true;
      }
    }
  }
});
// Ground feet accurately to y = 0 in rest pose
manInner.updateMatrixWorld(true);
const b0 = new THREE.Box3().setFromObject(manInner);
const scaleFix = (b0.max.y - b0.min.y) > 0.2 ? (1.76 / (b0.max.y - b0.min.y)) : 1.0;
manInner.scale.setScalar(scaleFix);
manInner.updateMatrixWorld(true);
const b1 = new THREE.Box3().setFromObject(manInner);
manInner.position.y -= b1.min.y;
manRoot.add(manInner);
scene.add(manRoot);
stage.contactShadow(manRoot, { width: 0.65, length: 0.65, strength: 0.82 });

// Match clip from GLB animations (case-insensitive substring match against SHOT.clip!)
const mixer = new THREE.AnimationMixer(manInner);
const clips = heroGLTF.animations || [];
console.log('HERO CLIPS:', clips.map(c => `${c.name}(${c.duration.toFixed(2)}s)`).join(', '));
const targetClipName = SHOT.clip || 'stand';
const chosenClip = clips.find(c => c.name.toLowerCase() === targetClipName.toLowerCase())
  || clips.find(c => c.name.toLowerCase().includes(targetClipName.toLowerCase()))
  || clips[0];
let activeAction = null;
if (chosenClip) {
  activeAction = mixer.clipAction(chosenClip);
  activeAction.reset();
  activeAction.play();
}

// Helper: sample audio kick/bass energy at global time t
function audioAt(t) {
  const idx = Math.max(0, Math.min(audioEnv.frames - 1, Math.floor(t * audioEnv.fps)));
  return { rms: audioEnv.rms[idx] || 0, bass: audioEnv.bass[idx] || 0 };
}

// Helper: convert our shot duration into global time t & normalized u
const shotDur = Math.max(0.01, SHOT.end - SHOT.start);

function poseAt(localT) {
  const u = clamp(localT / shotDur);
  const globalT = SHOT.start + localT;
  const g0 = SHOT.growth ?? 0;
  const g1 = SHOT.growth_end ?? g0;
  applyGrowth(mix(g0, g1, u));

  // Position character smoothly
  const p0 = SHOT.man_pos || [0, 0, -2.0];
  const p1 = SHOT.man_move || p0;
  const mx = mix(p0[0], p1[0], u), mz = mix(p0[2], p1[2], u);
  manRoot.position.set(mx, 0, mz);
  // Adjust for glTF exported +X forward vs Blender +X forward: local +X -> world angle = yaw
  manRoot.rotation.y = (SHOT.man_yaw ?? 0) - Math.PI / 2;

  if (benchGroup.visible) {
    // Rotate +90° relative to manRoot so his thighs sit cleanly across the bench front edge!
    const yaw = manRoot.rotation.y;
    benchGroup.position.set(mx, 0, mz);
    benchGroup.rotation.y = yaw + Math.PI / 2;
  }

  // Deterministic animation scrub
  if (activeAction && chosenClip) {
    const cd = Math.max(0.05, chosenClip.duration);
    const animT = (SHOT.clip === 'sit' || SHOT.clip === 'rise')
      ? Math.min(localT, cd - 0.02)
      : (localT % cd);
    mixer.setTime(animT);
    manInner.updateMatrixWorld(true);
  }

  // Lantern gentle flicker + audio pulse
  const { bass } = audioAt(globalT);
  lanternLights.forEach((pt, i) => {
    const base = LOOK_NAME === 'goldenHour' ? 4 : 22;
    pt.intensity = base * (1 + 0.05 * Math.sin(globalT * 27 + i) + 0.04 * Math.sin(globalT * 43));
  });

  // Aim volumetric beams
  nearBeams[0].aim(lanternBulbs[0], V(0, -1, 0));
  nearBeams[1].aim(lanternBulbs[1], V(0, -1, 0));
  if (LOOK_NAME === 'goldenHour') {
    nearBeams[2].aim(V(16, 17, -14), V(-0.62, -0.58, 0.35));
    nearBeams[3].aim(V(14, 15, -24), V(-0.58, -0.54, 0.42));
  }

  // Drift fireflies softly during calm night
  if (ffMat.opacity > 0.01) {
    const pa = ffGeo.attributes.position.array;
    for (let i = 0; i < ffCount; i++) {
      const [s0, sp, s1] = ffSeeds[i];
      pa[i * 3 + 1] += Math.sin(globalT * sp + s0) * 0.0025;
      pa[i * 3] += Math.cos(globalT * sp * 0.7 + s1) * 0.002;
    }
    ffGeo.attributes.position.needsUpdate = true;
  }

  return { globalT, bass, u };
}

stage.onUpdate(localT => {
  poseAt(localT);
});

stage.onCamera(localT => {
  const u = clamp(localT / shotDur);
  const globalT = SHOT.start + localT;
  const { bass } = audioAt(globalT);
  // Punchy beat-synced FOV pulse & micro shake on hardstyle drops!
  const isDrop = (globalT >= 36.4 && globalT <= 78.1) || (globalT >= 97.0);
  const kickAmt = isDrop ? Math.max(0, bass - 0.55) * 2.2 : 0;

  const c = SHOT.cam;
  const pos = V(mix(c.pos0[0], c.pos1[0], u), mix(c.pos0[1], c.pos1[1], u), mix(c.pos0[2], c.pos1[2], u));
  const tgt = V(mix(c.t0[0], c.t1[0], u), mix(c.t0[1], c.t1[1], u), mix(c.t0[2], c.t1[2], u));
  pos.x += handheld(globalT, 1.1, 0.014 + kickAmt * 0.015);
  pos.y += handheld(globalT, 2.3, 0.012 + kickAmt * 0.018);
  tgt.x += handheld(globalT, 3.7, 0.018);
  tgt.y += handheld(globalT, 4.9, 0.014);

  const fov = mix(c.fov0, c.fov1, u) - kickAmt * 1.45;
  return { pos, target: tgt, fov, shot: 0, exposure: LOOK_NAME === 'night' ? 1.18 : 1.0 };
});

poseAt(0);
stage.ready();
