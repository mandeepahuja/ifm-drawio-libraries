// usage: node explain_pump.js  -> the candidates the planner compared for PLC + supply + one master with four sensors
const fs = require("fs"), path = require("path");
const E = require(process.env.ENGINE || path.join(__dirname, "..", "..", "diagram-engine-v2.js"));
E.setPortTable(JSON.parse(fs.readFileSync(path.join(__dirname, "..", "..", "ports-table.json"), "utf8")).p);
const shapes = JSON.parse(fs.readFileSync(path.join(__dirname, "shapes.json"), "utf8"));
let q = 0;
const N = (l, r, o) => { const s = shapes[l]; return Object.assign({ id: "n" + q++, label: l, role: r, w: s.w, h: s.h, points: s.points }, o || {}); };
const m = N("AL1422", "master");
const nodes = [N("CONTROLLOGIX", "plc"), N("DN4012", "psu"), m, N("PN2094", "sensor", { masterId: m.id }), N("PN2094", "sensor", { masterId: m.id }), N("SM6020", "sensor", { masterId: m.id }), N("TW7000", "sensor", { masterId: m.id })];
const res = E.plan(nodes, { sequential: true, debug: true });
const at = (c, l) => c.nodes.filter((n) => n.label === l)[0];
console.log("winner:", res.variant.srcOrder, "cost", Math.round(res.score.cost));
res._all.filter((c) => c.routing === "grid").sort((a, b) => a.score.cost - b.score.cost).slice(0, 12).forEach((c) => {
  const s = c.score, p = at(c, "DN4012"), l = at(c, "CONTROLLOGIX");
  console.log(`cost=${Math.round(s.cost)} ord=${c.variant.srcOrder}/${c.variant.sources} order=${s.order} loops=${s.loops} detour=${s.detour} cross=${s.crossings} junc=${s.junctions} labels=${s.labels} fit=${s.fit} len=${s.length} psu@(${p.x},${p.y}) plc@(${l.x},${l.y})`);
});
