/* 共用的小零件：圖示、狀態、輸入框、對話框。圖示全部自己畫，同一種粗細。 */
(() => {
  const SD = window.SD, h = SD.h, A = SD.app;
  const mm = (px) => window.matchMedia(`(max-width: ${px}px)`).matches;
  SD.small = () => mm(719); /* 手機 */
  SD.slim = () => mm(1000); /* 手機和直拿的 iPad：清單收成兩欄 */
  SD.boards = [];           /* 每個板自己報到，左邊怎麼排由 main.js 決定 */

  const P = {
    script: "M3.5 2h6.2L12.5 4.8V14h-9zM5.8 6.4h4.4M5.8 8.8h4.4M5.8 11.2h2.6", lock: "M3.8 7.2h8.4v6.3H3.8zM5.6 7.2V5a2.4 2.4 0 0 1 4.8 0v2.2", unlock: "M3.8 7.2h8.4v6.3H3.8zM5.6 7.2V4.6a2.4 2.4 0 0 1 4.7-.7",
    sound: "M2 8h1.5M5.5 4.5v7M8 2v12M10.5 5v6M13 7v2", board: "M1.8 2.8h5.2v5H1.8zM9 2.8h5.2v5H9zM1.8 10.6h5.2M1.8 13.2h3M9 10.6h5.2M9 13.2h3", people: "M5.8 6.4a2.2 2.2 0 1 0 0-4.4 2.2 2.2 0 0 0 0 4.4M2 13.8v-1.6a3.8 3.8 0 0 1 7.6 0v1.6M12.2 2v11.8M12.2 2.7h2.1M12.2 6.2h1.3M12.2 9.7h2.1M12.2 13.2h1.3",
    frames: "M2 2.5h4.5v11H2zM9.5 2.5H14v11H9.5zM6.5 8h3", queue: "M2 4h7M2 8h7M2 12h5M13.8 11.3a3 3 0 0 1-3.6-3.9 3.2 3.2 0 1 0 3.6 3.9", pick: "M9.6 9.4V2.4H2v11.2h5.2M4.6 5.6v4.8l3.6-2.4zM9 12.2l1.8 1.8 3.4-4.2",
    play: "M4.5 2.8v10.4L13 8z", pause: "M5 3v10M11 3v10", stop: "M4 4h8v8H4z", prev: "M10.5 3.5 6 8l4.5 4.5", next: "M5.5 3.5 10 8l-4.5 4.5", undo: "M5.5 3 2.5 6l3 3M2.8 6H9a4 4 0 0 1 0 8H6", redo: "M10.5 3l3 3-3 3M13.2 6H7a4 4 0 0 0 0 8h3",
    plus: "M8 3v10M3 8h10", minus: "M3 8h10", x: "M4 4l8 8M12 4l-8 8", check: "M3 8.5 6.5 12 13 4.5", trash: "M3 4.5h10M6.5 4.5V3h3v1.5M4.5 4.5l.6 8.5h5.8l.6-8.5", up: "M8 13V3.5M4 7l4-4 4 4", down: "M8 3v9.5M4 9l4 4 4-4", upload: "M8 11V3M5 5.5 8 2.5l3 3M2.5 10.5v3h11v-3", save: "M8 2.5v8M5 8l3 3 3-3M2.5 10.5v3h11v-3",
    mic: "M8 9.5A2 2 0 0 0 10 7.5v-3a2 2 0 1 0-4 0v3a2 2 0 0 0 2 2M4 7.5a4 4 0 0 0 8 0M8 11.5V14", split: "M8 2v12M4.5 5.5 2 8l2.5 2.5M11.5 5.5 14 8l-2.5 2.5", merge: "M8 2v3M8 11v3M2 8h4M10 8h4M4.5 5.5 7 8l-2.5 2.5M11.5 5.5 9 8l2.5 2.5", link: "M6.5 9.5l3-3M7 5l1.6-1.6a2.6 2.6 0 0 1 3.7 3.7L10.7 8.7M9 11l-1.6 1.6a2.6 2.6 0 0 1-3.7-3.7L5.3 7.3",
    swap: "M3 5.5h9M9.5 3 12 5.5 9.5 8M13 10.5H4M6.5 8 4 10.5 6.5 13", zoom: "M7 11.5a4.5 4.5 0 1 0 0-9 4.5 4.5 0 0 0 0 9M10.3 10.3 14 14", more: "M3.5 8h.01M8 8h.01M12.5 8h.01", loop: "M3 8.5V7a2.5 2.5 0 0 1 2.5-2.5H12M9.8 2.3 12 4.5 9.8 6.7M13 7.5V9a2.5 2.5 0 0 1-2.5 2.5H4M6.2 13.7 4 11.5l2.2-2.2", clock: "M8 14A6 6 0 1 0 8 2a6 6 0 0 0 0 12M8 4.8V8l2.3 1.6", gear: "M8 10a2 2 0 1 0 0-4 2 2 0 0 0 0 4M8 1.8v2M8 12.2v2M1.8 8h2M12.2 8h2M3.6 3.6 5 5M11 11l1.4 1.4M3.6 12.4 5 11M11 5l1.4-1.4", house: "M2.5 7.5 8 3l5.5 4.5M4 6.5V13h8V6.5", edit: "M3 13l.6-2.8L10.8 3l2.2 2.2-7.2 7.2z", warn: "M8 2.5 14.5 13.5h-13zM8 6.5v3.2M8 11.6h.01", film: "M2.5 3h11v10h-11zM5 3v10M11 3v10M2.5 6.3H5M2.5 9.7H5M11 6.3h2.5M11 9.7h2.5"
  };
  SD.icon = (n, size = 16) => h("svg", { viewBox: "0 0 16 16", width: size, height: size, fill: "none", stroke: "currentColor", "stroke-width": n === "more" ? 2.2 : 1.4, "stroke-linecap": "round", "stroke-linejoin": "round", "aria-hidden": "true" }, h("path", { d: P[n] || "" }));

  const C = (more) => h("circle", { cx: 7, cy: 7, r: 5.2, fill: "none", stroke: "currentColor", "stroke-width": 1.4, ...more });
  const line = (d) => h("path", { d, fill: "none", stroke: "currentColor", "stroke-width": 1.5, "stroke-linecap": "round", "stroke-linejoin": "round" });
  const G = {
    short: () => [C({ "stroke-dasharray": "2.1 2" })], ready: () => [C()], running: () => [C({ opacity: 0.35 }), line("M7 1.8A5.2 5.2 0 0 1 12.2 7")], review: () => [C({ fill: "currentColor" })],
    pass: () => [C(), line("M4.6 7.2 6.3 9l3.2-3.8")], fail: () => [C(), line("M5.2 5.2l3.6 3.6M8.8 5.2 5.2 8.8")], stuck: () => [h("rect", { x: 1.8, y: 1.8, width: 10.4, height: 10.4, rx: 1.5, fill: "currentColor" }), h("path", { d: "M4.4 7h5.2", stroke: "var(--bg)", "stroke-width": 1.8, "stroke-linecap": "round" })]
  };
  SD.glyph = (key) => h("svg", { viewBox: "0 0 14 14", width: 14, height: 14, "aria-hidden": "true" }, (G[key] || G.short)());
  SD.st = (key, text) => h("span", { class: "st " + key, title: (SD.STATE[key] || {}).hint }, SD.glyph(key), text === undefined ? (SD.STATE[key] || {}).label : text);

  /* why：按不下去的時候，滑過去看得到原因；手機點了會跳出來講 */
  SD.btn = (label, onclick, o = {}) => h("button", { type: "button", key: o.key, class: [o.pri && "pri", o.bare && "bare", o.txt && "txt", !label && "ico", o.cls].filter(Boolean).join(" ") || null, title: o.why || o.title || null, "aria-label": label ? null : o.title, "aria-pressed": o.on === undefined ? null : String(!!o.on), "aria-disabled": o.why ? "true" : null, disabled: !!o.off, style: o.why ? { opacity: 0.5 } : null, onclick: (e) => (o.why ? SD.say(o.why) : onclick && onclick(e)) }, o.icon && SD.icon(o.icon), label);
  SD.seg = (value, list, pick, o = {}) => h("div", { class: "seg", role: "group", "aria-label": o.label || null }, list.map((x) => SD.btn(x.label, () => pick(x.key), { on: x.key === value, title: x.hint, key: x.key })));
  SD.field = (label, control, hint) => h("label", { class: "field" }, h("span", null, label), control, hint && h("small", null, hint));
  /* 清單裡有寫 group 的，照組分開列 */
  const opts = (list) => [...new Set(list.map((x) => x.group || ""))].flatMap((g) => { const l = list.filter((x) => (x.group || "") === g).map((x) => h("option", { value: x.key }, x.label)); return g ? [h("optgroup", { label: g, key: "g" + g }, l)] : l; });
  SD.pickOne = (value, list, pick, o = {}) => h("select", { value: value || "", onchange: (e) => pick(e.target.value), "aria-label": o.label || null, title: o.title || null, disabled: !!o.off }, o.none !== undefined && h("option", { value: "" }, o.none), opts(list));
  SD.text = (value, set, o = {}) => h(o.area ? "textarea" : "input", { type: o.area ? null : "text", value: value || "", rows: o.area || null, placeholder: o.place || null, "aria-label": o.label || null, oninput: (e) => set(e.target.value), spellcheck: "false", autocomplete: "off", ...(o.more || {}) });
  SD.num = (value, set, o = {}) => h("input", { type: "number", value: value === null || value === undefined ? "" : value, min: o.min, max: o.max, step: o.step || 1, "aria-label": o.label || null, onchange: (e) => { const x = parseFloat(e.target.value), v = Number.isNaN(x) ? x : Math.min(o.max === undefined ? 1e9 : o.max, Math.max(o.min === undefined ? -1e9 : o.min, x)); e.target.value = Number.isNaN(v) ? (value === null || value === undefined ? "" : value) : v; if (!Number.isNaN(v)) set(v); } });
  SD.tick = (on, set, label) => h("label", { class: "tick" }, h("input", { type: "checkbox", checked: on, onchange: (e) => set(e.target.checked) }), label && h("span", null, label));
  SD.pic = (src, o = {}) => (src === null ? h("div", { class: "pic none " + (o.cls || ""), style: o.style }, o.none || "") : h("div", { class: "pic " + (o.cls || ""), style: o.style }, src && h("img", { src, alt: o.alt || "", draggable: "false", decoding: "async" }), o.tag && h("span", { class: "tag" }, o.tag)));

  /* 只改這一場。寫戲和聽聲音都用它 */
  SD.editScene = (label, f, key) => SD.edit(label, (film) => f(film.scenes.find((s) => s.id === SD.scene().id)), key);
  SD.sceneName = (s) => h("input", { type: "text", value: s.title, placeholder: "這場叫什麼", "aria-label": "場次名稱", class: "name", style: `width:${Math.max(5.6, (s.title || "").length + 1)}em`, oninput: (e) => SD.editScene("改場名", (sc) => { sc.title = e.target.value; }, "title" + s.id) });

  /* ---------- 對話框：原生 dialog，Esc 可以關。stay 的一定要選一個才會關（兩個版本要留哪份） ---------- */
  SD.ask = (make, stay, cls) => { A.dialog = make; A.stay = !!stay; A.dlg = cls || null; SD.draw(); };      /* cls：整個畫面那種（看分鏡）才給 */
  SD.shut = () => { A.dialog = null; A.stay = false; SD.draw(); };
  SD.dialogs = () => A.dialog && h("dialog", { key: "dlg", class: A.dlg || null, ref: (el) => queueMicrotask(() => { if (el.isConnected && !el.open) el.showModal(); }), oncancel: (e) => { if (A.stay) e.preventDefault(); }, onclose: (e) => { if (!A.dialog) return; if (A.stay) e.target.showModal(); else SD.shut(); }, onclick: (e) => { if (e.target.tagName === "DIALOG" && !A.stay) SD.shut(); } }, h("div", { class: "in", tabindex: -1, autofocus: true }, A.dialog()));

  /* iPhone、iPad。iPad 會說自己是 Mac，要再看有沒有觸控。pinned：從主畫面的圖示打開的 */
  SD.apple = /iP(hone|ad|od)/.test(navigator.userAgent) || (/^Mac/.test(navigator.platform) && navigator.maxTouchPoints > 1);
  SD.pinned = SD.apple && navigator.standalone === true;
  /* 選檔案那顆要掛在頁面上，也要抓在手上，不然 Safari 會趁你在挑的時候把它清掉，挑完沒反應（WebKit 201289） */
  let picker = null;
  SD.file = (accept, many, got) => { if (picker) picker.remove(); const i = (picker = document.createElement("input")); i.type = "file"; i.hidden = true; i.accept = accept; i.multiple = many; i.onchange = () => { i.remove(); if (i.files.length) got([...i.files]); }; document.body.append(i); i.click(); };
  /* 預覽頁是放在別人的框框裡，瀏覽器不給下載、不給錄音，也連不到家裡 */
  SD.preview = (() => { try { return window.self !== window.top; } catch (e) { return true; } })();
  /* iPhone 從主畫面圖示按下載，會沒反應，或卡在一個回不來的畫面（WebKit 275288、290847），所以 iPhone、iPad 改走「分享」。
     分享要在手指按下去的當下才叫得出來，檔案準備好之後得再按一次 */
  SD.save = (blob, name) => {
    if (SD.preview) return SD.say("這是預覽頁，不能下載檔案。放到正式網址之後才能匯出。");
    const file = SD.apple && navigator.canShare ? new File([blob], name, { type: blob.type }) : null, film = /^video/.test(blob.type);
    if (file && navigator.canShare({ files: [file] })) return SD.ask(() => [h("h2", null, "準備好了"), h("p", null, film ? "按「存起來」，再選「儲存影片」，就會在相簿裡。" : "按「存起來」，再選「儲存到檔案」。"), h("div", { class: "acts" }, SD.btn("不要", SD.shut), SD.btn("存起來", () => navigator.share({ files: [file] }).then(SD.shut, (e) => { if (e.name !== "AbortError") SD.say("沒有存成，再按一次"); }), { pri: true }))]);
    const a = document.createElement("a"), u = URL.createObjectURL(blob); a.href = u; a.download = name; document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(u), 4000);
  };
  SD.guard = (p) => Promise.resolve(p).catch((e) => SD.say(e && e.message ? e.message : "沒有成功，再試一次"));

  /* 拖曳：滑鼠和手指同一套 */
  SD.drag = (e, move, end) => {
    if (e.button) return;
    e.preventDefault(); e.stopPropagation();
    const x0 = e.clientX, y0 = e.clientY, id = e.pointerId; let moved = false;
    const go = (v) => { if (v.pointerId !== id) return; if (!moved && Math.hypot(v.clientX - x0, v.clientY - y0) < 3) return; moved = true; move(v.clientX - x0, v.clientY - y0, v); };
    const up = (v) => { if (v.pointerId !== id) return; window.removeEventListener("pointermove", go); window.removeEventListener("pointerup", up); window.removeEventListener("pointercancel", up); if (end) end(moved, v); };
    window.addEventListener("pointermove", go); window.addEventListener("pointerup", up); window.addEventListener("pointercancel", up);
  };
  /* 數字真的變了才滾一下；剛打開不滾 */
  SD.digits = (v) => h("span", { class: "digits", ref: (el) => setTimeout(() => el.classList.add("live"), 300) }, [...String(v)].map((c, i, all) => h("span", { key: all.length - i + c }, c)));
  SD.takeName = (id) => "第 " + parseInt(id.slice(-2), 10) + " 支";
  SD.mins = (m) => (m < 1 ? "不到 1 分鐘" : m < 60 ? Math.round(m) + " 分鐘" : Math.floor(m / 60) + " 小時" + (Math.round(m % 60) ? " " + Math.round(m % 60) + " 分" : ""));
  SD.stillMin = (j) => { const k = j && j.rough ? "rough" : "still"; return A.home[k] || SD.R.guess_minutes[k]; }; /* 出一張靜圖幾分鐘：你電腦出過就照紀錄，沒有才粗估。看構圖的另外記 */
  SD.clock = (start, add) => { const [a, b] = start.split(":").map(Number), t = (a * 60 + b + Math.round(add)) % 1440; return String(Math.floor(t / 60)).padStart(2, "0") + ":" + String(t % 60).padStart(2, "0"); };
})();
