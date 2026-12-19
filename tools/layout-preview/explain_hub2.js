// usage: node explain_hub2.js -> candidates for a master with a hub of 16 sensors on Y cables (pairs) and one sensor on the master's right
const fs = require("fs"), path = require("path");
const E = require(process.env.ENGINE || path.join(__dirname, "..", "..", "diagram-engine-v2.js"));
E.setPortTable(JSON.parse(fs.readFileSync(path.join(__dirname, "..", "..", "ports-table.json"), "utf8")).p);
const shapes = JSON.parse(fs.readFileSync(path.join(__dirname, "shapes.json"), "utf8"));
let q = 0;
const N = (l, r, o) => { const s = shapes[l]; return Object.assign({ id: "n" + q++, label: l, role: r, w: s.w, h: s.h, points: s.points }, o || {}); };
const m = N("AL1422", "master"), h = N("AL2301", "hub", { masterId: m.id });
const pn = N("PN2094", "sensor", { masterId: m.id });
const nodes = [N("CONTROLLOGIX", "plc"), N("DN4012", "psu"), m, h, pn, { id: "acc1", label: "E10802", role: "sensor", w: 50, h: 50, points: [[0.5, 0]], viaId: pn.id, accCable: true }];
for (let i = 0; i < 8; i++) { const a = N("IF6123", "sensor", { hubId: h.id }); nodes.push(a); nodes.push(N("IF6123", "sensor", { hubId: h.id, pairOf: a.id })); }
const res = E.plan(nodes, { sequential: true, debug: true });
const at = (c, l) => c.nodes.filter((n) => n.label === l)[0];
console.log("winner:", JSON.stringify(res.variant), "tiered", !!res.tiered, "plc@", at(res, "CONTROLLOGIX").x, at(res, "CONTROLLOGIX").y, "master@", at(res, "AL1422").x, "w", res.bounds.w, "h", res.bounds.h, "cost", Math.round(res.score.cost));
res._all.filter((c) => c.routing === "grid").sort((a, b) => a.score.cost - b.score.cost).filter((c) => !process.env.RT || c.variant.rtop).slice(0, 10).forEach((c) => {
  const s = c.score, v = c.variant;
  console.log(`cost=${Math.round(s.cost)} ${v.srcOrder}/${v.sources}/${v.hubSide}/rtop=${v.rtop} plc@${Math.round(at(c, "CONTROLLOGIX").x)},${Math.round(at(c, "CONTROLLOGIX").y)} master@${Math.round(at(c, "AL1422").x)} fit=${s.fit} loops=${s.loops} detour=${s.detour} cross=${s.crossings} len=${s.length} labels=${s.labels} order=${s.order}`);
});
