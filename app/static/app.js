const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const el = (tag, props = {}) => Object.assign(document.createElement(tag), props);
/* scene.js (a module) fills this in once the 3D models are loaded. */
const Scene = {ok: false, paint() {}, tones() {}, readings() {}, drop(done) { done(); }};
const sceneReady = new Promise(r => { Scene.ready = r; });
const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
const MAX = Math.log1p(1440);
const pos = h => Math.log1p(Math.min(Math.max(h, 0), 1440)) / MAX;
const TICKS = [[0, '0'], [1, '1 jam'], [6, '6 jam', 1], [24, '1 hari'], [168, '7 hari'], [720, '30 hari', 1], [1440, '60 hari']];

const short = v => String(Number(v.toFixed(1))).replace('.', ',');
function duration(h) {
  if (h < 0.99) return `${Math.round(h * 60)} menit`;
  if (h < 48) return `${h < 10 ? short(h) : Math.round(h)} jam`;
  const d = h / 24;
  return `${d < 10 ? short(d) : Math.round(d)} hari`;
}

/* Time scrubber: stain colours are interpolated between measured readings. */
const time = $('#time');
let colours = null;

function mix(a, b, t) {
  const n = [1, 3, 5].map(i => {
    const x = parseInt(a.slice(i, i + 2), 16), y = parseInt(b.slice(i, i + 2), 16);
    return Math.round(x + (y - x) * t);
  });
  return n;
}

function colourAt(donor, h) {
  const ages = colours.ages;
  let i = ages.findIndex(a => a >= h);
  if (i <= 0) { const c = i ? donor.at(-1) : donor[0]; return mix(c, c, 0); }
  const t = (pos(h) - pos(ages[i - 1])) / (pos(ages[i]) - pos(ages[i - 1]));
  return mix(donor[i - 1], donor[i], t);
}

function scrub() {
  const h = Math.expm1(time.value / 1000 * MAX), text = duration(h);
  $('#now').textContent = text;
  time.setAttribute('aria-valuetext', text);
  if (!colours) return;
  const now = colours.donors.map(d => colourAt(d, h));
  Scene.paint(now, h);
  [...$('#flat').children].forEach((s, i) => { s.style.background = `rgb(${now[i]})`; });
}

/* Drops fall, then time runs to one day. Touching the slider stops it. */
let introRun = 0;
function intro() {
  const id = ++introRun, stop = pos(24) * 1000;
  if (calm) { time.value = stop; return scrub(); }
  time.value = 0; scrub();
  Scene.drop(() => {
    let start = null;
    requestAnimationFrame(function step(t) {
      if (id !== introRun) return;
      start ??= t;
      const p = Math.min((t - start) / 3600, 1);
      time.value = stop * p; scrub();
      if (p < 1) requestAnimationFrame(step);
    });
  });
}
for (const e of ['pointerdown', 'keydown']) time.addEventListener(e, () => { introRun++; });
$('#again').onclick = intro;
time.oninput = scrub;

for (const [h, label, minor] of TICKS) {
  const thumb = `calc(14px + ${pos(h)} * (100% - 28px))`;
  for (const [box, left] of [['#ruler', thumb], ...(h === 720 ? [] : [['#ticks', `${pos(h) * 100}%`], ['#guess-ruler', thumb]])]) {
    const s = el('span', {textContent: label, className: minor ? 'minor' : ''});
    s.style.left = left;
    $(box).append(s);
  }
}

/* Photo input */
const canvas = $('#canvas'), ctx = canvas.getContext('2d');
let img = null, file = null, tool = 'blood', boxes = {}, drag = null, request = 0;

function setTool(name) {
  tool = name;
  $$('.tool').forEach(b => b.setAttribute('aria-pressed', b.dataset.tool === name));
  $('#hint').textContent = name === 'blood'
    ? 'Tarik kotak kecil di dalam noda darah. Hindari tepi dan pantulan cahaya.'
    : 'Tarik kotak pada kartu atau kain putih di dekat noda darah.';
}

function draw() {
  if (!img) return;
  ctx.drawImage(img, 0, 0);
  const w = Math.max(2, canvas.width / 220);
  for (const [k, b] of Object.entries(boxes)) {
    ctx.lineWidth = w * 2; ctx.strokeStyle = '#1f2933'; ctx.strokeRect(...b);
    ctx.lineWidth = w; ctx.strokeStyle = k === 'blood' ? '#ffd21f' : '#fff'; ctx.strokeRect(...b);
  }
  $('#run').disabled = !boxes.blood;
}

async function load(blob) {
  const url = URL.createObjectURL(blob), next = new Image();
  next.src = url;
  try { await next.decode(); } catch { fail('Gambar ini tidak bisa dibuka. Gunakan JPEG atau PNG.'); return false; }
  finally { URL.revokeObjectURL(url); }
  img = next; file = blob; boxes = {};
  ownStatus('');
  own.elements.captured_at.value = '';
  if (blob.lastModified) {
    const t = new Date(blob.lastModified);
    own.elements.captured_at.value = new Date(t - t.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
  }
  canvas.width = img.naturalWidth; canvas.height = img.naturalHeight;
  $('#box-blood').value = $('#box-white').value = '';
  $('#drop').hidden = true; $('#stage').hidden = false;
  clear(); setTool('blood'); draw();
  return true;
}

function clear() {
  request++;
  $('#out').hidden = $('#error').hidden = true; $('#empty').hidden = false;
}

function fail(text) {
  $('#out').hidden = $('#empty').hidden = true;
  $('#error').textContent = text; $('#error').hidden = false;
}

function point(e) {
  const r = canvas.getBoundingClientRect(), fit = (v, max) => Math.max(0, Math.min(max, v));
  return [fit((e.clientX - r.left) * canvas.width / r.width, canvas.width),
          fit((e.clientY - r.top) * canvas.height / r.height, canvas.height)];
}

canvas.onpointerdown = e => { drag = point(e); canvas.setPointerCapture(e.pointerId); };
canvas.onpointermove = e => {
  if (!drag) return;
  const p = point(e);
  boxes[tool] = [Math.min(p[0], drag[0]), Math.min(p[1], drag[1]),
                 Math.abs(p[0] - drag[0]), Math.abs(p[1] - drag[1])].map(Math.round);
  draw();
};
canvas.onpointerup = () => {
  drag = null;
  const b = boxes[tool];
  if (b && (b[2] < 4 || b[3] < 4)) delete boxes[tool];
  $(`#box-${tool}`).value = boxes[tool]?.join(',') ?? '';
  clear(); draw();
  if (tool === 'blood' && boxes.blood && !boxes.white) setTool('white');
};
canvas.onpointercancel = () => { drag = null; };

function setBox(k, text) {
  const v = text.split(',').map(Number);
  if (v.length === 4 && v.every(Number.isFinite)) boxes[k] = v; else delete boxes[k];
  $(`#box-${k}`).value = text;
  clear(); draw();
}
for (const k of ['blood', 'white']) $(`#box-${k}`).onchange = e => setBox(k, e.target.value);
$$('.tool').forEach(b => b.onclick = () => setTool(b.dataset.tool));
$('#file').onchange = e => { if (e.target.files[0]) load(e.target.files[0]); e.target.value = ''; };
const zone = $('#photo');
zone.ondragover = e => { e.preventDefault(); $('#drop').classList.add('over'); };
zone.ondragleave = () => $('#drop').classList.remove('over');
zone.ondrop = e => {
  e.preventDefault(); $('#drop').classList.remove('over');
  if (e.dataTransfer.files[0]) load(e.dataTransfer.files[0]);
};

/* Result */
const id = v => String(v).replace('.', ',');
function show(r) {
  $('#empty').hidden = $('#error').hidden = true; $('#out').hidden = false;
  $('#out').classList.toggle('refused', !r.in_domain);
  $('#swatch').style.background = r.hex;
  $('#verdict').textContent = r.in_domain ? 'Taksiran usia' : 'Model menolak warna ini';
  $('#age').textContent = duration(r.age_h);
  $('#range').textContent = `Rentang 90%: ${duration(r.low_h)} sampai ${duration(r.high_h)}`;
  const lo = pos(r.low_h) * 100, hi = pos(r.high_h) * 100;
  $('#span').style.cssText = `left:${lo}%;width:${hi - lo}%`;
  $('#pin').style.left = `${pos(r.age_h) * 100}%`;
  $('#warnings').replaceChildren(...r.warnings.map(w => el('li', {textContent: w})));
  $('#detail').textContent = `Warna CIELAB ${[...r.lab].map(id).join('; ')}. Jarak dari data latihan ${id(r.distance)}, batas ${id(r.distance_limit)}.`;
  Space.yours(r);
  if (matchMedia('(max-width: 860px)').matches) $('#result').scrollIntoView({behavior: calm ? 'auto' : 'smooth'});
}

async function send(url, options) {
  const id = ++request;
  try {
    const res = await fetch(url, {method: 'POST', ...options}), body = await res.json();
    if (id !== request) return;
    if (!res.ok) return fail(typeof body.detail === 'string' ? body.detail : 'Masukan tidak valid. Periksa nilai yang diisi.');
    show(body);
  } catch { if (id === request) fail('Server tidak dapat dihubungi. Pastikan aplikasi masih berjalan.'); }
}

function run() {
  const form = new FormData();
  form.append('image', file, 'photo');
  form.append('blood', boxes.blood.join(','));
  if (boxes.white) form.append('white', boxes.white.join(','));
  return send('/api/estimate-photo', {body: form});
}
$('#run').onclick = run;
$('#lab').onsubmit = e => {
  e.preventDefault();
  const body = Object.fromEntries([...new FormData(e.target)].map(([k, v]) => [k, Number(v)]));
  send('/api/estimate-lab', {headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
};
function tab(name) {
  for (const t of ['photo', 'lab']) {
    $(`#${t}`).hidden = t !== name;
    $(`#tab-${t}`).setAttribute('aria-pressed', t === name);
  }
  $('#empty').textContent = name === 'photo'
    ? 'Tandai darah dan acuan putih untuk melihat taksiran usia.'
    : 'Masukkan nilai L*, a*, dan b* untuk melihat taksiran usia.';
  clear();
}
$('#tab-photo').onclick = () => tab('photo');
$('#tab-lab').onclick = () => tab('lab');

/* Real samples: the boxes sit on the same stain and cloth in every frame. */
async function trySample(url) {
  tab('photo');
  try {
    if (!await load(await (await fetch(url)).blob())) return;
  } catch { return fail('Contoh tidak dapat dimuat. Pastikan aplikasi masih berjalan.'); }
  setBox('blood', '155,180,35,60'); setBox('white', '260,260,50,50');
  $('#uji').scrollIntoView({behavior: calm ? 'auto' : 'smooth'});
  await run();
}

/* Research dataset: details that rarely change are remembered between photos. */
const own = $('#own'), KEEP = ['donor_id', 'stain_id', 'species', 'substrate', 'temperature_c', 'humidity_pct', 'device', 'deposited_at'];

function ownStatus(text, bad) {
  $('#own-status').textContent = text;
  $('#own-status').classList.toggle('bad', !!bad);
}
function ownCount(s) {
  if (s.photos) $('#own-count').textContent = `${s.photos} foto dari ${s.stains} noda darah dan ${s.donors} donor sudah tersimpan.`;
}
try {
  const saved = JSON.parse(localStorage.getItem('own') || '{}');
  for (const k of KEEP) if (saved[k]) own.elements[k].value = saved[k];
} catch { /* Storage may be blocked; the form still works. */ }

own.onsubmit = async e => {
  e.preventDefault();
  if (!file || !boxes.blood || !boxes.white) return ownStatus('Pilih foto, lalu tandai darah dan acuan putih dulu.', true);
  const meta = Object.fromEntries(new FormData(own)), form = new FormData(), button = own.querySelector('button');
  form.append('image', file, 'photo');
  form.append('blood', boxes.blood.join(','));
  form.append('white', boxes.white.join(','));
  form.append('meta', JSON.stringify(meta));
  button.disabled = true;
  try {
    const res = await fetch('/api/own', {method: 'POST', body: form}), body = await res.json();
    if (!res.ok) return ownStatus(typeof body.detail === 'string' ? body.detail : 'Data belum lengkap.', true);
    ownCount(body);
    ownStatus([`Tersimpan. Usia darah dalam foto ini: ${duration(body.row.age_h)}.`, ...body.warnings].join(' '));
    try { localStorage.setItem('own', JSON.stringify(Object.fromEntries(KEEP.map(k => [k, meta[k]])))); } catch { /* optional */ }
  } catch { ownStatus('Server tidak dapat dihubungi. Pastikan aplikasi masih berjalan.', true); }
  finally { button.disabled = false; }
};

/* Accuracy plot */
const plot = $('#plot'), P = {x: 74, y: 14, w: 552, h: 470};
const px = h => P.x + P.w * pos(h), py = h => P.y + P.h * (1 - pos(h));
let validation = null, metrics = null, points = [];

function drawPlot(mode) {
  const grid = TICKS.map(([h, t, minor]) => `<g class="${minor ? 'minor' : ''}">
    <path class="g" d="M${px(h)} ${P.y}V${P.y + P.h}M${P.x} ${py(h)}H${P.x + P.w}"/>
    ${h === 720 ? '' : `<text x="${px(h)}" y="${P.y + P.h + 24}" text-anchor="${h === 1440 ? 'end' : 'middle'}">${t}</text>`}
    <text x="${P.x - 10}" y="${py(h) + 5}" text-anchor="end">${t}</text></g>`).join('');
  points = validation[mode];
  plot.innerHTML = `${grid}<path class="d" d="M${px(0)} ${py(0)}L${px(1440)} ${py(1440)}"/>` +
    points.map(([t, p, lo, hi]) => `<circle r="5" cx="${px(t).toFixed(1)}" cy="${py(p).toFixed(1)}" class="${t >= lo && t <= hi ? '' : 'miss'}"/>`).join('') +
    `<text x="${P.x + P.w / 2}" y="${P.y + P.h + 50}" text-anchor="middle">Usia sebenarnya (tegak: usia prediksi)</text>`;
  $$('[data-mode]').forEach(b => b.setAttribute('aria-pressed', b.dataset.mode === mode));
  const o = metrics[mode];
  $('#mode-note').textContent = `${Math.round(o.overall.coverage * 100)}% pengukuran berada dalam rentang yang diberikan. Targetnya 90%. Untuk darah 7 sampai 24 jam, galat mediannya ${duration(o.by_age['7-24 jam'].median_abs_err_h)}.`;
  $('#tip').hidden = true;
}
$$('[data-mode]').forEach(b => b.onclick = () => validation && metrics && drawPlot(b.dataset.mode));

plot.onpointermove = e => {
  const r = plot.getBoundingClientRect(), s = 640 / r.width;
  const mx = (e.clientX - r.left) * s, my = (e.clientY - r.top) * s;
  let best = -1, d = 24 ** 2;
  points.forEach(([t, p], i) => {
    const q = (px(t) - mx) ** 2 + (py(p) - my) ** 2;
    if (q < d) { d = q; best = i; }
  });
  plot.querySelector('.on')?.classList.remove('on');
  const tip = $('#tip');
  tip.hidden = best < 0;
  if (best < 0) return;
  const [t, p, lo, hi] = points[best];
  plot.querySelectorAll('circle')[best].classList.add('on');
  tip.textContent = `Sebenarnya ${duration(t)}, prediksi ${duration(p)}. Rentang ${duration(lo)} sampai ${duration(hi)}.`;
  tip.style.left = `${Math.min(px(t) / s + 14, r.width - 230)}px`;
  tip.style.top = `${py(p) / s + 14}px`;
};
plot.onpointerleave = () => { $('#tip').hidden = true; plot.querySelector('.on')?.classList.remove('on'); };

/* Page data */
$('#grid196').append(...Array.from({length: 196}, (_, i) => el('i', {className: i === 195 ? 'ok' : ''})));
const get = url => fetch(url).then(r => { if (!r.ok) throw new Error(url); return r.json(); });

get('/api/colours').then(c => {
  colours = c;
  $('#flat').append(...c.donors.map(() => el('i')));
  const stops = Array.from({length: 41}, (_, i) => {
    const h = Math.expm1(i / 40 * MAX);
    return `rgb(${colourAt(c.donors[3], h)}) ${i * 2.5}%`;
  });
  $('#ramp').style.background = `linear-gradient(90deg, ${stops})`;
  Scene.tones([0, 168, 1440].map(h => colourAt(c.donors[5], h)));
  return sceneReady.then(() => { Scene.tones([0, 168, 1440].map(h => colourAt(c.donors[5], h))); intro(); });
}).catch(scrub);

get('/api/own').then(ownCount).catch(() => {});

get('/api/samples').then(list => {
  $('#samples').hidden = !list.length;
  $('#perubahan').hidden = !list.length;
  for (const s of list) {
    $('#samples').append(el('button', {type: 'button', textContent: s.label, onclick: () => trySample(s.url)}));
    const b = el('button', {type: 'button', onclick: () => trySample(s.url)}), crop = el('span');
    crop.append(el('img', {src: s.url, alt: `Noda darah berusia ${s.label}`}));
    b.append(crop, el('b', {textContent: s.label}));
    $('#strips').append(b);
  }
}).catch(() => { $('#perubahan').hidden = true; });

Promise.all([get('/api/validation'), get('/api/metrics')]).then(([v, m]) => {
  validation = v; metrics = m;
  for (const [name, a] of Object.entries(m.instrument.by_age)) {
    const tr = $('#table').insertRow();
    tr.append(el('th', {scope: 'row', textContent: name}));
    for (const x of [a, m.photo.by_age[name]]) {
      tr.insertCell().textContent = duration(x.median_abs_err_h);
      const c = tr.insertCell();
      c.textContent = `${Math.round(x.coverage * 100)}%`;
      if (x.coverage < 0.8) c.className = 'low';
    }
  }
  drawPlot('instrument');
}).catch(() => { $('#mode-note').textContent = 'Data akurasi tidak dapat dimuat. Muat ulang halaman.'; });
