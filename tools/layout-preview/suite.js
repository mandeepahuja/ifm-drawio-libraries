// Layout regression suite: node suite.js
// Every typical system must come out with no cable crossing another, none through a device and no overlapping devices.
const path = require("path");
const E = require(path.join(__dirname, "..", "..", "diagram-engine.js"));
const sc = require("./scenarios.js");

let failed = 0;
function row(name, text, ok) {
  console.log((ok ? "PASS " : "FAIL ") + name.padEnd(24) + text);
  if (!ok) failed++;
}

Object.keys(sc.S).forEach((name) => {
  const t0 = Date.now();
  const res = E.plan(sc.build(name), { sequential: true });
  const ms = Date.now() - t0, s = res.score;
  row(name, `len=${s.length} crossings=${s.crossings} through=${s.through} overlaps=${s.overlaps} junctions=${s.junctions} ${res.routing} ${ms} ms`,
    s.crossings === 0 && s.through === 0 && s.overlaps === 0 && !res.warnings.length);
});

Object.keys(sc.EDGE).forEach((name) => {
  try {
    const res = E.plan(sc.buildEdge(name), { sequential: true });
    const bad = res.nodes.filter((x) => !isFinite(x.x) || !isFinite(x.y) || x.x < 0 || x.y < 0);
    row("edge: " + name, `cables=${res.cables.length} warnings=${res.warnings.length}`, bad.length === 0 && res.score.overlaps === 0);
  } catch (e) {
    row("edge: " + name, "THROWS " + e.message, false);
  }
});

// Auto-Wire mode (devices already on the canvas) must behave the same
const aw = E.plan(sc.build("basic"), { sequential: false });
row("autowire basic", `crossings=${aw.score.crossings} through=${aw.score.through}`, aw.score.crossings === 0 && aw.score.through === 0);

console.log(failed ? `\n${failed} FAILED` : "\nall passed");
process.exit(failed ? 1 : 0);
