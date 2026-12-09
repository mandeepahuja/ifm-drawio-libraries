// usage: node dump.js <scenario> <out.json>   (needs shapes.json from extract_shapes.py)
const fs = require("fs");
const path = require("path");
const E = require(process.env.ENGINE || path.join(__dirname, "..", "..", "diagram-engine.js"));

const shapes = JSON.parse(fs.readFileSync(path.join(__dirname, "shapes.json"), "utf8"));

let seq = 0;
function n(label, role, opts) {
  const s = shapes[opts && opts.shape || label];
  if (!s) throw new Error("no shape " + label);
  return Object.assign({ id: "n" + seq++, label, role, w: s.w, h: s.h, points: s.points }, opts && opts.hubId ? { hubId: opts.hubId } : {});
}
const S = {
  screenshot() {
    const hub = n("AL2384", "hub");
    return [n("CONTROLLOGIX", "plc"), n("DN4012", "psu"), n("AL1422", "master"), n("PN2094", "sensor"), n("SM6020", "sensor"), n("SM6020", "sensor"), n("O6D100", "sensor"), hub,
      n("TSM201", "sensor", { hubId: hub.id }), n("TSM201", "sensor", { hubId: hub.id }), n("TSM201", "sensor", { hubId: hub.id }), n("TSM201", "sensor", { hubId: hub.id }), n("TW7000", "sensor")];
  },
  basic() {
    return [n("CONTROLLOGIX", "plc"), n("DN4012", "psu"), n("AL1422", "master"), n("PN2094", "sensor"), n("SM6020", "sensor"), n("O6D100", "sensor"), n("TW7000", "sensor"), n("VVB306", "sensor"), n("VVB306", "sensor")];
  },
  two() {
    return [n("CONTROLLOGIX", "plc"), n("DN4012", "psu"), n("AL1422", "master"), n("AL1422", "master"), n("PN2094", "sensor"), n("SM6020", "sensor"), n("O6D100", "sensor"), n("TW7000", "sensor"), n("VVB306", "sensor"), n("PN2094", "sensor"), n("SM6020", "sensor"), n("R1D102", "sensor")];
  },
  switch2() {
    return [n("AL3050", "switch"), n("CONTROLLOGIX", "plc"), n("DN4218", "psu"), n("AL1590", "master"), n("AL1402", "master"), n("PN2094", "sensor"), n("SM6020", "sensor"), n("O6D100", "sensor"), n("TW7000", "sensor"), n("VVB306", "sensor"), n("PN2094", "sensor")];
  },
  three() { const m=()=>n('AL1422','master'), s=()=>n('PN2094','sensor'); return [n('CONTROLLOGIX','plc'),n('DN4012','psu'),m(),m(),m(),s(),s(),s(),s(),s(),s(),n('SM6020','sensor'),n('O6D100','sensor'),n('TW7000','sensor')]; },
  hub2() { const hub=n('AL2301','hub'); return [n('CONTROLLOGIX','plc'),n('DN4012','psu'),n('AL1422','master'),hub,n('IF6123','sensor',{hubId:hub.id}),n('IF6123','sensor',{hubId:hub.id}),n('IF6123','sensor',{hubId:hub.id}),n('PN2094','sensor'),n('SM6020','sensor'),n('O6D100','sensor')]; },
  ae() {
    return [n("AE2400", "plc"), n("DN4012", "psu"), n("AL1590", "master"), n("PN2094", "sensor"), n("SM6020", "sensor"), n("O6D100", "sensor"), n("VVB306", "sensor")];
  },
  cr() {
    return [n("CR1203", "cr", { shape: "AE2400" }), n("AL3050", "switch"), n("DN4012", "psu"), n("AL1422", "master"), n("PN2094", "sensor"), n("SM6020", "sensor")];
  }
};
const nodes = S[process.argv[2]]();
const plan = E.plan(nodes, { sequential: true });
fs.writeFileSync(process.argv[3], JSON.stringify({ nodes: plan.nodes.map(x => ({ id: x.id, label: x.label, role: x.role, x: x.x, y: x.y, w: x.w, h: x.h, points: x.points })), cables: plan.cables, warnings: plan.warnings, stats: plan.stats, bounds: plan.bounds }));



