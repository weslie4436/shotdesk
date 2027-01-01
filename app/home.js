/* 跟家裡主機同步。規則：
   片子、選角只有人改，送回家要對版本，對不上就問你要留哪一份，不會默默蓋掉。
   take 和工作單由主機產生，這裡只拿來看；你的判定和交代的事先排隊，連上再送。 */
(() => {
  const SD = window.SD, A = SD.app, h = SD.h, KEY = "shotdesk.key", ADDR = "shotdesk.home";
  const mem = {}, ls = { get: (k) => { try { return localStorage.getItem(k) || ""; } catch (e) { return mem[k] || ""; } }, set: (k, v) => { mem[k] = v; try { localStorage.setItem(k, v); } catch (e) { /* 無痕模式 */ } } };
  const H = (SD.home = { seq: {}, busy: false });
  const local = () => ["127.0.0.1", "localhost"].includes(location.hostname), clean = (x) => String(x || "").replace(/\/+$/, "");
  /* 可能的網址：就在這台電腦上開的、自己填的、主機寫進 config.js 的。一個不通就換下一個 */
  let turn = 0;
  const places = () => [...new Set([local() ? location.origin : "", clean(ls.get(ADDR)), clean(window.VAULT_ORIGIN)].filter(Boolean))];
  H.base = () => { const l = places(); return l[turn % Math.max(1, l.length)] || ""; };
  /* 通道每次重開網址都會換，主機會把新的寫進 config.js。連不到就回頭看一下 */
  const fresh = async () => {
    if (SD.preview) return false;
    try {
      const m = /^\s*window\.VAULT_ORIGIN\s*=\s*"(https?:\/\/[^"]+)"/m.exec(await (await fetch("config.js?t=" + Date.now(), { cache: "no-store" })).text());
      if (m && clean(m[1]) !== clean(window.VAULT_ORIGIN)) { window.VAULT_ORIGIN = m[1]; turn = Math.max(0, places().indexOf(clean(m[1]))); return true; }
    } catch (e) { /* 沒網路，等下一輪 */ }
    return false;
  };
  H.key = () => ls.get(KEY);
  H.on = () => A.home.state === "on";
  /* 聲音挪過的片、重新匯入的角色圖，檔案內容換過了，網址要跟著變，不然瀏覽器會拿舊的來用 */
  H.media = (id) => { const t = /_T\d+$/.test(id) && A.takes.find((x) => x.id === id), v = t ? [t.made, t.shift].filter(Boolean).join("-") : (A.media.get(id) || {}).made; return `${H.base()}/media/${encodeURIComponent(id)}?k=${encodeURIComponent(H.key())}${v ? "&v=" + v : ""}`; };
  const call = async (method, path, body, more = {}) => {
    const stop = new AbortController(), t = setTimeout(() => stop.abort(), more.wait || 12000), raw = body instanceof Blob;
    try {
      const r = await fetch(H.base() + path, { method, signal: stop.signal, headers: { "X-Key": H.key(), ...(more.era ? { "X-Era": more.era } : {}), ...(body && !raw ? { "Content-Type": "application/json" } : {}) }, body: raw ? body : body ? JSON.stringify(body) : undefined });
      const j = await r.json().catch(() => null);
      if (r.status === 409 && !(j && j.moved)) return { clash: true, ...j };
      if (!r.ok || !j) throw Object.assign(new Error((j && j.say) || ({ 401: "鑰匙不對", 413: "檔案太大，通道一次最多送 100MB" }[r.status] || "主機回應有問題")), { status: r.status, moved: !!(j && j.moved) });
      return j;
    } finally { clearTimeout(t); }
  };
  H.call = call;
  const set = (state, say = "") => { if (A.home.state !== state || A.home.say !== say) { A.home = { ...A.home, state, say }; SD.draw(); } };

  /* ---------- 送回家 ---------- */
  let pushing = null, again = false, late = false;          /* late：上次沒送成功（網路斷了一下），下次連得到就補送 */
  /* era 是這台的版本號、片號照家裡哪一份資料算的，每次送都一起講。家裡換過了就不收，先回頭對一次（moved）再送 */
  let era = "";
  H.push = () => { if (!H.on()) return; if (pushing) { again = true; return; } pushing = send().catch((e) => { late = true; if (e.status === 401) set("key", "鑰匙不對"); if (e.moved) setTimeout(H.pull, 0); }).finally(() => { pushing = null; if (again) { again = false; H.push(); } SD.draw(); }); };
  /* 兩個版本只能留一個，另一個收起來。在「片子」那個視窗找得到，可以跟現在這份對調 */
  const keepBackup = (id, doc) => { const at = Date.now(); return SD.box.put("kv", `backup/${id}/${at}`, { id, at, doc }); };
  H.kept = async () => (await SD.box.all("kv")).filter((x) => x && x.doc && x.at).sort((a, b) => b.at - a.at);
  H.swap = async (k) => {
    await SD.flush(); const now = await SD.box.get("doc", k.id);
    if (now) await keepBackup(k.id, now.doc);
    await SD.box.put("doc", k.id, { id: k.id, rev: now ? now.rev : 0, dirty: true, updated: Date.now(), doc: k.doc }); await SD.box.del("kv", `backup/${k.id}/${k.at}`);
    await SD.open(k.id === "library" ? A.film.id : k.id); H.push();
  };
  /* 你正開著別的視窗就先等你弄完，不要從你手上搶走 */
  const nap = (ms) => new Promise((ok) => setTimeout(ok, ms)), quiet = async () => { while (A.dialog) await nap(300); };
  /* 換編號的那一兩秒先不給改，不然你打的字會存到舊號碼上 */
  const hold = async (text, f) => { await quiet(); SD.ask(() => [h("h2", null, text), h("p", { class: "dim" }, "幾秒就好。")], true); try { await nap(80); await SD.flush(); return await f(); } finally { SD.shut(); } };
  const BACK = -1;                                           /* 家裡退回舊的那份了：這個號碼對不上任何一版，送過去一定會問 */
  const tried = {};                                          /* 每份資料送出去過、還沒聽到回音的內容 */
  const send = async () => {
    era = await SD.box.get("kv", "era");                   /* 要比版本號先讀 */
    const due = new Set(A.out.map((x) => x.key));           /* 送到一半又按了什麼，跟著下一趟走：那時候劇本、場景的新版本還沒送，先送工作單，家裡會照舊的做 */
    await SD.flush();                                       /* 劇本先到，才輪到「唸這句」「拍這個」，不然家裡找不到是哪一句 */
    for (const op of A.out.filter((x) => x.op === "dropfilm")) await deliver(op);      /* 只有刪片要最先講，不然會跟後面新開的片搞混 */
    for (const d of (await SD.box.all("doc")).sort((a, b) => (b.id === "library") - (a.id === "library"))) {      /* 選角先送：人的編號可能要換，片子裡寫的是編號 */
      if (!d.dirty || d.id === "F000" || d.id === "library-demo" || SD.leaving(d.id)) continue;
      const text = JSON.stringify(d.doc);
      tried[d.id] = [...(tried[d.id] || []), text].slice(-5);
      const r = await call("PUT", "/api/doc/" + d.id, { base: d.rev, doc: d.doc }, { era }), theirs = r.clash && JSON.stringify(r.doc), twin = r.clash && SD.other(d.doc, r.doc), same = r.clash && !twin && !!r.doc.born;
      /* 對不上號碼、內容卻是我自己送的（或這支是我開的、只存過一次）：上次其實存到了，只是回音在路上斷掉。不用拿這個煩你 */
      const mine = r.clash && (tried[d.id].includes(theirs) || (same && !d.rev && r.rev === 1));
      if (r.clash && !mine) {
        await quiet();                                       /* 這頁開著別的視窗就先不要佔著位子，讓另一頁先做 */
        await turnOf(async () => {
          const now = await SD.box.get("doc", d.id);
          if (!now || now.rev !== d.rev) return;            /* 等的時候另一頁已經弄好了 */
          if (twin || (!now.rev && !same)) await hold("跟家裡的資料合在一起", () => join(d.id, r)); else await clash(d.id, r);
        });
        again = true; return;
      }
      if (r.clash && theirs !== text) again = true;
      await SD.alone(() => {
        SD.base(d.id, r.rev);                              /* 手上的號碼要先換。存進去的那一瞬間你又改了一筆的話，那筆會帶著舊號碼，變成自己跟自己打架 */
        return SD.box.change("doc", d.id, (x) => x && { ...x, rev: r.rev, dirty: x.updated !== d.updated || (r.clash && theirs !== text) });
      });
      delete tried[d.id];
    }
    if (A.nightNew) { const keys = A.nightNew, n = changed(); await call("PUT", "/api/night", n, { era }); if (A.nightNew === keys && JSON.stringify(changed()) === JSON.stringify(n)) { A.nightNew = false; await SD.box.del("kv", "nightNew"); } }
    for (const op of A.out.filter((x) => x.op !== "dropfilm" && due.has(x.key))) await deliver(op);
    for (const m of await SD.box.all("media")) if (!m.sent && !m.refused && !m.demo && !m.id.startsWith("F000_")) { try { await up(m); } catch (e) { if (!no(e)) throw e; SD.say(`「${m.name || m.id}」家裡不收：${e.message}`); await mark(m, "refused", e.message); } }
  };
  /* 主機明白說不收的（資料不對），就拿掉並且講出來，不要卡住後面的。片子的檔正在用、暫時拿不掉，就先放著，半分鐘後再試 */
  H.pause = 30000;
  const wait = new Map(), deliver = async (op) => {
    const film = op.op === "dropfilm";
    if ((wait.get(op.key) || 0) > Date.now()) { late = true; return; }
    try { const g = op.job && op.job.layout && await SD.box.get("media", op.job.layout); if (g && !g.sent) await up(g); await call("POST", "/api/op", op, { era }); }
    catch (e) {
      if (film && e.status === 503) { if (!wait.has(op.key)) SD.say("還沒拿掉：" + e.message); wait.set(op.key, Date.now() + H.pause); late = true; return; }
      if (!no(e)) throw e; SD.say((film ? "沒有拿掉：" : "有一件事主機不收：") + e.message);
    }
    A.out = A.out.filter((x) => x.key !== op.key); await SD.box.del("out", op.key); told.set(op.take ? op.op + op.take : op.film || (op.job && op.job.id) || op.job, { at: Date.now(), op });
    if (film) H.seq = {};                                   /* 同一個號碼在家裡可能是別支片，等著刪的時候都跳過沒收，現在補收 */
  };
  const told = new Map();                                    /* 剛送出去的判定、備註、工作、拿掉的片子：什麼時候送到的、內容是什麼 */
  const no = (e) => [400, 404, 413].includes(e.status);
  /* 家裡已經有同一個編號，可是不是同一支（各自在沒連線的時候開的，或救回備份之後號碼重新發過）：兩支都留著，這台的換號碼，不用問 */
  const join = async (id, home) => {
    const shown = A.film.id, d = await SD.box.get("doc", id);
    if (id === "library") { const m = await SD.mergeLib(home.doc); await SD.box.put("doc", id, { id, rev: home.rev, dirty: true, updated: Date.now(), doc: m.doc }); if (!A.film.demo) { await SD.open(shown); SD.askUnlike(m.differ, "這台的", "家裡的"); } SD.say("這台加的角色，跟家裡的合在一起了"); return; }
    if (d.rev) await SD.keepFilm(id);      /* 存回家過的：拍好的影片不在家裡了，清單先清掉，不要帶去新號碼 */
    const to = await SD.moveFilm(id);
    await SD.box.put("doc", id, { id, rev: home.rev, dirty: false, updated: home.updated, doc: home.doc }); await SD.listFilms();
    if (shown === id) await SD.open(to);
    SD.say(`家裡已經有一支 ${id}，這台的「${d.doc.title}」改成 ${to}，兩支都留著`);
  };
  const mark = async (m, k, v) => { m[k] = v; if (A.media.has(m.id)) A.media.get(m.id)[k] = v; await SD.box.put("media", m.id, m); };
  const up = async (m) => {
    const b = await SD.box.get("blob", m.id);
    if (!b) return;
    const { id, ...meta } = m;
    await call("PUT", `/api/media/${encodeURIComponent(id)}?meta=${encodeURIComponent(JSON.stringify(meta))}`, b, { wait: 120000, era });
    await mark(m, "sent", true);
  };
  H.upload = () => H.push();
  H.when = (t) => new Date(t).toLocaleString("zh-TW", { month: "numeric", day: "numeric", hour: "2-digit", minute: "2-digit" });
  H.nameOf = (id, doc) => (id === "library" ? "選角資料" : `「${doc.title || "還沒取名"}」`);
  /* 同一台開兩個分頁，兩頁會同時發現對不上。一頁弄完才輪下一頁，不然會搬兩次，或同一題問兩遍、兩邊答得不一樣 */
  const turnOf = async (f) => {
    if (!navigator.locks) return f();
    const t = setTimeout(() => SD.say("另一個分頁在問你要留哪一份，先到那一頁回答"), 3000);
    return navigator.locks.request("shotdesk", () => { clearTimeout(t); return f(); });
  };
  const clash = async (id, home) => {
    await quiet();
    const mine = await SD.box.get("doc", id), name = H.nameOf(id, mine.doc), when = H.when;
    let busy = false;                                         /* 按了一次還在換，又按到另一顆，不算 */
    const use = (which, ok) => { if (!busy) { busy = true; SD.guard(pick(which, ok)).finally(() => { busy = false; }); } };
    const pick = async (which, ok) => {
      await SD.flush(); const cur = await SD.box.get("doc", id);
      /* 你還在想的時候，家裡的資料整個換過一份（救回備份）：剛才那個號碼不算數了，選好的這份重送一次 */
      const old = home.era !== await SD.box.get("kv", "era"), rev = old ? BACK : home.rev;
      await keepBackup(id, which === "home" ? cur.doc : home.doc);
      if (which === "home") await SD.box.put("doc", id, { id, rev, dirty: old, updated: Date.now(), doc: home.doc });
      else await SD.box.put("doc", id, { ...cur, rev, dirty: true });
      H.seq = {};                                           /* 你在想的時候家裡可能又存了新的，重新問一次 */
      await SD.open(A.film.id); SD.shut();                    /* 先換好內容才關視窗，不然會看到一瞬間舊的那份，還改得到 */
      SD.say("留下來了。另一份也收著，在「片子」那個視窗找得到"); ok();
    };
    await new Promise((ok) => SD.ask(() => [h("h2", null, name + "有兩個版本"), h("p", null, `${mine.rev === BACK ? "家裡的資料換過一份（救回備份或換硬碟）" : "你在別台裝置也改過"}，家裡那份是 ${when(home.updated)} 存的，這台是 ${when(mine.updated)}。`), h("p", { class: "dim" }, "選一份繼續用，另一份會先收起來，不會丟掉。"), h("div", { class: "acts" }, SD.btn("用家裡那份", () => use("home", ok)), SD.btn("用這台的", () => use("mine", ok), { pri: true }))], true));
  };

  /* ---------- 拿回來 ---------- */
  /* 家裡的資料庫換過了（從備份救回來、換了硬碟），版本號全部重來。光比號碼會兩邊各有各的、誰都不會發現，所以一份一份對內容：
     一樣的跟家裡的號碼，不一樣的問你留哪份，家裡沒有的重送一次。
     重送的也用 BACK，不能用 0：0 是「從來沒存回家過」，撞到別台剛送的那份會直接併掉，不會問你。
     備份之後你判的、寫的，家裡沒有了，這台還記得：是同一支影片（拍的時間一樣）、而且比家裡的新，就補送一次。
     記得的另外抄一份，一直留著：救錯天再救一次的時候，家裡第二次才又有那支影片，這台的清單早就跟著第一次換掉了。
     備註要連「看過哪幾台寫的」一起記。說成看過家裡現在那句的話，別台剛補回去的那句會被這台的蓋掉 */
  const knows = (a, b) => Object.entries(b || {}).every(([k, v]) => ((a || {})[k] || 0) >= v);        /* a 看過 b 了 */
  const recall = async () => {
    const all = (await SD.box.get("kv", "said")) || {};
    for (const t of await SD.box.all("take")) if (t.film !== "F000" && (t.judged || t.seen)) {
      const x = (all[t.id + "@" + t.made] = all[t.id + "@" + t.made] || { id: t.id, film: t.film, made: t.made, notes: [] });
      if ((t.judged || 0) > (x.judged || 0)) Object.assign(x, { judged: t.judged, verdict: t.verdict || null, why: t.why || [] });
      if (t.seen && !x.notes.some((n) => knows(n.seen, t.seen))) x.notes = [...x.notes.filter((n) => !knows(t.seen, n.seen)), { note: t.note || "", seen: t.seen }];
    }
    await SD.box.put("kv", "said", all);
    return Object.values(all);
  };
  let seen = "";                                             /* 這一頁上次問到的是哪一份。別的分頁可能已經對過了，這頁手上的也要重拿 */
  const moved = async (era) => {
    if (!era) return false;
    const was = await SD.box.get("kv", "era"), stale = seen && seen !== era;
    seen = era;
    if (was === era) { if (stale) { H.seq = {}; await SD.open(A.film.id); } return stale; }
    if (was) {
      await SD.flush();
      /* 要問家裡的先全部問完，再動這台的東西：問到一半斷線就整個重來，不會少掉什麼 */
      const all = await call("GET", "/api/sync?film=&since=0"), home = new Map(all.docs.map((d) => [d.id, d])), again = [], real = (m) => m.sent && !m.demo && !m.id.startsWith("F000_");
      const mine = await recall();
      for (const f of new Set(mine.map((t) => t.film))) for (const x of (await call("GET", `/api/sync?film=${f}&since=0`)).takes) {
        const t = mine.find((y) => y.id === x.id && y.made === x.made), op = t && { take: t.id, made: t.made };
        if (t && (t.judged || 0) > (x.judged || 0)) again.push({ ...op, op: "judge", verdict: t.verdict || null, why: t.why || [], at: t.judged });
        for (const n of t ? t.notes : []) if (!knows(x.seen, n.seen)) again.push({ ...op, op: "note", ...n, was: "", at: Math.max(...Object.values(n.seen)) });
      }
      const sent = (await SD.box.all("media")).filter(real), lack = new Set((await call("POST", "/api/lack", { ids: sent.map((m) => m.id) })).lack);
      for (const d of await SD.box.all("doc")) {
        const x = home.get(d.id), g = (all.gone || {})[d.id], same = x && JSON.stringify(x.doc) === JSON.stringify(d.doc);
        if (!d.rev || d.id === "F000" || d.id === "library-demo" || (!x && g && g.rev >= d.rev && !SD.other(d.doc, g))) continue;
        const rev = same ? x.rev : BACK;
        await SD.alone(() => { SD.base(d.id, rev); return SD.box.change("doc", d.id, (o) => o && { ...o, rev, dirty: !same || o.updated !== d.updated }); });
      }
      for (const op of again.sort((a, b) => a.at - b.at)) await SD.queue(op);
      const own = (x) => A.out.some((o) => o.job && o.job.id === x.id);         /* 還沒送出去的工作單留著。take 一律照家裡的：判定還排著隊，會自己再送 */
      for (const s of ["take", "job"]) for (const x of await SD.box.all(s)) if (x.film !== "F000" && !own(x)) await SD.box.del(s, x.id);
      for (const m of sent) if (lack.has(m.id)) { if (await SD.box.get("blob", m.id)) await SD.box.put("media", m.id, { ...m, sent: false }); else await SD.box.del("media", m.id); }
    }
    await SD.box.put("kv", "era", era); H.seq = {};
    if (was) { await SD.open(A.film.id); late = true; SD.say("家裡的資料換過一份，正在跟這台重新對一次"); }
    return !!was;
  };
  let miss = 0;
  const take = async (r, film, began, full) => {
    const here = () => !A.film.demo && A.film.id === film, fresher = (id) => (told.get(id) || { at: 0 }).at >= began, dead = (id) => SD.leaving(id) || fresher(id);      /* fresher：這次問的時候還沒送到，家裡的回答是舊的。dead：你剛拿掉的片子 */
    let turned = false, listed = false, twice = false;
    /* 你判的、寫的：還排著隊、或剛送到的，照你的。剛送到的那種，這份回答可能是之前的也可能是之後的，分不出來，下次再拿一遍 */
    const said = (k, t) => { const mine = (o) => o.op === k && o.take === t.id && (!o.made || o.made === t.made), q = A.out.filter(mine).pop(), x = fresher(k + t.id) && told.get(k + t.id).op; if (q || !x || !mine(x)) return q; twice = true; return x; };
    await SD.flush();                                       /* 你正在打的字先記下來，才不會被家裡的版本蓋過去 */
    await SD.usedFilm(...[...(r.docs || []).map((d) => d.id), ...Object.keys(r.gone || {})].filter((id) => id !== "library"));       /* 別台用過、刪掉的號碼也不能再發 */
    /* 同一個號碼、不是同一支片：這台那支早就在別台拿掉了，一起拿掉。還有沒送的改動就留著，號碼交給「送回家」那邊換，換好之前先不收這支 */
    const twin = new Set();
    for (const d of r.docs || []) {
      const cur = await SD.box.get("doc", d.id);
      if (!cur || !SD.other(cur.doc, d.doc)) continue;
      if (cur.dirty || await SD.dropFilm(d.id, true)) { twin.add(d.id); late = twice = true; } else { listed = true; SD.say(`${H.nameOf(d.id, cur.doc)}在別台裝置拿掉了`); }
    }
    for (const d of (r.docs || []).filter((x) => !twin.has(x.id))) await SD.alone(async () => {
      if (SD.pending(d.id) || dead(d.id)) return;
      const n = SD.touched(d.id), shown = !A.film.demo && (d.id === A.film.id || d.id === "library");
      /* 寫進去和換掉手上這份要在同一刻。分兩步的話，中間你改的那一筆會不見。你剛好改了就不換，送回家的時候會問你要留哪一份 */
      const got = await SD.box.change("doc", d.id, (x) => {
        if ((x && (x.dirty || x.rev >= d.rev)) || SD.touched(d.id) !== n) return null;
        if (shown) { SD.adopt(d); turned = true; }
        return { id: d.id, rev: d.rev, dirty: false, updated: d.updated, doc: d.doc };
      });
      if (got && d.id !== "library") listed = true;
    });
    for (const [id, g] of Object.entries(r.gone || {})) {
      await SD.flush();
      const was = await SD.box.get("doc", id);
      if (!was || !was.rev || was.rev > g.rev || SD.other(was.doc, g)) continue;
      const kept = await (was.dirty ? SD.keepFilm(id) : SD.dropFilm(id, true));
      SD.say(kept ? `${H.nameOf(id, was.doc)}在別台裝置拿掉了，但這台還有沒存回家的改動，所以留著` : `${H.nameOf(id, was.doc)}在別台裝置拿掉了`);
    }
    if (listed) await SD.listFilms();
    await SD.alone(async () => {
      if (twin.has(film)) return;
      for (const t of dead(film) ? [] : r.takes || []) {
        const i = here() ? A.takes.findIndex((x) => x.id === t.id) : -1, my = A.takes[i], v = said("judge", t), n = SD.noting(t.id) && my ? my : said("note", t);
        const x = { ...t, ...(v ? { verdict: v.verdict, why: v.verdict === "fail" ? v.why : [], judged: v.at } : {}), ...(n ? { note: n.note, seen: n.seen } : {}) };
        if (here()) { if (i < 0) A.takes.push(x); else A.takes[i] = x; A.takeRev++; }
        await SD.box.put("take", x.id, x);
      }
      /* 從頭問的這一次，家裡說的就是全部。這台多出來的是早就不在的 */
      if (full && film && !dead(film)) {
        const ids = new Set((r.takes || []).map((t) => t.id)), n = A.takes.length;
        for (const t of await SD.box.all("take")) if (t.film === film && !ids.has(t.id)) await SD.box.del("take", t.id);
        if (here()) { A.takes = A.takes.filter((t) => ids.has(t.id)); if (A.takes.length !== n) A.takeRev++; }
      }
      for (const m of (r.media || []).filter((x) => !dead(x.id.slice(0, 4)))) {
        const was = A.media.get(m.id), x = { ...m, sent: true };
        if (!was) { A.media.set(m.id, x); await SD.box.put("media", m.id, x); } else if (was.sent && was.made !== m.made) await SD.renew(x);
      }
      if (film && here()) {
        const was = A.jobs, off = (id) => A.out.some((o) => o.op === "drop" && o.job === id) || (fresher(id) && !was.some((j) => j.id === id));
        const own = was.filter((j) => fresher(j.id) || A.out.some((o) => o.op === "job" && o.job.id === j.id));
        A.jobs = [...r.jobs.filter((j) => !off(j.id)), ...own.filter((j) => !r.jobs.some((x) => x.id === j.id))];
        if (JSON.stringify(was) !== JSON.stringify(A.jobs)) { A.jobRev++; for (const j of was) if (!A.jobs.some((x) => x.id === j.id)) await SD.box.del("job", j.id); for (const j of A.jobs) await SD.box.put("job", j.id, j); }
      }
    });
    if (turned) SD.go({});
    return twice;
  };
  H.pull = async () => {
    if (!H.base()) await fresh();
    if (!H.base() || !H.key()) return set("none");           /* 沒有鑰匙，等再久也連不上，不能說成「電腦沒開」 */
    if (H.busy) return;
    H.busy = true;
    let retry = false;
    try {
      /* 這支片還沒存回家過就先不問它的 take，家裡同編號的可能是別支片 */
      const d = A.film.demo ? null : await SD.box.get("doc", A.film.id), film = d && d.rev ? d.id : "", from = film || "-", began = Date.now(), asked = H.seq;
      const since = H.seq[from] || 0, r = await call("GET", `/api/sync?film=${film}&since=${since}`);
      if (await moved(r.era)) { retry = true; return; }
      const twice = await take(r, film, began, !since);
      Object.assign(A.home, { run: r.run || null, info: (r.run && r.info) || r.hint || r.info || "", hint: r.hint || "", gate: r.gate || "", fast: r.fast || [], site: r.site || "", pace: r.pace || 0, still: r.still || 0, rough: r.rough || 0, device: r.device || "", saved: r.saved || null, at: Date.now() }); if (r.night) A.night = { ...A.night, ...r.night, ...changed() };
      if (!twice && asked === H.seq) H.seq[from] = r.seq;       /* 中途有人把 seq 清掉，就是要重新問一遍，不要又記回去 */
      const first = !H.on(); miss = 0; set("on"); if (first || late) { late = false; H.push(); } SD.draw(); mend(first);
    } catch (e) {
      if (e.status === 401) set("key", "鑰匙不對");
      else {
        retry = await fresh();
        if (!retry && ++miss < places().length) { turn++; retry = true; }
        if (!retry) miss = 0;
        if (Date.now() - (A.home.at || 0) > 90000) A.home.run = null;       /* 斷線一下子不要整個畫面跳掉 */
        set("off", "電腦關著，或網路不通");
      }
    } finally { H.busy = false; if (retry) setTimeout(H.pull, 200); }
  };
  /* 電腦關著的時候打開的圖和影片會破掉，網址沒變，瀏覽器不會自己再拿一次。連上了就幫它重拿，最多試五次 */
  const broken = new Map();
  document.addEventListener("error", (e) => { const el = e.target; if (["IMG", "VIDEO", "AUDIO"].includes(el && el.tagName)) broken.set(el, { bad: true, n: ((broken.get(el) || {}).n || 0) + 1 }); }, true);
  const mend = (first) => { for (const [el, x] of broken) { const src = el.getAttribute("src"); if (!el.isConnected || !src) broken.delete(el); else if (x.bad && (first || x.n < 5)) { x.bad = false; if (first) x.n = 0; el.removeAttribute("src"); el.setAttribute("src", src); } } };
  /* 幾點跑、怎麼拍：這台改過、還沒送到的是哪幾項 */
  const changed = () => Object.fromEntries((A.nightNew || []).map((k) => [k, A.night[k]]));
  H.night = (keys) => { A.nightNew = [...new Set([...(A.nightNew || []), ...keys])]; SD.box.put("kv", "nightNew", A.nightNew).catch(() => {}); H.push(); };
  const calm = async () => { H.push(); while (pushing) await pushing; };
  /* 拿掉過的片子：家裡的垃圾桶還有哪些、放一支回來 */
  H.trash = async () => { A.trash = H.on() ? (await call("GET", "/api/trash")).films : []; SD.draw(); };
  H.back = async (name) => { const r = await call("POST", "/api/back", { name }); H.seq = {}; while (H.busy) await nap(100); await H.pull(); SD.say(`${r.id} 放回來了，在「片子」裡面`); };
  const saved = () => { const s = A.home.saved; return s ? [s.say, s.at ? `上次備份 ${H.when(s.at)}。` : s.say ? "" : "還沒備份過，有東西要備份的時候會自己做。"].filter(Boolean).join("。") : ""; };
  const refused = () => [...A.media.values()].filter((m) => m.refused);
  H.now = () => SD.guard(calm().then(() => call("POST", "/api/now", {})).then(() => { SD.say("開始跑了"); H.pull(); }));
  const soon = () => A.jobs.some((j) => j.kind !== "video" && (j.state === "queued" || j.state === "running"));      /* 你在等它唸、等它寫，問勤一點 */
  const loop = async () => { if (document.visibilityState === "visible") await H.pull(); setTimeout(loop, !H.on() ? 10000 : soon() ? 1500 : 4000); };
  document.addEventListener("visibilitychange", () => { if (document.visibilityState === "visible") H.pull(); });
  H.start = () => {
    const q = new URLSearchParams(location.search).get("k") || (/(?:^#|&)k=([^&]+)/.exec(location.hash) || [])[1];
    if (q && /^[A-Za-z0-9_-]{8,128}$/.test(q)) ls.set(KEY, q); /* 網址列上的鑰匙不拿掉：iPhone「加入主畫面」是照這個網址開的，拿掉就進不來了 */
    A.home.state = H.base() && H.key() ? "off" : "none"; loop();
  };

  /* ---------- 右上角那顆和它的說明 ---------- */
  H.label = () => { const n = A.out.length; if (A.film.demo) return SD.preview ? "預覽" : "示範片"; if (A.home.state === "on") return n ? `送 ${n} 件回家中` : "已連上"; if (A.home.state === "none") return "只存在這台"; return A.home.state === "key" ? "鑰匙不對" : n ? `斷線，${n} 件等著送` : "電腦沒開"; };
  /* 把這一頁連同鑰匙畫成方塊碼給手機掃。在這台電腦上開的是 127.0.0.1，手機進不來，所以改用主機說的網址 */
  H.invite = () => {
    const here = /^(127\.0\.0\.1|localhost)$/.test(location.hostname) ? A.home.site : location.origin + location.pathname, url = here && H.key() ? here + "?k=" + H.key() : "";
    SD.ask(() => [h("h2", null, "讓手機連進來"), url ? [h("p", null, "用手機相機掃這個方塊碼，打開就是連好的。iPhone 可以再按「分享」裡的「加入主畫面」，之後直接點圖示。"), SD.qrArt(url, 5), h("p", { class: "dim sm" }, "鑰匙就在裡面，拿到這張圖的人都進得來，不要截圖傳出去。"), h("p", { class: "dim sm" }, "電腦裝好之前就用主畫面圖示寫過的，要打開原本那個圖示貼一次鑰匙，寫的才會送回家。")] : h("p", null, "通道還沒好，等一下再打開這裡。" + (A.home.gate || "")), h("div", { class: "acts" }, SD.btn("關掉", SD.shut, { pri: true }))]);
  };
  /* iPhone、iPad 有兩個坑，都是蘋果故意的：只用 Safari 開，七天沒打開會把網頁存的東西清掉；主畫面的圖示和 Safari 各存各的。
     所以電腦裝好之前要先寫的話，一開始就要在圖示裡寫 */
  H.first = () => (!SD.apple || SD.preview || A.home.state !== "none" || H.base() ? "" : SD.pinned ? "這個圖示和 Safari 是分開存的。電腦裝好後回到這裡貼鑰匙，在這裡寫的才會送回家。" : "電腦裝好之前要先寫的話，按「分享」裡的「加入主畫面」，從圖示打開再寫。只用 Safari 開，七天沒打開，寫的東西可能會被系統清掉。已經寫了的，用「匯出」「匯入」搬過去，兩邊是分開存的。");
  const copyKey = async () => { try { await navigator.clipboard.writeText(H.key()); SD.say("鑰匙複製好了，到另一台貼上"); } catch (e) { SD.say("這個瀏覽器不給複製。點一下上面那串，自己選起來"); } };
  H.dialog = () => {
    let addr = ls.get(ADDR) || window.VAULT_ORIGIN || "", key = H.key();
    if (SD.preview) return SD.ask(() => [h("h2", null, "這是預覽頁"), h("p", null, "每一頁都能點、能改、能播，資料是示範用的。預覽頁連不到你家的電腦，也不能錄音、下載；放到正式網址之後才會開。"), h("p", { class: "dim" }, A.keep ? "你在這裡改的東西只留在這個瀏覽器，不會送出去。" : "你在這裡改的東西關掉就會恢復原狀，不會送出去。"), h("div", { class: "acts" }, SD.btn("知道了", SD.shut, { pri: true }))]);
    SD.ask(() => [h("h2", null, "家裡的電腦"), h("p", null, { on: "已經連上。改的東西會自動存回家，晚上由它來跑。", off: "現在連不到。沒關係，改的東西先存在這台裝置，連上之後自動送回去。", key: "連得到，但鑰匙不對。重貼一次鑰匙。", none: H.base() ? "這台還差一把鑰匙。在已經連上的那台點右上角，按「複製鑰匙」，貼到下面再按「連線」，在這台寫的就會送回家。" : "還沒設定。現在寫的劇本、選的圖都先存在這台裝置的瀏覽器裡，電腦裝好後再接上。" }[A.home.state]),
      H.first() && h("p", { class: "dim" }, H.first()),
      !A.keep && h("p", { class: "warn" }, "這個瀏覽器不給存資料（無痕模式或預覽頁），關掉就沒了。要留下來請先匯出。"),
      SD.field("主機網址", h("input", { type: "text", value: addr, placeholder: "https://…", oninput: (e) => { addr = e.target.value.trim(); } })), SD.field("鑰匙", h("input", { type: "text", value: key, placeholder: "安裝完電腦上會顯示一串", oninput: (e) => { key = e.target.value.trim(); } }), "只記在這台裝置，不會上傳。"),
      A.home.hint && h("p", { class: "warn" }, A.home.hint),
      H.on() && h("p", { class: "dim sm" }, [A.home.device && "用 " + A.home.device + " 拍。", A.home.gate, A.home.hint ? "" : A.home.info, saved()].filter(Boolean).join("　")),
      refused().length > 0 && h("p", { class: "warn sm" }, `有 ${refused().length} 個檔案家裡不收，要換一個再傳：` + refused().slice(0, 4).map((m) => `${m.name || m.id}（${m.refused}）`).join("、")), H.on() && h("div", { class: "row wrap" }, SD.btn("讓手機連進來", H.invite), SD.btn("複製鑰匙", copyKey)),
      h("div", null, h("p", { class: "dim sm" }, "說明"), h("p", { class: "helps" }, ...[["setup", "電腦怎麼裝"], ["ladder", "一層一層怎麼試"], ["skeleton", "劇本怎麼寫、東西放哪、角色怎麼匯入"], ["studio", "攝影棚規格"]].map(([f, t]) => h("a", { href: `docs/${f}.html`, target: SD.pinned ? null : "_blank", rel: "noopener" }, t)))), h("div", { class: "acts" }, SD.btn("關掉", SD.shut), SD.btn("連線", async () => { ls.set(ADDR, clean(addr) === clean(window.VAULT_ORIGIN) ? "" : clean(addr)); ls.set(KEY, key); turn = 0; await H.pull(); SD.say(H.on() ? "連上了" : !key ? "還沒貼鑰匙" : A.home.say || "連不上"); if (H.on()) SD.shut(); }, { pri: true }))]);
  };
})();
