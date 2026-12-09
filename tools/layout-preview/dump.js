// usage: node dump.js <scenario> <out.json>   (needs shapes.json from extract_shapes.py)
const fs = require("fs");
const path = require("path");
const E = require(process.env.ENGINE || path.join(__dirname, "..", "..", "diagram-engine.js"));
const sc = require("./scenarios.js");

const plan = E.plan(sc.build(process.argv[2]), { sequential: true });
fs.writeFileSync(process.argv[3], JSON.stringify({
  nodes: plan.nodes.map((x) => ({ id: x.id, label: x.label, role: x.role, x: x.x, y: x.y, w: x.w, h: x.h })),
  cables: plan.cables, warnings: plan.warnings, stats: plan.stats, bounds: plan.bounds,
  routes: E.routes(plan), score: plan.score, variant: plan.variant, routing: plan.routing
}));
