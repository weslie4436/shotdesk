/* 選角：身高排排站，點進去看三視圖、表情、服裝。場景也放這裡。 */
(() => {
  const SD = window.SD, h = SD.h, A = SD.app, R = SD.R;
  const SORT = [{ key: "height", label: "身高" }, { key: "id", label: "編號" }, { key: "age", label: "年齡" }];
  const sorted = () => { const k = A.ui.sort || "height"; return [...A.lib.people].sort((a, b) => (k === "id" ? (a.id < b.id ? -1 : 1) : (a[k] || 0) - (b[k] || 0) || (a.id < b.id ? -1 : 1))); };
  const me = () => A.lib.people.find((p) => p.id === A.ui.person) || A.lib.people[0];
  /* who：要等一下才好的事（錄音、傳圖）要講明是誰，不然中途換了人會放錯 */
  const put = (label, f, key, who = A.ui.person) => SD.editLib(label, (lib) => { const p = lib.people.find((x) => x.id === who); if (p) f(p); }, key ? key + who : "");
  const say = (v) => (v <= -1.25 ? 0 : v < -0.4 ? 1 : v <= 0.4 ? 2 : v < 1.25 ? 3 : 4);

  /* 兩個人的體型有多像：身高差 3 公分以內，而且六項體型都差不多，就提醒 */
  const alike = (a, b) => { if (Math.abs((a.height || 0) - (b.height || 0)) > 3) return false; let d = 0; for (const x of R.build) d += Math.pow((a.build[x.key] || 0) - (b.build[x.key] || 0), 2); return Math.sqrt(d) < 1.05; };
  const twins = (p) => A.lib.people.filter((q) => q !== p && q.sex === p.sex && alike(p, q));

  const lineup = (list) => {
    const heads = list.some(headOf), foot = heads ? 104 : 38, H = SD.small() ? 210 : 240, lo = 0, hi = 200, y = (cm) => ((cm - lo) / (hi - lo)) * H, marks = [150, 160, 170, 180, 190];
    return h("div", { class: "lineup", style: `--foot:${foot}px` }, h("div", { class: "lineup-in" }, marks.map((m) => h("div", { key: "m" + m, class: "cm", style: `bottom:${foot + y(m)}px` }, (!SD.small() || m % 20 === 10) && h("span", null, m))),
      list.map((p) => h("button", { type: "button", key: p.id, "aria-pressed": String(p.id === A.ui.person), title: `${p.name} ${p.height} 公分`, onclick: () => SD.go({ person: p.id, sheet: false }) }, h("img", { class: "fig", src: SD.mannequin(p, H * 2), alt: "", draggable: "false" }), h("div", { class: "id" }, headOf(p) ? SD.pic(SD.url(headOf(p), 160), { alt: p.name + "的臉" }) : heads && h("div", { class: "pic none" }, "沒有臉"), h("span", null, p.name), h("span", { class: "dim" }, p.height || "沒填"))))));
  };
  const headOf = (p) => p.img.anchor_head || p.img.anchor_face || p.img.face_front;
  const pictures = (p) => {
    const groups = [...new Set(R.views.map((v) => v.group))];
    return h("div", { class: "groups" }, groups.map((g) => h("div", { key: g, class: "col" }, h("h3", null, g), h("div", { class: "views" }, R.views.filter((v) => v.group === g).map((v) => {
      const id = p.img[v.key], up = () => SD.file("image/*", false, ([f]) => SD.guard(SD.addPicture(p.id, f, { view: v.key }).then((m) => put("換" + v.label, (x) => { x.img[v.key] = m; }, "", p.id))));
      return h("figure", { key: v.key }, id ? h("div", { onclick: () => SD.look(id, v.label) }, SD.pic(SD.url(id, 400), { alt: v.label })) : h("button", { type: "button", class: "pic none", style: "width:100%;height:auto;aspect-ratio:3/4", onclick: up }, "放圖"), h("figcaption", null, h("div", null, v.label), h("div", { class: "row g12" }, id && SD.btn("換圖", up, { txt: true, cls: "sm" }), v.group !== "錨點" && (waiting(p, v.key) ? h("span", { class: "dim" }, "出圖中") : SD.btn("機器出", () => ask(p, v), { txt: true, cls: "sm" })))));
    })))));
  };

  /* ---------- 在本地重新出：頭部錨點＋灰模的體型，出 4 張給你挑 ---------- */
  const viewOf = (k) => R.views.find((v) => v.key === k) || { key: k, label: "衣服狀態" };
  const waiting = (p, view) => A.jobs.some((j) => j.kind === "still" && j.person === p.id && j.view === view && (j.state === "queued" || j.state === "running"));
  const cands = (p, view) => SD.mediaOf(p.id, "still").filter((m) => /_S\d+$/.test(m.id) && (!view || m.view === view));
  const order = async (p, view, text = "") => { SD.addJob("still", { person: p.id, view, count: 4, ...(text ? { text } : {}), ...(view.startsWith("view_") ? { layout: await SD.bodyPicture(p, view) } : {}) }); A.ui.view = view; };
  const told = () => SD.say(SD.home && SD.home.on() ? "排進去了，出好會放在下面讓你挑" : "記下來了，電腦接上後會先出 4 張給你挑");
  const ask = (p, v) => {
    if (!headOf(p)) return SD.say("先放頭部錨點，不然出來會是另一個人");
    if ((v.key === "view_side" || v.key === "view_back") && !p.local) return SD.say("先出全身正面、挑一張。側面和背面會照那張的身材和衣服");
    if (v.key === "outfit" && !p.img.view_front) return SD.say("先有全身正面，才出得了衣服狀態");
    if (v.group !== "表情" && v.key !== "outfit") return SD.guard(order(p, v.key).then(told));
    let text = v.say || "";
    const go = () => { if (!text.trim()) return SD.say(v.key === "outfit" ? "先寫衣服現在是什麼樣子" : "先寫要什麼表情"); SD.shut(); SD.guard(order(p, v.key, text.trim()).then(told)); };
    SD.ask(() => [h("h2", null, v.key === "outfit" ? "出一種衣服狀態" : "出" + v.label), SD.field(v.key === "outfit" ? "衣服現在是什麼樣子" : "什麼表情", SD.text(text, (t) => { text = t; }, { area: 2, place: v.key === "outfit" ? "例：外套脫到一半，左手還在袖子裡" : "例：嘴角往下，眼睛看旁邊" }), v.key === "outfit" ? "照全身正面那張去改，人和其他衣服不動。" : "寫臉上看得到的，不要寫心情的形容詞。"), h("div", { class: "acts" }, SD.btn("出 4 張", go, { pri: true }), SD.btn("先不要", SD.shut))]);
  };
  const use = (p, m) => {
    if (m.view === "outfit") put("加衣服", (x) => { x.outfits = x.outfits || []; if (!x.outfits.some((o) => o.id === m.id)) x.outfits.push({ id: m.id, name: m.label || "衣服" }); }, "", p.id);
    else put("換" + viewOf(m.view).label, (x) => { x.img[m.view] = m.id; if (m.view === "view_front") x.local = true; }, "", p.id);
    SD.say(m.view === "outfit" ? "加進衣服狀態了" : m.view === "view_front" ? "換好了。接著出側面和背面，身材和衣服會照這張" : viewOf(m.view).label + "換好了");
  };
  const used = (p, m) => p.img[m.view] === m.id || (p.outfits || []).some((o) => o.id === m.id);
  /* 放大跟頭部錨點、體型灰模並排看：是不是同一個人、身材有沒有跑掉 */
  const compare = (who, id) => SD.ask(() => {
    const p = A.lib.people.find((x) => x.id === who), one = A.media.get(id), list = p && one ? cands(p, one.view) : [], k = list.findIndex((m) => m.id === id);
    if (k < 0) return [h("p", null, "這張圖不在了"), SD.btn("關掉", SD.shut)];
    const m = list[k], step = (d) => { id = list[(k + d + list.length) % list.length].id; SD.draw(); }, full = /^view_|^outfit$/.test(m.view), yaw = { view_side: 270, view_back: 0 }[m.view];
    return [h("div", { class: "row" }, h("h2", { class: "grow" }, viewOf(m.view).label), h("span", { class: "dim" }, `${k + 1} / ${list.length}`)), m.label && h("p", { class: "dim" }, m.label),
      h("div", { class: "beside" }, h("div", { class: "col g4" }, SD.pic(SD.url(headOf(p), 300), { alt: "頭部錨點" }), h("span", { class: "sm dim" }, "頭部錨點"), full && h("div", { class: "pic body" }, h("img", { src: SD.mannequin(p, 440, 2.05, yaw), alt: "體型灰模" })), full && h("span", { class: "sm dim" }, "你設定的體型")), SD.pic(SD.url(m.id, 900), { alt: "候選", cls: "cand" })),
      h("div", { class: "acts" }, used(p, m) ? h("span", { class: "dim grow" }, "現在用的就是這張") : SD.btn(m.view === "outfit" ? "加進衣服狀態" : "用這張", () => { use(p, m); SD.shut(); }, { pri: true }), SD.btn("上一張", () => step(-1), { off: list.length < 2 }), SD.btn("下一張", () => step(1), { off: list.length < 2 }), SD.btn("關掉", SD.shut))];
  });
  /* 剛匯入的時候一位一位按太慢：有臉、還沒重新選角、也還沒出過的，一次排進去 */
  const rest = () => A.lib.people.filter((p) => headOf(p) && !p.local && !cands(p, "view_front").length && !waiting(p, "view_front"));
  const bulk = () => { const l = rest(); return l.length > 1 && h("div", { class: "row wrap pad note" }, h("p", { class: "grow" }, `還有 ${l.length} 位沒在本地重新選角。`, h("span", { class: "dim sm" }, ` 每位 4 張，全部大概 ${SD.mins(l.length * 4 * R.guess_minutes.still)}，你沒在用顯示卡的時候才出。`)), SD.btn(`${l.length} 位都出全身`, () => SD.guard((async () => { for (const p of l) await order(p, "view_front"); told(); })()))); };
  const tray = (p) => {
    const keys = [...new Set(cands(p).map((m) => m.view))], at = keys.includes(A.ui.view) ? A.ui.view : keys[keys.length - 1];
    return keys.length > 0 && h("div", { class: "col" }, h("div", { class: "row wrap" }, h("h3", null, "機器出的候選"), keys.length > 1 ? SD.pickOne(at, keys.map((k) => ({ key: k, label: `${viewOf(k).label}（${cands(p, k).length}）` })), (v) => SD.go({ view: v }), { label: "看哪一種" }) : h("span", { class: "dim" }, viewOf(at).label), h("span", { class: "dim sm" }, "點一張放大來比，再決定要不要用")),
      h("div", { class: "views" }, cands(p, at).map((m) => h("button", { type: "button", key: m.id, class: "slot", "aria-pressed": String(used(p, m)), title: m.id, onclick: () => compare(p.id, m.id) }, SD.pic(SD.url(m.id, 400), { alt: "候選", tag: used(p, m) ? "用這張" : "" })))));
  };
  SD.look = (id, name) => { const src = SD.url(id, 900); SD.ask(() => [h("img", { src, alt: name, style: "max-width:100%;max-height:72dvh;margin:0 auto;object-fit:contain" }), h("div", { class: "row" }, h("span", { class: "grow dim" }, name + " " + id), SD.btn("關掉", SD.shut))]); };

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
    SD.addJob("voice", { person: p.id, count: 3 });
    SD.say(SD.home && SD.home.on() ? "排進去了，編好會放在這裡讓你聽" : "記下來了，電腦接上後會編 3 個給你聽");
  };
  const made = (p) => {
    const l = SD.mediaOf(p.id, "voice").filter((m) => /_M\d+$/.test(m.id)), v = p.voice || {}, now = v.chat || (!Object.keys(v).length && l.length && l[0].id);
    return [h("div", { class: "row" }, SD.btn(!making(p) ? (l.length ? "再編 3 個" : "請機器編 3 個來聽") : SD.home && SD.home.on() ? "編聲音中" : "等電腦接上", () => make(p), { off: making(p) }), h("span", { class: "dim sm grow" }, l.length > 1 ? "咬字糊的、年紀不對的不要用，每句台詞都會照它學。" : "照性別和年齡編，每個都是不同的人。")),
      l.length > 0 && h("ul", { class: "voices short" }, l.map((m, i) => h("li", { key: m.id }, h("b", null, `第 ${i + 1} 個`), h("div", { class: "grow" }, now === m.id ? h("span", { class: "dim" }, "現在用這個") : SD.btn("用這個", () => { put("換聲音", (x) => { x.voice = { ...(x.voice || {}), chat: m.id }; x.said = { ...(x.said || {}) }; delete x.said.chat; }, "", p.id); SD.say("換好了。已經唸過的台詞不會變，要換就再請機器唸一次"); }, { txt: true })),
        h("span", { class: "row g4" }, h("span", { class: "dim sm nw" }, (m.dur || 0).toFixed(1) + " 秒"), SD.btn("", () => SD.guard(SD.sound.one({ id: m.id, audio: m.id, face: "cam" })), { icon: "play", bare: true, title: "聽" })))))];
  };
  const voices = (p) => h("div", { class: "col" }, h("h3", null, "聲音參考"), h("p", { class: "dim sm" }, "每句台詞都照這裡的聲音學。請機器編幾個來挑，或自己錄。都沒有的話，機器會自己編一個來用。"), made(p),
    h("p", { class: "dim sm" }, "要錄就錄一段「播報」或「講話」，5 到 10 秒，每種語氣都會用它當底。哪種語氣機器演不像，再補錄那一種。用你自己的聲音，或同意的人的。"),
    h("ul", { class: "voices" }, R.how.filter((x) => !x.scene).map((x) => {
      const id = p.voice && p.voice[x.key], on = SD.sound.recording === tagOf(p, x), text = ((p.said || {})[x.key]) || x.read, sec = ((A.media.get(id) || {}).dur) || 0;
      return h("li", { key: x.key }, h("b", null, x.label), h("div", { class: "col g4 grow" }, id ? h("input", { type: "text", value: text, "aria-label": x.label + "這段錄音講的字", oninput: (e) => put("改錄音的字", (y) => { y.said = { ...(y.said || {}), [x.key]: e.target.value }; }, "said" + x.key) }) : h("p", { class: "dim" }, "照著唸：「" + x.read + "」"), id && sec > 0 && !fits(sec, text) && h("p", { class: "sm warn" }, "字數跟錄音長度對不起來，看一下是不是漏字")),
        h("span", { class: "row g4" }, id && [h("span", { class: "dim sm nw" }, sec.toFixed(1) + " 秒"), SD.btn("", () => SD.guard(SD.sound.one({ id, audio: id, face: "cam" })), { icon: "play", bare: true, title: "聽" })], SD.btn(on ? `停止 ${SD.sound.recSec().toFixed(1)}` : "", () => SD.guard(say1(p, x)), { icon: on ? "stop" : "mic", pri: on, title: id ? "重錄" : "錄音" }), SD.btn("", () => SD.file("audio/*", false, ([f]) => SD.guard(SD.addSound(p.id + "_" + x.key, f).then((r) => keepVoice(p, x, r)))), { icon: "upload", title: "傳錄音檔" })));
    })));

  const detail = (p) => {
    const have = R.views.filter((v) => p.img[v.key]).length;
    return h("div", { class: "pad col", style: "gap:20px", key: p.id }, h("div", { class: "row top wrap", style: "gap:16px" }, p.img.anchor_head ? SD.pic(SD.url(p.img.anchor_head, 400), { alt: "頭部錨點", style: "width:150px;height:200px" }) : h("div", { class: "row", style: "gap:0" }, [180, 215, 270].map((y) => h("img", { key: y, src: SD.mannequin(p, 440, 1.95, y), alt: "灰模", style: "height:220px;aspect-ratio:0.42;margin:0 -6px" }))),
      h("div", { class: "col grow", style: "min-width:220px" }, h("h2", null, p.name), h("p", { class: "dim" }, [p.sex === "M" ? "男" : "女", p.age && p.age + " 歲", p.height && p.height + " 公分"].filter(Boolean).join("，")), h("p", null, R.build.filter((b) => Math.abs(p.build[b.key] || 0) > 0.4).map((b) => b.label + (p.build[b.key] > 0 ? b.high : b.low)).join("、") || "體型都是一般，跟別人容易撞"), p.marks && h("p", null, "特徵：" + p.marks), twins(p).length > 0 && h("p", { class: "warn" }, "體型跟 " + twins(p).map((q) => q.name).join("、") + " 太像，同框會分不出來"), h("p", { class: "dim" }, `種子圖 ${have} / ${R.views.length} 張`, p.local ? "，已在本地重新選角" : "，還沒在本地重新選角"), !p.local && headOf(p) && h("div", { class: "row wrap" }, SD.btn(waiting(p, "view_front") ? "全身正面出圖中" : "在本地重新出全身", () => ask(p, viewOf("view_front")), { off: waiting(p, "view_front") }), h("span", { class: "dim sm" }, "拿頭部錨點配你設定的體型，出 4 張給你挑")))),
      tray(p), pictures(p), outfits(p), voices(p));
  };

  /* ---------- 場景 ---------- */
  const where = () => A.lib.places.find((x) => x.id === A.ui.place) || A.lib.places[0];
  const putPlace = (label, f, key, id = where().id) => SD.editLib(label, (lib) => { const x = lib.places.find((q) => q.id === id); if (x) f(x); }, key ? key + id : "");
  const addPlace = () => { let id = ""; SD.editLib("加場景", (lib) => { id = SD.nextId([...lib.places, ...(lib.gone || [])], "SET"); lib.places.push({ id, name: "還沒取名", note: "", cams: [], last: 0 }); }); SD.go({ place: id }); };
  /* 一張照片就是一個機位。號碼用過就不再發，已經排好的分鏡才不會指到別張 */
  const addShots = (pl) => SD.file("image/*", true, async (fs) => { for (const f of fs) await SD.guard(SD.addPicture(pl.id, f, { view: "plate" }).then((m) => putPlace("加空景照片", (x) => { x.last = (x.last || 0) + 1; x.cams.push({ id: "P" + x.last, name: "機位 " + x.last, pic: m }); }, "", pl.id))); });
  const inUse = (pl) => A.film.scenes.filter((s) => s.place === pl.id).map((s) => s.id);
  const dropPlace = (pl) => { const u = inUse(pl); if (u.length) return SD.say(`${u.join("、")} 還在用這個場景，先到分鏡板換掉`); SD.editLib("拿掉場景", (lib) => { lib.places = lib.places.filter((x) => x.id !== pl.id); lib.gone = [...new Set([...(lib.gone || []), pl.id])]; }); SD.go({ place: "" }); SD.say("拿掉了 " + pl.name, { label: "復原", run: SD.undo }); };
  const chooser = () => h("div", { class: "row wrap" }, A.lib.places.length > 1 && h("div", { class: "pick" }, SD.pickOne(where().id, A.lib.places.map((x) => ({ key: x.id, label: x.name })), (v) => SD.go({ place: v }), { label: "場景" })), SD.btn("加場景", addPlace, { icon: "plus" }));
  const photos = (pl) => h("div", { class: "body", key: pl.id }, h("div", { class: "pad col", style: "gap:16px" }, chooser(),
    h("div", { class: "row" }, h("input", { type: "text", value: pl.name === "還沒取名" ? "" : pl.name, placeholder: "這個場景叫什麼，例：我的房間", "aria-label": "場景名稱", class: "grow", oninput: (e) => putPlace("改場景名字", (x) => { x.name = e.target.value || "還沒取名"; }, "place", pl.id) }), SD.btn("", () => dropPlace(pl), { icon: "trash", bare: true, title: "拿掉這個場景" })),
    h("p", { class: "dim" }, `沒有人的時候，站在你要拍的位置拍一張，一張照片就是一個機位。這支片是${A.film.ratio === "16:9" ? "橫" : "直"}的，照片也${A.film.ratio === "16:9" ? "橫" : "直"}著拍。之後在分鏡板把灰模拖到照片上，擺誰站哪裡、多大。`),
    h("p", { class: "warn" }, "放上來之前先看一眼：不要有家人、路人，也不要有看得清楚的門牌、信件、車牌。"),
    h("div", { style: "display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:16px 12px" }, pl.cams.map((c, k) => h("figure", { key: c.id, class: "col g4" }, h("div", { onclick: () => SD.look(c.pic, c.name) }, SD.pic(SD.url(c.pic, 500), { alt: c.name, style: `width:100%;aspect-ratio:${A.film.ratio.replace(":", "/")}` })), h("figcaption", { class: "row g4" }, h("input", { type: "text", value: c.name, "aria-label": "機位名稱", class: "grow", style: "border-color:transparent;padding:0;background:none", oninput: (e) => putPlace("改機位名字", (x) => { x.cams[k].name = e.target.value; }, "cam" + c.id, pl.id) }), SD.btn("", () => putPlace("拿掉空景照片", (x) => x.cams.splice(k, 1), "", pl.id), { icon: "x", bare: true, title: "拿掉這張" })))),
      h("figure", { key: "add" }, h("button", { type: "button", class: "pic none", style: `width:100%;height:auto;aspect-ratio:${A.film.ratio.replace(":", "/")}`, onclick: () => addShots(pl) }, "加空景照片")))));
  /* 整包空景一次放：檔名認得出是哪個機位、哪種燈光。認不出來的說一聲，不要亂放 */
  const pack = (pl) => SD.file("image/*", true, (fs) => SD.guard((async () => {
    const best = new Map(), got = {};
    let odd = 0;
    for (const f of fs) { const k = SD.plateKey(f.name); if (!k) odd++; else if (!best.has(k) || best.get(k).size < f.size) best.set(k, f); }      /* 同一張有大小兩種就留大的 */
    if (!best.size) return SD.say("檔名認不出來。要像 A_L1.jpg：機位、底線、燈光");
    for (const [k, f] of best) { SD.say(`放空景 ${Object.keys(got).length + 1} / ${best.size}`); got[k] = await SD.addPicture(pl.id, f, { view: k }); }
    putPlace("放整包空景", (x) => { x.img = { ...(x.img || {}), ...got }; }, "", pl.id);
    const lack = SD.plateList().filter((k) => !((where().img || {})[k])).length;
    SD.say(`放好 ${Object.keys(got).length} 張${odd ? `，${odd} 張認不出來先跳過` : ""}${lack ? `，還缺 ${lack} 張` : "，全部到齊"}`);
  })()));
  const places = () => {
    const S = window.SD_STUDIO, light = A.ui.light || "L1", pl = where(), have = SD.plateList().filter((k) => (pl.img || {})[k]).length;
    if (pl.cams) return photos(pl);
    /* 更衣室的播出中和開播前是同一張。外套還掛在衣桿上的另外一張 */
    const shots = S.cams.flatMap((c) => { const k = c.id + "_" + (c.room && light === "L1" && !(pl.img || {})[c.id + "_L1"] ? "L2" : light); return c.room && (pl.img || {})[k + "_x"] ? [[c, k], [c, k + "_x"]] : [[c, k]]; });
    return h("div", { class: "body", key: pl.id }, h("div", { class: "pad col", style: "gap:16px" }, chooser(), h("div", { class: "row wrap" }, h("h2", { class: "grow" }, pl.name), SD.seg(light, S.states.map((x) => ({ key: x.id, label: x.name })), (v) => SD.go({ light: v }))), h("p", { class: "dim" }, S.states.find((x) => x.id === light).desc),
      h("div", { class: "row wrap" }, SD.btn("一次放進整包空景", () => pack(pl), { icon: "upload" }), h("span", { class: "dim sm" }, have ? `空景圖 ${have} / ${SD.plateList().length} 張` : "棚建好了，空景圖還沒放進來。先看照尺寸算的灰模。")),
      h("div", { style: "display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:16px 12px" }, shots.map(([c, key]) => {
        const id = (pl.img || {})[key], src = id ? SD.url(id, 500) : SD.gray({ cam: c.id, light, ratio: A.film.ratio, people: [] }, 480);
        return h("figure", { key, class: "col g4" }, h("div", { onclick: id ? () => SD.look(id, SD.plateName(key)) : null }, SD.pic(src, { alt: SD.plateName(key), tag: id ? "" : "灰模", style: `width:100%;aspect-ratio:${id ? "9/16" : A.film.ratio.replace(":", "/")}` })), h("figcaption", null, h("b", null, c.id + " " + c.name), h("span", { class: "dim" }, ` ${c.mm}mm`), h("div", { class: "sm dim" }, key.endsWith("_x") ? "上鏡外套還掛在衣桿上，人沒穿外套的時候用這張。" : c.use), SD.btn(id ? "換一張" : "放空景圖", () => SD.file("image/*", false, ([f]) => SD.guard(SD.addPicture(pl.id, f, { view: key }).then((m) => putPlace("放空景圖", (x) => { x.img = { ...(x.img || {}), [key]: m }; }, "", pl.id)))), { txt: true, cls: "sm" })));
      }))));
  };

  const view = () => {
    const tab = A.ui.tab === "places" ? "places" : "people", list = sorted(), p = me();
    const add = () => { SD.editLib("加角色", (lib) => { const id = SD.nextId([...lib.people, ...(lib.gone || [])], "ACT"); lib.people.push({ id, name: "還沒取名", sex: "F", age: 30, height: 163, hair: "long", build: {}, marks: "", note: "", img: {}, outfits: [], voice: {}, local: false }); A.ui.person = id; A.ui.sheet = SD.small(); }); };
    return [
      h("div", { class: "head" }, SD.seg(tab, [{ key: "people", label: "角色 " + list.length }, { key: "places", label: "場景" }], (v) => SD.go({ tab: v })), tab === "people" && h("span", { class: "end row" }, h("label", { class: "tick" }, !SD.small() && h("span", { class: "dim" }, "排序"), SD.pickOne(A.ui.sort || "height", SORT, (v) => SD.go({ sort: v }), { label: "排序" })), SD.btn(SD.small() ? "" : "加角色", add, { icon: "plus", title: "加角色" }), SD.small() && p && SD.btn("", () => SD.go({ sheet: true }), { icon: "edit", title: "改這個人的設定" }))),
      tab === "people" && bulk(),
      tab === "places" ? places() : list.length ? [lineup(list), h("div", { class: "body", key: "detail" }, p && detail(p))] : h("div", { class: "empty" }, h("h2", null, "還沒有角色"), h("p", { class: "dim" }, "21 位種子角色放在你電腦裡，等主機接上後一次匯入。現在也可以先手動加幾位，把身高和體型填好。"), SD.btn("加角色", add, { pri: true }))
    ];
  };
  const side = () => {
    const p = me();
    if (A.ui.tab === "places" && where().cams) return h("div", { class: "insp" }, h("h2", null, where().name), h("p", { class: "dim" }, where().cams.length ? `${where().cams.length} 個機位。` : "還沒有照片。"), h("p", { class: "dim" }, "要在這裡拍的場次，到分鏡板的「場景」選它。"), inUse(where()).length > 0 && h("p", null, "這支片用到：" + inUse(where()).join("、")));
    if (A.ui.tab === "places") { const S = window.SD_STUDIO, size = (r) => `${SD.r2(r.x[1] - r.x[0])} × ${SD.r2(r.y[1] - r.y[0])} 公尺，挑高 ${r.h}`; return h("div", { class: "insp" }, h("h2", null, "尺寸"), h("p", null, "攝影棚 " + size(S.room), h("br"), "更衣室 " + size(S.side)), h("p", { class: "dim" }, `主播桌高 ${S.desk.top * 100} 公分，底下是空的，看得到腿和鞋。椅子照每個人的腿長調，${S.seat.min * 100} 到 ${S.seat.max * 100} 公分。`), h("hr"), [["", "攝影棚的站位"], ["side", "更衣室的站位"]].map(([r, t]) => h("div", { key: t, class: "col" }, h("h3", null, t), h("ul", { class: "col g4" }, S.marks.filter((m) => (m.room || "") === r).map((m) => h("li", { key: m.id }, m.name)))))); }
    if (!p) return h("div", { class: "insp" });
    return h("div", { class: "insp", key: p.id },
      h("div", { class: "row" }, h("h2", null, "基本資料"), h("span", { class: "dim3 grow" }, p.id), SD.btn("", () => { const n = p.name; SD.editLib("拿掉角色", (lib) => { lib.people = lib.people.filter((x) => x.id !== p.id); lib.gone = [...new Set([...(lib.gone || []), p.id])]; }); SD.go({ person: "", sheet: false }); SD.say("拿掉了 " + n, { label: "復原", run: SD.undo }); }, { icon: "trash", bare: true, title: "拿掉這個角色" })),
      SD.field("名字", SD.text(p.name, (v) => put("改名字", (x) => { x.name = v; }, "name"))),
      h("div", { class: "pair" }, SD.field("身高（公分）", SD.num(p.height, (v) => put("改身高", (x) => { x.height = v; }), { min: 140, max: 210, label: "身高" })), SD.field("年齡", SD.num(p.age, (v) => put("改年齡", (x) => { x.age = v; }), { min: 18, max: 99, label: "年齡" }))),
      h("div", { class: "pair" }, SD.field("性別", SD.pickOne(p.sex, [{ key: "F", label: "女" }, { key: "M", label: "男" }], (v) => put("改性別", (x) => { x.sex = v; }))), SD.field("頭髮", SD.pickOne(p.hair, [["long", "長髮"], ["bob", "及肩"], ["bun", "包頭"], ["short", "短髮"], ["cap", "戴帽子"], ["mask", "蒙面"], ["bald", "光頭"]].map(([key, label]) => ({ key, label })), (v) => put("改頭髮", (x) => { x.hair = v; })))),
      h("div", { class: "col sec" }, h("h3", null, "體型"), h("p", { class: "sm dim" }, "把每個人拉開，不要全部同一個模子。左邊的灰模會跟著變。"), R.build.map((b) => h("label", { key: b.key, class: "slide" }, h("span", null, b.label), h("small", null, b.low), h("input", { type: "range", min: b.key === "stoop" ? 0 : -2, max: 2, step: 0.1, value: p.build[b.key] || 0, oninput: (e) => put("改" + b.label, (x) => { x.build[b.key] = +e.target.value; }, "b" + b.key), "aria-valuetext": ["很" + b.low, "偏" + b.low, "一般", "偏" + b.high, "很" + b.high][say(p.build[b.key] || 0)] }), h("small", null, b.high)))),
      SD.field("特徵", SD.text(p.marks, (v) => put("改特徵", (x) => { x.marks = v; }, "marks"), { area: 2, place: "痣、疤、眉形。一眼認得出來的地方" }), "年齡感要準。寫實際歲數，不要寫「成熟」「年輕」。"),
      SD.field("平常穿什麼", SD.text(p.wear || "", (v) => put("改穿著", (x) => { x.wear = v; }, "wear"), { area: 2, place: "例：灰色帽T、牛仔褲、白布鞋" }), "在本地重新出全身的時候照這個穿。"),
      SD.tick(!!p.local, (v) => put("改選角狀態", (x) => { x.local = v; }), "已經在本地重新選角，種子圖不要蓋掉"));
  };
  SD.boards.push({ key: "people", label: "選角", icon: "people", view, side, count: () => 0 });
})();
