// usage: node explain_y.js  -> the candidate layouts the planner compared for a PLC + switch + supply + small power splitter system
const fs = require("fs"), path = require("path");
const E = require(process.env.ENGINE || path.join(__dirname, "..", "..", "diagram-engine-v2.js"));
E.setPortTable(JSON.parse(fs.readFileSync(path.join(__dirname, "..", "..", "ports-table.json"), "utf8")).p);
const shapes = JSON.parse(fs.readFileSync(path.join(__dirname, "shapes.json"), "utf8"));
let q = 0;
const N = (l, r, o) => { const s = shapes[l]; return Object.assign({ id: "n" + q++, label: l, role: r, w: s.w, h: s.h, points: s.points }, o || {}); };
const m = N("AL1422", "master"), h = N("AL2301", "hub", { masterId: m.id });
const nodes = [N("CONTROLLOGIX", "plc"), N("AL3050", "switch"), N("DN4012", "psu"), N("E12788", "pwrsplit"), m, N("PN2094", "sensor", { masterId: m.id }), h];
for (let i = 0; i < 6; i++) nodes.push(N("IF6123", "sensor", { hubId: h.id }));
const spId = nodes[3].id;
for (const st of ["", "h", "v", "hv"]) {
  const r = E.planWithFlips(nodes, st ? { [spId]: st } : {}, { sequential: true, debug: true });
  const all = r._all.slice().sort((a, b) => a.score.cost - b.score.cost);
  console.log("splitter state '" + st + "': winner cost=" + Math.round(r.score.cost) + " loops=" + r.score.loops + " detour=" + r.score.detour + " cross=" + r.score.crossings + " over=" + r.score.overlaps + " fit=" + r.score.fit + " order=" + r.variant.srcOrder + " sources=" + r.variant.sources);
  all.slice(0, 4).forEach((c) => console.log("    " + c.routing + " cost=" + Math.round(c.score.cost) + " loops=" + c.score.loops + " detour=" + c.score.detour + " cross=" + c.score.crossings + " over=" + c.score.overlaps + " junc=" + c.score.junctions + " fit=" + c.score.fit + " " + c.variant.srcOrder + "/" + c.variant.sources));
}
