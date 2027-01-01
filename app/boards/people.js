/* 選角：身高排排站，點進去看三視圖、表情、服裝。服裝庫和場景也放這裡。 */
(() => {
  const SD = window.SD, h = SD.h, A = SD.app, R = SD.R;
  const SORT = [{ key: "height", label: "身高" }, { key: "id", label: "編號" }, { key: "age", label: "年齡" }];
  const sorted = () => { const k = A.ui.sort || "height"; return [...A.lib.people].sort((a, b) => (k === "id" ? (a.id < b.id ? -1 : 1) : (a[k] || 0) - (b[k] || 0) || (a.id < b.id ? -1 : 1))); };
  const me = () => A.lib.people.find((p) => p.id === A.ui.person) || A.lib.people[0];
  /* who：要等一下才好的事（錄音、傳圖）要講明是誰，不然中途換了人會放錯 */
  const put = (label, f, key, who = A.ui.person) => SD.editLib(label, (lib) => { const p = lib.people.find((x) => x.id === who); if (p) f(p); }, key ? key + who : "");
  const say = (v) => (v <= -1.25 ? 0 : v < -0.4 ? 1 : v <= 0.4 ? 2 : v < 1.25 ? 3 : 4);

  /* 兩個人的體型有多像：身高差 3 公分以內，而且每一條體型都差不多，就提醒。身材定案的人不提醒，已經沒有東西好調 */
  const alike = (a, b) => { if (Math.abs((a.height || 0) - (b.height || 0)) > 3) return false; let d = 0; for (const x of R.build) d += Math.pow((a.build[x.key] || 0) - (b.build[x.key] || 0), 2); return Math.sqrt(d) < 1.05; };
  const kindOf = (p) => (R.bodies.find((t) => t.sex === (p.sex || "F") && SD.buildOf(p).every((b) => Math.abs((p.build[b.key] || 0) - (t.build[b.key] || 0)) < 0.01)) || {}).key;
  const twins = (p) => A.lib.people.filter((q) => q !== p && q.sex === p.sex && alike(p, q));
  /* 身材定死的三樣：身高、哪一種體型、胸圍等級。等級 1 小到 5 大，切法跟寫給模型的句子一樣（home/prompt.py 的 shape）。男生沒有胸部那一條，照骨架粗細算 */
  const CHEST = ["小", "偏小", "中等", "偏大", "大"], chest = (p) => { const v = p.build[p.sex === "M" ? "frame" : "bust"] || 0; return v <= -0.9 ? 1 : v < -0.4 ? 2 : v <= 0.4 ? 3 : v < 1.5 ? 4 : 5; };
  const bodyLine = (p) => { const t = R.bodies.find((x) => x.key === kindOf(p) && x.sex === (p.sex || "F")); return [p.height && p.height + " 公分", t ? t.label : SD.buildOf(p).some((b) => p.build[b.key]) ? "體型單獨調過" : "", `胸圍等級 ${chest(p)}（${CHEST[chest(p) - 1]}）`]; };

  /* 灰模。新的還沒畫好就先留著上一張，拉滑桿才不會閃；一次只排一張，拉得快也不會越積越多 */
  const shown = new Map(), figure = (p, h, tall, yaw) => {
    const k = [p.id, h, yaw].join(), f = shown.get(k) || { src: "", wait: null };
    shown.set(k, f);
    if (f.wait) { const s = f.wait(); if (!s) return f.src; f.src = s; f.wait = null; }
    const now = { ...p, build: { ...p.build } }, ask = () => SD.mannequin(now, h, tall, yaw), s = ask();
    if (s) f.src = s; else f.wait = ask;
    return f.src;
  };
  const lineup = (list) => {
    const heads = list.some(headOf), foot = (heads ? 104 : 38) + (list.some((p) => p.name.length > 5 || p.alias) ? 14 : 0) + (list.some((p) => (p.alias || "").length > 5) ? 14 : 0), H = SD.small() ? 210 : 240, lo = 0, hi = 200, y = (cm) => ((cm - lo) / (hi - lo)) * H, marks = [150, 160, 170, 180, 190];
    return h("div", { class: "lineup", style: `--foot:${foot}px` }, h("div", { class: "lineup-in" }, marks.map((m) => h("div", { key: "m" + m, class: "cm", style: `bottom:${foot + y(m)}px` }, (!SD.small() || m % 20 === 10) && h("span", null, m))),
      list.map((p) => h("button", { type: "button", key: p.id, "aria-pressed": String(p.id === A.ui.person), title: `${SD.tagOf(p)} ${p.height} 公分`, onclick: () => SD.go({ person: p.id, sheet: false }) }, h("img", { class: "fig", src: figure(p, H * 2), alt: "", draggable: "false" }), h("div", { class: "id" }, headOf(p) ? SD.pic(SD.url(headOf(p), 160), { alt: p.name + "的臉" }) : heads && h("div", { class: "pic none" }, "沒有臉"), h("span", { class: "dim" }, p.height || "沒填"), h("span", { class: "nm" }, p.name), p.alias && h("span", { class: "nm dim" }, p.alias))))));
  };
  const headOf = (p) => p.img.anchor_head || p.img.anchor_face || p.img.face_front;
  /* 認臉的那張太小，放大會糊：講出來。可以換大張的，也可以請機器照它出一張大的，像不像由他挑 */
  const tiny = (p) => { const m = A.media.get(headOf(p)); return m && m.w && Math.min(m.w, m.h) < 512 ? m : null; };
  const pictures = (p) => {
    const groups = [...new Set(R.views.filter((v) => !v.look || p.img[v.key]).map((v) => v.group))];
    return h("div", { class: "groups" }, groups.map((g) => h("div", { key: g, class: "col" }, h("h3", null, g), h("div", { class: "views" }, R.views.filter((v) => v.group === g).map((v) => {
      const id = p.img[v.key], up = () => SD.file("image/*", false, ([f]) => SD.guard(SD.addPicture(p.id, f, { view: v.key }).then((m) => put("換" + v.label, (x) => { x.img[v.key] = m; }, "", p.id))));
      return h("figure", { key: v.key }, id ? h("div", { onclick: () => SD.look(id, v.label) }, SD.pic(SD.url(id, 400), { alt: v.label })) : h("button", { type: "button", class: "pic none", style: "width:100%;height:auto;aspect-ratio:3/4", onclick: up }, "放圖"), h("figcaption", null, h("div", null, v.label), h("div", { class: "row g12" }, id && SD.btn("換圖", up, { txt: true, cls: "sm" }), (v.group !== "錨點" || (v.key === "anchor_head" && headOf(p) && (!id || tiny(p)))) && !v.look && (waiting(p, v.key) ? h("span", { class: "dim" }, "出圖中") : SD.btn("機器出", () => ask(p, v), { txt: true, cls: "sm" })))));
    })))));
  };

  /* ---------- 在本地重新出：他的臉＋灰模的體型，出 4 張給你挑 ---------- */
  const viewOf = (k) => R.views.find((v) => v.key === k) || { key: k, label: "衣服狀態" };
  const waiting = (p, view) => A.jobs.some((j) => j.kind === "still" && j.person === p.id && j.view === view && (j.state === "queued" || j.state === "running"));
  const cands = (p, view) => SD.mediaOf(p.id, "still").filter((m) => /_S\d+$/.test(m.id) && (!view || m.view === view));
  /* 出好圖主機會比一次臉（home/heads.py），不像的多放一張修過的：貼核准的照片，貼不了就把頭放大重畫。m.like 是各人幾分，m.face 是修之前那張，m.why 是為什麼修不了，m.drawn 是頭重畫過的人，m.moved 是眼神、嘴巴或頭的方向變了的人，m.kept 是從他自己的照片開始畫，哪裡沒有動（home/prompt.py 的 keeps），這種不修臉；m.off 是分數比他自己那張照片少很多的人，那張照片幾分。挑首尾幀那頁也用這兩個 */
  const twin = (m, all) => m.face ? all.find((x) => x.id === m.face) : all.find((x) => x.face === m.id);
  SD.faceTag = (m, all) => (m.face ? (m.drawn ? "頭重畫過" : "臉換回本人") : m.off ? "頭畫壞了" : m.kept ? "" : m.why || twin(m, all) ? "臉不像" : "");
  SD.faceSay = (m, all) => {
    const name = (id) => (A.lib.people.find((x) => x.id === id) || { name: id }).name, ids = Object.keys(m.like || {}), was = m.face && (twin(m, all) || {}).like, mark = (v) => Math.round(v * 100) + " 分";
    const drew = m.drawn || [], stuck = m.face ? ids.filter((id) => !drew.includes(id) && !(was && was[id] === m.like[id])) : [], whose = (id) => (ids.length > 1 ? name(id) + "的" : "");
    return [...(m.slack || []).map((id) => `${name(id)}的身材沒推成：參考圖上認不出人站在哪裡，這張的身材不準。`), ...(m.kept && !m.face ? [{ head: "臉、頭髮、站法和背景就是他自己的那張照片，只有衣服是畫的。", face: "臉、站法和背景就是他自己的那張照片，頭髮、頭上戴的和衣服是畫的。", pose: "站法和背景就是他自己的那張照片，頭和衣服是畫的。" }[m.kept]] : []), ...Object.keys(m.off || {}).map((id) => `可是分數比那張照片少 ${Math.round((m.off[id] - ((m.like || {})[id] || 0)) * 100)} 分，額頭、頭髮那邊可能畫壞了，放大看一下。`), ...stuck.map((id) => `${whose(id)}臉是從核准的照片貼回去的，身體、頭髮、衣服是機器畫的。`), ...drew.map((id) => `${whose(id)}頭是照核准的照片放大重畫的，身體和衣服沒有動。`), ...(m.moved || []).map((id) => `${whose(id)}眼神、嘴巴或頭的方向跟原本那張不一樣，看一下合不合。`), ...Object.entries(m.why || {}).map(([id, t]) => `${name(id)}的臉不像，修不了：${t}。`),
      ids.length > 0 && "跟核准的臉比，" + ids.map((id) => `${ids.length > 1 ? name(id) + " " : ""}${mark(m.like[id])}${was && was[id] !== undefined && was[id] !== m.like[id] ? `（原本 ${mark(was[id])}）` : (m.off || {})[id] ? `（那張照片 ${mark(m.off[id])}）` : ""}`).join("，") + "。"].filter(Boolean).join("");
  };
  /* 他有這個角度的全身照，主機就從那張開始畫、只換下巴以下（home/dress.py），用不到灰模。附著是備用的：照片上認不出人站在哪裡，才整張從頭畫，站法和大小照灰模。
     只寫一句的衣服狀態不能附，會把灰模一起畫進去（考過） */
  const order = async (p, view, text = "", wear = "") => {
    const layout = view.startsWith("view_") ? view : wear && "view_front";
    SD.addJob("still", { person: p.id, view, count: 4, ...(text ? { text } : {}), ...(wear ? { wear } : {}), ...(layout ? { layout: await SD.bodyPicture(p, layout) } : {}) }); A.ui.view = view;
  };
  const told = () => SD.say(SD.home && SD.home.on() ? "排進去了，出好會放在下面讓你挑" : "記下來了，電腦接上後會先出 4 張給你挑");
  const ask = (p, v) => {
    if (!headOf(p)) return SD.say("先放頭部錨點，不然出來會是另一個人");
    if ((v.key === "view_side" || v.key === "view_back") && !p.local) return SD.say("先出全身正面、挑一張。側面和背面會照那張的身材和衣服");
    if (v.key === "outfit" && !p.img.view_front) return SD.say("先有全身正面，才出得了衣服狀態");
    if (v.group !== "表情" && v.key !== "outfit") return SD.guard(order(p, v.key).then(told));
    let text = v.say || "";
    const go = () => { if (!text.trim()) return SD.say(v.key === "outfit" ? "先寫衣服現在是什麼樣子" : "先寫要什麼表情"); SD.shut(); SD.guard(order(p, v.key, text.trim()).then(told)); };
    SD.ask(() => [h("h2", null, v.key === "outfit" ? "出一種衣服狀態" : "出" + v.label), SD.field(v.key === "outfit" ? "衣服現在是什麼樣子" : "什麼表情", SD.text(text, (t) => { text = t; }, { area: 2, place: v.key === "outfit" ? "例：外套從兩邊肩膀滑下來，卡在手肘，肩膀和上手臂露出裡面的長袖白襯衫" : "例：嘴角往下，眼睛看旁邊" }), v.key === "outfit" ? "照全身正面那張去改，臉和站法不動。要寫看得到的樣子：衣服現在在哪裡、哪裡露出什麼。只寫「脫到一半」，它會畫成捲袖子。" : "寫臉上看得到的，不要寫心情的形容詞。"), h("div", { class: "acts" }, SD.btn("出 4 張", go, { pri: true }), SD.btn("先不要", SD.shut))]);
  };
  /* 照片上是什麼身材（shots：圖 → 體型）。機器的身材是照圖抄的，照片跟現在的設定不一樣，出圖前會先推過去（home/prompt.py 的 theirs），要知道從哪裡推起。
     沒記的：定案的人當作就是現在這樣，沒定案的是雲端那種一般身材。所以動體型、改定案之前先記下來 */
  const BODIES = ["view_front", "view_side", "view_back"], shots = (x) => [...BODIES.map((k) => (x.img || {})[k]), ...(x.outfits || []).map((o) => o.id)].filter(Boolean);
  const settle = (x, as = x.build) => { x.shots = Object.fromEntries(shots(x).map((id) => [id, (x.shots || {})[id] || { ...as }])); };
  const reshape = (x, build) => { if (x.local) settle(x); x.build = build; };
  const stale = (p) => { const b = p.local && (p.shots || {})[p.img.view_front]; return !!b && SD.buildOf(p).some((k) => Math.abs((b[k.key] || 0) - (p.build[k.key] || 0)) > 0.01); };
  const took = (x, m) => { x.shots = { ...x.shots, [m.id]: { ...(m.build || x.build) } }; };
  const use = (p, m) => {
    if (m.view === "outfit") put("加衣服", (x) => { took(x, m); x.outfits = x.outfits || []; if (!x.outfits.some((o) => o.id === m.id)) x.outfits.push({ id: m.id, name: m.label || "衣服", ...(m.wear ? { wear: m.wear } : {}) }); }, "", p.id);
    else put("換" + viewOf(m.view).label, (x) => { if (m.view === "view_front") { if (!x.local) settle(x, {}); x.local = true; } if (BODIES.includes(m.view)) took(x, m); x.img[m.view] = m.id; }, "", p.id);
    SD.say(m.view === "outfit" ? "加進衣服狀態了" : m.view === "view_front" ? "換好了。接著出側面和背面，身材和衣服會照這張" : viewOf(m.view).label + "換好了");
  };
  const used = (p, m) => p.img[m.view] === m.id || (p.outfits || []).some((o) => o.id === m.id);
  /* 拿來比對的臉要同一個角度才看得出像不像：頭部錨點常常是側著的。沒有那個角度、或候選就是那張，才用頭部錨點 */
  const facing = (p, m) => { const k = { view_side: "face_side", face_side: "face_side", face_3q: "face_3q" }[m.view] || "face_front", id = p.img[k]; return id && id !== m.id ? [id, viewOf(k).label] : [headOf(p), "頭部錨點"]; };
  /* 放大跟他的臉、體型灰模並排看：是不是同一個人、身材有沒有跑掉 */
  const compare = (who, id) => SD.ask(() => {
    const p = A.lib.people.find((x) => x.id === who), one = A.media.get(id), list = p && one ? cands(p, one.view) : [], k = list.findIndex((m) => m.id === id);
    if (k < 0) return [h("p", null, "這張圖不在了"), SD.btn("關掉", SD.shut)];
    const m = list[k], other = twin(m, list), [face, said] = facing(p, m), suit = m.wear && ward().find((w) => w.id === m.wear), step = (d) => { id = list[(k + d + list.length) % list.length].id; SD.draw(); }, full = /^view_|^outfit$/.test(m.view), yaw = { view_side: 270, view_back: 0 }[m.view];
    return [h("div", { class: "row" }, h("h2", { class: "grow" }, viewOf(m.view).label), h("span", { class: "dim" }, `${k + 1} / ${list.length}`)), m.label && h("p", { class: "dim" }, m.label), SD.faceSay(m, list) && h("p", { class: "dim" }, SD.faceSay(m, list)),
      h("div", { class: "beside" }, h("div", { class: "col g4" }, SD.pic(SD.url(face, 400), { alt: said }), h("span", { class: "sm dim" }, said), suit && suit.img ? SD.pic(SD.url(suit.img, 400), { alt: "要穿的那套" }) : full && h("div", { class: "pic body" }, h("img", { src: SD.mannequin(p, 440, 2.05, yaw), alt: "體型灰模" })), full && h("span", { class: "sm dim" }, suit && suit.img ? "要穿的那套" : "你設定的體型")), SD.pic(SD.url(m.id, 900), { alt: "候選", cls: "cand" })),
      h("div", { class: "acts" }, used(p, m) ? h("span", { class: "dim grow" }, "現在用的就是這張") : SD.btn(m.view === "outfit" ? "加進衣服狀態" : "用這張", () => { use(p, m); SD.shut(); }, { pri: true }), other && SD.btn(m.face ? "看原本的" : "看修過的", () => { id = other.id; SD.draw(); }), SD.btn("上一張", () => step(-1), { off: list.length < 2 }), SD.btn("下一張", () => step(1), { off: list.length < 2 }), SD.btn("關掉", SD.shut))];
  });
  /* 剛匯入的時候一位一位按太慢：有臉、還沒重新選角、也還沒出過的，一次排進去 */
  const rest = () => A.lib.people.filter((p) => headOf(p) && !p.local && !cands(p, "view_front").length && !waiting(p, "view_front"));
  /* 合在一起的時候，同一個人兩邊寫的不一樣：列出來讓他選 */
  SD.askUnlike = (list, that, here) => list.length && SD.ask(() => [h("h2", null, `${list.length} 位的設定，兩邊不一樣`), h("p", { class: "dim" }, `現在用的是${here}。要換成${that}嗎？只換下面寫到的，換了可以復原。`),
    h("div", { class: "col" }, list.map((x) => h("p", { key: x.id }, x.name + "：" + x.what.map((w) => (w === "身高" ? `身高 ${x.set.height}` : w)).join("、")))),
    h("div", { class: "acts" }, SD.btn("換成" + that, () => { SD.editLib("換成" + that + "設定", (lib) => { for (const x of list) Object.assign(lib.people.find((p) => p.id === x.id) || {}, JSON.parse(JSON.stringify(x.set))); }); SD.shut(); SD.say("換好了", { label: "復原", run: SD.undo }); }, { pri: true }), SD.btn("留著" + here, SD.shut))], true);
  /* 體型都還沒調的人，灰模全部一樣。給一組建議：畫出來給他看，不要的點掉，按了才套用 */
  const offer = () => {
    const plan = SD.spread(A.lib.people), list = sorted().filter((p) => plan[p.id]), off = new Set();
    SD.ask(() => [h("h2", null, "建議的身材"), h("p", { class: "dim" }, "身高差不多的人，盡量配不一樣的身材。不要的點掉。套用之後每一條滑桿都還能改，也可以復原。"),
      h("div", { class: "views types" }, list.map((p) => h("button", { type: "button", key: p.id, class: "slot", "aria-pressed": String(!off.has(p.id)), onclick: () => { if (!off.delete(p.id)) off.add(p.id); SD.draw(); } }, h("div", { class: "pic" }, h("img", { src: SD.mannequin({ ...p, build: plan[p.id].build }, 440, 1.9), alt: "" })), h("span", null, SD.tagOf(p)), h("span", { class: "dim sm" }, (p.height ? p.height + "，" : "") + plan[p.id].label)))),
      h("div", { class: "acts" }, SD.btn(`套用這 ${list.length - off.size} 位`, () => { SD.editLib("套用建議的身材", (lib) => { for (const p of lib.people) if (plan[p.id] && !off.has(p.id)) p.build = { ...plan[p.id].build }; }); SD.shut(); SD.say("套用了，還是可以一個一個改", { label: "復原", run: SD.undo }); }, { pri: true, off: off.size === list.length }), SD.btn("先不要", SD.shut))]);
  };
  const same = () => { const n = A.lib.people.filter(SD.plain).length; return n > 2 && h("div", { class: "row wrap pad note" }, h("p", { class: "grow" }, `${n} 位的體型一條都還沒調，出來會像同一個模子。`), SD.btn("看建議的身材", offer)); };
  const bulk = () => { const l = rest(); return l.length > 1 && h("div", { class: "row wrap pad note" }, h("p", { class: "grow" }, `還有 ${l.length} 位的身材沒定案。`, h("span", { class: "dim sm" }, ` 每位 4 張，全部大概 ${SD.mins(l.length * 4 * SD.stillMin())}，你沒在用顯示卡的時候才出。`)), SD.btn(`${l.length} 位都出全身`, () => SD.guard((async () => { for (const p of l) await order(p, "view_front"); told(); })()))); };
  const tray = (p) => {
    const keys = [...new Set(cands(p).map((m) => m.view))], at = keys.includes(A.ui.view) ? A.ui.view : keys[keys.length - 1];
    return keys.length > 0 && h("div", { class: "col" }, h("div", { class: "row wrap" }, h("h3", null, "機器出的候選"), keys.length > 1 ? SD.pickOne(at, keys.map((k) => ({ key: k, label: `${viewOf(k).label}（${cands(p, k).length}）` })), (v) => SD.go({ view: v }), { label: "看哪一種" }) : h("span", { class: "dim" }, viewOf(at).label), h("span", { class: "dim sm" }, "點一張放大來比，再決定要不要用")),
      h("div", { class: "views" }, cands(p, at).map((m) => h("button", { type: "button", key: m.id, class: "slot", "aria-pressed": String(used(p, m)), title: m.id, onclick: () => compare(p.id, m.id) }, SD.pic(SD.url(m.id, 400), { alt: "候選", tag: [used(p, m) && "用這張", SD.faceTag(m, cands(p, at))].filter(Boolean).join("，") })))));
  };
  SD.look = (id, name) => { const src = SD.url(id, 900); SD.ask(() => [h("img", { src, alt: name, style: "max-width:100%;max-height:72dvh;margin:0 auto;object-fit:contain" }), h("div", { class: "row" }, h("span", { class: "grow dim" }, name + " " + id), SD.btn("關掉", SD.shut))]); };

  /* ---------- 服裝庫：一套一張圖，誰都能挑去穿 ---------- */
  const ward = () => A.lib.wardrobe || [];
  const suitOf = (p) => p.dress && ward().find((w) => w.id === p.dress);
  /* 一排分類，點了只看那一類。衣服都沒有分類的時候整排不出現 */
  const inside = (w, g) => !g || (g === "-" ? !w.group : w.group === g);
  const kinds = (list, at, set) => { const l = [["", "全部"], ...SD.groups().map((g) => [g, g]), ["-", "其他"]].map(([g, t]) => [g, t, list.filter((w) => inside(w, g)).length]).filter(([g, , n]) => !g || n); return SD.groups().length > 0 && h("div", { class: "row wrap kinds", role: "group", "aria-label": "哪一類" }, l.map(([g, t, n]) => SD.btn(`${t} ${n}`, () => set(g), { key: g || "all", on: g === at }))); };
  const dress = (p, w) => {
    if (!p.local) { put("換衣服", (x) => { x.dress = w.id; x.wear = w.text || w.name; }, "", p.id); return SD.say(`${p.name}換成「${w.name}」，出全身的時候會穿這套`, { label: "復原", run: SD.undo }); }
    if (!p.img.view_front) return SD.say("先有全身正面，才換得了衣服");
    SD.guard(order(p, "outfit", "", w.id).then(told));
  };
  const rack = (list, on, pick) => h("div", { class: "views tall" }, list.map((w) => h("button", { type: "button", key: w.id, class: "slot", "aria-pressed": String(on === w.id), title: w.name, onclick: () => pick(w) }, SD.pic(w.img ? SD.url(w.img, 400) : null, { alt: w.name, none: "沒有圖" }), h("span", { class: "sm" }, w.name))));
  /* 挑一套：選角挑他平常穿的，分鏡挑這一場穿的。at 是先開哪一類 */
  const pickSuit = (who, say, at, now, pick) => { let all = false; SD.ask(() => {
    const p = SD.who(who), list = ward().filter((w) => all || !w.sex || !p || w.sex === p.sex), g = list.some((w) => inside(w, at)) ? at : "";
    return p && [h("h2", null, "挑一套給" + SD.tagOf(p)), h("p", { class: "dim" }, say), kinds(list, g, (v) => { at = A.ui.wkind = v; SD.draw(); }),
      list.length ? rack(list.filter((w) => inside(w, g)), now, (w) => { SD.shut(); pick(w); }) : h("p", null, ward().length ? "服裝庫裡沒有這個人能穿的。勾「男裝女裝都看」就看得到全部。" : "服裝庫裡還沒有衣服。到「服裝庫」加幾張，或等電腦接上後跟角色一起匯入。"),
      h("div", { class: "acts" }, SD.tick(all, (v) => { all = v; SD.draw(); }, "男裝女裝都看"), SD.btn("關掉", SD.shut))];
  }); };
  const dressing = (p) => pickSuit(p.id, p.local ? "機器照這個人定案的身材換上去，出 4 張給你選。" : "只是先穿上，之後隨時能換。出全身的時候照這套穿。", A.ui.wkind || "", p.dress, (w) => dress(p, w));

  /* ---------- 分鏡：這一場從頭到尾穿哪一套。只記在這一場，選角那邊的不動 ---------- */
  const wearIn = (p, id) => {
    SD.editScene(id ? "換這場的衣服" : "這場照選角那邊穿", (sc) => {
      const was = sc.cuts.map((x) => SD.ladder.guess(sc, x, "body", A.lib)), to = { ...(sc.wear || {}), [p.id]: id };
      if (!id) delete to[p.id];
      sc.wear = to;
      /* 全身參考圖原本是自動帶的，就換成穿這套的那張；他自己另外選的不動 */
      sc.cuts.forEach((x, k) => { if (x.refs.body && x.refs.body === was[k]) x.refs.body = SD.ladder.guess(sc, x, "body", A.lib); });
    });
    SD.say(id ? `${p.name}這場穿「${SD.suit(id).name}」` : `${p.name}這場照選角那邊的穿`, { label: "復原", run: SD.undo });
  };
  SD.dressIn = (p, at) => { const s = SD.scene(); pickSuit(p.id, "整場都穿這套，別場和選角那邊的不動。只抄衣服，臉和身材還是這個人的。", at || SD.groupAt(SD.placeOf(s)) || A.ui.wkind || "", SD.wornBy(s, p.id), (w) => wearIn(p, w.id)); };
  /* 身材定案的人，換一套要先有穿著它的定裝照，整場才會是同一件 */
  const fitted = (p, w) => {
    if (!p.local || (p.outfits || []).some((o) => o.wear === w.id)) return null;
    const mine = (x) => x.wear === w.id, busy = A.jobs.some((j) => j.kind === "still" && j.person === p.id && j.view === "outfit" && mine(j) && ["queued", "running"].includes(j.state)), done = cands(p, "outfit").some(mine);
    return h("p", { class: "sm dim" }, done ? "定裝照出好了。" : busy ? "定裝照排著，出好會在選角板讓你挑。" : "還沒有穿這套的定裝照。先出一張挑好，整場才會是同一件。", done ? SD.btn("去挑", () => SD.go({ board: "people", tab: "people", person: p.id, view: "outfit" }), { txt: true }) : !busy && SD.btn("出 4 張", () => { SD.addJob("still", { person: p.id, view: "outfit", count: 4, wear: w.id }); told(); }, { txt: true }));
  };
  SD.wearPick = (s) => {
    const who = [...new Set(s.cuts.flatMap((c) => c.who))].map(SD.who).filter(Boolean), g = SD.groupAt(SD.placeOf(s)), none = g && !who.some((p) => (SD.suit(SD.wornBy(s, p.id)) || {}).group === g);
    const late = s.cuts.filter((c, i) => /衣服/.test(SD.oldPics(s, i))).map((c) => c.id);
    return ward().length > 0 && who.length > 0 && h("div", { class: "field wears", key: "wears" }, h("span", null, "衣服（整場）"), who.map((p) => {
      const w = SD.suit((s.wear || {})[p.id]), own = suitOf(p);
      return h("div", { key: p.id, class: "col g4" }, h("div", { class: "row" }, w && w.img && h("button", { type: "button", class: "bare thumb", title: "放大看", onclick: () => SD.look(w.img, w.name) }, SD.pic(SD.url(w.img, 200), { alt: w.name })),
        h("div", { class: "grow" }, h("div", null, SD.tagOf(p)), h("div", { class: "sm " + (w ? "" : "dim") }, w ? w.name : "照選角那邊的" + (own ? "：" + own.name : ""))),
        SD.btn("換", () => SD.dressIn(p), { title: "從服裝庫挑一套，只有這一場穿" }), w && SD.btn("", () => wearIn(p, ""), { icon: "x", bare: true, title: "這場照選角那邊的穿" })), w && fitted(p, w));
    }), none && h("small", null, `這個場景有「${g}」${ward().filter((w) => w.group === g).length} 套，按「換」會先開那一類。`),
      late.length > 0 && h("small", { class: "warn" }, `${late.join("、")} 選好的首尾幀還穿著之前那套，要重出。`, SD.btn("去重出", () => SD.go({ board: "frames", cut: late[0], sheet: false }), { txt: true })));
  };
  const wearing = (p) => { const w = suitOf(p); return h("div", { class: "col" }, h("h3", null, "穿什麼"), h("div", { class: "row top", style: "gap:12px" }, w && w.img && h("div", { class: "views tall", style: "width:92px;flex:none" }, h("div", { onclick: () => SD.look(w.img, w.name) }, SD.pic(SD.url(w.img, 400), { alt: w.name }))),
    h("div", { class: "col grow" }, h("p", null, w ? w.name : p.wear || "還沒挑"), h("p", { class: "dim sm" }, p.local ? "身材定案了。換一套的話，機器照這個身材換上去，出 4 張給你選，選好的放進下面的衣服狀態。" : "出全身的時候穿這套。只抄衣服，不抄圖上那個人的身材。"),
      h("div", { class: "row wrap" }, SD.btn("從服裝庫挑", () => dressing(p)), !p.local && w && SD.btn("不穿這套", () => put("不穿這套", (x) => { x.dress = ""; x.wear = ""; }, "", p.id), { txt: true }))))); };
  const piece = () => ward().find((w) => w.id === A.ui.wear) || ward()[0];
  const putWear = (label, f, key, id) => SD.editLib(label, (lib) => { const x = (lib.wardrobe || []).find((q) => q.id === id); if (x) f(x); }, key ? key + id : "");
  const addWear = () => SD.file("image/*", true, async (fs) => { let one = ""; for (const f of fs) { const id = SD.nextWear(A.lib); await SD.guard(SD.addPicture(id, f, { view: "wear" }).then((m) => { SD.editLib("加衣服到服裝庫", (lib) => { (lib.wardrobe = lib.wardrobe || []).push({ id, name: f.name.replace(/\.\w+$/, ""), sex: "", text: "", img: m }); }); one = one || id; })); } if (one) SD.go({ wear: one, sheet: SD.small() }); });
  const closet = () => {
    const sex = A.ui.wsex || "", all = ward().filter((w) => !sex || !w.sex || w.sex === sex), g = all.some((w) => inside(w, A.ui.wkind)) ? A.ui.wkind || "" : "", list = all.filter((w) => inside(w, g)), now = piece();
    return h("div", { class: "body", key: "closet" }, h("div", { class: "pad col", style: "gap:16px" }, h("div", { class: "row wrap" }, SD.seg(sex, [{ key: "", label: "全部" }, { key: "F", label: "女裝" }, { key: "M", label: "男裝" }], (v) => SD.go({ wsex: v }), { label: "看哪一種" }), SD.btn("加衣服", addWear, { icon: "plus" })), kinds(all, g, (v) => SD.go({ wkind: v })),
      h("p", { class: "dim" }, "誰都能挑去穿。出圖的時候只抄衣服，不抄圖上那個人的身材。自己加圖的話，裁到脖子以下，臉才不會混進去。"),
      list.length ? rack(list, now && now.id, (w) => SD.go({ wear: w.id, sheet: SD.small() })) : h("p", null, ward().length ? "這一類還沒有衣服。" : "還沒有衣服。加幾張照片，或等電腦接上後跟角色一起匯入。")));
  };
  /* 圖上那個人是什麼身材：機器照圖抄身材，所以換到別人身上之前會先推（home/body.py），要知道從哪裡推起。沒寫就是一般身材 */
  const onPic = (w) => {
    const l = R.bodies.filter((t) => t.sex === (w.sex || "F")), b = w.build || {}, has = Object.values(b).some(Boolean), at = l.find((t) => Object.keys({ ...t.build, ...b }).every((k) => Math.abs((t.build[k] || 0) - (b[k] || 0)) < 0.01));
    return SD.pickOne(has ? (at || {}).key : "-", [{ key: "-", label: "一般身材" }, ...l], (v) => putWear("改圖上那個人的身材", (x) => { if (v === "-") delete x.build; else x.build = { ...l.find((t) => t.key === v).build }; }, "", w.id), has && !at ? { none: "照表格寫的" } : {});
  };
  const pieceSide = () => {
    const w = piece(), users = w ? A.lib.people.filter((p) => p.dress === w.id) : [];
    if (!w) return h("div", { class: "insp" });
    return h("div", { class: "insp", key: w.id }, h("div", { class: "row" }, h("h2", { class: "grow" }, w.name), SD.btn("", () => { SD.editLib("拿掉衣服", (lib) => { lib.wardrobe = lib.wardrobe.filter((x) => x.id !== w.id); lib.gone = [...new Set([...(lib.gone || []), w.id])]; for (const p of lib.people) if (p.dress === w.id) p.dress = ""; }); SD.go({ wear: "", sheet: false }); SD.say("拿掉了 " + w.name, { label: "復原", run: SD.undo }); }, { icon: "trash", bare: true, title: "拿掉這一套" })),
      w.img && h("div", { class: "views tall", style: "grid-template-columns:minmax(0,160px)" }, h("div", { onclick: () => SD.look(w.img, w.name) }, SD.pic(SD.url(w.img, 600), { alt: w.name }))),
      SD.field("給誰穿", SD.pickOne("", sorted().map((p) => ({ key: p.id, label: SD.tagOf(p) + (p.dress === w.id ? "（穿著）" : "") })), (v) => { const p = A.lib.people.find((x) => x.id === v); if (p) dress(p, w); }, { none: "挑一個人" }), users.length ? "現在穿著的：" + users.map((p) => p.name).join("、") : w.from ? "原本穿在" + w.from + "身上" : ""),
      SD.field("名字", SD.text(w.name, (v) => putWear("改衣服名字", (x) => { x.name = v; }, "wname", w.id))),
      SD.field("長什麼樣子", SD.text(w.text, (v) => putWear("改衣服說明", (x) => { x.text = v; }, "wtext", w.id), { area: 3, place: "例：淺藍西裝外套、同色窄裙到膝蓋、膚色高跟鞋" }), "提示詞照這段寫。顏色、長短、布料、鞋子寫清楚會比較準。"),
      h("div", { class: "pair" }, SD.field("男裝女裝", SD.pickOne(w.sex, [{ key: "F", label: "女裝" }, { key: "M", label: "男裝" }], (v) => putWear("改男裝女裝", (x) => { x.sex = v; }, "", w.id), { none: "都可以" })),
        SD.field("分類", SD.text(w.group, (v) => putWear("改衣服分類", (x) => { x.group = v.trim(); }, "wgroup", w.id), { place: "例：制服", more: { list: "kinds" } }))), h("datalist", { id: "kinds" }, SD.groups().map((g) => h("option", { key: g, value: g }))),
      w.img && SD.field("圖上那個人的身材", onPic(w), "換到別人身上，會先把圖推成他的身材再出圖。圖上的人特別胖或特別瘦才要選，不然會胖兩次、瘦兩次。"));
  };

  const outfits = (p) => h("div", { class: "col" }, h("h3", null, "衣服狀態"), h("p", { class: "dim sm" }, "同一套衣服的每種狀態各放一張（外套穿著、脫到一半、只剩襯衫、袖子捲起來）。衣服有變化的 cut 會拿這裡的圖當參考，不讓模型自己想。"),
    h("div", { class: "views" }, (p.outfits || []).map((o, k) => h("figure", { key: o.id }, h("div", { onclick: () => SD.look(o.id, o.name) }, SD.pic(SD.url(o.id, 400), { alt: o.name })), h("figcaption", { class: "row g4" }, h("input", { type: "text", value: o.name, "aria-label": "衣服狀態的名字", style: "border-color:transparent;padding:0;background:none", oninput: (e) => put("改衣服名字", (x) => { x.outfits[k].name = e.target.value; }, "outfit" + k) }), SD.btn("", () => put("拿掉衣服", (x) => x.outfits.splice(k, 1)), { icon: "x", bare: true, title: "拿掉" })))),
      h("figure", { key: "make" }, h("button", { type: "button", class: "pic none", style: "width:100%;height:auto;aspect-ratio:3/4", disabled: waiting(p, "outfit"), onclick: () => ask(p, viewOf("outfit")) }, waiting(p, "outfit") ? "出圖中" : "機器出")),
      h("figure", { key: "add" }, h("button", { type: "button", class: "pic none", style: "width:100%;height:auto;aspect-ratio:3/4", onclick: () => SD.file("image/*", true, async (fs) => { for (const f of fs) await SD.guard(SD.addPicture(p.id, f, { view: "outfit" }).then((m) => put("加衣服", (x) => { (x.outfits = x.outfits || []).push({ id: m, name: f.name.replace(/\.\w+$/, "") }); }, "", p.id))); }) }, "加圖"))));
  /* 參考錄音：照著稿子唸最省事。唸別的也行，但要把實際講的字打進來，模型要對著字才學得像 */
  const fits = (sec, text) => { const n = String(text).replace(/[^\p{L}\p{N}]/gu, "").length / sec; return n >= 1.8 && n <= 8; };
  const keepVoice = (p, how, r) => {
    put("加聲音參考", (x) => { x.voice = { ...(x.voice || {}), [how.key]: r.id }; x.said = { ...(x.said || {}) }; delete x.said[how.key]; }, "", p.id);
    SD.say(r.dur < 3 || r.dur > 20 ? `這段 ${r.dur.toFixed(1)} 秒。5 到 10 秒最剛好，太短學不像，太長會拖慢。` : fits(r.dur, how.read) ? "放好了。不是照稿子唸的話，把實際講的字改進去" : "長度跟稿子差很多。不是照稿子唸的話，把實際講的字改進去，不然會學歪");
  };
  const tagOf = (p, how) => `people/${p.id}/${how.key}`;
  const say1 = (p, how) => SD.sound.record(tagOf(p, how), async (b) => keepVoice(p, how, await SD.addSound(p.id + "_" + how.key, b)));
  /* 機器編的聲音：每句話都照它學，所以要先聽過、挑過。都沒挑就用第一個 */
  const making = (p) => A.jobs.some((j) => j.kind === "voice" && j.person === p.id && (j.state === "queued" || j.state === "running"));
  const make = (p) => {
    if (!p.age) return SD.say("先填年齡，機器才知道要編幾歲的聲音");
    SD.addJob("voice", { person: p.id, count: 3, ...((p.wish || "").trim() ? { text: p.wish.trim() } : {}) });
    SD.say(SD.home && SD.home.on() ? "排進去了，編好會放在這裡讓你聽" : "記下來了，電腦接上後會編 3 個給你聽");
  };
  const made = (p) => {
    const l = SD.mediaOf(p.id, "voice").filter((m) => /_M\d+$/.test(m.id)), v = p.voice || {}, now = v.chat || (!Object.keys(v).length && l.length && l[0].id);
    return [SD.field("想要怎樣的聲音", SD.text(p.wish || "", (v) => put("改想要的聲音", (x) => { x.wish = v; }, "wish", p.id), { place: "例：低一點，有點沙啞，講話慢", more: { maxlength: 200 } }), (p.story || "").trim() ? "副導會拆成幾種講法，一個候選一種。空著就照「背景和個性」。" : "副導會拆成幾種講法，一個候選一種。空著就低的、亮的、軟的各編一個。"),
      h("div", { class: "row" }, SD.btn(!making(p) ? (l.length ? "再編 3 個" : "請機器編 3 個來聽") : SD.home && SD.home.on() ? (A.jobs.some((j) => j.kind === "voice" && j.person === p.id && j.away) ? "等雲端錄" : "編聲音中") : "等電腦接上", () => make(p), { off: making(p) }), h("span", { class: "dim sm grow" }, l.length > 1 ? "咬字糊的、年紀不對的不要用，每句台詞都會照它學。" : "照性別和年齡編，每個都是不同的人。")),
      l.length > 0 && h("ul", { class: "voices short" }, l.map((m, i) => h("li", { key: m.id }, h("div", { class: "what" }, `第 ${i + 1} 個`, m.tone && h("span", { class: "dim sm" }, m.tone)), h("div", { class: "grow nw" }, now === m.id ? h("span", { class: "dim" }, "現在用這個") : SD.btn("用這個", () => { put("換聲音", (x) => { x.voice = { ...(x.voice || {}), chat: m.id }; x.said = { ...(x.said || {}) }; delete x.said.chat; }, "", p.id); SD.say("換好了。已經唸過的台詞不會變，要換就再請機器唸一次"); }, { txt: true })),
        h("span", { class: "row g4" }, h("span", { class: "dim sm nw" }, (m.dur || 0).toFixed(1) + " 秒"), SD.btn("", () => SD.guard(SD.sound.one({ id: m.id, audio: m.id, face: "cam" })), { icon: "play", bare: true, title: "聽" })))))];
  };
  const voices = (p) => h("div", { class: "col" }, h("h3", null, "聲音參考"), h("p", { class: "dim sm" }, "每句台詞都照這裡的聲音學。請機器編幾個來挑，或自己錄。都沒有的話，機器會自己編一個來用。"), made(p),
    h("p", { class: "dim sm" }, "要錄就錄一段「播報」或「講話」，5 到 10 秒，每種語氣都會用它當底。哪種語氣機器演不像，再補錄那一種。用你自己的聲音，或同意的人的。"),
    h("ul", { class: "voices" }, R.how.filter((x) => !x.scene).map((x) => {
      const id = p.voice && p.voice[x.key], on = SD.sound.recording === tagOf(p, x), text = ((p.said || {})[x.key]) || (A.media.get(id) || {}).said || x.read, sec = ((A.media.get(id) || {}).dur) || 0;
      return h("li", { key: x.key }, h("b", null, x.label), h("div", { class: "col g4 grow" }, id ? h("input", { type: "text", value: text, "aria-label": x.label + "這段錄音講的字", oninput: (e) => put("改錄音的字", (y) => { y.said = { ...(y.said || {}), [x.key]: e.target.value }; }, "said" + x.key) }) : h("p", { class: "dim" }, "照著唸：「" + x.read + "」"), id && sec > 0 && !fits(sec, text) && h("p", { class: "sm warn" }, "字數跟錄音長度對不起來，看一下是不是漏字")),
        h("span", { class: "row g4" }, id && [h("span", { class: "dim sm nw" }, sec.toFixed(1) + " 秒"), SD.btn("", () => SD.guard(SD.sound.one({ id, audio: id, face: "cam" })), { icon: "play", bare: true, title: "聽" })], SD.btn(on ? `停止 ${SD.sound.recSec().toFixed(1)}` : "", () => SD.guard(say1(p, x)), { icon: on ? "stop" : "mic", pri: on, title: id ? "重錄" : "錄音" }), SD.btn("", () => SD.file("audio/*", false, ([f]) => SD.guard(SD.addSound(p.id + "_" + x.key, f).then((r) => keepVoice(p, x, r)))), { icon: "upload", title: "傳錄音檔" })));
    })));

  const detail = (p) => {
    const need = R.views.filter((v) => !v.look), have = need.filter((v) => p.img[v.key]).length;
    return h("div", { class: "pad col", style: "gap:20px", key: p.id }, h("div", { class: "row top wrap", style: "gap:16px" }, p.img.anchor_head ? SD.pic(SD.url(p.img.anchor_head, 400), { alt: "頭部錨點", style: "width:150px;height:200px" }) : h("div", { class: "row", style: "gap:0" }, [180, 215, 270].map((y) => h("img", { key: y, src: SD.mannequin(p, 440, 1.95, y), alt: "灰模", style: "height:220px;aspect-ratio:0.42;margin:0 -6px" }))),
      h("div", { class: "col grow", style: "min-width:220px" }, h("h2", null, p.name), h("p", { class: "dim" }, [p.alias, p.sex === "M" ? "男" : "女", p.age && p.age + " 歲", ...bodyLine(p), p.local && "身材定案"].filter(Boolean).join("，")), h("p", null, SD.buildOf(p).filter((b) => Math.abs(p.build[b.key] || 0) > 0.4).map((b) => (b.short || b.label) + (p.build[b.key] > 0 ? b.high : b.low)).join("、") || (p.local ? "體型都是一般" : "體型都是一般，跟別人容易撞")), p.marks && h("p", null, "特徵：" + p.marks), p.keep && h("p", null, "不能變：" + p.keep), p.story && h("p", { style: "white-space:pre-wrap" }, "背景和個性：" + p.story), p.note && h("p", null, "備註：" + p.note), tiny(p) && h("p", { class: "warn tiny" }, `認臉的那張只有 ${tiny(p).w}×${tiny(p).h}，放大會糊。有大張的就換上；沒有的話，下面的「頭部錨點」可以請機器照這張出大的，你挑像的。`), !p.local && twins(p).length > 0 && h("p", { class: "warn" }, "體型跟 " + twins(p).map((q) => q.name).join("、") + " 太像，同框會分不出來"), h("p", { class: "dim" }, `種子圖 ${have} / ${need.length} 張，`, p.local ? "身材定案了" : "身高、身材、衣服都還能改"), !p.local && headOf(p) && h("div", { class: "row wrap" }, SD.btn(waiting(p, "view_front") ? "全身正面出圖中" : "照現在的設定出全身", () => ask(p, viewOf("view_front")), { off: waiting(p, "view_front") }), h("span", { class: "dim sm" }, "頭部錨點配你設定的體型和衣服，出 4 張。挑好一張，身材就定案")))),
      tray(p), wearing(p), pictures(p), outfits(p), voices(p));
  };

  /* ---------- 場景 ---------- */
  const where = () => A.lib.places.find((x) => x.id === A.ui.place) || A.lib.places[0];
  const putPlace = (label, f, key, id = where().id) => SD.editLib(label, (lib) => { const x = lib.places.find((q) => q.id === id); if (x) f(x); }, key ? key + id : "");
  /* 自己拍的從 SET02 開始編。照尺寸蓋好的那幾個號碼在後面，不算進去，撞到才跳過 */
  const addPlace = () => { let id = ""; SD.editLib("加場景", (lib) => { const l = [...lib.places, ...(lib.gone || [])], own = l.filter((x) => !(x.studio && x.studio !== "SET01")); id = SD.nextId(own, "SET"); if (l.some((x) => (x.id || x) === id)) id = SD.nextId(l, "SET"); lib.places.push({ id, name: "還沒取名", note: "", cams: [], last: 0 }); }); SD.go({ place: id }); };
  /* 一張照片就是一個機位。號碼用過就不再發，已經排好的分鏡才不會指到別張 */
  const addShots = (pl) => SD.file("image/*", true, async (fs) => { for (const f of fs) await SD.guard(SD.addPicture(pl.id, f, { view: "plate" }).then((m) => putPlace("加空景照片", (x) => { x.last = (x.last || 0) + 1; x.cams.push({ id: "P" + x.last, name: "機位 " + x.last, pic: m }); }, "", pl.id))); });
  const inUse = (pl) => A.film.scenes.filter((s) => s.place === pl.id).map((s) => s.id);
  const dropPlace = (pl) => { const u = inUse(pl); if (u.length) return SD.say(`${u.join("、")} 還在用這個場景，先到分鏡板換掉`); SD.editLib("拿掉場景", (lib) => { lib.places = lib.places.filter((x) => x.id !== pl.id); lib.gone = [...new Set([...(lib.gone || []), pl.id])]; }); SD.go({ place: "" }); SD.say("拿掉了 " + pl.name, { label: "復原", run: SD.undo }); };
  /* 這裡平常的聲音。接整支片的時候才鋪在最底下，每天在用的四頁不用管它 */
  const hum = (pl) => {
    const b = SD.bedOf(pl), k = b.key || pl.bed, on = SD.sound.solo === "bed", rooms = A.film.scenes.filter((s) => s.place === pl.id || (!s.place && pl === A.lib.places[0]));
    const line = [SD.scene(), ...rooms].filter((s) => s && rooms.includes(s)).flatMap((s) => s.lines).find((l) => l.kind === "say" && l.audio);
    const set = (label, f) => { SD.sound.stop(); putPlace(label, f, "", pl.id); };
    return h("div", { class: "col g4" }, h("div", { class: "row wrap" },
      h("label", { class: "tick" }, h("span", null, "平常的聲音"), SD.pickOne(k, [...R.beds, { key: "none", label: "不要" }, ...(pl.tape ? [{ key: "own", label: "自己錄的" }] : [])], (v) => set("改平常的聲音", (x) => { x.bed = v; }))),
      k !== "none" && SD.btn(on ? "停" : "聽", () => (on ? SD.sound.stop() : SD.guard(SD.sound.place(b, line))), { icon: on ? "stop" : "play" }),
      k !== "none" && SD.seg(pl.loud || 0, [{ key: -6, label: "小聲" }, { key: 0, label: "中等" }, { key: 6, label: "大聲" }], (v) => set("改平常的聲音多大", (x) => { x.loud = v; }), { label: "平常的聲音多大" }),
      SD.btn(pl.tape ? "換一段自己錄的" : "放自己錄的", () => SD.file("audio/*", false, ([f]) => SD.guard(SD.addSound(pl.id, f, { name: f.name }).then((r) => set("放自己錄的聲音", (x) => { x.tape = r.id; x.bed = "own"; })))))),
    h("p", { class: "dim sm" }, "輸出的時候才鋪在最底下，台詞停下來就不會突然完全沒聲音；挑片的時候聽不到。自己錄的話，在現場錄半分鐘，旁邊不要有人講話。"));
  };
  const chooser = () => h("div", { class: "row wrap" }, A.lib.places.length > 1 && h("div", { class: "pick" }, SD.pickOne(where().id, A.lib.places.map((x) => ({ key: x.id, label: x.name })), (v) => { SD.sound.stop(); SD.go({ place: v }); }, { label: "場景" })), SD.btn("加場景", addPlace, { icon: "plus" }));
  const photos = (pl) => h("div", { class: "body", key: pl.id }, h("div", { class: "pad col", style: "gap:16px" }, chooser(),
    h("div", { class: "row" }, h("input", { type: "text", value: pl.name === "還沒取名" ? "" : pl.name, placeholder: "這個場景叫什麼，例：我的房間", "aria-label": "場景名稱", class: "grow", oninput: (e) => putPlace("改場景名字", (x) => { x.name = e.target.value || "還沒取名"; }, "place", pl.id) }), SD.btn("", () => dropPlace(pl), { icon: "trash", bare: true, title: "拿掉這個場景" })),
    h("p", { class: "dim" }, `沒有人的時候，站在你要拍的位置拍一張，一張照片就是一個機位。這支片是${A.film.ratio === "16:9" ? "橫" : "直"}的，照片也${A.film.ratio === "16:9" ? "橫" : "直"}著拍。之後在分鏡板把灰模拖到照片上，擺誰站哪裡、多大。`),
    h("p", { class: "warn" }, "放上來之前先看一眼：不要有家人、路人，也不要有看得清楚的門牌、信件、車牌。"),
    hum(pl),
    h("div", { style: "display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:16px 12px" }, pl.cams.map((c, k) => h("figure", { key: c.id, class: "col g4" }, h("div", { onclick: () => SD.look(c.pic, c.name) }, SD.pic(SD.url(c.pic, 500), { alt: c.name, style: `width:100%;aspect-ratio:${A.film.ratio.replace(":", "/")}` })), h("figcaption", { class: "row g4" }, h("input", { type: "text", value: c.name, "aria-label": "機位名稱", class: "grow", style: "border-color:transparent;padding:0;background:none", oninput: (e) => putPlace("改機位名字", (x) => { x.cams[k].name = e.target.value; }, "cam" + c.id, pl.id) }), SD.btn("", () => putPlace("拿掉空景照片", (x) => x.cams.splice(k, 1), "", pl.id), { icon: "x", bare: true, title: "拿掉這張" })))),
      h("figure", { key: "add" }, h("button", { type: "button", class: "pic none", style: `width:100%;height:auto;aspect-ratio:${A.film.ratio.replace(":", "/")}`, onclick: () => addShots(pl) }, "加空景照片")))));
  /* 整包空景一次放：檔名認得出是哪個機位、哪種燈光；前面有場景編號的（SET21_A_L1.jpg）自己放到那個場景，好幾個場景一起選也可以。認不出來的說一聲，不要亂放 */
  const pack = (pl) => SD.file("image/*", true, (fs) => SD.guard((async () => {
    const best = new Map(), got = {};
    let odd = 0, n = 0;
    for (const f of fs) {
      const id = (/^SET\d\d(?=_)/i.exec(f.name) || [pl.id])[0].toUpperCase(), to = A.lib.places.find((x) => x.id === id && !x.cams), k = to && SD.plateKey(f.name, to), key = id + "/" + k;
      if (!k) odd++; else if (!best.has(key) || best.get(key).size < f.size) best.set(key, f);      /* 同一張有大小兩種就留大的 */
    }
    if (!best.size) return SD.say("檔名認不出來。要像 A_L1.jpg：機位、底線、燈光");
    for (const [key, f] of best) { const [id, k] = key.split("/"); SD.say(`放空景 ${++n} / ${best.size}`); (got[id] = got[id] || {})[k] = await SD.addPicture(id, f, { view: k }); }
    SD.editLib("放整包空景", (lib) => { for (const x of lib.places) if (got[x.id]) x.img = { ...(x.img || {}), ...got[x.id] }; });
    const left = A.lib.places.filter((x) => got[x.id]).map((x) => [x.name, SD.plateList(x).filter((k) => !(x.img || {})[k]).length]), many = left.length > 1, lack = left.filter((x) => x[1]);
    SD.say(`放好 ${best.size} 張${many ? `，分到 ${left.length} 個場景` : ""}${odd ? `，${odd} 張認不出來先跳過` : ""}${lack.length ? "，還缺 " + lack.map(([name, c]) => (many ? name + " " : "") + c + " 張").join("、") : "，全部到齊"}`);
  })()));
  const places = () => {
    const pl = where(), light = A.ui.light || "L1"; if (pl.cams) return photos(pl);
    const { S, states } = SD.kit(pl), want = SD.plateList(pl), have = want.filter((k) => (pl.img || {})[k]).length;
    /* 更衣室的播出中和開播前是同一張。外套還掛在衣桿上的另外一張 */
    const shots = S.cams.flatMap((c) => { const k = c.id + "_" + (c.room && light === "L1" && !(pl.img || {})[c.id + "_L1"] ? "L2" : light); return c.room && (pl.img || {})[k + "_x"] ? [[c, k], [c, k + "_x"]] : [[c, k]]; });
    return h("div", { class: "body", key: pl.id }, h("div", { class: "pad col", style: "gap:16px" }, chooser(), h("div", { class: "row wrap" }, h("h2", { class: "grow" }, pl.name), SD.seg(light, states.map((x) => ({ key: x.id, label: x.name })), (v) => SD.go({ light: v }))), h("p", { class: "dim" }, states.find((x) => x.id === light).desc),
      h("div", { class: "row wrap" }, SD.btn("一次放進整包空景", () => pack(pl), { icon: "upload" }), h("span", { class: "dim sm" }, have ? `空景圖 ${have} / ${want.length} 張` : "場景建好了，空景圖還沒放進來。先看照尺寸算的灰模。")),
      hum(pl),
      h("div", { style: "display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:16px 12px" }, shots.map(([c, key]) => {
        const id = (pl.img || {})[key], src = id ? SD.url(id, 500) : SD.gray({ place: pl.id, cam: c.id, light, ratio: A.film.ratio, people: [] }, 480);
        return h("figure", { key, class: "col g4" }, h("div", { onclick: id ? () => SD.look(id, SD.plateName(key, pl)) : null }, SD.pic(src, { alt: SD.plateName(key, pl), tag: id ? "" : "灰模", style: `width:100%;aspect-ratio:${id ? "9/16" : A.film.ratio.replace(":", "/")}` })), h("figcaption", null, h("b", null, c.id + " " + c.name), h("span", { class: "dim" }, ` ${c.mm}mm`), h("div", { class: "sm dim" }, key.endsWith("_x") ? "上鏡外套還掛在衣桿上，人沒穿外套的時候用這張。" : c.use), SD.btn(id ? "換一張" : "放空景圖", () => SD.file("image/*", false, ([f]) => SD.guard(SD.addPicture(pl.id, f, { view: key }).then((m) => putPlace("放空景圖", (x) => { x.img = { ...(x.img || {}), [key]: m }; }, "", pl.id)))), { txt: true, cls: "sm" })));
      }))));
  };

  const view = () => {
    const tab = ["places", "wear"].includes(A.ui.tab) ? A.ui.tab : "people", list = sorted(), p = me(), many = (l) => (l.length && !SD.small() ? " " + l.length : "");
    const add = () => { SD.editLib("加角色", (lib) => { const id = SD.nextId([...lib.people, ...(lib.gone || [])], "ACT"); lib.people.push({ id, name: SD.nextCode(lib, "F"), alias: "", story: "", born: SD.mark(), sex: "F", age: 30, height: 163, hair: "long", build: {}, marks: "", keep: "", wear: "", dress: "", note: "", img: {}, outfits: [], voice: {}, local: false }); A.ui.person = id; A.ui.sheet = SD.small(); }); };
    return [
      h("div", { class: "head" }, SD.seg(tab, [{ key: "people", label: "角色" + many(list) }, { key: "wear", label: "服裝庫" + many(ward()) }, { key: "places", label: "場景" }], (v) => { SD.sound.stop(); SD.go({ tab: v }); }), tab === "people" && h("span", { class: "end row" }, h("label", { class: "tick" }, !SD.small() && h("span", { class: "dim" }, "排序"), SD.pickOne(A.ui.sort || "height", SORT, (v) => SD.go({ sort: v }), { label: "排序" })), SD.btn(SD.small() ? "" : "加角色", add, { icon: "plus", title: "加角色" }), SD.small() && p && SD.btn("", () => SD.go({ sheet: true }), { icon: "edit", title: "改這個人的設定" }))),
      tab === "people" && same(), tab === "people" && bulk(),
      tab === "places" ? places() : tab === "wear" ? closet() : list.length ? [lineup(list), h("div", { class: "body", key: "detail" }, p && detail(p))] : h("div", { class: "empty" }, h("h2", null, "還沒有角色"), h("p", { class: "dim" }, "你的種子角色放在你電腦裡，等主機接上後一次匯入。現在也可以先手動加幾位，把身高和體型填好。"), SD.btn("加角色", add, { pri: true }))
    ];
  };
  const side = () => {
    const p = me();
    if (A.ui.tab === "wear") return pieceSide();
    if (A.ui.tab === "places" && where().cams) return h("div", { class: "insp" }, h("h2", null, where().name), h("p", { class: "dim" }, where().cams.length ? `${where().cams.length} 個機位。` : "還沒有照片。"), h("p", { class: "dim" }, "要在這裡拍的場次，到分鏡板的「場景」選它。"), inUse(where()).length > 0 && h("p", null, "這支片用到：" + inUse(where()).join("、")));
    if (A.ui.tab === "places") { const S = SD.kit(where()).S, size = (r) => `${SD.r2(r.x[1] - r.x[0])} × ${SD.r2(r.y[1] - r.y[0])} 公尺${r.h ? "，挑高 " + r.h : ""}`;
      if (S.rooms) return h("div", { class: "insp" }, h("h2", null, "尺寸"), h("ul", { class: "col g4" }, S.rooms.map((r) => h("li", { key: r.name }, r.name + " " + size(r)))), h("hr"), h("h3", null, "站位"), h("ul", { class: "col g4" }, S.marks.map((m) => h("li", { key: m.id }, m.name)))); return h("div", { class: "insp" }, h("h2", null, "尺寸"), h("p", null, "攝影棚 " + size(S.room), h("br"), "更衣室 " + size(S.side)), h("p", { class: "dim" }, `主播桌高 ${S.desk.top * 100} 公分，底下是空的，看得到腿和鞋。椅子照每個人的腿長調，${S.seat.min * 100} 到 ${S.seat.max * 100} 公分。`), h("hr"), [["", "攝影棚的站位"], ["side", "更衣室的站位"]].map(([r, t]) => h("div", { key: t, class: "col" }, h("h3", null, t), h("ul", { class: "col g4" }, S.marks.filter((m) => (m.room || "") === r).map((m) => h("li", { key: m.id }, m.name)))))); }
    if (!p) return h("div", { class: "insp" });
    /* 特徵裡寫到衣服：出圖的時候那幾句不帶進去，要講出來 */
    const plain = (text, other) => { const l = SD.garb(text); return l.length ? `「${l.join("」「")}」寫的是衣服，` + (p.wear || suitOf(p) ? "出圖的時候不會帶進去，照「穿什麼」那一欄。" : "請移到「穿什麼」那一欄，不然換穿別套會打架。") : other; };
    const tidy = (k, label) => ({ more: { onchange: (e) => { const v = e.target.value.trim(); if (v !== e.target.value) put(label, (x) => { x[k] = v; }, k); } } });      /* 前後多打的空格，離開格子才收，打字的時候不動它 */
    return h("div", { class: "insp", key: p.id },
      h("div", { class: "row" }, h("h2", null, "基本資料"), h("span", { class: "dim3 grow" }, p.id), SD.btn("", () => { const n = p.name; SD.editLib("拿掉角色", (lib) => { lib.people = lib.people.filter((x) => x.id !== p.id); lib.gone = [...new Set([...(lib.gone || []), p.id, ...(SD.codeOf(n) === n ? [n] : [])])]; }); SD.go({ person: "", sheet: false }); SD.say("拿掉了 " + n, { label: "復原", run: SD.undo }); }, { icon: "trash", bare: true, title: "拿掉這個角色" })),
      h("div", { class: "pair" }, SD.field("名字", SD.text(p.name, (v) => put("改名字", (x) => { x.name = v; }, "name"), tidy("name", "改名字"))), SD.field("別名", SD.text(p.alias || "", (v) => put("改別名", (x) => { x.alias = v; }, "alias"), { place: "例：值班店長", ...tidy("alias", "改別名") }))),
      h("p", { class: "dim sm" }, "劇本寫 F1、F001 或別名都認得。"),
      h("div", { class: "pair" }, SD.field("身高（公分）", SD.num(p.height, (v) => put("改身高", (x) => { x.height = v; }), { min: 140, max: 210, label: "身高" })), SD.field("年齡", SD.num(p.age, (v) => put("改年齡", (x) => { x.age = v; }), { min: 18, max: 99, label: "年齡" }))),
      h("div", { class: "pair" }, SD.field("性別", SD.pickOne(p.sex, [{ key: "F", label: "女" }, { key: "M", label: "男" }], (v) => put("改性別", (x) => { if (SD.codeOf(x.name) === x.name && x.name[0] !== v) x.name = SD.nextCode(A.lib, v); x.sex = v; }))), SD.field("頭髮", SD.pickOne(p.hair, [["long", "長髮"], ["mid", "及肩"], ["bob", "鮑伯頭"], ["tail", "馬尾"], ["tails", "雙馬尾"], ["braid", "麻花辮"], ["bun", "包頭"], ["short", "短髮"], ["cap", "戴帽子"], ["mask", "蒙面"], ["thin", "禿頭，剩一點"], ["bald", "光頭"]].map(([key, label]) => ({ key, label })), (v) => put("改頭髮", (x) => { x.hair = v; })))),
      SD.field("背景和個性", SD.text(p.story || "", (v) => put("改背景和個性", (x) => { x.story = v; }, "story"), { area: 4, place: "例：屏東人，家裡賣魚。表面客氣，其實記仇。緊張就一直摸耳環。" }), "副導照這個寫他怎麼講話、有什麼小動作。跟誰好、跟誰不好，寫對方的名字，例如 F021。不會直接進提示詞。"),
      (p.story || "").trim().length > 600 && h("p", { class: "sm warn" }, "有點長。副導一次讀前 600 個字，重要的寫前面。"),
      h("div", { class: "col sec" }, h("h3", null, "體型"), h("p", { class: "sm dim" }, "把每個人拉開，不要全部同一個模子。"), h("div", { class: "turns" }, [[180, "正面"], [270, "側面"], [0, "背面"]].map(([yaw, t]) => h("img", { key: yaw, src: figure(p, 360, 1.95, yaw), alt: t, draggable: "false" }))), SD.pickOne(kindOf(p), R.bodies.filter((t) => t.sex === (p.sex || "F")), (v) => v && put("換身材類型", (x) => { reshape(x, { ...(R.bodies.find((t) => t.key === v && t.sex === (x.sex || "F")) || { build: {} }).build }); }), { label: "身材類型", none: Object.values(p.build || {}).some(Boolean) ? "自己調的" : "先挑一種身材，再細調" }), SD.buildOf(p).map((b) => h("label", { key: b.key, class: "slide" }, h("span", null, b.label), h("small", null, b.low), h("input", { type: "range", min: b.key === "stoop" ? 0 : -2, max: 2, step: 0.1, value: p.build[b.key] || 0, oninput: (e) => put("改" + b.label, (x) => { reshape(x, { ...x.build, [b.key]: +e.target.value }); }, "b" + b.key), "aria-valuetext": ["很" + b.low, "偏" + b.low, "一般", "偏" + b.high, "很" + b.high][say(p.build[b.key] || 0)] }), h("small", null, b.high))),
        stale(p) && h("p", { class: "sm dim" }, "照片還是原本的身材。出圖之前會先把它推成現在這樣，想換一張新的就再出一次全身。")),
      SD.field("特徵", SD.text(p.marks, (v) => put("改特徵", (x) => { x.marks = v; }, "marks"), { area: 2, place: "痣、疤、眉形。一眼認得出來的地方" }), plain(p.marks, "只寫臉和身體。衣服寫在下面那一欄，不然換穿別套會打架。不要寫「成熟」「年輕」，年齡照上面的歲數。")),
      SD.field("不能變的", SD.text(p.keep || "", (v) => put("改不能變的", (x) => { x.keep = v; }, "keep"), { area: 2, place: "例：頭髮不能剪短、珍珠項鍊不能拿掉" }), plain(p.keep, "特徵和這一欄，每張圖的提示詞都會帶進去。")),
      SD.field("穿什麼", SD.text(p.wear || "", (v) => put("改穿著", (x) => { x.wear = v; }, "wear"), { area: 2, place: "例：灰色帽T、牛仔褲、白布鞋" }), suitOf(p) ? "圖照服裝庫的「" + suitOf(p).name + "」，字照這裡寫。" : "出全身的時候照這個穿。也可以從服裝庫挑一套。"),
      SD.field("備註", SD.text(p.note || "", (v) => put("改備註", (x) => { x.note = v; }, "note"), { area: 2 }), "給自己看的，不會進提示詞。"),
      SD.tick(!!p.local, (v) => put("改身材定案", (x) => { settle(x); x.local = v; }), "身材定案。之後出圖照現在的全身正面，重新匯入也不會蓋掉"));
  };
  SD.boards.push({ key: "people", label: "選角", icon: "people", view, side, count: () => 0 });
})();
