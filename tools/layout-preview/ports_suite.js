// Wiring rules from the datasheet port table (ports-table.json): what each port is for.   usage: node ports_suite.js
// Every check uses the real snap points of the library pictures. ENGINE=path to test another engine file.
const fs = require("fs"), path = require("path");
const E = require(process.env.ENGINE || path.join(__dirname, "..", "..", "diagram-engine-v2.js"));
const shapes = JSON.parse(fs.readFileSync(path.join(__dirname, "shapes.json"), "utf8"));
E.setPortTable(JSON.parse(fs.readFileSync(path.join(__dirname, "..", "..", "ports-table.json"), "utf8")).p);

let seq = 0, failed = 0;
function n(label, role, opts) {
  const s = shapes[label];
  if (!s) throw new Error("no shape " + label);
  return Object.assign({ id: "n" + seq++, label, role, w: s.w, h: s.h, points: s.points }, opts || {});
}
const dig = (label) => ({ id: "n" + seq++, label, role: "sensor", w: 60, h: 40, points: [[0.5, 0.0]] });
function check(name, ok, info) { console.log((ok ? "PASS " : "FAIL ") + name.padEnd(58) + (info || "")); if (!ok) failed++; }
const plan = (list) => E.plan(list, { sequential: true });
const pwr = (r, to) => r.cables.filter((c) => c.kind === "pwr" && (!to || c.tgt === to.id));
const has = (r, re) => r.warnings.some((w) => re.test(w));

// AL2605: its L-coded AUX socket is wired to the supply
{
  const hub = n("AL2605", "hub"), m = n("AL1422", "master"), psu = n("DN4237", "psu");
  const r = plan([n("CONTROLLOGIX", "plc"), psu, m, hub, Object.assign(n("PN2094", "sensor"), { hubId: hub.id })]);
  const c = pwr(r, hub)[0];
  check("AL2605: AUX cable from the supply", !!c && c.tgt === hub.id, c ? `AUX port at ${c.enx},${c.eny}` : "no cable");
  check("AL2605: AUX is the second socket of the picture", c && Math.abs(c.enx - hub.points[1][0]) < 0.001 && Math.abs(c.eny - hub.points[1][1]) < 0.001);
  check("AL2605: its 8 ports stay sensor ports", r.capacity.filter((x) => x.label === "AL2605")[0].total === 8);
}
// AL2305: the picture shows no AUX socket, but the part has one (A-coded): a virtual socket opposite the IO-Link socket
{
  const hub = n("AL2305", "hub"), psu = n("DN4012", "psu");
  const r = plan([n("CONTROLLOGIX", "plc"), psu, n("AL1422", "master"), hub]);
  const c = pwr(r, hub)[0];
  check("AL2305: AUX cable although the picture has no socket", !!c && c.enx > 0.5, c ? `at ${c.enx},${c.eny}` : "no cable");
  check("AL2305: 8 sensor ports", r.capacity.filter((x) => x.label === "AL2305")[0].total === 8);
}
// AL2301: no AUX socket on the datasheet: no power cable
{
  const hub = n("AL2301", "hub");
  const r = plan([n("CONTROLLOGIX", "plc"), n("DN4012", "psu"), n("AL1422", "master"), hub]);
  check("AL2301: no AUX cable (no AUX socket)", pwr(r, hub).length === 0);
}
// AL2240 input module: no AUX, no outputs
{
  const hub = n("AL2240", "hub");
  const r = plan([n("CONTROLLOGIX", "plc"), n("DN4012", "psu"), n("AL1422", "master"), hub, Object.assign(dig("DO"), { hubId: hub.id })]);
  check("AL2240 input module: a DO is refused", has(r, /AL2240 is an input module/), r.warnings.join(" | ").slice(0, 100));
}
// AL2330 output module: no inputs
{
  const hub = n("AL2330", "hub");
  const r = plan([n("CONTROLLOGIX", "plc"), n("DN4012", "psu"), n("AL1422", "master"), hub, Object.assign(n("PN2094", "sensor"), { hubId: hub.id })]);
  check("AL2330 output module: a sensor is refused", has(r, /AL2330 is an output module/), r.warnings.join(" | ").slice(0, 100));
}
// analog: AL2605 has 8 analog inputs, an IO-Link master has none
{
  const hub = n("AL2605", "hub"), m = n("AL1422", "master");
  const ai = (h) => Object.assign(dig("AI"), h ? { hubId: h.id } : {});
  const r1 = plan([n("CONTROLLOGIX", "plc"), n("DN4012", "psu"), m, hub, ai(hub), ai(hub)]);
  check("AL2605: two AI are fine", !has(r1, /analog/), r1.warnings.join(" | ").slice(0, 100));
  const many = []; for (let i = 0; i < 9; i++) many.push(ai(hub));
  const r2 = plan([n("CONTROLLOGIX", "plc"), n("DN4012", "psu"), n("AL1422", "master"), hub].concat(many));
  check("AL2605: the ninth AI does not fit on its 8 ports", has(r2, /AL1422 has no analog inputs, so 1 AI/), r2.warnings.join(" | ").slice(0, 120));
  const m3 = n("AL1422", "master");
  const r3 = plan([n("CONTROLLOGIX", "plc"), n("DN4012", "psu"), m3, Object.assign(ai(), { masterId: m3.id })]);
  check("AL1422: an AI is refused (no analog inputs)", has(r3, /AL1422 has no analog inputs/), r3.warnings.join(" | ").slice(0, 100));
}
// AL4xxx: Ethernet modules with digital ports, not IO-Link masters
{
  const m = n("AL4102", "master"), p = n("PN2094", "sensor");
  const r = plan([n("CONTROLLOGIX", "plc"), n("DN4012", "psu"), m, p]);
  const io = r.cables.filter((c) => c.src === m.id && c.tgt === p.id)[0];
  check("AL4102: a sensor gets the standard (blue) cable", io && io.kind === "sio", io ? io.kind : "no cable");
  const hub = n("AL2605", "hub");
  const r2 = plan([n("CONTROLLOGIX", "plc"), n("DN4012", "psu"), n("AL4102", "master"), hub]);
  check("AL4102: an IO-Link hub is not placed on it", has(r2, /not an IO-Link master/), r2.warnings.join(" | ").slice(0, 120));
}
{
  const m = n("AL4202", "master"), l = [n("CONTROLLOGIX", "plc"), n("DN4012", "psu"), m];
  for (let i = 0; i < 5; i++) l.push(Object.assign(n("PN2094", "sensor"), { masterId: m.id }));
  const r = plan(l);
  check("AL4202: more sensors than input ports are refused (5 sensors, 4 input ports)", has(r, /AL4202 X\d cannot carry/), r.warnings.join(" | ").slice(0, 160));
}
// AL4202 (X1 to X4 outputs, X5 to X8 inputs): the sensors take X5 to X8, a DO takes X1
{
  const m = n("AL4202", "master"), s1 = n("PN2094", "sensor", { masterId: m.id }), s2 = n("SM6020", "sensor", { masterId: m.id }), d = dig("DO");
  d.masterId = m.id;
  const r = plan([n("CONTROLLOGIX", "plc"), n("DN4012", "psu"), m, s1, s2, d]);
  const by = {}; r.nodes.forEach((x) => (by[x.id] = x));
  check("AL4202: sensors on input ports (X5 and up), DO on X1", by[s1.id].portNo >= 5 && by[s2.id].portNo >= 5 && by[d.id].portNo === 1, `sensors X${by[s1.id].portNo}, X${by[s2.id].portNo}, DO X${by[d.id].portNo}`);
}
// a hub that needs Class B goes on a Class B port of the AL1422 (X1 to X4)
{
  const hub = n("AL2303", "hub"), r = plan([n("CONTROLLOGIX", "plc"), n("DN4012", "psu"), n("AL1422", "master"), hub]);
  const h = r.nodes.filter((x) => x.id === hub.id)[0];
  check("AL2303 sits on a Class B port (X1 to X4)", h.portNo >= 1 && h.portNo <= 4, `X${h.portNo}`);
}
// class B: AL2303 needs a Class B master port (X1 to X4 of the AL14xx), the AL13xx has only class A
{
  const hub = n("AL2303", "hub");
  const r1 = plan([n("CONTROLLOGIX", "plc"), n("DN4012", "psu"), n("AL1422", "master"), hub]);
  check("AL2303 on an AL1422: a Class B port exists", !has(r1, /Class B master port/), r1.warnings.join(" | ").slice(0, 100));
  const r2 = plan([n("CONTROLLOGIX", "plc"), n("DN4012", "psu"), n("AL1340", "master"), n("AL2303", "hub")]);
  check("AL2303 on an AL1340 (class A only): warned", has(r2, /needs a Class B master port/), r2.warnings.join(" | ").slice(0, 120));
}
// pins: the AL2350 / AL2250 carry one analog input (pin 2) and one analog output (pin 4) per port
{
  const hub = n("AL2350", "hub");
  const ok = plan([n("CONTROLLOGIX", "plc"), n("DN4012", "psu"), n("AL1422", "master"), hub, Object.assign(dig("AI+AO"), { hubId: hub.id })]);
  check("AL2350: an AI and an AO share a port", !has(ok, /cannot carry/), ok.warnings.join(" | ").slice(0, 120));
  const bad = plan([n("CONTROLLOGIX", "plc"), n("DN4012", "psu"), n("AL1422", "master"), hub, Object.assign(dig("AI+AI"), { hubId: hub.id })]);
  check("AL2350: two AI on one port are refused (one AI pin)", has(bad, /AL2350 X\d cannot carry an AI \+ an AI/), bad.warnings.join(" | ").slice(0, 160));
  const t = Object.assign(dig("AO"), { hubId: hub.id }), t2 = Object.assign(dig("AO"), { hubId: hub.id });
  check("AL2350: 4 AI and 4 AO are its capacity", !has(plan([n("CONTROLLOGIX", "plc"), n("DN4012", "psu"), n("AL1422", "master"), hub, t, t2]), /AL2350/));
}
// the AL2605: pin 2 takes the analog input, pin 4 does not
{
  const hub = n("AL2605", "hub");
  const ok = plan([n("CONTROLLOGIX", "plc"), n("DN4237", "psu"), n("AL1422", "master"), hub, Object.assign(dig("AI+DI"), { hubId: hub.id })]);
  check("AL2605: AI + DI on one port is fine", !has(ok, /cannot carry/), ok.warnings.join(" | ").slice(0, 120));
  const bad = plan([n("CONTROLLOGIX", "plc"), n("DN4237", "psu"), n("AL1422", "master"), hub, Object.assign(dig("AI+AI"), { hubId: hub.id })]);
  check("AL2605: AI + AI on one port is refused", has(bad, /AL2605 X\d cannot carry an AI \+ an AI/), bad.warnings.join(" | ").slice(0, 160));
}
// AL1921 / AL1950 / AL1010 / AL1000 / AL1322: the masters added from the datasheets (survey_ports.py, add_new_masters.py)
{
  // cabinet master: RJ45 sockets and push-in terminals take no M12 plug; 8 IO-Link ports, no power out
  const m = n("AL1921", "master"), s = [1, 2, 3].map(() => n("PN2094", "sensor", { masterId: m.id }));
  const r = plan([n("CONTROLLOGIX", "plc"), n("DN4012", "psu"), m].concat(s));
  const cap = r.capacity.filter((x) => x.label === "AL1921")[0];
  const io = r.cables.filter((c) => c.src === m.id && c.kind === "io"), eth = r.cables.filter((c) => c.kind === "eth" && c.tgt === m.id)[0];
  const pw = r.cables.filter((c) => c.kind === "pwr" && c.tgt === m.id)[0];
  check("AL1921: 8 IO-Link ports, 3 sensors wired", cap && cap.total === 8 && io.length === 3, cap ? `${cap.used} of ${cap.total}, io cables ${io.length}` : "no master");
  check("AL1921: no M12 plug on the terminals", io.every((c) => c.plugStart === false) && !!pw && pw.plugEnd === false);
  check("AL1921: Ethernet cable ends at an RJ45 (no plug)", !!eth && eth.plugEnd === false);
  const two = plan([n("CONTROLLOGIX", "plc"), n("DN4012", "psu"), n("AL1921", "master"), n("AL1921", "master")]);
  check("AL1921: no power out, so two masters are fed from the supply", two.cables.filter((c) => c.kind === "pwr").length === 2);
}
{
  // AL1950: IoT only, like the AL1352: no fieldbus cable, a warning that says why
  const m = n("AL1950", "master"), r = plan([n("CONTROLLOGIX", "plc"), n("DN4012", "psu"), m, n("PN2094", "sensor", { masterId: m.id })]);
  check("AL1950: no Ethernet cable from the controller", r.cables.filter((c) => c.kind === "eth").length === 0);
  check("AL1950: says it is IoT only", has(r, /AL1950 has no fieldbus port \(IoT only\)/), r.warnings.join(" | ").slice(0, 100));
  check("AL1950: 8 IO-Link ports", r.capacity.filter((x) => x.label === "AL1950")[0].total === 8);
}
{
  // AL1010: PROFIBUS, no Ethernet
  const m = n("AL1010", "master"), r = plan([n("CONTROLLOGIX", "plc"), n("DN4237", "psu"), m, n("PN2094", "sensor", { masterId: m.id })]);
  check("AL1010: the controller is not wired to it with Ethernet", r.cables.filter((c) => c.kind === "eth").length === 0);
  check("AL1010: says it is a PROFIBUS master", has(r, /AL1010 is a PROFIBUS master: it has no Ethernet port/), r.warnings.join(" | ").slice(0, 100));
  check("AL1010: its sensor is still wired and 24 V comes from the supply", r.cables.filter((c) => c.kind === "io").length === 1 && r.cables.filter((c) => c.kind === "pwr").length === 1);
}
{
  // AL1000 family: 4 Class A + 4 Class B ports, T-coded power in and out (chained)
  const hub = n("AL2303", "hub"), r = plan([n("CONTROLLOGIX", "plc"), n("DN4237", "psu"), n("AL1000", "master"), hub]);
  const h = r.nodes.filter((x) => x.id === hub.id)[0];
  check("AL1000: a hub that needs Class B goes on X5 to X8", h.portNo >= 5 && h.portNo <= 8, `X${h.portNo}`);
  // two masters: the second takes the power of the first (T out to T in) and its Ethernet from the first (in / out), so each cable type is drawn once per master
  const two = plan([n("CONTROLLOGIX", "plc"), n("DN4237", "psu"), n("AL1000", "master"), n("AL1000", "master")]);
  const chain = two.cables.filter((c) => c.kind === "pwr" && c.src !== two.cables.filter((x) => x.kind === "pwr")[0].src);
  check("AL1000 to AL1000: Ethernet and T-coded power are chained", two.cables.filter((c) => c.kind === "eth").length === 2 && chain.length === 1 && two.cables.filter((c) => c.kind === "pwr").length === 2, `pwr ${two.cables.filter((c) => c.kind === "pwr").length}, eth ${two.cables.filter((c) => c.kind === "eth").length}`);
  const m = n("AL1000", "master"), onB = plan([n("CONTROLLOGIX", "plc"), n("DN4237", "psu"), m, Object.assign(dig("DI+DI"), { masterId: m.id, portNo: 5 })]);
  check("AL1000 X5 (Class B): DI + DI is refused (no second input)", has(onB, /AL1000 X5 \(Class B port\) cannot carry a DI \+ a DI/), onB.warnings.join(" | ").slice(0, 140));
}
{
  // AL1322: the AL13x2 housing, A-coded power in only
  const m = n("AL1322", "master"), r = plan([n("CONTROLLOGIX", "plc"), n("DN4012", "psu"), m, n("PN2094", "sensor", { masterId: m.id })]);
  check("AL1322: 8 IO-Link ports, Ethernet to the controller", r.capacity.filter((x) => x.label === "AL1322")[0].total === 8 && r.cables.filter((c) => c.kind === "eth").length === 1);
  const two = plan([n("CONTROLLOGIX", "plc"), n("DN4012", "psu"), n("AL1322", "master"), n("AL1322", "master")]);
  check("AL1322: no power out, two masters are fed from the supply", two.cables.filter((c) => c.kind === "pwr").length === 2);
}
// AC2950 / AC2951 / AC5050 / AC5051: passive power distribution modules (1 in, 4 or 8 out, all A-coded M12)
{
  const pwrOf = (r, id) => r.cables.filter((c) => c.kind === "pwr" && c.tgt === id)[0];
  // automatic: the supply feeds the module, the module feeds the devices that need 24 V (an A-coded master and the A-coded AUX socket of a hub)
  const sp = n("AC2951", "pwrsplit"), m = n("AL1340", "master"), hub = n("AL2305", "hub"), psu = n("DN4218", "psu");
  const r = plan([n("CONTROLLOGIX", "plc"), psu, sp, m, hub, Object.assign(n("PN2094", "sensor"), { hubId: hub.id })]);
  const toSp = pwrOf(r, sp.id), toM = pwrOf(r, m.id), toH = pwrOf(r, hub.id);
  check("AC2951: the supply feeds the module", !!toSp && toSp.src === psu.id);
  check("AC2951: the module feeds the master and the hub AUX socket", !!toM && toM.src === sp.id && !!toH && toH.src === sp.id, `master from ${toM && toM.src}, hub from ${toH && toH.src}`);
  check("AC2951: A-coded everywhere, no coding warning", !has(r, /-coded/), r.warnings.join(" | ").slice(0, 120));
  check("AC2951: the module is drawn with M12 plugs (it has M12 sockets)", toSp && toSp.plugEnd !== false);
}
{
  // coding: the module's outputs are A-coded, an AL14xx input is L-coded; the supply must be A-coded for the module's input
  const sp = n("AC2951", "pwrsplit"), m = n("AL1422", "master");
  const r = plan([n("CONTROLLOGIX", "plc"), n("DN4218", "psu"), sp, m]);
  check("AC2951 on an L-coded master: warned", has(r, /AC2951 has A-coded outputs, but the 24 V input of AL1422 is L-coded/), r.warnings.join(" | ").slice(0, 160));
  const r2 = plan([n("CONTROLLOGIX", "plc"), n("DN4237", "psu"), n("AC2951", "pwrsplit"), n("AL1340", "master")]);
  check("AC2951 on an L-coded supply: warned", has(r2, /DN4237 has L-coded outputs, but the power input of AC2951 is A-coded/), r2.warnings.join(" | ").slice(0, 160));
}
{
  // explicit: only the devices listed under the module are fed from it, the others come straight from the supply
  const sp = n("AC2951", "pwrsplit"), m1 = n("AL1340", "master"), m2 = n("AL1340", "master", { pwrVia: sp.id }), psu = n("DN4218", "psu");
  const r = plan([n("CONTROLLOGIX", "plc"), psu, sp, m1, m2]);
  const c1 = r.cables.filter((c) => c.kind === "pwr" && c.tgt === m1.id)[0], c2 = r.cables.filter((c) => c.kind === "pwr" && c.tgt === m2.id)[0];
  check("AC2951 listed devices: the listed master comes from the module", !!c2 && c2.src === sp.id);
  check("AC2951 listed devices: the other master comes from the supply", !!c1 && c1.src === psu.id, c1 ? c1.src : "no cable");
  // a master listed under the module is not chained from the master before it
  const sp2 = n("AC2951", "pwrsplit"), a = n("AL1402", "master"), b = n("AL1402", "master", { pwrVia: sp2.id });
  const r2 = plan([n("CONTROLLOGIX", "plc"), n("DN4218", "psu"), sp2, a, b]);
  const cb = r2.cables.filter((c) => c.kind === "pwr" && c.tgt === b.id)[0];
  check("AC2951: a listed master is not chained from the master before it", !!cb && cb.src === sp2.id, cb ? cb.src : "no cable");
}
{
  // AC2950 has four outputs: five listed devices give a warning
  const sp = n("AC2950", "pwrsplit"), l = [n("CONTROLLOGIX", "plc"), n("DN4218", "psu"), sp];
  for (let i = 0; i < 5; i++) l.push(n("AL1340", "master", { pwrVia: sp.id }));
  const r = plan(l);
  check("AC2950: five devices on four outputs are warned", has(r, /AC2950 has 4 outputs, but 5 devices are listed under it/), r.warnings.join(" | ").slice(0, 160));
  const r2 = plan([n("CONTROLLOGIX", "plc"), n("AC2950", "pwrsplit"), n("AL1340", "master")]);
  check("AC2950 with no supply: says it needs one", has(r2, /AC2950 needs a 24 V power supply/));
}
// Banner 818405 / 818182: L-coded plug in, A-coded drops, an L-coded pass-through socket (the last snap point)
{
  const outOf = (r, sp, m) => { const c = r.cables.filter((x) => x.kind === "pwr" && x.tgt === m.id)[0]; return c && c.src === sp.id ? sp.points.findIndex((p) => Math.abs(p[0] - c.ex) < 0.001 && Math.abs(p[1] - c.ey) < 0.001) : -1; };
  // an L-coded supply steps down to A-coded masters through the drops: no coding warning
  const sp = n("818182", "pwrsplit"), psu = n("DN4237", "psu"), ms = [0, 1, 2, 3].map(() => n("AL1322", "master", { pwrVia: sp.id }));
  const r = plan([n("CONTROLLOGIX", "plc"), psu, sp].concat(ms));
  const toSp = r.cables.filter((c) => c.kind === "pwr" && c.tgt === sp.id)[0];
  check("818182: the L-coded supply feeds the splitter", !!toSp && toSp.src === psu.id);
  const outs = ms.map((m) => outOf(r, sp, m));
  check("818182: four A-coded masters on the four drops", outs.every((i) => i >= 1 && i <= 4) && new Set(outs).size === 4, "snap points " + outs.join(","));
  check("818182: L in, A out, no coding warning", !has(r, /-coded/), r.warnings.join(" | ").slice(0, 160));
  // an L-coded master takes the pass-through, the A-coded ones the drops; a second L-coded master stays on the supply
  const sp2 = n("818405", "pwrsplit"), psu2 = n("DN4237", "psu"), a1 = n("AL1322", "master", { pwrVia: sp2.id }), l1 = n("AL1422", "master", { pwrVia: sp2.id }), a2 = n("AL1322", "master", { pwrVia: sp2.id });
  const r2 = plan([n("CONTROLLOGIX", "plc"), psu2, sp2, a1, l1, a2]);
  check("818405: the L-coded master is on the pass-through", outOf(r2, sp2, l1) === 3, "snap point " + outOf(r2, sp2, l1));
  check("818405: the A-coded masters are on the drops", [outOf(r2, sp2, a1), outOf(r2, sp2, a2)].sort().join() === "1,2");
  check("818405: no coding warning", !has(r2, /-coded outputs/), r2.warnings.join(" | ").slice(0, 160));
  const sp3 = n("818405", "pwrsplit"), psu3 = n("DN4237", "psu"), l2 = n("AL1422", "master", { pwrVia: sp3.id }), l3 = n("AL1422", "master", { pwrVia: sp3.id });
  const r3 = plan([n("CONTROLLOGIX", "plc"), psu3, sp3, l2, l3]);
  const fed = [l2, l3].map((m) => r3.cables.filter((c) => c.kind === "pwr" && c.tgt === m.id)[0]).map((c) => c && c.src);
  check("818405: a second L-coded master stays on the supply, warned", fed.filter((s) => s === sp3.id).length === 1 && fed.filter((s) => s === psu3.id).length === 1 &&
    has(r3, /818405 has one L-coded pass-through socket: AL1422 is powered straight from DN4237/), r3.warnings.join(" | ").slice(0, 160));
  check("818405 / 818182: classified as power splitters", E.classifyLabel("818405") === "pwrsplit" && E.classifyLabel("818182") === "pwrsplit");
  // two splitters typed side by side (no brackets): each is fed from the supply, the second never takes over the first one's input, and each takes its own
  // supply socket (the DN4237 has two: Ch1/Ch2 and Ch3/Ch4)
  const y = n("E12787", "pwrsplit"), b = n("818405", "pwrsplit"), psu4 = n("DN4237", "psu");
  const r4 = plan([n("CONTROLLOGIX", "plc"), psu4, y, b, n("AL1422", "master"), n("AL1422", "master"), n("AL1322", "master")]);
  const toY = r4.cables.filter((c) => c.kind === "pwr" && c.tgt === y.id)[0], toB = r4.cables.filter((c) => c.kind === "pwr" && c.tgt === b.id)[0];
  check("E12787 + 818405 unbracketed: both fed from the supply", !!toY && toY.src === psu4.id && !!toB && toB.src === psu4.id, `E12787 from ${toY && toY.src}, 818405 from ${toB && toB.src}`);
  check("E12787 + 818405 unbracketed: on different supply sockets", toY && toB && (toY.ex !== toB.ex || toY.ey !== toB.ey), toY && toB ? `${toY.ex},${toY.ey} / ${toB.ex},${toB.ey}` : "");
}
// the outputs of a distributor are handed out by where the devices sit: an output leaves on the side its device is on, so a cable never turns back round the module
{
  const sp = n("AC2951", "pwrsplit"), l = [n("CONTROLLOGIX", "plc"), n("DN4218", "psu"), sp];
  for (let i = 0; i < 3; i++) l.push(n("AL1322", "master"));
  const r = plan(l), by = {}; r.nodes.forEach((x) => (by[x.id] = x));
  const mine = r.cables.filter((c) => c.kind === "pwr" && c.src === sp.id), me = by[sp.id], mid = me.x + me.w / 2;
  const wrong = mine.filter((c) => { const t = by[c.tgt], tx = t.x + t.w * c.enx; return c.srcDir === (tx >= mid ? "west" : "east"); });
  check("AC2951: every output leaves on the side its device is on", mine.length === 3 && wrong.length === 0, `${mine.length} cables, ${wrong.length} leave the wrong way`);
}
// EBF017 / EBC171: L-coded field power distributors (1 in, 7 out)
{
  const sp = n("EBF017", "pwrsplit"), m = n("AL1422", "master"), hub = n("AL2605", "hub"), psu = n("DN4237", "psu");
  const r = plan([n("CONTROLLOGIX", "plc"), psu, sp, m, hub, Object.assign(n("PN2094", "sensor"), { hubId: hub.id })]);
  const to = (id) => r.cables.filter((c) => c.kind === "pwr" && c.tgt === id)[0];
  check("EBF017: the L-coded supply feeds it, it feeds the master and the hub AUX", !!to(sp.id) && to(sp.id).src === psu.id && !!to(m.id) && to(m.id).src === sp.id && !!to(hub.id) && to(hub.id).src === sp.id);
  check("EBF017: L-coded everywhere, no coding warning", !has(r, /-coded/), r.warnings.join(" | ").slice(0, 120));
  const r2 = plan([n("CONTROLLOGIX", "plc"), n("DN4237", "psu"), n("EBF017", "pwrsplit"), n("AL1322", "master")]);
  check("EBF017 on an A-coded master: warned", has(r2, /EBF017 has L-coded outputs, but the 24 V input of AL1322 is A-coded/), r2.warnings.join(" | ").slice(0, 160));
  check("EBF017 has seven outputs", n("EBF017", "pwrsplit").points.length === 8);
}
// a Class B port has an output on pin 2 (no second input), a Class A port an input
{
  const m = n("AL1422", "master");
  const onB = plan([n("CONTROLLOGIX", "plc"), n("DN4012", "psu"), m, Object.assign(dig("DI+DI"), { masterId: m.id, portNo: 1 })]);
  check("AL1422 X1 (Class B): DI + DI is refused", has(onB, /AL1422 X1 \(Class B port\) cannot carry a DI \+ a DI/), onB.warnings.join(" | ").slice(0, 160));
  const m2 = n("AL1422", "master");
  const auto = plan([n("CONTROLLOGIX", "plc"), n("DN4012", "psu"), m2, Object.assign(dig("DI+DI"), { masterId: m2.id })]);
  const k = auto.nodes.filter((x) => x.label === "DI+DI")[0];
  check("AL1422: DI + DI without a port goes to a Class A port (X5 to X8)", k.portNo >= 5 && !has(auto, /cannot carry/), `X${k.portNo}`);
  const m3 = n("AL1422", "master");
  const dd = plan([n("CONTROLLOGIX", "plc"), n("DN4012", "psu"), m3, Object.assign(dig("DO+DO"), { masterId: m3.id, portNo: 6 })]);
  check("AL1422 X6 (Class A): DO + DO is refused", has(dd, /AL1422 X6 \(Class A port\) cannot carry a DO \+ a DO/), dd.warnings.join(" | ").slice(0, 160));
  const m4 = n("AL1422", "master");
  const dd2 = plan([n("CONTROLLOGIX", "plc"), n("DN4012", "psu"), m4, Object.assign(dig("DO+DO"), { masterId: m4.id })]);
  const k2 = dd2.nodes.filter((x) => x.label === "DO+DO")[0];
  check("AL1422: DO + DO without a port goes to a Class B port (X1 to X4)", k2.portNo >= 1 && k2.portNo <= 4 && !has(dd2, /cannot carry/), `X${k2.portNo}`);
}
// a temperature module has one signal per port
{
  const hub = n("AL2384", "hub"), a = Object.assign(n("TSM201", "sensor"), { hubId: hub.id }), b = Object.assign(n("TSM201", "sensor"), { hubId: hub.id, pairOf: a.id });
  const r = plan([n("CONTROLLOGIX", "plc"), n("DN4012", "psu"), n("AL1422", "master"), hub, a, b]);
  check("AL2384: two temperature sensors on one port are refused", has(r, /AL2384 carries 1 signal per port/), r.warnings.join(" | ").slice(0, 160));
}
// daisy chain: the power out of an AL1422 (L-coded) cannot feed an AL1324 (A-coded): the AL1324 gets its own cable from the supply
{
  const a = n("AL1422", "master"), b = n("AL1324", "master"), psu = n("DN4012", "psu");
  const r = plan([n("CONTROLLOGIX", "plc"), psu, a, b]);
  const toB = r.cables.filter((c) => c.kind === "pwr" && c.tgt === b.id)[0];
  check("AL1422 to AL1324: no chained power (L out, A in)", !!toB && toB.src === psu.id && has(r, /AL1422 has an L-coded power out, but the power in of AL1324 is A-coded/), toB ? `fed from ${toB.src === psu.id ? "the supply" : "the AL1422"}` : "no cable");
  const c = n("AL1422", "master"), d = n("AL1422", "master");
  const r2 = plan([n("CONTROLLOGIX", "plc"), n("DN4012", "psu"), c, d]);
  const chain = r2.cables.filter((x) => x.kind === "pwr" && x.src === c.id && x.tgt === d.id).length;
  check("AL1422 to AL1422: power is chained (L out, L in)", chain === 1 && !has(r2, /power out, but the power in/), `chain cables: ${chain}`);
}
// two outputs on a Y cable or a splitter: they need a port with two output pins (Class B), whatever carries them
{
  const m = n("AL1422", "master"), a = Object.assign(dig("DO"), { masterId: m.id, portNo: 1 }), b = Object.assign(dig("DO"), { masterId: m.id, pairOf: a.id });
  const r = plan([n("CONTROLLOGIX", "plc"), n("DN4012", "psu"), m, a, b]);
  check("Y cable, two DO on X1 (Class B): accepted", !has(r, /cannot carry/), r.warnings.join(" | ").slice(0, 160));
  const m2 = n("AL1422", "master"), a2 = Object.assign(dig("DO"), { masterId: m2.id, portNo: 6 }), b2 = Object.assign(dig("DO"), { masterId: m2.id, pairOf: a2.id });
  const r2 = plan([n("CONTROLLOGIX", "plc"), n("DN4012", "psu"), m2, a2, b2]);
  check("Y cable, two DO on X6 (Class A): refused", has(r2, /AL1422 X6 \(Class A port\) cannot carry a DO \+ a DO/), r2.warnings.join(" | ").slice(0, 160));
  const m3 = n("AL1422", "master"), sp = n("EBC113", "sensor", { masterId: m3.id, portNo: 1 });
  const d1 = Object.assign(dig("DO"), { viaId: sp.id }), d2 = Object.assign(dig("DO"), { viaId: sp.id });
  const r3 = plan([n("CONTROLLOGIX", "plc"), n("DN4012", "psu"), m3, sp, d1, d2]);
  check("splitter, two DO on X1 (Class B): accepted", !has(r3, /cannot carry/), r3.warnings.join(" | ").slice(0, 160));
}
// the plain system still wires as before
{
  const r = plan([n("CONTROLLOGIX", "plc"), n("DN4012", "psu"), n("AL1422", "master"), n("PN2094", "sensor")]);
  check("plain system: master, power, one IO-Link cable", r.stats.pwr === 1 && r.stats.io === 1 && !r.warnings.length, `pwr=${r.stats.pwr} io=${r.stats.io} ${r.warnings.join("|")}`);
}
// AL5340 (IO-Link pushbutton module) is an IO-Link device on a master port, not a hub; a Schneider M580 is a PLC
{
  check("AL5340 / M580: classified", E.classifyLabel("AL5340") === null && E.classifyLabel("AL5141") === "hub" &&
    ["M580", "SCHNEIDER M580", "MODICON M580", "BMEP582040"].every((s) => E.classifyLabel(s) === "plc"));
  const plc = Object.assign(n("CONTROLLOGIX", "plc"), { label: "M580" }), m = n("AL1322", "master"), b = n("AL5340", "sensor", { masterId: m.id });
  const r = plan([plc, n("DN4218", "psu"), m, b]);
  const io = r.cables.filter((c) => c.tgt === b.id)[0], eth = r.cables.filter((c) => c.kind === "eth" && c.src === plc.id)[0];
  check("AL5340 on a master: IO-Link cable to its M12 plug", !!io && io.kind === "io" && io.src === m.id && Math.abs(io.eny - 0.985) < 0.001, io ? `${io.kind} from ${io.src}` : "no cable");
  check("M580: Ethernet cable to the master, no warning", !!eth && eth.tgt === m.id && !r.warnings.length, r.warnings.join(" | ").slice(0, 160));
}
// the IO-Link socket (Com) of a DN4217 / DN4218 / DN4237, opt-in (psu.iol): X1 if free, else the first free Class A port; sensors keep priority
{
  const sys = (psuOpts, extra, psuLabel) => {
    const m = n("AL1422", "master"), psu = n(psuLabel || "DN4218", "psu", psuOpts);
    const list = [n("CONTROLLOGIX", "plc"), psu, m].concat(extra(m));
    const r = plan(list), mm = r.nodes.find((x) => x.id === m.id), ports = mm.ports.io;
    const at = (x, y) => ports.findIndex((p) => Math.abs(p.x - x) < 0.001 && Math.abs(p.y - y) < 0.001) + 1;
    const toPsu = r.cables.filter((c) => c.kind === "io" && c.src === psu.id)[0];
    return { r, m, psu, port: toPsu ? at(toPsu.enx, toPsu.eny) : 0, cable: toPsu, kidPorts: r.cables.filter((c) => c.src === m.id && c.kind === "io").map((c) => at(c.ex, c.ey)) };
  };
  const three = () => [n("PN2094", "sensor"), n("SM6020", "sensor"), n("O6D100", "sensor")];
  let t = sys({}, three);
  check("supply IO-Link: off by default, no cable", t.port === 0 && t.r.capacity[0].used === 3);
  t = sys({ iol: true }, three);
  check("supply IO-Link: on, DN4218 Com socket to X1", t.port === 1 && t.cable.ex === t.psu.points[1][0] && t.kidPorts.indexOf(1) < 0 && t.r.capacity[0].used === 4, `X${t.port}, sensors on ${t.kidPorts.join(",")}`);
  t = sys({ iol: true }, (m) => [n("PN2094", "sensor", { masterId: m.id, portNo: 1 }), n("SM6020", "sensor")]);
  check("supply IO-Link: X1 typed for a sensor, the first free Class A port (AL1422 X5)", t.port === 5 && t.kidPorts.indexOf(5) < 0, `X${t.port}`);
  t = sys({ iol: true }, () => Array.from({ length: 8 }, () => n("PN2094", "sensor")));
  check("supply IO-Link: a full master keeps its sensors, the supply is not wired (note)", t.port === 0 && t.kidPorts.length === 8 && has(t.r, /DN4218: its IO-Link port is not wired, the master ports are all used/), t.r.warnings.join(" | ").slice(0, 160));
  t = sys({ iol: true }, three, "DN4237");
  check("supply IO-Link: DN4237 from its Com socket (second snap point)", t.port === 1 && Math.abs(t.cable.ex - 0.43) < 0.001, t.cable ? `${t.cable.ex}` : "no cable");
  const own = n("AL1422", "master"), psu2 = n("DN4218", "psu", { iol: true, iolMaster: own.id, iolPort: 3 });
  const r2 = plan([n("CONTROLLOGIX", "plc"), psu2, own, n("PN2094", "sensor")]), p2 = r2.nodes.find((x) => x.id === own.id).ports.io, c2 = r2.cables.filter((c) => c.src === psu2.id && c.kind === "io")[0];
  check("supply IO-Link: a port drawn by hand stays (X3)", !!c2 && p2.findIndex((p) => Math.abs(p.x - c2.enx) < 0.001 && Math.abs(p.y - c2.eny) < 0.001) === 2);
  const r3 = plan([n("CONTROLLOGIX", "plc"), Object.assign(n("DN4237", "psu", { iol: true }), { label: "DN4234", points: [[0.275, 0.98], [0.64, 0.98], [0.8, 0.98]] }), n("AL1422", "master")]);
  check("supply IO-Link: DN4234 has none, said so", has(r3, /DN4234 has no IO-Link port/), r3.warnings.join(" | ").slice(0, 160));
}
// a supply wider than the room left of a master with nothing on its left (DN4217 + AL1590, Auto-Wire): the master moves right, the 24 V cable rises between them
{
  const psu = Object.assign(n("DN4217", "psu"), { x: 40, y: 200 }), m = Object.assign(n("AL1590", "master"), { x: 180, y: 40 });
  const r = E.plan([psu, m], { sequential: false }), pn = r.nodes.find((x) => x.id === psu.id), mn = r.nodes.find((x) => x.id === m.id);
  const pl = E.routes(r)[0], minX = Math.min(...pl.map((p) => p.x));
  check("DN4217 + AL1590: a gap between supply and master, no loop round the supply", mn.x - (pn.x + pn.w) >= 60 && minX >= pn.x + pn.w * 0.5 && r.score.loops === 0, `gap ${mn.x - pn.x - pn.w}, route min x ${minX}, loops ${r.score.loops}`);
}
// Pin-level splitter & Y-cable rules (splitters-table.json + evalSplitter + directional Socket A/B port placement)
{
  const ST = JSON.parse(fs.readFileSync(path.join(__dirname, "..", "..", "splitters-table.json"), "utf8")).p;
  E.setSplitterTable(ST);
  const meta = {
    isM8: (pn) => pn === "IE5456",
    isDualOut: (pn) => pn === "O5D100" || pn === "OMH551",
    isNcOnly: (pn) => pn === "IFM215",
    requireSocket: true
  };
  check("splitters-table loaded (161 SKUs)", Object.keys(ST).length >= 160 && E.splitterPinSpec("EBC113").top === "dual", `${Object.keys(ST).length} SKUs`);
  // 1. Standard dual (EBC113 / EVC431) on AL2301 hub with 2x IF6123 -> clean
  let ev = E.evalSplitter("EBC113", "AL2301", 0, ["IF6123", "IF6123"], meta);
  check("EBC113 on AL2301 (2x IF6123): clean", ev.ok && !ev.fatal && ev.warnings.length === 0, ev.warnings.join(" | "));
  // 2. Bridged 2+4 (EBF007 / EBC114): safe for single configurable IF6123, fatal short for 4-wire complementary O5D100 / dual-out OMH551
  ev = E.evalSplitter("EBF007", "AL2301", 0, ["IF6123", "IF6123"], meta);
  check("EBF007 (bridged 2+4) with configurable IF6123: clean", ev.ok && !ev.fatal, ev.warnings.join(" | "));
  ev = E.evalSplitter("EBC114", "AL2301", 0, ["O5D100", "IF6123"], meta);
  check("EBC114 (bridged 2+4) with complementary O5D100: fatal short warning", ev.fatal && /bridges pins 2 and 4.*O5D100/.test(ev.warnings[0] || ""), ev.warnings.join(" | "));
  // 3. NC-only pin-2 splitter (EBC117): refuses pin-4 NO sensors, accepts NC-only IFM215
  ev = E.evalSplitter("EBC117", "AL2301", 0, ["IF6123", "IF6123"], meta);
  check("EBC117 (NC pin 2 only) with IF6123: fatal", ev.fatal && /wires only pin 2/.test(ev.warnings[0] || ""), ev.warnings.join(" | "));
  ev = E.evalSplitter("EBC117", "AL2301", 0, ["IFM215", "IFM215"], meta);
  check("EBC117 (NC pin 2 only) with 2x IFM215: clean", ev.ok && !ev.fatal, ev.warnings.join(" | "));
  // 4. PNP LED Y-cable (EVC682): clean on AL2301 hub (Scenario #7), warns on IO-Link master when Leg A is IO-Link
  ev = E.evalSplitter("EVC682", "AL2301", 0, ["IF6123", "IF6123"], meta);
  check("EVC682 (PNP LED) on AL2301 hub: clean", ev.ok && !ev.fatal, ev.warnings.join(" | "));
  ev = E.evalSplitter("EVC682", "AL1422", 4, ["PN2094", "DI"], meta);
  check("EVC682 (PNP LED) on AL1422 with IO-Link PN2094: warns", !ev.ok && /PNP indicator LEDs/.test(ev.warnings.join(" ")), ev.warnings.join(" | "));
  // 5. Non-dual topologies rejected for 2-channel splitting (EBC162 2-wire loop, EBC116 OR, EBC118 AND, EVCA04 safety cascade)
  check("EBC162 (2-wire loop): fatal", E.evalSplitter("EBC162", "AL2301", 0, ["IF6123", "IF6123"], meta).fatal);
  check("EBC116 (logic OR parallel): fatal", E.evalSplitter("EBC116", "AL2301", 0, ["IF6123", "IF6123"], meta).fatal);
  check("EBC118 (logic AND series): fatal", E.evalSplitter("EBC118", "AL2301", 0, ["IF6123", "IF6123"], meta).fatal);
  check("EVCA04 (safety OSSD cascade): fatal", E.evalSplitter("EVCA04", "AL2301", 0, ["IF6123", "IF6123"], meta).fatal);
  // 6. M8 vs M12 socket check (EBC112 M12->2xM8)
  check("EBC112 (M8 sockets) with M12 IF6123: fatal", E.evalSplitter("EBC112", "AL2301", 0, ["IF6123", "IF6123"], meta).fatal);
  check("EBC112 (M8 sockets) with 2x M8 IE5456: clean", E.evalSplitter("EBC112", "AL2301", 0, ["IE5456", "IE5456"], meta).ok);
  // 7. IO-Link on Socket B (pin 2 has no IO-Link C/Q transceiver): warns that Leg B runs SIO-only
  ev = E.evalSplitter("EBC113", "AL1422", 4, ["PN2094", "SM6020"], meta);
  check("EBC113 on AL1422 X5 with 2x IO-Link sensors: warns Socket B is SIO-only", !ev.fatal && /Socket B routes to pin 2.*no IO-Link/.test(ev.warnings.join(" ")), ev.warnings.join(" | "));
  // 8. Directional Socket A (pin 4) vs Socket B (pin 2) port placement on AL1422 (X1-X4: pin 4 IOL/DI/DO, pin 2 DO; X5-X8: pin 4 IOL/DI/DO, pin 2 DI)
  const mA = n("AL1422", "master"), spA = n("EBC113", "sensor", { masterId: mA.id });
  const rA = plan([n("CONTROLLOGIX", "plc"), n("DN4012", "psu"), mA, spA, Object.assign(n("PN2094", "sensor"), { viaId: spA.id }), Object.assign(dig("DO"), { viaId: spA.id })]);
  const placedA = rA.nodes.find((x) => x.id === spA.id);
  check("Directional EBC113(PN2094, DO) on AL1422 -> lands on X1 (Class B: pin 4 IOL, pin 2 DO)", placedA.portNo === 1 && rA.warnings.length === 0, `X${placedA.portNo} warns=${rA.warnings.join("|")}`);
  const mB = n("AL1422", "master"), spB = n("EBC113", "sensor", { masterId: mB.id });
  const rB = plan([n("CONTROLLOGIX", "plc"), n("DN4012", "psu"), mB, spB, Object.assign(dig("DO"), { viaId: spB.id }), Object.assign(n("IF6123", "sensor"), { viaId: spB.id })]);
  const placedB = rB.nodes.find((x) => x.id === spB.id);
  check("Directional EBC113(DO, IF6123) on AL1422 -> skips X1-X4 (pin 2 is DO only), lands on X5 (pin 4 DO, pin 2 DI)", placedB.portNo === 5 && rB.warnings.length === 0, `X${placedB.portNo} warns=${rB.warnings.join("|")}`);
  const mC = n("AL1422", "master"), spC = n("EBC113", "sensor", { masterId: mC.id, portNo: 1 });
  const rC = plan([n("CONTROLLOGIX", "plc"), n("DN4012", "psu"), mC, spC, Object.assign(dig("DO"), { viaId: spC.id }), Object.assign(n("IF6123", "sensor"), { viaId: spC.id })]);
  check("Directional EBC113(DO, IF6123) forced onto AL1422 X1 -> warns & suggests swapping Leg A and Leg B", has(rC, /Swap Leg A and Leg B/), rC.warnings.join(" | "));
  // 9. Whole-catalog master/gateway classification & IO-Link device detection
  check("AL1000 / AL1010 / AL1020 / AL1030 / AL1060 classified as masters", ["AL1000", "AL1010", "AL1020", "AL1030", "AL1060"].every((k) => E.classifyLabel(k) === "master"));
  check("AE9001 / RUT240 / RUT955 / AIK050 classified as gateways", ["AE9001", "RUT240", "RUT955", "AIK050"].every((k) => E.classifyLabel(k) === "gateway"));
  const catNio = JSON.parse(fs.readFileSync(path.join(__dirname, "..", "..", "catalog-index.json"), "utf8")).nio || [];
  E.setNonIoLink(catNio);
  check("Process/RFID/ultrasonic/actuator/light-tower IO-Link families recognized by isIoLinkDevice",
    ["PI1704", "PM1704", "MVQ301", "UGT594", "DTI410", "DV2300", "LW2720", "RO3100", "E30444", "EIO104"].every((k) => E.isIoLinkDevice(k)));
  check("Non-IO-Link 4-20mA TA3105 excluded via nio", !E.isIoLinkDevice("TA3105"));
  E.setNonIoLink([]);
}
console.log(failed ? `\n${failed} failed` : "\nall passed");
process.exit(failed ? 1 : 0);
