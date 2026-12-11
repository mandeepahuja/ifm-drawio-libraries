// usage: node allvariants.js <ex3|big>   scores every variant (before grid routing) and prints the best ones
const fs = require("fs");
const path = require("path");
const E = require(process.env.ENGINE || path.join(__dirname, "..", "..", "diagram-engine.js"));
const systems = JSON.parse(fs.readFileSync(path.join(__dirname, "real-systems.json"), "utf8"));
const nodes = systems[process.argv[2]];
const rows = [];
E.variantsFor(nodes).forEach((v) => {
  const r = E.planOnce(JSON.parse(JSON.stringify(nodes)), { sequential: true, v });
  const s = r.score || E.score(r);
  rows.push({ v: [v.sources, v.srcOrder, v.topRow ? "top" : "notop", v.split, v.hubSide, v.stack ? "stack" : "", v.stagger ? "stag" + v.stagger : ""].join("/"),
    w: r.bounds.w, h: r.bounds.h, cr: s.crossings, thr: s.through, ov: s.overlaps, fit: s.fit });
});
rows.sort((a, b) => (b.fit - a.fit));
rows.slice(0, 15).forEach((r) => console.log(JSON.stringify(r)));
