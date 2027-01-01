/* 分鏡：一列一個 cut，首幀、尾幀、台詞、時間、狀態排在一起，一眼看完整場戲。 */
(() => {
  const SD = window.SD, h = SD.h, A = SD.app, R = SD.R;
  const cams = SD.camsOf, camLabel = (x) => (x.pic ? x.name : x.id + " " + x.name);
  const camName = (c, s = SD.scene()) => { const k = cams(s).find((x) => x.id === c.cam); return k ? camLabel(k) : "沒選機位"; };
  /* at：要等一下才好的事（傳圖）要講明是哪一場哪個 cut，不然中途點了別的會放錯 */
  const edit = (label, f, key, at = { scene: SD.scene().id, cut: A.ui.cut }) => SD.edit(label, (film) => { const s = film.scenes.find((x) => x.id === at.scene), c = s && s.cuts.find((x) => x.id === at.cut); return c && f(s, c); }, key);
  SD.editCut = edit; SD.camName = camName;
  const setCut = (label, v, key) => edit(label, (s, c) => Object.assign(c, v), key ? key + A.ui.cut : "");
  const wide = () => A.film.ratio === "16:9";
  const says = (s, c) => SD.linesIn(s.lines, c.in, c.out).filter((l) => l.kind !== "room");
  const lineText = (l) => (l.kind === "say" ? SD.saidText(l) : `（${l.text || "呼吸"}）`);
  const nameOf = (l) => l.name || (l.who ? SD.nameOf(l.who) : "");
  SD.linesOf = says;

  /* 狀態旁邊的說明：缺什麼、為什麼失敗、還能跑幾次 */
  const why = (st, c) => {
    if (st.key === "short") return "還缺：" + st.missing.join("、");
    if (st.key === "ready") return c.on === false ? "今晚不跑" : "今晚跑 " + Math.min(st.left, SD.takesPer(c)) + " 支";
    if (st.key === "review") return st.takes.filter((t) => t.state === "done" && !t.verdict).length + " 支等你看";
    if (st.key === "fail" || st.key === "stuck") return st.why.map((k) => SD.FAIL[k].label).join("、");
    if (st.key === "pass") return st.changed ? "選定之後內容又改過" : "用" + SD.takeName((st.takes.find((t) => t.verdict === "pass") || {}).id);
    return "";
  };
  SD.whyOf = why;
  const next = (st) => (st.key === "review" ? "pick" : st.key === "short" && st.missing[0] === "聲音" ? "sound" : st.key === "short" && st.missing.some((m) => /幀|參考/.test(m)) ? "frames" : "");
  const jump = (c, st) => { const b = next(st); if (b) return SD.btn({ pick: "去挑片", sound: "去補聲音", frames: "去選圖" }[b], (e) => { e.stopPropagation(); SD.go({ board: b, cut: c.id, sheet: false }); }, { txt: true, cls: "sm" }); return null; };
  const thumbs = (s, i) => { const f = SD.frameOf(s, i, "first", 240), l = SD.frameOf(s, i, "last", 240); return h("div", { class: "pair2" }, SD.pic(f.src, { alt: "首幀", tag: f.set ? "" : "站位" }), h("span", { class: "arrow" }, SD.icon("next", 10)), SD.pic(l.src, { alt: "尾幀", tag: l.set ? "" : "站位" })); };
  const pick = (c) => () => { SD.go({ cut: c.id, sheet: SD.small() }); };

  /* 跟平常不一樣的才寫：鏡頭有動、有接前一個、不是用首尾幀拍 */
  const odd = (c) => [c.move !== "still" && "鏡頭" + (R.moves.find((m) => m.key === c.move) || {}).label, c.link !== "none" && SD.LINK[c.link].label, c.route !== "fl" && "用" + (SD.ROUTE[c.route] || {}).label + "拍"].filter(Boolean);
  const table = (s) => {
    const small = SD.slim(), many = new Set(s.lines.filter((l) => l.kind === "say").map(nameOf)).size > 1; /* 整場只有一個人講話，就不用每列都寫名字 */
    return h("table", { class: "shots" + (wide() ? " wide" : "") },
      !small && h("thead", null, h("tr", null, h("th", null, ""), h("th", null, "cut"), h("th", null, "首幀到尾幀"), h("th", null, "動作和台詞"), h("th", null, "怎麼拍"), h("th", null, "狀態"))),
      h("tbody", null, s.cuts.map((c, i) => {
        const st = SD.stateOf(s, i), d = c.out - c.in, props = { key: c.id, class: "pickable" + (c.on === false ? " off" : ""), "aria-selected": String(c.id === A.ui.cut), onclick: pick(c) };
        const talk = h("div", { class: "says" + (many ? " many" : "") }, (c.act || !SD.linesOf(s, c).length) && h("p", { class: "dim" }, c.act || h("span", { class: "warn" }, "還沒寫動作")), says(s, c).map((l) => h("p", { key: l.id, class: "l" }, many && l.kind === "say" ? h("span", { class: "who cut1" }, nameOf(l)) : many && !small && h("span"), h("span", null, lineText(l)))));
        const on = h("input", { type: "checkbox", checked: c.on !== false, "aria-label": c.id + " 今晚要跑", title: "今晚要跑", onclick: (e) => e.stopPropagation(), onchange: (e) => SD.edit(e.target.checked ? "排進今晚" : "今晚不跑", (f) => { f.scenes.find((x) => x.id === s.id).cuts[i].on = e.target.checked; }) });
        if (small) return h("tr", props, h("td", { style: "width:118px;padding-right:0" }, thumbs(s, i)), h("td", null, h("div", { class: "row", style: "margin-bottom:4px" }, h("b", null, c.id), h("span", { class: "dim" }, d.toFixed(1) + " 秒"), h("span", { class: "end" }, SD.st(st.key))), talk, h("div", { class: "sm dim", style: "margin-top:4px" }, why(st, c), " ", jump(c, st))));
        return h("tr", props, h("td", null, on), h("td", { class: "nw" }, h("b", null, c.id), h("div", { class: SD.offLength(c) ? "warn" : "" }, d.toFixed(1) + " 秒"), h("div", { class: "dim3 sm", title: "從整場的第幾秒開始" }, SD.tc(c.in))), h("td", null, thumbs(s, i)), h("td", { style: "width:100%;min-width:200px" }, talk),
          h("td", { class: "nw" }, camName(c, s), odd(c).map((x) => h("div", { key: x, class: "dim sm" }, x))),
          h("td", { style: "min-width:128px" }, SD.st(st.key), h("div", { class: "sm dim", style: "margin-top:2px" }, why(st, c)), jump(c, st)));
      })));
  };
  const wall = (s) => h("div", { class: "wall" }, s.cuts.map((c, i) => {
    const st = SD.stateOf(s, i), w = wide() ? 240 : 128, full = SD.small();
    return h("button", { type: "button", key: c.id, "aria-pressed": String(c.id === A.ui.cut), onclick: pick(c), style: full ? "width:100%" : `width:${w * 2 + 12}px` }, h("div", { class: "row g4" }, ["first", "last"].map((k) => SD.pic(SD.frameOf(s, i, k, 360).src, { key: k, alt: k === "first" ? "首幀" : "尾幀", style: full ? `flex:1;aspect-ratio:${wide() ? "16/9" : "9/16"}` : `width:${w}px;height:${wide() ? 135 : 228}px` }))), h("div", { class: "row" }, h("b", null, c.id), h("span", { class: "dim" }, (c.out - c.in).toFixed(1) + " 秒"), h("span", { class: "end" }, SD.st(st.key))), h("div", { class: "dim sm" }, says(s, c).map(lineText).join(" ") || c.act));
  }));

  const view = () => {
    const s = SD.scene(), mode = A.ui.mode || "list", n = {};
    s.cuts.forEach((c, i) => { const k = SD.stateOf(s, i).key; n[k] = (n[k] || 0) + 1; });
    return [
      h("div", { class: "head" }, !SD.small() && h("h2", null, s.id + " " + s.title), h("span", { class: "row wrap g12" }, R.states.filter((x) => n[x.key]).map((x) => h("span", { key: x.key }, SD.st(x.key, x.label + " " + n[x.key])))), h("span", { class: "end" }, SD.seg(mode, [{ key: "list", label: "清單" }, { key: "wall", label: "圖牆" }], (v) => SD.go({ mode: v })))),
      h("div", { class: "body" }, s.cuts.length ? (mode === "wall" ? wall(s) : table(s)) : h("div", { class: "empty" }, h("h2", null, "這場還沒有 cut"), h("p", { class: "dim" }, "先到「寫戲」把劇本寫好，按「照劇本排時間」，cut 會照聲音切好放到這裡。"), SD.btn("去寫戲", () => SD.go({ board: "write" }), { pri: true })))
    ];
  };

  /* ---------- 場景和機位：整場一個場景，每個 cut 選機位 ---------- */
  /* 換場景、機位、燈光，空場景參考圖跟著換。你自己另外選的那張不動 */
  const follow = SD.follow = (sc, x) => { const all = A.lib.places.flatMap((p) => [...Object.values(p.img || {}), ...(p.cams || []).map((k) => k.pic)]); if (all.includes(x.refs.plate) || (!x.refs.plate && (SD.placeOf(sc).cams || Object.keys(SD.placeOf(sc).img || {}).length))) x.refs.plate = SD.ladder.guess(sc, x, "plate", A.lib); };
  const move = (sc, x) => { if (x.block && !SD.placeOf(sc).cams) for (const k of ["first", "last"]) if (x.block[k]) x.block[k] = SD.fitPeople(x.cam || "A", x.block[k], SD.placeOf(sc)); };
  /* guess：不是他挑的，是照想法先選的。他挑過的（placed）之後不會再自己換 */
  const setPlace = (id, guess) => SD.editScene("換場景", (sc) => { sc.place = id; if (guess !== true) sc.placed = true; const l = cams(sc); for (const x of sc.cuts) { if (!l.some((k) => k.id === x.cam)) x.cam = SD.placeOf(sc).cams && l[0] ? l[0].id : ""; move(sc, x); follow(sc, x); } });
  SD.setPlace = setPlace;
  SD.placeSel = (s) => SD.pickOne(SD.placeOf(s).id, A.lib.places.map((x) => ({ key: x.id, label: x.name })), setPlace, { label: "場景（整場）" });
  SD.lightSel = (s) => !SD.placeOf(s).cams && SD.pickOne(s.light || "L1", SD.kit(SD.placeOf(s)).states.map((x) => ({ key: x.id, label: x.name })), (v) => SD.editScene("換燈光", (sc) => SD.still(sc, () => { sc.light = v; for (const x of sc.cuts) follow(sc, x); })), { label: "燈光（整場）" });
  /* 換了場景，之前選好的首尾幀不會跟著變，要講 */
  SD.placeLate = (s) => {
    const l = s.cuts.filter((c, i) => /場景/.test(SD.oldPics(s, i))).map((c) => c.id);
    return l.length > 0 && h("p", { class: "sm warn" }, (l.length > 3 ? `${l.slice(0, 3).join("、")} 等 ${l.length} 個 cut` : l.join("、")) + " 選好的首尾幀還是原本的場景，要重出。", SD.btn("去重出", () => SD.go({ board: "frames", cut: l[0], sheet: false }), { txt: true }));
  };
  SD.placePick = (s) => [h("div", { class: "pair" }, SD.field("場景（整場）", SD.placeSel(s)), SD.lightSel(s) && SD.field("燈光（整場）", SD.lightSel(s))), SD.placeLate(s)];
  SD.camPick = (s, c) => SD.field("機位", SD.pickOne(c.cam, cams(s).map((x) => ({ key: x.id, label: camLabel(x) })), (v) => edit("換機位", (sc, x) => { x.cam = v; move(sc, x); follow(sc, x); }), { none: "還沒選" }), !cams(s).length && "這個場景還沒有空景照片，到選角板的「場景」放");

  /* 自己拍的場景：把灰模拖到照片上。拖的時候只有這裡在動，放開才存 */
  let mv = null;
  const between = (v, a, b) => Math.min(b, Math.max(a, v)), live = (p, k) => (mv && mv.k === k ? { ...p, ...mv } : p);
  /* 灰模的圖四周是透明的，會互相蓋到。所以看按下去的地方離誰的身體最近（換算成公尺），不是看按到哪張圖 */
  const under = (l, x, y, wh) => l.map((p, k) => ({ k, side: (Math.abs(x - p.x) * wh) / p.m, up: (p.y - y) / p.m })).filter((q) => q.side < 0.5 && q.up > -0.15 && q.up < 2.1).sort((a, b) => a.side - b.side)[0];
  const grab = (b, put) => (e) => {
    const r = e.currentTarget.getBoundingClientRect(), hit = under(b.people, (e.clientX - r.left) / r.width, (e.clientY - r.top) / r.height, r.width / r.height);
    if (!hit) return;
    const { k } = hit, o = b.people[k];
    SD.drag(e, (dx, dy) => { mv = { k, x: between(o.x + dx / r.width, -0.4, 1.4), y: between(o.y + dy / r.height, 0.1, 4) }; SD.draw(); }, (moved) => { const to = mv; mv = null; if (moved && to) put("移動位置", (l) => Object.assign(l[k], { x: SD.r2(to.x), y: SD.r2(to.y) })); else SD.draw(); });
  };
  const stage = (b, put) => h("div", { class: "stage", style: `aspect-ratio:${A.film.ratio.replace(":", "/")}` + (wide() ? "" : ";width:190px"), onpointerdown: grab(b, put) }, b.pic && h("img", { class: "plate", src: SD.url(b.pic, 700), alt: "空景", draggable: "false" }), b.people.map((o, k) => {
    const p = live(o, k);
    return h("img", { key: k, class: "who", src: SD.figure(p), alt: SD.nameOf(p.who), draggable: "false", style: `left:${p.x * 100}%;top:${(p.y - 2.1 * p.m) * 100}%;height:${220 * p.m}%;z-index:${Math.round(p.m * 100)}` });
  }));
  /* 拉近拉遠的時候頭留在原地，不然一拉人就跑出畫面 */
  const nearer = (o, m) => { const tall = (((SD.who(o.who) || {}).height || 165) / 100) * (/^sit/.test(o.pose) ? 0.77 : 1); return { m: SD.r2(m), y: SD.r2(between(o.y + (m - o.m) * tall, 0.1, 4)) }; };

  /* ---------- 檢視器：這個 cut 的內容 ---------- */
  const blockEditor = (s, c, i) => {
    const b = SD.block(A.film, s, i, A.ui.which === "last" ? "last" : "first"), which = A.ui.which === "last" ? "last" : "first", K = SD.kit(SD.placeOf(s));
    const put = (label, f) => edit(label, (sc, x) => { x.block = { first: SD.copy(SD.block(A.film, s, i, "first").people), last: SD.copy(SD.block(A.film, s, i, "last").people) }; f(x.block[which]); x.who = [...new Set([...x.block.first, ...x.block.last].map((p) => p.who))]; });
    const marks = b.photo ? [] : K.marks(b.cam), poses = (p) => (b.photo ? SD.PV.ANY.map((key) => SD.PV.POSE[key]) : [...new Set([...K.poses(marks.find((m) => m.id === p.mark)), K.pose(p.pose)])].filter(Boolean)).map((x) => ({ key: x.key, label: x.label, group: x.of ? "手上有事，頭轉向旁邊" : x.sit ? "坐著" : "站著" }));
    const stand = (p, id) => { const l = K.poses(marks.find((m) => m.id === id)); p.mark = id; if (!l.some((x) => x.key === p.pose)) p.pose = /^sit/.test(p.pose) && l.some((x) => x.sit) ? "sit" : "stand"; };
    /* 多一個人：攝影棚站桌子右邊、更衣室站衣桿旁，其他場景找這個機位還空著的示範位置 */
    const free = (used) => { const l = K.spare(b.cam); if (K.S.id === "SET01") return { mark: marks[0].room ? "rail" : "deskR", pose: "stand" }; const [mark, pose] = l.find((x) => !used.includes(x[0])) || l[0]; return { mark, pose: pose || (marks.find((m) => m.id === mark).sit ? "sit" : "stand") }; };
    return h("div", { class: "col" },
      h("div", { class: "row" }, h("h3", { class: "grow" }, "站位"), SD.seg(which, [{ key: "first", label: "開始" }, { key: "last", label: "結束" }], (v) => SD.go({ which: v }))),
      b.photo ? stage(b, put) : SD.pic(SD.gray(b, 360), { alt: "灰模站位", style: wide() ? "width:100%;aspect-ratio:16/9" : "width:150px;height:267px;margin:0 auto" }),
      b.people.map((p, k) => h("div", { key: k, class: "col g4" }, h("div", { class: "row g4" }, SD.pickOne(p.who, A.lib.people.map((x) => ({ key: x.id, label: SD.tagOf(x) + " " + (x.height || "") })), (v) => put("換人", (l) => { l[k].who = v; }), { label: "誰" }), SD.btn("", () => put("拿掉一個人", (l) => l.splice(k, 1)), { icon: "x", bare: true, title: "這個人不在畫面裡" })), h("div", { class: "pair", style: "gap:4px" }, !b.photo && SD.pickOne(p.mark, marks.map((m) => ({ key: m.id, label: m.name + (m.out ? "（拍不到）" : "") })), (v) => put("換位置", (l) => stand(l[k], v)), { label: "站在哪" }), SD.pickOne(p.pose, poses(p), (v) => put("換姿勢", (l) => { l[k].pose = v; }), { label: "姿勢" }), b.photo && SD.pickOne(p.turn, R.turns, (v) => put("換方向", (l) => { l[k].turn = v; }), { label: "朝哪邊" })),
        b.photo && h("label", { class: "slide" }, h("span", null, "遠近"), h("small", null, "遠"), h("input", { type: "range", min: 0.12, max: 1.8, step: 0.01, value: live(p, k).m, oninput: (e) => { mv = { k, ...nearer(p, +e.target.value) }; SD.draw(); }, onchange: (e) => { const to = nearer(p, +e.target.value); mv = null; put("拉近拉遠", (l) => Object.assign(l[k], to)); } }), h("small", null, "近")))),
      h("div", { class: "row wrap" }, SD.btn("加一個人", () => put("加一個人", (l) => { const used = l.map((x) => x.who), q = A.lib.people.find((x) => !used.includes(x.id)); if (q) l.push(b.photo ? { who: q.id, pose: "stand", turn: "front", x: 0.74, y: (l[0] || {}).y || 0.94, m: (l[0] || {}).m || 0.4 } : { who: q.id, ...free(l.map((x) => x.mark)) }); }), { icon: "plus", off: b.people.length > 2 || !A.lib.people.length })),
      h("p", { class: "sm dim3" }, b.photo ? "拖灰模到人要站的地方，遠近一樣的話，身高差就是真的。出首尾幀的時候會照這個擺。" : SD.realOf(b) ? "背景是這個場景的空景圖，人先用灰模站著，照真實身高算的。出首尾幀的時候會照這個擺。" : SD.plateOf(SD.placeOf(s), b.cam, b.light, b.people) && !wide() && !K.fits(b.people) ? "主播站起來，椅子會往後滑，空景圖裡的椅子不會動，所以這張用灰模看。" : "灰模照真實身高和桌高算的，用來看構圖和身高差，不是成品。"));
  };
  /* ---------- 進階：平常收著，在進階設定解鎖才看得到。收著的時候，這個 cut 有另外設過的才寫一行 ---------- */
  const chained = (c, i) => i > 0 && ["take", "motion"].includes(c.link), outside = (s, c) => c.lock !== false && says(s, c).some((l) => l.kind === "say" && /^off[lr]/.test(l.face));
  SD.special = (s, c, i) => [c.route !== "fl" && `用${SD.ROUTE[c.route].label}拍`, c.takes && `一晚 ${c.takes} 支`, c.lock === false && "聲音讓模型自己生", outside(s, c) && c.hear && "畫面外的人講話也給它聽", chained(c, i) && c.auto && "不等你挑就接著拍"].filter(Boolean);
  SD.routePick = (c) => SD.field("拍法", SD.pickOne(c.route, R.routes, (v) => setCut("換拍法", { route: v })), SD.ROUTE[c.route].hint);
  /* 收著的時候那一行，分鏡和首尾幀共用 */
  SD.specials = (s, c, i) => { const l = SD.special(s, c, i); return l.length > 0 && h("p", { class: "sm dim" }, "這個 cut 另外設過：" + l.join("、") + "。 ", SD.btn("改", () => SD.go({ adv: true, board: "board" }), { txt: true })); };
  const extra = (s, c, i) => (!A.ui.adv ? SD.specials(s, c, i) : h("div", { class: "col more", key: "more" }, h("div", { class: "row" }, h("h3", { class: "grow" }, "進階"), SD.btn("收起來", () => SD.go({ adv: false }), { icon: "lock", bare: true, title: "收起來，跟進階設定一起鎖起來" })),
    SD.routePick(c),
    SD.field("一晚拍幾支", SD.pickOne(String(c.takes || ""), [1, 2, 3, 4].map((x) => ({ key: String(x), label: x + " 支" })), (v) => edit("改支數", (sc, x) => { if (v) x.takes = +v; else delete x.takes; }), c.all ? {} : { none: `照進階設定，${SD.tune.takes} 支` })),
    SD.tick(c.lock !== false, (v) => setCut("改聲音鎖", { lock: v }), "聲音照我給的，不讓模型改"),
    outside(s, c) && SD.tick(!!c.hear, (v) => setCut("改給模型聽的聲音", { hear: v }), "畫面外的人講話也給它聽"),
    chained(c, i) && h("div", { class: "field" }, SD.tick(!!c.auto, (v) => setCut("改要不要等我挑", { auto: v }), "不等我挑，前一支拍完就接著拍"), h("small", null, c.auto ? "一個晚上就能連拍好幾段，但前一支歪了，後面會跟著歪。適合先試接不接得起來。" : "等你把前一個 cut 挑好，隔天晚上才拍這個。比較穩，但一段要等一天。"))));

  const side = () => {
    const s = SD.scene(), i = SD.cutAt(), c = s.cuts[i];
    if (!c) return h("div", { class: "insp" }, h("p", { class: "dim" }, "選一個 cut。"));
    const st = SD.stateOf(s, i), link = SD.LINK[c.link], cam = cams(s).find((x) => x.id === c.cam);
    return h("div", { class: "insp", key: s.id + c.id },
      h("div", { class: "row" }, h("h2", null, c.id), h("span", { class: "dim" }, `${SD.tc(c.in)} 到 ${SD.tc(c.out)}`), h("span", { class: "end" }, SD.st(st.key))),
      (st.key === "fail" || st.key === "stuck") && h("div", { class: "col g4" }, st.why.map((k) => h("p", { key: k, class: "sm" }, h("b", null, SD.FAIL[k].label + "："), SD.FAIL[k].fix)), st.key === "stuck" && h("p", { class: "sm bad" }, "同樣的設定已經拍滿 " + SD.limit(c) + " 支，再拍也一樣。先改上面任何一項，會重新算。")),
      st.key === "short" && h("p", { class: "sm" }, "還缺：" + st.missing.join("、"), "。 ", jump(c, st)),
      SD.field("動作（只寫鏡頭拍得到的）", SD.text(c.act, (v) => setCut("改動作", { act: v }, "act"), { area: 3, place: "例：低頭把稿子對齊，抬頭看鏡頭。" })),
      SD.placePick(s), SD.wearPick(s), h("div", { class: "pair" }, SD.camPick(s, c), SD.field("運鏡", SD.pickOne(c.move, R.moves, (v) => setCut("換運鏡", { move: v })))),
      cam && cam.use && h("p", { class: "sm dim", style: "margin-top:-8px" }, cam.use), SD.SG.pick(s, c),
      SD.field("跟前一個 cut 怎麼接", SD.pickOne(c.link, R.links, (v) => setCut("換接法", { link: v })), i ? link.hint : "這是第一個 cut，前面沒有東西可以接。"),
      SD.tick(c.on !== false, (v) => setCut(v ? "排進今晚" : "今晚不跑", { on: v }), "今晚跑"),
      extra(s, c, i),
      h("hr"), blockEditor(s, c, i), h("hr"),
      SD.field("備註", SD.text(c.note, (v) => setCut("改備註", { note: v }, "note"), { area: 2, place: "給自己看，也會給模型看" })),
      h("div", { class: "row wrap" }, SD.btn("從中間切開", () => edit("切開 " + c.id, (sc) => { const n = SD.splitCut(sc, i, SD.snap(sc, (c.in + c.out) / 2, 0.8), SD.usedCuts(sc)); if (n) A.ui.cut = n.id; }), { icon: "split", off: c.out - c.in < 2.2 }), SD.btn("跟下一個合併", () => edit("合併 cut", (sc) => SD.mergeCut(sc, i)), { icon: "merge", off: i >= s.cuts.length - 1 })));
  };
  SD.boards.push({ key: "board", label: "分鏡", icon: "board", view, side, count: () => 0 });
})();
