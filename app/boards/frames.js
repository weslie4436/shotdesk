/* 首尾幀：左右並排，一起放大看臉和手；挑候選圖、指定參考圖、把前一個 cut 的尾幀接過來。 */
(() => {
  const SD = window.SD, h = SD.h, A = SD.app, R = SD.R;
  const wide = () => A.film.ratio === "16:9";
  const z = { k: 1, x: 0.5, y: 0.5, spot: "" };
  const edit = (label, f, key, at) => SD.editCut(label, f, key, at);
  const owner = (s, c) => SD.full(A.film.id, s.id, c.id);
  const clampZ = () => { const m = 0.5 / z.k; z.x = Math.min(1 - m, Math.max(m, z.x)); z.y = Math.min(1 - m, Math.max(m, z.y)); };
  const zoomTo = (k, x, y, spot = "") => { Object.assign(z, { k: Math.max(1, Math.min(8, k)), x, y, spot }); clampZ(); SD.draw(); };
  const fingers = new Map();

  const big = (s, i, which) => {
    const f = SD.frameOf(s, i, which, 900), sp = z.spot && z.k > 1 ? SD.spotOf(s, i, which, z.spot) : z, q = { ...z, x: sp.x, y: sp.y }, m = 0.5 / q.k;
    q.x = Math.min(1 - m, Math.max(m, q.x)); q.y = Math.min(1 - m, Math.max(m, q.y));
    const at = (e, el) => { const r = el.getBoundingClientRect(); return { x: q.x + ((e.clientX - r.left) / r.width - 0.5) / q.k, y: q.y + ((e.clientY - r.top) / r.height - 0.5) / q.k }; };
    return h("div", {
      class: "big" + (A.ui.which === which ? " on" : "") + (z.k > 1 ? " zoomed" : ""),
      onwheel: (e) => { e.preventDefault(); const p = at(e, e.currentTarget), k = Math.max(1, Math.min(8, z.k * Math.exp(-e.deltaY * 0.0016))), r = z.k / k; zoomTo(k, p.x + (q.x - p.x) * r, p.y + (q.y - p.y) * r); },
      onpointerdown: (e) => {
        const el = e.currentTarget; fingers.set(e.pointerId, [e.clientX, e.clientY]);
        if (A.ui.which !== which) SD.go({ which });
        if (fingers.size === 2) { const [a, b] = [...fingers.values()]; z.pinch = { d: Math.hypot(a[0] - b[0], a[1] - b[1]), k: z.k }; }
        const r = el.getBoundingClientRect(), p0 = at(e, el), from = { x: q.x, y: q.y }; z.spot = "";
        SD.drag(e, (dx, dy, v) => {
          fingers.set(v.pointerId, [v.clientX, v.clientY]);
          if (z.pinch && fingers.size === 2) { const [a, b] = [...fingers.values()]; zoomTo((z.pinch.k * Math.hypot(a[0] - b[0], a[1] - b[1])) / z.pinch.d, z.x, z.y); return; }
          if (z.k > 1) zoomTo(z.k, from.x - dx / r.width / z.k, from.y - dy / r.height / z.k);
        }, (moved, v) => { fingers.delete(v.pointerId); if (z.pinch) { z.pinch = null; return; } if (!moved) { if (z.k > 1) zoomTo(1, 0.5, 0.5); else zoomTo(3, p0.x, p0.y); } });
      }
    }, f.src && h("img", { src: f.src, alt: which === "first" ? "首幀" : "尾幀", draggable: "false", style: `transform:translate(${(0.5 - q.x * q.k) * 100}%,${(0.5 - q.y * q.k) * 100}%) scale(${q.k})` }), !f.set && h("span", { class: "pic", style: "position:absolute;left:0;bottom:0;background:none;width:100%;height:24px" }, h("span", { class: "tag" }, f.real ? "還沒選圖，這是空景加灰模" : "還沒選圖，這是站位灰模")));
  };

  const setPic = (s, i, which, id) => {
    const next = s.cuts[i + 1];
    let same = 0;
    edit(which === "first" ? "選首幀" : "選尾幀", (sc, x) => { if (which === "first") { x.first = id; if (id && x.link !== "none") x.link = "none"; } else x.last = id; same = SD.ladder.samePic(A.film, sc, x, which); }, "", { scene: s.id, cut: s.cuts[i].id });
    if (same) return SD.say(`驗證片裡同站位的 ${same} 個地方也一起換了，這樣比才公平`);
    if (which === "last" && next && next.link === "still") SD.say(`${next.id} 的首幀接著這張，也一起換了`);
  };
  const upload = (s, i, which) => SD.file("image/*", true, async (fs) => { let one = ""; for (const f of fs) { const id = await SD.addPicture(owner(s, s.cuts[i]), f, { which, place: SD.placeOf(s).id }).catch((e) => { SD.say(e.message); return ""; }); one = one || id; } if (one) setPic(s, i, which, one); });
  /* 站位的灰模圖一起附上，出圖的模型照它擺人 */
  const queue = async (s, c, which, rough) => { const layout = await SD.grayPicture(owner(s, c), SD.block(A.film, s, s.cuts.indexOf(c), which)); return SD.addJob("still", { scene: s.id, cut: c.id, which, count: 4, layout, ...(rough ? { rough: true } : {}), ...((A.media.get(layout) || {}).real ? { real: true } : {}) }); };
  /* 正式的尾幀是照挑好的首幀畫的，衣服和光線才接得起來。首幀還沒挑（或只有構圖），就講一聲 */
  const begun = (s, i) => { const m = A.media.get(SD.firstOf(s, i).id); return !!m && !m.rough; };
  const order = async (s, c, which, rough) => { await queue(s, c, which, rough); SD.say((SD.home && SD.home.on() ? `排進去了，出好會放在下面${rough ? "給你看構圖" : "讓你挑"}` : `記下來了，電腦接上後會先出 4 張給你${rough ? "看構圖" : "挑"}`) + (which === "last" && !rough && !begun(s, s.cuts.indexOf(c)) ? "。首幀還沒挑，這幾張尾幀沒辦法照著它畫" : "")); };
  const waits = (s, c, which, rough) => A.jobs.some((j) => j.kind === "still" && j.cut === c.id && j.scene === s.id && j.which === which && !!j.rough === !!rough && j.state === "queued");
  /* 整場一次排。要出圖的格子：關掉的、用參考圖拍的、首幀接前一個尾幀的、這一刻沒有人的，不用出 */
  const cells = (s) => s.cuts.flatMap((c, i) => { const f = SD.firstOf(s, i); return c.on === false || c.route === "ref" ? [] : [["first", f.id], ["last", c.last]].filter(([w]) => !(w === "first" && f.prev) && SD.block(A.film, s, i, w).people.length > 0).map(([w, id]) => [c, w, id]); });
  /* 裡面還沒有圖、沒有候選、也沒在排隊的。手上只有構圖的，正式的還要出 */
  const bare = (s, rough, which) => { const ok = (x) => !!x && (rough || !x.rough); return cells(s).filter(([c, w, id]) => (!which || w === which) && !ok(A.media.get(id)) && !waits(s, c, w, rough) && !SD.mediaOf(owner(s, c), "still").some((x) => (x.which || "first") === w && ok(x))); };
  const whole = (sid) => SD.ask(() => {
    const s = A.film.scenes.find((x) => x.id === sid); if (!s) return [h("p", null, "這場不在了"), SD.btn("關掉", SD.shut)];
    const go = async (l, rough) => { const film = A.film.id, made = []; SD.shut(); SD.say(`正在排 ${l.length} 格…`);
      for (const [c, w] of l) if (A.film.id === film) made.push((await queue(s, c, w, rough)).id);
      SD.say(`${SD.home && SD.home.on() ? "排進去了" : "記下來了，電腦接上後會先出"}：${made.length} 格，每格 4 張`, { label: "收回", run: () => { for (const id of made) if (A.jobs.some((x) => x.id === id && x.state === "queued")) SD.dropJob(id); } }); };
    const row = (name, l, rough, say) => h("div", { class: "row", key: name }, h("div", { class: "grow" }, h("b", null, name), h("p", { class: "sm dim" }, [l.length ? `大概 ${SD.mins(l.length * 4 * SD.stillMin({ rough }))}` : "每一格都有了", l.length && say].filter(Boolean).join("。"))), SD.btn(l.length ? `排 ${l.length} 格` : "都有了", () => SD.guard(go(l, rough)), { off: !l.length, title: name }));
    const ends = bare(s, false, "last"), alone = ends.filter(([c]) => !begun(s, s.cuts.indexOf(c))).length;
    if (!cells(s).length) return [h("h2", null, `${s.id} 整場出圖`), h("p", null, "這場還沒有人入鏡，先不用出圖。到「寫戲」寫好誰在場，再回來排。"), h("div", { class: "acts" }, SD.btn("關掉", SD.shut))];
    return [h("h2", null, `${s.id} 整場出圖`), h("p", { class: "dim" }, "還沒有圖的那幾格，照現在的站位一次排進去，每格 4 張給你挑。"),
      row("看構圖", bare(s, true), true, "首幀尾幀都出，臉先不算數"), row("正式的首幀", bare(s, false, "first"), false), row("正式的尾幀", ends, false, alone ? `尾幀是照挑好的首幀畫的，有 ${alone} 格的首幀還沒挑，先挑再排，衣服和光線比較接得起來` : ends.length ? "照你挑好的首幀畫" : ""),
      h("p", { class: "sm dim" }, "首幀接著前一個 cut 的、這一刻還沒有人的，不用出，沒算在裡面。"), h("div", { class: "acts" }, SD.btn("關掉", SD.shut))];
  });

  const under = (s, i, which) => {
    const c = s.cuts[i], f = SD.firstOf(s, i), id = which === "last" ? c.last : f.id, m = id && A.media.get(id), prev = s.cuts[i - 1];
    const odd = m && m.w && Math.abs(m.w / m.h - (wide() ? 1.8 : 0.5556)) > 0.03;
    const linked = which === "first" && f.prev;
    /* 站位排好了、這一刻還沒有人走進來：不用請機器畫，空景圖就是這一格 */
    const now = !m && !linked && SD.block(A.film, s, i, which), nobody = now && !now.people.length, plate = nobody && (now.photo ? now.pic : SD.realOf(now));
    const late = SD.oldSuit(s, id).map(SD.nameOf), moved = SD.oldPlace(s, id);
    const small = SD.slim(), off = !linked && id && SD.btn("", () => setPic(s, i, which, null), { icon: "x", bare: true, title: "拿掉這張" });
    return h("div", { class: "col g4" }, small && h("div", { class: "row" }, h("b", null, which === "first" ? "首幀" : "尾幀"), h("span", { class: "end" }, off)), h("div", { class: "row wrap g4" }, !small && h("b", { style: "margin-right:4px" }, which === "first" ? "首幀" : "尾幀"),
      which === "first" && prev && (linked ? SD.btn(`已接 ${prev.id} 的尾幀`, () => edit("首幀自己選", (sc, x) => { x.first = x.first || f.id; x.link = "none"; }), { icon: "link", on: true, title: "按一下改成自己選" }) : SD.btn(`接 ${prev.id} 的尾幀`, () => { edit("接前一個尾幀", (sc, x) => { x.link = "still"; }); if (!prev.last) SD.say(`${prev.id} 還沒有尾幀，選好之後這裡會自己跟上`); }, { icon: "link" })),
      !linked && SD.btn("", () => upload(s, i, which), { icon: "upload", title: "傳一張圖" }), !linked && h("span", { class: "row g4" }, SD.btn("看構圖", () => SD.guard(order(s, c, which, true)), { off: waits(s, c, which, true), title: "快快出 4 張，看構圖和站位。臉像不像先不管" }), SD.btn(small ? "正式" : "出正式的", () => SD.guard(order(s, c, which)), { off: waits(s, c, which), title: "照同一張站位圖出 4 張正式的。臉會跟本人比，不像的會補" }), !small && off)),
      h("p", { class: "sm " + (odd ? "warn" : "dim") }, linked ? (f.from === "still" ? "跟前一個 cut 是同一張圖，接起來才不會跳" : SD.LINK[f.from].hint) : odd ? `原圖 ${m.w}×${m.h}，不是 ${A.film.ratio}，會裁成畫面上這樣` : m ? (m.gray ? "灰模示範圖，不是成品" : m.rough ? "這張只看構圖，臉不算數。正式的要再出：站位照舊，手和衣服會重畫。" : `${m.w}×${m.h}`) : nobody ? ["這一刻還沒有人。", plate && SD.btn("直接用空景圖", () => setPic(s, i, which, plate), { txt: true, title: "不用請機器出圖，拿這個機位的空景圖當這一格" })] : "還沒選"),
      moved && h("p", { class: "sm warn" }, `這是「${moved}」的圖。場景換過了，要重出。`),
      late.length > 0 && h("p", { class: "sm warn" }, `${late.join("、")}穿的是之前那套。這場後來換了衣服，要重出一張。`));
  };

  /* ---------- 跟本人比：圖裡每個人的臉和身體裁出來，放在核准的照片旁邊，一樣大。裁哪裡照站位圖記的（app/previz.js 的 seen）；自己傳的圖沒有記，就放整張 ---------- */
  const pool = (s, c) => SD.mediaOf(A.ui.pool === "scene" ? SD.full(A.film.id, s.id) : owner(s, c), "still");
  const photo = (p, ...keys) => keys.map((k) => p.img[k]).find(Boolean), someone = (c) => c.who.some((w) => { const p = SD.who(w); return p && photo(p, ...R.views.map((v) => v.key)); });
  const FACE = 0.75, BODY = 0.5625, TURNS = { face: [["face_front", "正面"], ["face_3q", "半側"], ["face_side", "側面"]], body: [["view_front", "正面"], ["view_side", "側面"], ["view_back", "背面"]] }; let angle = {};
  /* 一格。shape 是框的寬除以高，同一排照它分寬度就會一樣高（app/style.css 的 .tile）；next 有給的可以點 */
  const tile = (key, shape, src, say, o = {}) => h(o.next ? "button" : "figure", { key, ...(o.next ? { type: "button", onclick: o.next, title: "點一下換角度" } : {}), class: "tile", style: `--s:${shape}` }, h("span", { class: "pic " + (o.cls || "") }, src && h("img", { src, alt: say, draggable: "false", style: o.style })), h("span", { class: "sm dim row g4" }, say, o.next && SD.icon("swap", 12)));
  /* 只露出圖上的一塊：左右以 x 為中間，從 top 往下 tall（都是佔整張圖的幾成） */
  const part = (x, top, tall) => `position:absolute;width:auto;max-width:none;height:${100 / tall}%;left:50%;top:${(-100 * top) / tall}%;transform:translateX(${-100 * x}%)`;
  /* 核准的照片先給照站位該有的那個角度。機器常常把側身的人轉回正面，所以點一下能換，換到哪張記在 angle，視窗重開才忘掉。own 是穿著這場這套的定裝照，沒有就不列 */
  const turned = (p, what, first, own) => {
    const has = [...(own ? [[own, "穿這場的"]] : []), ...TURNS[what].filter(([k]) => p.img[k])], key = p.id + what, find = (k) => has.findIndex((x) => x[0] === k), at = Math.max(0, find(angle[key]) < 0 ? find(first) : find(angle[key]));
    return has.length ? { id: p.img[has[at][0]] || has[at][0], say: "，" + has[at][1], next: has.length > 1 && (() => { angle[key] = has[(at + 1) % has.length][0]; SD.draw(); }) } : { id: what === "face" ? photo(p, "anchor_head", "anchor_face") : "", say: "" };
  };
  const beside = (s, m, r) => {
    const p = SD.who(r.who), src = SD.url(m.id, 900), look = Math.abs(r.look || 0), turn = Math.abs(r.body || 0), tall = (p.height || 165) / 100, room = tall + 0.16, suit = SD.suit((s.wear || {})[p.id]), fit = suit && ((p.outfits || []).find((o) => o.wear === suit.id && A.media.has(o.id)) || {}).id;
    const hid = r.out ? "頭沒入鏡" : r.head < 0.25 ? "頭被擋住了" : look > 115 ? "背對鏡頭，看不到臉" : "", face = !hid && turned(p, "face", look < 28 ? "face_front" : look < 75 ? "face_3q" : "face_side");
    const body = p.local ? turned(p, "body", turn > 130 ? "view_back" : turn > 75 ? "view_side" : fit || "view_front", fit) : {}, at = body.id ? SD.bodyAt(p, body.id) : { m: 1 / 2.05, top: 1 - tall / 2.05 };
    return h("div", { key: p.id, class: "col g4" }, h("div", { class: "row" }, h("h3", null, p.name), hid && h("span", { class: "sm dim" }, hid)), h("div", { class: "versus" },
      !hid && tile("f1", FACE, src, "這張", { style: part(r.x, r.y - 0.18 * r.m, 0.36 * r.m) }), face && face.id && tile("f2", FACE, SD.url(face.id, 600), "核准的臉" + face.say, { cls: "fill top", next: face.next }),
      tile("b1", BODY, src, "這張", { style: part(r.x, r.out ? 0 : r.y - 0.195 * r.m, room * r.m) }), tile("b2", BODY, body.id ? SD.url(body.id, 900) : SD.mannequin(p, 900, 2.05, turn > 130 ? 0 : turn > 75 ? 270 : 180), body.id ? "核准的全身" + body.say : "你設定的體型", { style: part(0.5, at.top - 0.08 * at.m, room * at.m), next: body.next }),
      suit && suit.img && !(fit && body.id === fit) && tile("w", BODY, SD.url(suit.img, 600), "這場要穿的")));
  };
  const versus = (sid, cid, which, id) => { angle = {}; SD.ask(() => {
    const s = A.film.scenes.find((x) => x.id === sid), i = s ? s.cuts.findIndex((x) => x.id === cid) : -1, all = i < 0 ? [] : pool(s, s.cuts[i]), k = all.findIndex((m) => m.id === id), m = all[k];
    if (!m) return [h("p", null, "這張圖不在了"), SD.btn("關掉", SD.shut)];
    const c = s.cuts[i], other = m.face ? all.find((x) => x.id === m.face) : all.find((x) => x.face === m.id), step = (d) => { id = all[(k + d + all.length) % all.length].id; SD.draw(); }, cur = which === "last" ? c.last : SD.firstOf(s, i).id;
    const at = (m.seen || []).filter((r) => r.m && r.size > 0 && SD.who(r.who)).sort((a, b) => a.x - b.x), said = SD.faceSay(m, all);
    return [h("div", { class: "row" }, h("h2", { class: "grow" }, `${c.id} ${which === "last" ? "尾幀" : "首幀"}，跟本人比`), h("span", { class: "dim nw" }, `${k + 1} / ${all.length}`)), said && h("p", { class: "dim" }, said),
      at.length ? at.map((r) => beside(s, m, r)) : h("div", { class: "versus" }, tile("all", wide() ? 1.7778 : BODY, SD.url(m.id, 900), "這張"), c.who.map(SD.who).filter(Boolean).flatMap((p) => [photo(p, "face_front", "anchor_head", "anchor_face"), p.local && photo(p, "view_front")].filter(Boolean).map((x) => tile(x, BODY, SD.url(x, 600), p.name)))),
      h("div", { class: "acts" }, m.id === cur ? h("span", { class: "dim grow" }, "現在用的就是這張") : SD.btn("用這張", () => { setPic(s, i, which, m.id); SD.shut(); }, { pri: true }), other && SD.btn(m.face ? "看原本的" : "看修過的", () => { id = other.id; SD.draw(); }), SD.btn("上一張", () => step(-1), { off: all.length < 2 }), SD.btn("下一張", () => step(1), { off: all.length < 2 }), SD.btn("關掉", SD.shut))];
  }); };

  /* ---------- 參考圖：臉、全身、表情、空場景 ---------- */
  const choices = (s, c, key) => {
    if (key === "plate") return [SD.placeOf(s), ...A.lib.places.filter((x) => x !== SD.placeOf(s))].flatMap((pl) => (pl.cams ? pl.cams.map((x) => ({ id: x.pic, label: pl.name + " " + x.name })) : Object.entries(pl.img || {}).sort(([a]) => (a.startsWith(c.cam + "_") ? -1 : 0)).map(([k, id]) => ({ id, label: (pl === SD.placeOf(s) ? "" : pl.name + "，") + SD.plateName(k, pl) }))));
    const g = { face: ["錨點", "臉部"], body: ["三視圖"], expr: ["表情"] }[key];
    return c.who.flatMap((w) => { const p = SD.who(w); return p ? [...R.views.filter((v) => g.includes(v.group) && p.img[v.key]).map((v) => ({ id: p.img[v.key], label: p.name + " " + v.label + (key === "body" && !p.local ? "（身材沒定案）" : "") })), ...(key === "body" ? (p.outfits || []).map((o) => ({ id: o.id, label: p.name + " " + o.name })) : [])] : []; });
  };
  const choose = (s, c, r) => { const list = choices(s, c, r.key); SD.ask(() => [h("h2", null, "選" + r.label + "參考"), list.length ? h("div", { class: "views" }, list.map((x) => h("button", { type: "button", key: x.id, style: "height:auto;padding:4px;display:grid;gap:4px", "aria-pressed": String(c.refs[r.key] === x.id), onclick: () => { edit("選" + r.label + "參考", (sc, y) => { y.refs[r.key] = x.id; }); SD.shut(); } }, SD.pic(SD.url(x.id, 400), { style: "width:100%;aspect-ratio:3/4" }), h("span", { class: "sm cut1" }, x.label)))) : h("p", { class: "dim" }, r.key === "plate" ? "還沒有空景圖。到選角板的「場景」，按「一次放進整包空景」。" : "這個 cut 裡的人還沒有種子圖。種子庫匯入之後這裡就有得選。"), h("div", { class: "acts" }, c.refs[r.key] && SD.btn("拿掉", () => { edit("拿掉參考", (sc, y) => { y.refs[r.key] = null; }); SD.shut(); }), SD.btn("關掉", SD.shut))]); };
  /* 這場另外挑了衣服、又有穿著那套的定裝照：機器會用那張，這裡也顯示那張（主機的規則在 home/prompt.py 的 dressed） */
  const shown = (s, c, key) => { const id = c.refs[key], p = key === "body" && SD.who(c.who[0]), l = (p && p.outfits) || [], suit = p && (s.wear || {})[p.id]; return l.some((o) => o.id === id) ? id : (l.find((o) => suit && o.wear === suit) || { id }).id; };
  const worn = (s, c) => { const l = c.who.map((w) => [SD.who(w), SD.suit((s.wear || {})[w])]).filter(([p, w]) => p && w); return l.length > 0 && h("p", { class: "sm dim" }, "這場的衣服：", l.map(([p, w]) => `${p.name}穿「${w.name}」`).join("，"), "。", SD.btn("改", () => SD.go({ board: "board", sheet: SD.small() }), { txt: true })); };
  const refs = (s, c) => h("div", { class: "col" }, h("div", { class: "row" }, h("h3", { class: "grow" }, "參考圖"), SD.btn("自動帶入", () => { let n = 0; const fill = (sc, x) => { for (const r of R.refs) { const g = SD.ladder.guess(sc, x, r.key, A.lib); if (g) { x.refs[r.key] = g; n++; } } }; edit("帶入參考圖", (sc, x) => { if (A.film.ladder) for (const q of A.film.scenes) for (const y of q.cuts) fill(q, y); else fill(sc, x); }); SD.say(n ? `帶入了 ${n} 張${A.film.ladder ? "，整支驗證片都帶了" : ""}` : "選角板還沒有圖可以帶。先匯入種子庫。"); })),
    h("div", { style: "display:grid;grid-template-columns:repeat(4,1fr);gap:8px" }, R.refs.map((r) => { const id = shown(s, c, r.key); return h("button", { type: "button", key: r.key, class: "slot", onclick: () => choose(s, c, r) }, SD.pic(id ? SD.url(id, 300) : null, { none: "選" }), h("span", { class: "sm" }, r.label)); })),
    worn(s, c),
    h("p", { class: "sm dim" }, c.route === "fl" ? "這個 cut 用「首尾幀」拍法，影片模型只看首尾幀。這四張是給機器出靜圖用的。" : "這個 cut 的影片模型會直接看這四張。"));

  const side = () => {
    const s = SD.scene(), i = SD.cutAt(), c = s.cuts[i];
    if (!c) return h("div", { class: "insp" });
    const st = SD.stateOf(s, i);
    return h("div", { class: "insp", key: s.id + c.id }, h("div", { class: "row" }, h("h2", null, c.id), h("span", { class: "dim" }, (c.out - c.in).toFixed(1) + " 秒"), h("span", { class: "end" }, SD.st(st.key))), (c.act || !SD.linesOf(s, c).length) && h("p", null, c.act || h("span", { class: "warn" }, "還沒寫動作")), h("div", { class: "says" }, SD.linesOf(s, c).map((l) => h("p", { key: l.id, class: "dim" }, l.kind === "say" ? "「" + SD.saidText(l) + "」" : `（${l.text}）`))),
      st.missing.length > 0 && h("p", { class: "sm" }, "還缺：" + st.missing.join("、")),
      h("hr"), refs(s, c), h("hr"), A.ui.adv ? SD.routePick(c) : SD.specials(s, c, i), SD.camPick(s, c), SD.btn("改站位和姿勢", () => SD.go({ board: "board" })));
  };

  const view = () => {
    const s = SD.scene(), i = SD.cutAt(), c = s.cuts[i];
    if (!c) return h("div", { class: "empty" }, h("h2", null, "這場還沒有 cut"), h("p", { class: "dim" }, "先到「寫戲」把劇本寫好，按「照劇本排時間」，cut 就會切好。"), SD.btn("去寫戲", () => SD.go({ board: "write" }), { pri: true }));
    const which = A.ui.which === "last" ? "last" : "first", all = A.ui.pool === "scene", list = pool(s, c), can = list.length > 0 && someone(c), cur = which === "last" ? c.last : SD.firstOf(s, i).id, linked = which === "first" && SD.firstOf(s, i).prev;
    return [
      h("div", { class: "head" }, SD.small() ? h("b", null, c.id) : h("h2", { class: "nw" }, s.id + " " + c.id), SD.seg(z.k === 1 ? "all" : z.spot, [{ key: "all", label: "全圖" }, { key: "face", label: "看臉" }, { key: "hands", label: "看手" }], (v) => (v === "all" ? zoomTo(1, 0.5, 0.5) : zoomTo(v === "face" ? 4.2 : 3.4, 0.5, 0.5, v)), { label: "放大哪裡" }), !SD.slim() && h("span", { class: "dim3 sm nw" }, "點圖放大，兩張會一起動"),
        h("span", { class: "end row g4" }, SD.btn(SD.small() ? "" : "首尾對調", () => edit("首尾對調", (sc, x) => { const f = SD.firstOf(sc, i).id; x.first = x.last; x.last = f; x.link = "none"; }), { icon: "swap", title: "首幀和尾幀對調", off: !c.last && !c.first }), SD.small() && SD.btn("參考圖", () => SD.go({ sheet: true })))),
      h("div", { class: "frames" }, h("div", { class: "rail" + (wide() ? " wide" : "") }, s.cuts.map((x, k) => h("button", { type: "button", key: x.id, "aria-pressed": String(x.id === c.id), onclick: () => { SD.go({ cut: x.id }); } }, h("div", { class: "pair2" }, SD.pic(SD.frameOf(s, k, "first", 160).src), SD.pic(SD.frameOf(s, k, "last", 160).src)), h("span", { class: "row g4 sm" }, h("span", { class: "st " + SD.stateOf(s, k).key }, SD.glyph(SD.stateOf(s, k).key)), x.id))), h("button", { type: "button", key: "whole", class: "all", title: "這場還沒有圖的，一次排進去", onclick: () => whole(s.id) }, "整場出圖")),
        h("div", { style: "display:flex;flex-direction:column;min-height:0;min-width:0" }, h("div", { class: "duobox" }, h("div", { class: "duo" + (wide() ? " wide" : "") }, ["first", "last"].map((w) => h("div", { key: w }, big(s, i, w), under(s, i, w))))),
          h("div", { class: "row under" }, h("h3", null, which === "first" ? "首幀候選" : "尾幀候選"), h("span", { class: "dim sm grow cut1" }, can && SD.small() ? "" : linked ? "首幀現在接著前一個 cut。點一張就改成自己選。" : list.length ? "點一張放上去" : "還沒有候選。傳圖，或請機器出。"), can && SD.btn("跟本人比", () => versus(s.id, c.id, which, (list.find((m) => m.id === cur) || list[0]).id), { title: "臉和身材跟核准的照片並排看" }), SD.seg(all ? "scene" : "cut", [{ key: "cut", label: "這個 cut" }, { key: "scene", label: "整場" }], (v) => SD.go({ pool: v }))),
          h("div", { class: "tray" + (wide() ? " wide" : "") }, list.map((m) => h("button", { type: "button", key: m.id, "aria-pressed": String(m.id === cur), title: m.id, onclick: () => setPic(s, i, which, m.id) }, SD.pic(SD.url(m.id, 240), { tag: [all && m.id.split("_")[2], m.rough && "構圖", SD.oldPlace(s, m.id) && "舊場景", SD.oldSuit(s, m.id).length > 0 && "舊衣服", SD.faceTag(m, list)].filter(Boolean).join(" ") }))))))
    ];
  };
  /* 今晚要拍、可是還沒選好首尾幀的 cut 有幾個 */
  const lacking = () => A.film.scenes.reduce((n, s) => n + s.cuts.filter((c, i) => c.on !== false && SD.stateOf(s, i).missing.some((m) => /幀/.test(m))).length, 0);
  SD.boards.push({ key: "frames", label: "挑首尾幀", icon: "frames", view, side, count: lacking });
})();
