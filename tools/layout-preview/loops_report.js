// Loopiness report: how far do cables wander outside the box between their two ends?   usage: node loops_report.js [fuzzCases] [seed]
// ENGINE=path tests another engine file (default: the beta engine). This judge is independent of the engine's own score.
// A cable that runs from A to B inside (or just outside, by the stub) the box spanned by A and B is clean. Anything beyond MARGIN px on a side is a
// loop: the cable goes round a device, back over itself, or round the whole diagram. loops = the sum of those overshoots over all cables.
const fs = require("fs"), path = require("path");
const E = require(process.env.ENGINE || path.join(__dirname, "..", "..", "diagram-engine-v2.js"));
E.setPortTable(JSON.parse(fs.readFileSync(path.join(__dirname, "..", "..", "ports-table.json"), "utf8")).p);
if (E.setTune && (process.env.TUNE_PAR1 || process.env.TUNE_PAR2 || process.env.TUNE_TIGHT)) E.setTune({ par1: process.env.TUNE_PAR1 != null ? +process.env.TUNE_PAR1 : undefined, par2: process.env.TUNE_PAR2 != null ? +process.env.TUNE_PAR2 : undefined, tightCost: process.env.TUNE_TIGHT != null ? +process.env.TUNE_TIGHT : undefined });
if (E.setTune && process.env.TUNE_PWRNET) E.setTune({ pwrNet: +process.env.TUNE_PWRNET });
if (E.setTune && process.env.TUNE_AUXTOP) E.setTune({ auxTop: process.env.TUNE_AUXTOP === "1" });
if (E.setTune && process.env.TUNE_TOP) E.setTune({ forceTop: process.env.TUNE_TOP === 'true' ? true : false });
if (E.setTune && (process.env.TUNE_CROSS || process.env.TUNE_COST || process.env.TUNE_LOOP || process.env.TUNE_DETOUR || process.env.TUNE_BEND)) E.setTune({ cross: +process.env.TUNE_CROSS || undefined, crossCost: +process.env.TUNE_COST || undefined, detourCost: process.env.TUNE_DETOUR != null ? +process.env.TUNE_DETOUR : undefined, bendCost: process.env.TUNE_BEND != null ? +process.env.TUNE_BEND : undefined, loopCost: process.env.TUNE_LOOP != null ? +process.env.TUNE_LOOP : undefined });
const shapes = JSON.parse(fs.readFileSync(path.join(__dirname, "shapes.json"), "utf8"));
const MARGIN = 40;
const total = parseInt(process.argv[2] || "120", 10);
let seed = parseInt(process.argv[3] || "777", 10);
const rnd = () => { seed = (seed * 1664525 + 1013904223) % 4294967296; return seed / 4294967296; };
const pick = (a) => a[Math.floor(rnd() * a.length)];
let q = 0;
// FLIP=1 simulates a sensor drawn upside down when its connector is at the bottom (the connector then faces up, the way a top-connector sensor does)
const flipPts = (r, pts) => (process.env.FLIP === "1" && r === "sensor" && pts.length === 1 && pts[0][1] > 0.5 ? [[pts[0][0], 1 - pts[0][1]]] : pts);
const N = (l, r, o) => { let s = shapes[(o && o.shape) || l]; if (!s) throw new Error("no shape " + l); s = Object.assign({}, s, { points: flipPts(r, s.points) }); return Object.assign({ id: "n" + q++, label: l, role: r, w: s.w, h: s.h, points: s.points }, o || {}); };

// FLIP=auto: the engine decides per sensor which bottom-connector sensors to draw flipped (Engine.planAutoFlip), the way the page does.
// ORIENT=1: the small power splitters (E12788 ...) are tried in each of their four orientations.
const PLAN = (nodes) => {
  if (process.env.FLIP !== "auto" && process.env.ORIENT !== "1") return E.plan(nodes, { sequential: true });
  const el = {}, orient = {};
  nodes.forEach((n) => {
    if (process.env.FLIP === "auto" && n.role === "sensor" && n.points.length === 1 && n.points[0][1] > 0.7) el[n.id] = true;
    if (process.env.ORIENT === "1" && n.role === "pwrsplit" && n.w <= 170 && n.h <= 100 && n.points.length >= 2) orient[n.id] = true;
  });
  const r = E.planAutoFlip(nodes, el, {}, { sequential: true, flip: process.env.FLIP === "auto" ? "auto" : "0", orient });
  global.__flips = (global.__flips || 0) + Object.keys(r.flipped).length;
  return r.plan;
};
function simplify(pl) {
  const out = [];
  pl.forEach((p) => {
    const n = out.length;
    if (n && Math.abs(out[n - 1].x - p.x) < 0.5 && Math.abs(out[n - 1].y - p.y) < 0.5) return;
    if (n > 1) { const a = out[n - 2], b = out[n - 1]; if ((Math.abs(a.x - b.x) < 0.5 && Math.abs(b.x - p.x) < 0.5) || (Math.abs(a.y - b.y) < 0.5 && Math.abs(b.y - p.y) < 0.5)) { out[n - 1] = p; return; } }
    out.push(p);
  });
  return out;
}
const TIGHT = 16, TIGHTLEN = 30;
function tightPairs(polys, kinds, srcs) {
  const segs = [];
  polys.forEach((pl, ci) => { for (let i = 1; i < pl.length; i++) { const a = pl[i - 1], b = pl[i]; if (Math.abs(a.x - b.x) < 0.5 && Math.abs(a.y - b.y) < 0.5) continue; segs.push({ ci, h: Math.abs(a.y - b.y) < 0.5, c: Math.abs(a.y - b.y) < 0.5 ? a.y : a.x, lo: Math.min(Math.abs(a.y - b.y) < 0.5 ? a.x : a.y, Math.abs(a.y - b.y) < 0.5 ? b.x : b.y), hi: Math.max(Math.abs(a.y - b.y) < 0.5 ? a.x : a.y, Math.abs(a.y - b.y) < 0.5 ? b.x : b.y) }); } });
  let n = 0;
  for (let i = 0; i < segs.length; i++) for (let j = i + 1; j < segs.length; j++) {
    const p = segs[i], q = segs[j];
    if (p.ci === q.ci || p.h !== q.h) continue;
    const gap = Math.abs(p.c - q.c);
    if (gap < 0.5 || gap > TIGHT) continue;                    // the same line is a shared bus (or an overlap, counted elsewhere)
    if (kinds && !/^(eth|pwr)$/.test(kinds[p.ci]) && !/^(eth|pwr)$/.test(kinds[q.ci])) continue;   // sensor cables nest side by side by nature
    if (kinds && srcs && kinds[p.ci] === "pwr" && kinds[q.ci] === "pwr" && srcs[p.ci] === srcs[q.ci]) continue;   // two 24 V cables of one device (neighbouring sockets)
    if (Math.min(p.hi, q.hi) - Math.max(p.lo, q.lo) >= TIGHTLEN) {
      n++;
      if (kinds) { const k = [kinds[p.ci], kinds[q.ci]].sort().join("/"); global.__tk = global.__tk || {}; global.__tk[k] = (global.__tk[k] || 0) + 1; }
    }
  }
  return n;
}
const KIND = {}, WHY = {}, SENS = {};
function loopsOfWith(Eng, nodes) {
  const res = Eng.plan(nodes, { sequential: true });
  let ugly = 0, loops = 0, excess = 0, bends = 0;
  const tightN = tightPairs(Eng.routes(res).map(simplify), res.cables.map((c) => c.kind), res.cables.map((c) => c.src));
  Eng.routes(res).map(simplify).forEach((pl) => {
    const a = pl[0], b = pl[pl.length - 1], x0 = Math.min(a.x, b.x), x1 = Math.max(a.x, b.x), y0 = Math.min(a.y, b.y), y1 = Math.max(a.y, b.y);
    const ex = [x0 - Math.min(...pl.map((p) => p.x)), Math.max(...pl.map((p) => p.x)) - x1, y0 - Math.min(...pl.map((p) => p.y)), Math.max(...pl.map((p) => p.y)) - y1];
    const o = ex.reduce((s, e) => s + Math.max(0, e - MARGIN), 0);
    let l = 0; for (let i = 0; i < pl.length - 1; i++) l += Math.abs(pl[i].x - pl[i + 1].x) + Math.abs(pl[i].y - pl[i + 1].y);
    const exc = Math.max(0, l - Math.abs(a.x - b.x) - Math.abs(a.y - b.y));
    if (o > 0 || exc > 120 || pl.length - 2 > 4) ugly++;
    loops += o; excess += exc; bends += Math.max(0, pl.length - 2);
  });
  return { ugly, loops: Math.round(loops), excess: Math.round(excess), bends, tight: tightN };
}
function loopsOf(res) {
  let sum = 0, cnt = 0, worst = 0, bends = 0, len = 0, excess = 0, ugly = 0;
  E.routes(res).map(simplify).forEach((pl, ci) => {
    const a = pl[0], b = pl[pl.length - 1];
    const x0 = Math.min(a.x, b.x), x1 = Math.max(a.x, b.x), y0 = Math.min(a.y, b.y), y1 = Math.max(a.y, b.y);
    const ex = [x0 - Math.min(...pl.map((p) => p.x)), Math.max(...pl.map((p) => p.x)) - x1, y0 - Math.min(...pl.map((p) => p.y)), Math.max(...pl.map((p) => p.y)) - y1];
    const o = ex.reduce((s, e) => s + Math.max(0, e - MARGIN), 0);
    let l = 0; for (let i = 0; i < pl.length - 1; i++) l += Math.abs(pl[i].x - pl[i + 1].x) + Math.abs(pl[i].y - pl[i + 1].y);
    const k = res.cables[ci].kind; KIND[k] = KIND[k] || { n: 0, loops: 0, looping: 0 }; KIND[k].n++; KIND[k].loops += o; if (o > 0) KIND[k].looping++;
    const exc = Math.max(0, l - (Math.abs(a.x - b.x) + Math.abs(a.y - b.y)));
    if (o > 0 || exc > 120 || pl.length - 2 > 4) {
      ugly++;
      // what is it? cable kind, what it feeds, which side of that device it arrives on, which side of its source it leaves
      const c = res.cables[ci], tn = res.nodes.filter((n) => n.id === c.tgt)[0], sn = res.nodes.filter((n) => n.id === c.src)[0];
      const key = `${c.kind} -> ${tn ? tn.role : "?"} (arrives ${c.tgtDir}, from ${sn ? sn.role : "?"} leaving ${c.srcDir})`;
      WHY[key] = (WHY[key] || 0) + 1;
      if (c.tgtDir === 'south' && tn && tn.role === 'sensor') { const sk = tn.label + ' (entry y=' + (c.eny).toFixed(2) + ', h=' + Math.round(tn.h) + ')'; SENS[sk] = (SENS[sk] || 0) + 1; }
      if (process.env.CAUSE && key.indexOf(process.env.CAUSE) >= 0) global.__hit = true;
    }
    sum += o; if (o > 0) cnt++; worst = Math.max(worst, o); bends += Math.max(0, pl.length - 2); len += l; excess += Math.max(0, l - (Math.abs(a.x - b.x) + Math.abs(a.y - b.y)));
  });
  const tight = tightPairs(E.routes(res).map(simplify), res.cables.map((c) => c.kind), res.cables.map((c) => c.src));
  global.__tight = (global.__tight || 0) + tight; global.__tightSys = (global.__tightSys || 0) + (tight ? 1 : 0);
  return { ugly, loops: Math.round(sum), loopCables: cnt, worst: Math.round(worst), bends, excess: Math.round(excess), cables: res.cables.length, tight };
}

// ---- systems ------------------------------------------------------------------------------------------------------
const MODS = ["AC2951", "AC2950", "EBF017"];
function gen() {
  q = 0;
  const nodes = [];
  const ctl = pick(["plc", "plc", "plc", "cr", "none"]);
  if (ctl === "plc") nodes.push(N("CONTROLLOGIX", "plc")); else if (ctl === "cr") nodes.push(N("CR1203", "cr", { shape: "AE2400" }));
  if (rnd() < 0.3) nodes.push(N("AL3050", "switch"));
  const psu = N(pick(["DN4012", "DN4218", "DN4237"]), "psu"); if (rnd() < 0.95) nodes.push(psu);
  const mod = rnd() < 0.4 ? N(pick(MODS), "pwrsplit") : (process.env.SMALLSPLIT !== "0" && rnd() < 0.3 ? N(pick(["E12788", "E12787"]), "pwrsplit") : null); if (mod) nodes.push(mod);
  const nm = 1 + Math.floor(rnd() * 3), ms = [];
  for (let i = 0; i < nm; i++) { const m = N(pick(["AL1422", "AL1590", "AL1402", "AL1322", "AL1422"]), "master"); ms.push(m); nodes.push(m); }
  // some systems list devices under the module
  if (mod && rnd() < 0.5) ms.forEach((m) => { m.pwrVia = mod.id; });
  const nh = Math.floor(rnd() * 3);
  for (let i = 0; i < nh; i++) {
    const h = N(pick(["AL2301", "AL2605", "AL2305", "AL2330"]), "hub"); nodes.push(h);
    const k = 1 + Math.floor(rnd() * 4);
    for (let j = 0; j < k; j++) nodes.push(N(pick(["IF6123", "TSM201"]), "sensor", { hubId: h.id }));
  }
  const ns = 3 + Math.floor(rnd() * 12);
  for (let i = 0; i < ns; i++) nodes.push(N(pick(["PN2094", "SM6020", "O6D100", "TW7000", "VVB306"]), "sensor"));
  return nodes;
}
function named() {
  const list = [];
  const sys = (name, f) => { q = 0; list.push([name, f()]); };
  const sensorsOn = (m, ls) => ls.map((l) => N(l, "sensor", { masterId: m.id }));
  sys("your case 1: AC2951 -> 2 AL1322 + AL2305", () => { const sp = N("AC2951", "pwrsplit"), a = N("AL1322", "master", { pwrVia: sp.id }), b = N("AL1322", "master", { pwrVia: sp.id }), h = N("AL2305", "hub", { pwrVia: sp.id });
    return [N("CONTROLLOGIX", "plc"), N("DN4218", "psu"), sp, a, b, h].concat(sensorsOn(a, ["PN2094", "SM6020"]), sensorsOn(b, ["O6D100", "TW7000"]), [N("PN2094", "sensor", { hubId: h.id }), N("PN2094", "sensor", { hubId: h.id })]); });
  sys("your case 2: EBF017 -> 4 AL1422", () => { const sp = N("EBF017", "pwrsplit"), ms = [1, 2, 3, 4].map(() => N("AL1422", "master", { pwrVia: sp.id }));
    return [N("CONTROLLOGIX", "plc"), N("DN4237", "psu"), sp].concat(ms, sensorsOn(ms[0], ["PN2094", "SM6020"]), sensorsOn(ms[1], ["O6D100"]), sensorsOn(ms[2], ["TW7000"]), sensorsOn(ms[3], ["PN2094"])); });
  sys("AC2951 automatic, 1 master + hub", () => { const m = N("AL1322", "master"), h = N("AL2305", "hub");
    return [N("CONTROLLOGIX", "plc"), N("DN4218", "psu"), N("AC2951", "pwrsplit"), m, h].concat(sensorsOn(m, ["PN2094", "SM6020"]), [N("PN2094", "sensor", { hubId: h.id })]); });
  sys("plain: PLC, PSU, 2 masters (no module)", () => { const a = N("AL1422", "master"), b = N("AL1422", "master"); return [N("CONTROLLOGIX", "plc"), N("DN4237", "psu"), a, b].concat(sensorsOn(a, ["PN2094", "SM6020"]), sensorsOn(b, ["O6D100", "TW7000"])); });
  sys("switch + CR display + 2 masters + hub", () => { const a = N("AL1422", "master"), b = N("AL1422", "master"), h = N("AL2605", "hub");
    return [N("CONTROLLOGIX", "plc"), N("AL3050", "switch"), N("CR1203", "cr", { shape: "AE2400" }), N("DN4237", "psu"), a, b, h].concat(sensorsOn(a, ["PN2094", "SM6020"]), sensorsOn(b, ["O6D100"]), [N("PN2094", "sensor", { hubId: h.id })]); });
  return list;
}

const pad = (s, n) => String(s).padEnd(n);
// BASE=path of the engine that is live: the named systems are the ones people look at, so a change may not make any of them worse than that engine does.
// "Worse" = more ugly cables, or 20 px more loops, or 100 px more detour, or 3 more bends. An average over random systems can hide a regression in these.
let BASE = null;
if (process.env.BASE) { delete require.cache[require.resolve(process.env.BASE)]; BASE = require(process.env.BASE); BASE.setPortTable(JSON.parse(fs.readFileSync(path.join(__dirname, "..", "..", "ports-table.json"), "utf8")).p); }
let worse = 0;
console.log(pad("case", 46), pad("ugly", 5), pad("loops", 7), pad("loopCbl", 8), pad("worst", 6), pad("excess", 7), pad("bends", 6), "cross  ms");
named().forEach(([name, nodes]) => {
  const t0 = Date.now(); const res = PLAN(nodes); const m = loopsOf(res);
  if (BASE) {
    const b = (() => { const sv = KIND; const r = loopsOfWith(BASE, nodes.map((n) => Object.assign({}, n))); return r; })();
    const bad = m.ugly > b.ugly || m.loops > b.loops + 20 || m.excess > b.excess + 100 || m.bends > b.bends + 3 || m.tight > b.tight;
    if (bad) worse++;
    console.log((bad ? "WORSE " : "ok    ") + pad(name, 40) + "base ugly=" + b.ugly + " loops=" + b.loops + " detour=" + b.excess + " bends=" + b.bends + " tight=" + b.tight + "  |  new ugly=" + m.ugly + " loops=" + m.loops + " detour=" + m.excess + " bends=" + m.bends + " tight=" + m.tight);
  }
  console.log(pad(name, 46), pad(m.ugly, 5), pad(m.loops, 7), pad(m.loopCables + "/" + m.cables, 8), pad(m.worst, 6), pad(m.excess, 7), pad(m.bends, 6), res.score.crossings + "+" + res.score.junctions + "   " + (Date.now() - t0));
});
let S = { fit: 0, ugly: 0, loops: 0, loopCables: 0, worst: 0, excess: 0, bends: 0, cables: 0, cross: 0, junc: 0, ms: 0, bad: 0, withLoops: 0 };
for (let i = 0; i < total; i++) {
  const nodes = gen(), t0 = Date.now();
  let res; try { res = PLAN(nodes); } catch (e) { S.bad++; continue; }
  const m = loopsOf(res);
  if (process.env.PERSYS) console.log("sys " + i + " ugly=" + m.ugly + " loops=" + m.loops + " detour=" + m.excess);
  // DUMPIDX=13,22: dump exactly those systems (the same random systems with another engine or setting, for a before/after render)
  const want = process.env.DUMPIDX ? process.env.DUMPIDX.split(",").indexOf(String(i)) >= 0 : process.env.CAUSE ? global.__hit : m.ugly >= 3;
  global.__hit = false;
  if (process.env.DUMP && want && (global.__dumped = (global.__dumped || 0) + 1) <= 6) {
    fs.writeFileSync(path.join(process.env.DUMP, "ugly" + i + ".json"), JSON.stringify({ bounds: res.bounds, nodes: res.nodes.map((n) => ({ x: n.x, y: n.y, w: n.w, h: n.h, label: n.label, role: n.role })), cables: res.cables.map((c) => ({ kind: c.kind })), routes: E.routes(res), score: res.score, variant: res.variant, routing: res.routing }));
    console.log("dumped ugly" + i + " ugly=" + m.ugly + " loops=" + m.loops);
  }
  S.fit += res.score.fit; S.ugly += m.ugly; S.loops += m.loops; S.loopCables += m.loopCables; S.worst = Math.max(S.worst, m.worst); S.excess += m.excess; S.bends += m.bends; S.cables += m.cables;
  S.cross += res.score.crossings; S.junc += res.score.junctions; S.ms += Date.now() - t0; if (m.loops > 0) S.withLoops++;
}
console.log("\nfuzz " + total + " systems: UGLY cables/system=" + (S.ugly / total).toFixed(2) + "  loops/system=" + (S.loops / total).toFixed(0) + "  systems with a loop=" + S.withLoops + " (" + Math.round(100 * S.withLoops / total) + "%)  looping cables=" + S.loopCables + " of " + S.cables +
  "  worst=" + S.worst + "  detour px/system=" + (S.excess / total).toFixed(0) + "  bends/cable=" + (S.bends / S.cables).toFixed(2) + "  fit=" + (S.fit / total).toFixed(3) + "  hard crossings=" + S.cross + "  junctions=" + S.junc + "  avg ms=" + Math.round(S.ms / total) + (S.bad ? "  THROWN " + S.bad : ""));
console.log("tight parallel pairs (an Ethernet or 24 V cable and another, closer than " + TIGHT + " px for " + TIGHTLEN + "+ px): " + (global.__tight || 0) + " in " + (global.__tightSys || 0) + " of " + (total + 5) + " systems");
if (global.__tk) console.log("tight pairs by cable kinds: " + Object.keys(global.__tk).sort((a, b) => global.__tk[b] - global.__tk[a]).map((k) => k + " " + global.__tk[k]).join(", "));
console.log("by kind (fuzz + named): " + Object.keys(KIND).map((k) => k + " " + KIND[k].looping + "/" + KIND[k].n + " looping, " + Math.round(KIND[k].loops) + " px").join("   |   "));
const why = Object.keys(WHY).sort((a, b) => WHY[b] - WHY[a]);
console.log("\nugly cables by cause (fuzz + named), most common first:");
why.slice(0, 12).forEach((k) => console.log("  " + String(WHY[k]).padStart(4) + "  " + k));
console.log("\nugly cables into a bottom connector, by sensor:");
Object.keys(SENS).sort((a, b) => SENS[b] - SENS[a]).forEach((k) => console.log("  " + String(SENS[k]).padStart(4) + "  " + k));
if (BASE) { console.log("\nnamed systems worse than the baseline: " + worse); process.exitCode = worse ? 1 : 0; }
