/* Five rounds of guessing against held-out predictions. */
const Quiz = (() => {
  const BINS = [[.5, 6], [7, 24], [25, 168], [169, 720], [721, 1440]], slider = $('#guess');
  let pool = [], rounds = [], n = 0, score = [0, 0], open = false;
  const guess = () => Math.expm1(slider.value / 1000 * MAX);

  function label() { $('#guess-now').textContent = duration(guess()); slider.setAttribute('aria-valuetext', duration(guess())); }
  function start() {
    const donors = pool.map((_, i) => i).sort(() => Math.random() - .5);
    rounds = BINS.map(([lo, hi], i) => {
      const list = pool[donors[i]].filter(r => r[1] >= lo && r[1] <= hi);
      return list[Math.floor(Math.random() * list.length)];
    }).sort(() => Math.random() - .5);
    n = 0; score = [0, 0]; next();
  }
  function next() {
    open = true;
    $('#kuis').style.background = rounds[n][5];
    $('#quiz-title').textContent = 'Berapa usia darah ini?';
    $('#quiz-round').textContent = `Ronde ${n + 1} dari 5. Anda ${score[0]}, AI ${score[1]}.`;
    $('#quiz-text').textContent = 'Seluruh latar ini adalah warna noda darah asli. Geser penanda, lalu kunci tebakan Anda.';
    $('#quiz-lanes').hidden = true; slider.disabled = false; slider.value = 500; label();
    $('#quiz-go').textContent = 'Kunci tebakan';
  }
  function reveal() {
    open = false; slider.disabled = true;
    const r = rounds[n], you = guess(), gap = h => Math.abs(pos(h) - pos(r[1]));
    const d = gap(you) - gap(r[6]), tie = Math.abs(d) < 1e-3;
    if (tie) { score[0]++; score[1]++; } else score[d < 0 ? 0 : 1]++;
    for (const [id, h] of [['real', r[1]], ['you', you], ['ai', r[6]]]) {
      $(`#lane-${id} i`).style.left = `${pos(h) * 100}%`;
      $(`#lane-${id} span`).textContent = duration(h);
    }
    $('#quiz-lanes').hidden = false;
    $('#quiz-title').textContent = tie ? 'Seri' : d < 0 ? 'Anda lebih dekat' : 'AI lebih dekat';
    $('#quiz-text').textContent = `Darah ini berusia ${duration(r[1])}. AI belum pernah melihat donor ini saat latihan.`;
    $('#quiz-round').textContent = `Ronde ${n + 1} dari 5. Anda ${score[0]}, AI ${score[1]}.`;
    $('#quiz-go').textContent = n < 4 ? 'Darah berikutnya' : 'Lihat hasil';
  }
  function finish() {
    const [a, b] = score;
    $('#quiz-title').textContent = a === b ? `Seri, ${a} sama` : a > b ? `Anda menang ${a} lawan ${b}` : `AI menang ${b} lawan ${a}`;
    $('#quiz-round').textContent = 'Permainan selesai';
    $('#quiz-text').textContent = 'AI membaca angka warna dari alat ukur. Anda melihat warna yang sama lewat layar, jadi ini bukan perbandingan ilmiah.';
    $('#quiz-lanes').hidden = true; $('#quiz-go').textContent = 'Main lagi';
    n = 5;
  }
  slider.oninput = label;
  $('#quiz-go').onclick = () => {
    if (!pool.length) return;
    if (n >= 5) return start();
    if (open) return reveal();
    if (++n < 5) next(); else finish();
  };
  label();
  return {data(d) { pool = d.donors; start(); }};
})();

get('/api/readings').then(d => { Space.data(d); Quiz.data(d); sceneReady.then(() => Scene.readings(d)); }).catch(() => { $('#ruang').hidden = $('#kuis').hidden = true; });
