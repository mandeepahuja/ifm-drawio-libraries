// Compares, for every master / hub in ports-map.json, the number of IO ports the engine derives from the snap points of the library picture
// with the number of ports on the ifm.com datasheet.   usage: node compare_ports.js
const fs = require("fs"), path = require("path");
const E = require(path.join(__dirname, "..", "..", "diagram-engine.js"));
const idx = JSON.parse(fs.readFileSync(path.join(__dirname, "..", "..", "catalog-index.json"), "utf8"));
const map = JSON.parse(fs.readFileSync(path.join(__dirname, "ports-map.json"), "utf8")).p;

// "X01...X08" -> 8, "X1...X4,IO-Link Port Class A X5...X8" -> 8, "X1.0...X1.7" -> 8, "X1" -> 1
function count(name) {
  return name.split(",").reduce((a, part) => {
    const m = part.match(/X(\d+)(?:\.(\d+))?\s*\.\.\.\s*X(\d+)(?:\.(\d+))?/);
    if (m) return a + (m[2] !== undefined ? parseInt(m[4], 10) - parseInt(m[2], 10) + 1 : parseInt(m[3], 10) - parseInt(m[1], 10) + 1);
    return /X\d/.test(part) ? a + 1 : a;
  }, 0);
}
function ioOf(secs, role) {
  let n = 0;
  secs.forEach(([sec, , subs]) => {
    if (role === "master" && /IO-Link/.test(sec) && !/Ethernet/.test(sec)) subs.forEach(([nm]) => { n += count(nm); });
    if (role === "hub" && /inputs \/ outputs|Outputs|Socket/i.test(sec)) subs.forEach(([nm]) => { n += count(nm); });
  });
  return n;
}
const rows = [];
Object.keys(map).sort().forEach((p) => {
  const role = E.classifyLabel(p);
  if (role !== "master" && role !== "hub") return;
  const hit = idx.skus[p]; if (!hit) return;
  const t = idx.t[hit[0] + "," + hit[1]]; if (!t) return;
  const points = []; for (let i = 0; i < t[1]; i++) points.push([i % 2 ? 0.75 : 0.25, 0.1 + i * 0.05]);
  const eng = E.ioCapacity({ role, label: p, points });
  rows.push({ p, role, pts: t[1], eng, ds: ioOf(map[p], role) });
});
const bad = rows.filter((r) => r.eng !== r.ds);
console.log(rows.length, "masters and hubs compared;", bad.length, "differ");
bad.forEach((r) => console.log(`${r.p.padEnd(7)} ${r.role.padEnd(6)} snap points=${String(r.pts).padStart(2)}  engine IO ports=${String(r.eng).padStart(2)}  datasheet ports=${String(r.ds).padStart(2)}`));
