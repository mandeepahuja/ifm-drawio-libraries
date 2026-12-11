const fs = require("fs");
const path = require("path");
const E = require(process.env.ENGINE || path.join(__dirname, "..", "..", "diagram-engine.js"));
const systems = JSON.parse(fs.readFileSync(path.join(__dirname, "real-systems.json"), "utf8"));
const nodes = systems[process.argv[2]];
const rows = [];
E.variantsFor(nodes).forEach((v) => {
  const r = E.planOnce(JSON.parse(JSON.stringify(nodes)), { sequential: true, v });
  r.score = E.score(r);
  let best = { s: r.score, how: "hand" };
  [0, 1, 2].forEach((m) => {
    try {
      const routed = E.gridRoute(r, m);
      const alt = Object.assign({}, r, { cables: r.cables.map((c, i) => (routed[i] ? Object.assign({}, c, { wps: routed[i] }) : c)) });
      const s = E.score(alt);
      if (s.cost < best.s.cost) best = { s, how: "grid" + m };
    } catch (e) {}
  });
  rows.push({ fam: (v.stack ? "S" : "-") + (v.stagger || "-"), src: v.sources, top: v.topRow, split: v.split, hs: v.hubSide, w: r.bounds.w, h: r.bounds.h, cr: best.s.crossings, thr: best.s.through, ov: best.s.overlaps, fit: best.s.fit, cost: Math.round(best.s.cost), how: best.how });
});
rows.sort((a, b) => a.cost - b.cost);
const byFam = {};
rows.forEach((r) => { (byFam[r.fam] = byFam[r.fam] || []).push(r); });
Object.keys(byFam).forEach((f) => { console.log(f, JSON.stringify(byFam[f].slice(0, 2))); });
