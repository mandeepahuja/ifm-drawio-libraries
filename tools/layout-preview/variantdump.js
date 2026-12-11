const fs = require("fs");
const path = require("path");
const E = require(process.env.ENGINE || path.join(__dirname, "..", "..", "diagram-engine.js"));
const systems = JSON.parse(fs.readFileSync(path.join(__dirname, "real-systems.json"), "utf8"));
const nodes = systems[process.argv[2]];
const want = JSON.parse(process.argv[3]); // e.g. {"stagger":3,"stack":false}
const v = E.variantsFor(nodes).find((x) => Object.keys(want).every((k) => (x[k] || false) === want[k] || x[k] === want[k]) && x.sources === "aligned" && x.topRow && x.split === "balanced" && x.hubSide === "right");
const r = E.planOnce(JSON.parse(JSON.stringify(nodes)), { sequential: true, v });
let best = null;
[0, 1, 2].forEach((m) => {
  const routed = E.gridRoute(r, m);
  const alt = Object.assign({}, r, { cables: r.cables.map((c, i) => (routed[i] ? Object.assign({}, c, { wps: routed[i] }) : c)) });
  alt.score = E.score(alt);
  if (!best || alt.score.cost < best.score.cost) best = alt;
});
fs.writeFileSync(process.argv[4], JSON.stringify({ nodes: best.nodes.map((x) => ({ id: x.id, label: x.label, role: x.role, x: x.x, y: x.y, w: x.w, h: x.h })), cables: best.cables, warnings: [], stats: best.stats, bounds: best.bounds, routes: E.routes(best), score: best.score, variant: v, routing: "grid" }));
console.log(JSON.stringify(best.score));
