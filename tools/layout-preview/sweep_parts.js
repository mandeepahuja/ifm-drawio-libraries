// Sweeps EVERY master, hub and Ethernet module of ports-table.json (not a hand-picked few):
//   - fills each port with the signals its own pins can carry: the engine must give no "cannot carry" warning and draw the AUX cable only where the part has the socket
//   - puts a signal on a port whose pins cannot carry it: the engine must say so
// usage: node sweep_parts.js            ENGINE=path to test another engine file
const fs = require("fs"), path = require("path");
const E = require(process.env.ENGINE || path.join(__dirname, "..", "..", "diagram-engine-v2.js"));
const idx = JSON.parse(fs.readFileSync(path.join(__dirname, "..", "..", "catalog-index.json"), "utf8"));
const tbl = JSON.parse(fs.readFileSync(path.join(__dirname, "..", "..", "ports-table.json"), "utf8")).p;
E.setPortTable(tbl);

// the real snap points of the pictures (extracted from the libraries by extract_points.py)
const pts = Object.assign(JSON.parse(fs.readFileSync(path.join(__dirname, "shapes.json"), "utf8")), JSON.parse(fs.readFileSync(path.join(__dirname, "points.json"), "utf8")));
let q = 0, bad = 0, n = 0;
const node = (label, role, o) => { const s = pts[label]; return Object.assign({ id: "n" + q++, label, role, w: s.w, h: s.h, points: s.points }, o || {}); };
const dig = (label, o) => Object.assign({ id: "n" + q++, label, role: "sensor", w: 60, h: 40, points: [[0.5, 0]] }, o || {});
function fail(part, msg) { bad++; console.log("FAIL " + part.padEnd(7) + " " + msg); }

// one signal per signal-carrying pin, the first kind the pin offers (an IO-Link pin is left to its device)
function fill(pins) {
  const sigs = [];
  Object.keys(pins).sort().forEach((k) => {
    const kinds = pins[k].filter((x) => x !== "IOL" && x !== "TEMP");
    if (pins[k].indexOf("TEMP") >= 0) sigs.push("IN");
    else if (kinds.length) sigs.push(kinds.indexOf("AI") >= 0 && kinds.indexOf("DI") < 0 ? "AI" : kinds[0]);
    else sigs.push("IN");
  });
  return sigs;
}
const plan = (list) => E.plan(list, { sequential: true });

Object.keys(tbl).sort().forEach((p) => {
  const T = tbl[p];
  if (!pts[p] || !T.io || !T.io.g) return;
  const role = T.t === "hub" ? "hub" : "master";
  n++;
  const parent = node("AL1422", "master");
  const dev = node(p, role);
  const base = [node("CONTROLLOGIX", "plc"), node("DN4012", "psu")];
  const list = role === "hub" ? base.concat([parent, dev]) : base.concat([dev]);
  // 1. every port carries what its pins allow
  let c = 0;
  T.io.g.forEach((g) => {
    const sg = fill(g.p);
    for (let i = 0; i < g.n; i++, c++) {
      const tok = sg.length === 1 && sg[0] === "IN" ? "PN2094" : sg.join("+");
      const k = tok === "PN2094" ? node("PN2094", "sensor") : dig(tok);
      if (role === "hub") k.hubId = dev.id; else { k.masterId = dev.id; k.portNo = c + 1; }
      list.push(k);
    }
  });
  let r;
  try { r = plan(list); } catch (e) { fail(p, "throws " + e.message); return; }
  const cannot = r.warnings.filter((w) => /cannot carry|has no analog|input module|output module|has \d+ (input|output) port/.test(w));
  if (cannot.length) fail(p, "full load refused: " + cannot[0].slice(0, 140));
  const aux = r.cables.filter((x) => x.kind === "pwr" && x.tgt === dev.id).length;
  if (role === "hub" && !!aux !== !!T.aux) fail(p, `AUX cable ${aux ? "drawn" : "missing"}, datasheet ${T.aux ? "has" : "has no"} AUX socket`);
  const capRow = r.capacity.filter((x) => x.id === dev.id)[0];
  if (capRow && capRow.used > capRow.total) fail(p, `${capRow.used} devices on ${capRow.total} ports`);
  // 2. a signal the first port cannot carry is refused
  const pins0 = T.io.g[0].p, kinds = new Set(); Object.keys(pins0).forEach((k) => pins0[k].forEach((x) => kinds.add(x)));
  ["DO", "DI", "AO", "AI"].forEach((sig) => {
    if (kinds.has(sig) || (sig === "DI" && kinds.has("TEMP"))) return;
    const l2 = role === "hub" ? base.concat([node("AL1422", "master"), dev2()]) : base.concat([dev3()]);
    function dev2() { return Object.assign(node(p, "hub"), { id: "dev" }); }
    function dev3() { return Object.assign(node(p, "master"), { id: "dev" }); }
    const k = dig(sig); if (role === "hub") k.hubId = "dev"; else { k.masterId = "dev"; k.portNo = 1; }
    l2.push(k);
    const r2 = plan(l2);
    if (!r2.warnings.some((w) => /cannot carry|has no analog|input module|output module|input port|output port/.test(w))) fail(p, `a ${sig} on port 1 was not refused (pins: ${JSON.stringify(pins0)})`);
  });
});
console.log(`${n} parts swept, ${bad} problem${bad === 1 ? "" : "s"}`);
process.exit(bad ? 1 : 0);
