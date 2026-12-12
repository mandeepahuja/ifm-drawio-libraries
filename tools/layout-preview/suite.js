// Layout regression suite: node suite.js
// Every typical system must come out with no cable crossing another, none through a device and no overlapping devices.
const path = require("path");
const E = require(process.env.ENGINE || path.join(__dirname, "..", "..", "diagram-engine.js"));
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

// Rules: (1) an IO-Link sensor may be put on a hub by the user (it runs as a digital or analog input) but is never put there automatically;
// (2) a sensor with no IO-Link at all (catalog-index.json "nio") never goes on an IO-Link master.
const fs = require("fs");
const NIO = JSON.parse(fs.readFileSync(path.join(__dirname, "..", "..", "catalog-index.json"), "utf8")).nio || [];
function nonIoOnMaster(res) {
  return res.nodes.filter((x) => x.role === "sensor" && E.isNonIoLink && E.isNonIoLink(x.label) && x.parent && x.parent.role === "master").map((x) => x.label);
}
function placed(node, x, y) { return Object.assign({}, node, { x, y }); }
{
  // Auto-Wire: sensors sitting right under a hub are NOT put on it; only an explicit assignment (hubId) counts
  const base = sc.build("hub2").slice(0, 3); // controller, power supply, master
  const hub = Object.assign({}, sc.S.hub2().find((x) => x.role === "hub"));
  const pn = sc.S.basic().find((x) => x.label === "PN2094");
  const std = sc.S.hub2().find((x) => x.label === "IF6123");
  const make = (extra) => {
    const list = [placed(base[0], 60, 120), placed(base[1], 70, 400), placed(base[2], 600, 290), placed(hub, 250, 330), placed(pn, 270, 660), placed(std, 330, 660)];
    list.forEach((x, i) => { x.id = "a" + i; });
    return extra ? extra(list) : list;
  };
  const kidsOf = (res) => res.nodes.filter((x) => x.parent && x.parent.role === "hub").map((x) => x.label);
  const r1 = E.plan(make(), { sequential: false });
  row("autowire: no hub by position", `on hub: ${kidsOf(r1).join(",") || "none"}`, kidsOf(r1).length === 0);
  const r2 = E.plan(make((l) => { l[5].hubId = l[3].id; return l; }), { sequential: false });
  row("autowire: explicit standard", `on hub: ${kidsOf(r2).join(",") || "none"}`, kidsOf(r2).join(",") === "IF6123");
  const r3 = E.plan(make((l) => { l[4].hubId = l[3].id; return l; }), { sequential: false });
  row("hub: IO-Link by choice", `on hub: ${kidsOf(r3).join(",") || "none"} warnings=${r3.warnings.length}`, kidsOf(r3).join(",") === "PN2094" && r3.warnings.length === 0);
  if (E.setNonIoLink) {
    E.setNonIoLink(NIO);
    const withNio = (hubbed) => (l) => { l[4] = Object.assign({}, l[4], { label: "SU7000" }); if (hubbed) l[4].hubId = l[3].id; else l[4].masterId = l[2].id; return l; };
    // a non-IO-Link sensor on a hub stays there; typed on a master it is moved to a free hub port
    const onHub = E.plan(make(withNio(true)), { sequential: false });
    row("nio: on hub stays", `on hub: ${kidsOf(onHub).join(",") || "none"}`, kidsOf(onHub).includes("SU7000") && nonIoOnMaster(onHub).length === 0);
    const onMaster = E.plan(make(withNio(false)), { sequential: false });
    row("nio: master -> hub", `on hub: ${kidsOf(onMaster).join(",") || "none"} warn=${onMaster.warnings.length}`, kidsOf(onMaster).includes("SU7000") && nonIoOnMaster(onMaster).length === 0 && onMaster.warnings.some((w) => /no IO-Link/.test(w)));
    // no hub in the system: left unplaced with a warning, never on the master
    const noHub = E.plan(make((l) => { l[4] = Object.assign({}, l[4], { label: "SU7000" }); return l.filter((x) => x.role !== "hub"); }), { sequential: false });
    row("nio: no hub -> unplaced", `unplaced=${noHub.stats.unplaced}`, nonIoOnMaster(noHub).length === 0 && noHub.stats.unplaced >= 1 && noHub.warnings.some((w) => /AL2301\(SU7000\)/.test(w)));
    // every scenario: no sensor without IO-Link on a master
    Object.keys(sc.S).forEach((name) => {
      const bad = nonIoOnMaster(E.plan(sc.build(name), { sequential: true }));
      if (bad.length) row("nio rule: " + name, "non-IO-Link sensor on a master: " + bad.join(","), false);
    });
    E.setNonIoLink([]);
  }
}

// Explicit master / port assignment (Quick Build: AL1422(PN2094, -, SM6020)): every device sits on its master, on its port
{
  const res = E.plan(sc.build("ports"), { sequential: true });
  const byId = {}; res.nodes.forEach((x) => { byId[x.id] = x; });
  const bad = [];
  res.nodes.forEach((x) => {
    if (!x.masterId) return;
    const m = byId[x.masterId];
    const port = E.portsFor(m).io[x.portNo - 1];
    const c = res.cables.find((cc) => cc.tgt === x.id && cc.src === m.id);
    if (x.parent !== m) bad.push(x.label + " not on its master");
    else if (!c || Math.abs(c.ex - port.x) > 0.001 || Math.abs(c.ey - port.y) > 0.001) bad.push(x.label + " not on port X" + x.portNo);
  });
  row("explicit ports", bad.length ? bad.join("; ") : `ok, crossings=${res.score.crossings} through=${res.score.through}`, !bad.length && res.score.crossings === 0 && res.score.through === 0 && res.score.overlaps === 0);
  const dup = sc.build("ports"); dup[5].portNo = 2; dup[7].portNo = 9;
  const r2 = E.plan(dup, { sequential: true });
  row("explicit ports: bad numbers warn", `${r2.warnings.length} warning(s)`, r2.warnings.length >= 2 && r2.stats.unplaced === 0);
}

// Digital I/O on master ports: two DO on one port need a Class B port (AL14 / AL15: X1 to X4), Class A ports take one DO, two signals per port at most
{
  const dig = (label, extra) => Object.assign({ id: "d" + Math.random().toString(36).slice(2, 7), label, role: "sensor", w: 90, h: 64, points: [[0.5, 0]] }, extra || {});
  const mk = (masterLabel, kids) => {
    const m = Object.assign({}, sc.build("basic").find((x) => x.role === "master"), { label: masterLabel });
    if (masterLabel === "AL1340") Object.assign(m, sc.build("al13").find((x) => x.role === "master"), { label: masterLabel });
    const base = sc.build("basic").filter((x) => x.role === "plc" || x.role === "psu");
    kids.forEach((k) => { k.masterId = m.id; });
    return base.concat([m], kids);
  };
  const warn = (nodes) => E.plan(nodes, { sequential: true }).warnings.join(" | ");
  const a = mk("AL1422", [dig("DO"), dig("DI+DI"), dig("DO+DO")]);
  const ra = E.plan(a, { sequential: true });
  const doPorts = ra.nodes.filter((x) => x.label === "DO+DO").map((x) => x.portNo);
  row("digital: DO+DO lands on a Class B port", `ports ${doPorts.join(",")}`, doPorts.every((p) => p >= 1 && p <= 4) && !ra.warnings.length);
  row("digital: DO on X6 of AL1422 warns", warn(mk("AL1422", [dig("DO+DO", { portNo: 6 })])).slice(0, 60), /Class B/.test(warn(mk("AL1422", [dig("DO+DO", { portNo: 6 })]))));
  row("digital: one DO on AL1340 is fine, DO+DO warns", "", warn(mk("AL1340", [dig("DO")])) === "" && /Class A/.test(warn(mk("AL1340", [dig("DO+DO")]))));
  row("digital: DI+DI on AL1340 is fine", "", warn(mk("AL1340", [dig("DI+DI")])) === "");
  row("digital: 3 signals warn", "", /two signal pins/.test(warn(mk("AL1422", [dig("DI+DI+DO")]))));
}

// Accessory in brackets after a sensor without a sensor-side connector: hangs below it, no port, cable only if it has one
{
  const nodes = sc.build("basic");
  const parent = nodes.find((x) => x.label === "PN2094");
  const acc = Object.assign({}, nodes.find((x) => x.label === "TW7000"), { id: "acc1", label: "E21XXX", viaId: parent.id });
  const acc2 = Object.assign({}, nodes.find((x) => x.label === "SM6020"), { id: "acc2", label: "E30XXX", viaId: parent.id, accCable: true });
  const withAcc = nodes.filter((x) => x.label !== "TW7000" && x.label !== "SM6020").concat([acc, acc2]);
  const r = E.plan(withAcc, { sequential: true });
  const p = r.nodes.find((x) => x.id === parent.id), a1 = r.nodes.find((x) => x.id === "acc1");
  const portsUsed = r.nodes.filter((x) => x.role === "master").reduce((s, m) => s + m.kids.length, 0);
  const accCables = r.cables.filter((c) => c.tgt === "acc1" || c.tgt === "acc2");
  row("accessory: below sensor, no port, one cable", `warnings=${r.warnings.length} cables=${accCables.length}`,
    !r.warnings.length && a1.y >= p.y + p.h && accCables.length === 1 && accCables[0].tgt === "acc2" && !r.nodes.find((x) => x.id === "acc1").parent && r.score.overlaps === 0);
}

// Hubs and IO modules: how many sensors a port carries comes from the ifm input / output data (see signalsPerPort in the engine)
{
  const shapes = require("./shapes.json");
  let q = 0;
  const mk = (label, role, extra) => Object.assign({ id: "h" + q++, label, role, w: shapes[label].w, h: shapes[label].h, points: shapes[label].points }, extra || {});
  const build = (hubLabel, makeKids) => {
    const nodes = [mk("CONTROLLOGIX", "plc"), mk("DN4012", "psu"), mk("AL1422", "master")];
    const hub = mk(hubLabel, "hub"); nodes.push(hub);
    return nodes.concat(makeKids(hub));
  };
  // an AL5121 has 16 pins, each one DI or DO: 16 sensors fit and nothing is left over
  let r = E.plan(build("AL5121", (h) => Array.from({ length: 16 }, () => mk("IF6123", "sensor", { hubId: h.id }))), { sequential: true });
  row("hub: AL5121 16 pins", `on hub=${r.nodes.filter((x) => x.parent && x.parent.role === "hub").length} warnings=${r.warnings.length} cr=${r.score.crossings}`,
    r.nodes.filter((x) => x.parent && x.parent.role === "hub").length === 16 && !r.warnings.length && r.score.crossings === 0 && r.score.through === 0 && r.score.overlaps === 0);
  // an AL2301 has 8 ports with two pins each: eight pairs share the ports, 16 sensors, 16 cables
  r = E.plan(build("AL2301", (h) => {
    const prim = Array.from({ length: 8 }, () => mk("IF6123", "sensor", { hubId: h.id }));
    return prim.concat(prim.map((p) => mk("IF6123", "sensor", { hubId: h.id, pairOf: p.id })));
  }), { sequential: true });
  row("hub: AL2301 8 pairs", `sio cables=${r.stats.sio} warnings=${r.warnings.length} cr=${r.score.crossings}`,
    r.stats.sio === 16 && !r.warnings.length && r.score.crossings === 0 && r.score.through === 0 && r.score.overlaps === 0);
  // a pin of an AL5121 carries one signal: the second sensor of a pair takes a pin of its own, with a warning
  r = E.plan(build("AL5121", (h) => {
    const prim = Array.from({ length: 2 }, () => mk("IF6123", "sensor", { hubId: h.id }));
    return prim.concat(prim.map((p) => mk("IF6123", "sensor", { hubId: h.id, pairOf: p.id })));
  }), { sequential: true });
  row("hub: AL5121 pair warns", `on hub=${r.nodes.filter((x) => x.parent && x.parent.role === "hub").length} warnings=${r.warnings.length}`,
    r.nodes.filter((x) => x.parent && x.parent.role === "hub").length === 4 && r.warnings.length === 1 && /1 signal per (pin|port)/.test(r.warnings[0]));
}

// Hubs: only real sensor sockets count as ports (not the IO-Link input, the auxiliary power socket or the AirBox pneumatic outlets)
{
  const shapes = require("./shapes.json");
  const cap = (label, role) => E.ioCapacity({ label, role: "hub", points: shapes[label].points });
  const want = { AL2301: 8, AL2330: 6, AL2331: 10, AL2341: 10, AL2350: 4, AL2401: 8, AL2411: 8, AL2507: 8, AL5228: 4, AL5121: 16, AL5020: 16, AL2384: 4 };
  const got = Object.keys(want).map((k) => `${k}=${cap(k)}`).join(" ");
  row("hub: sensor ports", got, Object.keys(want).every((k) => cap(k) === want[k]));
}

// Splitters: a signal splitter is a device on a port with its two sensors on sockets A and B; a Y cable is not a device
{
  const shapes = require("./shapes.json");
  let q = 0;
  const mk = (label, role, extra, shape) => Object.assign({ id: "s" + q++, label, role, w: shapes[shape || label].w, h: shapes[shape || label].h, points: shapes[shape || label].points }, extra || {});
  const base = () => [mk("CONTROLLOGIX", "plc"), mk("DN4012", "psu"), mk("AL1422", "master")];
  const clean = (r) => r.score.crossings === 0 && r.score.through === 0 && r.score.overlaps === 0;
  // one splitter with two sensors: three plain sensor cables (port to plug, A, B), nothing IO-Link, no warnings
  let nodes = base(); const spl = mk("EBC113", "sensor"); nodes.push(spl, mk("IF6123", "sensor", { viaId: spl.id }), mk("IF6123", "sensor", { viaId: spl.id }));
  let r = E.plan(nodes, { sequential: true });
  row("splitter: two sensors", `sio=${r.stats.sio} io=${r.stats.io} warnings=${r.warnings.length} cr=${r.score.crossings}`, r.stats.sio === 3 && r.stats.io === 0 && !r.warnings.length && clean(r));
  // a third sensor does not fit: it gets a port of its own, with a warning
  nodes = base(); const s3 = mk("EBC113", "sensor"); nodes.push(s3, mk("IF6123", "sensor", { viaId: s3.id }), mk("IF6123", "sensor", { viaId: s3.id }), mk("IF6123", "sensor", { viaId: s3.id }));
  r = E.plan(nodes, { sequential: true });
  row("splitter: third sensor", `warnings=${r.warnings.length} io=${r.stats.io}`, r.warnings.length === 1 && /only 2 sockets/.test(r.warnings[0]) && r.stats.io === 1 && clean(r));
  // an IO-Link sensor on a splitter is allowed (it runs as a plain switching signal)
  nodes = base(); const s4 = mk("EBC113", "sensor"); nodes.push(s4, mk("PN2094", "sensor", { viaId: s4.id }), mk("IF6123", "sensor", { viaId: s4.id }));
  r = E.plan(nodes, { sequential: true });
  row("splitter: IO-Link sensor", `warnings=${r.warnings.length}`, r.warnings.length === 0 && clean(r));
  // a splitter on a hub port (AL2301, two signals per port) is fine; on an AL5121 pin (one signal) it warns
  const onHub = (hubLabel) => {
    const n2 = base(); const h = mk(hubLabel, "hub"); const sp = mk("EBC113", "sensor", { hubId: h.id });
    n2.push(h, sp, mk("IF6123", "sensor", { viaId: sp.id }), mk("IF6123", "sensor", { viaId: sp.id }));
    return E.plan(n2, { sequential: true });
  };
  r = onHub("AL2301"); row("splitter: on AL2301", `warnings=${r.warnings.length} cr=${r.score.crossings}`, !r.warnings.length && clean(r));
  r = onHub("AL5121"); row("splitter: on AL5121", `warnings=${r.warnings.length}`, r.warnings.some((w) => /one signal per pin/.test(w)));
  // power splitters: the supply feeds the splitter, the splitter feeds the devices the supply would have powered directly
  const pw = (spl) => {
    const n2 = [mk("CONTROLLOGIX", "plc"), mk("DN4012", "psu"), mk("AL3050", "switch"), mk("AL1422", "master"), mk("CR1203", "cr", {}, "AE2400"), mk(spl, "pwrsplit")];
    return E.plan(n2, { sequential: true });
  };
  r = pw("E12787");
  let split = r.nodes.find((x) => x.label === "E12787");
  row("power Y splitter", `pwr cables=${r.stats.pwr} from splitter=${r.cables.filter((c) => c.src === split.id).length} warnings=${r.warnings.length} cr=${r.score.crossings}`,
    r.cables.filter((c) => c.tgt === split.id).length === 1 && r.cables.filter((c) => c.src === split.id).length === 2 && !r.warnings.length && clean(r));
  r = pw("E12789"); split = r.nodes.find((x) => x.label === "E12789");
  row("power H splitter", `from splitter=${r.cables.filter((c) => c.src === split.id).length} warnings=${r.warnings.length}`, r.cables.filter((c) => c.src === split.id).length === 3 && !r.warnings.length && clean(r));
  // a power splitter without a supply warns instead of throwing
  r = E.plan([mk("CONTROLLOGIX", "plc"), mk("AL1422", "master"), mk("E12787", "pwrsplit")], { sequential: true });
  row("power splitter, no supply", `warnings=${r.warnings.length}`, r.warnings.some((w) => /needs a 24 V power supply/.test(w)));
  // lookups
  row("splitter tables", "classify / info", E.classifyLabel("E12789") === "pwrsplit" && E.classifyLabel("EBC113") === null && E.splitterInfo("EBC113").kind === "s" && E.splitterInfo("E11566").kind === "x" && E.isYCable("EVC682") && !E.isYCable("EBC113"));
}

console.log(failed ? `\n${failed} FAILED` : "\nall passed");
process.exit(failed ? 1 : 0);
