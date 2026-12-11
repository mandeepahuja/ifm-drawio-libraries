const fs = require("fs");
const path = require("path");
const E = require(process.env.ENGINE);
const systems = JSON.parse(fs.readFileSync(path.join(__dirname, "real-systems.json"), "utf8"));
const nodes = systems[process.argv[2]];
const v = E.variantsFor(nodes).find((x) => x.stagger === 3 && !x.stack && x.sources === "aligned" && x.srcOrder === (process.argv[3] || "default") && x.topRow && x.split === "balanced" && x.hubSide === "right");
const r = E.planOnce(JSON.parse(JSON.stringify(nodes)), { sequential: true, v });
let best = null;
[0, 1, 2].forEach((m) => {
  const routed = E.gridRoute(r, m);
  const alt = Object.assign({}, r, { cables: r.cables.map((c, i) => (routed[i] ? Object.assign({}, c, { wps: routed[i] }) : c)) });
  alt.score = E.score(alt);
  if (!best || alt.score.cost < best.score.cost) best = alt;
});
const by = {}; best.nodes.forEach((n) => (by[n.id] = n));
const rts = E.routes(best), segs = [];
rts.forEach((pl, ci) => { for (let i = 0; i < pl.length - 1; i++) segs.push({ a: pl[i], b: pl[i + 1], ci }); });
const horiz = (s) => Math.abs(s.a.y - s.b.y) < 0.5;
for (let i = 0; i < segs.length; i++) for (let j = i + 1; j < segs.length; j++) {
  const p = segs[i], q = segs[j];
  if (p.ci === q.ci || horiz(p) === horiz(q)) continue;
  const h = horiz(p) ? p : q, vv = h === p ? q : p;
  if (vv.a.x > Math.min(h.a.x, h.b.x) + 1 && vv.a.x < Math.max(h.a.x, h.b.x) - 1 && h.a.y > Math.min(vv.a.y, vv.b.y) + 1 && h.a.y < Math.max(vv.a.y, vv.b.y) - 1) {
    const d = (c) => best.cables[c.ci].kind + " " + by[best.cables[c.ci].src].label + "->" + by[best.cables[c.ci].tgt].label;
    console.log("CROSS", d(p), "X", d(q), "at", Math.round(vv.a.x), Math.round(h.a.y));
  }
}
console.log(JSON.stringify(best.score));
