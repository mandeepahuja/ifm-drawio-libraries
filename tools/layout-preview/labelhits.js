// usage: node labelhits.js <ex3|big>   lists every device whose label collides on all four sides (cable or neighbour in the way)
const fs = require("fs");
const path = require("path");
const E = require(process.env.ENGINE || path.join(__dirname, "..", "..", "diagram-engine-v2.js"));
const systems = JSON.parse(fs.readFileSync(path.join(__dirname, "real-systems.json"), "utf8"));
const plan = E.plan(JSON.parse(JSON.stringify(systems[process.argv[2]])), { sequential: true });
const segs = E.routeSegs(plan), by = Object.fromEntries(plan.nodes.map((n) => [n.id, n]));
const SIDES = ["top", "bottom", "right", "left"];
plan.nodes.forEach((n) => {
  const counts = SIDES.map((s) => E.labelHits(n, s, segs, plan.nodes));
  if (counts.some((c) => c === 0)) return;
  const box = E.labelBox(n, n.labelSide), who = [];
  segs.forEach((s) => {
    const horiz = Math.abs(s.a.y - s.b.y) < 0.5;
    const hit = horiz ? (s.a.y > box.y0 && s.a.y < box.y1 && Math.min(s.a.x, s.b.x) < box.x1 && Math.max(s.a.x, s.b.x) > box.x0)
      : (s.a.x > box.x0 && s.a.x < box.x1 && Math.min(s.a.y, s.b.y) < box.y1 && Math.max(s.a.y, s.b.y) > box.y0);
    if (hit) { const c = plan.cables[s.ci]; who.push(c.kind + " " + by[c.src].label + "->" + by[c.tgt].label); }
  });
  plan.nodes.forEach((o) => { if (o !== n && o.x < box.x1 && box.x0 < o.x + o.w && o.y < box.y1 && box.y0 < o.y + o.h) who.push("device " + o.label); });
  console.log(n.label, SIDES.map((s, i) => s + "=" + counts[i]).join(" "), "chosen=" + n.labelSide, "|", who.join("; "));
});
