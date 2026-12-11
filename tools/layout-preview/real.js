// usage: node real.js <ex3|big> <out.json>   plans a real Quick Build system captured in real-systems.json
const fs = require("fs");
const path = require("path");
const E = require(process.env.ENGINE || path.join(__dirname, "..", "..", "diagram-engine.js"));
const systems = JSON.parse(fs.readFileSync(path.join(__dirname, "real-systems.json"), "utf8"));
const t0 = Date.now();
const plan = E.plan(JSON.parse(JSON.stringify(systems[process.argv[2]])), { sequential: true });
const ms = Date.now() - t0;
if (process.argv[3]) {
  fs.writeFileSync(process.argv[3], JSON.stringify({
    nodes: plan.nodes.map((x) => ({ id: x.id, label: x.label, role: x.role, x: x.x, y: x.y, w: x.w, h: x.h })),
    cables: plan.cables, warnings: plan.warnings, stats: plan.stats, bounds: plan.bounds,
    routes: E.routes(plan), score: plan.score, variant: plan.variant, routing: plan.routing
  }));
}
const s = plan.score, b = plan.bounds;
console.log(`${process.argv[2]}: ${b.w}x${b.h} fit=${s.fit} len=${s.length} cr=${s.crossings} thr=${s.through} ov=${s.overlaps} lab=${s.labels} junc=${s.junctions} ${plan.routing} stack=${!!plan.variant.stack} ${ms}ms`);
