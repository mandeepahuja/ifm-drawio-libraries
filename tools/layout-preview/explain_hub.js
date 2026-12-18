// usage: node explain_hub.js  -> the candidates the planner compared for "Splitters with every cable named" (master, hub, 8 splitters, 16 sensors)
const fs = require("fs"), path = require("path");
const E = require(process.env.ENGINE || path.join(__dirname, "..", "..", "diagram-engine-v2.js"));
E.setPortTable(JSON.parse(fs.readFileSync(path.join(__dirname, "..", "..", "ports-table.json"), "utf8")).p);
const shapes = JSON.parse(fs.readFileSync(path.join(__dirname, "shapes.json"), "utf8"));
let q = 0;
const N = (l, r, o) => { const s = shapes[l]; return Object.assign({ id: "n" + q++, label: l, role: r, w: s.w, h: s.h, points: s.points }, o || {}); };
const m = N("AL1422", "master"), h = N("AL2301", "hub", { masterId: m.id });
const nodes = [N("CONTROLLOGIX", "plc"), N("DN4012", "psu"), m, h];
for (let i = 0; i < 8; i++) { const sp = N("EBC113", "sensor", { hubId: h.id }); nodes.push(sp); nodes.push(N("IF6123", "sensor", { viaId: sp.id })); nodes.push(N("IF6123", "sensor", { viaId: sp.id })); }
const res = E.plan(nodes, { sequential: true, debug: true });
const at = (c, l) => c.nodes.filter((n) => n.label === l)[0];
console.log("winner:", JSON.stringify(res.variant), "master@", at(res, "AL1422").x, "hub@", at(res, "AL2301").x, "w", res.bounds.w, "h", res.bounds.h);
res._all.filter((c) => c.routing === "grid").sort((a, b) => a.score.cost - b.score.cost).slice(0, 12).forEach((c) => {
  const s = c.score;
  console.log(`cost=${Math.round(s.cost)} master@${Math.round(at(c, "AL1422").x)} hub@${Math.round(at(c, "AL2301").x)} fit=${s.fit} loops=${s.loops} detour=${s.detour} cross=${s.crossings} junc=${s.junctions} len=${s.length} ${JSON.stringify(c.variant)}`);
});

