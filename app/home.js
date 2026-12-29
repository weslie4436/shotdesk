/* 跟家裡主機同步。規則：
   片子、選角只有人改，送回家要對版本，對不上就問你要留哪一份，不會默默蓋掉。
   take 和工作單由主機產生，這裡只拿來看；你的判定和交代的事先排隊，連上再送。 */
(() => {
  const SD = window.SD, A = SD.app, h = SD.h, KEY = "shotdesk.key", ADDR = "shotdesk.home";
  const mem = {}, ls = { get: (k) => { try { return localStorage.getItem(k) || ""; } catch (e) { return mem[k] || ""; } }, set: (k, v) => { mem[k] = v; try { localStorage.setItem(k, v); } catch (e) { /* 無痕模式 */ } } };
  const H = (SD.home = { seq: {}, busy: false });
  const local = () => ["127.0.0.1", "localhost"].includes(location.hostname);
  H.base = () => (ls.get(ADDR) || window.VAULT_ORIGIN || (local() ? location.origin : "")).replace(/\/+$/, "");
  H.key = () => ls.get(KEY);
  H.on = () => A.home.state === "on";
  H.media = (id) => `${H.base()}/media/${encodeURIComponent(id)}?k=${encodeURIComponent(H.key())}`;
  const call = async (method, path, body, more = {}) => {
    const stop = new AbortController(), t = setTimeout(() => stop.abort(), more.wait || 12000), raw = body instanceof Blob;
    try {
      const r = await fetch(H.base() + path, { method, signal: stop.signal, headers: { "X-Key": H.key(), ...(body && !raw ? { "Content-Type": "application/json" } : {}) }, body: raw ? body : body ? JSON.stringify(body) : undefined });
      const j = await r.json().catch(() => null);
      if (r.status === 409) return { clash: true, ...j };
      if (!r.ok || !j) throw Object.assign(new Error((j && j.say) || (r.status === 401 ? "鑰匙不對" : "主機回應有問題")), { status: r.status });
      return j;
    } finally { clearTimeout(t); }
  };
  H.call = call;
  const set = (state, say = "") => { if (A.home.state !== state || A.home.say !== say) { A.home = { ...A.home, state, say }; SD.draw(); } };

  /* ---------- 送回家 ---------- */
  let pushing = null, again = false;
  H.push = () => { if (!H.on()) return; if (pushing) { again = true; return; } pushing = send().catch((e) => { if (e.status === 401) set("key", "鑰匙不對"); }).finally(() => { pushing = null; if (again) { again = false; H.push(); } SD.draw(); }); };
  const keepBackup = (id, doc) => SD.box.put("kv", `backup/${id}/${Date.now()}`, { id, at: Date.now(), doc });
  const send = async () => {
    for (const d of await SD.box.all("doc")) {
      if (!d.dirty || d.id === "F000" || d.id === "library-demo") continue;
      const r = await call("PUT", "/api/doc/" + d.id, { base: d.rev, doc: d.doc });
      const now = await SD.box.get("doc", d.id);
      if (r.clash) { await clash(d.id, now, r); return; }
      await SD.box.put("doc", d.id, { ...now, rev: r.rev, dirty: now.updated !== d.updated });
    }
    for (const op of [...A.out]) { await call("POST", "/api/op", op); A.out = A.out.filter((x) => x !== op); await SD.box.del("out", op.key); }
    for (const m of await SD.box.all("media")) if (!m.sent && !m.demo && !m.id.startsWith("F000_")) await up(m);
  };
  const up = async (m) => {
    const b = await SD.box.get("blob", m.id);
    if (!b) return;
    const { id, ...meta } = m;
    await call("PUT", `/api/media/${encodeURIComponent(id)}?meta=${encodeURIComponent(JSON.stringify(meta))}`, b, { wait: 120000 });
    m.sent = true; if (A.media.has(id)) A.media.get(id).sent = true;
    await SD.box.put("media", id, m);
  };
  H.upload = () => H.push();
  const clash = (id, mine, home) => new Promise((ok) => {
    const name = id === "library" ? "選角資料" : `「${mine.doc.title || id}」`, when = (t) => new Date(t).toLocaleString("zh-TW", { month: "numeric", day: "numeric", hour: "2-digit", minute: "2-digit" });
    const use = async (which) => {
      const lose = which === "home" ? mine.doc : home.doc;
      await keepBackup(id, lose);
      if (which === "home") await SD.box.put("doc", id, { id, rev: home.rev, dirty: false, updated: Date.now(), doc: home.doc });
      else await SD.box.put("doc", id, { ...mine, rev: home.rev, dirty: true });
      SD.shut(); await SD.open(A.film.id); SD.say("留下來了。另一份也收著，要找回來跟我說"); ok(); H.push();
    };
    SD.ask(() => [h("h2", null, name + "有兩個版本"), h("p", null, `你在別台裝置也改過，家裡那份是 ${when(home.updated)} 存的，這台是 ${when(mine.updated)}。`), h("p", { class: "dim" }, "選一份繼續用，另一份會先收起來，不會丟掉。"), h("div", { class: "acts" }, SD.btn("用家裡那份", () => use("home")), SD.btn("用這台的", () => use("mine"), { pri: true }))]);
  });

  /* ---------- 拿回來 ---------- */
  H.pull = async () => {
    if (!H.base() || !H.key() || H.busy) return;
    H.busy = true;
    try {
      const fid = A.film.id, r = await call("GET", `/api/sync?film=${A.film.demo ? "" : fid}&since=${H.seq[fid] || 0}`);
      A.home.run = r.run || null; A.home.info = r.info || null; if (r.night) A.night = { ...A.night, ...r.night };
      let turned = false;
      for (const d of r.docs || []) {
        const was = await SD.box.get("doc", d.id);
        if (was && (was.dirty || was.rev >= d.rev)) continue;
        await SD.box.put("doc", d.id, { id: d.id, rev: d.rev, dirty: false, updated: d.updated, doc: d.doc });
        if (d.id === fid && !A.film.demo) { A.film = SD.copy(d.doc); turned = true; }
        if (d.id === "library" && !A.film.demo) { A.lib = SD.copy(d.doc); turned = true; }
      }
      const later = new Set(A.out.map((o) => o.take || o.job).filter(Boolean));
      for (const t of r.takes || []) { if (later.has(t.id)) continue; const i = A.takes.findIndex((x) => x.id === t.id); if (i < 0) A.takes.push(t); else A.takes[i] = t; await SD.box.put("take", t.id, t); A.takeRev++; }
      for (const m of r.media || []) if (!A.media.has(m.id)) { const x = { ...m, sent: true }; A.media.set(m.id, x); await SD.box.put("media", m.id, x); }
      if (r.jobs && !A.film.demo) { const mine = A.jobs.filter((j) => A.out.some((o) => o.op === "job" && o.job.id === j.id)); A.jobs = [...r.jobs, ...mine.filter((j) => !r.jobs.some((x) => x.id === j.id))]; A.jobRev++; }
      if (!A.film.demo) H.seq[fid] = r.seq;
      if (turned) { A.rev++; SD.go({}); }
      const first = !H.on(); set("on"); if (first) H.push(); SD.draw();
    } catch (e) { set(e.status === 401 ? "key" : "off", e.status === 401 ? "鑰匙不對" : "電腦關著，或網路不通"); } finally { H.busy = false; }
  };
  H.night = () => { if (H.on()) call("PUT", "/api/night", A.night).catch(() => {}); };
  H.now = () => SD.guard(call("POST", "/api/now", {}).then(() => { SD.say("開始跑了"); H.pull(); }));
  H.dropFilm = (id) => { if (H.on()) call("DELETE", "/api/doc/" + id).catch(() => {}); };
  const loop = () => { if (document.visibilityState === "visible") H.pull(); setTimeout(loop, H.on() ? 4000 : 20000); };
  H.start = () => {
    const q = new URLSearchParams(location.search).get("k") || (/(?:^#|&)k=([^&]+)/.exec(location.hash) || [])[1];
    if (q && /^[A-Za-z0-9_-]{8,128}$/.test(q)) ls.set(KEY, q);
    A.home.state = H.base() ? "off" : "none"; loop();
  };

  /* ---------- 右上角那顆和它的說明 ---------- */
  H.label = () => { const n = A.out.length; if (A.film.demo) return SD.preview ? "預覽" : "示範片"; if (A.home.state === "on") return n ? `送 ${n} 件回家中` : "已連上"; if (A.home.state === "none") return "只存在這台"; return A.home.state === "key" ? "鑰匙不對" : n ? `斷線，${n} 件等著送` : "電腦沒開"; };
  H.dialog = () => {
    let addr = ls.get(ADDR) || window.VAULT_ORIGIN || "", key = H.key();
    if (SD.preview) return SD.ask(() => [h("h2", null, "這是預覽頁"), h("p", null, "六個板都能點、能改、能播，資料是示範用的。預覽頁連不到你家的電腦，也不能錄音、下載；放到正式網址之後才會開。"), h("p", { class: "dim" }, A.keep ? "你在這裡改的東西只留在這個瀏覽器，不會送出去。" : "你在這裡改的東西關掉就會恢復原狀，不會送出去。"), h("div", { class: "acts" }, SD.btn("知道了", SD.shut, { pri: true }))]);
    SD.ask(() => [h("h2", null, "家裡的電腦"), h("p", null, { on: "已經連上。改的東西會自動存回家，晚上由它來跑。", off: "現在連不到。沒關係，改的東西先存在這台裝置，連上之後自動送回去。", key: "連得到，但鑰匙不對。重貼一次鑰匙。", none: "還沒設定。現在寫的劇本、選的圖都先存在這台裝置的瀏覽器裡，電腦裝好後再接上。" }[A.home.state]),
      !A.keep && h("p", { class: "warn" }, "這個瀏覽器不給存資料（無痕模式或預覽頁），關掉就沒了。要留下來請先匯出。"),
      SD.field("主機網址", h("input", { type: "text", value: addr, placeholder: "https://…", oninput: (e) => { addr = e.target.value.trim(); } })), SD.field("鑰匙", h("input", { type: "text", value: key, placeholder: "安裝完電腦上會顯示一串", oninput: (e) => { key = e.target.value.trim(); } }), "只記在這台裝置，不會上傳。"),
      A.home.info && h("p", { class: "dim sm" }, A.home.info), h("div", { class: "acts" }, SD.btn("關掉", SD.shut), SD.btn("連線", async () => { ls.set(ADDR, addr); ls.set(KEY, key); await H.pull(); SD.say(H.on() ? "連上了" : A.home.say || "連不上"); if (H.on()) SD.shut(); }, { pri: true }))]);
  };
})();
