/* 一個 cut 的灰模連著畫，給「看分鏡」用。同一份檔案跑在兩個地方：丟到背景（Worker）慢慢畫，播放才不會卡；背景開不起來的時候，網頁自己一張一張畫。
   job：{ set 場景（攝影棚是空的）, cam, light, w, h, frames: [{ id, cast }] }。cast 的人帶著 as：站哪裡、朝哪邊、什麼姿勢都算好了。
   一張畫好就給一張：{ id, gray 一點一個深淺, heads 每個人頭頂在畫面的哪裡 [x, y]（0 到 1，畫面外會超過；在鏡頭後面是 null） } */
(() => {
  const back = typeof document === "undefined" && typeof importScripts === "function";
  if (back) { self.window = self; importScripts(...["rules", "core", "../specs/studio", "../specs/sets", "previz", "sets"].map((f) => f + ".js" + self.location.search)); }
  const SD = window.SD, PV = SD.PV;
  SD.drawGray = function* ({ set, cam, light, w, h, frames }) {
    const kit = set && SD.ST.kit(set), S = kit ? kit.S : window.SD_STUDIO, C = S.cams.find((c) => c.id === cam) || S.cams[0], draw = (kit || PV).film(...(kit ? [] : [S]), C, light, w, h, 2);
    for (const { id, cast } of frames) {
      const img = draw(cast), gray = new Uint8Array(w * h); for (let i = 0; i < gray.length; i++) gray[i] = img.data[i * 4];
      yield { id, gray, heads: img.spots.map((s) => { const p = PV.project(C, w, h, [s.head[0], s.head[1], s.top]); return p.z > 0.2 ? [p.x / w, p.y / h] : null; }) };
    }
  };
  if (back) self.onmessage = (e) => { for (const x of SD.drawGray(e.data)) self.postMessage(x, [x.gray.buffer]); self.postMessage({ done: true }); };
})();
