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
  let live = [], tick = 0, t0 = 0, from = 0, till = 0;
  /* 播放頭和秒數每一格都要動，直接改那兩個地方，不用整個畫面重算 */
  const head = () => { for (const el of document.querySelectorAll("[data-head]")) el.style.setProperty("--t", S.at); for (const el of document.querySelectorAll("[data-now]")) { const x = SD.tc(S.at); if (el.textContent !== x) el.textContent = x; } };
  S.head = head;
  S.stop = () => { for (const s of live) { try { s.stop(); } catch (e) { /* 已經停了 */ } } live = []; cancelAnimationFrame(tick); if (S.playing) { S.playing = false; SD.draw(); } };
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
    S.stop(); if (!mic) session("playback"); audio();
    const list = scene.lines.filter((l) => l.audio && l.at + l.dur > a && l.at < b);
    const got = await Promise.all(list.map((l) => S.load(l.audio).then((buf) => ({ l, buf })).catch(() => null)));
    t0 = ctx.currentTime + 0.06; from = a; till = b; S.playing = true; S.scene = scene.id;
    for (const x of got) {
      if (!x) continue;
      const s = ctx.createBufferSource(), skip = Math.max(0, a - x.l.at), when = t0 + Math.max(0, x.l.at - a);
      s.buffer = x.buf; s.connect(chain(x.l.face)); s.start(when, skip, Math.max(0.01, Math.min(x.buf.duration - skip, b - Math.max(a, x.l.at)))); live.push(s);
    }
    tick = requestAnimationFrame(move); SD.draw();
  };
  S.one = async (line) => {
    S.stop(); if (!mic) session("playback"); audio();
    const b = await S.load(line.audio), s = ctx.createBufferSource();
    s.buffer = b; s.connect(chain(line.face)); s.start(); live = [s]; S.solo = line.id; SD.draw();
    s.onended = () => { if (S.solo === line.id) { S.solo = ""; SD.draw(); } };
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
