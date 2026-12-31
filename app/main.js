/* 外框：上面一條、左邊換頁、中間工作區、右邊檢視器。手機把左邊搬到下面，檢視器變成從下面拉起來。 */
(() => {
  const SD = window.SD, h = SD.h, A = SD.app, root = document.getElementById("app");
  /* 每天做的四件事放前面，後面四頁要用才去。手機下面只放四件事，其他收在「更多」 */
  const DAILY = ["write", "sound", "frames", "pick"].map((k) => SD.boards.find((b) => b.key === k));
  const REST = [["board", "這場每個 cut 的機位、站位、動作"], ["people", "角色的身高、身材、照片、聲音，還有服裝庫"], ["queue", "今晚拍哪些、幾點開始、要多久"], ["setup", "一個 cut 拍幾支、加速、用哪幾顆模型"]].map(([k, about]) => ({ ...SD.boards.find((b) => b.key === k), about }));
  const MORE = { key: "more", label: "更多", icon: "more", count: () => 0,
    view: () => [h("div", { class: "head" }, h("h2", null, "更多")), h("div", { class: "body" }, h("ul", { class: "menu" }, REST.map((b) => h("li", { key: b.key }, h("button", { type: "button", onclick: () => open(b.key) }, SD.icon(b.icon, 20), h("span", { class: "grow" }, h("b", null, b.label), h("small", null, b.about)), b.count() > 0 && h("span", { class: "n" }, b.count()))))))] };
  const now = () => [...DAILY, ...REST, ...(SD.small() ? [MORE] : [])].find((b) => b.key === A.ui.board) || DAILY[0];
  const open = (key) => { const b = now(); if (b.key === key) { SD.go({ sheet: false }); return; } if (b.leave) b.leave(); if (SD.sound.playing) SD.sound.stop(); SD.go({ board: key, sheet: false, take: "" }); };

  /* 兩台同時改，沒選到的那份收在這裡 */
  const kept = () => SD.ask(() => [h("h2", null, "收起來的版本"), h("p", { class: "dim" }, "兩台裝置同時改，沒選到的那一份會收在這台裝置。換回來的話，現在這份會改收在這裡，兩邊都不會丟。"),
    h("ul", { class: "col g4" }, A.kept.map((k) => h("li", { key: k.id + k.at, class: "row" }, h("div", { class: "grow" }, h("div", null, SD.home.nameOf(k.id, k.doc)), h("div", { class: "dim sm" }, SD.home.when(k.at) + " 收的")), SD.btn("換回這份", () => { SD.shut(); SD.guard(SD.home.swap(k).then(() => SD.say("換回來了"))); })))),
    h("div", { class: "acts" }, SD.btn("關掉", SD.shut))]);
  /* 拿掉過的片子還在家裡的垃圾桶，放得回來 */
  const trash = () => SD.ask(() => [h("h2", null, "拿掉過的片子"), h("p", { class: "dim" }, "檔案還在家裡電腦的垃圾桶資料夾。放回來的話，劇本、判定、拍好的片都會一起回來。"),
    h("ul", { class: "col g4" }, A.trash.map((x) => h("li", { key: x.name, class: "row" }, h("div", { class: "grow" }, h("div", null, x.title || "還沒取名"), h("div", { class: "dim sm" }, `${SD.home.when(x.at)} 拿掉的，${x.takes ? `拍過 ${x.takes} 支` : "還沒拍過"}`)), SD.btn("放回來", () => { SD.shut(); SD.guard(SD.home.back(x.name)); })))),
    h("div", { class: "acts" }, SD.btn("關掉", SD.shut))]);
  const films = () => {
    let title = "", ratio = "9:16";
    A.trash = []; SD.home.trash().catch(() => {});
    SD.ask(() => [h("h2", null, "片子"),
      h("ul", { class: "col g4" }, A.films.map((f) => h("li", { key: f.id, class: "row" }, SD.btn(f.title || "還沒取名", () => { SD.shut(); SD.open(f.id); }, { bare: true, on: f.id === A.film.id }), h("span", { class: "dim3 sm grow" }, `第 ${+f.id.slice(1)} 支`), SD.btn("", () => SD.ask(() => [h("h2", null, `拿掉「${f.title}」？`), h("p", null, SD.home.on() || A.home.state === "off" ? "這台裝置上的劇本、分鏡會拿掉。家裡電腦上的會搬到垃圾桶資料夾，之後還放得回來。" : "這支片只存在這台裝置，拿掉就沒有了。要留的話先匯出。"), h("div", { class: "acts" }, SD.btn("不要", SD.shut), SD.btn("拿掉", () => { SD.shut(); SD.guard(SD.dropFilm(f.id)); }, { pri: true }))]), { icon: "trash", bare: true, title: "拿掉這支片" }))), h("li", { key: "demo", class: "row" }, SD.btn("驗證階梯（示範）", () => { SD.shut(); SD.open("F000"); }, { bare: true, on: !!A.film.demo }), h("span", { class: "grow" }), A.film.demo && SD.btn("恢復原狀", () => { SD.shut(); SD.guard(SD.resetDemo()); }, { txt: true }))),
      h("hr"), h("h3", null, "開新片"), SD.home.first() && h("p", { class: "dim sm" }, SD.home.first()), h("input", { type: "text", placeholder: "片名，之後可以改", "aria-label": "片名", oninput: (e) => { title = e.target.value; } }), h("div", { class: "row" }, h("select", { "aria-label": "比例", style: "width:auto", onchange: (e) => { ratio = e.target.value; } }, h("option", { value: "9:16" }, "直式 9:16（手機）"), h("option", { value: "16:9" }, "橫式 16:9")), h("span", { class: "grow" }), SD.btn("開始", () => { SD.shut(); SD.guard(SD.newFilm(title.trim(), ratio)); }, { pri: true })),
      h("div", { class: "row" }, h("span", { class: "grow dim" }, "驗證片：電腦回來先跑這支，看哪種拍法能用"), SD.btn(A.films.some((f) => f.ladder) ? "看驗證片" : "開驗證片", () => SD.guard(SD.ladder.start()))),
      A.kept && A.kept.length > 0 && h("div", { class: "row" }, h("span", { class: "grow dim" }, `兩台同時改，收起來的版本 ${A.kept.length} 份`), SD.btn("看一下", kept)),
      A.trash.length > 0 && h("div", { class: "row" }, h("span", { class: "grow dim" }, `拿掉過的片子 ${A.trash.length} 支，還放得回來`), SD.btn("看一下", trash)),
      h("hr"), h("div", { class: "row wrap" }, SD.btn("匯出這支片", () => SD.guard(SD.exportFilm().then((x) => { SD.save(x.file, `${A.film.title || "還沒取名"}.shotdesk`); if (x.lost && !SD.preview) SD.say(`匯出了，但有 ${x.lost} 張圖或聲音不在這台裝置上，檔案裡沒有。連上家裡的電腦再匯出一次就會齊`); })), { icon: "save" }), SD.btn("匯入", () => SD.file(SD.apple ? "" : ".shotdesk,application/json", false, ([f]) => { SD.shut(); SD.guard(SD.importFilm(f).then(({ lost, differ }) => { SD.askUnlike(differ, "檔案裡的", "這裡的"); SD.say(lost ? `匯入好了，但檔案裡少了 ${lost} 張圖或聲音，要重新放` : "匯入好了"); })); }), { icon: "upload" }), h("span", { class: "end" }, SD.btn("關掉", SD.shut)))]);
  };
  const settings = () => SD.ask(() => [h("h2", null, "這支片的設定"), SD.field("片名", SD.text(A.film.title, (v) => SD.edit("改片名", (f) => { f.title = v; }, "title"))), SD.field("比例", SD.pickOne(A.film.ratio, [{ key: "9:16", label: "直式 9:16，480×864" }, { key: "16:9", label: "橫式 16:9，864×480" }], (v) => SD.edit("改比例", (f) => { f.ratio = v; }))), SD.field("整支片的樣子", SD.text(A.film.look && A.film.look.note, (v) => SD.edit("改樣子", (f) => { f.look = { ...(f.look || {}), note: v }; }, "look"), { area: 4, place: "例：手機側拍，不置中，棚燈混日光燈，桌上有雜物。" }), "每個 cut 都會帶上這段。寫看得到的東西，不要寫「高級感」「電影感」。"), h("div", { class: "acts" }, SD.btn("好了", SD.shut, { pri: true }))]);

  /* 錄音錄到一半換去別的地方，上面要看得到還在錄、停得下來 */
  const taping = () => {
    const [board, id] = (SD.sound.recording || "").split("/");
    if (!board || (board === now().key && id === (board === "sound" ? A.ui.line : A.ui.person) && (board !== "sound" || !SD.small() || A.ui.sheet))) return false;
    return SD.btn(`停止錄音 ${SD.sound.recSec().toFixed(0)}`, () => SD.guard(SD.sound.finish()), { icon: "stop", pri: true });
  };
  const top = () => {
    const small = SD.small(), narrow = window.matchMedia("(max-width: 1080px)").matches, s = SD.scene();
    return h("header", { class: "topbar" }, SD.btn(small ? "" : A.film.title, films, { icon: "film", bare: true, title: "換片、開新片、匯出", cls: "cut1" }), !small && SD.btn("", settings, { icon: "edit", bare: true, title: "這支片的設定" }),
      narrow && SD.pickOne(s ? s.id : "", [...A.film.scenes.map((x) => ({ key: x.id, label: x.id + " " + (x.title || "") })), { key: "+", label: "加一場" }], (v) => (v === "+" ? addScene() : SD.go({ scene: v, cut: "", line: "", take: "" })), { label: "場次" }),
      h("span", { class: "grow" }), taping(), SD.btn("", SD.undo, { icon: "undo", bare: true, off: !SD.canUndo(), title: "復原（Ctrl Z）" }), SD.btn("", SD.redo, { icon: "redo", bare: true, off: !SD.canRedo(), title: "重做" }),
      SD.btn(small ? "" : SD.home.label(), SD.home.dialog, { bare: true, icon: A.home.state === "on" ? "house" : A.home.state === "none" || A.film.demo ? "house" : "warn", title: SD.home.label() }));
  };
  const addScene = () => { SD.edit("加一場", (f) => { const s = SD.newScene(f.scenes); f.scenes.push(s); A.ui.scene = s.id; A.ui.cut = ""; }); SD.go({ board: "write" }); };
  const tab = (b, on, cls) => { const n = b.count(); return h("button", { type: "button", key: b.key, class: cls || null, "aria-current": on ? "page" : null, title: b.label, onclick: () => open(b.key) }, SD.icon(b.icon, SD.small() ? 20 : 16), h("span", null, b.label), n > 0 && h("span", { class: "n" }, SD.digits(n))); };
  const nav = () => h("nav", { class: "nav", "aria-label": "換頁" }, DAILY.map((b) => tab(b, b === now())), SD.small() ? tab(MORE, !DAILY.includes(now())) : REST.map((b, i) => tab(b, b === now(), i ? "" : "gap")),
    h("h3", null, "場次", SD.btn("", addScene, { icon: "plus", bare: true, title: "加一場" })), A.film.scenes.map((s) => h("button", { type: "button", key: s.id, class: "scn", "aria-current": s === SD.scene() ? "page" : null, onclick: () => { const b = now(); if (b.leave) b.leave(); SD.sound.stop(); SD.sound.at = 0; SD.go({ scene: s.id, cut: "", line: "", take: "" }); } }, h("span", { class: "cut1" }, s.id + " " + (s.title || "還沒取名")), h("span", { class: "dots" }, s.cuts.map((c, i) => { const st = SD.stateOf(s, i); return h("span", { key: c.id, class: "st " + st.key, title: c.id + " " + SD.STATE[st.key].label }, SD.glyph(st.key)); })))));

  const shell = () => {
    if (!A.ready) return h("div", { class: "empty" }, "載入中");
    const b = now(), small = SD.small(), inline = small && b.inline, side = !inline && b.side && b.side();
    return [h("div", { class: "app" + (side || small ? "" : " noside"), key: "app" }, top(), nav(), h("main", { class: "main", key: "m-" + b.key }, b.view()), side && h("aside", { class: "side" + (A.ui.sheet ? " open" : ""), "aria-label": "內容", key: "side" }, small && h("div", { class: "row", style: "padding:8px 12px 0;position:sticky;top:0;background:var(--bar);z-index:2" }, h("span", { class: "grow" }), SD.btn("收起來", () => SD.go({ sheet: false }), { icon: "down", bare: true })), side)),
      small && side && A.ui.sheet && h("div", { class: "veil", key: "veil", onclick: () => SD.go({ sheet: false }) }),
      A.toast && h("div", { class: "toast", role: "status", key: "toast" }, h("span", null, A.toast.text), A.toast.act && h("button", { type: "button", onclick: () => { const f = A.toast.act.run; A.toast = null; f(); SD.draw(); } }, A.toast.act.label)), SD.dialogs()];
  };
  let waiting = false;
  SD.draw = () => { if (waiting) return; waiting = true; requestAnimationFrame(() => { waiting = false; try { SD.mount(root, shell()); } catch (e) { console.error(e); if (!A.broken) { A.broken = true; root.textContent = "畫面出了問題：" + e.message; } } }); };

  const typing = (e) => /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName) && e.target.type !== "range" && e.target.type !== "checkbox";
  window.addEventListener("keydown", (e) => {
    if (!A.ready || A.dialog || e.isComposing) return;
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z") { if (typing(e)) return; e.preventDefault(); if (e.shiftKey) SD.redo(); else SD.undo(); return; }
    if (typing(e) || e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.target.tagName === "BUTTON" && (e.key === " " || e.key === "Enter" || e.key === "Tab")) return;
    if (e.target.type === "checkbox" && (e.key === " " || e.key === "Tab")) return;
    const b = now();
    if (b.keys && b.keys(e)) { e.preventDefault(); return; }
    if (e.key === " " && b.key === "sound") { e.preventDefault(); const s = SD.scene(), T = SD.sound, len = SD.sceneEnd(s); if (T.playing) T.stop(); else SD.guard(T.play(s, T.at >= len - 0.05 ? 0 : T.at, len)); return; }
    if (e.key === "Escape" && A.ui.sheet) SD.go({ sheet: false });
    const s = SD.scene(), i = SD.cutAt(), d = { ArrowDown: 1, ArrowUp: -1 }[e.key];
    if (d && (b.key === "board" || b.key === "frames") && s.cuts[i + d]) { e.preventDefault(); SD.go({ cut: s.cuts[i + d].id }); const el = document.querySelector('[aria-selected="true"], .rail [aria-pressed="true"]'); if (el) el.scrollIntoView({ block: "nearest" }); }
  });
  /* 滑鼠或手指點過的按鈕不要留著焦點，不然接著按空白鍵會變成「再按一次那顆」，把剛判的通過收回去。用 Tab 走的人不受影響。 */
  document.addEventListener("click", (e) => { const b = e.detail > 0 && e.target.closest && e.target.closest("button"); if (b) b.blur(); });
  window.addEventListener("resize", () => SD.draw());
  /* 離開頁面前把還沒存的寫進去 */
  window.addEventListener("pagehide", () => { if (A.ready) SD.flush(); });
  document.addEventListener("visibilitychange", () => { if (document.visibilityState === "hidden" && A.ready) SD.flush(); });
  document.addEventListener("dragstart", (e) => { if (e.target.tagName === "IMG") e.preventDefault(); });
  /* 預覽頁換新版時會自己重開，這裡讓它回到原來看的地方。瀏覽器不給存資料時，連片子一起帶過去。 */
  const hot = window.claude && window.claude.hot;
  if (hot && hot.snapshot) hot.snapshot(() => (A.ready ? { ui: { film: A.film.id, ...A.ui }, film: A.keep ? null : A.film, lib: A.keep ? null : A.lib } : {}));
  const start = (was) => SD.boot(was || {}).then(() => { SD.home.start(); SD.draw(); }).catch((e) => { root.textContent = "打不開：" + e.message; });
  if (hot && hot.ready) hot.ready(start); else start((hot && hot.data) || {});
})();
