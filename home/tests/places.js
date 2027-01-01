// 考試用的機位表：每一台機器拍得到哪些位置、哪些只拍到一半、哪些太小、哪些是背面。平常是網頁算好送給主機的，try_play.py 沒有網頁，所以先算好存成 places.json。
// 改過攝影棚、辦公室、超商、咖啡店的機位或站位，就重算一次：node home/tests/places.js
const path = require("path"), fs = require("fs"), R = path.join(__dirname, "..", "..");
global.window = global;
for (const f of ["app/rules.js", "specs/studio.js", "specs/sets.js", "app/core.js", "app/previz.js", "app/sets.js", "app/stage.js"]) require(path.join(R, f));
const { PV, ST } = SD, S = SD_STUDIO, KEY = { out: "half", small: "tiny", back: "back" };
const hall = { S, marks: (c) => PV.marksOf(S, c), sees: (c, id) => PV.sees(S, c, id), head: (c, id) => PV.head(S, c, id, "") };
const rows = ["SET01", "SET31", "SET41", "SET51"].map((set) => {
  const K = set === "SET01" ? hall : ST.kit(set), t = { sees: {}, half: {}, tiny: {}, back: {} };
  for (const c of K.S.cams) {
    const l = K.marks(c.id).filter((m) => K.sees(c.id, m.id));
    const f = (set !== "SET01" && ST.faces ? ST : PV).faces(K.S, l.map((m) => ({ who: { height: 165, sex: "F", build: {} }, mark: m.id, pose: m.sit ? "sit" : "stand" })), c, "9:16");
    l.forEach((m, i) => {
      const k = KEY[K.head(c.id, m.id) ? f[i] : "out"];
      (t.sees[c.id] = t.sees[c.id] || []).push(m.id);
      if (k) (t[k][c.id] = t[k][c.id] || []).push(m.id);
    });
  }
  return JSON.stringify(set) + ": " + JSON.stringify(t);
});
fs.writeFileSync(path.join(__dirname, "places.json"), "{\n" + rows.join(",\n") + "\n}\n");
