// Purpose: measure "Wire in place" (plan with opts.keep): devices stay where they are drawn, only ports are chosen and cables routed.
//   For every system (the named scenarios, the real Quick Build systems and random fuzz systems) the normal layout is planned first, then re-wired in place:
//     same    - the engine's own layout as it is (wire in place should be about as clean as the layout's own wiring)
//     swap    - two sensors of the drawing trade places (an engineer rearranging): the ports must follow, without crossings
//     jitter  - every sensor moved by up to 50 px (hand adjustments)
//     mirror  - the whole drawing mirrored left to right (every port now faces the other way)
//   Reports per check the systems with crossings, cables through a device, loops and unrouted cables, against the normal layout.
// Tested: node keep_report.js [fuzzCases] [seed]   (ENGINE=path to test another engine file; VERBOSE=1 lists every worse case)
// On: Node 20, Windows; the engine is pure JS (no DOM).
// Tests: none of its own; it is the measuring tool for the keep mode (diagram-engine-v2.js planKeep / keepAssign / keepOut).
// Source: scenarios.js, real-systems.json, shapes.json and the same random generator as fuzz.js.
// Limits: the jitter, swap and mirror drawings can overlap devices (the check skips those); the score is the engine's own, not a look at the real canvas.
const fs = require("fs");
const path = require("path");
const E = require(process.env.ENGINE || path.join(__dirname, "..", "..", "diagram-engine-v2.js"));
if (E.setPortTable) E.setPortTable(JSON.parse(fs.readFileSync(path.join(__dirname, "..", "..", "ports-table.json"), "utf8")).p);
// sensors without IO-Link (the page loads the same list from catalog-index.json): wire in place puts them on a hub they are drawn next to
if (E.setNonIoLink) E.setNonIoLink(JSON.parse(fs.readFileSync(path.join(__dirname, "..", "..", "catalog-index.json"), "utf8")).nio);
const SC = require("./scenarios.js");
const shapes = JSON.parse(fs.readFileSync(path.join(__dirname, "shapes.json"), "utf8"));
const real = JSON.parse(fs.readFileSync(path.join(__dirname, "real-systems.json"), "utf8"));
const total = parseInt(process.argv[2] || "60", 10);
let seed = parseInt(process.argv[3] || "777", 10);
const rnd = () => { seed = (seed * 1664525 + 1013904223) % 4294967296; return seed / 4294967296; };
const pick = (a) => a[Math.floor(rnd() * a.length)];
let q = 0;
const mk = (l, r, o) => { const s = shapes[(o && o.shape) || l]; return Object.assign({ id: "n" + q++, label: l, role: r, w: s.w, h: s.h, points: s.points }, o && o.hubId ? { hubId: o.hubId } : {}); };
const SENS = ["PN2094", "SM6020", "O6D100", "TW7000", "VVB306", "R1D102"];
function gen() {
  q = 0;
  const nodes = [];
  const ctl = pick(["plc", "plc", "plc", "ae", "cr", "none"]);
  if (ctl === "plc") nodes.push(mk("CONTROLLOGIX", "plc")); else if (ctl === "ae") nodes.push(mk("AE2400", "plc")); else if (ctl === "cr") nodes.push(mk("CR1203", "cr", { shape: "AE2400" }));
  if (rnd() < 0.35) nodes.push(mk("AL3050", "switch"));
  if (rnd() < 0.9) nodes.push(mk(pick(["DN4012", "DN4012", "DN4218", "DN4237"]), "psu"));
  const nm = 1 + Math.floor(rnd() * 3);
  for (let i = 0; i < nm; i++) nodes.push(mk(pick(["AL1422", "AL1590", "AL1340", "AL1402", "AL1422"]), "master"));
  const nh = Math.floor(rnd() * 3);
  for (let i = 0; i < nh; i++) {
    const h = mk(pick(["AL2301", "AL2384", "AL2605", "AL2305", "AL2330"]), "hub");
    nodes.push(h);
    const k = 1 + Math.floor(rnd() * 4);
    for (let j = 0; j < k; j++) nodes.push(mk(pick(["IF6123", "TSM201"]), "sensor", { hubId: h.id }));
  }
  const ns = 3 + Math.floor(rnd() * 14);
  for (let i = 0; i < ns; i++) nodes.push(mk(pick(SENS), "sensor"));
  return nodes;
}

const systems = [];
Object.keys(SC.S).forEach((k) => systems.push({ name: k, nodes: SC.build(k) }));
Object.keys(real).forEach((k) => systems.push({ name: "real:" + k, nodes: JSON.parse(JSON.stringify(real[k])) }));
for (let i = 0; i < total; i++) systems.push({ name: "fuzz#" + i, nodes: gen() });

function overlaps(nodes) {
  for (let i = 0; i < nodes.length; i++) for (let j = i + 1; j < nodes.length; j++) {
    const p = nodes[i], o = nodes[j];
    if (p.x - 6 < o.x + o.w && o.x - 6 < p.x + p.w && p.y - 6 < o.y + o.h && o.y - 6 < p.y + p.h) return true;
  }
  return false;
}
// the relations typed in Quick Build (hub, master, port) reach Auto-Wire as tags on the drawing: remembered relations (softRel)
const placed = (nodes, res) => { const by = {}; res.nodes.forEach((n) => { by[n.id] = n; }); return nodes.map((n) => Object.assign({}, n, { x: by[n.id].x, y: by[n.id].y, softRel: !!(n.hubId || n.masterId) })); };
const checks = {
  same: (d) => d,
  swap: (d) => {
    const s = d.filter((n) => n.role === "sensor" && !n.viaId);
    if (s.length < 2) return null;
    const a = s[Math.floor(rnd() * s.length)], b = s[Math.floor(rnd() * s.length)];
    if (a === b) return null;
    const out = d.map((n) => Object.assign({}, n));
    const A = out.find((n) => n.id === a.id), B = out.find((n) => n.id === b.id);
    const ax = A.x + A.w / 2, ay = A.y, bx = B.x + B.w / 2, by = B.y;
    A.x = Math.round(bx - A.w / 2); A.y = by; B.x = Math.round(ax - B.w / 2); B.y = ay;
    out._note = `${A.id}:${A.label}${A.hubId ? "(hub)" : ""} <-> ${B.id}:${B.label}${B.hubId ? "(hub)" : ""}`;
    return out;
  },
  jitter: (d) => d.map((n) => n.role === "sensor" ? Object.assign({}, n, { x: Math.round(n.x + (rnd() - 0.5) * 100), y: Math.round(n.y + (rnd() - 0.5) * 100) }) : n),
  mirror: (d) => { let mx = 0; d.forEach((n) => { mx = Math.max(mx, n.x + n.w); }); return d.map((n) => Object.assign({}, n, { x: Math.round(mx + 40 - n.x - n.w) })); }
};
const verbose = !!process.env.VERBOSE;
const T = {};
Object.keys(checks).forEach((k) => { T[k] = { n: 0, skip: 0, cr: 0, thr: 0, loops: 0, unr: 0, worse: 0, ms: 0, base: { cr: 0, thr: 0, loops: 0 }, sum: { cr: 0, thr: 0, loops: 0, unr: 0 }, bsum: { cr: 0, thr: 0, loops: 0 } }; });
systems.forEach((sys) => {
  let res;
  try { res = E.plan(JSON.parse(JSON.stringify(sys.nodes)), { sequential: true }); } catch (e) { console.log(sys.name + " layout THROWS " + e.message); return; }
  // a layout with devices left over (no free port) parks them in a row at the far right: not a drawing anyone would wire in place
  if (res.stats.unplaced) { Object.keys(T).forEach((k) => { T[k].skip++; }); return; }
  const drawn = placed(sys.nodes, res);
  Object.keys(checks).forEach((k) => {
    const t = T[k], input = checks[k](drawn);
    if (!input || (k !== "same" && overlaps(input))) { t.skip++; return; }
    const t0 = Date.now();
    let kr;
    try { kr = E.plan(JSON.parse(JSON.stringify(input)), { keep: true }); } catch (e) { console.log(sys.name + " " + k + " THROWS " + e.stack); return; }
    t.ms = Math.max(t.ms, Date.now() - t0);
    const moved = kr.nodes.some((n) => { const o = input.find((x) => x.id === n.id); return Math.abs(o.x - n.x) > 0.5 || Math.abs(o.y - n.y) > 0.5; });
    if (moved) console.log(sys.name + " " + k + ": A DEVICE MOVED");
    const s = kr.score, b = res.score;
    t.n++;
    t.sum.cr += s.crossings; t.sum.thr += s.through; t.sum.loops += s.loops; t.sum.unr += kr.unrouted;
    t.bsum.cr += b.crossings; t.bsum.thr += b.through; t.bsum.loops += b.loops;
    if (s.crossings) t.cr++;
    if (s.through) t.thr++;
    if (s.loops) t.loops++;
    if (kr.unrouted) t.unr++;
    if (b.crossings) t.base.cr++;
    if (b.through) t.base.thr++;
    if (b.loops) t.base.loops++;
    const worse = s.crossings > b.crossings || s.through > b.through || kr.unrouted;
    if (worse) t.worse++;
    if (verbose && worse) console.log(`  ${k.padEnd(6)} ${sys.name.padEnd(28)} keep cr=${s.crossings} thr=${s.through} loops=${s.loops} unrouted=${kr.unrouted} | layout cr=${b.crossings} thr=${b.through} loops=${b.loops} ${input._note || ""}`);
    // DUMP=<system>:<check> writes that drawing (render.py format) to keep_dump.json and names its unrouted cables
    if (process.env.DUMP === sys.name + ":" + k) {
      kr.cables.forEach((c) => { if (!c.wps.length) console.log("  unrouted", c.kind, c.src, "->", c.tgt, c.srcDir, c.tgtDir); });
      fs.writeFileSync(path.join(__dirname, "keep_dump.json"), JSON.stringify({ nodes: kr.nodes.map((x) => ({ id: x.id, label: x.id + ":" + x.label, role: x.role, x: x.x, y: x.y, w: x.w, h: x.h })),
        cables: kr.cables, bounds: kr.bounds, routes: E.routes(kr), score: kr.score, variant: { sources: "-", srcOrder: "-", topRow: true, split: "-", hubSide: "-" }, routing: "keep" }));
    }
  });
});
console.log(`${systems.length} systems (wire in place; layout = the engine's own layout of the same system)`);
Object.keys(T).forEach((k) => {
  const t = T[k];
  console.log(`${k.padEnd(7)} ${String(t.n).padStart(3)} drawings (${t.skip} skipped): crossings ${t.cr}, through a device ${t.thr}, loops ${t.loops}, unrouted ${t.unr}; worse than the layout ${t.worse} | layout: crossings ${t.base.cr}, through ${t.base.thr}, loops ${t.base.loops} | slowest ${t.ms} ms`);
  console.log(`        totals: keep crossings ${t.sum.cr}, through ${t.sum.thr}, loop px ${t.sum.loops}, unrouted ${t.sum.unr} | layout crossings ${t.bsum.cr}, through ${t.bsum.thr}, loop px ${t.bsum.loops}`);
});
