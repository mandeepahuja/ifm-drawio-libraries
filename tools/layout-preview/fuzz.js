// Random-system fuzz test: node fuzz.js [cases] [seed]
// Reports how many random systems come out with a crossing, a cable through a device or overlapping devices.
const fs = require("fs");
const path = require("path");
const E = require(process.env.ENGINE || path.join(__dirname, "..", "..", "diagram-engine.js"));
const shapes = JSON.parse(fs.readFileSync(path.join(__dirname, "shapes.json"), "utf8"));
const total = parseInt(process.argv[2] || "200", 10);
let seed = parseInt(process.argv[3] || "12345", 10);
const rnd = () => { seed = (seed * 1664525 + 1013904223) % 4294967296; return seed / 4294967296; };
const pick = (a) => a[Math.floor(rnd() * a.length)];
let q = 0;
const n = (l, r, o) => { const s = shapes[(o && o.shape) || l]; return Object.assign({ id: "n" + q++, label: l, role: r, w: s.w, h: s.h, points: s.points }, o && o.hubId ? { hubId: o.hubId } : {}); };
const SENS = ["PN2094", "SM6020", "O6D100", "TW7000", "VVB306", "R1D102"];

function gen() {
  q = 0;
  const nodes = [];
  const ctl = pick(["plc", "plc", "plc", "ae", "cr", "none"]);
  if (ctl === "plc") nodes.push(n("CONTROLLOGIX", "plc")); else if (ctl === "ae") nodes.push(n("AE2400", "plc")); else if (ctl === "cr") nodes.push(n("CR1203", "cr", { shape: "AE2400" }));
  if (rnd() < 0.35) nodes.push(n("AL3050", "switch"));
  if (rnd() < 0.9) nodes.push(n(pick(["DN4012", "DN4012", "DN4218"]), "psu"));
  const nm = 1 + Math.floor(rnd() * 3);
  for (let i = 0; i < nm; i++) nodes.push(n(pick(["AL1422", "AL1590", "AL1340", "AL1402", "AL1422"]), "master"));
  const nh = Math.floor(rnd() * 3);
  for (let i = 0; i < nh; i++) {
    const h = n(pick(["AL2301", "AL2384"]), "hub");
    nodes.push(h);
    const k = 1 + Math.floor(rnd() * 4);
    for (let j = 0; j < k; j++) nodes.push(n(pick(["IF6123", "TSM201"]), "sensor", { hubId: h.id }));
  }
  const ns = 3 + Math.floor(rnd() * 14);
  for (let i = 0; i < ns; i++) nodes.push(n(pick(SENS), "sensor"));
  return nodes;
}

let bad = 0, tmax = 0, gridWins = 0, sum = 0;
const fails = [];
for (let i = 0; i < total; i++) {
  const nodes = gen(), t0 = Date.now();
  let res;
  try { res = E.plan(nodes, { sequential: true }); } catch (e) { bad++; fails.push("#" + i + " THROWS " + e.message); continue; }
  const ms = Date.now() - t0;
  sum += ms; tmax = Math.max(tmax, ms);
  if (res.routing === "grid") gridWins++;
  const s = res.score;
  if (s.crossings > 0 || s.through > 0 || s.overlaps > 0) {
    bad++;
    fails.push(`#${i} crossings=${s.crossings} through=${s.through} overlaps=${s.overlaps} devices=${nodes.length} masters=${nodes.filter((x) => x.role === "master").length} hubs=${nodes.filter((x) => x.role === "hub").length} switch=${nodes.some((x) => x.role === "switch")}`);
  }
}
console.log(`cases=${total} clean=${total - bad} (${Math.round(100 * (total - bad) / total)}%) grid-routed=${gridWins} avg=${Math.round(sum / total)} ms max=${tmax} ms`);
fails.slice(0, 15).forEach((f) => console.log("  " + f));
