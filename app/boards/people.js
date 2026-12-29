/* 選角：身高排排站，點進去看三視圖、表情、服裝。場景也放這裡。 */
(() => {
  const SD = window.SD, h = SD.h, A = SD.app, R = SD.R;
  const SORT = [{ key: "height", label: "身高" }, { key: "id", label: "編號" }, { key: "age", label: "年齡" }];
  const sorted = () => { const k = A.ui.sort || "height"; return [...A.lib.people].sort((a, b) => (k === "id" ? (a.id < b.id ? -1 : 1) : (a[k] || 0) - (b[k] || 0) || (a.id < b.id ? -1 : 1))); };
  const me = () => A.lib.people.find((p) => p.id === A.ui.person) || A.lib.people[0];
  const put = (label, f, key) => SD.editLib(label, (lib) => f(lib.people.find((p) => p.id === A.ui.person)), key ? key + A.ui.person : "");
  const say = (v) => (v <= -1.25 ? 0 : v < -0.4 ? 1 : v <= 0.4 ? 2 : v < 1.25 ? 3 : 4);

  /* 兩個人的體型有多像：身高差 3 公分以內，而且六項體型都差不多，就提醒 */
  const alike = (a, b) => { if (Math.abs((a.height || 0) - (b.height || 0)) > 3) return false; let d = 0; for (const x of R.build) d += Math.pow((a.build[x.key] || 0) - (b.build[x.key] || 0), 2); return Math.sqrt(d) < 1.05; };
  const twins = (p) => A.lib.people.filter((q) => q !== p && q.sex === p.sex && alike(p, q));

  const lineup = (list) => {
    const H = SD.small() ? 210 : 240, lo = 0, hi = 200, y = (cm) => ((cm - lo) / (hi - lo)) * H, marks = [150, 160, 170, 180, 190];
    return h("div", { class: "lineup" }, h("div", { class: "lineup-in" }, marks.map((m) => h("div", { key: "m" + m, class: "cm", style: `bottom:${38 + y(m)}px` }, (!SD.small() || m % 20 === 10) && h("span", null, m))),
      list.map((p) => h("button", { type: "button", key: p.id, "aria-pressed": String(p.id === A.ui.person), title: `${p.name} ${p.height} 公分`, onclick: () => SD.go({ person: p.id, sheet: false }) }, h("img", { src: SD.mannequin(p, H * 2), alt: "", draggable: "false" }), h("span", null, p.name, h("br"), h("b", { style: "font-weight:400;color:var(--ink2)" }, p.height || "沒填"))))));
  };
  const pictures = (p) => {
    const groups = [...new Set(R.views.map((v) => v.group))];
    return h("div", { class: "groups" }, groups.map((g) => h("div", { key: g, class: "col" }, h("h3", null, g), h("div", { class: "views" }, R.views.filter((v) => v.group === g).map((v) => {
      const id = p.img[v.key], up = () => SD.file("image/*", false, ([f]) => SD.guard(SD.addPicture(p.id, f, { view: v.key }).then((m) => put("換" + v.label, (x) => { x.img[v.key] = m; }))));
      return h("figure", { key: v.key }, id ? h("div", { onclick: () => SD.look(id, v.label) }, SD.pic(SD.url(id, 400), { alt: v.label })) : h("button", { type: "button", class: "pic none", style: "width:100%;height:auto;aspect-ratio:3/4", onclick: up }, "放圖"), h("figcaption", { class: "row g4" }, h("span", { class: "grow" }, v.label), id && SD.btn("換", up, { txt: true, cls: "sm" })));
    })))));
  };
  SD.look = (id, name) => { const src = SD.url(id, 900); SD.ask(() => [h("img", { src, alt: name, style: "max-width:100%;max-height:72dvh;margin:0 auto;object-fit:contain" }), h("div", { class: "row" }, h("span", { class: "grow dim" }, name + " " + id), SD.btn("關掉", SD.shut))]); };

  const outfits = (p) => h("div", { class: "col" }, h("h3", null, "衣服狀態"), h("p", { class: "dim sm" }, "同一套衣服的每種狀態各放一張（外套穿著、脫到一半、只剩襯衫、袖子捲起來）。衣服有變化的 cut 會拿這裡的圖當參考，不讓模型自己想。"),
    h("div", { class: "views" }, (p.outfits || []).map((o, k) => h("figure", { key: o.id }, h("div", { onclick: () => SD.look(o.id, o.name) }, SD.pic(SD.url(o.id, 400), { alt: o.name })), h("figcaption", { class: "row g4" }, h("input", { type: "text", value: o.name, "aria-label": "衣服狀態的名字", style: "border-color:transparent;padding:0;background:none", oninput: (e) => put("改衣服名字", (x) => { x.outfits[k].name = e.target.value; }, "outfit" + k) }), SD.btn("", () => put("拿掉衣服", (x) => x.outfits.splice(k, 1)), { icon: "x", bare: true, title: "拿掉" })))),
      h("figure", { key: "add" }, h("button", { type: "button", class: "pic none", style: "width:100%;height:auto;aspect-ratio:3/4", onclick: () => SD.file("image/*", true, async (fs) => { for (const f of fs) await SD.guard(SD.addPicture(p.id, f, { view: "outfit" }).then((m) => put("加衣服", (x) => { (x.outfits = x.outfits || []).push({ id: m, name: f.name.replace(/\.\w+$/, "") }); }))); }) }, "加圖"))));
  /* 參考錄音：照著稿子唸最省事。唸別的也行，但要把實際講的字打進來，模型要對著字才學得像 */
  const fits = (sec, text) => { const n = String(text).replace(/[^\p{L}\p{N}]/gu, "").length / sec; return n >= 1.8 && n <= 8; };
  const keepVoice = (p, how, r) => {
    put("加聲音參考", (x) => { x.voice = { ...(x.voice || {}), [how.key]: r.id }; x.said = { ...(x.said || {}) }; delete x.said[how.key]; });
    SD.say(r.dur < 3 || r.dur > 20 ? `這段 ${r.dur.toFixed(1)} 秒。5 到 10 秒最剛好，太短學不像，太長會拖慢。` : fits(r.dur, how.read) ? "放好了。不是照稿子唸的話，把實際講的字改進去" : "長度跟稿子差很多。不是照稿子唸的話，把實際講的字改進去，不然會學歪");
  };
  let mic = "";                                             /* 正在錄哪一個人的哪一種語氣 */
  const say1 = async (p, how) => {
    if (SD.sound.recording) { const b = await SD.sound.finish(); mic = ""; SD.draw(); if (b) keepVoice(p, how, await SD.addSound(p.id + "_" + how.key, b)); return; }
    if (!SD.sound.canRecord()) return SD.say("這裡錄不了音（預覽頁不給用麥克風，或瀏覽器沒開放）。可以先用手機錄好再上傳。");
    try { mic = p.id + how.key; await SD.sound.record(); } catch (e) { mic = ""; SD.say("麥克風沒有開。到瀏覽器設定允許這個網站用麥克風，再按一次。"); }
  };
  const voices = (p) => h("div", { class: "col" }, h("h3", null, "聲音參考"), h("p", { class: "dim sm" }, "機器模仿的是錄音裡的語氣，不看文字指令。一種語氣錄一段，5 到 10 秒，先錄播報和氣音最划算。用你自己的聲音，或同意的人的。"),
    h("ul", { class: "voices" }, R.how.map((x) => {
      const id = p.voice && p.voice[x.key], on = mic === p.id + x.key && SD.sound.recording, text = ((p.said || {})[x.key]) || x.read, sec = ((A.media.get(id) || {}).dur) || 0;
      return h("li", { key: x.key }, h("b", null, x.label), h("div", { class: "col g4 grow" }, id ? h("input", { type: "text", value: text, "aria-label": x.label + "這段錄音講的字", oninput: (e) => put("改錄音的字", (y) => { y.said = { ...(y.said || {}), [x.key]: e.target.value }; }, "said" + x.key) }) : h("p", { class: "dim" }, "照著唸：「" + x.read + "」"), id && sec > 0 && !fits(sec, text) && h("p", { class: "sm warn" }, "字數跟錄音長度對不起來，看一下是不是漏字")),
        h("span", { class: "row g4" }, id && [h("span", { class: "dim sm nw" }, sec.toFixed(1) + " 秒"), SD.btn("", () => SD.guard(SD.sound.one({ id, audio: id, face: "cam" })), { icon: "play", bare: true, title: "聽" })], SD.btn(on ? `停止 ${SD.sound.recSec().toFixed(1)}` : "", () => SD.guard(say1(p, x)), { icon: on ? "stop" : "mic", pri: on, title: id ? "重錄" : "錄音" }), SD.btn("", () => SD.file("audio/*", false, ([f]) => SD.guard(SD.addSound(p.id + "_" + x.key, f).then((r) => keepVoice(p, x, r)))), { icon: "upload", title: "傳錄音檔" })));
    })));

  const detail = (p) => {
    const have = R.views.filter((v) => p.img[v.key]).length;
    return h("div", { class: "pad col", style: "gap:20px", key: p.id }, h("div", { class: "row top wrap", style: "gap:16px" }, p.img.anchor_head ? SD.pic(SD.url(p.img.anchor_head, 400), { alt: "頭部錨點", style: "width:150px;height:200px" }) : h("div", { class: "row", style: "gap:0" }, [180, 215, 270].map((y) => h("img", { key: y, src: SD.mannequin(p, 440, 1.95, y), alt: "灰模", style: "height:220px;margin:0 -6px" }))),
      h("div", { class: "col grow", style: "min-width:220px" }, h("h2", null, p.name), h("p", { class: "dim" }, [p.sex === "M" ? "男" : "女", p.age && p.age + " 歲", p.height && p.height + " 公分"].filter(Boolean).join("，")), h("p", null, R.build.filter((b) => Math.abs(p.build[b.key] || 0) > 0.4).map((b) => b.label + (p.build[b.key] > 0 ? b.high : b.low)).join("、") || "體型都是一般，跟別人容易撞"), p.marks && h("p", null, "特徵：" + p.marks), twins(p).length > 0 && h("p", { class: "warn" }, "體型跟 " + twins(p).map((q) => q.name).join("、") + " 太像，同框會分不出來"), h("p", { class: "dim" }, `種子圖 ${have} / ${R.views.length} 張`, p.local ? "，已在本地重新選角" : "，還沒在本地重新選角"))),
      pictures(p), outfits(p), voices(p));
  };

  /* ---------- 場景 ---------- */
  const places = () => {
    const S = window.SD_STUDIO, light = A.ui.light || "L1", pl = A.lib.places[0];
    return h("div", { class: "body" }, h("div", { class: "pad col", style: "gap:16px" }, h("div", { class: "row wrap" }, h("h2", { class: "grow" }, pl.name), SD.seg(light, S.states.map((x) => ({ key: x.id, label: x.name })), (v) => SD.go({ light: v }))), h("p", { class: "dim" }, S.states.find((x) => x.id === light).desc + " 下面是照規格尺寸算的灰模，還沒進 Blender。等你點頭才建。"),
      h("div", { style: "display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:16px 12px" }, S.cams.map((c) => {
        const key = c.id + "_" + light, id = (pl.img || {})[key], src = id ? SD.url(id, 500) : SD.gray({ cam: c.id, light, ratio: A.film.ratio, people: [] }, 480);
        return h("figure", { key: c.id, class: "col g4" }, SD.pic(src, { alt: c.name, tag: id ? "你的空景圖" : "灰模", style: `width:100%;aspect-ratio:${A.film.ratio.replace(":", "/")}` }), h("figcaption", null, h("b", null, c.id + " " + c.name), h("span", { class: "dim" }, ` ${c.mm}mm`), h("div", { class: "sm dim" }, c.use), SD.btn(id ? "換空景圖" : "放空景圖", () => SD.file("image/*", false, ([f]) => SD.guard(SD.addPicture(pl.id, f, { view: key }).then((m) => SD.editLib("放空景圖", (lib) => { const x = lib.places[0]; x.img = { ...(x.img || {}), [key]: m }; })))), { txt: true, cls: "sm" })));
      }))));
  };

  const view = () => {
    const tab = A.ui.tab === "places" ? "places" : "people", list = sorted(), p = me();
    const add = () => { SD.editLib("加角色", (lib) => { const id = SD.nextId(lib.people, "ACT"); lib.people.push({ id, name: "還沒取名", sex: "F", age: 30, height: 163, hair: "long", build: {}, marks: "", note: "", img: {}, outfits: [], voice: {}, local: false }); A.ui.person = id; A.ui.sheet = SD.small(); }); };
    return [
      h("div", { class: "head" }, SD.seg(tab, [{ key: "people", label: "角色 " + list.length }, { key: "places", label: "場景" }], (v) => SD.go({ tab: v })), tab === "people" && h("span", { class: "end row" }, h("label", { class: "tick" }, !SD.small() && h("span", { class: "dim" }, "排序"), SD.pickOne(A.ui.sort || "height", SORT, (v) => SD.go({ sort: v }), { label: "排序" })), SD.btn(SD.small() ? "" : "加角色", add, { icon: "plus", title: "加角色" }), SD.small() && p && SD.btn("", () => SD.go({ sheet: true }), { icon: "edit", title: "改這個人的設定" }))),
      tab === "places" ? places() : list.length ? [lineup(list), h("div", { class: "body", key: "detail" }, p && detail(p))] : h("div", { class: "empty" }, h("h2", null, "還沒有角色"), h("p", { class: "dim" }, "21 位種子角色放在你電腦裡，等主機接上後一次匯入。現在也可以先手動加幾位，把身高和體型填好。"), SD.btn("加角色", add, { pri: true }))
    ];
  };
  const side = () => {
    const p = me();
    if (A.ui.tab === "places") { const S = window.SD_STUDIO, r = S.room; return h("div", { class: "insp" }, h("h2", null, "尺寸"), h("p", null, `${(r.x[1] - r.x[0]).toFixed(1)} × ${(r.y[1] - r.y[0]).toFixed(1)} 公尺，挑高 ${r.h.toFixed(1)}`), h("p", { class: "dim" }, `桌面高 ${S.desk.top * 100} 公分。椅子照每個人的腿長調，${S.seat.min * 100} 到 ${S.seat.max * 100} 公分。`), h("hr"), h("h3", null, "站位"), h("ul", { class: "col g4" }, S.marks.map((m) => h("li", { key: m.id }, m.name)))); }
    if (!p) return h("div", { class: "insp" });
    return h("div", { class: "insp", key: p.id },
      h("div", { class: "row" }, h("h2", null, "基本資料"), h("span", { class: "dim3 grow" }, p.id), SD.btn("", () => { const n = p.name; SD.editLib("拿掉角色", (lib) => { lib.people = lib.people.filter((x) => x.id !== p.id); }); SD.go({ person: "", sheet: false }); SD.say("拿掉了 " + n, { label: "復原", run: SD.undo }); }, { icon: "trash", bare: true, title: "拿掉這個角色" })),
      SD.field("名字", SD.text(p.name, (v) => put("改名字", (x) => { x.name = v; }, "name"))),
      h("div", { class: "pair" }, SD.field("身高（公分）", SD.num(p.height, (v) => put("改身高", (x) => { x.height = v; }), { min: 140, max: 210, label: "身高" })), SD.field("年齡", SD.num(p.age, (v) => put("改年齡", (x) => { x.age = v; }), { min: 18, max: 99, label: "年齡" }))),
      h("div", { class: "pair" }, SD.field("性別", SD.pickOne(p.sex, [{ key: "F", label: "女" }, { key: "M", label: "男" }], (v) => put("改性別", (x) => { x.sex = v; }))), SD.field("頭髮", SD.pickOne(p.hair, [["long", "長髮"], ["bob", "及肩"], ["bun", "包頭"], ["short", "短髮"], ["cap", "戴帽子"], ["mask", "蒙面"], ["bald", "光頭"]].map(([key, label]) => ({ key, label })), (v) => put("改頭髮", (x) => { x.hair = v; })))),
      h("div", { class: "col sec" }, h("h3", null, "體型"), h("p", { class: "sm dim" }, "把每個人拉開，不要全部同一個模子。左邊的灰模會跟著變。"), R.build.map((b) => h("label", { key: b.key, class: "slide" }, h("span", null, b.label), h("small", null, b.low), h("input", { type: "range", min: b.key === "stoop" ? 0 : -2, max: 2, step: 0.1, value: p.build[b.key] || 0, oninput: (e) => put("改" + b.label, (x) => { x.build[b.key] = +e.target.value; }, "b" + b.key), "aria-valuetext": ["很" + b.low, "偏" + b.low, "一般", "偏" + b.high, "很" + b.high][say(p.build[b.key] || 0)] }), h("small", null, b.high)))),
      SD.field("特徵", SD.text(p.marks, (v) => put("改特徵", (x) => { x.marks = v; }, "marks"), { area: 2, place: "痣、疤、眉形。一眼認得出來的地方" }), "年齡感要準。寫實際歲數，不要寫「成熟」「年輕」。"),
      SD.tick(!!p.local, (v) => put("改選角狀態", (x) => { x.local = v; }), "已經在本地重新選角，種子圖不要蓋掉"));
  };
  SD.boards.push({ key: "people", label: "選角", icon: "people", view, side, count: () => 0 });
})();
