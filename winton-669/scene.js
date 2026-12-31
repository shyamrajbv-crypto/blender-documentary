// THE RESCUE OF THE 669 — Sir Nicholas Winton (Prague 1939 -> BBC 1988)
// Multi-location, multi-character, custom outfits, beat-synced actions & 39.13s main drop!
import * as THREE from 'three';
import * as SkeletonUtils from 'three/addons/utils/SkeletonUtils.js';
import { createStage, loadTextures, V, mix, clamp, smooth, handheld, rng } from './engine/stage.js';
import { wetGround, weathered, earth } from './engine/shaders.js';
import { loadGLB } from './engine/models.js';

const Q = new URLSearchParams(location.search);
const num = (k, d) => +(Q.get(k) ?? d);
const SHOT_ID = Q.get('shot') || '';

const [shotsSpec, audioEnv] = await Promise.all([
  fetch('./shots.json').then(r => r.json()),
  fetch('./audio/audio_env.json').then(r => r.json()),
]);
const SHOT = SHOT_ID ? shotsSpec.shots.find(s => s.id === SHOT_ID) : shotsSpec.shots[0];
if (!SHOT) throw new Error('Unknown shot: ' + SHOT_ID);

const LOC = SHOT.loc;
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
  shadowSize: LOC === 'hotel' ? 14 : 30,
});
const { scene, shared: S } = stage;
const tex = await loadTextures('./textures/');

const add = (geo, mat, x = 0, y = 0, z = 0, cast = true, recv = true, parent = scene) => {
  const m = new THREE.Mesh(geo, mat);
  m.position.set(x, y, z);
  m.castShadow = cast;
  m.receiveShadow = recv;
  parent.add(m);
  return m;
};

// ---- Shared PBR materials
const brickMat = new THREE.MeshStandardMaterial({
  map: tex.concrete.map, normalMap: tex.concrete.normalMap, roughnessMap: tex.concrete.roughnessMap,
  color: 0x4b4744, roughness: 0.88, metalness: 0.0,
});
const plasterMat = new THREE.MeshStandardMaterial({
  map: tex.concrete.map, normalMap: tex.concrete.normalMap, roughnessMap: tex.concrete.roughnessMap,
  color: 0x625a52, roughness: 0.90, metalness: 0.0,
});
const darkWoodMat = weathered(tex, { color: 0x4a3425, metalness: 0.04, roughness: 0.82, kind: 'rust', amount: 0.12 });
const steelMat = weathered(tex, { color: 0x22262b, metalness: 0.78, roughness: 0.48, kind: 'rust', amount: 0.10 });
const brassMat = weathered(tex, { color: 0xc29c52, metalness: 0.90, roughness: 0.30, kind: 'rust', amount: 0.08 });
const paperMat = new THREE.MeshStandardMaterial({ color: 0xbcb3a0, roughness: 0.88, metalness: 0.0 });
const yellowFileMat = new THREE.MeshStandardMaterial({ color: 0xdab438, roughness: 0.68, metalness: 0.0 });
const warmWinMat = new THREE.MeshStandardMaterial({
  color: 0xffdfab, emissive: 0xffad55, emissiveIntensity: LOC === 'hall' ? 0.55 : (LOOK_NAME === 'goldenHour' ? 1.2 : 2.1), roughness: 0.25,
});
const bulbMat = new THREE.MeshStandardMaterial({
  color: 0xffffff, emissive: 0xffc070, emissiveIntensity: LOC === 'hotel' ? 4.8 : (LOOK_NAME === 'goldenHour' ? 3.5 : 10.0),
});
const headlightMat = new THREE.MeshStandardMaterial({
  color: 0xffffff, emissive: 0xffecc2, emissiveIntensity: 9.5,
});
const leatherMat = weathered(tex, { color: 0x4e3222, metalness: 0.06, roughness: 0.62, kind: 'rust', amount: 0.10 });

// ---- Ground plane (wet mirror reflections at y = 0 outdoors; dry polished wood indoors!)
const gHalf = LOC === 'hotel' ? 8 : (LOC === 'hall' ? 14 : 6.0);
const gLen = LOC === 'hotel' ? 16 : (LOC === 'hall' ? 32 : 120);
const ground = add(
  new THREE.PlaneGeometry(gHalf * 2 + 6, gLen).rotateX(-Math.PI / 2).translate(0, 0, LOC === 'station' ? -15 : -8),
  wetGround(tex, S, {
    wetness: LOC === 'hotel' ? 0.12 : (LOC === 'hall' ? 0.32 : 0.95),
    puddles: (LOC === 'hotel' || LOC === 'hall') ? 0.0 : (LOOK_NAME === 'goldenHour' ? 0.42 : 0.58),
    markings: false, halfWidth: gHalf, tile: 1.6,
  }),
  0, 0, 0, false, true
);
stage.hideInMirror(ground);

// ---- Build distinct cinematic props per location!
const beams = [];
const flickerLights = [];
let trainGroup = null;
const trainWheels = [];
let steamParticles = null;
const steamSeeds = [];

function addLampPost(x, z, side = 1, h = 4.4, lightPower = 18) {
  const g = new THREE.Group();
  add(new THREE.CylinderGeometry(0.055, 0.095, h, 10), steelMat, 0, h / 2, 0, true, true, g);
  add(new THREE.BoxGeometry(0.65, 0.05, 0.05), steelMat, side * 0.28, h - 0.1, 0, true, true, g);
  const bx = side * 0.56;
  add(new THREE.ConeGeometry(0.22, 0.14, 10), steelMat, bx, h - 0.15, 0, true, true, g);
  add(new THREE.SphereGeometry(0.10, 12, 10), bulbMat, bx, h - 0.26, 0, false, false, g);
  g.position.set(x, 0, z);
  scene.add(g);
  const wp = V(x + bx, h - 0.26, z);
  if (lightPower > 0) {
    const pt = new THREE.PointLight(0xffb466, LOOK_NAME === 'goldenHour' ? lightPower * 0.25 : lightPower, 14, 1.5);
    pt.position.copy(wp);
    scene.add(pt);
    flickerLights.push([pt, pt.intensity]);
  }
  return wp;
}

function addSuitcase(x, z, rot = 0.2, col = 0x4f3524) {
  const g = new THREE.Group();
  const mat = new THREE.MeshStandardMaterial({ color: col, roughness: 0.68, metalness: 0.08 });
  add(new THREE.BoxGeometry(0.56, 0.36, 0.18), mat, 0, 0.18, 0, true, true, g);
  add(new THREE.BoxGeometry(0.14, 0.05, 0.04), brassMat, 0, 0.38, 0, true, true, g);
  g.position.set(x, 0, z); g.rotation.y = rot; scene.add(g);
  stage.contactShadow(g, { width: 0.62, length: 0.26, strength: 0.72, box: true });
}

function makeChair(x, z, yaw = 0) {
  const g = new THREE.Group();
  // Exact seat height 0.46m for free_man.blend sit/seated/rise clips!
  add(new THREE.BoxGeometry(0.46, 0.05, 0.46), darkWoodMat, 0, 0.435, 0, true, true, g);
  for (const [lx, lz] of [[-0.19, -0.19], [0.19, -0.19], [-0.19, 0.19], [0.19, 0.19]]) {
    add(new THREE.CylinderGeometry(0.024, 0.028, 0.42, 6), darkWoodMat, lx, 0.21, lz, true, true, g);
  }
  add(new THREE.BoxGeometry(0.46, 0.42, 0.04), darkWoodMat, 0, 0.66, -0.21, true, true, g);
  g.position.set(x, 0, z);
  g.rotation.y = yaw;
  scene.add(g);
  stage.contactShadow(g, { width: 0.56, length: 0.56, strength: 0.75, box: true });
  return g;
}

if (LOC === 'street') {
  // ---- 1939 Prague cobbled street flanked by weathered facades & glowing windows
  const r = rng(1939);
  for (const side of [-1, 1]) {
    for (let z = 12; z > -64; z -= 8.5) {
      const h = 9.0 + r() * 5.0;
      const bw = 5.5, bd = 8.2;
      const mat = r() < 0.5 ? brickMat : plasterMat;
      add(new THREE.BoxGeometry(bw, h, bd), mat, side * (4.8 + bw / 2), h / 2, z, true, true);
      // Warm glowing windows on floors 1-2
      for (const wy of [2.4, 5.4]) {
        for (const wz of [-2.2, 0.0, 2.2]) {
          if (r() < 0.32) continue;
          const wm = warmWinMat.clone();
          wm.emissiveIntensity = (LOOK_NAME === 'goldenHour' ? 0.6 : 1.5 + r() * 1.4);
          add(new THREE.BoxGeometry(0.12, 1.55, 0.95), wm, side * 4.78, wy, z + wz, false, false);
          // dark sill
          add(new THREE.BoxGeometry(0.24, 0.12, 1.15), steelMat, side * 4.74, wy - 0.80, z + wz, true, true);
        }
      }
      // Cornice
      add(new THREE.BoxGeometry(0.35, 0.28, bd + 0.1), steelMat, side * 4.75, h - 0.14, z, false, false);
    }
  }
  // Distant misty clocktower silhouette closing the vista
  add(new THREE.BoxGeometry(5.5, 22, 5.5), brickMat, -1.2, 11, -68, false, true);
  add(new THREE.ConeGeometry(4.0, 9.5, 4), steelMat, -1.2, 26.5, -68, false, false).rotation.y = Math.PI / 4;
  // Streetlamps + volumetric beams
  const p1 = addLampPost(-4.2, 2.0, 1, 4.6, 20);
  const p2 = addLampPost(4.2, -5.5, -1, 4.6, 20);
  const p3 = addLampPost(-4.2, -16.0, 1, 4.6, 12);
  addLampPost(4.2, -28.0, -1, 4.6, 0);
  for (const p of [p1, p2, p3]) {
    const b = stage.addBeam({ color: [1.0, 0.72, 0.36], strength: LOOK_NAME === 'goldenHour' ? 2.5 : 8.5, intensity: 60, inner: 0.28, outer: 0.92, range: 9.0, falloff: 0.06, light: false });
    b.aim(p, V(0, -1, 0)); beams.push(b);
  }
  if (LOOK_NAME === 'goldenHour') {
    const gb = stage.addBeam({ color: [1.0, 0.84, 0.56], strength: 10.5, intensity: 0, inner: 0.18, outer: 0.52, range: 36, falloff: 0.03, light: false });
    gb.aim(V(12, 16, -24), V(-0.45, -0.58, 0.65)); beams.push(gb);
  }
  addSuitcase(1.5, -1.6, 0.4, 0x523422);
  addSuitcase(-1.8, -3.1, -0.35, 0x3b332c);
  addSuitcase(2.3, -4.4, 0.15, 0x6b4528);
  addSuitcase(-2.4, -0.8, 0.65, 0x3a2f26);
} else if (LOC === 'hotel') {
  // ---- Prague Hotel War-Room: dark wood walls, tall rain window, oak desk, banker lamp, visa stacks
  add(new THREE.BoxGeometry(8.5, 4.2, 0.25), darkWoodMat, 0, 2.1, -3.4, false, true);
  add(new THREE.BoxGeometry(0.25, 4.2, 8.5), darkWoodMat, -3.6, 2.1, -0.5, false, true);
  add(new THREE.BoxGeometry(0.25, 4.2, 8.5), darkWoodMat, 3.6, 2.1, -0.5, false, true);
  // Tall glowing rain window behind desk (controlled glow so zero bloom blowout)
  add(new THREE.BoxGeometry(2.4, 2.4, 0.08), new THREE.MeshStandardMaterial({ color: 0x2b4a86, emissive: 0x1b3466, emissiveIntensity: 0.65, roughness: 0.2 }), 0, 2.1, -3.26, false, false);
  for (const mx of [-1.2, 0, 1.2]) add(new THREE.BoxGeometry(0.08, 2.5, 0.14), steelMat, mx, 2.1, -3.20, false, false);
  for (const my of [0.95, 2.1, 3.25]) add(new THREE.BoxGeometry(2.55, 0.08, 0.14), steelMat, 0, my, -3.20, false, false);
  // Window cold blue moonlight bounce
  const winLight = new THREE.PointLight(0x6b9cff, 4.8, 12, 1.6);
  winLight.position.set(0, 2.2, -2.4); scene.add(winLight);
  // Oak desk exact desktop y = 0.75m for write/read/call!
  add(new THREE.BoxGeometry(2.2, 0.07, 1.05), darkWoodMat, 0, 0.715, 0.15, true, true);
  for (const [lx, lz] of [[-0.95, -0.25], [0.95, -0.25], [-0.95, 0.55], [0.95, 0.55]]) {
    add(new THREE.BoxGeometry(0.09, 0.70, 0.09), darkWoodMat, lx, 0.35, lz, true, true);
  }
  // Stacks of visa papers + yellow FILE 669 dossier!
  for (let i = 0; i < 6; i++) {
    add(new THREE.BoxGeometry(0.28, 0.035, 0.36), paperMat, -0.58 + (i % 2) * 0.06, 0.768 + i * 0.036, 0.10 + (i % 3) * 0.03, true, true).rotation.y = (i - 2.5) * 0.08;
  }
  add(new THREE.BoxGeometry(0.32, 0.03, 0.40), yellowFileMat, 0.52, 0.765, 0.22, true, true).rotation.y = -0.22;
  add(new THREE.BoxGeometry(0.26, 0.015, 0.34), paperMat, 0.02, 0.758, 0.20, true, true).rotation.y = 0.05;
  // Rotary phone on desk
  add(new THREE.BoxGeometry(0.18, 0.10, 0.16), steelMat, 0.68, 0.80, -0.08, true, true);
  add(new THREE.CylinderGeometry(0.025, 0.025, 0.24, 8).rotateZ(Math.PI / 2), steelMat, 0.68, 0.87, -0.08, true, true);
  // Warm banker desk lamp + subtle volumetric cone
  add(new THREE.CylinderGeometry(0.09, 0.11, 0.04, 14), brassMat, -0.45, 0.77, -0.18, true, true);
  add(new THREE.CylinderGeometry(0.018, 0.018, 0.38, 8), brassMat, -0.45, 0.96, -0.18, true, true);
  add(new THREE.CylinderGeometry(0.08, 0.20, 0.12, 16), new THREE.MeshStandardMaterial({ color: 0x265238, emissive: 0x1a4228, emissiveIntensity: 0.3, roughness: 0.35 }), -0.45, 1.15, -0.12, true, true);
  add(new THREE.SphereGeometry(0.05, 12, 10), bulbMat, -0.45, 1.11, -0.12, false, false);
  const deskLight = new THREE.PointLight(0xffb45c, 3.4, 7, 1.7);
  deskLight.position.set(-0.45, 1.08, -0.05); scene.add(deskLight);
  flickerLights.push([deskLight, 3.4]);
  const bDesk = stage.addBeam({ color: [1.0, 0.74, 0.36], strength: 2.0, intensity: 0, inner: 0.32, outer: 0.95, range: 3.6, falloff: 0.10, light: false });
  bDesk.aim(V(-0.45, 1.14, -0.12), V(0.25, -1.0, 0.18)); beams.push(bDesk);
  // Soft warm bounce light so his face/suit read clearly without blooming the paper
  const fillLight = new THREE.PointLight(0xffd2a0, 3.2, 8, 1.5);
  fillLight.position.set(1.2, 1.8, 1.5); scene.add(fillLight);
  // Chair behind desk facing +Z (toward camera & desk)
  makeChair(0, -0.62, 0);
} else if (LOC === 'station') {
  // ---- Prague Main Station Platform + DETAILED 3D STEAM LOCOMOTIVE & CARRIAGES!
  // Steel canopy arches spanning platform
  for (let z = 6; z > -42; z -= 8.0) {
    add(new THREE.CylinderGeometry(0.10, 0.12, 5.8, 10), steelMat, 3.2, 2.9, z, true, true);
    add(new THREE.BoxGeometry(8.8, 0.18, 0.22), steelMat, -0.8, 5.8, z, false, false);
  }
  add(new THREE.BoxGeometry(9.2, 0.10, 52), steelMat, -0.8, 5.92, -16, false, true);
  // Platform hanging warm lamps (balanced volumetric cones — no white veil!)
  const lp1 = addLampPost(2.8, 1.5, -1, 4.4, 12);
  const lp2 = addLampPost(2.8, -8.5, -1, 4.4, 12);
  const lp3 = addLampPost(2.8, -19.0, -1, 4.4, 8);
  for (const p of [lp1, lp2, lp3]) {
    const b = stage.addBeam({ color: [1.0, 0.72, 0.36], strength: LOOK_NAME === 'goldenHour' ? 2.0 : 3.8, intensity: 0, inner: 0.28, outer: 0.95, range: 8.5, falloff: 0.07, light: false });
    b.aim(p, V(0, -1, 0)); beams.push(b);
  }
  // Steel tracks & sleepers along x = -2.4
  for (const rx of [-3.12, -1.68]) add(new THREE.BoxGeometry(0.08, 0.12, 110), steelMat, rx, 0.06, -24, false, true);
  for (let z = 18; z > -68; z -= 0.95) add(new THREE.BoxGeometry(2.1, 0.06, 0.22), darkWoodMat, -2.4, 0.03, z, false, true);

  // Detailed Steam Locomotive + 3 glowing carriages (deep soot-black iron, subtle patina!)
  trainGroup = new THREE.Group();
  const locoMat = weathered(tex, { color: 0x16191c, metalness: 0.72, roughness: 0.44, kind: 'rust', amount: 0.10 });
  const carMat = weathered(tex, { color: 0x26332e, metalness: 0.35, roughness: 0.56, kind: 'rust', amount: 0.08 });
  // Boiler
  add(new THREE.CylinderGeometry(1.05, 1.05, 6.2, 20).rotateX(Math.PI / 2), locoMat, 0, 2.05, -2.6, true, true, trainGroup);
  // Smokebox front ring & funnel
  add(new THREE.CylinderGeometry(1.10, 1.10, 0.45, 20).rotateX(Math.PI / 2), brassMat, 0, 2.05, 0.52, true, true, trainGroup);
  add(new THREE.CylinderGeometry(0.28, 0.38, 1.45, 14), locoMat, 0, 3.42, -0.35, true, true, trainGroup);
  // Cab
  add(new THREE.BoxGeometry(2.45, 2.55, 2.6), locoMat, 0, 2.35, -6.9, true, true, trainGroup);
  add(new THREE.BoxGeometry(2.65, 0.14, 3.0), steelMat, 0, 3.68, -6.9, true, true, trainGroup);
  // Chassis & cowcatcher
  add(new THREE.BoxGeometry(2.35, 0.55, 9.2), locoMat, 0, 0.92, -3.6, true, true, trainGroup);
  add(new THREE.ConeGeometry(1.15, 0.9, 4).rotateX(Math.PI / 2), steelMat, 0, 0.55, 1.25, true, true, trainGroup).rotation.z = Math.PI / 4;
  // Blazing Brass Headlamp!
  add(new THREE.CylinderGeometry(0.32, 0.36, 0.35, 18).rotateX(Math.PI / 2), brassMat, 0, 2.25, 0.85, false, false, trainGroup);
  add(new THREE.CircleGeometry(0.27, 18), headlightMat, 0, 2.25, 1.04, false, false, trainGroup);
  const hLight = new THREE.PointLight(0xffe8ba, 9.5, 18, 1.5);
  hLight.position.set(0, 2.25, 1.4); trainGroup.add(hLight);
  // 6 Rotating Spoked Wheels
  for (const wz of [-0.6, -2.5, -4.4]) {
    for (const wx of [-0.96, 0.96]) {
      const w = new THREE.Group();
      add(new THREE.CylinderGeometry(0.56, 0.56, 0.14, 18).rotateZ(Math.PI / 2), steelMat, 0, 0, 0, true, true, w);
      add(new THREE.BoxGeometry(0.16, 0.96, 0.10), brassMat, 0, 0, 0, false, false, w);
      w.position.set(wx, 0.56, wz);
      trainGroup.add(w);
      trainWheels.push(w);
    }
  }
  // 3 Glowing Passenger Carriages behind the locomotive!
  for (let c = 0; c < 3; c++) {
    const cz = -12.6 - c * 8.6;
    add(new THREE.BoxGeometry(2.42, 2.55, 8.0), carMat, 0, 2.18, cz, true, true, trainGroup);
    add(new THREE.BoxGeometry(2.54, 0.20, 8.15), steelMat, 0, 3.52, cz, true, true, trainGroup);
    for (const side of [-1.22, 1.22]) {
      for (const wz of [-2.8, -1.4, 0.0, 1.4, 2.8]) {
        add(new THREE.BoxGeometry(0.06, 0.88, 0.92), warmWinMat, side, 2.38, cz + wz, false, false, trainGroup);
      }
    }
  }
  trainGroup.position.set(-2.4, 0, -8.5);
  scene.add(trainGroup);

  // Volumetric locomotive headlamp cone (controlled strength facing camera!)
  const locoBeam = stage.addBeam({ color: [1.0, 0.90, 0.68], strength: 3.6, intensity: 0, inner: 0.05, outer: 0.26, range: 26, falloff: 0.04, light: false });
  beams.push(locoBeam);

  // Billowing steam particles above locomotive funnel
  const sc = 90, sp = new Float32Array(sc * 3), rs = rng(444);
  for (let i = 0; i < sc; i++) {
    sp[i * 3] = (rs() - 0.5) * 1.4;
    sp[i * 3 + 1] = 3.8 + rs() * 4.5;
    sp[i * 3 + 2] = -0.3 - rs() * 14.0;
    steamSeeds.push([rs() * 6.28, 0.8 + rs() * 1.2]);
  }
  const sGeo = new THREE.BufferGeometry();
  sGeo.setAttribute('position', new THREE.BufferAttribute(sp, 3));
  const stex = (() => {
    const cv = document.createElement('canvas'); cv.width = cv.height = 64;
    const cx = cv.getContext('2d');
    const gr = cx.createRadialGradient(32, 32, 2, 32, 32, 30);
    gr.addColorStop(0, 'rgba(235,238,245,0.45)');
    gr.addColorStop(1, 'rgba(200,210,225,0.0)');
    cx.fillStyle = gr; cx.fillRect(0, 0, 64, 64);
    return new THREE.CanvasTexture(cv);
  })();
  steamParticles = new THREE.Points(sGeo, new THREE.PointsMaterial({ map: stex, size: 2.2, transparent: true, opacity: 0.65, depthWrite: false }));
  trainGroup.add(steamParticles);

  addSuitcase(1.8, -1.2, 0.3, 0x523422);
  addSuitcase(1.4, -3.5, -0.25, 0x3b332c);
} else if (LOC === 'hall') {
  // ---- 1988 BBC Studio / Golden Auditorium Reveal (crisp silhouettes, zero bloom blowout!)
  add(new THREE.BoxGeometry(18, 8.5, 0.4), darkWoodMat, 0, 4.25, -8.5, false, true);
  // Subtle warm golden arched backlight panels (emissiveIntensity=0.55 avoids blinding bloom)
  for (const wx of [-5.2, -1.8, 1.8, 5.2]) {
    add(new THREE.BoxGeometry(1.6, 5.8, 0.12), warmWinMat, wx, 3.9, -8.2, false, false);
  }
  const bGold1 = stage.addBeam({ color: [1.0, 0.80, 0.48], strength: LOOK_NAME === 'goldenHour' ? 2.6 : 1.4, intensity: 0, inner: 0.18, outer: 0.52, range: 22, falloff: 0.04, light: false });
  bGold1.aim(V(-2.2, 6.4, -7.8), V(0.15, -0.45, 0.88)); beams.push(bGold1);
  const bGold2 = stage.addBeam({ color: [1.0, 0.78, 0.44], strength: LOOK_NAME === 'goldenHour' ? 2.4 : 1.2, intensity: 0, inner: 0.18, outer: 0.52, range: 22, falloff: 0.04, light: false });
  bGold2.aim(V(2.2, 6.4, -7.8), V(-0.15, -0.45, 0.88)); beams.push(bGold2);
  const hallGlow = new THREE.PointLight(0xffcb80, LOOK_NAME === 'goldenHour' ? 8.5 : 11.5, 22, 1.4);
  hallGlow.position.set(0, 4.5, 2.2); scene.add(hallGlow);
}

// ---- Load free_man.blend character + outfit cloning system!
const heroGLTF = await loadGLB('./assets/hero_man.glb');
const clips = heroGLTF.animations || [];
function findClip(name) {
  return clips.find(c => c.name.toLowerCase() === name.toLowerCase())
    || clips.find(c => c.name.toLowerCase().includes(name.toLowerCase()))
    || clips[0];
}
// Pre-compute rest-pose scale to 1.76m tall
const probeBox = new THREE.Box3().setFromObject(heroGLTF.scene);
const baseScale = (probeBox.max.y - probeBox.min.y) > 0.2 ? (1.76 / (probeBox.max.y - probeBox.min.y)) : 1.0;

const OUTFITS = {
  hero:       { top: 0x222c3c, bottom: 0x1b1e24, hair: 0x2c2018, scale: 1.00 }, // Sharp dark navy 1939 coat
  hero_1988:  { top: 0x2d3138, bottom: 0x1e2026, hair: 0xbec2c8, scale: 0.99 }, // Charcoal suit + silver hair!
  camel:      { top: 0x9b7952, bottom: 0x3b2f26, hair: 0x1f1914, scale: 0.98 },
  olive:      { top: 0x455038, bottom: 0x242623, hair: 0x2c221b, scale: 0.96 },
  burgundy:   { top: 0x6c2e34, bottom: 0x25282e, hair: 0x3b281c, scale: 0.95 },
  slate_blue: { top: 0x405468, bottom: 0x1f2228, hair: 0x6b533b, scale: 0.97 },
  taupe:      { top: 0x766e64, bottom: 0x28303b, hair: 0x7a726a, scale: 1.01 },
  espresso:   { top: 0x3e2d24, bottom: 0x222428, hair: 0x181412, scale: 0.94 },
};

const actors = [];
function spawnActor({ outfit = 'hero', clip = 'stand', pos = [0, 0, 0], moveTo = null, yaw = 0, delay = 0, phase = 0, shadow = true }) {
  const pal = OUTFITS[outfit] || OUTFITS.hero;
  const root = new THREE.Group();
  const clone = SkeletonUtils.clone(heroGLTF.scene);
  clone.traverse(o => {
    if (o.isMesh) {
      o.castShadow = shadow;
      o.receiveShadow = true;
      o.material = Array.isArray(o.material) ? o.material.map(m => m.clone()) : o.material.clone();
      for (const m of [].concat(o.material)) {
        if (!m.isMeshStandardMaterial) continue;
        m.envMapIntensity = 1.45;
        if (m.metalness > 0.35 && !/shoe|metal/i.test(m.name + o.name)) m.metalness = 0.04;
        const nm = (m.name + ' ' + o.name).toLowerCase();
        if (/sweater|shirt|knit|top/.test(nm)) { m.color.setHex(pal.top); m.roughness = 0.92; m.map = null; }
        else if (/pant|trouser|bottom/.test(nm)) { m.color.setHex(pal.bottom); m.roughness = 0.92; m.map = null; }
        else if (/hair/.test(nm)) { m.color.setHex(pal.hair); m.roughness = 0.78; m.map = null; }
        m.needsUpdate = true;
      }
    }
  });
  clone.scale.setScalar(baseScale * pal.scale);
  clone.position.y -= probeBox.min.y * baseScale * pal.scale;
  root.add(clone);
  scene.add(root);
  stage.contactShadow(root, { width: 0.62, length: 0.62, strength: 0.78 });

  const mixer = new THREE.AnimationMixer(clone);
  const clipObj = findClip(clip);
  const action = clipObj ? mixer.clipAction(clipObj) : null;
  if (action) { action.reset(); action.play(); }

  const actor = { root, clone, mixer, clipName: clip, clipObj, action, pos, moveTo: moveTo || pos, yaw, delay, phase };
  actors.push(actor);
  return actor;
}

// ---- Cast & Stage Every Location!
const CROWD_OUTFITS = ['camel', 'olive', 'burgundy', 'slate_blue', 'taupe', 'espresso'];
if (LOC === 'street') {
  const isGold = LOOK_NAME === 'goldenHour';
  spawnActor({ outfit: 'hero', clip: 'walk', pos: [0, 0, isGold ? 2.5 : 4.2], moveTo: [0, 0, isGold ? -3.5 : -2.2], yaw: Math.PI, shadow: true });
  const spots = [
    [-2.4, -1.2, 'stand', 0.5], [2.6, -2.5, 'look', -0.6], [-2.8, -4.8, 'talk', 0.8],
    [2.1, -5.6, 'stand', -1.2], [-1.5, -7.8, 'walk', Math.PI], [3.0, -8.5, 'look', -0.8],
    [-3.1, -11.0, 'stand', 0.4], [1.9, -12.4, 'talk', -0.5],
  ];
  spots.forEach(([x, z, cl, y], i) => {
    spawnActor({ outfit: CROWD_OUTFITS[i % CROWD_OUTFITS.length], clip: isGold ? 'walk' : cl, pos: [x, 0, z], moveTo: isGold ? [x, 0, z - 4.0] : null, yaw: isGold ? Math.PI : y, phase: i * 0.7 });
  });
} else if (LOC === 'hotel') {
  const cl = SHOT.id.includes('call') ? 'call' : (SHOT.id.includes('read') ? 'read' : 'write');
  spawnActor({ outfit: 'hero', clip: cl, pos: [0, 0, -0.62], yaw: 0, shadow: true });
  if (SHOT.id.includes('read')) {
    spawnActor({ outfit: 'olive', clip: 'stand', pos: [-1.45, 0, -1.35], yaw: 0.75, shadow: true });
  }
} else if (LOC === 'station') {
  const go = !!SHOT.train_go;
  spawnActor({ outfit: 'hero', clip: go ? 'stand' : (SHOT.id.includes('wait') ? 'look' : 'walk'), pos: [1.1, 0, go ? -1.5 : 1.5], moveTo: go ? null : [0.9, 0, -3.0], yaw: go ? -0.9 : Math.PI, shadow: true });
  const spots = [
    [1.8, -4.5, go ? 'talk' : 'walk'], [2.4, -6.8, 'look'], [0.6, -9.2, go ? 'stand' : 'walk'],
    [2.1, -11.5, 'stand'], [1.5, -14.0, 'look'], [2.5, -2.0, go ? 'look' : 'stand'],
    [0.5, 0.2, go ? 'stand' : 'walk'],
  ];
  spots.forEach(([x, z, cl], i) => {
    spawnActor({ outfit: CROWD_OUTFITS[i % CROWD_OUTFITS.length], clip: cl, pos: [x, 0, z], moveTo: (!go && cl === 'walk') ? [x - 0.5, 0, z - 2.6] : null, yaw: go ? -0.9 : Math.PI + 0.15, phase: i * 0.55 });
  });
} else if (LOC === 'hall') {
  const phase = SHOT.hall_phase || 'seated';
  // Silver-haired Winton seated front-center!
  makeChair(0, 0.2, 0);
  spawnActor({ outfit: 'hero_1988', clip: phase === 'seated' ? 'seated' : 'look', pos: [0, 0, 0.2], yaw: 0, shadow: true });
  // 23 Saved Lives arranged in 3 curved auditorium rows around him!
  const kickWave = [0.0, 0.35, 0.72, 1.15, 1.55, 1.92];
  let idx = 0;
  for (const [rz, cols, halfW] of [[-1.0, 6, 3.8], [-2.5, 8, 5.2], [-4.2, 9, 6.2]]) {
    for (let c = 0; c < cols; c++) {
      const rx = mix(-halfW, halfW, c / (cols - 1));
      const yaw = Math.atan2(-rx, 6.0) * 0.35;
      // Offset chair slightly behind standing actors so calves never clip through the seat!
      makeChair(rx, rz - 0.14, yaw);
      const cl = phase === 'seated' ? 'seated' : (phase === 'rise' ? 'rise' : 'stand');
      const dly = phase === 'rise' ? kickWave[idx % kickWave.length] : 0;
      const zOff = phase === 'stand' ? 0.32 : (phase === 'rise' ? 0.08 : -0.10);
      spawnActor({
        outfit: CROWD_OUTFITS[idx % CROWD_OUTFITS.length],
        clip: cl, pos: [rx, 0, rz + zOff], yaw, delay: dly, phase: idx * 0.37,
        shadow: rz > -3.0,
      });
      idx++;
    }
  }
}

// ---- Audio-reactive helpers
function audioAt(t) {
  const i = Math.max(0, Math.min(audioEnv.frames - 1, Math.floor(t * audioEnv.fps)));
  return { rms: audioEnv.rms[i] || 0, bass: audioEnv.bass[i] || 0 };
}
const shotDur = Math.max(0.01, SHOT.end - SHOT.start);

function updateScene(localT) {
  const u = clamp(localT / shotDur);
  const globalT = SHOT.start + localT;
  const { bass } = audioAt(globalT);
  const isDrop = globalT >= 39.1;
  const kick = isDrop ? Math.max(0, bass - 0.45) * 2.1 : Math.max(0, bass - 0.55) * 0.6;

  // Update all characters with beat-synced motion!
  for (const a of actors) {
    const px = mix(a.pos[0], a.moveTo[0], u);
    const pz = mix(a.pos[2], a.moveTo[2], u);
    a.root.position.set(px, 0, pz);
    a.root.rotation.y = a.yaw - Math.PI / 2;
    if (a.action && a.clipObj) {
      const cd = Math.max(0.05, a.clipObj.duration);
      const tEff = Math.max(0, localT - a.delay);
      const animT = (a.clipName === 'sit' || a.clipName === 'rise')
        ? Math.min(tEff, cd - 0.02)
        : ((tEff + a.phase + kick * 0.06) % cd);
      a.mixer.setTime(animT);
    }
  }

  // Animate steam train roaring out on Drop #1 (39.13s)!
  if (trainGroup) {
    const speed = SHOT.train_go ? 6.8 : 0.0;
    const zPos = SHOT.train_go ? (-6.5 + localT * speed) : -8.5;
    trainGroup.position.z = zPos;
    const wheelAng = -speed * localT / 0.56;
    trainWheels.forEach(w => { w.rotation.x = wheelAng; });
    const beam = beams.at(-1);
    if (beam) beam.aim(V(-2.4, 2.25, zPos + 1.05), V(0, -0.10, 1.0));
    if (steamParticles) {
      const pa = steamParticles.geometry.attributes.position.array;
      for (let i = 0; i < steamSeeds.length; i++) {
        pa[i * 3 + 1] = 3.8 + ((pa[i * 3 + 1] - 3.8 + 0.03) % 4.5);
      }
      steamParticles.geometry.attributes.position.needsUpdate = true;
    }
  }

  // Subtle practical flicker + beat pulse
  flickerLights.forEach(([pt, base], i) => {
    pt.intensity = base * (1 + 0.04 * Math.sin(globalT * 28 + i) + kick * 0.14);
  });
}

stage.onUpdate(updateScene);
stage.onCamera(localT => {
  const u = clamp(localT / shotDur);
  const globalT = SHOT.start + localT;
  const { bass } = audioAt(globalT);
  const isDrop = globalT >= 39.1;
  const kick = isDrop ? Math.max(0, bass - 0.44) * 2.2 : 0;

  const c = SHOT.cam;
  const pos = V(mix(c.pos0[0], c.pos1[0], u), mix(c.pos0[1], c.pos1[1], u), mix(c.pos0[2], c.pos1[2], u));
  const tgt = V(mix(c.t0[0], c.t1[0], u), mix(c.t0[1], c.t1[1], u), mix(c.t0[2], c.t1[2], u));
  pos.x += handheld(globalT, 1.3, 0.014 + kick * 0.018);
  pos.y += handheld(globalT, 2.7, 0.012 + kick * 0.022);
  tgt.x += handheld(globalT, 4.1, 0.016);
  const fov = mix(c.fov0, c.fov1, u) - kick * 1.9;
  const exp = LOC === 'hotel' ? 0.68 : (LOC === 'hall' ? (LOOK_NAME === 'night' ? 0.88 : 0.78) : (LOOK_NAME === 'night' ? 0.96 : 0.94));
  return { pos, target: tgt, fov, shot: 0, exposure: exp };
});

updateScene(0);
stage.ready();
