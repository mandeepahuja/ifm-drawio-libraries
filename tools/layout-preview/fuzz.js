// Random-system fuzz test: node fuzz.js [cases] [seed]
// Reports how many random systems come out with a crossing, a cable through a device or overlapping devices.
const fs = require("fs");
const path = require("path");
const E = require(process.env.ENGINE || path.join(__dirname, "..", "..", "diagram-engine.js"));
// the datasheet port table (AUX sockets, class B hubs ...) when the engine under test supports it
if (E.setPortTable) E.setPortTable(JSON.parse(fs.readFileSync(path.join(__dirname, "..", "..", "ports-table.json"), "utf8")).p);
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
  if (rnd() < 0.9) nodes.push(n(pick(["DN4012", "DN4012", "DN4218", "DN4237"]), "psu"));
  const nm = 1 + Math.floor(rnd() * 3);
  for (let i = 0; i < nm; i++) nodes.push(n(pick(["AL1422", "AL1590", "AL1340", "AL1402", "AL1422"]), "master"));
  const nh = Math.floor(rnd() * 3);
  for (let i = 0; i < nh; i++) {
    const h = n(pick(["AL2301", "AL2384", "AL2605", "AL2305", "AL2330"]), "hub");
    nodes.push(h);
    const k = 1 + Math.floor(rnd() * 4);
    for (let j = 0; j < k; j++) nodes.push(n(pick(["IF6123", "TSM201"]), "sensor", { hubId: h.id }));
  }
  const ns = 3 + Math.floor(rnd() * 14);
  for (let i = 0; i < ns; i++) nodes.push(n(pick(SENS), "sensor"));
  return nodes;
}

// label collisions are counted the same way for every engine, with the label on its default side (the v2 engine also picks a side)
const V2 = require(path.join(__dirname, "..", "..", "diagram-engine-v2.js"));
const defaultSide = (x) => (x.role === "master" || x.role === "plc" || x.role === "cr" ? "top" : x.role === "hub" || x.role === "psu" || x.role === "switch" ? "bottom" : x.ports && x.ports.entry && x.ports.entry.y > 0.5 ? "top" : "bottom");
let bad = 0, tmax = 0, gridWins = 0, sum = 0, sLen = 0, sArea = 0, sFit = 0, sLab = 0, sHop = 0, sLoop = 0;
const fails = [];
for (let i = 0; i < total; i++) {
  const nodes = gen(), t0 = Date.now();
  let res;
  try { res = E.plan(nodes, { sequential: true }); } catch (e) { bad++; fails.push("#" + i + " THROWS " + e.message); continue; }
  const ms = Date.now() - t0;
  if (process.env.CASE && i === +process.env.CASE) {
    // CASE=n: the candidates the planner compared for case n (the grid-routed ones, cheapest first)
    const d = E.plan(nodes, { sequential: true, debug: true });
    d._all.filter((c) => c.routing === "grid").sort((a, b) => a.score.cost - b.score.cost).slice(0, 10).forEach((c) => {
      const s = c.score;
      console.log(`  cost=${Math.round(s.cost)} ord=${c.variant.srcOrder}/${c.variant.sources} order=${s.order} cross=${s.crossings} junc=${s.junctions} loops=${s.loops} detour=${s.detour} fit=${s.fit} len=${s.length}`);
    });
    console.log("  winner", d.variant.srcOrder, d.variant.sources, JSON.stringify(d.score));
  }
  sum += ms; tmax = Math.max(tmax, ms);
  if (res.routing === "grid") gridWins++;
  const s = res.score;
  sLen += s.length; sArea += s.area; sFit += s.fit; sHop += s.crossings; sLoop += s.loops || 0;
  { const segs = V2.routeSegs(res); res.nodes.forEach((x) => { sLab += V2.labelHits(x, x.labelSide || defaultSide(x), segs, res.nodes); }); }
  // a crossing is drawn as a hop; a failure is a cable through a device, overlapping devices, or (engines that measure it) many crossings
  if (s.crossings > 6 || s.through > 0 || s.overlaps > 0) {
    bad++;
    fails.push(`#${i} crossings=${s.crossings} through=${s.through} overlaps=${s.overlaps} devices=${nodes.length} masters=${nodes.filter((x) => x.role === "master").length} hubs=${nodes.filter((x) => x.role === "hub").length} switch=${nodes.some((x) => x.role === "switch")}`);
  }
}
console.log(`mean: hops=${(sHop / total).toFixed(2)} loops=${Math.round(sLoop / total)} length=${Math.round(sLen / total)} area=${Math.round(sArea / total)} fit=${(sFit / total).toFixed(3)} label-hits=${(sLab / total).toFixed(2)}`);
console.log(`cases=${total} clean=${total - bad} (${Math.round(100 * (total - bad) / total)}%) grid-routed=${gridWins} avg=${Math.round(sum / total)} ms max=${tmax} ms`);
fails.slice(0, 15).forEach((f) => console.log("  " + f));
