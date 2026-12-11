// usage: node dumpvariant.js <ex3|big> <out.json> [srcOrder] [stagger]   grid-routes one variant and writes it for render.py
const fs = require("fs");
const path = require("path");
const E = require(process.env.ENGINE);
const systems = JSON.parse(fs.readFileSync(path.join(__dirname, "real-systems.json"), "utf8"));
const nodes = systems[process.argv[2]];
const so = process.argv[4] || "default", sg = Number(process.argv[5] || 3);
const v = E.variantsFor(nodes).find((x) => (x.stagger || 0) === sg && !x.stack && x.sources === "aligned" && x.srcOrder === so && x.topRow && x.split === "balanced" && x.hubSide === "right");
const r = E.planOnce(JSON.parse(JSON.stringify(nodes)), { sequential: true, v });
let best = null;
[0, 1, 2].forEach((m) => {
  const routed = E.gridRoute(r, m);
  const alt = Object.assign({}, r, { cables: r.cables.map((c, i) => (routed[i] ? Object.assign({}, c, { wps: routed[i] }) : c)) });
  alt.score = E.score(alt);
  if (!best || alt.score.cost < best.score.cost) best = alt;
});
fs.writeFileSync(process.argv[3], JSON.stringify({
  nodes: best.nodes.map((x) => ({ id: x.id, label: x.label, role: x.role, x: x.x, y: x.y, w: x.w, h: x.h })),
  cables: best.cables, warnings: best.warnings, stats: best.stats, bounds: best.bounds,
  routes: E.routes(best), score: best.score, variant: v, routing: "grid"
}));
console.log(JSON.stringify(best.score));
