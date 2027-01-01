/* Every reading as a point in CIELAB space, drawn with a small perspective projection. */
const Space = (() => {
  const canvas = $('#space'), c = canvas.getContext('2d'), tip = $('#space-tip'), slider = $('#space-time');
  const MID = [20, 46, 4], FLOOR = 14;
  const VIEWS = {serong: [-1.08, .3], atas: [0, 1.5], sisi: [-Math.PI / 2, 0]};
  let yaw = VIEWS.serong[0], pitch = VIEWS.serong[1], data = null, yours = null, hits = [], queued = false, anim = 0, hover = null;

  function project(a, L, b, w, h) {
    const x = a - MID[0], y = L - MID[1], z = b - MID[2];
    const x1 = x * Math.cos(yaw) - z * Math.sin(yaw), z1 = x * Math.sin(yaw) + z * Math.cos(yaw);
    const y2 = y * Math.cos(pitch) - z1 * Math.sin(pitch), z2 = y * Math.sin(pitch) + z1 * Math.cos(pitch);
    const s = Math.min(w / 78, h / 98) * 190 / (190 - z2);
    return [w / 2 + x1 * s, h / 2 - y2 * s, z2, s];
  }
  const limit = () => slider.value >= 1000 ? 1440 : Math.expm1(slider.value / 1000 * MAX) + 1e-6;

  function render() {
    queued = false;
    if (!data) return;
    const dpr = Math.min(devicePixelRatio || 1, 2), w = canvas.clientWidth, h = canvas.clientHeight;
    if (canvas.width !== Math.round(w * dpr)) canvas.width = Math.round(w * dpr);
    if (canvas.height !== Math.round(h * dpr)) canvas.height = Math.round(h * dpr);
    c.setTransform(dpr, 0, 0, dpr, 0, 0);
    c.clearRect(0, 0, w, h);
    const at = (a, L, b) => project(a, L, b, w, h);
    const line = (p, q) => { c.beginPath(); c.moveTo(p[0], p[1]); c.lineTo(q[0], q[1]); c.stroke(); };
    c.lineWidth = 1; c.strokeStyle = '#d5dade';
    for (let a = 0; a <= 45; a += 9) line(at(a, FLOOR, -20), at(a, FLOOR, 30));
    for (let b = -20; b <= 30; b += 10) line(at(0, FLOOR, b), at(45, FLOOR, b));
    c.strokeStyle = '#1f2933'; c.lineWidth = 1.5;
    const O = at(0, FLOOR, -20), axes = [[at(45, FLOOR, -20), 'a* lebih merah'], [at(0, 88, -20), 'L* lebih terang'], [at(0, FLOOR, 30), 'b* lebih kuning']];
    c.font = '15px Bahnschrift, "Segoe UI", sans-serif'; c.fillStyle = '#1f2933';
    for (const [p, text] of axes) {
      if (Math.hypot(p[0] - O[0], p[1] - O[1]) < 45) continue;
      line(O, p);
      const tw = c.measureText(text).width;
      const tx = Math.max(4, Math.min(w - tw - 4, p[0] - tw / 2)), ty = Math.max(16, Math.min(h - 6, p[1] + (p[1] > O[1] - 4 ? 22 : -10)));
      c.lineWidth = 5; c.strokeStyle = '#f7f9fa'; c.strokeText(text, tx, ty); c.fillText(text, tx, ty);
      c.lineWidth = 1.5; c.strokeStyle = '#1f2933';
    }
    const max = limit(), pts = [];
    for (const d of data.donors) {
      const seen = d.filter(r => r[1] <= max).map(r => ({r, p: at(r[3], r[2], r[4])}));
      c.lineWidth = 1.5;
      for (let i = 1; i < seen.length; i++) { c.strokeStyle = seen[i].r[5] + '66'; line(seen[i - 1].p, seen[i].p); }
      for (const {r, p} of seen) pts.push({p, hex: r[5], text: `Donor ${r[0]}, ${duration(r[1])}`});
    }
    if ($('#space-other').checked) for (const r of data.other) {
      if (r[0] <= max) pts.push({p: at(r[2], r[1], r[3]), hex: r[4], other: true, text: `Laboratorium lain, ${duration(r[0])}`});
    }
    if (yours) pts.push({p: at(yours.lab[1], yours.lab[0], yours.lab[2]), hex: yours.hex, yours: true, text: 'Foto Anda'});
    pts.sort((a, b) => a.p[2] - b.p[2]);
    for (const q of pts) {
      const [x, y, , s] = q.p, r = Math.max(2.4, s * .55);
      c.fillStyle = q.hex;
      c.beginPath();
      if (q.other) c.rect(x - r * .8, y - r * .8, r * 1.6, r * 1.6); else c.arc(x, y, q.yours ? r * 2 : r, 0, 7);
      c.fill();
      if (q.other) { c.strokeStyle = '#1f2933'; c.lineWidth = 1; c.stroke(); }
      if (q.yours) {
        c.strokeStyle = '#1f2933'; c.lineWidth = 7; c.stroke(); c.strokeStyle = '#ffd21f'; c.lineWidth = 4; c.stroke();
        c.font = '600 16px Bahnschrift, "Segoe UI", sans-serif';
        c.lineWidth = 5; c.strokeStyle = '#f7f9fa'; c.fillStyle = '#1f2933';
        const tx = Math.max(4, Math.min(w - 100, x - c.measureText(q.text).width / 2)), ty = y + r * 2 + 24;
        c.strokeText(q.text, tx, ty); c.fillText(q.text, tx, ty);
      }
    }
    hits = pts;
    if (hover) { c.strokeStyle = '#1f2933'; c.lineWidth = 2.5; c.beginPath(); c.arc(hover.p[0], hover.p[1], 9, 0, 7); c.stroke(); }
    $('#space-now').textContent = max >= 1440 ? 'Semua, sampai 60 hari' : `Sampai ${duration(max)}`;
    slider.setAttribute('aria-valuetext', $('#space-now').textContent);
  }
  function request() { if (!queued) { queued = true; requestAnimationFrame(render); } }
  function clearTip() { hover = null; tip.hidden = true; }

  function tween(ms, frame, end) {
    const id = ++anim, t0 = performance.now();
    if (calm) { frame(1); request(); end?.(); return; }
    requestAnimationFrame(function step(now) {
      if (id !== anim) return;
      const t = Math.min(Math.max((now - t0) / ms, 0), 1);
      frame(t); request();
      t < 1 ? requestAnimationFrame(step) : end?.();
    });
  }
  function view(name, ms = 700) {
    const [y1, p1] = VIEWS[name], y0 = yaw, p0 = pitch;
    clearTip();
    playing(false);
    tween(ms, t => { const e = 1 - (1 - t) ** 3; yaw = y0 + (y1 - y0) * e; pitch = p0 + (p1 - p0) * e; });
  }
  function playing(on) { $('#space-play').textContent = on ? 'Jeda' : 'Putar waktu'; $('#space-play').dataset.on = on ? 1 : ''; }

  $$('[data-view]').forEach(b => b.onclick = () => view(b.dataset.view));
  $('#space-other').onchange = () => { clearTip(); request(); };
  slider.oninput = () => { anim++; playing(false); clearTip(); request(); };
  $('#space-play').onclick = () => {
    if ($('#space-play').dataset.on) { anim++; return playing(false); }
    clearTip(); playing(true);
    const from = slider.value >= 1000 ? 0 : Number(slider.value);
    tween(7000 * (1 - from / 1000), t => { slider.value = from + (1000 - from) * t; }, () => playing(false));
  };
  let last = null;
  canvas.onpointerdown = e => { anim++; playing(false); clearTip(); last = [e.clientX, e.clientY]; canvas.setPointerCapture(e.pointerId); };
  canvas.onpointermove = e => {
    if (last) {
      yaw -= (last[0] - e.clientX) * .007;
      pitch = Math.max(-.2, Math.min(1.5, pitch + (e.clientY - last[1]) * .006));
      last = [e.clientX, e.clientY];
      return request();
    }
    const r = canvas.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top;
    let best = null, d = 14 ** 2;
    for (const q of hits) { const k = (q.p[0] - x) ** 2 + (q.p[1] - y) ** 2; if (k <= d) { d = k; best = q; } }
    if (best === hover) return;
    hover = best; tip.hidden = !best;
    if (best) {
      tip.textContent = best.text;
      tip.style.left = `${Math.min(best.p[0] + 14, r.width - 180)}px`; tip.style.top = `${best.p[1] + 12}px`;
    }
    request();
  };
  canvas.onpointerup = canvas.onpointercancel = () => { last = null; };
  canvas.onpointerleave = () => { if (!last) { clearTip(); request(); } };
  canvas.onkeydown = e => {
    const d = {ArrowLeft: [-.12, 0], ArrowRight: [.12, 0], ArrowUp: [0, .1], ArrowDown: [0, -.1]}[e.key];
    if (!d) return;
    e.preventDefault(); anim++; playing(false); clearTip();
    yaw += d[0]; pitch = Math.max(-.2, Math.min(1.5, pitch + d[1])); request();
  };
  new ResizeObserver(request).observe(canvas);

  return {
    data(d) { data = d; request(); },
    yours(r) { yours = r; request(); },
    show() {
      slider.value = 1000; $('#space-other').checked = true;
      $('#ruang').scrollIntoView({behavior: calm ? 'auto' : 'smooth'});
      view('sisi');
    }
  };
})();
$('#see-space').onclick = () => Space.show();
