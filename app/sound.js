/* 聲音：試聽整場戲、畫波形、錄音。
   轉頭、畫面外講話，用左右聲道、悶化、殘響做出方向感；這裡聽到的和主機最後混音用同一張表（rules.js 的 face）。 */
(() => {
  const SD = window.SD;
  let ctx = null, wet = null, mic = null;
  const bufs = new Map(), waiting = new Map(), peaks = new Map();
  const S = (SD.sound = { playing: false, at: 0, scene: "" });
  /* iPhone 側邊切到靜音，這裡的聲音會跟著沒有（WebKit 237322）。你按了播放就是要聽，所以先說這是「播放」；
     錄音的時候要換成「邊錄邊放」，不然麥克風收不到。舊的手機沒有這個，就照舊 */
  const session = (type) => { try { if (navigator.audioSession) navigator.audioSession.type = type; } catch (e) { /* 照舊 */ } };
  const audio = () => {
    if (!ctx) {
      ctx = new (window.AudioContext || window.webkitAudioContext)();
      /* 小房間的殘響：很短，只是讓畫面外的聲音退後一點 */
      const n = Math.round(ctx.sampleRate * 0.45), b = ctx.createBuffer(2, n, ctx.sampleRate);
      for (let c = 0; c < 2; c++) { const d = b.getChannelData(c); for (let i = 0; i < n; i++) d[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / n, 3.2); }
      wet = ctx.createConvolver(); wet.buffer = b; wet.connect(ctx.destination);
    }
    if (ctx.state !== "running") ctx.resume();                /* iPhone 接完電話是 interrupted，不是 suspended */
    return ctx;
  };
  /* 手指按下去的當下先把聲音打開，晚一點才播也行（iPhone 只認按下去那一刻） */
  S.wake = () => { if (!mic) session("playback"); audio(); };
  S.decode = (ab) => { const c = ctx || audio(); return new Promise((ok, no) => { const p = c.decodeAudioData(ab, ok, () => no(new Error("這個聲音檔瀏覽器讀不懂，換成 wav、mp3 或 m4a"))); if (p && p.catch) p.catch(() => {}); }); };
  /* 單聲道 16 位元的 wav */
  S.wav = (b) => {
    const n = b.length, v = new DataView(new ArrayBuffer(44 + n * 2)), ch = Array.from({ length: b.numberOfChannels }, (_, i) => b.getChannelData(i)), put = (at, s) => { for (let i = 0; i < 4; i++) v.setUint8(at + i, s.charCodeAt(i)); };
    put(0, "RIFF"); v.setUint32(4, 36 + n * 2, true); put(8, "WAVE"); put(12, "fmt "); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true);
    v.setUint32(24, b.sampleRate, true); v.setUint32(28, b.sampleRate * 2, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true); put(36, "data"); v.setUint32(40, n * 2, true);
    for (let i = 0; i < n; i++) { let x = 0; for (const c of ch) x += c[i]; v.setInt16(44 + i * 2, Math.max(-1, Math.min(1, x / ch.length)) * 32767, true); }
    return new Blob([v], { type: "audio/wav" });
  };
  S.load = (id) => {
    if (bufs.has(id)) return Promise.resolve(bufs.get(id));
    if (waiting.has(id)) return waiting.get(id);
    const p = (async () => {
      const m = SD.app.media.get(id), blob = m && !m.url ? await SD.box.get("blob", id) : null;
      const ab = blob ? await blob.arrayBuffer() : await (await fetch(m && m.url ? m.url : SD.url(id))).arrayBuffer();
      const b = await S.decode(ab);
      bufs.set(id, b); return b;
    })();
    waiting.set(id, p); p.catch(() => {}).finally(() => waiting.delete(id));
    return p;
  };
  /* 波形：每秒 50 格的最大值。還沒好先回 null，好了自己重畫 */
  S.peaks = (id) => {
    if (peaks.has(id)) return peaks.get(id);
    peaks.set(id, null);
    S.load(id).then((b) => {
      const d = b.getChannelData(0), step = Math.max(1, Math.round(b.sampleRate / 50)), out = [];
      for (let i = 0; i < d.length; i += step) { let m = 0; for (let k = i; k < Math.min(d.length, i + step); k += 4) m = Math.max(m, Math.abs(d[k])); out.push(m); }
      const top = Math.max(0.05, ...out); peaks.set(id, out.map((x) => x / top)); SD.draw();
    }).catch(() => {});
    return null;
  };
  const chain = (face) => {
    const f = SD.FACE[face] || SD.FACE.cam, low = ctx.createBiquadFilter(), pan = ctx.createStereoPanner(), g = ctx.createGain(), w = ctx.createGain();
    low.type = "lowpass"; low.frequency.value = f.cut; pan.pan.value = f.pan; g.gain.value = f.gain; w.gain.value = f.wet;
    low.connect(pan); pan.connect(g); g.connect(ctx.destination); g.connect(w); w.connect(wet);
    return low;
  };
  let live = [], tick = 0, t0 = 0, from = 0, till = 0, turn = 0;      /* turn：聲音還在載就按了停、按了別的，前面那次不要再出聲 */
  /* 播放頭和秒數每一格都要動，直接改那兩個地方，不用整個畫面重算 */
  const head = () => { for (const el of document.querySelectorAll("[data-head]")) el.style.setProperty("--t", S.at); for (const el of document.querySelectorAll("[data-now]")) { const x = SD.tc(S.at); if (el.textContent !== x) el.textContent = x; } };
  S.head = head;
  S.stop = () => { turn++; for (const s of live) { try { s.stop(); } catch (e) { /* 已經停了 */ } } live = []; cancelAnimationFrame(tick); if (S.solo === "bed") { S.solo = ""; SD.draw(); } if (S.playing) { S.playing = false; SD.draw(); } };
  const move = () => {
    if (!S.playing) return;
    S.at = Math.min(till, from + Math.max(0, ctx.currentTime - t0));
    head();
    if (S.at >= till) { S.stop(); S.at = from; head(); SD.draw(); return; }
    const now = SD.now && SD.now(S.at);
    if (now !== S.now) { S.now = now; SD.draw(); }
    tick = requestAnimationFrame(move);
  };
  /* 從 a 秒播到 b 秒。沒有聲音檔的台詞會靜音，但播放頭照走，抓得到節奏 */
  S.play = async (scene, a, b) => {
    S.stop(); if (!mic) session("playback"); audio(); const me = turn;
    const list = scene.lines.filter((l) => l.audio && l.at + l.dur > a && l.at < b);
    const got = await Promise.all(list.map((l) => S.load(l.audio).then((buf) => ({ l, buf })).catch(() => null)));
    if (turn !== me) return;
    t0 = ctx.currentTime + 0.06; from = a; till = b; S.playing = true; S.scene = scene.id;
    for (const x of got) {
      if (!x) continue;
      const s = ctx.createBufferSource(), skip = Math.max(0, a - x.l.at), when = t0 + Math.max(0, x.l.at - a);
      s.buffer = x.buf; s.connect(chain(x.l.face)); s.start(when, skip, Math.max(0.01, Math.min(x.buf.duration - skip, b - Math.max(a, x.l.at)))); live.push(s);
    }
    tick = requestAnimationFrame(move); SD.draw();
  };
  S.one = async (line) => {
    S.stop(); if (!mic) session("playback"); audio(); const me = turn, b = await S.load(line.audio);
    if (turn !== me) return;
    const s = ctx.createBufferSource();
    s.buffer = b; s.connect(chain(line.face)); s.start(); live = [s]; S.solo = line.id; SD.draw();
    s.onended = () => { if (S.solo === line.id) { S.solo = ""; SD.draw(); } };
  };
  /* ---------- 底聲：一個地方平常就有的聲音（冷氣、風扇、雨） ----------
     主機接整支片的時候鋪在最底下（home/bed.py），這裡只給他試聽。照 rules.js 的曲線用亂數做，頭尾接得起來，可以一直循環。
     回傳左右兩聲道，聽起來剛好 0 dB */
  const ear = (f) => { const q = Math.max(f, 1) ** 2; return (12194 ** 2 * q * q) / ((q + 20.6 ** 2) * Math.sqrt((q + 107.7 ** 2) * (q + 737.9 ** 2)) * (q + 12194 ** 2)) * 1.2589; };
  const fft = (re, im) => {
    const n = re.length;
    for (let i = 1, j = 0; i < n; i++) { let b = n >> 1; for (; j & b; b >>= 1) j ^= b; j ^= b; if (i < j) { [re[i], re[j]] = [re[j], re[i]]; [im[i], im[j]] = [im[j], im[i]]; } }
    for (let m = 2; m <= n; m *= 2) {
      const h = m / 2, c = new Float64Array(h), s = new Float64Array(h);
      for (let k = 0; k < h; k++) { c[k] = Math.cos((2 * Math.PI * k) / m); s[k] = Math.sin((2 * Math.PI * k) / m); }
      for (let i = 0; i < n; i += m) for (let k = 0; k < h; k++) { const a = i + k, b = a + h, x = re[b] * c[k] - im[b] * s[k], y = re[b] * s[k] + im[b] * c[k]; re[b] = re[a] - x; im[b] = im[a] - y; re[a] += x; im[a] += y; }
    }
  };
  S.wave = (key, n, rate) => {
    const b = SD.R.beds.find((x) => x.key === key), re = new Float64Array(n), im = new Float64Array(n), top = b.curve.length - 1, dice = () => { const r = Math.sqrt(-2 * Math.log(1 - Math.random())), p = 2 * Math.PI * Math.random(); return [r * Math.cos(p), r * Math.sin(p)]; };
    let sum = 0;
    for (let i = 1; i < n; i++) {
      const f = (Math.min(i, n - i) * rate) / n, at = Math.max(0, Math.min(top, 3 * Math.log2(f / 50))), k = Math.min(top - 1, Math.floor(at)), a = 10 ** ((b.curve[k] + (b.curve[k + 1] - b.curve[k]) * (at - k)) / 20) * Math.min(1, f / 50) ** 2, [x, y] = dice();
      re[i] = a * x; im[i] = a * y; sum += (a * ear(f)) ** 2;
    }
    fft(re, im);
    const one = 1 / Math.sqrt(sum), hum = b.hum.map(([hz, lv]) => [(2 * Math.PI * Math.round((hz * n) / rate)) / n, 10 ** (lv / 20) * Math.SQRT2, 6.28 * Math.random(), 6.28 * Math.random()]);
    /* 真的機器會忽大忽小一點點，車聲會一陣一陣 */
    const waves = Array.from({ length: Math.max(1, Math.round(n / rate / b.sway[1])) }, (_, k) => [(2 * Math.PI * (k + 1)) / n, dice()]), left = new Float32Array(n), right = new Float32Array(n);
    for (let i = 0; i < n; i++) {
      let l = (re[i] * 0.82 + im[i] * 0.57) * one, r = (re[i] * 0.82 - im[i] * 0.57) * one, e = 0;
      for (const [w, a, p, q] of hum) { l += a * Math.cos(w * i + p); r += a * Math.cos(w * i + q); }
      for (const [w, [x, y]] of waves) e += x * Math.cos(w * i) + y * Math.sin(w * i);
      const g = 10 ** ((b.sway[0] * e) / Math.sqrt(waves.length) / 20);
      left[i] = l * g; right[i] = r * g;
    }
    return [left, right];
  };
  /* 自己錄的聽起來多大聲（dB），量中間那一段 */
  const heard = (b) => {
    const d = b.getChannelData(0), n = 2 ** Math.floor(Math.log2(Math.min(d.length, 1 << 18))), at = (d.length - n) >> 1, re = Float64Array.from(d.subarray(at, at + n)), im = new Float64Array(n);
    fft(re, im);
    let sum = 0; for (let i = 1; i < n / 2; i++) sum += (re[i] ** 2 + im[i] ** 2) * ear((i * b.sampleRate) / n) ** 2;
    return 10 * Math.log10((2 * sum) / n / n + 1e-20);
  };
  const beds = new Map();
  /* 試聽：先只有底聲，過兩秒接一句台詞，聽得出會不會蓋過講話。大小照接好的片。bed 是 SD.bedOf 給的 */
  S.place = async (bed, line) => {
    S.stop(); if (!mic) session("playback"); audio(); const me = turn; S.solo = "bed"; SD.draw();      /* 按鈕先變，再慢慢算：慢的手機要算一秒 */
    try { await ready(bed, line, me); } catch (e) { if (turn !== me) return; S.stop(); throw e; }
  };
  const ready = async (bed, line, me) => {
    if (bed.key && !beds.has(bed.key)) { await new Promise((f) => { requestAnimationFrame(() => setTimeout(f, 20)); setTimeout(f, 400); }); if (turn !== me) return; const n = 1 << 18, b = ctx.createBuffer(2, n, ctx.sampleRate); S.wave(bed.key, n, ctx.sampleRate).forEach((x, c) => b.getChannelData(c).set(x)); beds.set(bed.key, b); }
    const own = bed.id && (await S.load(bed.id)), say = line && (await S.load(line.audio).catch(() => null));
    if (turn !== me) return;
    const s = ctx.createBufferSource(), g = ctx.createGain(), all = ctx.createGain(), top = ctx.createDynamicsCompressor(), t = ctx.currentTime + 0.06, end = t + (say ? say.duration + 4 : 6);
    top.threshold.value = -3; top.ratio.value = 20; top.attack.value = 0.003; top.release.value = 0.08; all.gain.value = 2.2; all.connect(top); top.connect(ctx.destination);
    const lv = 10 ** ((bed.db - (own ? heard(own) : 0)) / 20), cut = own ? Math.min(0.25, own.duration / 10) : 0;
    s.buffer = own || beds.get(bed.key); s.loop = true; s.loopStart = cut; s.loopEnd = s.buffer.duration - cut;
    g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(lv, t + 0.05); g.gain.setValueAtTime(lv, end - 0.3); g.gain.linearRampToValueAtTime(0, end);
    s.connect(g); g.connect(all); s.start(t, cut); s.stop(end); live = [s];
    if (say) { const v = ctx.createBufferSource(); v.buffer = say; v.connect(all); v.start(t + 2); live.push(v); }
    s.onended = () => { if (turn === me) S.stop(); };
  };
  S.seek = (t) => { const was = S.playing; if (was) S.stop(); S.at = Math.max(0, t); head(); return was; };

  /* ---------- 錄音：你自己先演一遍 ----------
     tag 是「哪一頁/誰/哪一段」，keep 是錄好放哪裡。錄到一半去點別句，錄好的還是回到原本那句；一次只錄一段。 */
  S.recording = "";
  S.canRecord = () => !!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia && window.MediaRecorder);
  S.recSec = () => (mic ? (Date.now() - mic.since) / 1000 : 0);
  S.finish = async () => { const m = mic; if (!m) return; if (m.rec.state !== "inactive") m.rec.stop(); await m.done; };
  S.record = async (tag, keep) => {
    const was = S.recording;
    if (was) { await S.finish(); if (was === tag) return; }
    if (!S.canRecord()) return SD.say("這裡錄不了音（預覽頁不給用麥克風，或瀏覽器沒開放）。可以先用手機錄好再上傳。");
    S.stop(); session("play-and-record"); audio();
    let stream;
    try { stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false } }); }
    catch (e) { return SD.say("麥克風沒有開。到瀏覽器設定允許這個網站用麥克風，再按一次。"); }
    const rec = new MediaRecorder(stream), parts = [], m = { rec, since: Date.now() };
    rec.ondataavailable = (e) => e.data.size && parts.push(e.data);
    m.done = new Promise((ok, no) => {
      rec.onstop = () => { for (const t of stream.getTracks()) t.stop(); mic = null; S.recording = ""; SD.draw(); Promise.resolve(keep(new Blob(parts, { type: rec.mimeType || "audio/webm" }))).then(ok, no); };
    });
    m.done.catch(() => {});
    mic = m; S.recording = tag; rec.start(250); SD.draw();
    const beat = setInterval(() => { if (mic !== m) return clearInterval(beat); if (S.recSec() > 180) SD.guard(S.finish()); SD.draw(); }, 200);
  };
})();
