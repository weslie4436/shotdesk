/* 很小的畫面更新器：每次照資料重算整個畫面，只改真的有變的地方。
   好處是打字游標、正在播的影片、捲動位置都不會被洗掉。不用任何外部套件。 */
(() => {
  const SD = (window.SD = window.SD || {});
  const NS = "http://www.w3.org/2000/svg";
  const SVG = new Set(["svg", "path", "circle", "rect", "line", "g", "polyline", "ellipse"]);
  const AS_PROP = new Set(["value", "checked", "disabled", "selected", "muted", "loop", "playsInline", "indeterminate", "hidden", "open", "readOnly", "multiple"]);

  const flat = (list, out) => {
    for (const x of list) {
      if (Array.isArray(x)) flat(x, out);
      else if (x === null || x === undefined || x === false || x === true || x === "") continue;
      else out.push(typeof x === "object" ? x : { text: String(x) });
    }
    return out;
  };
  SD.h = (tag, props, ...kids) => {
    const p = props || {};
    return { tag, p, k: flat(kids, []), key: p.key };
  };

  const setProp = (el, name, now, was, svg) => {
    if (name === "key" || name === "ref") return;
    if (name.startsWith("on")) {
      const ev = name.slice(2), bag = (el.__on = el.__on || {});
      if (!(ev in bag)) el.addEventListener(ev, (e) => { const f = el.__on[ev]; if (f) return f(e); }, ev === "wheel" || ev === "touchmove" ? { passive: false } : undefined);
      bag[ev] = now || null;
      return;
    }
    if (name === "style") {
      if (typeof now === "string" || !now) { if (now !== was) el.style.cssText = now || ""; return; }
      const old = was && typeof was === "object" ? was : {};
      for (const k in old) if (!(k in now)) el.style.removeProperty(k);
      for (const k in now) if (now[k] !== old[k]) { if (now[k] === null || now[k] === undefined) el.style.removeProperty(k); else el.style.setProperty(k, String(now[k])); }
      return;
    }
    if (AS_PROP.has(name) && !svg) {
      /* 數字和時間離開格子才存。你正在打的時候不能動它，不然畫面一更新，打到一半的字就被蓋掉 */
      if (name === "value" && now === was && el === document.activeElement && /^(number|time)$/.test(el.type)) return;
      const v = name === "value" ? (now === null || now === undefined ? "" : String(now)) : !!now;
      if (el[name] !== v) el[name] = v;
      return;
    }
    if (now === was) return;
    if (now === null || now === undefined || now === false) el.removeAttribute(name);
    else el.setAttribute(name, now === true ? "" : String(now));
  };

  const make = (v, svg) => {
    if (v.text !== undefined) { const t = document.createTextNode(v.text); t.__v = v; return t; }
    const s = svg || SVG.has(v.tag), el = s ? document.createElementNS(NS, v.tag) : document.createElement(v.tag);
    el.__v = { tag: v.tag, p: {}, k: [], key: v.key };
    update(el, v, s);
    if (v.p.ref) v.p.ref(el);
    return el;
  };
  const update = (el, v, svg) => {
    const was = el.__v;
    if (v.text !== undefined) { if (was.text !== v.text) el.nodeValue = v.text; el.__v = v; return; }
    const s = svg || SVG.has(v.tag);
    for (const n in was.p) if (!(n in v.p)) setProp(el, n, undefined, was.p[n], s);
    /* select 的 value 要等選項都在了才設得進去，所以 value 最後設 */
    for (const n in v.p) if (n !== "value") setProp(el, n, v.p[n], was.p[n], s);
    if (!v.p.raw) kids(el, v.k, s && v.tag !== "foreignObject");
    if ("value" in v.p) setProp(el, "value", v.p.value, was.p.value, s);
    el.__v = v;
  };
  const same = (el, v) => { const w = el.__v; return w && (v.text !== undefined ? w.text !== undefined : w.tag === v.tag && w.key === v.key); };
  const gone = (el) => { const v = el.__v; if (v && v.p && v.p.gone) v.p.gone(el); for (const c of [...el.childNodes]) gone(c); };
  const kids = (el, list, svg) => {
    const keyed = new Map(), loose = [];
    for (const n of el.childNodes) { const w = n.__v; if (!w) continue; if (w.key !== undefined) keyed.set(w.key, n); else loose.push(n); }
    let li = 0;
    const use = list.map((v) => {
      let n = null;
      if (v.key !== undefined) { n = keyed.get(v.key) || null; if (n && !same(n, v)) n = null; if (n) keyed.delete(v.key); }
      else { for (let i = li; i < loose.length; i++) if (loose[i] && same(loose[i], v)) { n = loose[i]; loose[i] = null; if (i === li) li++; break; } }
      return n;
    });
    /* 用不到的要先拿掉再排位置。留到最後才拿的話，它後面的都會被搬一次家：搬過家的影片會停，開著的視窗會掉到頁面底下 */
    for (const n of [...keyed.values(), ...loose]) if (n) { gone(n); n.remove(); }
    let at = el.firstChild;
    list.forEach((v, i) => {
      let n = use[i];
      if (n) update(n, v, svg); else n = make(v, svg);
      if (n === at) at = at.nextSibling;
      else el.insertBefore(n, at);
    });
  };
  SD.mount = (el, list) => kids(el, flat([list], []), false);
})();
