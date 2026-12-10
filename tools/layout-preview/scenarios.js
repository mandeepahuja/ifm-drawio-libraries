// Typical systems used by dump.js (pictures) and suite.js (pass / fail).
const fs = require("fs");
const path = require("path");
const shapes = JSON.parse(fs.readFileSync(path.join(__dirname, "shapes.json"), "utf8"));

let seq = 0;
function n(label, role, opts) {
  const s = shapes[(opts && opts.shape) || label];
  if (!s) throw new Error("no shape " + label + " (run extract_shapes.py)");
  return Object.assign({ id: "n" + seq++, label, role, w: s.w, h: s.h, points: s.points }, Object.assign({}, opts && opts.hubId ? { hubId: opts.hubId } : {}, opts && opts.viaId ? { viaId: opts.viaId } : {}, opts && opts.masterId ? { masterId: opts.masterId, portNo: opts.portNo || null } : {}));
}
const M = () => n("AL1422", "master"), P = () => n("PN2094", "sensor");

const S = {
  screenshot() {
    const hub = n("AL2384", "hub");
    return [n("CONTROLLOGIX", "plc"), n("DN4012", "psu"), M(), P(), n("SM6020", "sensor"), n("SM6020", "sensor"), n("O6D100", "sensor"), hub,
      n("TSM201", "sensor", { hubId: hub.id }), n("TSM201", "sensor", { hubId: hub.id }), n("TSM201", "sensor", { hubId: hub.id }), n("TSM201", "sensor", { hubId: hub.id }), n("TW7000", "sensor")];
  },
  basic() { return [n("CONTROLLOGIX", "plc"), n("DN4012", "psu"), M(), P(), n("SM6020", "sensor"), n("O6D100", "sensor"), n("TW7000", "sensor"), n("VVB306", "sensor"), n("VVB306", "sensor")]; },
  two() { return [n("CONTROLLOGIX", "plc"), n("DN4012", "psu"), M(), M(), P(), n("SM6020", "sensor"), n("O6D100", "sensor"), n("TW7000", "sensor"), n("VVB306", "sensor"), P(), n("SM6020", "sensor"), n("R1D102", "sensor")]; },
  three() { return [n("CONTROLLOGIX", "plc"), n("DN4012", "psu"), M(), M(), M(), P(), P(), P(), P(), P(), P(), n("SM6020", "sensor"), n("O6D100", "sensor"), n("TW7000", "sensor")]; },
  switch2() { return [n("AL3050", "switch"), n("CONTROLLOGIX", "plc"), n("DN4218", "psu"), n("AL1590", "master"), n("AL1402", "master"), P(), n("SM6020", "sensor"), n("O6D100", "sensor"), n("TW7000", "sensor"), n("VVB306", "sensor"), P()]; },
  ae() { return [n("AE2400", "plc"), n("DN4012", "psu"), n("AL1590", "master"), P(), n("SM6020", "sensor"), n("O6D100", "sensor"), n("VVB306", "sensor")]; },
  cr() { return [n("CR1203", "cr", { shape: "AE2400" }), n("AL3050", "switch"), n("DN4012", "psu"), M(), P(), n("SM6020", "sensor")]; },
  hub2() {
    const hub = n("AL2301", "hub");
    return [n("CONTROLLOGIX", "plc"), n("DN4012", "psu"), M(), hub, n("IF6123", "sensor", { hubId: hub.id }), n("IF6123", "sensor", { hubId: hub.id }), n("IF6123", "sensor", { hubId: hub.id }), P(), n("SM6020", "sensor"), n("O6D100", "sensor")];
  },
  al13() { return [n("CONTROLLOGIX", "plc"), n("DN4012", "psu"), n("AL1340", "master"), n("AL1340", "master"), P(), P(), P(), P(), P(), P(), P()]; },
  full() {
    const hub = n("AL2384", "hub");
    return [n("CONTROLLOGIX", "plc"), n("DN4012", "psu"), M(), n("AE2400", "gateway"), P(), n("SM6020", "sensor"), n("SM6020", "sensor"), n("O6D100", "sensor"), hub,
      n("TSM201", "sensor", { hubId: hub.id }), n("TSM201", "sensor", { hubId: hub.id }), n("TSM201", "sensor", { hubId: hub.id }), n("TSM201", "sensor", { hubId: hub.id }), n("TW7000", "sensor")];
  },
  iotOnly() { return [n("DN4012", "psu"), n("AL1352", "master"), n("AL1352", "master"), n("AE2400", "gateway"), P(), n("SM6020", "sensor"), P(), n("O6D100", "sensor")]; },
  iotOnly1() { return [n("DN4012", "psu"), n("AL1352", "master"), n("AE2400", "gateway"), P(), n("SM6020", "sensor")]; },
  adapter() {
    const dp = n("DP2200", "sensor"), dp2 = n("DP2200", "sensor");
    return [n("CONTROLLOGIX", "plc"), n("DN4012", "psu"), M(), dp, n("PN2094", "sensor", { viaId: dp.id }), P(), dp2, n("SM6020", "sensor", { viaId: dp2.id }), n("SM6020", "sensor")];
  },
  ports() {
    const m1 = M(), m2 = n("AL1340", "master");
    return [n("CONTROLLOGIX", "plc"), n("DN4012", "psu"), m1, m2,
      n("PN2094", "sensor", { masterId: m1.id, portNo: 2 }), n("SM6020", "sensor", { masterId: m1.id, portNo: 3 }), n("O6D100", "sensor", { masterId: m1.id, portNo: 8 }),
      n("TW7000", "sensor", { masterId: m2.id, portNo: 4 }), n("VVB306", "sensor", { masterId: m2.id, portNo: 1 }), n("PN2094", "sensor")];
  },
  ip67psu() { return [n("CONTROLLOGIX", "plc"), n("DN4218", "psu"), M(), n("AE2400", "gateway"), P(), n("SM6020", "sensor")]; },
  gwIot() { return [n("CONTROLLOGIX", "plc"), n("DN4012", "psu"), n("AL1340", "master"), n("AE2400", "gateway"), P(), n("SM6020", "sensor"), n("O6D100", "sensor")]; },
  gwIot2() { return [n("CONTROLLOGIX", "plc"), n("DN4012", "psu"), n("AL1590", "master"), n("AE2400", "gateway"), P(), n("SM6020", "sensor"), n("O6D100", "sensor")]; },
  gwNoIot() { return [n("CONTROLLOGIX", "plc"), n("DN4012", "psu"), M(), n("AE2400", "gateway"), P(), n("SM6020", "sensor")]; }
};

// odd inputs that must never throw or place devices off the canvas
const EDGE = {
  "no controller": () => [n("DN4012", "psu"), M(), P(), P()],
  "no power supply": () => [n("CONTROLLOGIX", "plc"), M(), P()],
  "controller only": () => [n("CONTROLLOGIX", "plc")],
  "two controllers": () => [n("CONTROLLOGIX", "plc"), n("CONTROLLOGIX", "plc"), n("DN4012", "psu"), M(), P()],
  "two power supplies": () => [n("CONTROLLOGIX", "plc"), n("DN4012", "psu"), n("DN4012", "psu"), M(), M(), P()],
  "hub only": () => [n("CONTROLLOGIX", "plc"), n("DN4012", "psu"), M(), n("AL2301", "hub")],
  "more sensors than ports": () => [n("CONTROLLOGIX", "plc"), n("DN4012", "psu"), n("AL1402", "master"), P(), P(), P(), P(), P(), P()]
};

module.exports = { S, EDGE, build: (name) => { seq = 0; return S[name](); }, buildEdge: (name) => { seq = 0; return EDGE[name](); } };
