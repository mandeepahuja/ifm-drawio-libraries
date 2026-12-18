// usage: node explain_case.js  -> the candidates the planner compared for "your case 2" and why the winner won
const fs = require("fs"), path = require("path");
const E = require(path.join(__dirname, "..", "..", "diagram-engine-v2.js"));
E.setPortTable(JSON.parse(fs.readFileSync(path.join(__dirname, "..", "..", "ports-table.json"), "utf8")).p);
const shapes = JSON.parse(fs.readFileSync(path.join(__dirname, "shapes.json"), "utf8"));
let q = 0;
const N = (l, r, o) => { const s = shapes[l]; return Object.assign({ id: "n" + q++, label: l, role: r, w: s.w, h: s.h, points: s.points }, o || {}); };
const sensorsOn = (m, ls) => ls.map((l) => N(l, "sensor", { masterId: m.id }));
const sp = N("EBF017", "pwrsplit"), ms = [1, 2, 3, 4].map(() => N("AL1422", "master", { pwrVia: sp.id }));
const nodes = [N("CONTROLLOGIX", "plc"), N("DN4237", "psu"), sp].concat(ms, sensorsOn(ms[0], ["PN2094", "SM6020"]), sensorsOn(ms[1], ["O6D100"]), sensorsOn(ms[2], ["TW7000"]), sensorsOn(ms[3], ["PN2094"]));
const res = E.plan(nodes, { sequential: true, debug: true });
const all = res._all.filter((c) => c.routing === "grid");
const byCost = all.slice().sort((a, b) => a.score.cost - b.score.cost);
const mod = (c) => c.nodes.filter((n) => n.label === "EBF017")[0];
console.log("winner:", JSON.stringify(res.score));
console.log("grid candidates:", all.length);
byCost.slice(0, 10).forEach((c) => { const m = mod(c), s = c.score; console.log(`cost=${Math.round(s.cost)} loops=${s.loops} detour=${s.detour} wiggle=${s.wiggle} cross=${s.crossings} junc=${s.junctions} len=${s.length} fit=${s.fit} area=${s.area} labels=${s.labels} module@(${m.x},${m.y}) ${JSON.stringify(c.variant)}`); });
const clean = all.filter((c) => c.score.loops === 0).sort((a, b) => a.score.cost - b.score.cost)[0];
if (clean) { const s = clean.score, m = mod(clean); console.log("best loop-free:", `cost=${Math.round(s.cost)} loops=${s.loops} detour=${s.detour} wiggle=${s.wiggle} cross=${s.crossings} junc=${s.junctions} len=${s.length} fit=${s.fit} area=${s.area} module@(${m.x},${m.y})`); }
else console.log("no loop-free grid candidate among", all.length);
