// usage: node compare_suite.js  -> for the three systems of suite.js that now have a hop: loops / detour / length under the live v48 engine and the new one
const path = require("path"), fs = require("fs"), { execFileSync } = require("child_process");
const sc = require("./scenarios.js");
const old = process.env.OLD, now = process.env.NEW;
function load(p) { delete require.cache[require.resolve(p)]; const E = require(p); if (E.setPortTable) E.setPortTable(JSON.parse(fs.readFileSync(path.join(__dirname, "..", "..", "ports-table.json"), "utf8")).p); return E; }
function simplify(pl) { const out = []; pl.forEach((p) => { const n = out.length; if (n && Math.abs(out[n - 1].x - p.x) < .5 && Math.abs(out[n - 1].y - p.y) < .5) return; if (n > 1) { const a = out[n - 2], b = out[n - 1]; if ((Math.abs(a.x - b.x) < .5 && Math.abs(b.x - p.x) < .5) || (Math.abs(a.y - b.y) < .5 && Math.abs(b.y - p.y) < .5)) { out[n - 1] = p; return; } } out.push(p); }); return out; }
function judge(E, res) {
  let loops = 0, excess = 0, bends = 0;
  E.routes(res).map(simplify).forEach((pl) => { const a = pl[0], b = pl[pl.length - 1]; const x0 = Math.min(a.x, b.x), x1 = Math.max(a.x, b.x), y0 = Math.min(a.y, b.y), y1 = Math.max(a.y, b.y);
    const ex = [x0 - Math.min(...pl.map((p) => p.x)), Math.max(...pl.map((p) => p.x)) - x1, y0 - Math.min(...pl.map((p) => p.y)), Math.max(...pl.map((p) => p.y)) - y1]; loops += ex.reduce((s, e) => s + Math.max(0, e - 40), 0);
    let l = 0; for (let i = 0; i < pl.length - 1; i++) l += Math.abs(pl[i].x - pl[i + 1].x) + Math.abs(pl[i].y - pl[i + 1].y); excess += Math.max(0, l - Math.abs(a.x - b.x) - Math.abs(a.y - b.y)); bends += Math.max(0, pl.length - 2); });
  return `hops=${res.score.crossings} loops=${Math.round(loops)} detour=${Math.round(excess)} bends=${bends} length=${res.score.length} fit=${res.score.fit}`;
}
const A = load(old), B = load(now);
Object.keys(sc.S).forEach((name) => {
  const a = A.plan(sc.build(name), { sequential: true }), b = B.plan(sc.build(name), { sequential: true });
  const ja = judge(A, a), jb = judge(B, b);
  console.log(name.padEnd(10), "v48:", ja, "\n".padEnd(11) + "  new:", jb);
});
