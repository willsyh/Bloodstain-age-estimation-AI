/* Scroll-driven 3D story: cotton table, fibres and red cells, then the haem molecule.
   Models come from assets/3d/adegan.blend. Stain colours are measured data; shapes are illustrative. */
import * as THREE from 'three';
import {GLTFLoader} from './vendor/three/GLTFLoader.js';

const $ = s => document.querySelector(s);
const canvas = $('#scene'), stage = $('.stage'), veil = $('#veil'), journey = $('#atas');
const beats = [...document.querySelectorAll('.beat')];
const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
const ease = (a, b, v) => { const t = clamp((v - a) / (b - a)); return t * t * (3 - 2 * t); };
const mix = (a, b, t) => a + (b - a) * t;

function random(seed) {
  return () => { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; };
}

const SPOTS = [[-1.95, -.72], [-.68, -.86], [.62, -.7], [1.9, -.62], [-1.86, .72], [-.6, .62], [.7, .78], [1.98, .66]];
const SIZE = [.5, .45, .52, .47, .46, .53, .44, .5];
const HERO = 5;                                   /* the stain the camera dives into */

const STAIN_HEAD = `
varying vec3 vSpot;
uniform vec2 uP[8]; uniform float uG[8]; uniform vec3 uC[8]; uniform float uWet; uniform sampler2D uAO;
float hash(vec2 p){p=fract(p*vec2(123.34,456.21));p+=dot(p,p+45.32);return fract(p.x*p.y);}
float noise(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);
  return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+1.),f.x),f.y);}
float fall(float hi,float lo,float x){return 1.-smoothstep(lo,hi,x);}
float stainMask=0.;vec2 stainDir=vec2(0.);float stainK=0.;`;
const STAIN_COLOUR = `
float ao=texture2D(uAO,vNormalMapUv).r/.617;
{ vec2 p=vSpot.xz; vec3 col=diffuseColor.rgb*(.97+.06*noise(p*3.));
  for(int i=0;i<8;i++){
    vec2 d=p-uP[i];float l=length(d);
    if(l>.85||uG[i]<=0.)continue;
    vec2 a=d/max(l,1e-4);float id=float(i)*7.3;
    float edge=uG[i]*(.84+.24*noise(a*1.5+id)+.12*noise(a*4.+id)+.07*noise(a*11.+id));
    float k=l/edge+(1.-ao)*.06+(noise(p*60.)-.5)*.03;
    float m=fall(1.02,.95,k);
    for(int j=0;j<4;j++){
      float h1=hash(vec2(id,float(j)+.3)),h2=hash(vec2(float(j)+2.1,id));
      vec2 s=vec2(cos(h1*6.28),sin(h1*6.28))*uG[i]*(1.14+.22*h2);
      m=max(m,fall(1.1,.8,length(d-s)/(uG[i]*(.035+.05*h2))+(1.-ao)*.2));}
    col=mix(col,col*vec3(1.,.95,.84),.7*fall(1.16,1.,k));
    float mott=noise(p*5.+id)*.6+noise(p*13.+id)*.4;
    vec3 b=uC[i]*(.93+.14*mott)*mix(1.06,.66,smoothstep(.74,.97,k));
    col=mix(col,b,m);
    if(m>stainMask){stainMask=m;stainDir=a;stainK=k;}
  }
  diffuseColor.rgb=col*mix(1.,ao,mix(.55,.4*(1.-uWet),stainMask)); }`;

async function start() {
  if (new URLSearchParams(location.search).has('flat')) return false;
  let renderer;
  try { renderer = new THREE.WebGLRenderer({canvas, antialias: true, powerPreference: 'high-performance'}); } catch { return false; }
  const loadTexture = (url, srgb) => new THREE.TextureLoader().loadAsync(url).then(t => {
    t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(2.4, 2.4);
    t.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy());
    if (srgb) t.colorSpace = THREE.SRGBColorSpace;
    return t;
  });
  const [gltf, normal, ao] = await Promise.all([
    new GLTFLoader().loadAsync('/static/models/adegan.glb'),
    loadTexture('/static/models/tenun_normal.webp'), loadTexture('/static/models/tenun_ao.webp')]);
  const parts = {};
  gltf.scene.traverse(o => { parts[o.name] = o; });
  const part = n => parts[n];
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFShadowMap;
  renderer.shadowMap.autoUpdate = false;
  renderer.toneMapping = THREE.NoToneMapping;

  /* Soft boxes for reflections on glass, blood and plastic. */
  const studio = new THREE.Scene();
  studio.background = new THREE.Color(.32, .33, .35);
  for (const [x, y, z, w, h, k] of [[-4, 5, -2, 5, 3, 9], [5, 3, 3, 1.4, 5, 5], [0, 6, 4, 6, 1, 4]]) {
    const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({color: new THREE.Color(k, k, k), side: THREE.DoubleSide}));
    m.position.set(x, y, z); m.lookAt(0, 0, 0); studio.add(m);
  }
  const pmrem = new THREE.PMREMGenerator(renderer), env = pmrem.fromScene(studio, .03).texture;
  pmrem.dispose();
  const std = (color, roughness, extra = {}) => new THREE.MeshStandardMaterial({color, roughness, ...extra});

  /* ---------- set A: the table ---------- */
  const A = new THREE.Scene(), cloth = part('cloth');
  A.background = new THREE.Color(.72, .715, .7);
  A.fog = new THREE.Fog(A.background, 15, 30);
  const wet = {value: 0}, U = {
    uP: {value: SPOTS.map(p => new THREE.Vector2(...p))}, uG: {value: SIZE.slice()},
    uC: {value: SPOTS.map(() => new THREE.Color(.1, .03, .02))}, uWet: wet, uAO: {value: ao}};
  cloth.material = std(new THREE.Color(.8, .795, .775), .92, {normalMap: normal, normalScale: new THREE.Vector2(.75, .75)});
  cloth.material.onBeforeCompile = s => {
    Object.assign(s.uniforms, U);
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vSpot;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nvSpot=(modelMatrix*vec4(position,1.)).xyz;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>${STAIN_HEAD}`)
      .replace('#include <map_fragment>', STAIN_COLOUR)
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor=mix(roughness,mix(.7,.16,uWet),stainMask);')
      .replace('#include <normal_fragment_maps>', `vec3 flatN=normal;
#include <normal_fragment_maps>
      normal=normalize(mix(normal,normalize(flatN+(viewMatrix*vec4(stainDir.x,0.,stainDir.y,0.)).xyz*pow(min(stainK,1.),3.)*.9),stainMask*uWet*.9));`);
  };
  cloth.receiveShadow = cloth.castShadow = true;
  A.add(cloth);
  /* Flat cloth under these lights shows its own base colour, so the blood colours stay true. */
  const key = new THREE.DirectionalLight(0xffffff, .7 * Math.PI / .64);
  key.position.set(-7.2, 7, -4.2);
  key.castShadow = true; key.shadow.mapSize.set(2048, 2048); key.shadow.bias = -.0006; key.shadow.normalBias = .02; key.shadow.radius = 3;
  Object.assign(key.shadow.camera, {left: -8, right: 8, top: 7, bottom: -7, near: 1, far: 28});
  A.add(key, new THREE.HemisphereLight(0xffffff, 0xb9b2a6, .3 * Math.PI));

  const gloss = {envMap: env, envMapIntensity: .55};
  const paint = {kuning: std(new THREE.Color(.96, .6, .012), .38, gloss), hitam: std(0x0c0e11, .5), putih: std(0xefefec, .4, gloss),
    karet: std(0x15181c, .55, gloss), darah_cair: std(0x6d0507, .12, gloss),
    kaca: new THREE.MeshStandardMaterial({color: 0xdfeef2, roughness: .05, transparent: true, opacity: .28, envMap: env, envMapIntensity: 1.3, depthWrite: false, side: THREE.DoubleSide})};
  const dress = (o, cast = true) => o.traverse(m => { if (m.isMesh) { m.material = paint[m.material.name.split('.')[0]] || m.material; m.castShadow = cast; m.receiveShadow = true; } });
  const marker = part('marker'), ruler = part('scale'), pipette = part('pipette');
  [marker, ruler, pipette].forEach(o => dress(o));
  part('pipette_glass').castShadow = false; part('pipette_glass').renderOrder = 2;
  marker.position.set(2.85, 0, innerWidth > 860 ? -2.25 : -1.85); marker.rotation.y = -.42;
  ruler.position.set(-3.2, 0, 2.05);
  pipette.visible = false;
  const drop = new THREE.Mesh(new THREE.SphereGeometry(.13, 32, 24), paint.darah_cair);
  drop.castShadow = true; drop.visible = false;
  A.add(marker, ruler, pipette, drop);

  /* ---------- set B: cotton fibres and red cells ---------- */
  const B = new THREE.Scene(), rnd = random(77), small = innerWidth < 861;
  B.background = new THREE.Color(.085, .006, .008);
  B.fog = new THREE.FogExp2(B.background, .052);
  const warm = new THREE.DirectionalLight(0xffe3d2, 3.4), rim = new THREE.DirectionalLight(0xff4a3c, 4.5);
  warm.position.set(-3, 5, 4); rim.position.set(4, -1, -6);
  B.add(warm, rim, new THREE.HemisphereLight(0xff9c8a, 0x2a0406, .9));
  const cotton = std(0xe9dfcc, .7), threads = new THREE.Group();
  for (let i = 0; i < 20; i++) {
    const f = new THREE.Mesh(part(`fibre${i % 4}`).geometry, cotton), a = rnd() * 6.28, r = 3.1 + rnd() * 5.5;
    f.position.set(Math.cos(a) * r, Math.sin(a) * r * .8, 4 - i * 2.3);
    f.rotation.set(rnd() * .9 - .45, rnd() * 1.4 - .7, a + 1.57 + rnd() * .5);
    f.scale.setScalar(.75 + rnd() * .5);
    threads.add(f);
  }
  B.add(threads);
  const count = small ? 170 : 320, cells = new THREE.InstancedMesh(part('rbc').geometry,
    new THREE.MeshStandardMaterial({color: 0xa80d12, roughness: .34, envMap: env, envMapIntensity: .35}), count);
  cells.frustumCulled = false;
  const cell = Array.from({length: count}, (_, i) => {
    const a = rnd() * 6.28, r = 1.9 + rnd() ** .7 * 8;
    return {p: new THREE.Vector3(Math.cos(a) * r, Math.sin(a) * r * .8, 3 - rnd() * 48), axis: new THREE.Vector3(rnd() - .5, rnd() - .5, rnd() - .5).normalize(), a: rnd() * 6.28, w: .1 + rnd() * .25, s: .55 + rnd() * .2, f: rnd() * 6.28};
  });
  cell[0] = {p: new THREE.Vector3(.5, .1, -34), axis: new THREE.Vector3(1, .2, 0).normalize(), a: 1.25, w: .04, s: 1.7, f: 0};
  B.add(cells);
  const mat = new THREE.Matrix4(), quat = new THREE.Quaternion(), pos = new THREE.Vector3(), scl = new THREE.Vector3();
  function drift(t) {
    cell.forEach((c, i) => {
      pos.copy(c.p); pos.y += Math.sin(t * .35 + c.f) * .18; pos.x += Math.cos(t * .27 + c.f) * .14;
      mat.compose(pos, quat.setFromAxisAngle(c.axis, c.a + t * c.w), scl.setScalar(c.s));
      cells.setMatrixAt(i, mat);
    });
    cells.instanceMatrix.needsUpdate = true;
  }

  /* ---------- set C: haem ---------- */
  const C = new THREE.Scene(), haem = new THREE.Group();
  C.background = new THREE.Color(.2, .02, .02); C.fog = new THREE.Fog(C.background, 14, 46);
  const sun = new THREE.DirectionalLight(0xffffff, 3), back = new THREE.DirectionalLight(0xffd9c8, 2.2);
  sun.position.set(-4, 7, 6); back.position.set(5, 2, -7);
  C.add(sun, back, new THREE.HemisphereLight(0xffffff, 0x40302c, 1.1));
  const shine = {envMap: env, envMapIntensity: .5}, atom = {
    karbon: std(0x23282e, .36, shine), nitrogen: std(0x2f6fe0, .3, shine), oksigen: std(0xf0321f, .25, shine),
    besi: std(0xffa02e, .22, {...shine, metalness: .35, envMapIntensity: .9}), hidrogen: std(0xeef1f3, .35, shine), ikatan: std(0xb9c0c6, .4, shine)};
  const ligands = {};
  for (const n of ['heme', 'o2', 'water', 'his_near', 'his_far']) {
    const g = part(n); g.position.set(0, 0, 0);
    g.traverse(m => { if (m.isMesh) m.material = atom[m.material.name.split('.')[0]]; });
    ligands[n] = g; haem.add(g);
  }
  C.add(haem);
  const far = new THREE.MeshStandardMaterial({color: 0x8d8580, roughness: .6}), crowd = new THREE.Group();
  for (let i = 0; i < 16; i++) {
    const g = new THREE.Group(), a = i / 16 * 6.28 + rnd(), r = 11 + rnd() * 9;
    for (const n of ['heme_C', 'heme_bonds']) g.add(new THREE.Mesh(part(n).geometry, far));
    g.position.set(Math.cos(a) * r, Math.sin(a) * r * .7, -16 - rnd() * 16); g.rotation.set(rnd() * 6, rnd() * 6, rnd() * 6);
    crowd.add(g);
  }
  C.add(crowd);

  /* ---------- camera path ---------- */
  const cam = new THREE.PerspectiveCamera(40, 1, .05, 90), look = new THREE.Vector3(), eye = new THREE.Vector3();
  const state = {u: 0, yaw: 0, pitch: 0, aimX: 0, aimY: 0, mx: 0, my: 0, tone: null, age: 0, readings: null};
  const target = new THREE.Vector3(SPOTS[HERO][0], 0, SPOTS[HERO][1]);

  function measure() {                            /* 0 at the top, n when beat n is centred */
    const mid = innerHeight / 2, at = [0, ...beats.map(b => { const r = b.getBoundingClientRect(); return r.top + r.height / 2 - mid + scrollY; })];
    let u = at.length - 1;
    for (let i = 1; i < at.length; i++) if (scrollY < at[i]) { u = i - 1 + clamp((scrollY - at[i - 1]) / (at[i] - at[i - 1])); break; }
    return u;
  }

  function offset(w, h, x, y) { cam.setViewOffset(w, h, -x * w, -y * h, w, h); }

  function frameA(u, w, h, wide) {
    const d = ease(0, 1, u), dive = ease(1, 1.52, u);
    const yaw = -.28 + state.yaw + state.mx * .05, pitch = .8 + state.pitch + state.my * .03;
    const fit = wide ? 11.2 * Math.max(1, 1.5 / cam.aspect) : 9.4 / Math.min(1, cam.aspect * 1.05);
    const far = mix(fit, 2.9, d), dist = mix(far, .34, dive), y = mix(yaw, -.75, d), p = mix(pitch, mix(.5, 1.35, dive), d);
    look.set(0, .1, -.1).lerp(target, d);
    eye.set(Math.sin(y) * Math.cos(p), Math.sin(p), Math.cos(y) * Math.cos(p)).multiplyScalar(dist).add(look);
    const shift = 1 - dive;
    offset(w, h, wide ? mix(.19, .17, d) * shift : 0, wide ? mix(-.05, 0, d) : mix(.06, -.16, d) * shift);
  }
  function frameB(u, w, h, wide) {
    const t = clamp((u - 1.5) / 1.02), z = mix(6, -32.2, t * t * (3 - 2 * t) * .55 + t * .45);
    eye.set(Math.sin(t * 5) * .5, Math.cos(t * 4) * .35, z);
    look.set(mix(0, .5, t), mix(0, .1, t), z - 6);
    const s = 1 - ease(.82, 1, t);
    offset(w, h, (wide ? .14 : 0) * s, (wide ? 0 : -.16) * s);
  }
  function frameC(u, w, h, wide, t) {
    const into = ease(2.48, 3, u), around = mix(-.9, .95, clamp((u - 2.5) / 2.5)) + state.yaw * .8;
    const r = mix(4, wide ? 15.5 : 15.5 / Math.min(1, cam.aspect * 1.35), into), p = .42 + .1 * Math.sin(u * 1.7) + state.pitch * .5;
    look.set(0, .5, 0);
    eye.set(Math.sin(around) * Math.cos(p), Math.sin(p), Math.cos(around) * Math.cos(p)).multiplyScalar(r).add(look);
    offset(w, h, wide ? .17 : 0, wide ? 0 : -.17);
    const gone = ease(3.25, 3.72, u), come = ease(3.45, 3.9, u), leave = ease(4.22, 4.6, u), his = ease(4.4, 4.9, u);
    const hum = calm ? 0 : Math.sin(t * 2.1) * .05;
    const set = (g, show, x, y, z) => { g.visible = show > .01; g.scale.setScalar(Math.max(show, .001)); g.position.set(x, y + hum * (g === ligands.heme ? 0 : 1), z); };
    set(ligands.o2, 1 - gone, gone * 2.5, gone * 6, 0);
    set(ligands.water, come * (1 - leave), mix(-5, 0, come) + leave * 4, mix(4, 0, come) + leave * 5, 0);
    set(ligands.his_far, his, 0, mix(5, 0, his), 0);
    atom.besi.color.setRGB(mix(1, .78, gone), mix(.36, .2, gone), mix(.03, .03, gone));
    haem.rotation.y = calm ? 0 : Math.sin(t * .3) * .12;
    if (state.tone) {
      const f = clamp(u - 3, 0, 2), i = Math.min(1, Math.floor(f));
      C.background.copy(state.tone[i]).lerp(state.tone[i + 1], f - i).multiplyScalar(.5);
      C.fog.color.copy(C.background);
    }
    return {gone, come, leave, his, into};
  }

  /* ---------- labels ---------- */
  const tags = Object.fromEntries(['lab', 'fe', 'lig'].map(n => [n, $(`#tag-${n}`)]));
  function tag(el, show, p, w, h, text) {
    el.style.opacity = show;
    el.hidden = show < .02;
    if (el.hidden) return;
    if (text && el.textContent !== text) el.textContent = text;
    p.project(cam);
    el.style.transform = `translate(${clamp((p.x + 1) / 2 * w, 8, w - el.offsetWidth - 8)}px,${clamp((1 - p.y) / 2 * h, 8, h - 40)}px)`;
  }
  const v = new THREE.Vector3();
  function labText() {
    const d = state.readings?.donors[HERO];
    if (!d) return 'L* a* b*';
    const r = d.reduce((a, b) => Math.abs(Math.log1p(b[1]) - Math.log1p(state.age)) < Math.abs(Math.log1p(a[1]) - Math.log1p(state.age)) ? b : a);
    return `L* ${Math.round(r[2])}  a* ${Math.round(r[3])}  b* ${Math.round(r[4])}`;
  }

  /* ---------- drawing ---------- */
  let queued = false, visible = true, quality = 1, shadows = true, busy = false, rest = 0, sharp = false;
  const clock0 = performance.now();
  function draw(now) {
    queued = false;
    const w = stage.clientWidth, h = stage.clientHeight, wide = innerWidth > 860;
    if (!w || !h || !visible) return;
    const ratio = Math.min(devicePixelRatio || 1, 1.5) * (sharp ? 1 : quality);
    if (renderer.getPixelRatio() !== ratio) renderer.setPixelRatio(ratio);
    const size = renderer.getSize(new THREE.Vector2());
    if (size.x !== w || size.y !== h) renderer.setSize(w, h, false);
    cam.aspect = w / h;
    const u = state.u = measure(), t = (now - clock0) / 1000;
    state.mx += (state.aimX - state.mx) * .08; state.my += (state.aimY - state.my) * .08;
    const set = u < 1.5 ? A : u < 2.5 ? B : C;
    let c = null;
    if (set === A) frameA(u, w, h, wide); else if (set === B) { frameB(u, w, h, wide); drift(calm ? 0 : t); } else c = frameC(u, w, h, wide, t);
    cam.position.copy(eye); cam.lookAt(look); cam.updateProjectionMatrix(); cam.updateMatrixWorld();
    if (shadows && set === A) { renderer.shadowMap.needsUpdate = true; shadows = busy; }
    renderer.render(set, cam);

    const cut = Math.max(1 - Math.abs(u - 1.5) / .13, 1 - Math.abs(u - 2.5) / .1, 0);
    veil.style.opacity = Math.min(1, cut * 1.6);
    veil.style.background = u < 2 ? `#${U.uC.value[HERO].getHexString()}` : '#5d0a0c';
    tag(tags.lab, set === A ? ease(.75, 1, u) * (1 - ease(1.08, 1.25, u)) : 0, v.copy(target).add(new THREE.Vector3(.34, .12, -.2)), w, h, labText());
    tag(tags.fe, c ? c.into : 0, v.set(.5, -.35, .6).applyMatrix4(haem.matrixWorld), w, h, c && c.gone > .5 ? 'Fe³⁺' : 'Fe²⁺');
    const name = !c ? '' : c.his > .5 ? 'Histidin' : c.come > .5 && c.leave < .5 ? 'H₂O' : 'O₂';
    const clear = !c ? 0 : name === 'O₂' ? 1 - ease(0, .6, c.gone) : name === 'H₂O' ? ease(.6, 1, c.come) * (1 - ease(0, .4, c.leave)) : ease(.6, 1, c.his);
    tag(tags.lig, clear * (c?.into || 0), v.set(.9, name === 'Histidin' ? 4 : 3, 0).applyMatrix4(haem.matrixWorld), w, h, name);
    const easing = Math.abs(state.aimX - state.mx) + Math.abs(state.aimY - state.my) > .01;
    if ((set !== A && !calm) || busy || (set === A && easing)) request();
    else if (!sharp && quality < 1) rest = setTimeout(() => { sharp = true; draw(performance.now()); sharp = false; }, 160);
  }
  function request() { clearTimeout(rest); if (!queued) { queued = true; requestAnimationFrame(draw); } }
  new IntersectionObserver(([e]) => { visible = e.isIntersecting; if (visible) request(); }).observe(journey);
  new ResizeObserver(request).observe(stage);
  addEventListener('scroll', request, {passive: true});

  /* ---------- input ---------- */
  let last = null;
  const turn = (dx, dy) => { state.yaw = clamp(state.yaw + dx, -1, 1); state.pitch = clamp(state.pitch + dy, -.38, .6); request(); };
  canvas.addEventListener('pointerdown', e => { last = [e.clientX, e.clientY]; canvas.setPointerCapture(e.pointerId); });
  canvas.addEventListener('pointermove', e => {
    if (!last) return;
    turn((last[0] - e.clientX) * .005, (e.clientY - last[1]) * .004);
    last = [e.clientX, e.clientY];
  });
  for (const k of ['pointerup', 'pointercancel']) canvas.addEventListener(k, () => { last = null; });
  canvas.addEventListener('keydown', e => {
    const d = {ArrowLeft: [-.1, 0], ArrowRight: [.1, 0]}[e.key];
    if (d) { e.preventDefault(); turn(...d); }
  });
  if (!calm && matchMedia('(pointer: fine)').matches) addEventListener('pointermove', e => {
    if (!visible || state.u > 1.2) return;
    state.aimX = e.clientX / innerWidth * 2 - 1; state.aimY = e.clientY / innerHeight * 2 - 1; request();
  }, {passive: true});
  canvas.addEventListener('webglcontextlost', () => document.body.classList.add('no-gl'));

  /* ---------- page interface ---------- */
  let run = 0;
  const TIP = 1.55, STEP = .36, FALL = .3;
  Object.assign(Scene, {
    ok: true,
    paint(list, hours) {
      list.forEach((c, i) => U.uC.value[i].setRGB(c[0] / 255, c[1] / 255, c[2] / 255, THREE.SRGBColorSpace));
      wet.value = Math.max(0, 1 - hours / .75); state.age = hours;
      request();
    },
    tones(list) { state.tone = list.map(c => new THREE.Color().setRGB(c[0] / 255, c[1] / 255, c[2] / 255, THREE.SRGBColorSpace)); request(); },
    readings(d) { state.readings = d; request(); },
    /* The pipette visits each spot and releases one drop. */
    drop(done) {
      const id = ++run, t0 = performance.now(), order = [0, 1, 2, 3, 7, 6, 5, 4];
      busy = shadows = true; U.uG.value.fill(0);
      (function step(now) {
        if (id !== run) return;
        const t = Math.max(0, (now - t0) / 1000 - .25);
        drop.visible = false;
        order.forEach((spot, n) => {
          const s = t - n * STEP, [x, z] = SPOTS[spot];
          if (s >= 0 && s < FALL) { drop.visible = true; drop.position.set(x, TIP * (1 - (s / FALL) ** 2) + .05, z); drop.scale.set(1, 1 + s, 1); }
          const g = clamp((s - FALL) / .5);
          U.uG.value[spot] = g ? SIZE[spot] * (.3 + .7 * (1 - (1 - g) ** 3)) : 0;
        });
        const k = clamp(t / STEP, 0, order.length - 1), i = Math.min(order.length - 2, Math.floor(k)), f = ease(.25, 1, k - i);
        const a = SPOTS[order[i]], b = SPOTS[order[i + 1]], out = ease(order.length * STEP, order.length * STEP + .7, t);
        pipette.visible = out < 1;
        pipette.position.set(mix(a[0], b[0], f), TIP + .1 + out * 9 + (1 - ease(-.25, .05, t - .2)) * 2, mix(a[1], b[1], f));
        pipette.rotation.z = -.1;
        request();
        if (t < order.length * STEP + .8) requestAnimationFrame(step);
        else { busy = false; shadows = true; pipette.visible = false; request(); done(); }
      })(t0);
    },
    debug: {renderer, draw: () => draw(performance.now()), state}
  });
  /* Draw every set once now, so the first scroll does not stutter, and lower the
     resolution on a slow GPU. Frame gaps are not used: a throttled tab looks slow too. */
  drift(0);
  renderer.setPixelRatio(Math.min(devicePixelRatio || 1, 1.5)); renderer.setSize(stage.clientWidth, stage.clientHeight, false);
  const gl = renderer.getContext(), dot = new Uint8Array(4);
  const timed = (set, frame, u) => {
    cam.aspect = stage.clientWidth / stage.clientHeight;
    frame(u, stage.clientWidth, stage.clientHeight, innerWidth > 860, 0);
    cam.position.copy(eye); cam.lookAt(look); cam.updateProjectionMatrix();
    return Math.min(...[0, 1, 2].map(() => {
      const t = performance.now();
      renderer.render(set, cam); gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, dot);
      return performance.now() - t;
    }));
  };
  const cost = [timed(A, frameA, 1), timed(B, frameB, 2), timed(C, frameC, 4)];
  quality = clamp(Math.sqrt(12 / Math.max(...cost)), .55, 1);
  Scene.debug.cost = cost;
  return true;
}

start().catch(e => { console.error(e); return false; }).then(ok => {
  if (!ok) document.body.classList.add('no-gl');
  Scene.ready();
});
