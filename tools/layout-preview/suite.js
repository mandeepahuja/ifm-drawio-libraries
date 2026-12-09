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

// Rule: an IO-Link sensor is never wired to a hub, whatever its position or tag.
function ioLinkOnHub(res) {
  return res.nodes.filter((x) => x.role === "sensor" && E.isIoLinkDevice(x.label) && x.parent && x.parent.role === "hub").map((x) => x.label);
}
function placed(node, x, y) { return Object.assign({}, node, { x, y }); }
{
  // Auto-Wire: an IO-Link sensor sitting right under a hub, a standard sensor next to it, and a master with free ports
  const base = sc.build("hub2").slice(0, 3); // controller, power supply, master
  const hub = Object.assign({}, sc.S.hub2().find((x) => x.role === "hub"));
  const pn = sc.S.basic().find((x) => x.label === "PN2094");
  const std = sc.S.hub2().find((x) => x.label === "IF6123");
  const nodes = [placed(base[0], 60, 120), placed(base[1], 70, 400), placed(base[2], 600, 290), placed(hub, 250, 330), placed(pn, 270, 660), placed(std, 330, 660)];
  nodes.forEach((x, i) => { x.id = "a" + i; });
  const res = E.plan(nodes, { sequential: false });
  const kidsOfHub = res.nodes.filter((x) => x.parent && x.parent.role === "hub").map((x) => x.label);
  row("autowire hub rule", `on hub: ${kidsOfHub.join(",") || "none"}`, ioLinkOnHub(res).length === 0 && !kidsOfHub.includes("PN2094"));
}
// the same invariant on every scenario
Object.keys(sc.S).forEach((name) => {
  const bad = ioLinkOnHub(E.plan(sc.build(name), { sequential: true }));
  if (bad.length) row("hub rule: " + name, "IO-Link sensor on a hub: " + bad.join(","), false);
});

console.log(failed ? `\n${failed} FAILED` : "\nall passed");
process.exit(failed ? 1 : 0);
