/* 檢查 specs/sets.js：很多間房的場景，尺寸有沒有自相矛盾、機位拍不拍得到、人走不走得過去。
   node tests/sets.js          每個場景一行，有問題才列出來
   node tests/sets.js -v       連每個機位的臉有多大、哪些站位沒有機位拍得到臉，都列出來 */
const fs = require("fs"), path = require("path"), R = path.join(__dirname, "..");
global.window = global;
for (const f of ["app/rules.js", "app/previz.js", "specs/studio.js", "specs/sets.js", "app/sets.js"]) require(path.join(R, f));
const { ST, PV } = SD, D = Math.PI / 180, W = 480, H = 864, loud = process.argv.includes("-v");
let bad = 0, now = "";
const no = (t) => { bad++; console.log("✗ " + now + t); }, must = (ok, t) => { if (!ok) no(t); return ok; };

/* 主機的 Python 也讀這一份，等號後面必須是純 JSON */
const raw = fs.readFileSync(path.join(R, "specs/sets.js"), "utf8"), ALL = JSON.parse(raw.slice(raw.indexOf("{", raw.indexOf("window.")), raw.lastIndexOf("}") + 1));
must(JSON.stringify(ALL) === JSON.stringify(SD_SETS), "specs/sets.js 不是純 JSON");

/* 一點離一塊東西多遠（平面），在裡面是負的 */
const away = (b, x, y) => { const c = Math.cos(-(b.turn || 0) * D), s = Math.sin(-(b.turn || 0) * D), u = x - b.at[0], v = y - b.at[1], p = Math.abs(u * c - v * s) - b.size[0] / 2, q = Math.abs(u * s + v * c) - b.size[1] / 2; return p > 0 || q > 0 ? Math.hypot(Math.max(p, 0), Math.max(q, 0)) : Math.max(p, q); };
const low = (b) => b.at[2] - b.size[2] / 2, high = (b) => b.at[2] + b.size[2] / 2, door = (b) => b.move || (b.trim && /門$|門把|拉門/.test(b.name));
const inside = (set, x, y, z) => set.rooms.some((r) => x > r.x[0] && x < r.x[1] && y > r.y[0] && y < r.y[1] && (!r.h || z < r.h));
/* 本來就會連在一起的：柱子和樑、對面的大樓。搭著、靠著、插在別的東西裡的，尺寸表裡寫 soft */
const joined = (a, b) => { const build = (n) => /柱子|樑$|牆$|對面|橫桿/.test(n); return build(a.name) && build(b.name); };
/* 場景裡盡量不放布（導演定的，見 AGENTS.md「場景要像真的」）。名字像布的，要在 specs/sets.js 的 cloth 裡寫為什麼非放不可 */
const CLOTH = /布|衣(?!帽架)|外套|制服|襯衫|毛巾|簾|枕|坐墊|椅墊|毯|被子|書包|背包|提袋|托特|筆袋|手機袋|拖把|錦旗|旗子|國旗|旗桿|圍巾|領帶|帽子|手套|絨|玩偶|娃娃|緞帶|沙發套/;
/* 兩塊東西互相插進去多深（公尺）：三個方向裡最淺的那個。轉過角度的用外框估，差不多就好 */
const box = (b) => { const c = Math.abs(Math.cos((b.turn || 0) * D)), s = Math.abs(Math.sin((b.turn || 0) * D)); return [(b.size[0] * c + b.size[1] * s) / 2, (b.size[0] * s + b.size[1] * c) / 2, b.size[2] / 2]; };
const dug = (a, b) => { const p = box(a), q = box(b); return Math.min(...[0, 1, 2].map((i) => p[i] + q[i] - Math.abs(a.at[i] - b.at[i]))); };

const { allow, not } = SD_SETS.cloth, used = new Set();
for (const [k, why] of Object.entries(allow)) must(why.length > 6, "cloth 的「" + k + "」要寫為什麼非放不可");
const ids = new Set([SD_STUDIO.id]);
for (const set of ST.all()) {
  now = set.id + " " + set.name + "："; const start = bad, solid = ST.open(set), out = [];
  must(/^SET[1-9]\d$/.test(set.id) && !ids.has(set.id), "編號要用 SET11 以後的，前面留給他自己拍的場景"); ids.add(set.id);
  for (const k of ["cams", "marks", "lights", "rooms"]) must(new Set(set[k].map((x) => x.id)).size === set[k].length, k + " 有重複的編號");
  must(set.cams[0].id === "A" && set.lights.map((l) => l.id).join() === ST.LIGHTS.join(), "第一個機位要是 A，燈光要是 L1 到 L3（程式的預設值）");
  for (const b of solid) { if (!(b.size.every((n) => n > 0) && b.at.every(Number.isFinite))) no(b.name + " 的尺寸不對 " + b.size); if ([b.tone, b.glow].every((t) => t === undefined)) no(b.name + " 沒有深淺"); }

  for (const p of set.parts) for (const n of new Set([p.name, p.kind])) if (n && CLOTH.test(n) && !not.includes(n)) { if (allow[n]) used.add(n); else no("「" + n + "」像是布。場景裡盡量不放布，換成硬的東西；真的非放不可，在 specs/sets.js 的 cloth 寫清楚為什麼"); }

  /* 兩欄長得像、寫錯不會有人發現：hide 是哪個機位不拍它，only 是哪個時段才有它（打烊就收掉的杯子） */
  for (const p of [...set.parts, ...set.walls]) {
    for (const c of p.hide || []) must(set.cams.some((q) => q.id === c), "「" + (p.name || p.kind) + "」的 hide 寫了 " + c + "，這一欄只能寫機位。只有某個時段才有的東西，寫 only");
    for (const l of p.only || []) must(ST.LIGHTS.includes(l), "「" + (p.name || p.kind) + "」的 only 寫了 " + l + "，這一欄只能寫 L1 到 L3");
  }

  /* 站位：站的地方要空，椅子和桌面要真的在那裡 */
  for (const m of set.marks) {
    const near = (x, y, z0, z1, r) => solid.filter((b) => !b.only && !door(b) && low(b) < z1 && high(b) > z0 && away(b, x, y) < r);
    must(inside(set, m.at[0], m.at[1], 1), m.name + " 不在任何一間房裡");
    const floor = m.z || 0;
    if (m.sit) {
      must(solid.some((b) => Math.abs(high(b) - m.seat) < 0.07 && away(b, m.at[0], m.at[1]) < 0), m.name + "：底下沒有椅子，或椅面高度對不上");
      if (m.top) { const a = m.yaw * D, x = m.at[0] - Math.sin(a) * 0.36, y = m.at[1] + Math.cos(a) * 0.36; must(solid.some((b) => Math.abs(high(b) - m.top) < 0.035 && away(b, x, y) < 0), m.name + "：手的位置底下沒有桌面，或桌高對不上"); }
      must(!!m.up, m.name + "：沒寫站起來站哪裡");
      const hit = near(m.at[0], m.at[1], m.seat + 0.25, m.seat + 0.8, 0.12); if (hit.length) no(m.name + "：身體卡到 " + hit[0].name);
    }
    const [x, y] = m.sit ? m.up || m.at : m.at, hit = near(x, y, floor + 0.25, floor + 1.5, 0.17);
    if (hit.length) no(m.name + (m.sit ? "（站起來）" : "") + "：踩到 " + hit[0].name + "，差 " + Math.round((0.17 - away(hit[0], x, y)) * 100) + " 公分");
  }

  /* 走得到：從第一個可以站的門口出發，每個站位都要走得過去。人寬算 40 公分，門當成可以推開 */
  const G = 0.08, reach = (from) => {
    const block = solid.filter((b) => !b.only && !door(b) && low(b) < 1.5 && high(b) > 0.16), seen = new Map(), key = (i, j) => i * 4096 + j, X0 = -14, Y0 = -14, q = [[Math.round((from[0] - X0) / G), Math.round((from[1] - Y0) / G)]];
    const free = (i, j) => { const x = X0 + i * G, y = Y0 + j * G; return inside(set, x, y, 0.5) || solid.some((b) => b.name === "門檻" && away(b, x, y) < 0.05) ? !block.some((b) => Math.abs(b.at[0] - x) < 4 + b.size[0] && Math.abs(b.at[1] - y) < 4 + b.size[1] && away(b, x, y) < 0.18) : false; };
    seen.set(key(...q[0]), true);
    for (let n = 0; n < q.length; n++) for (const [a, b] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) { const i = q[n][0] + a, j = q[n][1] + b, k = key(i, j); if (seen.has(k)) continue; const ok = free(i, j); seen.set(k, ok); if (ok) q.push([i, j]); }
    return (p) => { for (let i = -4; i <= 4; i++) for (let j = -4; j <= 4; j++) if (seen.get(key(Math.round((p[0] - X0) / G) + i, Math.round((p[1] - Y0) / G) + j))) return true; return false; };
  };
  const gate = set.marks.find((m) => m.id === set.gate) || no("沒寫從哪個站位進場（gate）") || set.marks[0], to = reach(gate.at);
  for (const m of set.marks) must(to(m.sit ? m.up || m.at : m.at), "從「" + gate.name + "」走不到「" + m.name + "」");

  /* 家具互相插進去 */
  const seen = new Set();
  for (let i = 0; i < solid.length; i++) for (let j = i + 1; j < solid.length; j++) {
    const a = solid[i], b = solid[j]; if (a.of === b.of || a.ball || b.ball || a.soft || b.soft || door(a) || door(b) || (a.only && b.only && !a.only.some((l) => b.only.includes(l)))) continue;
    if (Math.abs(a.at[0] - b.at[0]) > 30 || (a.wall && b.wall) || joined(a, b)) continue;
    const d = dug(a, b), k = a.name + "／" + b.name; if (d > 0.07 && !seen.has(k)) { seen.add(k); no(k + " 插在一起 " + Math.round(d * 100) + " 公分"); }
  }

  /* 機位：機器要在房間裡、不能卡在東西裡；人要拍得到、不切頭、臉夠大、不能背對，也不能被前面的人擋住 */
  for (const c of set.cams) {
    const tag = "機位 " + c.id + " " + c.name + "："; must(inside(set, ...c.pos), tag + "機器不在房間裡");
    /* 副導和分鏡頁只看得到機位的名字，說明裡寫「跟 A 一來一回」沒有人知道是哪一台 */
    must(!/[A-Z]\d?(?![A-Za-z])/.test(c.use || ""), tag + "說明裡要寫別台機位的名字，不要寫代號");
    for (const m of (c.use || "").matchAll(/「([^」]+)」/g)) must(set.cams.some((q) => q.name === m[1]), tag + "說明提到「" + m[1] + "」，這個場景沒有這個名字的機位");
    for (const l of ST.LIGHTS) for (const b of solid) if (ST.shown(b, c, l) && c.pos[2] > low(b) - 0.06 && c.pos[2] < high(b) + 0.06 && away(b, c.pos[0], c.pos[1]) < 0.07) { no(tag + "機器卡在 " + b.name + " 裡（" + l + "）"); break; }
    must((c.show || []).length > 0, tag + "沒有示範站位");
    /* 一來一回的兩個機位（pair）：機器要在兩個人連線的同一邊，不然兩個人會看同一個方向，接不起來 */
    if (c.pair) {
      const o = set.cams.find((x) => x.id === c.pair), spot = (k) => { const m = set.marks.find((x) => x.id === k.show[0][1]); return m.sit && !ST.poseOf(k.show[0][2]).sit ? m.up || m.at : m.at; };
      if (must(!!o, tag + "找不到搭配的機位 " + c.pair)) { const p = spot(o), q = spot(c), side = (k) => (q[0] - p[0]) * (k.pos[1] - p[1]) - (q[1] - p[1]) * (k.pos[0] - p[0]); must(side(c) * side(o) > 0, tag + "跟 " + o.id + " 跨軸了"); }
    }
    const men = (c.show || []).filter((q) => SD_SETS.who[q[0]] && set.marks.some((x) => x.id === q[1])).map(([who, mark, pose, yaw]) => ({ who: SD_SETS.who[who], mark, pose, yaw }));
    if (!c.hands) for (const a of men) for (const b of men) if (a !== b && ST.hides(set, c, a, b)) no(tag + b.who.name + " 的臉被 " + a.who.name + " 擋住");
    (c.show || []).forEach(([who, mark, pose, yaw], n) => {
      const m = set.marks.find((x) => x.id === mark), w = SD_SETS.who[who];
      if (!must(!!m && !!w, tag + "找不到 " + who + "／" + mark) || !must(ST.posesAt(m).some((p) => p.key === pose), tag + m.name + " 做不出「" + pose + "」")) return;
      const k = ST.look(set, c, "L1", { who: w, mark, pose, yaw }, W, H), f = ST.facing(set, c, { mark, pose, yaw });
      if (loud) out.push(`   ${c.id} ${c.name}｜${w.name} ${m.name}｜臉寬 ${Math.round(k.face)} 點｜${f < 0 ? "背對" : f < 0.35 ? "側臉" : "看得到臉"}｜頭在 ${Math.round((k.head.x / W) * 100)}%, ${Math.round((k.head.y / H) * 100)}%${k.in ? "" : "｜沒入鏡"}${k.by ? "｜被「" + k.by.name + "」擋" : ""}`);
      if (n || c.hands) return;
      must(k.in, tag + "主角沒入鏡"); must(!k.cut, tag + "主角切頭"); if (k.by) no(tag + "主角被「" + k.by.name + "」擋住"); if (!c.wide) must(k.face >= 43, tag + "主角的臉只有 " + Math.round(k.face) + " 點寬，自動檢查判不準"); if (!c.wide) must(f >= 0, tag + "主角背對鏡頭，不能講話");
    });
  }
  /* 反過來查：站在每個站位的人，有沒有哪一台拍得到。只拿來進出的可以沒有，所以不算錯，-v 才列 */
  if (loud) {
    const none = [], back = [];
    for (const m of set.marks) {
      const q = { who: SD_SETS.who.m172, mark: m.id, pose: m.sit ? "sit" : "stand" }, sees = set.cams.filter((c) => { const k = ST.look(set, c, "L1", q, W, H); return k.in && !k.by; });
      if (!sees.length) none.push(m.name); else if (!sees.some((c) => ST.facing(set, c, q) >= 0)) back.push(m.name);
    }
    if (none.length) out.push("   沒有一台拍得到的站位（要在那裡演戲，得先加機位）：" + none.join("、"));
    if (back.length) out.push("   照原本的方向只拍得到背面的站位（要講話得先轉身）：" + back.join("、"));
  }
  console.log((bad === start ? "✓ " : "✗ ") + now + set.rooms.length + " 間、" + solid.length + " 塊、" + set.marks.length + " 個站位、" + set.cams.length + " 個機位" + (bad === start ? "" : "，" + (bad - start) + " 個問題")); out.forEach((t) => console.log(t));
}
now = "cloth："; for (const k of Object.keys(allow)) must(used.has(k), "「" + k + "」已經沒有場景在用了，從名單拿掉");
console.log(bad ? bad + " 個問題" : "全部通過"); process.exit(bad ? 1 : 0);
