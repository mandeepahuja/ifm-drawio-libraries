// Compares what the ENGINE derives for every part (ports of the picture, with the port table loaded) with what the datasheet table says.
// usage: node check_engine_ports.js        (uses diagram-engine-v2.js; ENGINE=path to use another)
const fs = require("fs"), path = require("path");
const E = require(process.env.ENGINE || path.join(__dirname, "..", "..", "diagram-engine-v2.js"));
const idx = JSON.parse(fs.readFileSync(path.join(__dirname, "..", "..", "catalog-index.json"), "utf8"));
const tbl = JSON.parse(fs.readFileSync(path.join(__dirname, "..", "..", "ports-table.json"), "utf8")).p;
E.setPortTable(tbl);

let ok = 0; const bad = [];
Object.keys(tbl).sort().forEach((p) => {
  const t = tbl[p], hit = idx.skus[p]; if (!hit) return;
  const tt = idx.t[hit[0] + "," + hit[1]]; if (!tt) return;
  const role = E.classifyLabel(p);
  if (role !== "master" && role !== "hub") return;
  const pts = []; for (let i = 0; i < tt[1]; i++) pts.push([0.25 + 0.5 * (i % 2), 0.1 + i * 0.05]);
  const o = E.portsFor({ role, label: p, points: pts });
  const issues = [];
  if (t.io && o.io.length !== t.io.n && !(t.t === "hub" && /^AL52/.test(p))) issues.push(`IO ports: engine ${o.io.length}, datasheet ${t.io.n}`);
  if (role === "hub") {
    if (!!t.aux !== !!o.aux) issues.push(`AUX socket: engine ${o.aux ? "yes" : "no"}, datasheet ${t.aux ? "yes" : "no"}`);
  }
  if (role === "master") {
    const outDrawn = !/^AL4/.test(p);
    if (outDrawn && !!t.pout !== !!o.pwrOut) issues.push(`power out: engine ${o.pwrOut ? "yes" : "no"}, datasheet ${t.pout ? "yes" : "no"}`);
    if (t.t === "fbio" && !o.fbio) issues.push("not treated as an Ethernet module");
    if (t.eth && (o.iot || []).length !== t.eth.iot && !o.iotOnly) issues.push(`IoT ports: engine ${(o.iot || []).length}, datasheet ${t.eth.iot}`);
    if (t.eth && !!o.iotOnly !== (t.eth.fb === 0)) issues.push(`IoT-only: engine ${!!o.iotOnly}, datasheet ${t.eth.fb === 0}`);
  }
  const spp = E.signalsPerPort(p);
  if (t.io && t.t === "hub" && spp !== Math.min(2, t.io.spp)) issues.push(`signals per port: engine ${spp}, datasheet ${t.io.spp}`);
  if (issues.length) bad.push(`${p.padEnd(7)} ${t.t.padEnd(6)} ${issues.join("; ")}`); else ok++;
});
console.log(ok, "parts agree;", bad.length, "differ");
bad.forEach((b) => console.log("  " + b));
