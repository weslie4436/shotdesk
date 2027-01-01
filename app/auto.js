/* 一次做到底：按一次「交給副導」，寫劇本、排時間、配音、照聲音重切，一步接一步自己做，做到看得到也聽得到的分鏡（看分鏡在 reel.js）。
   做到哪一步記在這台裝置（kv 的 auto），關掉再開會接著做。只有按下去的那一台會動手：兩台都動手會變成兩份。
   他中途改了劇本就停在那裡等他，不會往下蓋。開關在「進階設定」（rules.js 的 tune.auto）。
   每一步：write 等副導寫好 → 放進劇本、排時間 → voice 等每一句唸好 → 放進去、照真的長度重切 → done 講做得怎樣，等他看 */
(() => {
  const SD = window.SD, h = SD.h, A = SD.app, going = (j) => j.state === "queued" || j.state === "running", home = () => !!(SD.home && SD.home.on());
  const filmKey = () => A.film.born || A.film.id, key = (s) => filmKey() + "/" + s.id;      /* 片子還沒接上家裡之前可能會換號碼，出生記號不會換 */
  const save = () => { A.auto = A.auto || {}; SD.box.put("kv", "auto", A.auto).catch(() => {}); SD.draw(); };
  const of = (s) => (!s || A.film.demo ? null : (A.auto || {})[key(s)] || null), busy = (s) => ["write", "voice"].includes((of(s) || {}).step);
  const on = () => A.night.auto !== false && !A.film.demo;
  const changed = (s) => s.built !== SD.hash(s.script);      /* 排過之後劇本又改了 */
  const jobs = (s) => A.jobs.filter((j) => j.kind === "voice" && j.scene === s.id && !j.like);

  const start = (s, step) => { A.auto = { ...A.auto, [key(s)]: { step, since: Date.now(), asked: [] } }; save(); tick(); };
  const clear = (s) => { if (of(s)) { delete A.auto[key(s)]; save(); } };
  /* 不做了：這一路請它唸、還沒輪到的收回來 */
  const quit = (s) => { const r = of(s); for (const j of jobs(s)) if (j.state === "queued" && r && r.asked.includes(j.line)) SD.dropJob(j.id); clear(s); };
  /* 先停：唸好的留著，從「聽聲音」自己按「放進去」也行 */
  const halt = (s) => { quit(s); SD.say("先停在這裡。唸好的都留著，要接著做就再按一次"); };

  const step = (s, r) => {
    if (r.step === "write") {
      const j = SD.draftOf(s);
      if (!j || j.state === "failed") return clear(s);      /* 他不要了、按了復原，或沒寫成（原因寫戲那頁會講） */
      if (j.state !== "done") return;
      if (!SD.blankScene(s)) return clear(s);               /* 等的時候他自己動筆了：副導那份先放旁邊給他看，不蓋掉他寫的 */
      SD.takeDraft(s, j); return start(s, "voice");
    }
    if (r.step !== "voice") return;
    if (!s.lines.length) return quit(s);                    /* 按了復原，回到還沒排的時候 */
    if (changed(s)) return;                                 /* 劇本改到一半：等他按「照劇本重排」，不拿舊的排 */
    /* 等的時候他自己錄了、傳了一段：那句就用他的，還沒輪到的不用唸了 */
    const own = jobs(s).filter((j) => j.state === "queued" && r.asked.includes(j.line) && (s.lines.find((l) => l.id === j.line) || {}).audio);
    if (own.length) { for (const j of own) SD.dropJob(j.id); r.asked = r.asked.filter((id) => !own.some((j) => j.line === id)); return save(); }
    const need = SD.unsaid(s), wait = jobs(s).filter((j) => going(j) && need.some((l) => l.id === j.line));
    const ask = need.filter((l) => !SD.readsOf(s, l).length && !wait.some((j) => j.line === l.id) && !r.asked.includes(l.id));
    const more = [...wait.map((j) => j.line), ...ask.map((l) => l.id)].filter((id) => !r.asked.includes(id));      /* 重排的時候有幾句本來就在排隊，也要算進來，那一行才會講還剩幾句 */
    if (more.length) { for (const l of ask) SD.addJob("voice", { scene: s.id, line: l.id }); r.asked = [...r.asked, ...more]; r.since = Date.now(); return save(); }
    if (wait.length) return;
    const got = need.map((l) => ({ l, m: SD.bestRead(SD.readsOf(s, l)) })).filter((x) => x.m), lost = need.length - got.length;
    if (got.length) SD.giveSounds(s, got.map(({ l, m }) => ({ id: l.id, dur: m.dur, audio: m.id, src: "tts" })), "放進聲音，照聲音重切");
    const maybe = s.lines.filter((l) => l.audio && (A.media.get(l.audio) || {}).off).length, odd = (SD.oddsOf(s) || []).length;
    const say = [`做好了：${s.cuts.length} 個 cut，${Math.round(SD.sceneEnd(s))} 秒`, lost && `${lost} 句沒唸成，在「聽聲音」再請它唸一次`, maybe && `${maybe} 句可能有字唸錯，「聽聲音」那頁有標`, odd && `${odd} 個地方排不出來，寫在「寫戲」那頁`].filter(Boolean).join("；") + "。";
    A.auto[key(s)] = { step: "done", since: Date.now(), asked: [], say }; save();
    SD.say("有聲音的分鏡做好了", { label: "看分鏡", run: () => SD.reel(s) });
  };

  /* 同一台開了兩頁同一支片，只有一頁動手，不然同一句會請它唸兩次。那頁關掉，這頁下一秒就接手 */
  let mine = "", drop = null, loaded = false, lock = false;
  const hold = () => {
    const id = filmKey(); if (!navigator.locks || mine === id) return true;
    if (drop) { drop(); drop = null; mine = ""; }
    navigator.locks.request("shotdesk-auto-" + id, { ifAvailable: true }, (k) => (k && filmKey() === id && mine !== id ? new Promise((ok) => { mine = id; drop = ok; tick(); }) : null)).catch(() => {});
    return false;
  };
  const tick = () => {
    if (!A.ready || lock) return;
    if (!loaded) { lock = true; SD.box.get("kv", "auto").then((x) => { A.auto = { ...x, ...A.auto }; }, () => {}).finally(() => { loaded = true; lock = false; SD.draw(); }); return; }
    if (A.film.demo || !A.film.scenes.some(busy) || !hold()) return;
    lock = true;
    try { for (const s of [...A.film.scenes]) if (busy(s)) step(s, of(s)); } catch (e) { console.error(e); } finally { lock = false; }
  };
  setInterval(tick, 800);

  /* 那一行字：現在做到哪、還要多久。寫戲和聽聲音都看得到 */
  const bar = (s) => {
    const r = of(s); if (!r || r.step === "write") return null;      /* 副導在寫的時候，「交給副導」那裡本來就有一行 */
    const row = (text, ...b) => h("div", { class: "row wrap bar", key: "auto" }, h("span", { class: "grow sm" }, text), b);
    if (r.step === "done" && changed(s)) return null;
    if (r.step === "done") return row(r.say, SD.btn("看分鏡", () => { clear(s); SD.reel(s); }, { icon: "play", pri: true }), SD.btn("知道了", () => clear(s), { txt: true }));
    const left = jobs(s).filter((j) => going(j) && r.asked.includes(j.line)), all = r.asked.length, n = all - left.length, min = n > 1 && home() ? ((Date.now() - r.since) / 60000 / n) * left.length : 0;
    const late = changed(s), text = late ? "劇本改過了，重排之後接著做。沒改到的句子，聲音會留著"
      : !all ? "準備配音"
      : !home() ? `還有 ${left.length} 句，等電腦接上再配音，之後會自己放進去、照聲音重切`
      : left.length && left.every((j) => j.away) ? `${left.length} 句${left.every((j) => j.sent) ? "交給雲端錄了" : "等交給雲端錄（這台沒有聲音引擎）"}，錄好會自己放進去、照聲音重切`
      : `配音 ${n}／${all} 句${min ? `，大約還要${SD.mins(min)}` : ""}，唸完會照聲音重切`;
    return row(text, late && A.ui.board !== "write" && SD.btn("照劇本重排", () => SD.rebuild(s), { pri: true }), SD.btn("先停", () => halt(s), { title: "還沒唸的先不唸。唸好的會留著" }));
  };
  SD.auto = { on, of, busy, start, clear, halt, bar, tick };
})();
