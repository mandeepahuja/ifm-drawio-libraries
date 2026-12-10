const fs = require("fs");
const path = require("path");
const E = require(path.join(__dirname, "..", "..", "diagram-engine.js"));
const systems = JSON.parse(fs.readFileSync(path.join(__dirname, "real-systems.json"), "utf8"));
const name = process.argv[2];
const nodes = systems[name];
const out = process.argv[3];
let best = { true: null, false: null };
E.variantsFor(nodes).forEach((v) => {
  const r = E.planOnce(JSON.parse(JSON.stringify(nodes)), { sequential: true, v });
  r.score = E.score(r); r.variant = v;
  const k = String(!!v.stack);
  if (!best[k] || r.score.cost < best[k].score.cost) best[k] = r;
});
for (const k of ["false", "true"]) {
  const r = best[k];
  if (!r) continue;
  let top = null;
  [0, 1, 2].forEach((mode) => {
    const routed = E.gridRoute(r, mode);
    const alt = Object.assign({}, r, { cables: r.cables.map((c, i) => (routed[i] ? Object.assign({}, c, { wps: routed[i] }) : c)) });
    alt.score = E.score(alt);
    const un = r.cables.filter((c, i) => !routed[i]).length;
    console.log(k, "mode", mode, `${r.bounds.w}x${r.bounds.h}`, "fit", alt.score.fit, "cr", alt.score.crossings, "thr", alt.score.through, "ov", alt.score.overlaps, "unrouted", un, "cost", Math.round(alt.score.cost));
    if (!top || alt.score.cost < top.score.cost) top = alt;
  });
  if (out && k === "true") {
    fs.writeFileSync(out, JSON.stringify({ nodes: top.nodes.map((x) => ({ id: x.id, label: x.label, role: x.role, x: x.x, y: x.y, w: x.w, h: x.h })), cables: top.cables, warnings: [], stats: top.stats, bounds: top.bounds, routes: E.routes(top), score: top.score, variant: top.variant, routing: "grid" }));
  }
}
