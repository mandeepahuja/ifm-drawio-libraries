// Incremental building: every partial system a sales engineer passes through while typing must wire what it can and say what is missing.
// usage: node incremental.js        ENGINE=path to test another engine file
const fs = require("fs"), path = require("path");
const E = require(process.env.ENGINE || path.join(__dirname, "..", "..", "diagram-engine-v2.js"));
const pts = Object.assign(JSON.parse(fs.readFileSync(path.join(__dirname, "shapes.json"), "utf8")), JSON.parse(fs.readFileSync(path.join(__dirname, "points.json"), "utf8")));
E.setPortTable(JSON.parse(fs.readFileSync(path.join(__dirname, "..", "..", "ports-table.json"), "utf8")).p);
let q = 0, failed = 0;
const node = (l, r, o) => { const s = pts[l]; if (!s) throw new Error("no shape " + l); return Object.assign({ id: "n" + q++, label: l, role: r, w: s.w, h: s.h, points: s.points }, o || {}); };
const dig = (l, o) => Object.assign({ id: "n" + q++, label: l, role: "sensor", w: 60, h: 40, points: [[0.5, 0]] }, o || {});
const kinds = (r) => { const c = {}; r.cables.forEach((x) => (c[x.kind] = (c[x.kind] || 0) + 1)); return c; };
function check(name, ok, info) { console.log((ok ? "PASS " : "FAIL ") + name.padEnd(64) + (info || "")); if (!ok) failed++; }
function run(list) { q = 0; return E.plan(list(), { sequential: true }); }
const clean = (r) => !r.score.crossings && !r.score.through && !r.score.overlaps;
const has = (r, re) => r.warnings.some((w) => re.test(w));

// 1. a hub with its sensors, nothing else
{
  const r = run(() => { const h = node("AL2384", "hub"); return [h].concat([1, 2, 3, 4].map(() => node("TSM201", "sensor", { hubId: h.id }))); });
  check("hub + 4 sensors, no master: 4 blue cables", kinds(r).sio === 4, JSON.stringify(kinds(r)));
  check("hub + 4 sensors, no master: clean drawing", clean(r), JSON.stringify(r.score));
  check("hub + 4 sensors, no master: no misleading 'no free port' message", !has(r, /no free IO-Link port/), r.warnings.join(" | ").slice(0, 150));
  check("hub + 4 sensors, no master: says the master is missing", has(r, /AL2384.*IO-Link master/i), r.warnings.join(" | ").slice(0, 150));
}
// 2. a hub with sensors and a power supply: the AUX socket is wired
{
  const r = run(() => { const h = node("AL2605", "hub"); return [node("DN4237", "psu"), h, node("PN2094", "sensor", { hubId: h.id })]; });
  check("AL2605 + sensor + supply, no master: AUX cable drawn", (kinds(r).pwr || 0) === 1 && kinds(r).sio === 1, JSON.stringify(kinds(r)));
}
// 3. two hubs, no master
{
  const r = run(() => { const a = node("AL2384", "hub"), b = node("AL2301", "hub"); return [a, node("TSM201", "sensor", { hubId: a.id }), node("TSM201", "sensor", { hubId: a.id }), b, node("IF6123", "sensor", { hubId: b.id })]; });
  check("two hubs with sensors, no master: 3 blue cables, clean", kinds(r).sio === 3 && clean(r), JSON.stringify(kinds(r)) + " " + JSON.stringify(r.score));
}
// 4. the master arrives: the hub goes on it
{
  const r = run(() => { const h = node("AL2384", "hub"); return [node("AL1602", "master"), h, node("TSM201", "sensor", { hubId: h.id })]; });
  check("hub + sensor + master: IO-Link cable to the hub", (kinds(r).io || 0) === 1 && kinds(r).sio === 1, JSON.stringify(kinds(r)));
}
// 5. smaller steps
{
  const a = run(() => [node("AL1422", "master")]);
  check("master only: drawn, no crash", a.nodes.length === 1 && a.nodes[0].x != null);
  const b = run(() => [node("AL1422", "master"), node("PN2094", "sensor"), node("SM6020", "sensor")]);
  check("master + 2 sensors, no supply, no controller: 2 IO-Link cables", kinds(b).io === 2 && clean(b), JSON.stringify(kinds(b)));
  check("... and it says the supply is missing", has(b, /power supply/i), b.warnings.join(" | ").slice(0, 140));
  const c = run(() => [node("DN4012", "psu"), node("AL1422", "master"), node("PN2094", "sensor")]);
  check("supply + master + sensor, no controller: power and IO-Link wired", kinds(c).pwr === 1 && kinds(c).io === 1, JSON.stringify(kinds(c)));
  const d = run(() => [node("CONTROLLOGIX", "plc"), node("AL1422", "master")]);
  check("controller + master: Ethernet wired", kinds(d).eth === 1, JSON.stringify(kinds(d)));
  const e = run(() => [node("PN2094", "sensor"), node("SM6020", "sensor")]);
  check("sensors only: drawn, none overlapping", e.score.overlaps === 0 && e.nodes.every((x) => x.x != null), JSON.stringify(e.score));
  const f = run(() => [node("DN4012", "psu")]);
  check("supply only: drawn", f.nodes.length === 1);
}
// 6. an adapter with its sensor, no master
{
  const r = run(() => { const dp = node("DP2200", "sensor"); return [dp, node("PN2094", "sensor", { viaId: dp.id })]; });
  check("adapter + sensor behind it, no master: 1 blue cable, clean", kinds(r).sio === 1 && clean(r), JSON.stringify(kinds(r)) + " " + JSON.stringify(r.score));
}
// 7. a splitter with two sensors, no master
{
  const r = run(() => { const sp = node("EBC113", "sensor"); return [sp, node("IF6123", "sensor", { viaId: sp.id }), node("IF6123", "sensor", { viaId: sp.id })]; });
  check("splitter + 2 sensors, no master: 2 blue cables, clean", kinds(r).sio === 2 && clean(r), JSON.stringify(kinds(r)) + " " + JSON.stringify(r.score));
}
// 8. a hub whose master is full: the old message stays
{
  const r = run(() => { const m = node("AL1100", "master"); const l = [m]; for (let i = 0; i < 5; i++) l.push(node("AL2301", "hub")); return l; });
  check("master full, hubs left over: 'no free IO-Link port' is still said", has(r, /no free IO-Link port/), r.warnings.join(" | ").slice(0, 120));
}
// 9. an Ethernet module (AL4xxx) is not an IO-Link master: sensors wire to it directly
{
  const r = run(() => [node("AL4102", "master"), node("PN2094", "sensor"), node("SM6020", "sensor")]);
  check("AL4102 + 2 sensors, no supply: 2 blue cables", kinds(r).sio === 2, JSON.stringify(kinds(r)));
}
console.log(failed ? `\n${failed} failed` : "\nall passed");
process.exit(failed ? 1 : 0);
