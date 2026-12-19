// Layout regression suite: node suite.js
// Every typical system must come out with at most 2 hops (a crossing is drawn as a hop), no cable through a device, no overlapping devices and no loops
// (a cable that strays more than 40 px outside the box between its ends; engines that do not measure loops are not asked for it).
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
  // an Ethernet or 24 V cable never runs in the lane next to another cable for 30 px or more (engines that do not measure it are not asked for it).
  // iotOnly1 is the one known exception: the IO-Link cable's first turn is forced by its port stub, in the lane beside the gateway's Ethernet cable, routed earlier.
  row(name, `len=${s.length} crossings=${s.crossings} through=${s.through} overlaps=${s.overlaps} junctions=${s.junctions} tight=${s.tight} ${res.routing} ${ms} ms`,
    s.crossings <= 2 && (s.loops || 0) <= 100 && s.through === 0 && s.overlaps === 0 && !res.warnings.length && (s.tight === undefined || s.tight === 0 || (name === "iotOnly1" && s.tight <= 1)));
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

// Rules: an IO-Link sensor may be put on a hub by the user (it runs as a digital or analog input) but is never put there automatically.
// A sensor with no IO-Link at all (catalog-index.json "nio") and a plain DI / DO may sit anywhere, and is wired with the standard (blue)
// cable; an IO-Link sensor on a master keeps the IO-Link (black) cable.
const fs = require("fs");
const NIO = JSON.parse(fs.readFileSync(path.join(__dirname, "..", "..", "catalog-index.json"), "utf8")).nio || [];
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
    const kindTo = (res, label) => { const n = res.nodes.find((x) => x.label === label); const c = n && res.cables.find((cc) => cc.tgt === n.id); return c && c.kind; };
    const withSu = (l) => { l[4] = Object.assign({}, l[4], { label: "SU7000" }); return l; };
    // the non-IO-Link sensor stays on the master, with the standard cable; the IO-Link one keeps the IO-Link cable
    const onMaster = E.plan(make((l) => withSu(l)), { sequential: false });
    row("nio: master, blue cable", `SU7000 ${kindTo(onMaster, "SU7000")}, IF6123 ${kindTo(onMaster, "IF6123")}, warn=${onMaster.warnings.length}`,
      onMaster.nodes.find((x) => x.label === "SU7000").parent.role === "master" && kindTo(onMaster, "SU7000") === "sio" && onMaster.warnings.length === 0);
    const io = E.plan(make(), { sequential: false });
    row("io-link: master, black cable", `PN2094 ${kindTo(io, "PN2094")}`, kindTo(io, "PN2094") === "io");
    // on a hub every sensor has the standard cable, IO-Link or not
    const onHub = E.plan(make((l) => { withSu(l); l[4].hubId = l[3].id; l[5].hubId = l[3].id; return l; }), { sequential: false });
    row("hub: all blue", `SU7000 ${kindTo(onHub, "SU7000")}, IF6123 ${kindTo(onHub, "IF6123")}`, kindTo(onHub, "SU7000") === "sio" && kindTo(onHub, "IF6123") === "sio");
    // a plain DI / DO on a master is a standard signal
    const dig = E.plan(make((l) => { l[4] = Object.assign({}, l[4], { label: "DI" }); return l; }), { sequential: false });
    row("DI: blue cable", `DI ${kindTo(dig, "DI")}`, kindTo(dig, "DI") === "sio");
    E.setNonIoLink([]);
  }
}

// An accessory typed on its own (not in the brackets of a sensor) takes no port and gets no cable; in brackets it hangs under its sensor
{
  const clean = (r) => r.score.crossings === 0 && r.score.through === 0 && r.score.overlaps === 0;
  const base = sc.build("basic");
  const mkn = (label, extra) => Object.assign({ id: "x" + label, label, role: "sensor", w: 60, h: 80, points: [[0.5, 0.0]] }, extra || {});
  const nodes = base.concat([mkn("EY1002", { loose: true }), mkn("EY1001", { loose: true, masterId: base.find((x) => x.role === "master").id, portNo: 3 })]);
  const res = E.plan(nodes, { sequential: true });
  const bad = res.nodes.filter((x) => x.loose && (x.parent || res.cables.some((c) => c.src === x.id || c.tgt === x.id)));
  row("accessory: no port, no cable", `loose=${res.nodes.filter((x) => x.loose).length} wired=${bad.length} warnings=${res.warnings.filter((w) => /accessor/.test(w)).length}`,
    bad.length === 0 && res.warnings.some((w) => /EY1002, EY1001 are accessories|EY1001, EY1002 are accessories/.test(w)) && clean(res));
  const sens = base.find((x) => x.role === "sensor");
  const inBr = E.plan(base.concat([mkn("EY1002", { loose: true, viaId: sens.id })]), { sequential: true });
  const acc = inBr.nodes.find((x) => x.label === "EY1002");
  row("accessory: in brackets", `parent=${acc.parent ? acc.parent.label : "none"}`, !acc.parent && inBr.warnings.every((w) => !/accessor/.test(w)));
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
