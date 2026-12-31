// The render pipeline. One call builds it, `renderFrame(f)` draws one finished film frame.
//   shadow -> mirrored camera -> N jittered sub-frames (motion blur + anti-aliasing)
//   -> raymarched beams and mist -> UnrealBloomPass -> grade
import * as THREE from 'three';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { TexturePass } from 'three/addons/postprocessing/TexturePass.js';
import { ShaderPass } from 'three/addons/postprocessing/ShaderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { HDRLoader } from 'three/addons/loaders/HDRLoader.js';
import { LOOKS } from './looks.js';
import * as Sh from './shaders.js';

export const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);
export const mix = (a, b, t) => a + (b - a) * t;
export const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
export const smooth = (a, b, x) => { x = clamp((x - a) / (b - a)); return x * x * (3 - 2 * x); };
export function rng(a) { return () => { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
// Smooth value through keys, for camera moves: keys(0, 1, 4)(u) with u in 0..1
export const keys = (...k) => u => { const n = k.length - 1, f = clamp(u) * n, i = Math.min(n - 1, Math.floor(f)), x = f - i, a = k[Math.max(0, i - 1)], b = k[i], c = k[i + 1], d = k[Math.min(n, i + 2)]; return b + .5 * x * (c - a + x * (2 * a - 5 * b + 4 * c - d + x * (3 * (b - c) + d - a))); };
// Small, layered hand-held drift. `amt` in metres; .015-.02 feels like an operator, more feels like a mistake.
export const handheld = (t, seed, amt) => amt * (Math.sin(t * 5.1 + seed) * .5 + Math.sin(t * 9.7 + seed * 2.3) * .32 + Math.sin(t * 17.3 + seed * 4.1) * .14);

export async function loadTextures(base) {
  const L = new THREE.TextureLoader();
  const one = async (f, srgb) => { const t = await L.loadAsync(base + f); if (srgb) t.colorSpace = THREE.SRGBColorSpace; t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = 8; return t; };
  const set = async n => { const [map, roughnessMap, normalMap] = await Promise.all([one(n + '_col.jpg', 1), one(n + '_rgh.jpg'), one(n + '_nor.jpg')]); return { map, roughnessMap, normalMap }; };
  const names = ['asphalt', 'ground', 'rock', 'rust', 'concrete'], out = {};
  await Promise.all(names.map(async n => { out[n] = await set(n); }));
  out.surface = await one('surface.png');
  return out;
}

function noise3D(n = 48) {
  const r = rng(5), L = [4, 8, 16].map(k => ({ k, d: Float32Array.from({ length: k ** 3 }, () => r()) })), o = new Uint8Array(n ** 3), f = t => t * t * (3 - 2 * t);
  const s = ({ k, d }, x, y, z) => { const X = x / n * k, Y = y / n * k, Z = z / n * k, i = X | 0, j = Y | 0, q = Z | 0, u = f(X - i), v = f(Y - j), w = f(Z - q), g = (a, b, c) => d[(a % k) + (b % k) * k + (c % k) * k * k];
    return mix(mix(mix(g(i, j, q), g(i + 1, j, q), u), mix(g(i, j + 1, q), g(i + 1, j + 1, q), u), v), mix(mix(g(i, j, q + 1), g(i + 1, j, q + 1), u), mix(g(i, j + 1, q + 1), g(i + 1, j + 1, q + 1), u), v), w); };
  for (let z = 0, i = 0; z < n; z++) for (let y = 0; y < n; y++) for (let x = 0; x < n; x++, i++) o[i] = 255 * clamp((.55 * s(L[0], x, y, z) + .3 * s(L[1], x, y, z) + .15 * s(L[2], x, y, z) - .5) * 1.7 + .5);
  const t = new THREE.Data3DTexture(o, n, n, n); t.format = THREE.RedFormat; t.minFilter = t.magFilter = THREE.LinearFilter; t.wrapS = t.wrapT = t.wrapR = THREE.RepeatWrapping; t.unpackAlignment = 1; t.needsUpdate = true; return t;
}

export async function createStage({ width = 1920, height = 1080, fps = 30, sub = 4, shutter = .20, look = 'day', overrides = {}, hdr = null, rain = 1, mist = 1, reflections = true, shadowSize = 30 } = {}) {
  const L = { ...LOOKS[look], ...overrides }, S = Sh.makeShared();
  Sh.installMist(L);
  const R = new THREE.WebGLRenderer({ antialias: false, preserveDrawingBuffer: true, powerPreference: 'high-performance' });
  R.setSize(width, height); R.shadowMap.enabled = true; R.shadowMap.type = THREE.PCFShadowMap; R.shadowMap.autoUpdate = false; R.toneMapping = THREE.NoToneMapping; R.info.autoReset = false;
  const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(40, width / height, .12, 3000), FC = new THREE.Color(...L.fog);
  scene.fog = new THREE.FogExp2(FC, L.density);

  // sky doubles as the environment map, so reflections and fill light match the backdrop
  let hdrTex = null;
  if (hdr) { hdrTex = await new HDRLoader().loadAsync(hdr); hdrTex.wrapS = THREE.RepeatWrapping; hdrTex.minFilter = THREE.LinearFilter; hdrTex.generateMipmaps = false; }
  const sky = new THREE.Mesh(new THREE.SphereGeometry(10, 48, 32), Sh.skyMaterial(L, FC, hdrTex)); sky.frustumCulled = false; sky.renderOrder = -10;
  { const es = new THREE.Scene(); sky.material.uniforms.uG.value = 1; es.add(sky); scene.environment = new THREE.PMREMGenerator(R).fromScene(es, .01, .1, 100).texture; sky.material.uniforms.uG.value = 0; scene.add(sky); }
  scene.environmentIntensity = L.env;
  const sunDir = V(...L.sunDir), sun = new THREE.DirectionalLight(L.sunColor, L.sunIntensity);
  sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048); Object.assign(sun.shadow.camera, { left: -shadowSize, right: shadowSize, top: shadowSize, bottom: -shadowSize, near: 1, far: 160 });
  sun.shadow.bias = -.0006; sun.shadow.normalBias = .03; sun.shadow.radius = 3; scene.add(sun, sun.target);

  // ---- real lights + matching volumetric beams
  const beams = [];
  // cone angles in radians; `strength` is what the mist shows, `intensity` is what surfaces receive
  function addBeam({ color = [1, .72, .38], strength = 6, intensity = 90, inner = .3, outer = .9, range = 10, falloff = .05, light = true, castDistance = 40 } = {}) {
    if (beams.length >= Sh.MAX_BEAMS) throw new Error(`At most ${Sh.MAX_BEAMS} beams; move the ones nearest the camera instead of adding more`);
    const i = beams.length, b = { i, pos: V(), dir: V(0, -1, 0), color, strength, on: true };
    if (light) { const s = new THREE.SpotLight(new THREE.Color(...color), intensity * (look === 'day' || look === 'goldenHour' ? 1 : .5), castDistance, Math.min(outer * 1.15, 1.5), .7, 1.6); scene.add(s, s.target); b.light = s; }
    S.beams.uLA.value[i].set(Math.cos(inner), Math.cos(outer), range, falloff);
    b.aim = (pos, dir) => { b.pos.copy(pos); b.dir.copy(dir).normalize(); S.beams.uLP.value[i].copy(b.pos); S.beams.uLD.value[i].copy(b.dir); const k = b.on ? b.strength * L.beam : 0; S.beams.uLC.value[i].set(color[0] * k, color[1] * k, color[2] * k); if (b.light) { b.light.position.copy(b.pos); b.light.target.position.copy(b.pos).addScaledVector(b.dir, 10); } return b; };
    beams.push(b); return b;
  }

  // ---- instancing with per-pass culling: the whole forest exists, only what is seen gets drawn
  const scatters = [], sph = new THREE.Sphere(), q = new THREE.Quaternion(), eu = new THREE.Euler();
  // species: [{ parts:[{geo,mat}], far?:[{geo,mat}], farAt?:metres, height }]
  // place(random, i) -> { x, y, z, scale, species } or null to retry
  function scatter({ species, count, place, seed = 1, tint, castShadow = true, maxDistance = 1e9, mirror = true, tilt = .12 }) {
    const r = rng(seed), items = []; let guard = 0;
    while (items.length < count && guard++ < count * 80) {
      const p = place(r, items.length); if (!p) continue;
      const k = species[p.species ?? Math.floor(r() * species.length)], s = p.scale ?? 1, pos = V(p.x, p.y, p.z);
      q.setFromEuler(eu.set((r() - .5) * tilt, r() * 6.2832, (r() - .5) * tilt));
      items.push({ k, pos: pos.clone(), h: (k.height ?? 1) * s, r: r(), M: new THREE.Matrix4().compose(pos, q, V(s * (.88 + .24 * r()), s * (.88 + .28 * r()), s * (.88 + .24 * r()))), c: tint ? tint(r) : new THREE.Color().setHSL(.20 + .12 * r(), .12 + .28 * r(), .62 + .26 * r()) });
    }
    for (const k of species) { const n = Math.max(1, items.filter(i => i.k === k).length); k._m = [k.parts, k.far].filter(Boolean).map(ps => ps.map(({ geo, mat }) => { const m = new THREE.InstancedMesh(geo, mat, n); m.instanceColor = new THREE.InstancedBufferAttribute(new Float32Array(n * 3), 3); m.instanceMatrix.setUsage(THREE.DynamicDrawUsage); m.castShadow = castShadow; m.receiveShadow = true; m.frustumCulled = false; scene.add(m); return m; })); }
    const S0 = { items, species, mirror, count: items.length, cull(fr, cam, keepNear, forMirror) {
      let vis = 0; for (const k of species) for (const l of k._m) for (const m of l) m.count = 0;
      if (!(forMirror && !mirror)) for (const it of items) { const d = it.pos.distanceTo(cam); sph.center.set(it.pos.x, it.pos.y + it.h * .5, it.pos.z); sph.radius = it.h * .75; const near = keepNear && castShadow && it.pos.distanceTo(keepNear) < shadowSize + 4; if (!near && (d > maxDistance * (.75 + .25 * it.r) || !fr.intersectsSphere(sph))) continue; const l = it.k._m[it.k._m.length > 1 && d > (it.k.farAt ?? 26) ? 1 : 0]; vis++; for (const m of l) { const n = m.count++; it.M.toArray(m.instanceMatrix.array, n * 16); it.c.toArray(m.instanceColor.array, n * 3); } }
      for (const k of species) for (const l of k._m) for (const m of l) { m.visible = m.count > 0; m.instanceMatrix.needsUpdate = m.instanceColor.needsUpdate = true; } return vis; } };
    scatters.push(S0); return S0;
  }

  // ---- rain, splashes, spray: all lit by the same beams
  const quad = (n, at) => { const g = new THREE.InstancedBufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute([-1, 0, 0, 1, 0, 0, 1, 1, 0, -1, 1, 0], 3)); g.setIndex([0, 1, 2, 0, 2, 3]); g.instanceCount = n; for (const k in at) g.setAttribute(k, at[k]); return g; };
  const rr = rng(55), rnd = (n, k) => new THREE.InstancedBufferAttribute(Float32Array.from({ length: n * k }, () => rr()), k);
  const RU = { uTime: S.uTime, uDt: { value: .0115 }, uCam: { value: V() }, uCV: { value: V() }, uFw: { value: V() }, uPx: { value: 1 / height }, fc: { value: FC }, uK: { value: .62 / Math.max(.35, L.exposure) * .64 }, ...S.beams };
  const part = (geo, blending, vs, fs, extra = {}) => { const m = new THREE.Mesh(geo, new THREE.ShaderMaterial({ side: THREE.DoubleSide, transparent: true, depthWrite: false, blending, uniforms: RU, vertexShader: vs, fragmentShader: fs, ...extra })); m.frustumCulled = false; m.renderOrder = 20; scene.add(m); noMirror.push(m); return m; };
  const noMirror = [], NR = Math.round(9000 * rain);
  if (rain > 0) {
    part(quad(NR, { iP: rnd(NR, 4) }), THREE.AdditiveBlending, `attribute vec4 iP;uniform float uTime,uDt,uPx;uniform vec3 uCam,uCV,uFw,fc;varying vec3 vC;varying vec2 vQ;${Sh.beamGLSL}
     void main(){const vec3 B=vec3(26.,13.,26.);vec3 vel=vec3(1.3+iP.w*.8,-8.2-2.2*iP.w,.9),c=uCam+uFw*10.,p=iP.xyz*B+vel*uTime;p=mod(p-c+B*.5,B)-B*.5+c;vec3 e=p+(vel-uCV)*uDt;
     vec4 a=viewMatrix*vec4(p,1.),b=viewMatrix*vec4(e,1.);float z=-a.z;vec2 dr=normalize(b.xy/max(-b.z,.01)-a.xy/max(-a.z,.01)+1e-6);float pw=uPx*z*.72,wd=max(.0013,pw*.62);vec4 m=mix(a,b,position.y);m.xy+=vec2(-dr.y,dr.x)*position.x*wd;vQ=position.xy;
     float f=smoothstep(.5,1.6,z)*smoothstep(24.,12.,z)*min(1.,.0011/(pw*.55))*step(.02,p.y);vC=(fc*1.05+beam(p,normalize(p-uCam),.72)*.95)*f;gl_Position=projectionMatrix*m;if(z<.4||-b.z<.4)gl_Position=vec4(2.,2.,2.,1.);}`,
      'varying vec3 vC;varying vec2 vQ;uniform float uK;void main(){gl_FragColor=vec4(vC*(1.-vQ.x*vQ.x)*uK,1.);}');
    const NP = Math.round(1500 * rain);
    part(quad(NP, { iP: rnd(NP, 4) }), THREE.AdditiveBlending, `attribute vec4 iP;uniform float uTime;uniform vec3 uCam,uFw,fc;varying vec3 vC;varying vec3 vQ;float h(float n){return fract(sin(n)*43758.5453);}${Sh.beamGLSL}
     void main(){float c=uTime*4.2+iP.w*9.,n=floor(c),a=fract(c);const vec2 B=vec2(17.);vec2 ct=uCam.xz+uFw.xz*7.,p=vec2(h(n*1.7+iP.x*91.),h(n*2.3+iP.y*57.))*B;p=mod(p-ct+B*.5,B)-B*.5+ct;vec3 w=vec3(p.x,.004,p.y);vec4 v=viewMatrix*vec4(w,1.);
     float s=mix(.006,.026,sqrt(a))*(.6+.8*iP.z);v.xy+=vec2(position.x*s,position.y*s*1.3*(1.-.4*a));vQ=vec3(position.xy,a);vC=(fc*.9+beam(w+vec3(0.,.05,0.),normalize(w-uCam),.6)*1.2)*(1.-a)*smoothstep(15.,8.,-v.z)*smoothstep(.6,1.5,-v.z);gl_Position=projectionMatrix*v;}`,
      'varying vec3 vC;varying vec3 vQ;void main(){float x=abs(vQ.x),y=vQ.y,arm=smoothstep(.16,0.,abs(x-(.25+.6*y*(.5+vQ.z))))*smoothstep(1.,.5,y),b=smoothstep(.5,0.,length(vec2(x,y*2.2)))*.5;gl_FragColor=vec4(vC*(arm*.35+b*1.3)*.5,1.);}');
  }

  // ---- soft contact shadow under wheels, feet and furniture. Without one, things hover above wet ground.
  // Sizes are half-extents in metres. `box` suits the underside of a vehicle or a table.
  function contactShadow(parent, { x = 0, z = 0, width = .3, length = .3, strength = .8, box = false } = {}) {
    const m = new THREE.Mesh(new THREE.PlaneGeometry(2, 2).rotateX(-Math.PI / 2), new THREE.ShaderMaterial({ transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -4, blending: THREE.CustomBlending, blendSrc: THREE.ZeroFactor, blendDst: THREE.SrcColorFactor, uniforms: { a: { value: strength } },
      vertexShader: 'varying vec2 q;void main(){q=position.xz;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
      fragmentShader: `varying vec2 q;uniform float a;void main(){float r=dot(q,q);float k=${box ? 'smoothstep(1.,.35,abs(q.x))*smoothstep(1.,.72,abs(q.y))' : 'exp(-r*4.2)*smoothstep(1.,.6,r)'};gl_FragColor=vec4(vec3(1.-a*k),1.);}` }));
    m.scale.set(width, 1, length); m.position.set(x, .008, z); m.renderOrder = 5; m.frustumCulled = false; parent.add(m); noMirror.push(m); return m;
  }

  // ---- targets and passes
  const HF = THREE.HalfFloatType, RT = (w, h, o = {}) => new THREE.WebGLRenderTarget(w, h, { type: HF, ...o });
  const rtMain = RT(width, height, { depthTexture: new THREE.DepthTexture(width, height, THREE.UnsignedIntType) }), rtSum = RT(width, height, { depthBuffer: false }), rtVol = RT(width >> 1, height >> 1, { depthBuffer: false }), rtOut = RT(width, height, { depthBuffer: false }), rtMir = RT(width * .6 | 0, height * .6 | 0, { generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter });
  S.tMir.value = rtMir.texture;
  const fsS = new THREE.Scene(), fsC = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1), fsQ = new THREE.Mesh(new THREE.PlaneGeometry(2, 2)); fsQ.frustumCulled = false; fsS.add(fsQ);
  const pass = (m, rt) => { fsQ.material = m; R.setRenderTarget(rt); R.render(fsS, fsC); };
  const mk = (f, u, o = {}) => new THREE.ShaderMaterial({ vertexShader: Sh.fsV, fragmentShader: f, uniforms: u, depthTest: false, depthWrite: false, ...o });
  const mAdd = mk('varying vec2 vUv;uniform sampler2D t;uniform float k;void main(){gl_FragColor=vec4(min(texture2D(t,vUv).rgb,vec3(40.))*k,1.);}', { t: { value: rtMain.texture }, k: { value: 1 / sub } }, { blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor, transparent: true });
  const mVol = mk(Sh.volumetricFrag(L), { tD: { value: rtMain.depthTexture }, tN: { value: noise3D() }, iPV: { value: new THREE.Matrix4() }, uC: { value: V() }, uTime: S.uTime, uSeed: { value: 0 }, uMist: { value: mist }, fc: { value: FC }, ...S.beams });
  const mCmp = mk(Sh.compositeFrag, { tC: { value: rtSum.texture }, tV: { value: rtVol.texture }, tD: { value: rtMain.depthTexture }, px: { value: new THREE.Vector2(2 / width, 2 / height) }, nf: { value: camera.near } });
  const composer = new EffectComposer(R, RT(width, height)); composer.addPass(new TexturePass(rtOut.texture)); const bloom = new UnrealBloomPass(new THREE.Vector2(width, height), ...L.bloom); composer.addPass(bloom);
  const grade = new ShaderPass(new THREE.ShaderMaterial({ vertexShader: Sh.fsV, fragmentShader: Sh.gradeFrag, uniforms: { tDiffuse: { value: null }, uTime: { value: 0 }, uExp: { value: L.exposure }, uSat: { value: L.sat }, uCon: { value: L.contrast }, uSh: { value: V(...L.shadowTint) }, uHi: { value: V(...L.highTint) } } })); composer.addPass(grade);

  // three clears automatically before every render, which would wipe the accumulated sub-frames
  R.autoClear = false;

  const vc = new THREE.PerspectiveCamera(), fr = new THREE.Frustum(), pm = new THREE.Matrix4(); let hiddenInMirror = [];
  function mirror() {
    const p = camera.position, f = V(0, 0, -1).applyQuaternion(camera.quaternion), up = V(0, 1, 0).applyQuaternion(camera.quaternion);
    vc.position.set(p.x, -p.y, p.z); vc.up.set(up.x, -up.y, up.z); vc.lookAt(p.x + f.x, -(p.y + f.y), p.z + f.z); vc.near = camera.near; vc.far = camera.far; vc.updateMatrixWorld(); vc.projectionMatrix.copy(camera.projectionMatrix); vc.projectionMatrixInverse.copy(camera.projectionMatrixInverse);
    S.uMir.value.set(.5, 0, 0, .5, 0, .5, 0, .5, 0, 0, .5, .5, 0, 0, 0, 1).multiply(vc.projectionMatrix).multiply(vc.matrixWorldInverse);
    // clip everything below the ground plane out of the reflection
    const pl = new THREE.Plane().setFromNormalAndCoplanarPoint(V(0, 1, 0), V()).applyMatrix4(vc.matrixWorldInverse), cp = new THREE.Vector4(pl.normal.x, pl.normal.y, pl.normal.z, pl.constant), e = vc.projectionMatrix.elements, qv = new THREE.Vector4((Math.sign(cp.x) + e[8]) / e[0], (Math.sign(cp.y) + e[9]) / e[5], -1, (1 + e[10]) / e[14]); cp.multiplyScalar(2 / cp.dot(qv)); e[2] = cp.x; e[6] = cp.y; e[10] = cp.z + 1; e[14] = cp.w;
    const hide = [...noMirror, ...hiddenInMirror], was = hide.map(m => m.visible); hide.forEach(m => { m.visible = false; }); R.setRenderTarget(rtMir); R.clear(); R.render(scene, vc); hide.forEach((m, i) => { m.visible = was[i]; });
  }

  let update = () => {}, cameraAt = () => ({ pos: V(0, 1.6, 6), target: V(0, 1, 0), fov: 40, shot: 0 }), focus = null;
  const setCam = o => { camera.position.copy(o.pos); camera.up.set(0, 1, 0); camera.lookAt(o.target); camera.fov = o.fov; camera.updateProjectionMatrix(); camera.updateMatrixWorld(); };
  const step = t => { S.uTime.value = t + 20; update(t); scene.updateMatrixWorld(); };
  function renderFrame(f) {
    const t = f / fps, open = shutter / fps, T0 = performance.now(); R.info.reset(); const o = cameraAt(t + open * .5);
    step(t + open * .5); setCam(o); camera.clearViewOffset();
    // keep the shadow map tight around the subject, so its shadows stay crisp
    const c = (focus ? focus(t) : V().subVectors(o.target, o.pos).setY(0).normalize().multiplyScalar(shadowSize * .5).add(o.pos)).clone(); sun.target.position.copy(c); sun.position.copy(c).addScaledVector(sunDir, 80); sun.updateMatrixWorld(); sun.target.updateMatrixWorld();
    fr.setFromProjectionMatrix(pm.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse));
    scatters.forEach(s => s.cull(fr, camera.position, c, true)); R.shadowMap.needsUpdate = true;
    if (reflections) mirror(); else { R.setRenderTarget(rtMir); R.render(scene, camera); }
    const visible = scatters.map(s => s.cull(fr, camera.position, null, false));
    R.setRenderTarget(rtSum); R.setClearColor(0, 0); R.clear(); const jr = rng(f * 31 + 7), dt = open / sub;
    for (let i = 0; i < sub; i++) {
      const ti = t + dt * (i + .5); step(ti); let c1 = cameraAt(ti); const c2 = cameraAt(ti + .002); if (c1.shot !== o.shot) c1 = o; // never blur across a cut
      setCam(c1); camera.setViewOffset(width, height, ((i + jr()) / sub - .5) * 1.1, (((i * .618) % 1 + jr() / sub) % 1 - .5) * 1.1, width, height);
      RU.uCam.value.copy(c1.pos); RU.uCV.value.copy(c2.shot === c1.shot ? c2.pos.clone().sub(c1.pos).multiplyScalar(500) : V()); RU.uFw.value.set(0, 0, -1).applyQuaternion(camera.quaternion); RU.uPx.value = 2 * Math.tan(camera.fov * Math.PI / 360) / height; S.uJit.value = i + jr();
      R.setRenderTarget(rtMain); R.clear(); R.render(scene, camera); pass(mAdd, rtSum);
    }
    mVol.uniforms.iPV.value.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse).invert(); mVol.uniforms.uC.value.copy(camera.position); mVol.uniforms.uSeed.value = f % 64; pass(mVol, rtVol); pass(mCmp, rtOut);
    grade.uniforms.uTime.value = t + 1; grade.uniforms.uExp.value = L.exposure * (o.exposure ?? 1); R.setRenderTarget(null); R.clear(); composer.render(); camera.clearViewOffset();
    const px = new Uint8Array(4); R.getContext().readPixels(0, 0, 1, 1, 6408, 5121, px); // wait for the GPU, so timings are honest
    return { ms: Math.round(performance.now() - T0), triangles: R.info.render.triangles, calls: R.info.render.calls, visible };
  }
  const grab = () => new Promise(r => R.domElement.toBlob(b => b.arrayBuffer().then(a => { const u = new Uint8Array(a); let s = ''; for (let i = 0; i < u.length; i += 32768) s += String.fromCharCode.apply(null, u.subarray(i, i + 32768)); r(btoa(s)); }), 'image/png'));
  return { THREE, renderer: R, scene, camera, look: L, shared: S, sun, sunDir, addBeam, scatter, contactShadow, renderFrame, grab, scatters,
    hideInMirror: (...m) => hiddenInMirror.push(...m), onUpdate: f => { update = f; }, onCamera: f => { cameraAt = f; }, onFocus: f => { focus = f; },
    // expose to scripts/render.mjs
    ready() { document.body.append(R.domElement); window.renderFrame = renderFrame; window.grab = grab; window.stats = { instances: scatters.map(s => s.count) }; window.ready = 1; } };
}
