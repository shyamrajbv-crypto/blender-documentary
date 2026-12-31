// Shader building blocks for realistic, wet, misty, cinematic scenes in three.js (WebGL).
// Everything here plugs into MeshStandardMaterial, so normal PBR maps, shadows and
// environment lighting keep working.
import * as THREE from 'three';

export const MAX_BEAMS = 6;
const v3 = a => `vec3(${a.map(v => Number(v).toFixed(5)).join(',')})`;

// ---------------------------------------------------------------- shared state
export function makeShared() {
  const arr = f => ({ value: Array.from({ length: MAX_BEAMS }, f) });
  return {
    uTime: { value: 0 }, uJit: { value: 0 }, tMir: { value: null }, uMir: { value: new THREE.Matrix4() },
    beams: {
      uLP: arr(() => new THREE.Vector3(0, -999, 0)),   // position
      uLD: arr(() => new THREE.Vector3(0, -1, 0)),     // direction
      uLC: arr(() => new THREE.Vector3()),             // colour * strength
      uLA: arr(() => new THREE.Vector4(.9, .8, 20, .05)), // cos inner, cos outer, range, falloff
    },
  };
}

// Light arriving from every registered beam at point p, seen along V.
// Used by the volumetric pass, the raindrops, the splashes and the spray, so they all agree.
export const beamGLSL = `
uniform vec3 uLP[${MAX_BEAMS}];uniform vec3 uLD[${MAX_BEAMS}];uniform vec3 uLC[${MAX_BEAMS}];uniform vec4 uLA[${MAX_BEAMS}];
vec3 beam(vec3 p,vec3 V,float g){vec3 s=vec3(0.);
 for(int i=0;i<${MAX_BEAMS};i++){vec3 q=p-uLP[i];float r2=dot(q,q);if(r2>uLA[i].z*uLA[i].z)continue;
  float r=sqrt(r2);vec3 l=q/r;float c=smoothstep(uLA[i].y,uLA[i].x,dot(l,uLD[i]));if(c<=0.)continue;
  float e=1.-r/uLA[i].z,mu=dot(l,-V);
  // the phase is capped: an uncapped one whites out the frame when a headlight faces the lens
  float ph=.42+.40*min((1.-g*g)/pow(1.+g*g-2.*g*mu,1.5),2.6);
  s+=uLC[i]*c*c*e*e/(1.+r2*uLA[i].w)*ph;}
 return s;}`;

// Height fog that thickens in low ground and glows towards the sun.
export const fogGLSL = L => `
vec3 mistColor(vec3 d,vec3 base){float s=max(dot(d,${v3(L.sunDir)}),0.);
 float sh=max(dot(normalize(vec3(d.x,1e-4,d.z)),normalize(vec3(${L.sunDir[0].toFixed(4)},0.,${L.sunDir[2].toFixed(4)}))),0.);
 return base*mix(.80,1.06,smoothstep(-.35,.25,d.y))+${v3(L.glow)}*(.20*pow(s,6.)+.25*pow(s,28.)+.10*pow(sh,4.));}
float mistAmount(vec3 w,float a){vec3 r=w-cameraPosition;float L=length(r);const float b=.05;float k=b*r.y;
 float f=abs(k)>.002?(1.-exp(-k))/k:1.;
 float od=a*exp(-b*max(cameraPosition.y,-20.))*L*min(f,14.)+a*.20*max(L-60.,0.);return 1.-exp(-od);}`;

// Replace three's fog and de-pattern its shadow noise. Call once, before any material compiles.
export function installMist(L) {
  const C = THREE.ShaderChunk;
  C.shadowmap_pars_fragment = C.shadowmap_pars_fragment.replace(/interleavedGradientNoise\(\s*gl_FragCoord\.xy\s*\)/g,
    'interleavedGradientNoise(gl_FragCoord.xy+floor(fract(cameraPosition.x*97.)*61.))');
  C.fog_pars_vertex = '#ifdef USE_FOG\n varying vec3 vFogW;\n#endif';
  C.fog_vertex = '#ifdef USE_FOG\n vFogW=cameraPosition+transpose(mat3(viewMatrix))*mvPosition.xyz;\n#endif';
  C.fog_pars_fragment = '#ifdef USE_FOG\n uniform vec3 fogColor;uniform float fogDensity;varying vec3 vFogW;' + fogGLSL(L) + '\n#endif';
  C.fog_fragment = '#ifdef USE_FOG\n gl_FragColor.rgb=mix(gl_FragColor.rgb,mistColor(normalize(vFogW-cameraPosition),fogColor),mistAmount(vFogW,fogDensity));\n#endif';
}

const vtx = (s, decl, body) => {
  s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\n' + decl)
    .replace('#include <begin_vertex>', '#include <begin_vertex>\n' + body);
};
const frag = (s, ...pairs) => { for (const [a, b] of pairs) s.fragmentShader = s.fragmentShader.replace(a, b); };

// ---------------------------------------------------------------- foliage
// Wind sway per instance plus light glowing through leaves that sit between you and the sun.
export function foliage(mat, S, L, { sway = .02, glow = .7, alphaTest = .4 } = {}) {
  Object.assign(mat, { transparent: false, depthWrite: true, side: THREE.DoubleSide, metalness: 0 });
  if (mat.map && alphaTest) mat.alphaTest = alphaTest;
  mat.onBeforeCompile = s => {
    s.uniforms.uTime = S.uTime;
    vtx(s, 'uniform float uTime;', `#ifdef USE_INSTANCING
     vec3 ip=instanceMatrix[3].xyz;float ph=ip.x*.31+ip.z*.47,hh=max(transformed.y,0.);
     transformed.x+=${sway.toFixed(4)}*hh*(sin(uTime*1.7+ph)+.5*sin(uTime*4.1+ph*2.+hh*3.));
     transformed.z+=${sway.toFixed(4)}*hh*.7*sin(uTime*2.3+ph*1.3);
    #endif`);
    frag(s, ['#include <opaque_fragment>', `outgoingLight+=diffuseColor.rgb*vec3(1.05,1.,.55)*${(glow * L.sunIntensity / 3.3).toFixed(3)}
      *pow(max(dot(-normalize(vViewPosition),normalize((viewMatrix*vec4(${v3(L.sunDir)},0.)).xyz)),0.),3.);
     #include <opaque_fragment>`]);
  };
  mat.customProgramCacheKey = () => 'foliage' + sway + glow;
  return mat;
}

// ---------------------------------------------------------------- wet ground
// Cracked asphalt / paving with puddles, rain rings and mirrored-camera reflections.
// Straight roads run along world Z. For a curved road give the geometry an `aSD`
// attribute: (metres along the road, metres from the centre line).
export function wetGround(tex, S, { wetness = 1, puddles = .5, markings = true, halfWidth = 3.6, tile = 1.4, sd = false } = {}) {
  const m = new THREE.MeshStandardMaterial({ map: tex.asphalt.map, normalMap: tex.asphalt.normalMap, envMapIntensity: .35 });
  m.onBeforeCompile = s => {
    Object.assign(s.uniforms, { tSurf: { value: tex.surface }, tMir: S.tMir, uMir: S.uMir, uTime: S.uTime, uJit: S.uJit });
    vtx(s, `${sd ? 'attribute vec2 aSD;' : ''}varying vec2 vSD;varying vec4 vMir;varying vec3 vWp;uniform mat4 uMir;`,
      `vWp=(modelMatrix*vec4(position,1.)).xyz;vSD=${sd ? 'aSD' : 'vec2(vWp.z,vWp.x)'};vMir=uMir*vec4(vWp,1.);`);
    frag(s,
      ['#include <common>', `#include <common>
       varying vec2 vSD;varying vec4 vMir;varying vec3 vWp;uniform sampler2D tSurf,tMir;uniform float uTime,uJit;float gPud,gWet,gCr;
       vec2 h22(vec2 p){vec3 a=fract(vec3(p.xyx)*vec3(.1031,.1030,.0973));a+=dot(a,a.yzx+33.33);return fract((a.xx+a.yz)*a.zy);}
       // expanding rings where drops land
       vec2 rings(vec2 p,float t){vec2 c=floor(p),f=fract(p),o=vec2(0.);for(int j=-1;j<=1;j++)for(int i=-1;i<=1;i++){vec2 g=vec2(i,j),h=h22(c+g);
        float cy=t+h.x*7.,n=floor(cy);vec2 q=h22(c+g+n*3.7),d=g+.15+.7*q-f;float a=fract(cy),r=length(d);
        o+=d/max(r,.001)*sin((r-a*.95)*42.)*smoothstep(.12,0.,abs(r-a*.95))*(1.-a)*(1.-a);}return o;}`],
      ['#include <map_fragment>', `float ad=abs(vSD.y);vec2 gu=vSD.yx/${tile.toFixed(3)};
       vec3 c1=texture2D(tSurf,vSD.yx/7.3).rgb,c2=texture2D(tSurf,vSD.xy/19.+.37).rgb,c3=texture2D(tSurf,vSD.yx/2.1+.11).rgb;
       vec3 asp=mix(texture2D(map,gu).rgb,texture2D(map,gu*.41+.2).rgb,.35);float lum=dot(asp,vec3(.33));
       gCr=c1.r;float rut=${markings ? `exp(-pow((abs(ad-${(halfWidth / 2).toFixed(2)})-.72)/.30,2.))` : '0.'};
       asp*=.95+.75*(c2.g-.35);asp*=1.-.12*rut;
       ${markings ? `float wear=smoothstep(.34,.52,c3.g*.55+c1.g*.45+lum*.25)*(1.-.85*gCr);
       float ln=smoothstep(.065,.05,abs(ad-${(halfWidth - .32).toFixed(2)}))+smoothstep(.06,.047,ad)*step(mod(vSD.x,7.5),3.4);
       asp=mix(asp,vec3(.86,.84,.76)*(.8+.5*lum),clamp(ln,0.,1.)*mix(.18,.92,wear));
       float mud=smoothstep(${(halfWidth - .65).toFixed(2)},${(halfWidth + .15).toFixed(2)},ad+(c1.g-.5)*1.3+(c3.g-.5)*.5);asp=mix(asp,vec3(.105,.074,.048)*(.6+c3.g),mud*.85);` : ''}
       float hp=c2.b*.55+c1.b*.45+rut*.055;float lv=${(.70 - .30 * puddles).toFixed(3)};
       gPud=smoothstep(lv,lv+.055,hp+(c3.g-.5)*.07)*${wetness.toFixed(2)};gWet=mix(.62,1.,smoothstep(.35,.55,hp))*${wetness.toFixed(2)};
       asp*=mix(1.,mix(.80,.46,gPud),${wetness.toFixed(2)})*(1.-.78*gCr);diffuseColor.rgb*=asp;`],
      // puddles are not 0 rough: the mirror gives their reflection, and a rough of 0 turns the sun into a white hole
      ['#include <roughnessmap_fragment>', 'float roughnessFactor=mix(mix(mix(.92,.58,step(.01,gWet)),.42,gWet),.20,gPud);roughnessFactor=mix(roughnessFactor,.7,gCr*(1.-gPud));'],
      ['#include <normal_fragment_maps>', `vec3 gN=normal;{mat3 tb=getTangentFrame(-vViewPosition,normal,gu);vec3 mn=texture2D(normalMap,gu).xyz*2.-1.;
        vec2 cg=vec2(texture2D(tSurf,vSD.yx/7.3+vec2(.0009,0.)).r,texture2D(tSurf,vSD.yx/7.3+vec2(0.,.0009)).r)-c1.r;
        mn.xy=mn.xy*mix(.35,.75,smoothstep(12.,3.,length(vViewPosition)))-cg*1.1;mn.xy=mix(mn.xy,vec2(0.),gPud);
        vec2 rp=(rings(vWp.xz*3.1,uTime*1.55)+rings(vWp.xz*5.3+7.7,uTime*1.9+.4)*.7)*${wetness.toFixed(2)};
        normal=normalize(normalize(tb*mn)+(viewMatrix*vec4(rp.x,0.,rp.y,0.)).xyz*mix(.03,.22,gPud)*smoothstep(26.,5.,length(vViewPosition)));}`],
      ['#include <lights_fragment_end>', `#include <lights_fragment_end>
       reflectedLight.directSpecular=min(reflectedLight.directSpecular,vec3(1.5,1.35,1.1)*mix(1.,.45,gPud));`],
      // sharp in puddles, long and blurry on wet asphalt, stronger at low angles (Fresnel)
      ['#include <opaque_fragment>', `{vec3 vd=normalize(vViewPosition);float nv=clamp(dot(gN,vd),0.,1.),fr=.025+.975*pow(1.-nv,5.);
        vec2 mu=vMir.xy/vMir.w+(normal-gN).xy*vec2(.10,.16)*mix(.55,1.,gPud);float bl=1.-gPud;vec3 rf=vec3(0.);float ws=0.;
        for(int i=0;i<10;i++){vec2 h=h22(gl_FragCoord.xy+vec2(float(i)*17.3+uJit*91.7,float(i)*5.1));float a=(float(i)+h.x)/10.;
         vec2 of=vec2((h.y-.5)*.030,(a-.38)*.20)*bl;float w=mix(1.,exp(-3.*a*a),bl);
         rf+=min(textureLod(tMir,clamp(mu+of,.003,.997),bl*2.6).rgb,vec3(7.))*w;ws+=w;}rf/=ws;
        float kr=mix(gWet*(.10+.86*pow(1.-nv,3.6)),clamp(fr*1.15+.10,0.,1.),gPud)*(1.-.6*gCr*(1.-gPud))*step(.01,${wetness.toFixed(2)});
        outgoingLight=mix(outgoingLight,rf,clamp(kr,0.,.94));}
       #include <opaque_fragment>`]);
  };
  m.customProgramCacheKey = () => ['wet', wetness, puddles, markings, halfWidth, tile, sd].join();
  return m;
}

// ---------------------------------------------------------------- world-projected materials
// Terrain that is mossy where flat and rocky where steep. No UVs needed.
export function earth(tex, { mossTint = [1, 1.3, .72], rockTint = [.72, .61, .5], steep = .2 } = {}) {
  const m = new THREE.MeshStandardMaterial({ map: tex.ground.map, normalMap: tex.ground.normalMap, envMapIntensity: .75 });
  m.onBeforeCompile = s => {
    Object.assign(s.uniforms, { tRock: { value: tex.rock.map }, tRockN: { value: tex.rock.normalMap }, tSurf: { value: tex.surface } });
    vtx(s, 'varying vec3 vWp;varying vec3 vWn;', 'vWp=(modelMatrix*vec4(position,1.)).xyz;vWn=normalize(mat3(modelMatrix)*normal);');
    frag(s, ['#include <common>', '#include <common>\nvarying vec3 vWp;varying vec3 vWn;uniform sampler2D tRock,tRockN,tSurf;'],
      ['#include <map_fragment>', `vec2 uM=vWp.xz*.42,uR=vec2((abs(vWn.x)>abs(vWn.z)?vWp.z:vWp.x)*.34,vWp.y*.34);
       vec3 k=texture2D(tSurf,vWp.xz*.045).rgb,k2=texture2D(tSurf,uR*.3).rgb;float rk=smoothstep(${steep.toFixed(2)},${(steep + .16).toFixed(2)},1.-normalize(vWn).y+(k2.g-.5)*.35);
       vec3 mo=mix(texture2D(map,uM).rgb,texture2D(map,uM*.23+.3).rgb,.4)*${v3(mossTint)}*(.6+.8*k.g);
       vec3 ro=texture2D(tRock,uR).rgb*${v3(rockTint)}*(.5+.9*k2.g);ro=mix(ro,mo,smoothstep(.52,.72,k2.b)*.75);
       diffuseColor.rgb*=mix(mo,ro,rk);`],
      ['#include <roughnessmap_fragment>', 'float roughnessFactor=mix(.82,mix(.42,.7,k2.g),rk);'],
      ['#include <normal_fragment_maps>', `{vec2 uu=rk>.5?uR:uM;mat3 tb=getTangentFrame(-vViewPosition,normal,uu);
       vec3 mn=(rk>.5?texture2D(tRockN,uR).xyz:texture2D(normalMap,uM).xyz)*2.-1.;normal=normalize(tb*mn);}`]);
  };
  return m;
}

// Paint or steel that has weathered. `kind`: 'rust' eats into the base colour, 'mud' climbs from the ground.
export function weathered(tex, { color = 0x5d6163, metalness = .85, roughness = .38, kind = 'rust', amount = .5, height = 1.2, detail = 1 } = {}) {
  const m = new THREE.MeshStandardMaterial({ color, metalness, roughness, map: tex.rust.map, normalMap: tex.rust.normalMap, side: THREE.DoubleSide, envMapIntensity: 1.2 });
  m.onBeforeCompile = s => {
    s.uniforms.tSurf = { value: tex.surface };
    vtx(s, 'varying vec3 vOw;varying vec3 vOn;', `vec4 owp=vec4(position,1.);
     #ifdef USE_INSTANCING
      owp=instanceMatrix*owp;
     #endif
     vOw=(modelMatrix*owp).xyz;vOn=normal;`);
    frag(s, ['#include <common>', '#include <common>\nvarying vec3 vOw;varying vec3 vOn;uniform sampler2D tSurf;'],
      ['#include <map_fragment>', `vec2 q=(abs(vOn.y)>.7?vOw.xz:vec2(vOw.x+vOw.z,vOw.y))*${detail.toFixed(2)};float n1=texture2D(tSurf,q*vec2(.21,.33)).g,n2=texture2D(tSurf,q*.83+.4).g;
       float w=${kind === 'mud'
        ? `smoothstep(.35,.62,n1*.6+n2*.4+${(amount * .8).toFixed(3)}-vOw.y*${(.5 / height).toFixed(3)})`
        : `smoothstep(${(.72 - .4 * amount).toFixed(3)},${(.86 - .4 * amount).toFixed(3)},n1*.6+n2*.4+.10*smoothstep(.5,0.,vOw.y))`};
       vec3 wc=${kind === 'mud' ? 'vec3(.115,.068,.036)*(.6+.9*n1)' : 'texture2D(map,q*.9).rgb*vec3(.72,.62,.6)'};diffuseColor.rgb=mix(diffuseColor.rgb*(.8+.4*n2),wc,w);`],
      ['#include <roughnessmap_fragment>', 'float roughnessFactor=mix(roughness,.84,w);'],
      ['#include <metalnessmap_fragment>', 'float metalnessFactor=metalness*(1.-.92*w);'],
      ['#include <normal_fragment_maps>', '{mat3 tb=getTangentFrame(-vViewPosition,normal,q*.9);vec3 mn=texture2D(normalMap,q*.9).xyz*2.-1.;mn.xy*=w;normal=normalize(tb*mn);}']);
  };
  m.customProgramCacheKey = () => ['wx', kind, amount, height, detail].join();
  return m;
}

// ---------------------------------------------------------------- sky
export const fsV = 'varying vec2 vUv;void main(){vUv=uv;gl_Position=vec4(position.xy,0.,1.);}';
export const skyMaterial = (L, fog, hdr) => new THREE.ShaderMaterial({
  side: THREE.BackSide, depthWrite: false, fog: false,
  uniforms: { t: { value: hdr || null }, fc: { value: fog }, uG: { value: 0 }, uTime: { value: 0 } },
  vertexShader: 'varying vec3 vD;void main(){vD=position;vec4 p=projectionMatrix*mat4(mat3(viewMatrix))*vec4(position,1.);gl_Position=p.xyww;}',
  fragmentShader: `varying vec3 vD;uniform sampler2D t;uniform vec3 fc;uniform float uG;${fogGLSL(L)}
  float h(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}float vn(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h(i),h(i+vec2(1,0)),f.x),mix(h(i+vec2(0,1)),h(i+1.),f.x),f.y);}
  float fb(vec2 p){float a=.5,s=0.;for(int i=0;i<6;i++){s+=a*vn(p);p=p*2.03+vec2(17.1,9.7);a*=.5;}return s;}
  void main(){vec3 d=normalize(vD),c;
   ${hdr ? `// sample above the photo's own horizon so its trees and buildings never show
   vec2 uv=vec2(fract(atan(d.z,d.x)*.1591549+.70),asin(clamp(.26+.74*max(d.y,0.),0.,1.))*.3183099+.5);c=textureLod(t,uv,0.).rgb;c=mix(vec3(dot(c,vec3(.3,.5,.2))),c,.8);c=pow(c,vec3(1.55))*3.7*${L.sky.toFixed(3)};`
      : `vec2 q=d.xz/(max(d.y,0.)+.22)*1.1;float n=fb(q+fb(q*1.7)*.8);float cl=smoothstep(.34,.72,n);
   c=mix(${v3(L.zenith)},${v3(L.cloud)}*(.65+.7*fb(q*2.6+3.)),cl*.86);`}
   float s=max(dot(d,${v3(L.sunDir)}),0.);c+=${v3(L.glow)}*(.30*pow(s,8.)+.45*pow(s,60.));
   vec3 g=mistColor(d,fc);c=mix(c,g,smoothstep(.40,.015,d.y));
   if(uG>0.&&d.y<0.)c=mix(g,fc*.13,smoothstep(0.,-.25,d.y));gl_FragColor=vec4(c,1.);}`,
});

// ---------------------------------------------------------------- post
// Raymarched beams + drifting mist, stopped by the depth buffer.
export const volumetricFrag = L => `precision highp sampler3D;varying vec2 vUv;uniform sampler2D tD;uniform sampler3D tN;uniform mat4 iPV;uniform vec3 uC;uniform float uTime,uSeed,uMist;uniform vec3 fc;${beamGLSL}${fogGLSL(L).replace(/cameraPosition/g, 'uC')}
 float dn(vec3 p){vec3 q=p*vec3(.045,.07,.045)+vec3(uTime*.035,-uTime*.006,uTime*.022);return texture(tN,q).r*.65+texture(tN,q*2.7+.3).r*.35;}
 void main(){float z=texture2D(tD,vUv).r;vec4 h=iPV*vec4(vUv*2.-1.,z*2.-1.,1.);vec3 r=h.xyz/h.w-uC;float L=length(r);vec3 d=r/L;float mx=min(L,62.);const int N=30;
 float j=fract(52.9829189*fract(dot(gl_FragCoord.xy+uSeed*5.588,vec2(.06711056,.00583715))));vec3 s=vec3(0.);float T=1.,pt=0.;
 for(int i=0;i<N;i++){float u=(float(i)+j)/float(N),t=mx*u*u*.75+mx*u*.25,dt=t-pt;pt=t;vec3 p=uC+d*t;float n=dn(p);
  vec3 li=beam(p,d,.55)*.052*(.80+.50*smoothstep(.30,.80,n)); // gentle, or a moving camera sees the beam pulse
  float hb=exp(-max(p.y,0.)*.30)*smoothstep(-14.,-1.,p.y),ms=.036*uMist*smoothstep(.50,.80,n)*(hb+.35)*smoothstep(3.,16.,t),e=exp(-ms*dt);
  s+=T*(li*dt+mistColor(d,fc)*(1.-e));T*=e;}
 gl_FragColor=vec4(s,T);}`;

// Depth-aware upsample of the half-res volumetrics, so beams do not bleed over edges.
export const compositeFrag = `varying vec2 vUv;uniform sampler2D tC,tV,tD;uniform vec2 px;uniform float nf;float lz(float z){return nf/(1.0001-z);}
 void main(){float c=lz(texture2D(tD,vUv).r);vec4 v=vec4(0.);float w=0.;for(int j=-1;j<=1;j++)for(int i=-1;i<=1;i++){vec2 u=vUv+vec2(i,j)*px;
  float k=exp(-abs(lz(texture2D(tD,u).r)-c)/(.06*c+.05))*(i==0&&j==0?1.4:1.)+1e-4;v+=texture2D(tV,u)*k;w+=k;}v/=w;gl_FragColor=vec4(texture2D(tC,vUv).rgb*v.a+v.rgb,1.);}`;

// Filmic tone map, then a teal-shadow / warm-highlight grade, vignette, slight lens fringing and grain.
export const gradeFrag = `varying vec2 vUv;uniform sampler2D tDiffuse;uniform float uTime,uExp,uSat,uCon;uniform vec3 uSh,uHi;
 vec3 aces(vec3 v){v=mat3(.59719,.07600,.02840,.35458,.90834,.13383,.04823,.01566,.83777)*v;vec3 a=v*(v+.0245786)-.000090537,b=v*(.983729*v+.4329510)+.238081;return clamp(mat3(1.60475,-.10208,-.00327,-.53108,1.10813,-.07276,-.07367,-.00605,1.07602)*(a/b),0.,1.);}
 float hs(vec2 p){vec3 q=fract(vec3(p.xyx)*.1031);q+=dot(q,q.yzx+33.33);return fract((q.x+q.y)*q.z);}
 void main(){vec2 c=vUv-.5;float r2=dot(c,c);vec2 ca=c*r2*.0045;vec3 x=vec3(texture2D(tDiffuse,vUv+ca).r,texture2D(tDiffuse,vUv).g,texture2D(tDiffuse,vUv-ca).b);
 x*=uExp*mix(1.,.62,smoothstep(.12,.62,r2*1.15));x=aces(x);float l=dot(x,vec3(.2126,.7152,.0722));
 x+=uSh*(1.-smoothstep(0.,.42,l))*smoothstep(0.,.08,l+.03)+uHi*smoothstep(.35,.95,l);
 x=mix(x,x*x*(3.-2.*x),uCon);float gx=max(0.,x.g-max(x.r,x.b));x+=vec3(.16,-.30,.05)*gx; // tame CG-neon greens
 float l2=dot(x,vec3(.2126,.7152,.0722));x=max(mix(vec3(l2),x,uSat),0.);x=mix(12.92*x,1.055*pow(max(x,1e-5),vec3(1./2.4))-.055,step(.0031308,x));
 float g=hs(gl_FragCoord.xy+fract(uTime*7.31)*913.)+hs(gl_FragCoord.xy*1.37+fract(uTime*3.17)*511.)-1.;gl_FragColor=vec4(x+g*.020*(1.-.5*l2),1.);}`;
