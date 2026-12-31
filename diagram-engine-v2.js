/* BETA copy of diagram-engine.js for the layout rewrite. The live tool uses diagram-engine.js; change only this file while experimenting. */
/*
 * ifm diagram engine: shared layout + M12 wiring planner.
 * Used by Quick Build (from part numbers) and Auto-Wire (from an existing canvas).
 * Pure functions only (no DOM) so it can be unit-tested in Node.
 *
 * plan(nodes, opts) -> { nodes, cables, warnings, stats, capacity, bounds }
 *   node: { id, label, role, w, h, points:[[x,y],..], x, y, hubId?, isCr? }
 *   role: plc | cr | psu | switch | master | hub | sensor
 *   opts: { sequential: true when nodes have no meaningful positions (Quick Build),
 *           keep: true to leave every node where it is and only choose ports and route the cables (Wire in Place, planKeep) }
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.IfmEngine = factory();
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  var COLORS = { eth: "#5FB98E", pwr: "#FF0000", io: "#2E2E2E", sio: "#1F6FD1", rs485: "#7C3AED", rs232: "#0D9488" };
  var L = {
    leftX: 56, plcY: 120, switchY: 100, masterY: 290, topRowBottom: 255,
    rowGap: 56, kidGap: 44, sideClear: 60, sensorGap: 150, hubKidGap: 140, startNoSwitch: 110, minSlot: 76
  };

  // ------------------------------------------------------------------
  // Classification from a part-number label
  // ------------------------------------------------------------------
  function classifyLabel(label) {
    var s = splitDevLabel(label).pn.toUpperCase().replace(/\s+/g, " ").trim();
    if (!s) return null;
    var whole = classifyOne(s);
    if (whole) return whole;
    var toks = s.split(/[^A-Z0-9!-]+/);
    for (var i = 0; i < toks.length; i++) {
      if (toks[i].length < 4) continue;
      var r = classifyOne(toks[i]);
      if (r) return r;
    }
    return null;
  }

  // Families that are IO-Link devices. They need a master port, never a hub port (a hub is one IO-Link device
  // whose ports take standard switching sensors). Heuristic by family prefix.
  // sensors that are not IO-Link devices (their ifm.com page never mentions IO-Link): catalog-index.json "nio", set by the page.
  // They can go anywhere (a master port also takes a plain digital input) but are wired with the standard (blue) cable, never the
  // IO-Link (black) one. An IO-Link sensor may also go on a hub: the user chooses.
  // ports-table.json (per part, from the ifm.com datasheet): what the ports of masters, hubs, modules, switches and power supplies are.
  // Where it is loaded and agrees with the picture it decides; otherwise the rules below apply.
  // Split a device cell label into { pn, tag } so P&ID tags / signal labels ("SMF320<br>FT-101 Supply Flow", "DO - Pump On",
  // "AO: Control Valve A %") never break part classification, port lookup, Class B enforcement, or cable rules.
  function splitDevLabel(raw) {
    var s = String(raw || "")
      .replace(/<br\s*\/?>/gi, "\n")
      .replace(/<\/(?:div|p)>/gi, "\n")
      .replace(/<[^>]+>/g, "")
      .replace(/&amp;/g, "&").replace(/&quot;/g, '"').replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&nbsp;/g, " ")
      .replace(/\r/g, "");
    var lines = s.split("\n").map(function (x) { return x.replace(/\s+/g, " ").trim(); }).filter(Boolean);
    if (!lines.length) return { pn: "", tag: "" };
    var first = lines[0], rest = lines.slice(1).join(" · ");
    var dm = first.match(/^([A-Za-z0-9!+\-]{2,20})\s+(?:[-–—:]\s+)(.+)$/);
    if (dm && !/^(CONTROLLOGIX|ROCKWELL|SIEMENS|MODICON|SCHNEIDER|EDGE)/i.test(dm[1])) {
      first = dm[1].trim();
      rest = rest ? (dm[2].trim() + " · " + rest) : dm[2].trim();
    }
    return { pn: first, tag: rest };
  }

  var PT = {};
  var ST = {};
  var CLASS_B = {};
  function setPortTable(t) { PT = t || {}; }
  function setSplitterTable(t) { ST = t || {}; }
  function setClassB(m) { CLASS_B = m || {}; }
  function tableFor(label) { return PT[splitDevLabel(label).pn.toUpperCase().replace(/\s+/g, "")] || null; }
  function splitterPinSpec(label) { return ST[splitDevLabel(label).pn.toUpperCase().replace(/\s+/g, "")] || null; }
  function needsClassB(label) {
    var u = splitDevLabel(label).pn.toUpperCase().replace(/\s+/g, "");
    var t = PT[u];
    return !!((t && t.need === "B") || CLASS_B[u]);
  }

  // A port's pins carry signals: DI, DO, AI, AO, IOL (IO-Link C/Q) or TEMP (the datasheet, per pin). A device needs: IOL (an IO-Link device), IN (a
  // standard sensor: a DI, or an AI / TEMP on a module that has them), or DI / DO / AI / AO. Every signal needs a pin of its own.
  function pinTakes(sig, kinds) {
    if (sig === "IN") return kinds.indexOf("DI") >= 0 || kinds.indexOf("AI") >= 0 || kinds.indexOf("TEMP") >= 0;
    return kinds.indexOf(sig) >= 0;
  }
  function fitSignals(sigs, pins) {
    function go(i, used) {
      if (i === sigs.length) return true;
      for (var j = 0; j < pins.length; j++) {
        if (used[j] || !pinTakes(sigs[i], pins[j])) continue;
        used[j] = true;
        if (go(i + 1, used)) return true;
        used[j] = false;
      }
      return false;
    }
    return go(0, []);
  }
  var NOIOL = {};
  function setNonIoLink(list) { NOIOL = {}; (list || []).forEach(function (p) { NOIOL[String(p).toUpperCase()] = 1; }); }

  function isNonIoLink(label) { return !!NOIOL[splitDevLabel(label).pn.toUpperCase().replace(/\s+/g, "")]; }
  // a plain digital signal (DI, DO) or a sensor known to have no IO-Link: its cable is the standard sensor cable
  function isStandardSensor(label) {
    var s = splitDevLabel(label).pn.toUpperCase().replace(/\s+/g, "");
    return /^(DI|DO|AI|AO)(\+(DI|DO|AI|AO))*$/.test(s) || !!NOIOL[s];
  }

  function isIoLinkDevice(label) {
    var s = splitDevLabel(label).pn.toUpperCase().replace(/^\s+/, "");
    // plain digital inputs / outputs (DI, DO, DI+DO) are standard devices, not the DI5xxx IO-Link family
    if (/^(DI|DO|AI|AO)(\+(DI|DO|AI|AO))*$/.test(s.replace(/\s+/g, ""))) return false;
    if (NOIOL[s.replace(/\s+/g, "")]) return false;
    return /^(PN|PQ|PI|PM|PG|PL|PV|PE|PP|PY|SM|SA|SB|SD|SF|SI|SU|SV|SL|SP|TW|TN|TA|TV|TM|TD|TT|TP|TCC|TC1|TR[27]|LR|LMT|LMC|LMH|LW2|LI[25]|LDL|LDH|LK|LT|KQ|VVB|VVQ|VSA|VSE|VSP|O6D|O5D|O3D|O2D|O1D|O2[IU]|OGD|OID|OPD|OMH|OPU|OPL|UGT|UIT|UGR|R1D|R2D|RO3|RA3|RB3|RU3|RV3|ROP|RM[ABOUV]|DTI|DV[12]|MVQ|JN|DI|DP|AL534|E30(391|430|443|444)|EIO104)\w*/.test(s) || /IO-LINK/.test(s);
  }

  // Splitters and Y cables of the ifm US connection-technology catalog (categories 280_030_020_010 and 280_010_020_030, 2026-12).
  // kind: "s" signal splitter (A-coded: one plug to the port, sockets A and B for two sensors; plug pin 4 goes to A and pin 2 to B),
  // "p" L-coded power splitter (one plug from the supply, two or three sockets to the devices), "x" PNI T splitter (one 8-pin sensor to two ports).
  var SPLIT = {"E10802":["s",2,"plug 4p A, socket 3p A"],"E11566":["x",2,""],"E11569":["s",2,""],"E11696":["x",2,""],"E12269":["s",2,"plug 4p A, socket 3p A"],"AC2950":["p",4,"plug 4p A, socket 5p A"],"AC2951":["p",8,"plug 4p A, socket 5p A"],"AC5050":["p",4,"plug 4p A, socket 5p A"],"AC5051":["p",8,"plug 4p A, socket 5p A"],"EBC171":["p",7,"plug 5p L, socket 5p L"],"EBF017":["p",7,"plug 5p L, socket 5p L"],"E12787":["p",2,"plug 5p L, socket 5p L"],"E12788":["p",2,"plug 5p L, socket 5p L"],"E12789":["p",3,"plug 5p L, socket 5p L"],"EBC112":["s",2,"plug 4p A, socket 3p A"],"EBC113":["s",2,"plug 4p A, socket 3p A"],"EBC114":["s",2,"plug 5p A, socket 5p A"],"EBC115":["s",2,"plug 5p A, socket 4p A"],"EBC116":["s",2,"plug 5p A, socket 5p A"],"EBC117":["s",2,"plug 5p A, socket 4p A"],"EBC118":["s",2,"plug 4p A, socket 4p A"],"EBC162":["s",2,"plug 4p A, socket 5p A"],"EBF006":["s",2,"plug 4p A, socket 3p A"],"EBF007":["s",2,"plug 5p A, socket 5p A"],"EBF008":["s",2,"plug 5p A, socket 5p A"],"EBF009":["s",2,"plug 5p A, socket 5p A"],"EBF010":["s",2,"plug 5p A, socket 4p A"],"EBF011":["s",2,"plug 5p A, socket 5p A"],"EBF012":["s",2,"plug 4p A, socket 3p A"],"EBT006":["s",2,"plug 4p A, socket 3p A"],"EBT010":["s",2,"plug 5p A, socket 4p A"],"EBT012":["s",2,"plug 4p A, socket 3p A"],
    // third-party L-to-A power splitters (Banner, manuals 247576 / 253886): L-coded plug in, A-coded 4-pin drops, and an L-coded pass-through socket (ports-table "thru")
    "818405":["p",3,"plug 5p L, sockets 2x 4p A + 5p L pass-through"],"818182":["p",5,"plug 5p L, sockets 4x 4p A + 5p L pass-through"]};
  var YCABLE = {"E11228":1,"E12068":1,"E12405":1,"E12546":1,"E12547":1,"E12548":1,"E12552":1,"E12553":1,"E12554":1,"E12561":1,"E12562":1,"E12563":1,"E12640":1,"E12682":1,"E12683":1,"E12684":1,"E12685":1,"E12686":1,"E12687":1,"E12723":1,"E3R100":1,"E3R101":1,"E3R102":1,"E3R109":1,"E70203":1,"EC3148":1,"EVC431":1,"EVC432":1,"EVC433":1,"EVC434":1,"EVC435":1,"EVC436":1,"EVC437":1,"EVC438":1,"EVC439":1,"EVC496":1,"EVC503":1,"EVC504":1,"EVC508":1,"EVC510":1,"EVC517":1,"EVC519":1,"EVC522":1,"EVC614":1,"EVC618":1,"EVC619":1,"EVC621":1,"EVC623":1,"EVC642":1,"EVC682":1,"EVC693":1,"EVC694":1,"EVC695":1,"EVC696":1,"EVC801":1,"EVC808":1,"EVC843":1,"EVC847":1,"EVC848":1,"EVC854":1,"EVC862":1,"EVCA04":1,"EVCA47":1,"EVCA52":1,"EVCC58":1,"EVCC59":1,"EVCC60":1,"EVCC61":1,"EVCC62":1,"EVCC63":1,"EVCC64":1,"EVCC65":1,"EVCC66":1,"EVCC67":1,"EVCC68":1,"EVCC69":1,"EVCC70":1,"EVCC73":1,"EVCC92":1,"EVF329":1,"EVF330":1,"EVF331":1,"EVF332":1,"EVF333":1,"EVF334":1,"EVF651":1,"EVF693":1,"EVF694":1,"EVF695":1,"EVF696":1,"EVF770":1,"EVF771":1,"EVF772":1,"EVF773":1,"EVF774":1,"EVF775":1,"EVF776":1,"EVM062":1,"EVM063":1,"EVM064":1,"EVM093":1,"EVM122":1,"EVM123":1,"EVT329":1,"EVT330":1,"EVT331":1,"EVT332":1,"EVT333":1,"EVT334":1,"EVT335":1,"EVT336":1,"EVT337":1,"EVT338":1,"EVT339":1,"EVT340":1,"EVT341":1,"EVT346":1,"EVT347":1,"EVT348":1,"EVT440":1,"EVW108":1,"EVW110":1,"EVW164":1,"EY5053":1,"EY5054":1};

  function splitterInfo(label) {
    var r = SPLIT[String(label || "").toUpperCase().replace(/\s+/g, "")];
    return r ? { kind: r[0], outs: r[1], info: r[2] } : null;
  }
  function sigSplitter(label) { var r = splitterInfo(label); return r && r.kind === "s" ? r : null; }
  function isYCable(label) { return !!YCABLE[String(label || "").toUpperCase().replace(/\s+/g, "")]; }

  // Pin-level evaluation of a splitter or Y-cable against its upstream master/hub port and downstream devices [Leg A, Leg B].
  function portPinMapAt(T, portIdx0) {
    var G = T && T.io && T.io.g, c = 0;
    if (!G) return null;
    for (var g = 0; g < G.length; g++) {
      c += G[g].n;
      if (portIdx0 < c) return G[g].p || null;
    }
    return null;
  }
  function devSigOnLeg(lbl, onIolMaster, allowIol) {
    var u = splitDevLabel(lbl).pn.toUpperCase().replace(/\s+/g, "");
    if (!u) return "IN";
    if (/^(DI|DO|AI|AO)$/.test(u)) return u;
    if (/^(DI|DO|AI|AO)\+/.test(u)) return u.split("+")[0];
    if (onIolMaster && allowIol && isIoLinkDevice(u)) return "IOL";
    return "IN";
  }
  function evalSplitter(sku, parentLabel, portIdx0, devLabels, meta) {
    var u = splitDevLabel(sku).pn.toUpperCase().replace(/\s+/g, "");
    var sp = ST[u] || null;
    var res = { ok: true, fatal: false, warnings: [], spec: sp, pinSummary: sp ? sp.d : "" };
    if (!sp) return res;
    meta = meta || {};
    var devs = (devLabels || []).map(function (d) { return splitDevLabel(d).pn.toUpperCase().replace(/\s+/g, ""); }).filter(Boolean);
    var pLbl = splitDevLabel(parentLabel || "").pn.toUpperCase().replace(/\s+/g, "");
    var T = pLbl ? (PT[pLbl] || null) : null;
    var portSz = (T && T.io && T.io.size) ? T.io.size : (T && (T.terminals || (T.io && T.io.c === "terminal")) ? "terminal" : "M12");
    function fail(msg) { res.ok = false; res.fatal = true; if (res.warnings.indexOf(msg) < 0) res.warnings.push(msg); }
    function warn(msg) { res.ok = false; if (res.warnings.indexOf(msg) < 0) res.warnings.push(msg); }

    // 1. Electrical topology checks for 1-port-to-2-devices splitting
    var top = sp.top;
    if (top === "loop_2w") {
      fail(u + " is a 2-wire loop splitter (only pins 1 & 3 are wired on sockets A and B; pin 4 is unconnected). 3-wire/4-wire sensors and outputs will not work — use EBC113 or EBC115.");
      return res;
    }
    if (top === "or_parallel") {
      fail(u + " is a 1:1 parallel (logic OR) splitter: Sockets A and B both tie onto pin 4 (1 shared input), not pin 4 + pin 2. For two independent channels, use EBC113 or EVC431.");
      return res;
    }
    if (top === "and_series") {
      fail(u + " is a series (logic AND) splitter: Sensor A powers Sensor B onto pin 4 only (1 combined input; pin 2 is open). For two independent channels, use EBC113 or EVC431.");
      return res;
    }
    if (top === "safety_series") {
      fail(u + " is a series cascade cable for fail-safe / OSSD safety sensors (pin 4 of A powers B), not a standard dual-channel splitter. Use EVC431 or EBC113.");
      return res;
    }
    if (top === "power_inj") {
      fail(u + " is an auxiliary power-injection / inline tap cable (2 plugs + 1 socket), not a 1-to-2 port splitter.");
      return res;
    }
    if (top === "iol_tap" || top === "pni_tap") {
      fail(u + " splits 1 sensor across 2 controller ports — it cannot connect 2 sensors onto 1 port.");
      return res;
    }
    if (top === "hfm_rf") {
      fail(u + " is an HFM coaxial splitter for O3R camera heads, not an M12 I/O splitter.");
      return res;
    }
    if (top === "deutsch" || top === "amp_mobile") {
      fail(u + " has a " + sp.pc[0] + " mobile harness connector, not an M12 plug for " + (pLbl || "the port") + ".");
      return res;
    }
    if (top === "power_L" || top === "power_A") {
      fail(u + " is a 24 V power splitter, not an I/O port signal splitter.");
      return res;
    }

    // 2. Upstream plug vs port size & downstream sockets vs device connectors
    if (portSz === "terminal") {
      fail(u + " has an " + sp.pc[0] + " plug, but " + (pLbl || "the module") + " uses push-in/screw terminals.");
      return res;
    }
    if (portSz === "M12" && sp.pc[0] === "M8") {
      fail(u + " has an M8 upstream plug, but " + (pLbl || "the port") + " has M12 sockets. Use EBC112 or EVT338 (M12 plug to 2x M8 sockets).");
      return res;
    }
    if (portSz === "M8" && sp.pc[0] !== "M8") {
      fail(u + " has an " + sp.pc[0] + " plug, but " + (pLbl || "the hub") + " has M8 ports (1 DI per port on pin 4).");
      return res;
    }
    var sockSz = sp.sc[0];
    if (sockSz === "VALVE") {
      var nonValve = devs.filter(function (d) { return d !== "DO"; });
      if (nonValve.length) {
        fail(u + " has DIN solenoid valve connectors on legs A & B, not M12 sensor sockets for " + nonValve.join(", ") + ".");
        return res;
      }
    } else if (sockSz === "LEADS") {
      var m12Devs = devs.filter(function (d) { return !/^(DI|DO|AI|AO)$/.test(d); });
      if (m12Devs.length && meta.requireSocket) {
        fail(u + " has open flying leads on legs A & B (no M12/M8 sockets for " + m12Devs.join(", ") + ").");
        return res;
      }
    } else if (sockSz === "M8") {
      devs.forEach(function (d) {
        if (/^(DI|DO|AI|AO)$/.test(d)) return;
        if (meta.isM8 && !meta.isM8(d)) {
          fail(u + " has M8 sensor sockets, but " + d + " has an M12 connector — use EBC113 / EVC431 (M12 sockets) or M8 sensors.");
        }
      });
      if (res.fatal) return res;
    } else if (sockSz === "M12" && meta.isM8 && !meta.hasLegCables) {
      devs.forEach(function (d) {
        if (!/^(DI|DO|AI|AO)$/.test(d) && meta.isM8(d)) {
          warn(d + " has an M8 connector, while " + u + " has M12 sockets — use EBC112 / EVT338 (M12 plug to 2x M8 sockets) or an M12-to-M8 leg cable.");
        }
      });
    }

    // 3. Pin-2 NC-only & Bridged Pin-2+4 short checks
    if (top === "dual_nc") {
      var badNo = devs.filter(function (d) { return !(meta.isNcOnly && meta.isNcOnly(d)); });
      if (badNo.length) {
        fail(u + " wires only pin 2 (NC) on sockets A & B — pin 4 (standard NO / IO-Link) is unconnected, so " + badNo.join(", ") + " will not work. Use EBC115 or EBC113.");
        return res;
      }
    }
    if (top === "dual_bridge" && meta.isDualOut) {
      var dualDevs = devs.filter(function (d) { return meta.isDualOut(d); });
      if (dualDevs.length) {
        fail(u + " bridges pins 2 and 4 inside each socket, which shorts the dual/complementary outputs of " + dualDevs.join(", ") + ". Use an unbridged splitter (EBC115, EBC113 or EVC431).");
        return res;
      }
    }

    // 4. PNP LED & IO-Link / Upstream Pin-4 (Socket A) + Pin-2 (Socket B) checks
    var onIolMaster = !!(T && T.t === "master" && !T.fbio);
    if (top === "dual_led") {
      var hasAn = devs.some(function (d) { return d === "AI" || d === "AO"; });
      var hasIolOnM = onIolMaster && devs.length > 0 && isIoLinkDevice(devs[0]);
      if (hasAn || hasIolOnM) {
        warn(u + " has built-in 24 V PNP indicator LEDs (PNP DI/DO only) and blocks " + (hasAn ? "analog signals" : "IO-Link communication on " + devs[0]) + ". Use an unlit splitter/Y-cable (EBC113 or EVC431).");
      }
    }
    if (onIolMaster && devs.length >= 2 && isIoLinkDevice(devs[1])) {
      warn("On " + u + ", Socket B routes to pin 2 of " + pLbl + ", which has no IO-Link transceiver (IO-Link C/Q is on pin 4 / Socket A only) — " + devs[1] + " can only operate as a switching input (SIO), or use two separate master ports for IO-Link.");
    }
    if (T && T.io && T.io.g && devs.length >= 2) {
      var allowIolA = onIolMaster && top !== "dual_led" && top !== "dual_nc";
      var sigA = devSigOnLeg(devs[0], onIolMaster, allowIolA);
      var sigB = devSigOnLeg(devs[1], false, false);
      function pairFitsPinMap(pm) {
        if (!pm) return true;
        var p4 = pm["4"] || [], p2 = pm["2"] || [];
        var aOk = pinTakes(sigA, p4) || (sigA === "IOL" && pinTakes("IN", p4));
        var bOk = pinTakes(sigB, p2);
        return aOk && bOk;
      }
      if (portIdx0 != null && portIdx0 >= 0) {
        var pm0 = portPinMapAt(T, portIdx0);
        if (pm0 && !pairFitsPinMap(pm0)) {
          var p4s = (pm0["4"] || []).join("/") || "none", p2s = (pm0["2"] || []).join("/") || "none";
          var swapHint = (pinTakes(sigB, pm0["4"] || []) && pinTakes(sigA === "IOL" ? "IN" : sigA, pm0["2"] || []))
            ? " Swap Leg A and Leg B (" + devs[1] + "+" + devs[0] + ") so " + devs[1] + " uses pin 4 and " + devs[0] + " uses pin 2."
            : (T.io.cls && T.io.cls[portIdx0] === "B" && sigB === "IN" ? " Move to a Class A port (X5–X8) where pin 2 is DI, or use an IO-Link hub (AL2301)." : "");
          fail(pLbl + " X" + (portIdx0 + 1) + " cannot carry Socket A=" + devs[0] + " (pin 4: " + p4s + ") + Socket B=" + devs[1] + " (pin 2: " + p2s + ") through " + u + "." + swapHint);
        }
      } else {
        var anyGroupOk = T.io.g.some(function (g) { return pairFitsPinMap(g.p); });
        if (!anyGroupOk) {
          fail(pLbl + " has no port whose pin 4 + pin 2 match Socket A (" + devs[0] + ") + Socket B (" + devs[1] + ") through " + u + ".");
        }
      }
    }
    return res;
  }

  function classifyOne(s) {
    if (SPLIT[s] && SPLIT[s][0] === "p") return "pwrsplit";
    if (/^(?:RTU-?GW|MODBUS-?GW|MODBUS\s*RTU|RS-?485-?GW|RS-?232-?GW)$/.test(s)) return "rtugw";
    if (/\bMANAGED SWITCH\b|\bETHERNET SWITCH\b|^AL3[01]\w\w$/.test(s)) return "switch";
    // AL534x: IO-Link illuminated pushbutton modules, an IO-Link device on a master port (not an IO-Link hub like the rest of AL5xxx)
    if (/^AL534\d$/.test(s)) return null;
    if (/^CR1\d{3}$|^E2M\w{3}$/.test(s)) return "cr";
    if (/CONTROLLOGIX|ROCKWELL|SIEMENS|S7-1[25]00|LOGO!|SINUMERIK|EDGE PC|\bPLC\b|SCHNEIDER|MODICON|\bM580\b|^BMEP58\w+$/.test(s) ||
        /^CR(7\d\d|4\d\d|0\d{3}|25\d\d)S?$/.test(s) || /^AE(31|34)\w\w$|^QHA2\w\w$/.test(s)) return "plc";
    // AE21xx / AE24xx / AE9001 / RUT240 / RUT955 / AIK050 are IoT / cellular gateways
    if (/^AE(21|24|90)\w\w$|^RUT(240|955)$|^AIK05\d$/.test(s)) return "gateway";
    if (/^AL(10[0-3]\w|1060|11\w\w|13\w\w|14\w\w|15\w\w|16\w\w|19\w\w|4[0-3]\w\w)$/.test(s)) return "master";
    if (/^AL(2\d|5\d)\w\w$/.test(s)) return "hub";
    if (/^(DN4\w{3}|DN1\w{3}|DF[123]\d{3}|E84\w{3}|E801\w\w)$/.test(s) || /POWER SUPPLY/.test(s)) return "psu";
    return null;
  }

  // ------------------------------------------------------------------
  // Port derivation from the verified snap points of each library shape
  // ------------------------------------------------------------------
  function sidePort(p) { return { x: p[0], y: p[1], dir: p[0] < 0.5 ? "west" : "east", m12: true }; }
  function vertPort(p) { return { x: p[0], y: p[1], dir: p[1] < 0.5 ? "north" : "south", m12: true }; }

  function isEdgeBox(n) {
    return /^AE(24|34)\d\d$/.test(String(n.label || "").toUpperCase()) && (n.points || []).length >= 7;
  }

  function portsFor(n) {
    var pts = n.points || [], len = pts.length, label = String(n.label || "").toUpperCase();
    var out = {};
    var i;
    if (n.role === "master") {
      if (len >= 7) {
        // 2 Ethernet (fieldbus), power in (+ power out on AL14/AL15/AL16 style shapes), IoT Ethernet ports, rest IO-Link.
        // AL159x: 2 fieldbus, power in/out, 2 IoT (OPC UA / MQTT) Ethernet, 8 IO-Link.
        // AL13xx: 2 fieldbus, power in, 1 IoT port (no power out), then IO-Link.
        // AL19xx: cabinet masters (IP20): RJ45 sockets, one supply terminal and 8 push-in terminals for the IO-Link ports, no power out
        var isAl159 = /^AL159\d$/.test(label), isAl13 = /^AL13/.test(label), isAl19 = /^AL19\d\d$/.test(label);
        var tm = tableFor(label);
        var pwrCount = (isAl13 || isAl19) ? 1 : ((len >= 12 || (len === 8 && /^AL14/.test(label))) ? 2 : 1);
        // AL1352 / AL1353 are IoT-only: no fieldbus. Both top Ethernet ports are IoT ports (in / out, so the masters daisy-chain)
        // and the fourth socket is not used.
        var iotOnly = tm && (tm.t === "master" || tm.t === "fbio") && tm.eth ? tm.eth.fb === 0 : /^AL135[23]$/.test(label);
        var iotCount = isAl159 ? 2 : (isAl13 ? 1 : (isAl19 && tm && tm.eth && !iotOnly ? tm.eth.iot : 0));
        // a PROFIBUS master (AL1010) has no Ethernet: the controller cannot be wired to it with an Ethernet cable
        var profibus = !!(tm && tm.pb);
        out.iotOnly = iotOnly;
        out.profibus = profibus;
        // an Ethernet module (AL4xxx) has digital ports, no IO-Link: its sensors are standard sensors on plain M12 cables
        out.fbio = !!(tm && tm.t === "fbio");
        out.table = tm;
        out.ethIn = (iotOnly || profibus) ? null : sidePort(pts[0]);
        out.ethOut = (iotOnly || profibus) ? null : sidePort(pts[1]);
        out.pwrIn = sidePort(pts[2]);
        out.pwrOut = pwrCount === 2 ? sidePort(pts[3]) : null;
        out.iot = [];
        if (iotOnly) out.iot.push(sidePort(pts[0]), sidePort(pts[1]));
        else for (i = 2 + pwrCount; i < 2 + pwrCount + iotCount; i++) out.iot.push(sidePort(pts[i]));
        out.io = [];
        for (i = 2 + pwrCount + iotCount; i < len; i++) out.io.push(sidePort(pts[i]));
        // RJ45 sockets and push-in terminals take no M12 plug
        if (isAl19) {
          [out.ethIn, out.ethOut, out.pwrIn].concat(out.iot, out.io).forEach(function (q) { if (q) q.m12 = false; });
          out.terminals = true;
        }
      } else {
        out.ethIn = len ? sidePort(pts[0]) : { x: 0, y: 0.5, dir: "west", m12: false };
        out.ethOut = null; out.pwrIn = null; out.pwrOut = null; out.io = [];
      }
    } else if (n.role === "hub") {
      // the AUX socket sits in the top row, level with the IO-Link input, with only the blank housing end above it: with AUXTOP its cable arrives from above
      // like the IO-Link cable, instead of circling the hub to reach the side the socket faces
      var auxPort = function (q, virtual) {
        var p = { x: q[0], y: q[1], dir: AUXTOP && q[1] < 0.3 ? "north" : (q[0] < 0.5 ? "west" : "east"), m12: true };
        if (virtual) p.virtual = true;
        return p;
      };
      out.inPort = len ? sidePort(pts[0]) : null;
      // the hub IN cable arrives from above, like any top-connector device
      out.entry = len ? { x: pts[0][0], y: pts[0][1], dir: "north", m12: true } : { x: 0.255, y: 0.19, dir: "north", m12: true };
      out.io = [];
      // not every socket on the picture takes a sensor. Point 0 is the IO-Link input to the master; the output modules (AL223x / AL233x) and
      // the AL25xx / AL26xx modules also have an auxiliary power socket as point 1, the AL200S a power and an address socket (points 1, 2),
      // and the AirBox (AL52xx) has two pneumatic outlets after its four sensor ports
      var skipTo = /^AL2[23]3\d$|^AL2[56]\d\d$/.test(label) ? 2 : (/^AL200S$/.test(label) ? 3 : 1);
      var lastPort = /^AL52\d\d$/.test(label) ? Math.min(len - 1, 4) : len - 1;
      // the datasheet decides when the picture agrees with it: IO-Link in + the AUX socket (if the part has one) + the ports.
      // A picture that shows no AUX socket gets a virtual one at the mirrored position of the IO-Link socket (X31 sits opposite X1 on the AL2605)
      var th = tableFor(label);
      out.table = th;
      if (th && th.t === "hub" && th.io && len) {
        var base = (th.inp ? 1 : 0) + th.io.n, hasAux = !!th.aux;
        if (!hasAux && len === base) { skipTo = 1; lastPort = len - 1; }
        else if (hasAux && len === base + 1) { skipTo = 2; lastPort = len - 1; out.aux = auxPort(pts[1]); }
        else if (hasAux && /^AL200S$/.test(label) && len >= base + 2) { skipTo = 3; lastPort = 2 + th.io.n; out.aux = auxPort(pts[1]); }
        else if (hasAux && len === base) {
          skipTo = 1; lastPort = len - 1;
          out.aux = auxPort([1 - pts[0][0], pts[0][1]], true);
        }
      }
      for (i = skipTo; i <= lastPort; i++) out.io.push(sidePort(pts[i]));
    } else if (n.role === "switch") {
      if (!len) {
        // generic switch block (e.g. the orange "Managed Switch" rectangle)
        out.pwrIn = { x: 0.5, y: 0, dir: "north", m12: false };
        out.pwrOut = null;
        out.eth = [
          { x: 0, y: 0.3, dir: "west", m12: false }, { x: 0, y: 0.7, dir: "west", m12: false },
          { x: 1, y: 0.3, dir: "east", m12: false }, { x: 1, y: 0.7, dir: "east", m12: false }
        ];
      } else {
        out.pwrIn = sidePort(pts[0]);
        var ethStart = len >= 8 ? 2 : 1;
        out.pwrOut = len >= 8 ? sidePort(pts[1]) : null;
        out.eth = [];
        for (i = ethStart; i < len; i++) out.eth.push(sidePort(pts[i]));
      }
    } else if (n.role === "psu") {
      out.outs = [];
      if (/^DN42\w\w$/.test(label) && len >= 3) {
        // IP67 field power supplies: left-most socket is mains (AC in), then the IO-Link communication socket when the picture has one, the rest are
        // 24 V outputs. The datasheet's output count decides: the DN4237 picture has mains + 2 outputs (Ch1/Ch2, Ch3/Ch4) and no point on Com
        var pst = tableFor(label), nOut = pst && pst.outs && pst.outs.n, comm = !(nOut && len === 1 + nOut);
        out.acIn = vertPort(pts[0]);
        if (comm) out.comm = vertPort(pts[1]);
        // the Com socket of the DN4217 / DN4218 / DN4237 is an IO-Link device port (diagnostics: load, voltage, temperature); the datasheet table has it as inp
        if (comm && pst && pst.inp) out.iol = out.comm;
        for (i = comm ? 2 : 1; i < len; i++) out.outs.push(vertPort(pts[i]));
      }
      else if (len >= 4) { for (i = 1; i < len; i++) out.outs.push(vertPort(pts[i])); out.acIn = vertPort(pts[0]); }
      else if (len >= 2) out.outs.push(vertPort(pts[0]));
      else if (len === 1) out.outs.push(vertPort(pts[0]));
      else out.outs.push({ x: 0.5, y: 0.025, dir: "north", m12: false });
    } else if (n.role === "cr" || n.isCr) {
      if (isEdgeBox(n)) {
        // AE2400/AE3400 shape: pts[0] power in (top left), pts[1..2] USB, pts[3..6] M12 Ethernet.
        // Bottom row left to right is X3 X2 X0 X1; X1 (pts[6]) takes the local Ethernet devices, X2 (pts[3]) is for the Internet / AE9001
        out.eth = { x: pts[6][0], y: pts[6][1], dir: "south", m12: true };
        out.pwr = { x: pts[0][0], y: pts[0][1], dir: "west", m12: true };
      } else if (n.role === "gateway" && len) {
        // AE2100: RJ45 ports on the front; the first one goes to the IoT port of the master. No power connector in the picture
        out.eth = { x: pts[0][0], y: pts[0][1], dir: pts[0][0] >= 0.5 ? "east" : "west", m12: false };
      } else {
        out.eth = { x: 0.65, y: 0.98, dir: "south", m12: true };
        out.pwr = { x: 0.35, y: 0.98, dir: "south", m12: true };
      }
    } else if (n.role === "plc") {
      out.eth = len ? { x: pts[0][0], y: pts[0][1], dir: pts[0][0] >= 0.5 ? "east" : "west", m12: true }
                    : { x: 1, y: 0.5, dir: "east", m12: false };
    } else if (n.role === "pwrsplit") {
      // L-coded power splitter: pts[0] is the plug from the supply, the others are the sockets to the devices; each port leaves through the nearest edge
      var edgePort = function (q) {
        var dl = q[0], dr = 1 - q[0], dt = q[1], db = 1 - q[1], m = Math.min(dl, dr, dt, db);
        return { x: q[0], y: q[1], dir: m === dt ? "north" : m === db ? "south" : m === dl ? "west" : "east", m12: true };
      };
      out.table = tableFor(label);
      out.inP = len ? edgePort(pts[0]) : { x: 0.9, y: 0.4, dir: "east", m12: true };
      out.outs = [];
      for (i = 1; i < len; i++) out.outs.push(edgePort(pts[i]));
      // each output knows its coding; a splitter with a pass-through (ports-table "thru": Banner L-to-A) has it as its last snap point
      var spt = out.table;
      if (spt && spt.outs) out.outs.forEach(function (o) { o.c = spt.outs.c; });
      if (spt && spt.thru && out.outs.length) { out.outs[out.outs.length - 1].c = spt.thru.c; out.outs[out.outs.length - 1].thru = true; }
    } else {
      out.entry = len ? vertPort(pts[0]) : { x: 0.5, y: 0.02, dir: "north", m12: true };
      // inline adapters (DP2200 and friends): the other end of the housing takes the sensor that sits behind it.
      // A signal splitter has all its sockets (A, B) behind it, wherever they sit on the picture
      out.behind = [];
      var isSplit = !!sigSplitter(label);
      for (i = 1; i < len; i++) if (isSplit || pts[i][1] > 0.5) out.behind.push(vertPort(pts[i]));
    }
    return out;
  }

  // Signals one port (or pin) of an IO module can carry, from the "Inputs / outputs" data and the type designation on the ifm product pages
  // (checked 2026-12-11): 8XMP/DX, 8XDX/DX, 6x2 / 10x2 DI or DO, 8x2DI, 4XAI/AO and the AirBox 4x2DI have two pins per M12 port, so two
  // sensors can share a port; 4xTEMP (AL2284 / AL2384), the M8 modules (AL241x), and the 16-pin modules (AL50xx, AL51xx: every pin is
  // one DI or DO) carry one.
  function signalsPerPort(label) {
    var tt = tableFor(label);
    if (tt && tt.io && tt.io.spp) return Math.min(2, tt.io.spp);
    var s = String(label || "").toUpperCase();
    if (/^AL(2[23]84|241\d|50\d\d|51\d\d)$/.test(s)) return 1;
    if (/^AL(2[0-8]\d\d|52\d\d)$/.test(s)) return 2;
    return 1;
  }

  function ioCapacity(n) {
    var p = portsFor(n);
    return p.io ? p.io.length : 0;
  }

  // ------------------------------------------------------------------
  // planOnce(): one layout + routing pass for a given variant (opts.v)
  // ------------------------------------------------------------------
  function planOnce(nodes, opts) {
    opts = opts || {};
    var V = opts.v || {};
    var sequential = !!opts.sequential;
    var warnings = [];
    var cables = [];
    var stats = { eth: 0, pwr: 0, io: 0, sio: 0, unplaced: 0 };
    var R = { plc: [], cr: [], psu: [], switch: [], master: [], hub: [], sensor: [], gateway: [], pwrsplit: [] };
    var byId = {};

    nodes.forEach(function (n, i) {
      n._i = i; n.kids = []; n.parent = null; n.behind = []; n.behindOf = null; n.acc = []; n.riders = [];
      n._ox = n.x || 0; n._oy = n.y || 0;
      n.isCr = n.role === "cr" || n.role === "gateway" || isEdgeBox(n);
      n.ports = portsFor(n);
      n.splitInfo = n.role === "sensor" && !n.pairOf ? sigSplitter(n.label) : null;
      byId[n.id] = n;
      (R[n.role] || R.sensor).push(n);
    });

    var plcs = R.plc.slice();
    var displays = R.cr.slice();
    var gateways = R.gateway.slice();
    var pwrsplits = R.pwrsplit.slice();
    nodes.forEach(function (n) {
      var si = splitterInfo(n.label);
      if (si && si.kind === "x") warnings.push(n.label + " fans one 8-pin pressure sensor out to two ports. It is not drawn as a splitter; it is only counted in the quote.");
    });
    if (!plcs.length && displays.length) {
      var first = displays.shift();
      first.role = "plc"; first.isCr = true;
      plcs.push(first);
    }

    function byPos(a, b) { return sequential ? a._i - b._i : (a._ox - b._ox) || (a._i - b._i); }
    var masters = R.master.slice().sort(byPos);
    var hubs = R.hub.slice().sort(byPos);
    var psus = R.psu.slice().sort(byPos);
    var switches = R.switch.slice().sort(byPos);
    // wire in place (opts.keep): the Ethernet chain runs from the master nearest the switch / controller to the next nearest, not left to right
    if (opts.keep && masters.length > 1) {
      var chainFrom = switches[0] || plcs[0] || psus[0], rest = masters.slice(), chain = [];
      var at = chainFrom ? { _ox: chainFrom._ox, _oy: chainFrom._oy, w: chainFrom.w, h: chainFrom.h } : rest.slice().sort(function (a, b) { return (a._ox + a._oy) - (b._ox + b._oy); })[0];
      while (rest.length) {
        var bi = 0;
        rest.forEach(function (m, i) { if (dist(at, m) < dist(at, rest[bi])) bi = i; });
        at = rest.splice(bi, 1)[0];
        chain.push(at);
      }
      masters = chain;
    }

    masters.forEach(function (m) { m.cap = m.ports.io.length; });
    hubs.forEach(function (h) { h.cap = h.ports.io.length; });

    // free ports of a master or hub: its kids and the ports kept for a supply's IO-Link socket (_resv)
    function free(p) { return p.cap - p.kids.length - (p._resv ? p._resv.length : 0); }
    function dist(a, b) {
      return Math.abs((a._ox + a.w / 2) - (b._ox + b.w / 2)) + Math.abs((a._oy + a.h / 2) - (b._oy + b.h / 2));
    }

    // 0. devices the user put on a specific master (AL1422(PN2094, -, SM6020)): they go there, on their port number if given
    // wire in place: a relation remembered from an earlier build (n.softRel: the tags Quick Build and Auto-Wire leave on the drawing, not a cable drawn by
    // hand) holds only while the device is still nearest to that master or hub; a device moved next to another one is wired to where it now sits
    if (opts.keep) nodes.forEach(function (n) {
      var cur = n.softRel && (byId[n.hubId] || byId[n.masterId]);
      if (!cur || (n.role !== "sensor" && n.role !== "hub")) return;
      var near = null;
      nodes.forEach(function (p) {
        if (p === n || (p.role !== "master" && p.role !== "hub") || (n.role === "hub" && p.role === "hub")) return;
        if (!near || dist(n, p) < dist(n, near)) near = p;
      });
      if (near && near !== cur && dist(n, near) + 40 < dist(n, cur)) { n.hubId = null; n.masterId = null; n.portNo = null; }
    });
    var taken = {};
    nodes.forEach(function (n) {
      if (!n.masterId || n.pairOf || (n.role !== "sensor" && n.role !== "hub") || (n.loose && !n.viaId)) return;
      var pm = byId[n.masterId];
      if (!pm || pm.role !== "master" || free(pm) <= 0) return;
      var ioList = pm.ports.io;
      if (n.portNo) {
        var tk = pm.id + ":" + n.portNo;
        if (n.portNo > ioList.length) {
          warnings.push(pm.label + " has no port X" + n.portNo + " (it has X1 to X" + ioList.length + "). " + n.label + " is placed on a free port instead.");
          n.portNo = null;
        } else if (taken[tk]) {
          warnings.push("Port X" + n.portNo + " of " + pm.label + " is used twice. " + n.label + " is placed on a free port instead.");
          n.portNo = null;
        } else taken[tk] = true;
      }
      pm.kids.push(n); n.parent = pm; n._fixed = true;
    });
    // the ports the user chose (typed, or a cable plugged in by hand): wire in place keeps them and matches every other device to a port by where it sits
    nodes.forEach(function (n) { n._userPort = n.portNo || null; });

    // 0b. the IO-Link socket of a supply (psu.iol, opt-in: Quick Build option, or a cable drawn by hand for Auto-Wire) goes to a master port before the other
    // devices are placed: the port drawn by hand (iolMaster / iolPort), else X1 when free, else the first free Class A port, else any free port
    var iolLinks = [];
    psus.forEach(function (p) {
      if (!p.iol) return;
      if (!p.ports.iol) { warnings.push(p.label + " has no IO-Link port, so it is not wired to a master."); return; }
      var own = p.iolMaster && byId[p.iolMaster] && byId[p.iolMaster].role === "master" ? byId[p.iolMaster] : null;
      var pick = null;
      (own ? [own] : masters).forEach(function (m) {
        if (pick || m.ports.fbio || free(m) <= 0) return;
        var n = m.ports.io.length, used = {}, i, port = 0;
        m.kids.forEach(function (k) { if (k.portNo) used[k.portNo] = true; });
        (m._resv || []).forEach(function (q) { used[q] = true; });
        var cls = m.ports.table && m.ports.table.io && m.ports.table.io.cls;
        var isA = function (q) { return !cls || /[AX?]/.test(cls[q - 1] || "?"); };
        if (own && p.iolPort && p.iolPort <= n && !used[p.iolPort]) port = p.iolPort;
        if (!port && !used[1]) port = 1;
        for (i = 1; !port && i <= n; i++) if (!used[i] && isA(i)) port = i;
        for (i = 1; !port && i <= n; i++) if (!used[i]) port = i;
        if (port) pick = { m: m, port: port };
      });
      if (!pick) { warnings.push(p.label + ": its IO-Link port is not wired, " + (masters.some(function (m) { return !m.ports.fbio; }) ? "no IO-Link master has a free port." : "there is no IO-Link master.")); return; }
      (pick.m._resv = pick.m._resv || []).push(pick.port);
      p._iol = { master: pick.m.id, port: pick.port };
      iolLinks.push({ psu: p, m: pick.m, port: pick.port });
    });

    // 1. hubs consume one master IO-Link port each
    var orphanHubs = [];
    // a master port is Class B where the datasheet says so (AL14xx X1 to X4); any hub or sensor that needs Class B (AL2303, MVQ301, ...) goes on one of those
    function bPorts(m) { var c = m.ports.table && m.ports.table.io && m.ports.table.io.cls; return c ? (c.match(/[BX]/g) || []).length : 0; }
    function freeB(m) {
      var c = m.ports.table && m.ports.table.io && m.ports.table.io.cls;
      if (!c) return free(m);
      return bPorts(m) - m.kids.filter(function (k) { return needsClassB(k.label); }).length;
    }
    hubs.forEach(function (h) {
      if (h._fixed) return;
      var best = null, needB = needsClassB(h.label);
      masters.forEach(function (m) {
        if (free(m) <= 0 || m.ports.fbio) return;
        if (needB && m.ports.table && m.ports.table.io && m.ports.table.io.cls && freeB(m) <= 0) return;
        if (!best) { best = m; return; }
        if (sequential ? free(m) > free(best) : dist(h, m) < dist(h, best)) best = m;
      });
      if (!best && needB) {
        masters.forEach(function (m) { if (!best && free(m) > 0 && !m.ports.fbio) best = m; });
        if (best) warnings.push(h.label + " needs a Class B master port (it takes the supply from the port). " + best.label + " has no Class B port left. Use a master with Class B ports (AL14xx X1 to X4, AL15xx, AL16xx).");
      }
      if (best) { best.kids.push(h); h.parent = best; }
      // no IO-Link master in the system yet (the user is building up step by step): the hub is drawn on its own with its sensors,
      // and its IO-Link input stays open until a master arrives
      else if (!masters.some(function (m) { return !m.ports.fbio; })) h._solo = true;
      else orphanHubs.push(h);
    });

    // 2. sensors: only explicitly tagged ones go on a hub (standard sensors); IO-Link sensors fill masters
    var freeSensors = [], riderWarn = {}, looseAcc = [];
    R.sensor.slice().sort(byPos).forEach(function (s) {
      // an accessory (bracket, mirror, adapter ...) typed on its own, not in the brackets of a sensor: it takes no port and gets no cable
      if (s.loose && !(s.viaId && byId[s.viaId] && byId[s.viaId] !== s)) { looseAcc.push(s); return; }
      // a second sensor on the same port (IFS213+IFS213): it rides on its partner, next to it, and takes no port of its own
      if (s.pairOf && byId[s.pairOf] && byId[s.pairOf] !== s) {
        var pr = byId[s.pairOf], ph = pr.hubId && byId[pr.hubId], spp = ph && ph.role === "hub" ? signalsPerPort(ph.label) : 2;
        if (pr.riders.length + 1 < spp) { pr.riders.push(s); s._rider = true; return; }
        var wk = (ph ? ph.label : "") + ":" + spp;
        (riderWarn[wk] = riderWarn[wk] || { hub: ph, spp: spp, n: 0, ex: pr.label + "+" + s.label }).n++;
      }
      // a sensor behind an adapter (e.g. an analog sensor behind a DP2200) hangs off the adapter, not off a master
      var ad = s.viaId && byId[s.viaId];
      if (ad && ad !== s && ad.role === "sensor" && !s.loose && ad.ports.behind && ad.ports.behind.length) {
        if (ad.splitInfo && ad.behind.length >= ad.ports.behind.length) {
          warnings.push(ad.label + " has only " + ad.ports.behind.length + " sockets (A and B). " + s.label + " is wired to a port of its own instead.");
          ad = null;
        } else {
          ad.behind.push(s); s.behindOf = ad;
          return;
        }
      }
      // an inline converter / IO-Link display (DP*, TP*, E30391/406/430/443/444, EIO104) with viaId pointing to a master or hub goes onto a port of that master/hub
      var isWiredConv = /^DP\d|^TP\d|^E30(391|406|430|443|444)$|^EIO104$/.test(String(s.label || "").toUpperCase());
      if (ad && ad !== s && isWiredConv && (ad.role === "master" || ad.role === "hub")) {
        if (free(ad) > 0) { ad.kids.push(s); s.parent = ad; return; }
        ad = null;
      }
      // anything else attached via viaId (mounting clip, DIN-rail adapter, protective caps, bracket, gasket ...) on ANY device role
      // (sensor, switch, master, hub, PSU, power splitter, controller, gateway) is an accessory: it hangs below its parent, takes no port, and gets no cable unless given one
      if (ad && ad !== s) {
        ad.acc.push(s); s._acc = true;
        return;
      }
      if (s._fixed) return;
      var h = s.hubId && byId[s.hubId];
      if (h && h.role === "hub" && (h.parent || h._solo) && free(h) > 0) { h.kids.push(s); s.parent = h; }
      else freeSensors.push(s);
    });

    Object.keys(riderWarn).forEach(function (k) {
      var w = riderWarn[k], unit = w.hub && w.hub.ports.io.length >= 16 ? "pin" : "port";
      warnings.push((w.hub ? w.hub.label + " carries " + w.spp + " signal" + (w.spp === 1 ? "" : "s") + " per " + unit : "A port carries two signals at most") +
        ": " + w.n + " sensor" + (w.n === 1 ? "" : "s") + " typed as a pair (" + w.ex + ") take a " + unit + " of their own.");
    });
    if (looseAcc.length) warnings.push(looseAcc.map(function (a) { return a.label; }).join(", ") + (looseAcc.length === 1 ? " is an accessory" : " are accessories") +
      ", so " + (looseAcc.length === 1 ? "it has" : "they have") + " no port and no cable. To hang " + (looseAcc.length === 1 ? "it" : "them") +
      " under a sensor, type it in that sensor's brackets, e.g. PN2094(" + looseAcc[0].label + ").");
    var placedHubs = hubs.filter(function (h) { return h.parent || h._solo; });
    var soloHubs = hubs.filter(function (h) { return h._solo; });
    var unplaced = [];
    // wire in place: a sensor drawn next to a hub goes on that hub (when the hub is nearer than any master with a free port)
    var parents = masters.concat(opts.keep && !sequential ? placedHubs : []);
    if (parents.length) {
      if (sequential) {
        // Place Class B sensors first onto masters that actually have free Class B ports
        var bFirst = freeSensors.filter(function (s) { return needsClassB(s.label); });
        var restSensors = freeSensors.filter(function (s) { return !needsClassB(s.label); });
        bFirst.forEach(function (s) {
          var target = null;
          masters.forEach(function (m) {
            if (free(m) <= 0 || m.ports.fbio) return;
            var hasCls = m.ports.table && m.ports.table.io && m.ports.table.io.cls;
            if (hasCls && freeB(m) <= 0) return;
            if (!target || freeB(m) > freeB(target)) target = m;
          });
          if (!target) {
            masters.forEach(function (m) { if (!target && free(m) > 0 && !m.ports.fbio) target = m; });
            if (target) warnings.push(s.label + " needs a Class B master port (it takes actuator/auxiliary supply from the port). " + target.label + " has no Class B port left. Use a master with Class B ports (AL14xx X1 to X4, AL15xx, AL16xx).");
          }
          if (target) { target.kids.push(s); s.parent = target; } else unplaced.push(s);
        });
        var per = Math.ceil(restSensors.length / masters.length), idx = 0;
        masters.forEach(function (m) {
          var take = Math.min(per, free(m), restSensors.length - idx);
          for (var t = 0; t < take; t++) { var s = restSensors[idx++]; m.kids.push(s); s.parent = m; }
        });
        var leftovers = restSensors.slice(idx);
        leftovers.forEach(function (s) {
          var target = null;
          masters.forEach(function (p) { if (!target && free(p) > 0) target = p; });
          if (target) { target.kids.push(s); s.parent = target; } else unplaced.push(s);
        });
      } else {
        // wire in place: the sensors nearest to a master choose first, so a sensor far out does not take the last port of the master another sensor sits beside
        var order = freeSensors.slice();
        if (opts.keep) {
          var nearest = function (s) { var d = Infinity; parents.forEach(function (p) { d = Math.min(d, dist(s, p)); }); return d; };
          order.forEach(function (s) { s._near = nearest(s); });
          order.sort(function (a, b) {
            var ba = needsClassB(a.label) ? 0 : 1, bb = needsClassB(b.label) ? 0 : 1;
            return (ba - bb) || (a._near - b._near);
          });
        }
        order.forEach(function (s) {
          var best = null, needB = needsClassB(s.label);
          // sensors go to a master by proximity; a hub only gets sensors the user explicitly assigned to it (wire in place: also the standard sensors and plain
          // DI / DO drawn next to it, nearer to it than to any master; an IO-Link device stays on a master, where it keeps its IO-Link)
          var nearM = Infinity;
          masters.forEach(function (p) { nearM = Math.min(nearM, dist(s, p)); });
          parents.forEach(function (p) {
            if (p.role === "hub" && (!isStandardSensor(s.label) || dist(s, p) >= nearM)) return;
            if (needB && p.role === "hub") return;
            if (needB && p.role === "master" && p.ports.table && p.ports.table.io && p.ports.table.io.cls && freeB(p) <= 0) return;
            if (free(p) <= 0) return;
            if (!best || dist(s, p) < dist(s, best)) best = p;
          });
          if (!best && needB) {
            masters.forEach(function (p) { if (!best && free(p) > 0 && !p.ports.fbio) best = p; });
            if (best) warnings.push(s.label + " needs a Class B master port (it takes actuator/auxiliary supply from the port). " + best.label + " has no Class B port left. Use a master with Class B ports (AL14xx X1 to X4, AL15xx, AL16xx).");
          }
          if (best) { best.kids.push(s); s.parent = best; } else unplaced.push(s);
        });
      }
    } else {
      unplaced = freeSensors.slice();
    }
    unplaced = unplaced.concat(orphanHubs);
    // the IO-Link socket of a supply is a nice-to-have: when sensors are left without a port, it gives its port back to them
    for (var ri = iolLinks.length - 1; ri >= 0; ri--) {
      var ui = -1;
      unplaced.forEach(function (u, i) { if (ui < 0 && u.role !== "hub") ui = i; });
      if (ui < 0) break;
      var rl = iolLinks[ri], dev = unplaced.splice(ui, 1)[0];
      rl.m._resv.splice(rl.m._resv.indexOf(rl.port), 1);
      rl.m.kids.push(dev); dev.parent = rl.m;
      delete rl.psu._iol;
      iolLinks.splice(ri, 1);
      warnings.push(rl.psu.label + ": its IO-Link port is not wired, the master ports are all used by devices.");
    }
    stats.unplaced = unplaced.length;
    soloHubs.forEach(function (h) {
      warnings.push(masters.length
        ? h.label + " needs an IO-Link master: " + masters.map(function (m) { return m.label; }).join(", ") + " is an Ethernet module with digital ports, not an IO-Link master. The IO-Link input of the hub is open."
        : h.label + " has no IO-Link master yet: its IO-Link input is open. Add an IO-Link master and the hub is wired to it.");
    });
    if (unplaced.length) {
      var names = unplaced.map(function (u) { return u.label; }).join(", ");
      warnings.push(!masters.length
        ? "No IO-Link master yet, so " + names + " " + (unplaced.length === 1 ? "is" : "are") + " not wired. Add an IO-Link master (or put the sensors on a hub)."
        : unplaced.length + " device(s) have no free IO-Link port (" + names + "). Add another IO-Link master.");
    }

    // digital signals on master ports: DI, DO, or two on one port ("DI+DO"). Every port has two signal pins (MP1 / MP2).
    // Class A ports (AL11, AL13, and X5 to X8 of the 8-port AL14 / AL15): pin 2 is a DI, pin 4 is IO-Link or one DO,
    // so at most one DO per port. Two DO on one port need a Class B port (actuator supply): X1 to X4 of the 8-port AL14 / AL15.
    // AL16 ports are set to A or B individually and AL12 is not restricted here.
    masters.forEach(function (m) {
      var lab = String(m.label).toUpperCase();
      var classA = /^AL1[13]\w\w$/.test(lab), splitAB = /^AL1[45]\w\w$/.test(lab) && m.ports.io.length === 8;
      var noDo = false, noFreeB = false, tooMany = [], doOnA = [], takenPort = {};
      function isDig(k) { return /^(DI|DO|AI|AO)(\+(DI|DO|AI|AO))*$/.test(splitDevLabel(k.label).pn.toUpperCase()); }
      m.kids.forEach(function (k) { if (k.portNo) takenPort[k.portNo] = true; });
      (m._resv || []).forEach(function (q) { takenPort[q] = true; });
      m.kids.forEach(function (k) {
        if (!isDig(k)) return;
        var sig = String(k.label).toUpperCase().split("+"), nDo = sig.filter(function (s) { return s === "DO"; }).length;
        if (sig.length > 2) tooMany.push(k.label);
        if (classA && nDo > 1) noDo = true;
        if (splitAB && nDo > 1) {
          if (k.portNo) { if (k.portNo > 4) doOnA.push(k.label + " on X" + k.portNo); }
          else {
            // two outputs with no port of their own go on the first free Class B port
            var p = 1;
            while (p <= 4 && takenPort[p]) p++;
            if (p <= 4) { k.portNo = p; takenPort[p] = true; } else noFreeB = true;
          }
        }
      });
      var hasPins = !!(m.ports.table && m.ports.table.io && m.ports.table.io.g);
      if (hasPins) { noDo = false; doOnA = []; noFreeB = false; tooMany = []; }
      if (noDo) warnings.push(m.label + " is a Class A master: a port can drive only one digital output (DO, on pin 4 instead of IO-Link). Two DO on one port need a Class B port (AL14 / AL15 X1 to X4, AL12, AL16).");
      if (doOnA.length) warnings.push(m.label + ": two digital outputs on one port need a Class B port (X1 to X4). X5 to X8 are Class A and take one DO: " + doOnA.join(", ") + ".");
      if (noFreeB) warnings.push(m.label + " has no free Class B port (X1 to X4) left for two digital outputs (DO+DO).");
      if (tooMany.length) warnings.push("A master port has only two signal pins (MP1 and MP2): " + tooMany.join(", ") + " has more than two signals.");
    });

    // what the ports of each module can do, from its datasheet: output-only and input-only ports, analog inputs and outputs, Ethernet modules
    function sigOf(k) { var u = splitDevLabel(k.label).pn.toUpperCase(); return /^(DI|DO|AI|AO)(\+(DI|DO|AI|AO))*$/.test(u) ? u.split("+") : null; }
    // the cable kind a device gets on a port (blue standard cable or black IO-Link) and the signals it needs from the port's pins
    function kindFor(k, dio) { return dio || k.splitInfo || (k.role === "sensor" && !(k.ports && k.ports.behind && k.ports.behind.length) && isStandardSensor(k.label)) ? "sio" : "io"; }
    function occSignals(k, kind) {
      var g = sigOf(k), out = [];
      if (k.role === "hub") return ["IOL"];
      if (g) out = g.slice();
      else if (k.splitInfo) {
        // what hangs on the splitter's sockets A and B: its own signals (a DO is a DO), a sensor is a standard input
        (k.behind || []).forEach(function (b) { var bg = sigOf(b); if (bg) out = out.concat(bg); else out.push("IN"); });
        while (out.length < 2 && !(k.behind || []).length) out.push("IN");
      }
      else out.push(kind === "io" ? "IOL" : "IN");
      // the devices that share the port (the second leg of a Y cable)
      (k.riders || []).forEach(function (r) { var rg = sigOf(r); if (rg) out = out.concat(rg); else out.push("IN"); });
      return out;
    }
    function groupPins(T, i) {
      var G = T && T.io && T.io.g, c = 0;
      if (!G) return null;
      for (var g = 0; g < G.length; g++) { c += G[g].n; if (i < c) return Object.keys(G[g].p).sort().map(function (key) { return G[g].p[key]; }); }
      return null;
    }
    masters.concat(placedHubs).forEach(function (P) {
      var T = P.ports.table;
      if (!T || !T.io) return;
      var fn = T.io.fn || "", ins = 0, outs = 0, ai = 0, ao = 0, other = 0, kidsHere = P.kids.filter(function (k) { return !k.loose; });
      kidsHere.forEach(function (k) {
        var sg = sigOf(k);
        if (!sg) { ins++; return; }
        sg.forEach(function (x) { if (x === "DI") ins++; else if (x === "DO") outs++; else if (x === "AI") ai++; else ao++; });
      });
      var canIn = fn ? (fn.match(/[IB]/g) || []).length : P.ports.io.length, canOut = fn ? (fn.match(/[OB]/g) || []).length : P.ports.io.length;
      if (fn && canIn === 0 && ins && T.t === "hub") warnings.push(P.label + " is an output module: it has no input ports, so " + ins + " sensor" + (ins === 1 ? "" : "s") + "/DI cannot be wired to it.");
      else if (T.t === "hub" && T.io.fn && canOut === 0 && outs) warnings.push(P.label + " is an input module: it has no outputs, so " + outs + " DO cannot be wired to it.");
      if (ai && !(T.cap && T.cap.ai)) warnings.push(P.label + " has no analog inputs, so " + ai + " AI cannot be wired to it. Use a hub with analog inputs (e.g. AL2605).");
      else if (ai && T.cap && ai > T.cap.ai) warnings.push(P.label + " has " + T.cap.ai + " analog inputs, but " + ai + " AI are wired to it.");
      if (ao && !(T.cap && T.cap.ao)) warnings.push(P.label + " has no analog outputs, so " + ao + " AO cannot be wired to it.");
      else if (ao && T.cap && ao > T.cap.ao) warnings.push(P.label + " has " + T.cap.ao + " analog outputs, but " + ao + " AO are wired to it.");
    });
    masters.forEach(function (m) {
      if (!m.ports.fbio) return;
      m.kids.forEach(function (k) {
        if (k.role === "hub") warnings.push(m.label + " is an Ethernet module with digital ports, not an IO-Link master. " + k.label + " needs an IO-Link master port.");
      });
    });
    masters.concat(placedHubs).forEach(function (P) {
      var spp = P.role === "hub" ? signalsPerPort(P.label) : 2;
      P.kids.forEach(function (k) {
        if (k.splitInfo && spp < 2) warnings.push(P.label + " carries one signal per " + (P.ports.io.length >= 16 ? "pin" : "port") + ", so the splitter " + k.label + " cannot give it two sensors.");
      });
    });

    // ports by function: a hub that needs Class B takes a Class B port (X1 to X4 of the AL14xx); on an Ethernet module with both output and input ports
    // (AL4202: X1 to X4 outputs, X5 to X8 inputs) the sensors go to the input ports and the DO to the output ports
    masters.forEach(function (m) {
      var T = m.ports.table;
      if (!T || !T.io) return;
      var n = m.ports.io.length, taken = {};
      m.kids.forEach(function (k) { if (k.portNo && k.portNo <= n) taken[k.portNo] = true; });
      (m._resv || []).forEach(function (q) { taken[q] = true; });
      function nextPort(ok) { for (var i = 1; i <= n; i++) if (!taken[i] && ok(i)) { taken[i] = true; return i; } return 0; }
      m.kids.forEach(function (k) {
        if (!needsClassB(k.label) || !T.io.cls) return;
        if (k.portNo) {
          if (!/[BX]/.test(T.io.cls[k.portNo - 1] || "")) {
            warnings.push(k.label + " needs a Class B master port, but X" + k.portNo + " on " + m.label + " is Class A. Use a Class B port (AL14xx X1 to X4, AL15xx, AL16xx).");
          }
          return;
        }
        var pb = nextPort(function (i) { return /[BX]/.test(T.io.cls[i - 1] || ""); });
        if (pb) k.portNo = pb;
      });
      // a device that needs more than one pin, or that needs a particular kind of pin, goes to a port whose pins fit (a Class B port has an output on
      // pin 2, a Class A port an input; an AL4202 has output ports and input ports)
      var mixed = !!(T.io.g && T.io.g.some(function (g) { return g.f !== T.io.g[0].f; }));
      if (T.io.g) {
        m.kids.forEach(function (k) {
          if (k.portNo || k.role === "hub") return;
          var sg = occSignals(k, kindFor(k, !!m.ports.fbio));
          if (sg.length < 2 && !mixed) return;
          var splitSku = k.splitInfo ? k.label : (k.yCable || "");
          var legDevs = k.splitInfo ? (k.behind || []).map(function (b) { return b.label; }) : (k.riders && k.riders.length ? [k.label, k.riders[0].label] : []);
          var pf = nextPort(function (i) {
            if (splitSku && ST[splitDevLabel(splitSku).pn.toUpperCase()] && legDevs.length >= 2) {
              return !evalSplitter(splitSku, m.label, i - 1, legDevs).fatal;
            }
            var pins = groupPins(T, i - 1);
            return !pins || fitSignals(sg, pins);
          });
          if (pf) k.portNo = pf;
        });
      }
    });

    // 3. layout -----------------------------------------------------
    function accDrop(n) {
      if (!n || !n.acc || !n.acc.length) return 0;
      var ah = 0; n.acc.forEach(function (k) { ah = Math.max(ah, k.h); });
      return 46 + ah + 20;
    }
    function accSpanW(n) {
      if (!n || !n.acc || !n.acc.length) return 0;
      var tw = 16 * (n.acc.length - 1);
      n.acc.forEach(function (k) { tw += Math.max(k.w, String(k.label || "").length * 9.5 + 16); });
      return tw;
    }
    var y = L.plcY;
    plcs.forEach(function (n) { n.x = L.leftX; n.y = y; y += n.h + accDrop(n) + 70; });
    var psuY = Math.max(400, y);
    psus.forEach(function (n) { n.x = L.leftX + 14; n.y = psuY; psuY += n.h + accDrop(n) + 60; });
    displays.forEach(function (n) { n.x = L.leftX; n.y = psuY; psuY += n.h + accDrop(n) + 60; });
    // source order follows port order: with a switch, the PSU goes above the controller when the
    // switch's power port is above its Ethernet port (the scorer decides)
    if (V.srcOrder === "psu-first" && plcs.length && psus.length) {
      var yy = L.plcY;
      psus.forEach(function (n) { n.y = yy; yy += n.h + 60; });
      plcs.forEach(function (n) { n.y = yy; yy += n.h + 70; });
    }

    // v2 "row": power supply and controller side by side, bottoms level, so their bottom ports connect with short cables under them
    // instead of one source wrapping around the other
    var rowEnd = 0;
    if ((V.srcOrder === "row" || V.srcOrder === "ctl-top") && plcs.length && psus.length) {
      var rx = L.leftX, rowBase = L.plcY + 150;
      // a controller (Ethernet port on its side) is higher than the supply (reading order: controller first), so the supply sits a little lower beside it; a
      // display, whose ports are at the bottom, has level bottoms
      var topLevel = plcs.every(function (n) { return !n.isCr; });
      psus.forEach(function (n) { n.x = rx; n.y = topLevel ? L.plcY + 70 : rowBase - n.h; rx += n.w + 70; });
      plcs.forEach(function (n) { n.x = rx; n.y = topLevel ? L.plcY : rowBase - n.h; rx += n.w + 70; });
      rowEnd = rx;
    }
    var swX = Math.max(L.leftX + 240, rowEnd), swRight = 0;
    // v2 "ctl-top": the controller (with the power supply beside it) is the top row and the switch sits below it, so the network reads top-down:
    // controller, switch, masters, sensors
    var swY0 = L.switchY;
    if (V.srcOrder === "ctl-top" && plcs.length && switches.length) {
      var pb = 0;
      if (!psus.length) { var pt = L.plcY; plcs.forEach(function (n) { n.y = pt; pt += n.h + 70; }); }
      plcs.forEach(function (n) { pb = Math.max(pb, n.y + n.h); });
      swY0 = pb + 60;
    }
    switches.forEach(function (n, i) {
      n.x = swX; n.y = swY0 + i * (n.h + 40);
      swRight = Math.max(swRight, n.x + n.w);
    });
    var cursor = switches.length ? swRight + 40 : L.startNoSwitch;

    // v2 "tiers" (the reading order of a drawing, top-down): row 1 the controller with the switches next to it (and the IoT gateway at the top right of the last
    // master); row 2 the power supply with the power distribution modules next to it; row 3 the IO-Link masters, to the right of the power column so the Ethernet
    // cable can run down beside it; then the hubs and sensors. A candidate like any other: it has to be at least as clean as the others (it gets TIER_BONUS).
    var tierOff = 0, tierApplied = false;
    if (V.srcOrder === "tiers" && plcs.length && !plcs.some(function (p) { return p.isCr; }) && masters.length) {
      tierApplied = true;
      var rx1 = L.leftX, r1b = 0;
      plcs.forEach(function (n) { var sw = Math.max(n.w, accSpanW(n)); n.x = rx1 + Math.round((sw - n.w) / 2); n.y = L.plcY; rx1 += sw + 70; r1b = Math.max(r1b, n.y + n.h + accDrop(n)); });
      var p0 = plcs[0], ethY = p0.ports.eth ? p0.y + p0.h * p0.ports.eth.y : p0.y + p0.h / 2;
      switches.forEach(function (n) {
        var wp = (n.ports.eth || []).filter(function (p) { return p.dir === "west"; })[0];
        var sw2 = Math.max(n.w, accSpanW(n));
        n.x = rx1 + Math.round((sw2 - n.w) / 2); n.y = Math.max(L.plcY - 20, Math.round(ethY - (wp ? n.h * wp.y : n.h / 2)));
        rx1 += sw2 + 70; r1b = Math.max(r1b, n.y + n.h + accDrop(n));
      });
      var r2y = r1b + 60, r2x = L.leftX + 14, r2b = r1b, hasRow2 = false;
      psus.forEach(function (n) { var pw2 = Math.max(n.w, accSpanW(n)); n.x = r2x + Math.round((pw2 - n.w) / 2); n.y = r2y; r2x += pw2 + 60; r2b = Math.max(r2b, n.y + n.h + accDrop(n)); hasRow2 = true; });
      pwrsplits.forEach(function (n) { var spw = Math.max(n.w, accSpanW(n)); n._tx = r2x + Math.round((spw - n.w) / 2); n._ty = r2y; r2x += spw + 60; r2b = Math.max(r2b, r2y + n.h + accDrop(n)); hasRow2 = true; });
      tierOff = Math.max(0, r2b + 70 - L.masterY);
      cursor = hasRow2 ? r2x - 20 : L.leftX;
    }

    function entrySouth(k) { return k.ports.entry && k.ports.entry.y > 0.5; }
    // a 14 pt bold part number is about 9.5 px per character; a slot never needs to be narrower than its label
    function labelW(d) { return String(d.label || "").length * 9.5 + 16; }
    // width one sensor slot needs, and the extra width of the second sensors that share its port
    function baseSlot(d) {
      var bw = 0;
      (d.behind || []).forEach(function (k) { bw += Math.max(k.w, labelW(k)) + 20; });
      var aw = 0;
      (d.acc || []).forEach(function (k) { aw += Math.max(k.w, labelW(k)) + 20; });
      return Math.max(L.minSlot, d.w + 30, labelW(d), bw + 20, aw + 20);
    }
    function riderW(d) { var w = 0; (d.riders || []).forEach(function (r) { w += baseSlot(r); }); return w; }
    // a sensor with the sensors that share its port, as one group under a hub
    function groupW(k) {
      var w = Math.max(k.w, labelW(k));
      (k.riders || []).forEach(function (r) { w += Math.max(r.w, labelW(r)) + 14; });
      // the sensors hanging on a splitter or adapter sit side by side under it
      var bw = 0;
      (k.behind || []).forEach(function (b) { bw += Math.max(b.w, labelW(b)) + 14; });
      return Math.max(w, bw - 14);
    }
    // width of one sensor column under a hub
    function kidW(h) {
      var m = 0;
      h._part.left.concat(h._part.right).forEach(function (k) { m = Math.max(m, groupW(k)); });
      return Math.max(84, m + 22);
    }
    // the sensors on one side of a hub: one row of equal columns, or two staggered tiers when there are many (an AL5121 has 16 pins)
    function hubCluster(list, h) {
      var n = list.length, kw = kidW(h);
      if (n <= 4) return { width: n * kw, c: list.map(function (_, i) { return (i + 0.5) * kw; }), tier: list.map(function () { return 0; }), tierH: 0 };
      var e = list.map(function (k) { return groupW(k) / 2 + 6; }), c = [];
      list.forEach(function (k, i) {
        if (i === 0) { c.push(e[0]); return; }
        var v = c[i - 1] + Math.max(48, Math.max(e[i - 1], e[i]) + 10);
        if (i > 1) v = Math.max(v, c[i - 2] + e[i - 2] + e[i] + 8);
        c.push(v);
      });
      var mh = 0;
      list.forEach(function (k) { mh = Math.max(mh, k.h); });
      return { width: c[n - 1] + e[n - 1] + 6, c: c, tier: list.map(function (_, i) { return i % 2; }), tierH: mh + 44 + 12 * Math.floor(n / 2) };
    }
    // v2 side layout: a hub whose sensors hang well below its neighbours does not reserve their width, so the sensor cluster tucks under the neighbours
    var shareHub = false, plainMaxH = 0;
    function hubShares(d) { return shareHub && d.role === "hub" && d._part && d.h + L.kidGap - 10 >= plainMaxH + 30; }
    function slotW(d) {
      if (hubShares(d)) return Math.max(L.minSlot, d.w + 72);
      if (d.role === "hub" && d._part) {
        return Math.max(L.minSlot, hubCluster(d._part.left, d).width + 36 + d.w + 36 + hubCluster(d._part.right, d).width);
      }
      return baseSlot(d) + riderW(d);
    }

    // splits the kids of a parent into top / left / right groups and assigns ports.
    // For masters (useV) the variant decides where hubs go, how sensors split left/right and whether
    // bottom-connector sensors use the top row.
    function partition(P, allowTop, useV) {
      // sensors with a port number of their own: each goes to its socket, the rest fill the free sockets in order
      if (P.role === "master" && P.kids.some(function (k) { return k.portNo; })) {
        var ioP = P.ports.io, usedIdx = {}, entries = [];
        (P._resv || []).forEach(function (q) { usedIdx[q - 1] = true; });
        P.kids.forEach(function (k) { if (k.portNo) { usedIdx[k.portNo - 1] = true; entries.push({ k: k, port: ioP[k.portNo - 1] }); } });
        var nextIdx = 0;
        P.kids.forEach(function (k) {
          if (k.portNo) return;
          while (usedIdx[nextIdx]) nextIdx++;
          usedIdx[nextIdx] = true;
          entries.push({ k: k, port: ioP[nextIdx] });
        });
        var wE = entries.filter(function (e) { return e.port && e.port.dir === "west"; }).sort(function (a, b) { return a.port.y - b.port.y; });
        var eE = entries.filter(function (e) { return e.port && e.port.dir === "east"; }).sort(function (a, b) { return b.port.y - a.port.y; });
        return {
          east: eE.map(function (e) { return e.port; }).reverse(), west: wE.map(function (e) { return e.port; }), top: [],
          left: wE.map(function (e) { return e.k; }), right: eE.map(function (e) { return e.k; })
        };
      }
      // a port kept for a supply's IO-Link socket takes no device
      var ioFree = P.ports.io.filter(function (p, i) { return !(P._resv && P._resv.indexOf(i + 1) >= 0); });
      var east = ioFree.filter(function (p) { return p.dir === "east"; }).sort(function (a, b) { return a.y - b.y; });
      var west = ioFree.filter(function (p) { return p.dir === "west"; }).sort(function (a, b) { return a.y - b.y; });
      var top = [], bottom = [];
      var topOk = allowTop && !(useV && V.topRow === false);
      P.kids.forEach(function (k) {
        if (topOk && k.role !== "hub" && entrySouth(k) && !(k.riders && k.riders.length) && top.length < east.length) top.push(k);
        else bottom.push(k);
      });
      var nb = bottom.length;
      var wide = bottom.filter(function (k) { return k.role === "hub"; });
      var narrow = bottom.filter(function (k) { return k.role !== "hub"; });
      var eastLeft = east.length - top.length;
      var split = useV && V.split || "balanced";
      var kLeft = split === "right" ? Math.floor(narrow.length / 3) : split === "left" ? Math.ceil(narrow.length * 2 / 3) : Math.floor(nb / 2);
      kLeft = Math.min(west.length, narrow.length, kLeft);
      var leftList, rightList;
      if (useV && V.hubSide === "left") {
        leftList = wide.concat(narrow.slice(0, kLeft));
        rightList = narrow.slice(kLeft);
      } else {
        // wide items (hubs with their own sensors) default to the right, so the master stays close to the controller
        leftList = narrow.slice(0, kLeft);
        rightList = wide.concat(narrow.slice(kLeft));
      }
      // port capacity on each side
      while (rightList.length > eastLeft && leftList.length < west.length) leftList.push(rightList.pop());
      while (leftList.length > west.length && rightList.length < eastLeft) rightList.unshift(leftList.shift());
      return { east: east, west: west, top: top, left: leftList, right: rightList };
    }

    var blocks = [];
    var maxX = 0, maxY = 0, topMin = L.topRowBottom - 100;

    // hub kids are split into a left and a right cluster that flank the hub
    hubs.forEach(function (h) { if (h.parent || h._solo) h._part = partition(h, false); });
    // v2 "side" layout: plain sensors beside the master (not below it) hang just under their own port instead of in one row below the master
    var sideY = null;
    function placeIn(d, slotStart, sw, rowY) {
      if (d.role === "hub" && d._part && !hubShares(d)) {
        d.x = Math.round(slotStart + hubCluster(d._part.left, d).width + 36);
      } else if (d.riders && d.riders.length) {
        d.x = Math.round(slotStart + baseSlot(d) / 2 - d.w / 2);
      } else {
        d.x = Math.round(slotStart + sw / 2 - d.w / 2);
      }
      d.y = sideY && sideY[d.id] != null ? sideY[d.id] : rowY;
      if (d.role !== "hub" && d.riders && d.riders.length) {
        var rx = slotStart + baseSlot(d);
        d.riders.forEach(function (r) { var rs = baseSlot(r); r.x = Math.round(rx + rs / 2 - r.w / 2); r.y = d.y; rx += rs; });
      }
    }

    // v2: a run of plain sensors (hubs, adapters and accessories keep their own slot) can be staggered into two tiers: every second
    // sensor sits one tier lower, so neighbouring labels share a column and the row needs about half the width
    var minRun = V.stagger === 2 ? 2 : 3;
    function isWide(d) { return d.role === "hub" || !!(d.behind && d.behind.length) || !!(d.acc && d.acc.length) || !!(d.riders && d.riders.length); }
    function segments(list) {
      var segs = [], i = 0;
      while (i < list.length) {
        var j = i;
        if (V.stagger && !isWide(list[i])) { while (j < list.length && !isWide(list[j])) j++; }
        if (j - i >= minRun) { segs.push({ items: list.slice(i, j), stag: true }); i = j; }
        else { segs.push({ items: [list[i]], stag: false }); i++; }
      }
      return segs;
    }
    function stagLayout(items) {
      var e = items.map(function (d) { return Math.max(d.w, labelW(d)) / 2; }), c = [];
      items.forEach(function (d, i) {
        if (i === 0) { c.push(e[0]); return; }
        var v = c[i - 1] + Math.max(42, Math.max(e[i - 1], e[i]) + 12);
        if (i > 1) v = Math.max(v, c[i - 2] + e[i - 2] + e[i] + 10);
        c.push(v);
      });
      var upperH = 0;
      items.forEach(function (d, i) { if (i % 2 === 0) upperH = Math.max(upperH, d.h); });
      return { c: c, width: c[c.length - 1] + e[e.length - 1] + 6, tier: upperH + 44 + 12 * Math.floor(items.length / 2) };
    }
    function listWidth(list) {
      var w = 0;
      segments(list).forEach(function (s) { w += s.stag ? stagLayout(s.items).width : slotW(s.items[0]); });
      return w;
    }
    function placeList(list, start, rowY) {
      var x = start;
      segments(list).forEach(function (s) {
        if (s.stag) {
          var sl = stagLayout(s.items);
          s.items.forEach(function (d, i) { d.x = Math.round(x + sl.c[i] - d.w / 2); d.y = rowY + (i % 2 ? sl.tier : 0); });
          x += sl.width;
        } else {
          var sw = slotW(s.items[0]);
          placeIn(s.items[0], x, sw, rowY);
          x += sw;
        }
      });
      return x;
    }

    var stackRows = !!V.stack && masters.length > 1;
    var perRow = stackRows ? Math.ceil(masters.length / 2) : masters.length;
    var startCursor = cursor, rowOff = tierOff, rowBottom = 0, maxEnd = 0;
    function bottomOf(d) {
      var b = d.y + d.h;
      if (d.behind && d.behind.length) { var bh = 0; d.behind.forEach(function (k) { bh = Math.max(bh, k.h); }); b += 70 + bh; }
      if (d.acc && d.acc.length) { var ah = 0; d.acc.forEach(function (k) { ah = Math.max(ah, k.h); }); b = Math.max(b, d.y + d.h + 46 + ah); }
      return b;
    }

    function putHubKids(h) {
      var kidY = h.y + h.h + Math.max(L.kidGap, accDrop(h)), hp = h._part;
      function putCluster(list, start, cl) {
        list.forEach(function (k, i) {
          var cy = kidY + (cl.tier[i] ? cl.tierH : 0), kwid = Math.max(k.w, labelW(k)), x0 = start + cl.c[i] - groupW(k) / 2;
          k.x = Math.round(x0 + kwid / 2 - k.w / 2); k.y = cy;
          var rx = x0 + kwid;
          (k.riders || []).forEach(function (r) { var rw = Math.max(r.w, labelW(r)); r.x = Math.round(rx + 14 + rw / 2 - r.w / 2); r.y = cy; rx += rw + 14; });
        });
      }
      var cL = hubCluster(hp.left, h), cR = hubCluster(hp.right, h);
      putCluster(hp.left, h.x - 36 - cL.width, cL);
      putCluster(hp.right, h.x + h.w + 36, cR);
    }

    masters.forEach(function (m, mi) {
      var part = partition(m, true, true);
      // stacked layout: the masters wrap into a second row below the first, so the drawing is closer to a slide shape
      if (stackRows && mi > 0 && mi % perRow === 0) {
        var topH = 0;
        part.top.forEach(function (k) { topH = Math.max(topH, k.h); });
        cursor = startCursor;
        rowOff = Math.max(rowBottom + 60 + topH - L.topRowBottom, rowBottom + 70 - L.masterY);
        m._newRow = true; m._rowGapY = Math.round(rowBottom + 25);
        rowBottom = 0;
      }
      shareHub = !!V.side && !V.stagger;
      plainMaxH = 0;
      part.left.concat(part.right).forEach(function (d) {
        if (d.role === "hub") return;
        var hgt = d.h;
        if (d.behind && d.behind.length) { var bh = 0; d.behind.forEach(function (k) { bh = Math.max(bh, k.h); }); hgt += 70 + bh; }
        if (d.acc && d.acc.length) { var ah = 0; d.acc.forEach(function (k) { ah = Math.max(ah, k.h); }); hgt = Math.max(hgt, d.h + 46 + ah); }
        plainMaxH = Math.max(plainMaxH, hgt);
      });
      var leftW = listWidth(part.left);
      // a hub next to the master may hang its inner sensor cluster under the master: that space is empty, because the sensors
      // sit lower than the hub body
      var lastL = part.left[part.left.length - 1], firstR = part.right[0];
      var overL = lastL && lastL.role === "hub" && lastL._part ? Math.min(hubCluster(lastL._part.right, lastL).width, m.w + 30) : 0;
      var overR = firstR && firstR.role === "hub" && firstR._part ? Math.min(hubCluster(firstR._part.left, firstR).width, m.w + 30) : 0;
      // v2: a hub that is the last item left of the master sits right under the master, the master centred over the hub, instead of the master standing to the
      // right of the hub's whole width, sensors and all. Anything on the master's right side then starts beyond the hub's right cluster, so it cannot collide.
      var overHub = null;
      if (lastL && lastL.role === "hub" && lastL._part && !V.side && !shareHub && !(m.acc && m.acc.length)) {
        var hcR = hubCluster(lastL._part.right, lastL).width;
        overHub = lastL;
        overL = Math.round(m.w / 2 + lastL.w / 2 + 76 + hcR);
      }
      m.x = cursor + leftW + 70 - overL;
      m.y = L.masterY + rowOff;
      var rowY = m.y + m.h + Math.max(L.rowGap, accDrop(m));
      sideY = null;
      if (V.side && !V.stagger) {
        sideY = {};
        var rp = part.east.slice(part.top.length), nR0 = part.right.length;
        var raise = function (k, port) {
          if (!port || isWide(k) || entrySouth(k)) return;
          var y = Math.round(m.y + m.h * port.y + L.sideClear);
          if (y < rowY) sideY[k.id] = y;
        };
        part.left.forEach(function (k, i) { raise(k, part.west[i]); });
        part.right.forEach(function (k, i) { raise(k, rp[nR0 - 1 - i]); });
      }

      part.top.forEach(function (k, i) {
        k.x = m.x + m.w + 100 + i * L.sensorGap + Math.round((80 - k.w) / 2);
        k.y = L.topRowBottom + rowOff - k.h;
        if (!rowOff) topMin = Math.min(topMin, k.y);
      });
      placeList(part.left, m.x - 40 + overL - leftW, rowY);
      var rStart = m.x + m.w + 30 - overR;
      if (overHub && part.right.length) rStart = Math.max(rStart, overHub.x + overHub.w + 36 + hcR + 30);
      var rx = placeList(part.right, rStart, rowY);
      var end = Math.max(m.x + m.w + 60, rx, overHub ? overHub.x + overHub.w + 36 + hubCluster(overHub._part.right, overHub).width : 0,
        part.top.length ? m.x + m.w + 100 + part.top.length * L.sensorGap : 0);
      m._part = part;

      // hubs: sensors sit in two clusters on either side of the hub, one row below it
      part.left.concat(part.right).forEach(function (h) {
        if (h.role !== "hub" || !h._part) return;
        putHubKids(h);
      });
      blocks.push({ master: m, end: end });
      rowBottom = Math.max(rowBottom, bottomOf(m) + 30);
      part.left.concat(part.right).forEach(function (d) {
        rowBottom = Math.max(rowBottom, bottomOf(d) + 30);
        (d._part ? d._part.left.concat(d._part.right) : []).forEach(function (k) { rowBottom = Math.max(rowBottom, bottomOf(k) + 30); });
      });
      maxEnd = Math.max(maxEnd, end);
      cursor = end + 40;
    });

    // hubs with no IO-Link master in the system: each stands alone with its sensors in the master row
    soloHubs.forEach(function (h) {
      var hp = h._part, cL = hubCluster(hp.left, h), cR = hubCluster(hp.right, h);
      h.x = Math.round(cursor + cL.width + 36); h.y = L.masterY + tierOff;
      putHubKids(h);
      var end = h.x + h.w + 36 + cR.width;
      (hp.left.concat(hp.right)).forEach(function (k) { rowBottom = Math.max(rowBottom, bottomOf(k) + 30); });
      maxEnd = Math.max(maxEnd, end);
      cursor = end + 40;
    });

    // devices that could not be placed
    var ux = Math.max(cursor, maxEnd + 50);
    unplaced.concat(looseAcc).forEach(function (u) {
      u.x = ux; u.y = L.masterY + tierOff + 40; ux += Math.max(130, u.w + 30);
      (u.riders || []).forEach(function (r) { r.x = ux; r.y = u.y; ux += Math.max(130, r.w + 30); });
    });
    if (!masters.length && !unplaced.length) { /* nothing to place */ }

    // sensors behind an adapter sit directly below it
    nodes.forEach(function (a) {
      if (!a.behind || !a.behind.length) return;
      // each sensor gets room for its own part number, so neighbouring labels do not run together
      var total = 0;
      a.behind.forEach(function (k) { total += Math.max(k.w, labelW(k)) + 14; });
      total -= 14;
      var bx = a.x + a.w / 2 - total / 2;
      a.behind.forEach(function (k) {
        var cw = Math.max(k.w, labelW(k));
        k.x = Math.round(bx + (cw - k.w) / 2); k.y = Math.round(a.y + a.h + 70);
        bx += cw + 14;
      });
    });

    function placeAccOf(a) {
      if (!a.acc || !a.acc.length || a.x == null || a.y == null) return;
      var total = 0;
      a.acc.forEach(function (k) { total += Math.max(k.w, labelW(k)); });
      total += 16 * (a.acc.length - 1);
      var ax = a.x + a.w / 2 - total / 2;
      a.acc.forEach(function (k) {
        var cw = Math.max(k.w, labelW(k));
        k.x = Math.round(ax + (cw - k.w) / 2); k.y = Math.round(a.y + a.h + 46);
        ax += cw + 16;
      });
    }
    // initial placement for sensor/master/hub accessories (re-run after source/gateway/pwrsplit shifts so non-sensor accessories track their parent)
    nodes.forEach(placeAccOf);

    // IoT gateways (AE21xx / AE24xx) sit to the right of the IO-Link masters and connect to a master's IoT port.
    // A master without an IoT port takes the gateway on its right-hand fieldbus Ethernet port instead.
    // The master nearest to the gateways (the last one) is preferred, so the cable stays short.
    var iotUsed = {}, gx = ux + 20;
    // IoT-only masters (AL1352) daisy-chain: the second IoT port of one goes to the first IoT port of the next
    var iotChain = [];
    for (var ci = 1; ci < masters.length; ci++) {
      var pmI = masters[ci - 1], cmI = masters[ci];
      if (!(pmI.ports.iotOnly && cmI.ports.iotOnly)) continue;
      iotChain.push({ from: pmI, fp: pmI.ports.iot[1], to: cmI, tp: cmI.ports.iot[0] });
      iotUsed[pmI.id + ":" + pmI.ports.iot[1].x + ":" + pmI.ports.iot[1].y] = true;
      iotUsed[cmI.id + ":" + cmI.ports.iot[0].x + ":" + cmI.ports.iot[0].y] = true;
    }
    gateways.forEach(function (g) {
      g._tm = null; g._tp = null;
      if (!g.ports.eth) return;
      for (var gi = masters.length - 1; gi >= 0 && !g._tm; gi--) {
        var c = masters[gi], free = (c.ports.iot || []).filter(function (p) { return !iotUsed[c.id + ":" + p.x + ":" + p.y]; });
        free.sort(function (a, b) { return (a.dir === "east" ? 0 : 1) - (b.dir === "east" ? 0 : 1); });
        if (free.length) { g._tm = c; g._tp = free[0]; iotUsed[c.id + ":" + free[0].x + ":" + free[0].y] = true; }
      }
      var lastM = masters[masters.length - 1];
      if (!g._tm && lastM && lastM.ports.ethOut && !iotUsed[lastM.id + ":out"]) {
        g._tm = lastM; g._tp = lastM.ports.ethOut; iotUsed[lastM.id + ":out"] = true;
      }
      g.x = gx; g.y = tierApplied ? L.plcY : L.masterY;
      gx += g.w + 60;
    });

    // 3b. bring the controllers, switches and power supplies next to the first master instead of leaving
    // them in a far-left column (the master is pushed right by everything hanging below-left of it)
    var srcShift = 0;
    // tiers: rows 1 and 2 (controller, switches, supply, modules) slide right until they stand just left of the first master, so the Ethernet and 24 V cables
    // do not cross the page when the master sits far right (over a wide hub)
    if (tierApplied) {
      var tm0 = masters.filter(function (m) { return m.ports.ethIn; })[0] || masters[0];
      var tRight = 0, tSrc = plcs.concat(psus, switches);
      tSrc.forEach(function (n) { tRight = Math.max(tRight, n.x + n.w); });
      pwrsplits.forEach(function (n) { if (n._tx != null) tRight = Math.max(tRight, n._tx + n.w); });
      var tShift = Math.round(tm0.x - Math.max(90, 60 + 10 * (tm0._part ? tm0._part.left.length : 0)) - tRight);
      if (tShift > 0) {
        tSrc.forEach(function (n) { n.x += tShift; });
        pwrsplits.forEach(function (n) { if (n._tx != null) n._tx += tShift; });
        srcShift = tShift;
      }
    }
    if (masters.length && V.sources !== "column" && !tierApplied) {
      var m0 = masters.filter(function (m) { return m.ports.ethIn; })[0] || masters[0];
      var srcNodes = plcs.concat(psus, switches);
      var lead = V.srcOrder !== "row" && V.srcOrder !== "ctl-top" && !switches.length && plcs[0] && !plcs[0].isCr && plcs[0].ports.eth && plcs[0].ports.eth.dir === "east" ? plcs[0] : null;
      if (lead && m0.ports.ethIn) {
        // controller level with the master's Ethernet port (straight cable), power supply right beside it
        var ethY0 = m0.y + m0.h * m0.ports.ethIn.y;
        var dy = Math.max(0, Math.round(ethY0 - lead.h * lead.ports.eth.y - lead.y));
        plcs.forEach(function (p) { p.y += dy; });
        var px = lead.x + lead.w + 50, pwrY0 = m0.ports.pwrIn ? m0.y + m0.h * m0.ports.pwrIn.y : ethY0 + 30;
        // The controller comes before the power supply in the reading order (top-down: controller, switch, masters, sensors; the supply beside or under the
        // controller), so the supply goes directly under it, level with the master's power socket, and its 24 V cable no longer crosses the Ethernet cable.
        // The "psu-first" variant keeps the old placement, above the controller, for masters whose power socket is above the Ethernet socket.
        if (V.srcOrder === "psu-first") {
          var topY = lead.y - 50;
          psus.forEach(function (p) { topY -= p.h + 40; });
          if (topY < 30) { var dn = 30 - topY; plcs.forEach(function (p) { p.y += dn; }); topY = 30; }
          psus.forEach(function (p) { p.x = lead.x + 14; p.y = Math.round(topY); topY += p.h + 40; });
        } else {
          var underY = lead.y + lead.h + 50;
          psus.forEach(function (p) { p.x = lead.x + 14; p.y = Math.round(underY); underY += p.h + 40; });
        }
      }
      var srcRight = 0;
      srcNodes.forEach(function (n) { srcRight = Math.max(srcRight, n.x + n.w); });
      var nLeft = m0._part ? m0._part.left.length : 0;
      var wantGap = Math.max(90, 60 + 10 * nLeft);
      srcShift = Math.round(m0.x - wantGap - srcRight);
      if (srcShift > 0) srcNodes.forEach(function (n) { n.x += srcShift; });
      else {
        // the sources are wider than the room left of the first master (a wide supply such as the DN4217 and no sensors on the master's left): the master side
        // moves right instead, so the 24 V and Ethernet cables can rise between the two columns rather than loop round the supply
        var lack = -srcShift, srcSet = {};
        srcNodes.concat(displays).forEach(function (n) { srcSet[n.id] = true; });
        var m0Hub = (m0.kids || []).some(function (k) { return k.role === "hub"; });
        if (lack > 0 && nLeft === 0 && !pwrsplits.length && !m0Hub) nodes.forEach(function (n) { if (!srcSet[n.id] && n.role !== "pwrsplit" && n.x != null) n.x += lack; });
        srcShift = 0;
      }
    }

    // The outputs of a power splitter / distributor are handed to the devices it feeds by where they sit: a device east of it gets an output on its east side, a
    // device west of it one on its west side, in top-to-bottom order so that the cables cannot cross. An output leaves its side, so a cable that has to turn back
    // round the module (a west output to a device in the east) and one that has to approach a socket from the wrong side are loops: they cost extra.
    // targets: [{x, y, dir}] the absolute position and facing of each socket to be fed. Returns {cost, map} (map[k] = index of the output for target k).
    function assignOuts(sp, gx, gy, targets) {
      var LOOP = 2 * sp.w + 160;
      var outs = sp.ports.outs.map(function (o, i) { return { i: i, x: gx + sp.w * o.x, y: gy + sp.h * o.y, dir: o.dir }; });
      var mid = gx + sp.w / 2, byY = function (a, b) { return a.y - b.y; };
      var left = outs.filter(function (o) { return o.x < mid; }).sort(byY), right = outs.filter(function (o) { return o.x >= mid; }).sort(byY);
      var ts = targets.map(function (t, k) { return { k: k, x: t.x, y: t.y, dir: t.dir, w: t.w || 0, h: t.h || 0 }; });
      var east = ts.filter(function (t) { return t.x >= mid; }), west = ts.filter(function (t) { return t.x < mid; });
      function moveFirst(from, to, pick) { var b = 0; from.forEach(function (t, i) { if (pick(t, from[b])) b = i; }); to.push(from.splice(b, 1)[0]); }
      while (east.length > right.length && west.length < left.length) moveFirst(east, west, function (a, b) { return a.x < b.x; });
      while (west.length > left.length && east.length < right.length) moveFirst(west, east, function (a, b) { return a.x > b.x; });
      var map = [], cost = 0;
      [[east, right], [west, left]].forEach(function (g) {
        var ts2 = g[0].sort(byY), os = g[1], ptr = 0;
        ts2.forEach(function (t, j) {
          // the output nearest in height, but never one before the previous: that keeps the order, so no crossing
          var lastOk = os.length - (ts2.length - j), bi = -1, bd = Infinity;
          for (var q = ptr; q <= Math.max(lastOk, ptr) && q < os.length; q++) { var dd = Math.abs(os[q].y - t.y); if (dd < bd) { bd = dd; bi = q; } }
          if (bi < 0) bi = Math.min(ptr, os.length - 1);
          ptr = bi + 1;
          var o = os[bi];
          map[t.k] = o.i;
          cost += Math.abs(o.x - t.x) + Math.abs(o.y - t.y);
          if ((o.dir === "west" && t.x > o.x - 6) || (o.dir === "east" && t.x < o.x + 6)) cost += LOOP;
          // a cable that has to reach a socket from the wrong side goes round the whole device it is on
          if ((t.dir === "west" && o.x > t.x - 6) || (t.dir === "east" && o.x < t.x + 6)) cost += t.w + t.h + 200;
        });
      });
      return { cost: cost, map: map };
    }
    // the coding of the socket a device is powered on (its 24 V input, a hub's AUX socket), when its datasheet table gives one
    function feedCoding(n) {
      var tt = n && tableFor(n.label), s = tt && (n.role === "hub" ? tt.aux : tt.pin);
      return s && s.c && s.c !== "?" && s.c !== "terminal" ? s.c : null;
    }
    // assignOuts for a splitter that also has a pass-through socket: the first device with the pass-through's coding takes it, the others share the drops.
    // codes[k] is the coding of target k (or null). A target that gets no output has no entry in map.
    function assignCoded(sp, gx, gy, targets, codes) {
      var outs = sp.ports.outs, ti = -1;
      outs.forEach(function (o, i) { if (o.thru) ti = i; });
      if (ti < 0) return assignOuts(sp, gx, gy, targets);
      var map = [], cost = 0, rest = [], restK = [], used = false, dropC = (outs.filter(function (o) { return !o.thru; })[0] || {}).c;
      targets.forEach(function (t, k) {
        if (!used && codes[k] && codes[k] === outs[ti].c) {
          used = true; map[k] = ti;
          cost += Math.abs(gx + sp.w * outs[ti].x - t.x) + Math.abs(gy + sp.h * outs[ti].y - t.y);
        } else if (codes[k] && codes[k] === outs[ti].c && dropC && dropC !== codes[k]) {
          // a second device of the pass-through's coding does not fit a drop: it stays on the supply (no adapter cable needed)
        } else { rest.push(t); restK.push(k); }
      });
      var drops = [];
      outs.forEach(function (o, i) { if (i !== ti) drops.push(i); });
      var r = assignOuts({ w: sp.w, h: sp.h, ports: { outs: drops.map(function (i) { return outs[i]; }) } }, gx, gy, rest.slice(0, drops.length));
      r.map.forEach(function (j, q) { map[restK[q]] = drops[j]; });
      return { cost: cost + r.cost, map: map };
    }

    // Sync accessories on shifted PLCs, switches, PSUs, displays and gateways BEFORE power splitters pick a free spot so accessories act as obstacles
    plcs.concat(psus, switches, displays, gateways).forEach(placeAccOf);

    // power splitters sit where the cable from the supply and the cables to the devices it will feed are shortest
    pwrsplits.forEach(function (sp, si) {
      if (tierApplied && sp._tx != null) { sp.x = sp._tx; sp.y = sp._ty; return; }
      var psu = psus.length ? psus[si % psus.length] : null;
      if (!psu) { sp.x = 40; sp.y = 40; return; }
      // the devices the supply powers directly, in the order the cables are made: the masters that are not chained from the one before, switches, controllers /
      // displays / gateways, then the AUX sockets of the hubs
      var feeds = [];
      masters.forEach(function (m, mi) {
        if (!m.ports.pwrIn) return;
        var prev = masters[mi - 1], tp = prev && prev.ports.table, tm = m.ports.table;
        var cp = tp && tp.pout && tp.pout.c, cm = tm && tm.pin && tm.pin.c;
        var chained = !!(mi > 0 && prev.ports.pwrOut && !m.pwrVia && !(cp && cm && cp !== "?" && cm !== "?" && cp !== cm));
        if (!chained) feeds.push({ n: m, p: m.ports.pwrIn });
      });
      switches.forEach(function (s) { if (s.ports.pwrIn) feeds.push({ n: s, p: s.ports.pwrIn }); });
      plcs.concat(displays, gateways).forEach(function (d) { if (d.isCr && d.ports.pwr) feeds.push({ n: d, p: d.ports.pwr }); });
      hubs.forEach(function (h) { if ((h.parent || h._solo) && h.ports.aux) feeds.push({ n: h, p: h.ports.aux }); });
      // devices the user put under this distributor decide it; otherwise it takes the first devices the supply would have powered
      var under = nodes.filter(function (o) { return o.pwrVia === sp.id; });
      if (under.length) feeds = under.map(function (o) { return { n: o, p: o.ports.pwrIn || o.ports.pwr || o.ports.aux }; }).filter(function (f) { return f.p; });
      feeds = feeds.slice(0, sp.ports.outs.length);
      var po = psu.ports.outs[0], from = { x: psu.x + psu.w * po.x, y: psu.y + psu.h * po.y };
      var tos = feeds.map(function (f) { return { x: f.n.x + f.n.w * f.p.x, y: f.n.y + f.n.h * f.p.y, dir: f.p.dir, w: f.n.w, h: f.n.h }; });
      var tosC = feeds.map(function (f) { return feedCoding(f.n); });
      var best = null, bestCost = Infinity, top = [];
      // only the area round the supply and the devices it feeds is searched, and a candidate whose plain distances already cost more than the best so far is skipped
      var bx0 = from.x, bx1 = from.x, by0 = from.y, by1 = from.y;
      tos.forEach(function (q) { bx0 = Math.min(bx0, q.x); bx1 = Math.max(bx1, q.x); by0 = Math.min(by0, q.y); by1 = Math.max(by1, q.y); });
      var gxMin = Math.max(20, Math.floor((bx0 - 260) / 20) * 20), gxMax = Math.min(1600, bx1 + 260), gyMin = Math.max(100, Math.floor((by0 - 260) / 20) * 20), gyMax = Math.min(700, by1 + 260);
      var slack = tos.length * (sp.w + sp.h);
      // The module never sits in the row of the masters, between two of them: that is where their Ethernet and IO-Link cables run, so every cable to it would
      // cross them. It goes left of the first master (the column of the sources), or above or below the row.
      var rowX0 = Infinity, rowY0 = Infinity, rowY1 = -Infinity;
      masters.forEach(function (m) { rowX0 = Math.min(rowX0, m.x); rowY0 = Math.min(rowY0, m.y); rowY1 = Math.max(rowY1, m.y + m.h); });
      for (var gy = gyMin; gy < gyMax; gy += 20) {
        for (var gx = gxMin; gx < gxMax; gx += 20) {
          if (masters.length && gx + sp.w + 40 > rowX0 && gy < rowY1 + 40 && gy + sp.h > rowY0 - 40) continue;
          var cx = gx + sp.w / 2, cy = gy + sp.h / 2, cost = Math.abs(cx - from.x) + Math.abs(cy - from.y), plain = cost;
          tos.forEach(function (q) { plain += Math.abs(cx - q.x) + Math.abs(cy - q.y); });
          if (top.length >= 40 && plain - slack >= top[top.length - 1].cost) continue;
          var blocked = nodes.some(function (o) {
            return o !== sp && o.x != null && !(o.role === "pwrsplit") && gx - 30 < o.x + o.w && o.x - 30 < gx + sp.w && gy - 40 < o.y + o.h && o.y - 40 < gy + sp.h;
          });
          if (blocked) continue;
          if (sp.ports.inP && sp.ports.inP.dir === "west" && from.x > gx + sp.w * sp.ports.inP.x) cost += 2 * sp.w + 160;
          cost += assignCoded(sp, gx, gy, tos, tosC).cost;
          if (top.length < 40 || cost < top[top.length - 1].cost) {
            top.push({ x: gx, y: gy, cost: cost }); top.sort(function (a, b) { return a.cost - b.cost; });
            if (top.length > 40) top.pop();
          }
        }
      }
      // the planner tries the best position and the best ones that are clearly elsewhere (V.pm = 0, 1, 2 ...): which is cleanest depends on the cables that
      // then have to be routed round it, so it is decided on the finished drawings, by their score
      var picks = [];
      top.forEach(function (c) { if (picks.length < 4 && picks.every(function (q) { return Math.abs(q.x - c.x) >= 140 || Math.abs(q.y - c.y) >= 140; })) picks.push(c); });
      best = picks[Math.min(V.pm || 0, picks.length - 1)] ? [picks[Math.min(V.pm || 0, picks.length - 1)].x, picks[Math.min(V.pm || 0, picks.length - 1)].y] : null;
      sp.x = best ? best[0] : 40; sp.y = best ? best[1] : 40;
    });

    // Re-sync accessories onto final parent coordinates (switches, PLCs, PSUs, gateways, and power splitters move in 3b / pwrsplit search)
    nodes.forEach(placeAccOf);

    nodes.forEach(function (n) {
      if (n.x == null) n.x = 0;
      if (n.y == null) n.y = 0;
    });
    // v2: the sources were moved right to sit above the first master's left sensors, which leaves the top-left corner empty.
    // Slide the whole drawing left so its leftmost device is at the margin.
    var minX = Infinity;
    nodes.forEach(function (n) { minX = Math.min(minX, n.x); });
    var gShift = minX > L.leftX ? Math.round(minX - L.leftX) : 0;
    nodes.forEach(function (n) {
      n.x -= gShift;
      maxX = Math.max(maxX, n.x + n.w); maxY = Math.max(maxY, n.y + n.h);
    });

    // wire in place: which port of master / hub P each of its devices goes on, for devices that stay where the user drew them. Returns a partition in the
    // form ioCables reads (every device in "left", its port at the same index in "west"). Ports the user chose stay; the others are matched so the cables are
    // as short as possible (exact, over all matchings), then pairs are swapped while that removes crossings. A port must suit the device (Class B for a hub
    // that needs it, the pins of the port for the signals, two DO only on X1 to X4 of an AL14 / AL15) when any such port is free.
    function keepAssign(P, dio) {
      var ports = P.ports.io, n = ports.length, T = P.ports.table, cls = T && T.io && T.io.cls, hasPins = !!(T && T.io && T.io.g);
      var lab = String(P.label).toUpperCase(), splitAB = /^AL1[45]\w\w$/.test(lab) && n === 8;
      var taken = {}, fixed = [], loose = [];
      (P._resv || []).forEach(function (q) { taken[q - 1] = true; });
      P.kids.forEach(function (k) {
        var u = P.role === "master" ? k._userPort : null;
        if (u && u <= n && !taken[u - 1]) { taken[u - 1] = true; fixed.push({ k: k, i: u - 1 }); } else loose.push(k);
      });
      var open = [];
      for (var i = 0; i < n; i++) if (!taken[i]) open.push(i);
      function suits(k, i) {
        if (needsClassB(k.label) && cls && !/[BX]/.test(cls[i] || "")) return false;
        if (hasPins) { var pins = groupPins(T, i); return !pins || fitSignals(occSignals(k, kindFor(k, dio)), pins); }
        var sg = sigOf(k);
        return !(splitAB && sg && sg.filter(function (x) { return x === "DO"; }).length > 1 && i >= 4);
      }
      function entryOf(k) { return k.ports.entry || { x: 0.5, y: 0, dir: "north" }; }
      // the rough route of a cable: out of the port and along its row to above / below the device, else (the device is behind the port) round the master
      function line(k, i) {
        var p = ports[i], pa = ab(P, p), ea = ab(k, entryOf(k)), d = p.dir === "west" ? -1 : 1, sx = pa.x + 20 * d;
        if ((ea.x - sx) * d >= 0) return [pa, { x: ea.x, y: pa.y }, ea];
        return [pa, { x: sx, y: pa.y }, { x: sx, y: ea.y }, ea];
      }
      function cost(k, i) {
        var p = ports[i], pa = ab(P, p), ea = ab(k, entryOf(k)), c = Math.abs(pa.x - ea.x) + Math.abs(pa.y - ea.y);
        // a device behind the port (on the master's other side): the cable leaves the wrong way and wraps round the master; the farther the device, the longer
        // that wrapped run lies across the drawing, so a near device is the one sent round
        if (p.dir === "west" ? ea.x > pa.x - 10 : ea.x < pa.x + 10) c += P.w + 2 * Math.min(pa.y - P.y, P.y + P.h - pa.y) + 80 + 0.5 * Math.abs(ea.x - pa.x);
        // opts.keepUp: a pull towards the ports at the far end of the master from the device (the upper ports for a device below it), which leaves the
        // near ports and the room beside them free, as a planned layout does; planKeep tries a few strengths and keeps the cleanest drawing
        if (opts.keepUp) c += opts.keepUp * (ea.y > pa.y ? pa.y - P.y : P.y + P.h - pa.y);
        // tie-break between orders of equal length on one side: the outermost device takes the port farthest from it (the top port for a device below the
        // master), so the cables nest instead of crossing (the rearrangement inequality: sum of x * y is largest when both are sorted alike)
        var sign = (p.dir === "west" ? -1 : 1) * (ea.y > pa.y ? 1 : -1);
        c += 1e-5 * sign * (ea.x - pa.x) * (pa.y - P.y);
        return c;
      }
      function crosses(a, b) {
        var c = 0;
        for (var s = 0; s < a.length - 1; s++) for (var t = 0; t < b.length - 1; t++) {
          var p = [a[s], a[s + 1]], q = [b[t], b[t + 1]], ph = Math.abs(p[0].y - p[1].y) < 0.5, qh = Math.abs(q[0].y - q[1].y) < 0.5;
          if (ph === qh) continue;
          var h = ph ? p : q, v = ph ? q : p, x = v[0].x, y = h[0].y;
          if (x > Math.min(h[0].x, h[1].x) + 1 && x < Math.max(h[0].x, h[1].x) - 1 && y > Math.min(v[0].y, v[1].y) + 1 && y < Math.max(v[0].y, v[1].y) - 1) c++;
        }
        return c;
      }
      var m = Math.min(open.length, 20), K = Math.min(loose.length, m), C = [], ok = [];
      loose.slice(0, K).forEach(function (k, j) {
        C[j] = []; ok[j] = [];
        var any = false;
        for (var b = 0; b < m; b++) { ok[j][b] = suits(k, open[b]); any = any || ok[j][b]; C[j][b] = cost(k, open[b]); }
        if (!any) for (b = 0; b < m; b++) ok[j][b] = true;
      });
      // the shortest matching, by dynamic programming over the sets of ports used (at most 2^m states; a master or hub has 4 to 16 ports)
      var pick = [];
      if (K) {
        var S = 1 << m, dp = new Float64Array(S).fill(Infinity), via = new Int8Array(S).fill(-1), pc = new Uint8Array(S);
        dp[0] = 0;
        for (var s = 1; s < S; s++) pc[s] = pc[s >> 1] + (s & 1);
        for (s = 0; s < S; s++) {
          var j = pc[s];
          if (j >= K || dp[s] === Infinity) continue;
          for (var b = 0; b < m; b++) {
            if (s & (1 << b) || !ok[j][b]) continue;
            var ns = s | (1 << b), v = dp[s] + C[j][b];
            if (v < dp[ns]) { dp[ns] = v; via[ns] = b; }
          }
        }
        var bestS = -1;
        for (s = 0; s < S; s++) if (pc[s] === K && dp[s] < Infinity && (bestS < 0 || dp[s] < dp[bestS])) bestS = s;
        if (bestS < 0) {
          // no matching where every device has a port that suits it: the first free ports in order (the pin check then names the port that does not fit)
          for (j = 0; j < K; j++) pick[j] = j;
        } else {
          for (s = bestS; s; s ^= 1 << via[s]) pick[pc[s] - 1] = via[s];
        }
        // untangle: swap two devices' ports, or move one to a free port, while the length plus a crossing penalty drops
        var used = {}, lines = [];
        pick.forEach(function (b, j) { used[b] = true; lines[j] = line(loose[j], open[b]); });
        var fixedLines = fixed.map(function (f) { return line(f.k, f.i); });
        function crossOf(j, l) {
          var c = 0;
          lines.forEach(function (o, q) { if (q !== j) c += crosses(l, o); });
          fixedLines.forEach(function (o) { c += crosses(l, o); });
          return c;
        }
        var XP = 400;
        for (var round = 0, better = true; better && round < 40; round++) {
          better = false;
          for (var a = 0; a < K; a++) {
            for (var q = a + 1; q < K; q++) {
              var ba = pick[a], bq = pick[q];
              // a swap stays on one side of the master: which side a device is on is the matching's decision (a device sent round to the far side loops)
              if (!ok[a][bq] || !ok[q][ba] || ports[open[ba]].dir !== ports[open[bq]].dir) continue;
              var la = line(loose[a], open[bq]), lq = line(loose[q], open[ba]);
              var before = C[a][ba] + C[q][bq] + XP * (crossOf(a, lines[a]) + crossOf(q, lines[q]) - crosses(lines[a], lines[q]));
              var oa = lines[a], oq = lines[q];
              lines[a] = la; lines[q] = lq;
              var after = C[a][bq] + C[q][ba] + XP * (crossOf(a, la) + crossOf(q, lq) - crosses(la, lq));
              if (after < before - 0.5) { pick[a] = bq; pick[q] = ba; better = true; } else { lines[a] = oa; lines[q] = oq; }
            }
            for (var fb = 0; fb < m; fb++) {
              if (used[fb] || !ok[a][fb] || ports[open[fb]].dir !== ports[open[pick[a]]].dir) continue;
              var nl = line(loose[a], open[fb]);
              if (C[a][fb] + XP * crossOf(a, nl) < C[a][pick[a]] + XP * crossOf(a, lines[a]) - 0.5) {
                delete used[pick[a]]; used[fb] = true; pick[a] = fb; lines[a] = nl; better = true;
              }
            }
          }
        }
      }
      var left = [], west = [];
      fixed.forEach(function (f) { left.push(f.k); west.push(ports[f.i]); });
      pick.forEach(function (b, j) { left.push(loose[j]); west.push(ports[open[b]]); });
      return { east: [], west: west, top: [], left: left, right: [] };
    }

    // 3c. wire in place (opts.keep): the layout above only served to run the same rules; every device goes back where the user put it, and each device on a
    // master or hub is matched to a port by where it sits (keepAssign). The cables are then routed by the grid router (plan).
    if (opts.keep) {
      maxX = 0; maxY = 0;
      nodes.forEach(function (n) {
        n.x = n._ox; n.y = n._oy;
        maxX = Math.max(maxX, n.x + n.w); maxY = Math.max(maxY, n.y + n.h);
      });
      masters.forEach(function (m) { m._part = keepAssign(m, !!m.ports.fbio); });
      placedHubs.forEach(function (h) { h._part = keepAssign(h, true); });
    }

    // 4. cables -----------------------------------------------------
    function ab(n, p) { return { x: n.x + n.w * p.x, y: n.y + n.h * p.y }; }
    function cable(kind, src, tgt, color, sp, tp, wps) {
      cables.push({
        kind: kind, src: src.id, tgt: tgt.id, color: color,
        ex: sp.x, ey: sp.y, enx: tp.x, eny: tp.y,
        srcDir: sp.dir, tgtDir: tp.dir,
        plugStart: sp.m12 !== false, plugEnd: tp.m12 !== false,
        wps: wps || []
      });
      stats[kind]++;
    }

    var greenY = topMin - 42, redY = topMin - 24;
    var busX = L.leftX + 140 + srcShift - gShift;

    // 4a. Ethernet
    function ethTargetPort(n) { return n.ports.ethIn || n.ports.eth; }
    var firstMaster = masters.filter(function (m) { return m.ports.ethIn; })[0];
    var sw = switches[0], plc = plcs[0];
    var swWest = sw ? sw.ports.eth.filter(function (p) { return p.dir === "west"; }) : [];
    var swEast = sw ? sw.ports.eth.filter(function (p) { return p.dir === "east"; }) : [];

    if (plc && sw && swWest.length) {
      var sp = plc.ports.eth, tp = swWest[0], t = ab(sw, tp);
      var wps = plc.isCr
        ? [{ x: ab(plc, sp).x, y: plc.y + plc.h + 24 }, { x: sw.x - 44, y: plc.y + plc.h + 24 }, { x: sw.x - 44, y: t.y }]
        : [{ x: sw.x - 44, y: t.y }];
      cable("eth", plc, sw, COLORS.eth, sp, tp, wps);
    }
    if (firstMaster) {
      var mEth = ab(firstMaster, firstMaster.ports.ethIn);
      if (sw && swEast.length) {
        cable("eth", sw, firstMaster, COLORS.eth, swEast[0], firstMaster.ports.ethIn, [{ x: firstMaster.x - 44, y: mEth.y }]);
      } else if (plc) {
        var psp = plc.ports.eth;
        var pw = plc.isCr
          ? [{ x: ab(plc, psp).x, y: plc.y + plc.h + 24 }, { x: firstMaster.x - 44, y: plc.y + plc.h + 24 }, { x: firstMaster.x - 44, y: mEth.y }]
          : [{ x: firstMaster.x - 44, y: mEth.y }];
        cable("eth", plc, firstMaster, COLORS.eth, psp, firstMaster.ports.ethIn, pw);
      }
    }
    for (var mi = 1; mi < masters.length; mi++) {
      var pm = masters[mi - 1], cm = masters[mi];
      if (!pm.ports.ethOut || !cm.ports.ethIn) continue;
      var tIn = ab(cm, cm.ports.ethIn);
      var overTop = pm._part && pm._part.top.length > 0;
      var w2;
      if (cm._newRow) {
        // next row: out of the master's right edge, down between the rows, then in from the left
        var pb = blocks.filter(function (b) { return b.master === pm; })[0], endX = pb ? pb.end : pm.x + pm.w + 60;
        w2 = [{ x: endX, y: ab(pm, pm.ports.ethOut).y }, { x: endX, y: cm._rowGapY }, { x: cm.x - 44, y: cm._rowGapY }, { x: cm.x - 44, y: tIn.y }];
      } else w2 = overTop
        ? [{ x: pm.x + pm.w + 22, y: greenY }, { x: cm.x - 44, y: greenY }, { x: cm.x - 44, y: tIn.y }]
        : [];
      cable("eth", pm, cm, COLORS.eth, pm.ports.ethOut, cm.ports.ethIn, w2);
    }
    // IoT-only masters: daisy chain between their IoT ports, and a warning when nothing connects them to a network
    iotChain.forEach(function (ch) {
      cable("eth", ch.from, ch.to, COLORS.eth, ch.fp, ch.tp, []);
    });
    masters.filter(function (m) { return m.ports.profibus; }).forEach(function (m) {
      warnings.push(m.label + " is a PROFIBUS master: it has no Ethernet port, so the " + (plcs.length || switches.length ? "controller or switch is not wired to it. Connect it with a PROFIBUS cable (M12, B-coded)." : "fieldbus is a PROFIBUS cable (M12, B-coded)."));
    });
    var iotOnlyMasters = masters.filter(function (m) { return m.ports.iotOnly; });
    if (iotOnlyMasters.length && !gateways.length) {
      warnings.push(iotOnlyMasters[0].label + " has no fieldbus port (IoT only). Add an IoT gateway (AE21xx or AE24xx) to connect it" + (plcs.length ? "; the controller cannot be wired to it directly." : "."));
    }
    // IoT gateways (AE21xx / AE24xx) connect to the IoT port of an IO-Link master. A master without an IoT port
    // takes the gateway on its second (right) fieldbus Ethernet port, if no further master is chained from it.
    gateways.forEach(function (g) {
      if (!g.ports.eth) return;
      var gm = g._tm, gp = g._tp;
      if (!gm) {
        warnings.push(g.label + " is an IoT gateway but no IO-Link master has a free IoT or Ethernet port for it.");
        return;
      }
      var ga = ab(g, g.ports.eth), tp = ab(gm, gp);
      var lane = gp.dir === "west" ? gm.x - 58 : gm.x + gm.w + 40;
      var stubY = (g.ports.eth.dir === "south" ? g.y + g.h + 24 : ga.y);
      cable("eth", g, gm, COLORS.eth, g.ports.eth, gp, [{ x: g.ports.eth.dir === "south" ? ga.x : lane, y: stubY }, { x: lane, y: stubY }, { x: lane, y: tp.y }]);
    });

    if (sw && swWest.length > 1) {
      displays.forEach(function (d, i) {
        var port = swWest[Math.min(i + 1, swWest.length - 1)], t = ab(sw, port);
        var lane = sw.x - 60 - i * 12, by = d.y + d.h + 26 + i * 10;
        cable("eth", sw, d, COLORS.eth, port, d.ports.eth,
          [{ x: lane, y: t.y }, { x: lane, y: by }, { x: ab(d, d.ports.eth).x, y: by }]);
      });
    }

    // 4b. 24 V DC
    function psuFor(i) { return psus.length ? psus[i % psus.length] : null; }
    function psuOut(psu, k) { return psu.ports.outs[Math.min(k, psu.ports.outs.length - 1)]; }
    // wire in place: the supply output nearest the socket to be fed, a free one before one already in use, and not one facing away from the socket
    var keepUse = {};
    function keepOut(target, tport) {
      var ta = ab(target, tport), best = null;
      psus.forEach(function (psu) {
        psu.ports.outs.forEach(function (o, i) {
          var oa = ab(psu, o), c = Math.abs(oa.x - ta.x) + Math.abs(oa.y - ta.y) + 600 * (keepUse[psu.id + ":" + i] || 0);
          if ((o.dir === "north" && ta.y > oa.y + 10) || (o.dir === "south" && ta.y < oa.y - 10)) c += psu.h + 60;
          if ((tport.dir === "west" && oa.x > ta.x) || (tport.dir === "east" && oa.x < ta.x)) c += target.w + 60;
          if ((tport.dir === "north" && oa.y > ta.y) || (tport.dir === "south" && oa.y < ta.y)) c += target.h + 60;
          if (!best || c < best.c) best = { c: c, psu: psu, op: o, i: i };
        });
      });
      keepUse[best.psu.id + ":" + best.i] = (keepUse[best.psu.id + ":" + best.i] || 0) + 1;
      return best;
    }
    var psuUse = 0, powered = {}, busUsed = false;

    // One power rail per PSU: when the single PSU feeds several devices directly (first master, switch,
    // CR / AE controller) each gets its own lane, ranked so that lanes cannot cross
    var rail = {};
    (function () {
      var psu0 = psus.length === 1 ? psus[0] : null;
      var op0 = psu0 && psu0.ports.outs[0];
      if (!op0 || op0.dir !== "north") return;
      var list = [];
      if (masters[0] && masters[0].ports.pwrIn) list.push({ n: masters[0], p: masters[0].ports.pwrIn });
      switches.forEach(function (s) { if (s.ports.pwrIn) list.push({ n: s, p: s.ports.pwrIn }); });
      plcs.concat(displays, gateways).forEach(function (d) { if (d.isCr && d.ports.pwr) list.push({ n: d, p: d.ports.pwr }); });
      if (list.length < 2) return;
      list.forEach(function (c) { c.lane = c.p.dir === "west" ? c.n.x - 30 : ab(c.n, c.p).x; });
      list.sort(function (a, b) { return b.lane - a.lane; }).forEach(function (c, i) { rail[c.n.id] = i; });
    })();
    function railPath(psu, oa, target, tport) {
      var rank = rail[target.id], railY = psu.y - 24 - 10 * rank, ta = ab(target, tport);
      if (tport.dir === "west") return [{ x: oa.x, y: railY }, { x: target.x - 30, y: railY }, { x: target.x - 30, y: ta.y }];
      return [{ x: oa.x, y: railY }, { x: ta.x, y: railY }];
    }

    function feedFromPsu(target, tport, isFirst) {
      var psu = psuFor(psuUse);
      if (!psu) return;
      var k = psuUse++;
      var op = psuOut(psu, k);
      if (opts.keep) { var kp = keepOut(target, tport); psu = kp.psu; op = kp.op; }
      var oa = ab(psu, op), ta = ab(target, tport);
      var wps;
      if (isFirst) {
        if (rail[target.id] != null) wps = railPath(psu, oa, target, tport);
        else if (op.dir === "north" && psu.y + psu.h < ta.y - 10 && tport.dir === "west") {
          // PSU top left, above the controller: up, across and down the gap in front of the master (crosses its Ethernet cable once)
          var ry0 = psu.y - 24 - k * 10;
          wps = [{ x: oa.x, y: ry0 }, { x: target.x - 52, y: ry0 }, { x: target.x - 52, y: ta.y }];
        }
        else if (op.dir === "north") wps = [{ x: oa.x, y: ta.y }];
        else {
          var by = psu.y + psu.h + 26 + k * 12;
          // up the gap in front of the master; where the supply column ends right at that lane, midway between supply and master
          var lane = target.x - 90, pr = psu.x + psu.w;
          if (pr + 20 > lane && pr < target.x - 40) lane = Math.round((pr + target.x) / 2);
          wps = [{ x: oa.x, y: by }, { x: lane, y: by }, { x: lane, y: ta.y }];
        }
      } else {
        busUsed = true;
        var sy = psu.y - 24 - k * 10;
        wps = [{ x: oa.x, y: sy }, { x: busX, y: sy }, { x: busX, y: redY },
               { x: target.x - 52, y: redY }, { x: target.x - 52, y: ta.y }];
      }
      cable("pwr", psu, target, COLORS.pwr, op, tport, wps);
      powered[target.id] = true;
    }

    var psuMasters = 0;
    masters.forEach(function (m, mi) {
      if (!m.ports.pwrIn) return;
      var prev = masters[mi - 1];
      // a master passes its power on through its power-out socket, but only to a power input of the same coding: an AL1422 (XD2, L-coded) cannot feed an
      // AL13xx (X31, A-coded), and ifm has no cable or adapter between the two, so the second master gets its own cable from the supply
      var tp = prev && prev.ports.table, tm = m.ports.table;
      var cp = tp && tp.pout && tp.pout.c, cm = tm && tm.pin && tm.pin.c;
      var clash = !!(cp && cm && cp !== "?" && cm !== "?" && cp !== cm);
      var canChain = !!(mi > 0 && prev && prev.ports.pwrOut && powered[prev.id] && !m.pwrVia);
      if (canChain && clash) {
        warnings.push(prev.label + " has " + (/^[AEFHILMNORSX]$/.test(cp) ? "an " : "a ") + cp + "-coded power out, but the power in of " + m.label + " is " + cm + "-coded, and ifm has no cable or adapter between the two. " +
          m.label + " is powered from the supply on its own " + cm + "-coded cable instead.");
      }
      if (canChain && !clash) {
        var tIn = ab(m, m.ports.pwrIn);
        var over = prev._part && prev._part.top.length > 0;
        var w = over
          ? [{ x: prev.x + prev.w + 34, y: redY }, { x: m.x - 52, y: redY }, { x: m.x - 52, y: tIn.y }]
          : [];
        cable("pwr", prev, m, COLORS.pwr, prev.ports.pwrOut, m.ports.pwrIn, w);
        powered[m.id] = true;
      } else {
        feedFromPsu(m, m.ports.pwrIn, psuMasters === 0);
        psuMasters++;
      }
    });
    switches.forEach(function (s) {
      if (!s.ports.pwrIn || !psus.length) return;
      var psu = psuFor(psuUse), k = psuUse++;
      var op = psuOut(psu, k);
      if (opts.keep) { var kps = keepOut(s, s.ports.pwrIn); psu = kps.psu; op = kps.op; }
      var oa = ab(psu, op), ta = ab(s, s.ports.pwrIn);
      var sy = psu.y - 24 - k * 10;
      cable("pwr", psu, s, COLORS.pwr, op, s.ports.pwrIn,
        rail[s.id] != null ? railPath(psu, oa, s, s.ports.pwrIn) : [{ x: oa.x, y: sy }, { x: s.x - 70, y: sy }, { x: s.x - 70, y: ta.y }]);
    });
    plcs.concat(displays, gateways).forEach(function (d) {
      if (!d.isCr || !d.ports.pwr || !psus.length) return;
      var psu = psuFor(psuUse), k = psuUse++;
      var op = psuOut(psu, k);
      if (opts.keep) { var kpd = keepOut(d, d.ports.pwr); psu = kpd.psu; op = kpd.op; }
      var oa = ab(psu, op);
      if (rail[d.id] != null) {
        cable("pwr", psu, d, COLORS.pwr, op, d.ports.pwr, railPath(psu, oa, d, d.ports.pwr));
        return;
      }
      if (d.ports.pwr.dir === "west") {
        // power port on the top left (AE2400/AE3400): leave the PSU upward, run up the left side, enter from the west
        var pwa = ab(d, d.ports.pwr), up = oa.y - 20, lane = d.x - 30 - k * 10;
        cable("pwr", psu, d, COLORS.pwr, op, d.ports.pwr, [{ x: oa.x, y: up }, { x: lane, y: up }, { x: lane, y: pwa.y }]);
        return;
      }
      var by = d.y + d.h + 36 + k * 8;
      cable("pwr", psu, d, COLORS.pwr, op, d.ports.pwr,
        [{ x: oa.x, y: by }, { x: ab(d, d.ports.pwr).x, y: by }]);
    });
    // the AUX socket of an IO-Link module (UA: sensor supply and outputs of an AL2605, outputs of an AL2330 ...) is fed from the supply too
    hubs.forEach(function (h) {
      if (!(h.parent || h._solo) || !h.ports.aux) return;
      if (!psus.length) { warnings.push(h.label + " has an AUX power socket (" + ((h.ports.table && h.ports.table.aux && h.ports.table.aux.c) || "?") + "-coded) that needs 24 V: there is no power supply."); return; }
      var psu = psuFor(psuUse), k = psuUse++, op = psuOut(psu, k);
      if (opts.keep) { var kph = keepOut(h, h.ports.aux); psu = kph.psu; op = kph.op; }
      cable("pwr", psu, h, COLORS.pwr, op, h.ports.aux, []);
      cables[cables.length - 1].needsRoute = true;      // the socket is on the far side of the hub: only the grid router finds a way round, so an unrouted one counts against a layout
    });
    // power splitters (L-coded Y / H): the supply feeds the splitter and the splitter feeds the first devices the supply would have powered directly
    // the codings a splitter's outputs have: the datasheet table (outputs and pass-through), else the catalog text ("socket 5p L")
    function splitCodes(sp) {
      var t = sp.ports.table, out = [];
      if (t && t.outs && t.outs.c) out.push(t.outs.c);
      if (t && t.thru && t.thru.c) out.push(t.thru.c);
      if (!out.length) { var si = splitterInfo(sp.label), m = si && /socket \d*p? ?([A-Z])\b/.exec(si.info); if (m) out.push(m[1]); }
      return out;
    }
    pwrsplits.forEach(function (sp, si) {
      var psu = psus.length ? psus[si % psus.length] : null;
      if (!psu) { warnings.push(sp.label + " needs a 24 V power supply to be fed from."); return; }
      var take = [], outsN = sp.ports.outs.length, assigned = nodes.some(function (o) { return o.pwrVia === sp.id; });
      var fedByOther = function (c) { var t = byId[c.tgt]; return !!(t && t.pwrVia && t.pwrVia !== sp.id); };
      // with no devices listed, a device whose socket coding this splitter's outputs do not have is left to another splitter on the same supply that has it
      var myCodes = splitCodes(sp);
      var betterElsewhere = function (t) {
        var tc = feedCoding(t);
        if (!tc || !myCodes.length || myCodes.indexOf(tc) >= 0) return false;
        return pwrsplits.some(function (o, oi) { return o !== sp && psus[oi % psus.length] === psu && splitCodes(o).indexOf(tc) >= 0; });
      };
      cables.forEach(function (c) {
        if (c.kind !== "pwr" || c.src !== psu.id || take.length >= outsN) return;
        var t = byId[c.tgt];
        // a distributor with devices listed under it feeds exactly those; one with none takes the first devices the supply would have powered,
        // but never the input of another distributor (that one is fed from the supply: two splitters typed side by side are not chained)
        if (assigned ? (t && t.pwrVia === sp.id) : (!fedByOther(c) && !(t && t.role === "pwrsplit") && !betterElsewhere(t))) take.push(c);
      });
      if (assigned) {
        var listed = nodes.filter(function (o) { return o.pwrVia === sp.id; }).length;
        if (listed > outsN) warnings.push(sp.label + " has " + outsN + " outputs, but " + listed + " devices are listed under it; " + (listed - outsN) + (listed - outsN === 1 ? " of them is" : " of them are") + " powered straight from " + psu.label + ".");
      }
      if (!take.length) { warnings.push(sp.label + " has nothing to feed: " + (assigned ? "none of the devices listed under it needs a 24 V cable." : "no device is powered straight from " + psu.label + ".")); return; }
      // coding: the supply into the distributor, and the distributor into every device it feeds (only parts the datasheet table knows: the L-coded splitters have none)
      var spT = sp.ports.table, pT = tableFor(psu.label), an = function (c) { return /^[AEFHILMNORSX]$/.test(c) ? "an " : "a "; };
      var known = function (c) { return !!c && c !== "?" && c !== "terminal"; };
      if (spT && spT.pin && known(spT.pin.c) && pT && pT.outs && known(pT.outs.c) && pT.outs.c !== spT.pin.c)
        warnings.push(psu.label + " has " + pT.outs.c + "-coded outputs, but the power input of " + sp.label + " is " + spT.pin.c + "-coded. Use a cable with " + pT.outs.c + "-coded plug and " + spT.pin.c + "-coded socket.");
      var asg = assignCoded(sp, sp.x, sp.y, take.map(function (c) { var t = byId[c.tgt]; return { x: t.x + t.w * c.enx, y: t.y + t.h * c.eny, dir: c.tgtDir, w: t.w, h: t.h }; }),
        take.map(function (c) { return feedCoding(byId[c.tgt]); }));
      // a splitter with a pass-through: a device that gets no output (a second device of the pass-through's coding, or more devices than drops) stays on the supply
      var kept = [], keptOut = [];
      take.forEach(function (c, i) {
        var t = byId[c.tgt];
        if (asg.map[i] == null) {
          var thru = sp.ports.outs.filter(function (o) { return o.thru; })[0], tc = feedCoding(t);
          warnings.push(sp.label + (thru && tc === thru.c ? " has one " + thru.c + "-coded pass-through socket" : " has " + (sp.ports.outs.length - (thru ? 1 : 0)) + " " + ((sp.ports.outs.filter(function (o) { return !o.thru; })[0] || {}).c || "") + "-coded power drops") +
            ": " + t.label + " is powered straight from " + psu.label + ".");
          return;
        }
        kept.push(c); keptOut.push(sp.ports.outs[asg.map[i]]);
      });
      if (!kept.length) return;
      kept.forEach(function (c, i) {
        var t = byId[c.tgt], tt = t && tableFor(t.label), oc = keptOut[i].c || (spT && spT.outs && spT.outs.c);
        var sock = tt && (t.role === "hub" ? tt.aux : tt.pin), cc = sock && sock.c;
        if (known(oc) && known(cc) && cc !== oc)
          warnings.push(sp.label + " has " + oc + "-coded outputs, but the " + (t.role === "hub" ? "AUX socket" : "24 V input") + " of " + t.label + " is " + cc + "-coded. Use a cable with " + oc + "-coded plug and " + cc + "-coded socket" + (cc === "L" ? ", or power " + t.label + " straight from an L-coded supply (e.g. DN4237)" : "") + ".");
      });
      var first = kept[0];
      cables = cables.filter(function (c) { return kept.indexOf(c) < 0; });
      stats.pwr -= kept.length;
      // the splitter takes over the supply socket of the first cable it replaces, unless another cable still leaves from that socket (a second
      // distributor on the same supply): then it takes a free output of the supply, where there is one
      var inFrom = { x: first.ex, y: first.ey, dir: first.srcDir, m12: first.plugStart }, usedP = {};
      cables.forEach(function (c) { if (c.kind === "pwr" && c.src === psu.id) usedP[c.ex + "," + c.ey] = true; });
      if (usedP[first.ex + "," + first.ey]) {
        var freeOut = (psu.ports.outs || []).filter(function (o) { return !usedP[o.x + "," + o.y]; })[0];
        if (freeOut) inFrom = freeOut;
      }
      cable("pwr", psu, sp, COLORS.pwr, inFrom, sp.ports.inP, []);
      kept.forEach(function (c, i) {
        cable("pwr", sp, byId[c.tgt], COLORS.pwr, keptOut[i], { x: c.enx, y: c.eny, dir: c.tgtDir, m12: c.plugEnd }, []);
      });
    });
    if (!psus.length && masters.length) warnings.push("No 24 V DC power supply: master power ports are left open.");
    if (!plcs.length && !sw && masters.some(function (m) { return m.ports.ethIn; })) warnings.push("No PLC or switch: master Ethernet ports are left open.");

    // 4c. IO-Link
    function ioCables(P, part, isHub) {
      // a hub is itself one IO-Link device; its ports take standard (non IO-Link) sensors on plain M12 cables
      var dio = isHub || !!(P.ports && P.ports.fbio);      // an Ethernet module has no IO-Link: every sensor is a standard sensor on a plain cable
      function mark(k, port) {
        var ix = P.ports.io.indexOf(port);
        if (ix < 0) return;
        k._ix = ix;
        var use = P._use || (P._use = {});
        (use[ix] = use[ix] || []).push({ k: k, sigs: occSignals(k, kindOf(k)) });
      }
      var ik = dio ? "sio" : "io", ic = dio ? COLORS.sio : COLORS.io;
      // the standard (blue) cable goes to every hub sensor, splitter and sensor without IO-Link; an adapter or hub keeps the IO-Link cable
      function kindOf(k) { return dio || k.splitInfo || (k.role === "sensor" && !(k.ports && k.ports.behind && k.ports.behind.length) && isStandardSensor(k.label)) ? "sio" : "io"; }
      function colorOf(k) { return kindOf(k) === "sio" ? COLORS.sio : COLORS.io; }
      var topPorts = part.east.slice(0, part.top.length);
      var rightPorts = part.east.slice(part.top.length);
      part.top.forEach(function (k, i) {
        var kp = k.ports.entry, ka = ab(k, kp), pa = ab(P, topPorts[i]);
        cable(kindOf(k), P, k, colorOf(k), topPorts[i], kp, [{ x: ka.x, y: pa.y }]);
        mark(k, topPorts[i]);
      });
      var nR = part.right.length;
      part.right.forEach(function (k, i) {
        var rank = nR - 1 - i;               // rightmost kid takes the highest remaining east port
        var port = rightPorts[rank];
        if (!port) return;
        var kp = k.ports.entry, ka = ab(k, kp), pa = ab(P, port);
        var south = kp.y > 0.5, wps;
        if (!south) wps = [{ x: ka.x, y: pa.y }];
        else {
          var sg = k.x + k.w + 16, uy = k.y + k.h + 36 + rank * 8;
          wps = [{ x: sg, y: pa.y }, { x: sg, y: uy }, { x: ka.x, y: uy }];
        }
        cable(kindOf(k), P, k, colorOf(k), port, kp, wps);
        mark(k, port);
      });
      var nL = part.left.length;
      part.left.forEach(function (k, i) {
        var port = part.west[i];
        if (!port) return;
        var depth = nL - 1 - i;
        var kp = k.ports.entry, ka = ab(k, kp), pa = ab(P, port);
        var lane = P.x - (isHub ? 40 : 70) - depth * 14;
        var ry = k.y - 24 - depth * 12, south = kp.y > 0.5, wps;
        if (!south) wps = [{ x: lane, y: pa.y }, { x: lane, y: ry }, { x: ka.x, y: ry }];
        else {
          var sg = k.x - 16, uy = k.y + k.h + 36 + depth * 8;
          wps = [{ x: lane, y: pa.y }, { x: lane, y: ry }, { x: sg, y: ry }, { x: sg, y: uy }, { x: ka.x, y: uy }];
        }
        cable(kindOf(k), P, k, colorOf(k), port, kp, wps);
        mark(k, port);
      });
      // a second sensor on the same port: its cable leaves the same socket
      part.top.concat(part.right, part.left).forEach(function (k) {
        if (!k.riders || !k.riders.length) return;
        var base = null;
        cables.forEach(function (c) { if (c.src === P.id && c.tgt === k.id) base = c; });
        if (!base) return;
        var ka = ab(k, k.ports.entry);
        k.riders.forEach(function (r) {
          var ra = ab(r, r.ports.entry);
          cable(kindOf(r), P, r, colorOf(r), { x: base.ex, y: base.ey, dir: base.srcDir, m12: base.plugStart }, r.ports.entry,
            base.wps.map(function (w) { return { x: Math.abs(w.x - ka.x) < 0.5 ? ra.x : w.x, y: w.y }; }));
        });
      });
    }

    masters.forEach(function (m) {
      if (!m._part) return;
      ioCables(m, m._part, false);
      m._part.left.concat(m._part.right).forEach(function (h) {
        if (h.role === "hub" && h._part) {
          // hub IN port is the cable entry; hub kids use the hub's own IO ports
          ioCables(h, h._part, true);
        }
      });
    });

    // stand-alone hubs: their sensors are wired, the IO-Link input stays open
    soloHubs.forEach(function (h) { if (h._part) ioCables(h, h._part, true); });

    // the IO-Link socket of a supply to its master port (black IO-Link cable; the grid router finds the way from the bottom of the supply)
    iolLinks.forEach(function (l) {
      cable("io", l.psu, l.m, COLORS.io, l.psu.ports.iol, l.m.ports.io[l.port - 1], []);
      cables[cables.length - 1].needsRoute = true;
      var use = l.m._use || (l.m._use = {});
      (use[l.port - 1] = use[l.port - 1] || []).push({ k: l.psu, sigs: ["IOL"] });
    });

    // the signals on each port against the pins of that port (datasheet): one pin per signal, and only a pin that can carry it
    var SIGNAME = { IOL: "an IO-Link device", IN: "a sensor", DI: "a DI", DO: "a DO", AI: "an AI", AO: "an AO" };
    masters.concat(placedHubs).forEach(function (P) {
      var T = P.ports.table;
      if (!T || !P._use) return;
      Object.keys(P._use).forEach(function (key) {
        var i = parseInt(key, 10), pins = groupPins(T, i), sigs = [], who = [];
        if (!pins) return;
        P._use[key].forEach(function (u) { sigs = sigs.concat(u.sigs); who.push(u.k.label); });
        if (fitSignals(sigs, pins)) return;
        var cls = T.io.cls && T.io.cls[i] && T.io.cls[i] !== "?" ? (T.io.cls[i] === "X" ? "" : "Class " + T.io.cls[i] + " ") : "";
        var pinText;
        var gi = 0, c = 0;
        for (; gi < T.io.g.length; gi++) { c += T.io.g[gi].n; if (i < c) break; }
        var pp = T.io.g[gi].p;
        pinText = Object.keys(pp).sort().map(function (pk) { return "pin " + pk + " " + pp[pk].map(function (x) { return x === "IOL" ? "IO-Link" : x; }).join("/"); }).join(", ");
        warnings.push(P.label + " X" + (i + 1) + (cls ? " (" + cls + "port)" : "") + " cannot carry " + sigs.map(function (x) { return SIGNAME[x] || x; }).join(" + ") + " (" + who.join(" + ") + "): its pins are " + pinText + ".");
      });
      // Pin-level check on any explicit splitter node (EBC113(A, B)) or Y-cable (k.yCable) attached to this port
      Object.keys(P._use).forEach(function (key) {
        var i = parseInt(key, 10);
        P._use[key].forEach(function (u) {
          var k = u.k;
          var spSku = k.splitInfo ? k.label : (k.yCable || "");
          if (!spSku || !ST[splitDevLabel(spSku).pn.toUpperCase()]) return;
          var legDevs = k.splitInfo ? (k.behind || []).map(function (b) { return b.label; }) : (k.riders && k.riders.length ? [k.label, k.riders[0].label] : []);
          var ev = evalSplitter(spSku, P.label, i, legDevs);
          ev.warnings.forEach(function (w) { if (warnings.indexOf(w) < 0) warnings.push(w); });
        });
      });
    });

    // 4d. sensors behind an inline adapter: standard (blue) cable from the adapter's sensor-side connector
    nodes.forEach(function (a) {
      (a.behind || []).forEach(function (k, i) {
        var bp = a.ports.behind[Math.min(i, a.ports.behind.length - 1)], sa = ab(a, bp), kp = k.ports.entry, ke = ab(k, kp);
        var midY = kp.dir === "north" ? ke.y - 24 : sa.y + 24;
        cable("sio", a, k, COLORS.sio, bp, kp, [{ x: sa.x, y: midY }, { x: ke.x, y: midY }]);
      });
    });

    // 4e. accessories with their own cable part number: a plain cable from the sensor down to the accessory
    nodes.forEach(function (a) {
      (a.acc || []).forEach(function (k) {
        if (!k.accCable) return;
        cable("sio", a, k, COLORS.sio, { x: 0.5, y: 1, dir: "south", m12: false }, { x: 0.5, y: 0, dir: "north", m12: false }, []);
      });
    });

    // hub entry cables already created through the master's partition (entry port = ports.inPort)
    var capacity = masters.concat(placedHubs).map(function (p) {
      return { id: p.id, label: p.label, role: p.role, used: p.kids.length + (p._resv ? p._resv.length : 0), total: p.cap };
    });

    // page bounds (include lanes margin)
    return {
      nodes: nodes, cables: cables, warnings: warnings, stats: stats, capacity: capacity, tiered: tierApplied,
      bounds: { w: Math.round(Math.max(900, maxX + 60)), h: Math.round(Math.max(560, maxY + 70)) }
    };
  }

  // ------------------------------------------------------------------
  // Scoring: how good is a finished plan?
  // ------------------------------------------------------------------
  // draw.io routes orthogonally: the first leg leaves along the source port direction and the last leg
  // arrives along the target port direction
  function polyline(c, byId) {
    var s = byId[c.src], t = byId[c.tgt];
    var a = { x: s.x + s.w * c.ex, y: s.y + s.h * c.ey }, b = { x: t.x + t.w * c.enx, y: t.y + t.h * c.eny };
    var pts = [a].concat((c.wps || []).map(function (p) { return { x: p.x, y: p.y }; }), [b]);
    var out = [pts[0]];
    for (var i = 1; i < pts.length; i++) {
      var p = out[out.length - 1], q = pts[i];
      if (Math.abs(p.x - q.x) > 0.5 && Math.abs(p.y - q.y) > 0.5) {
        var horizFirst = true;
        if (i === 1) horizFirst = !(c.srcDir === "north" || c.srcDir === "south");
        else if (i === pts.length - 1) horizFirst = (c.tgtDir === "north" || c.tgtDir === "south");
        out.push(horizFirst ? { x: q.x, y: p.y } : { x: p.x, y: q.y });
      }
      out.push(q);
    }
    return out;
  }

  function routes(res) {
    var byId = {};
    res.nodes.forEach(function (n) { byId[n.id] = n; });
    return res.cables.map(function (c) { return polyline(c, byId); });
  }

  function simplify(pl) {
    var out = [];
    pl.forEach(function (p) {
      var n = out.length;
      if (n && Math.abs(out[n - 1].x - p.x) < 0.5 && Math.abs(out[n - 1].y - p.y) < 0.5) return;
      if (n > 1) {
        var a = out[n - 2], b = out[n - 1];
        var sameX = Math.abs(a.x - b.x) < 0.5 && Math.abs(b.x - p.x) < 0.5, sameY = Math.abs(a.y - b.y) < 0.5 && Math.abs(b.y - p.y) < 0.5;
        if (sameX || sameY) { out[n - 1] = p; return; }
      }
      out.push(p);
    });
    return out;
  }

  // v2: a device label (14 pt bold, about 9.5 px per character) goes above, below, right or left of the picture. The side that is clear of
  // cables and neighbours wins; the order of preference only decides ties: default side, opposite side, right, left.
  function labelDefaultSide(n) {
    if (n.role === "master" || n.role === "plc" || n.role === "cr") return "top";
    if (n.role === "hub" || n.role === "psu" || n.role === "switch") return "bottom";
    return n.ports && n.ports.entry && n.ports.entry.y > 0.5 ? "top" : "bottom";
  }
  var LABEL_SIDES = ["top", "bottom", "right", "left"];
  function labelOrder(n) {
    var d = labelDefaultSide(n);
    return [d, d === "top" ? "bottom" : "top", "right", "left"];
  }
  function labelBox(n, side) {
    var tag = n.tag || splitDevLabel(n.label).tag || "";
    var tw = Math.max(String(splitDevLabel(n.label).pn || "").length * 9.5, tag ? tag.length * 6.5 : 0) + 10;
    var w = Math.max(n.w, tw), h = tag ? 38 : 24, x = n.x + n.w / 2 - w / 2;
    if (side === "top") return { x0: x, x1: x + w, y0: n.y - h - 2, y1: n.y - 2 };
    if (side === "bottom") return { x0: x, x1: x + w, y0: n.y + n.h + 2, y1: n.y + n.h + h + 2 };
    if (side === "right") return { x0: n.x + n.w + 2, x1: n.x + n.w + 6 + tw, y0: n.y + n.h / 2 - 12, y1: n.y + n.h / 2 + 12 };
    return { x0: n.x - 6 - tw, x1: n.x - 2, y0: n.y + n.h / 2 - 12, y1: n.y + n.h / 2 + 12 };
  }
  function labelHits(n, side, segs, nodes, others) {
    var b = labelBox(n, side), hits = 0;
    segs.forEach(function (s) {
      var h = Math.abs(s.a.y - s.b.y) < 0.5;
      if (h ? (s.a.y > b.y0 && s.a.y < b.y1 && Math.min(s.a.x, s.b.x) < b.x1 && Math.max(s.a.x, s.b.x) > b.x0)
        : (s.a.x > b.x0 && s.a.x < b.x1 && Math.min(s.a.y, s.b.y) < b.y1 && Math.max(s.a.y, s.b.y) > b.y0)) hits++;
    });
    nodes.forEach(function (o) {
      if (o !== n && o.x < b.x1 && b.x0 < o.x + o.w && o.y < b.y1 && b.y0 < o.y + o.h) hits++;
    });
    // labels already placed (assignLabels) must not overlap this one
    (others || []).forEach(function (q) { if (q.x0 < b.x1 && b.x0 < q.x1 && q.y0 < b.y1 && b.y0 < q.y1) hits++; });
    return hits;
  }
  function routeSegs(res) {
    var segs = [];
    routes(res).map(simplify).forEach(function (pl, ci) { for (var i = 0; i < pl.length - 1; i++) segs.push({ a: pl[i], b: pl[i + 1], ci: ci }); });
    return segs;
  }
  function bestLabel(n, segs, nodes, others) {
    var best = null, bh = 1e9;
    labelOrder(n).forEach(function (s) {
      var h = labelHits(n, s, segs, nodes, others);
      if (h < bh) { bh = h; best = s; }
    });
    return { side: best, hits: bh };
  }
  function assignLabels(res) {
    var segs = routeSegs(res);
    var placedBoxes = [];
    res.nodes.forEach(function (n) { n.labelSide = bestLabel(n, segs, res.nodes, placedBoxes).side; placedBoxes.push(labelBox(n, n.labelSide)); });
  }

  function score(res) {
    var rts = routes(res).map(simplify), segs = [], length = 0, i, j;
    rts.forEach(function (pl, ci) {
      for (i = 0; i < pl.length - 1; i++) {
        segs.push({ a: pl[i], b: pl[i + 1], ci: ci });
        length += Math.abs(pl[i].x - pl[i + 1].x) + Math.abs(pl[i].y - pl[i + 1].y);
      }
    });
    function horiz(s) { return Math.abs(s.a.y - s.b.y) < 0.5; }
    // loops: how far a cable strays outside the box between its two ends (beyond LOOP_MARGIN, which a port stub and one bend need). A cable that goes round a
    // device, back over itself or round the whole drawing is the thing that makes a diagram look untidy, far more than one hop over another cable.
    var loops = 0, loopCables = 0, detour = 0, wiggle = 0;
    rts.forEach(function (pl) {
      // detour: the length beyond the straight rectilinear distance between the two ends; wiggle: bends beyond what a tidy cable (an L or a Z) needs
      var d0 = pl[0], d1 = pl[pl.length - 1], pl0 = 0, k0;
      for (k0 = 0; k0 < pl.length - 1; k0++) pl0 += Math.abs(pl[k0].x - pl[k0 + 1].x) + Math.abs(pl[k0].y - pl[k0 + 1].y);
      detour += Math.max(0, pl0 - Math.abs(d0.x - d1.x) - Math.abs(d0.y - d1.y) - DETOUR_FREE);
      wiggle += Math.max(0, pl.length - 2 - BENDS_FREE);
      var a = pl[0], b = pl[pl.length - 1], lo = [Math.min(a.x, b.x), Math.max(a.x, b.x), Math.min(a.y, b.y), Math.max(a.y, b.y)], mn = [Infinity, -Infinity, Infinity, -Infinity];
      pl.forEach(function (p) { mn[0] = Math.min(mn[0], p.x); mn[1] = Math.max(mn[1], p.x); mn[2] = Math.min(mn[2], p.y); mn[3] = Math.max(mn[3], p.y); });
      var o = Math.max(0, lo[0] - mn[0] - LOOP_MARGIN) + Math.max(0, mn[1] - lo[1] - LOOP_MARGIN) + Math.max(0, lo[2] - mn[2] - LOOP_MARGIN) + Math.max(0, mn[3] - lo[3] - LOOP_MARGIN);
      if (o > 0) { loops += o; loopCables++; }
    });
    var crossings = 0, soft = 0, mixed = 0, through = 0, overlaps = 0, tight = 0;
    // tight: stretches of two different cables, one of them Ethernet or 24 V, that run parallel closer than TIGHT_GAP px for TIGHT_LEN px or more (the same line is a bus or an overlap, counted elsewhere)
    for (i = 0; i < segs.length; i++) {
      for (j = i + 1; j < segs.length; j++) {
        if (segs[i].ci === segs[j].ci || horiz(segs[i]) !== horiz(segs[j])) continue;
        var ki = res.cables[segs[i].ci].kind, kj = res.cables[segs[j].ci].kind;
        if (ki !== "eth" && ki !== "pwr" && kj !== "eth" && kj !== "pwr") continue;      // sensor cables nest side by side by nature
        // two 24 V cables of one source device leave neighbouring sockets (DN4237: Ch1/Ch2 and Ch3/Ch4, 15 px apart): they start side by side by nature
        if (ki === "pwr" && kj === "pwr" && res.cables[segs[i].ci].src === res.cables[segs[j].ci].src) continue;
        var hz = horiz(segs[i]), gap = hz ? Math.abs(segs[i].a.y - segs[j].a.y) : Math.abs(segs[i].a.x - segs[j].a.x);
        if (gap < 0.5 || gap > TIGHT_GAP) continue;
        var l1 = hz ? Math.min(segs[i].a.x, segs[i].b.x) : Math.min(segs[i].a.y, segs[i].b.y), h1 = hz ? Math.max(segs[i].a.x, segs[i].b.x) : Math.max(segs[i].a.y, segs[i].b.y);
        var l2 = hz ? Math.min(segs[j].a.x, segs[j].b.x) : Math.min(segs[j].a.y, segs[j].b.y), h2 = hz ? Math.max(segs[j].a.x, segs[j].b.x) : Math.max(segs[j].a.y, segs[j].b.y);
        if (Math.min(h1, h2) - Math.max(l1, l2) >= TIGHT_LEN) tight++;
      }
    }
    for (i = 0; i < segs.length; i++) {
      for (j = i + 1; j < segs.length; j++) {
        if (segs[i].ci === segs[j].ci || horiz(segs[i]) === horiz(segs[j])) continue;
        var h = horiz(segs[i]) ? segs[i] : segs[j], v = h === segs[i] ? segs[j] : segs[i];
        var x = v.a.x, y = h.a.y;
        if (x > Math.min(h.a.x, h.b.x) + 1 && x < Math.max(h.a.x, h.b.x) - 1 && y > Math.min(v.a.y, v.b.y) + 1 && y < Math.max(v.a.y, v.b.y) - 1) {
          var k1 = res.cables[segs[i].ci].kind, k2 = res.cables[segs[j].ci].kind;
          // 24 V and Ethernet crossing each other (or their own kind) is an accepted crossover, not a conflict
          if ((k1 === "pwr" || k1 === "eth") && (k2 === "pwr" || k2 === "eth")) { if (k1 === k2) soft++; else mixed++; } else crossings++;
        }
      }
    }
    segs.forEach(function (s) {
      var c = res.cables[s.ci];
      res.nodes.forEach(function (n) {
        if (n.id === c.src || n.id === c.tgt) {
          // v2: the cable of a sensor must reach its connector from outside, not run through the middle of the sensor itself
          if (n.role !== "sensor" || n.id !== c.tgt || !(c.eny < 0.15 || c.eny > 0.85)) return;
          var ix0 = n.x + 0.2 * n.w, ix1 = n.x + 0.8 * n.w, iy0 = n.y + 0.15 * n.h, iy1 = n.y + 0.85 * n.h;
          if (horiz(s) ? (s.a.y > iy0 && s.a.y < iy1 && Math.min(s.a.x, s.b.x) < ix1 && Math.max(s.a.x, s.b.x) > ix0)
            : (s.a.x > ix0 && s.a.x < ix1 && Math.min(s.a.y, s.b.y) < iy1 && Math.max(s.a.y, s.b.y) > iy0)) through++;
          return;
        }
        var x0 = n.x + 2, y0 = n.y + 2, x1 = n.x + n.w - 2, y1 = n.y + n.h - 2;
        if (horiz(s) ? (s.a.y > y0 && s.a.y < y1 && Math.min(s.a.x, s.b.x) < x1 && Math.max(s.a.x, s.b.x) > x0)
          : (s.a.x > x0 && s.a.x < x1 && Math.min(s.a.y, s.b.y) < y1 && Math.max(s.a.y, s.b.y) > y0)) through++;
      });
    });
    for (i = 0; i < res.nodes.length; i++) {
      for (j = i + 1; j < res.nodes.length; j++) {
        var p = res.nodes[i], q = res.nodes[j];
        if (p.x + 2 < q.x + q.w && q.x + 2 < p.x + p.w && p.y + 2 < q.y + q.h && q.y + 2 < p.y + p.h) overlaps++;
      }
    }
    res.cables.forEach(function (c) { if (c.needsRoute && !(c.wps && c.wps.length)) through++; });
    var labels = 0;
    res.nodes.forEach(function (n) { labels += bestLabel(n, segs, res.nodes).hits; });
    // reading order: the controller sits higher than the power supply (a supply whose top is less than 30 px below the controller's top counts); displays,
    // whose ports are at the bottom, are laid out by their own rules
    var order = 0;
    res.nodes.forEach(function (c) {
      if (c.role !== "plc" || c.isCr) return;
      res.nodes.forEach(function (p) { if (p.role === "psu" && p.y < c.y + 30) order++; });
    });
    var area = res.bounds.w * res.bounds.h;
    // the diagram is shown on a 16:9 slide: the smaller it has to be shrunk to fit, the harder it is to read
    var fit = Math.min(1, 1280 / res.bounds.w, 720 / res.bounds.h);
    return {
      length: Math.round(length), detour: Math.round(detour), wiggle: wiggle, loops: Math.round(loops), loopCables: loopCables, crossings: crossings, junctions: soft + mixed, through: through, overlaps: overlaps, labels: labels, order: order, tight: tight, area: Math.round(area), fit: Math.round(fit * 100) / 100,
      cost: CROSS_COST * crossings + 6000 * (through + overlaps) + 1800 * labels + ORDER_COST * order + TIGHT_COST * tight - (res.tiered ? TIER_BONUS : 0) + 600 * soft + 150 * mixed + LOOP_COST * loops + DETOUR_COST * detour + BEND_COST * wiggle + length + 0.0004 * area + 6000 * (1 - fit)
    };
  }

  // candidate layouts worth trying for this set of devices (the first one is the default)
  function variantsFor(nodes) {
    var hasHub = nodes.some(function (n) { return n.role === "hub"; });
    var sensors = nodes.filter(function (n) { return n.role === "sensor"; });
    var anyBottom = sensors.some(function (n) { return n.points && n.points.length && n.points[0][1] > 0.5; });
    var hubSides = hasHub ? ["right", "left"] : ["right"];
    var splits = sensors.length >= 3 ? ["balanced", "right", "left"] : ["balanced"];
    var tops = anyBottom ? (FORCE_TOP === true ? [true] : FORCE_TOP === false ? [false] : [true, false]) : [true];
    var hasCtl = nodes.some(function (n) { return n.role === "plc" || n.role === "cr"; }), hasPsu = nodes.some(function (n) { return n.role === "psu"; });
    var hasSw = nodes.some(function (n) { return n.role === "switch"; });
    var orders = (hasCtl && hasPsu) ? ["default", "psu-first"] : ["default"];
    if (hasSw && nodes.some(function (n) { return n.role === "plc"; })) orders.push("ctl-top");
    if (hasCtl && hasPsu) orders.push("row");
    if (nodes.some(function (n) { return n.role === "plc"; }) && nodes.some(function (n) { return n.role === "master"; })) orders.push("tiers");
    var list = [];
    var stacks = nodes.filter(function (n) { return n.role === "master"; }).length > 1 ? [false, true] : [false];
    var staggers = sensors.length >= 5 ? [false, 3, 2] : [false];
    var hasMaster = nodes.some(function (n) { return n.role === "master"; });
    var sides = hasMaster && sensors.length >= 3 ? [false, true] : [false];

    stacks.forEach(function (stack) {
    staggers.forEach(function (stagger) {
    ["aligned", "column"].forEach(function (src) {
      orders.forEach(function (order) {
        // the staggered layouts are only tried with the default source placement, to keep the number of candidates down
        if (stagger && src !== "aligned") return;
        if (order === "tiers" && src !== "column") return;
        sides.forEach(function (side) {
        if (side && (stagger || src !== "aligned")) return;
        tops.forEach(function (top) {
          splits.forEach(function (split) {
            hubSides.forEach(function (hubSide) { list.push({ sources: src, srcOrder: order, topRow: top, split: split, hubSide: hubSide, stack: stack, stagger: stagger, side: side }); });
          });
        });
        });
      });
    });
    });
    });
    return list;
  }

  // ------------------------------------------------------------------
  // Grid router: orthogonal A* with penalties for turns, crossings and overlaps with cables
  // that are already routed. Devices are obstacles; ports are entered along their own direction.
  // ------------------------------------------------------------------
  var GRID = 10, TURN = 40, CROSS = 400, SOFT_CROSS = 20, OVERLAP = 1500, STUB = 14, NEAR = 22, CLEAR = 8;
  // a cable running in the lane next to another cable's (10 px, so 6 px of air round a 4 px cable) or two lanes over (20 px) costs extra per cell: parallel cables
  // keep a gap where there is room. Cables of the same net (the Ethernet bus, the 24 V bus) may still share one lane, but not sit in neighbouring ones.
  var PAR1 = 15, PAR2 = 0, PAR_IO = 6, AUXTOP = true, PWRNET = 2;
  // cost of one crossing of two cables in the layout score (the router's own CROSS is the same idea, in grid steps). A crossing is drawn as a hop (the page
  // gives every cable jumpStyle=arc), so it is a small blemish, not a fault: what it must be worth is the detour a cable would otherwise make round a device.
  var CROSS_COST = 900, LOOP_COST = 20, LOOP_MARGIN = 40, DETOUR_COST = 2, BEND_COST = 40, DETOUR_FREE = 80, BENDS_FREE = 3, ORDER_COST = 500, TIER_BONUS = 3500, TIGHT_COST = 800, TIGHT_GAP = 16, TIGHT_LEN = 30, FORCE_TOP = null;
  function setTune(o) {
    if (o.cross != null) CROSS = o.cross;
    if (o.crossCost != null) CROSS_COST = o.crossCost;
    if (o.loopCost != null) LOOP_COST = o.loopCost;
    if (o.loopMargin != null) LOOP_MARGIN = o.loopMargin;
    if (o.detourCost != null) DETOUR_COST = o.detourCost;
    if (o.bendCost != null) BEND_COST = o.bendCost;
    if (o.forceTop !== undefined) FORCE_TOP = o.forceTop;
    if (o.par1 != null) PAR1 = o.par1;
    if (o.par2 != null) PAR2 = o.par2;
    if (o.auxTop != null) AUXTOP = o.auxTop;
    if (o.pwrNet != null) PWRNET = o.pwrNet;
    if (o.tightCost != null) TIGHT_COST = o.tightCost;
  }
  var DX = [1, 0, -1, 0], DY = [0, 1, 0, -1]; // east, south, west, north
  function dirIndex(name) { return name === "east" ? 0 : name === "south" ? 1 : name === "west" ? 2 : 3; }

  // tight (wire in place): a cable whose port stub lies in the 8 px margin of a device drawn close beside it is routed past the devices' outlines instead
  // (their bodies stay blocked), rather than not at all
  function gridRoute(res, mode, tight) {
    var nodes = res.nodes, byId = {}, minX = Infinity, minY = Infinity, maxX = 0, maxY = 0;
    nodes.forEach(function (n) {
      byId[n.id] = n;
      minX = Math.min(minX, n.x); minY = Math.min(minY, n.y);
      maxX = Math.max(maxX, n.x + n.w); maxY = Math.max(maxY, n.y + n.h);
    });
    // a drawing made by hand (wire in place) can have devices left of or above the page origin: the grid then starts beyond them
    var ox = minX < 8 ? Math.floor(minX - 100) : Math.max(8, minX - 100), oy = minY < 8 ? Math.floor(minY - 100) : Math.max(8, minY - 100);
    var W = Math.ceil((maxX + 100 - ox) / GRID) + 1, H = Math.ceil((maxY + 100 - oy) / GRID) + 1, N = W * H;
    var useH = new Int32Array(N), useV = new Int32Array(N);
    var dist = new Float32Array(N * 4), prev = new Int32Array(N * 4), free = new Int8Array(N);
    var out = res.cables.map(function () { return null; });
    // grid index range of the cells strictly inside a device grown by m px
    function rng(n, m) {
      return [Math.max(0, Math.floor((n.x - m - ox) / GRID) + 1), Math.min(W - 1, Math.ceil((n.x + n.w + m - ox) / GRID) - 1),
        Math.max(0, Math.floor((n.y - m - oy) / GRID) + 1), Math.min(H - 1, Math.ceil((n.y + n.h + m - oy) / GRID) - 1)];
    }
    function inR(r, gx, gy) { return gx >= r[0] && gx <= r[1] && gy >= r[2] && gy <= r[3]; }
    // cnt: how many devices cover a cell (grown by 8 px). near: cells within NEAR px of a device cost a little extra,
    // so a cable keeps a gap to the devices where there is room
    var cnt = new Int8Array(N), cnt0 = tight ? new Int8Array(N) : null, near = new Uint8Array(N), infl = {}, exact = {};
    nodes.forEach(function (n) {
      infl[n.id] = rng(n, 8); exact[n.id] = rng(n, 0);
      var r = infl[n.id], q = rng(n, NEAR), x, y;
      for (y = r[2]; y <= r[3]; y++) for (x = r[0]; x <= r[1]; x++) cnt[y * W + x]++;
      for (y = q[2]; y <= q[3]; y++) for (x = q[0]; x <= q[1]; x++) near[y * W + x] = 1;
      if (cnt0) { var e = exact[n.id]; for (y = e[2]; y <= e[3]; y++) for (x = e[0]; x <= e[1]; x++) cnt0[y * W + x]++; }
    });
    // routing order matters: whatever is routed first claims the best lanes. Mode 0 trunks first,
    // 1 sensor cables first, 2 Ethernet, then sensor cables, then power last
    var rank = mode === 1 ? { io: 0, sio: 0, eth: 1, pwr: 2 } : mode === 2 ? { eth: 0, io: 1, sio: 1, pwr: 2 } : { eth: 0, pwr: 1, io: 2, sio: 2 };

    function port(n, fx, fy) { return { x: n.x + n.w * fx, y: n.y + n.h * fy }; }
    function cellX(x) { return Math.round((x - ox) / GRID); }
    function cellY(y) { return Math.round((y - oy) / GRID); }

    var items = res.cables.map(function (c, ci) {
      var s = byId[c.src], t = byId[c.tgt], a = port(s, c.ex, c.ey), b = port(t, c.enx, c.eny);
      return { ci: ci, c: c, s: s, t: t, a: a, b: b, len: Math.abs(a.x - b.x) + Math.abs(a.y - b.y) };
    });
    items.sort(function (p, q) { return (rank[p.c.kind] - rank[q.c.kind]) || (p.len - q.len); });

    // stub cells just outside a port, on the port line
    function stubCell(n, p, d) {
      if (d === 0 || d === 2) return { x: d === 0 ? Math.ceil((n.x + n.w + STUB - ox) / GRID) : Math.floor((n.x - STUB - ox) / GRID), y: cellY(p.y) };
      return { x: cellX(p.x), y: d === 1 ? Math.ceil((n.y + n.h + STUB - oy) / GRID) : Math.floor((n.y - STUB - oy) / GRID) };
    }
    // nets: Ethernet = 1 (one bus), each sensor cable its own (3 + index), 24 V one per source device (1000 + n): the cables of one supply may share a
    // lane (a bus), but a cable from a splitter output or a master's power out may not run on the supply's lanes, or it would look joined to them
    var pwrNet = {};
    function netOf(c, ci) {
      if (c.kind === "eth") return 1;
      if (c.kind !== "pwr") return 3 + ci;
      var k = PWRNET === 0 ? "" : PWRNET === 1 ? c.src + "|" + c.ex + "," + c.ey : c.src;
      if (pwrNet[k] == null) pwrNet[k] = 1000 + Object.keys(pwrNet).length;
      return pwrNet[k];
    }
    function isTrunk(n) { return n === 1 || n >= 1000; }
    // reserve the straight stub from every port before anything is routed, so no cable crosses another's stub
    function markLine(p, g, d, net) {
      var horiz = d === 0 || d === 2, x = cellX(p.x), y = cellY(p.y);
      if (horiz) { for (var i = Math.min(x, g.x); i <= Math.max(x, g.x); i++) if (i >= 0 && i < W && g.y >= 0 && g.y < H) useH[g.y * W + i] = net; }
      else { for (var j = Math.min(y, g.y); j <= Math.max(y, g.y); j++) if (j >= 0 && j < H && g.x >= 0 && g.x < W) useV[j * W + g.x] = net; }
    }
    items.forEach(function (it) {
      var net = netOf(it.c, it.ci);
      markLine(it.a, stubCell(it.s, it.a, dirIndex(it.c.srcDir)), dirIndex(it.c.srcDir), net);
      markLine(it.b, stubCell(it.t, it.b, dirIndex(it.c.tgtDir)), dirIndex(it.c.tgtDir), net);
    });

    // heap of [f, state]
    function Heap() { this.k = []; this.v = []; }
    Heap.prototype.push = function (key, val) {
      var k = this.k, v = this.v, i = k.length; k.push(key); v.push(val);
      while (i > 0) { var p = (i - 1) >> 1; if (k[p] <= k[i]) break; var tk = k[p]; k[p] = k[i]; k[i] = tk; var tv = v[p]; v[p] = v[i]; v[i] = tv; i = p; }
    };
    Heap.prototype.pop = function () {
      var k = this.k, v = this.v, top = v[0], lk = k.pop(), lv = v.pop();
      if (k.length) {
        k[0] = lk; v[0] = lv; var i = 0, n = k.length;
        for (;;) { var l = 2 * i + 1, r = l + 1, m = i;
          if (l < n && k[l] < k[m]) m = l; if (r < n && k[r] < k[m]) m = r; if (m === i) break;
          var tk = k[m]; k[m] = k[i]; k[i] = tk; var tv = v[m]; v[m] = v[i]; v[i] = tv; i = m; }
      }
      return top;
    };

    items.forEach(function (it) {
      var c = it.c, net = netOf(c, it.ci);
      // the cable's own two devices are not obstacles (their bodies, not the 8 px margin, are)
      var rs1 = infl[it.s.id], rs0 = exact[it.s.id], rt1 = infl[it.t.id], rt0 = exact[it.t.id], byOutline = false;
      function isFree(gx, gy) {
        if (gx < 0 || gy < 0 || gx >= W || gy >= H) return false;
        if (byOutline) return cnt0[gy * W + gx] <= 0;
        var k = cnt[gy * W + gx];
        if (inR(rs1, gx, gy)) k--;
        if (inR(rt1, gx, gy)) k--;
        if (inR(rs0, gx, gy)) k++;
        if (inR(rt0, gx, gy)) k++;
        return k <= 0;
      }
      var sd = dirIndex(c.srcDir), td = dirIndex(c.tgtDir), arrive = (td + 2) % 4;
      var sg = stubCell(it.s, it.a, sd), tg = stubCell(it.t, it.b, td);
      if ((!isFree(sg.x, sg.y) || !isFree(tg.x, tg.y)) && cnt0) byOutline = true;
      if (!isFree(sg.x, sg.y) || !isFree(tg.x, tg.y)) return;

      dist.fill(Infinity);
      var heap = new Heap(), start = (sg.y * W + sg.x) * 4 + sd, expansions = 0, goal = -1;
      dist[start] = 0; prev[start] = -1;
      heap.push(0, start);
      while (heap.v.length && expansions < 250000) {
        var cur = heap.pop(); expansions++;
        var d = cur & 3, cell = cur >> 2, cx = cell % W, cy = (cell - cx) / W, g = dist[cur];
        if (cx === tg.x && cy === tg.y && d === arrive) { goal = cur; break; }
        for (var nd = 0; nd < 4; nd++) {
          if (nd === ((d + 2) & 3)) continue;
          var nx = cx + DX[nd], ny = cy + DY[nd];
          if (!isFree(nx, ny)) continue;
          var ncell = ny * W + nx, step = GRID + (nd !== d ? TURN : 0) + (near[ncell] ? CLEAR : 0);
          // a 24 V cable crossing the Ethernet bus (or the reverse) is an accepted crossover, far cheaper than crossing a sensor cable
          function crossOf(owner) { return isTrunk(owner) && isTrunk(net) ? SOFT_CROSS : CROSS; }
          if (nd === 0 || nd === 2) {
            if (useV[ncell] && useV[ncell] !== net) step += crossOf(useV[ncell]);
            if (useH[ncell] && useH[ncell] !== net) step += OVERLAP;
          } else {
            if (useH[ncell] && useH[ncell] !== net) step += crossOf(useH[ncell]);
            if (useV[ncell] && useV[ncell] !== net) step += OVERLAP;
          }
          // parallel neighbours: for a move along a row, the rows above and below (a move along a column: the columns beside) that another net uses in the same direction
          // (only where an Ethernet or 24 V cable is one of the two: the sensor cables of a hub nest in neighbouring lanes by nature)
          var use = nd === 0 || nd === 2 ? useH : useV, o1 = nd === 0 || nd === 2 ? W : 1;
          if (PAR1 || PAR2) {
            var inb = nd === 0 || nd === 2 ? ny : nx, lim = nd === 0 || nd === 2 ? H : W, a1 = inb - 1 >= 0 ? use[ncell - o1] : 0, b1 = inb + 1 < lim ? use[ncell + o1] : 0;
            if (a1 || b1) {
              if (isTrunk(net) || (a1 && isTrunk(a1)) || (b1 && isTrunk(b1))) step += PAR1;
              else if (PAR_IO && ((a1 && a1 !== net) || (b1 && b1 !== net))) step += PAR_IO;
            }
            else {
              var a2 = inb - 2 >= 0 ? use[ncell - 2 * o1] : 0, b2 = inb + 2 < lim ? use[ncell + 2 * o1] : 0;
              if (((a2 && a2 !== net) || (b2 && b2 !== net)) && (isTrunk(net) || (a2 && isTrunk(a2)) || (b2 && isTrunk(b2)))) step += PAR2;
            }
          }
          var ns = ncell * 4 + nd, ng = g + step;
          if (ng < dist[ns]) {
            dist[ns] = ng; prev[ns] = cur;
            heap.push(ng + (Math.abs(nx - tg.x) + Math.abs(ny - tg.y)) * GRID, ns);
          }
        }
      }
      if (goal < 0) return;
      // cells from start to goal
      var cells = [];
      for (var s = goal; s !== -1; s = prev[s]) { var cc = s >> 2; cells.push({ x: cc % W, y: (cc - (cc % W)) / W, d: s & 3 }); }
      cells.reverse();
      // mark the cells as used
      cells.forEach(function (q, i) {
        var id = q.y * W + q.x, nxt = cells[i + 1], pr = cells[i - 1];
        var horiz = (nxt && nxt.y === q.y) || (pr && pr.y === q.y), vert = (nxt && nxt.x === q.x) || (pr && pr.x === q.x);
        if (horiz) useH[id] = net;
        if (vert) useV[id] = net;
      });
      // corner points in diagram coordinates
      var pts = [];
      cells.forEach(function (q, i) {
        var nxt = cells[i + 1], pr = cells[i - 1];
        if (!pr || !nxt || (pr.x === q.x) !== (nxt.x === q.x) || (pr.y === q.y) !== (nxt.y === q.y)) {
          pts.push({ x: ox + q.x * GRID, y: oy + q.y * GRID, gx: q.x, gy: q.y });
        }
      });
      // the first and last runs sit exactly on the port lines
      var sHoriz = sd === 0 || sd === 2, tHoriz = td === 0 || td === 2, k;
      var singleRun = pts.length <= 2 || pts.every(function (p) { return sHoriz ? p.gy === sg.y : p.gx === sg.x; });
      if (singleRun && sHoriz === tHoriz && Math.abs((sHoriz ? it.a.y - it.b.y : it.a.x - it.b.x)) > 0.5) {
        // both ports on one grid line but not exactly aligned: one small jog in the middle
        var p0 = pts[0], p1 = pts[pts.length - 1];
        if (sHoriz) { var xm = Math.round((p0.x + p1.x) / 2); pts = [{ x: p0.x, y: it.a.y }, { x: xm, y: it.a.y }, { x: xm, y: it.b.y }, { x: p1.x, y: it.b.y }]; }
        else { var ym = Math.round((p0.y + p1.y) / 2); pts = [{ x: it.a.x, y: p0.y }, { x: it.a.x, y: ym }, { x: it.b.x, y: ym }, { x: it.b.x, y: p1.y }]; }
      } else {
        if (sHoriz) { for (k = 0; k < pts.length && pts[k].gy === sg.y; k++) pts[k].y = it.a.y; }
        else { for (k = 0; k < pts.length && pts[k].gx === sg.x; k++) pts[k].x = it.a.x; }
        if (tHoriz) { for (k = pts.length - 1; k >= 0 && pts[k].gy === tg.y; k--) pts[k].y = it.b.y; }
        else { for (k = pts.length - 1; k >= 0 && pts[k].gx === tg.x; k--) pts[k].x = it.b.x; }
      }
      // drop duplicates and degenerate corners
      var clean = [];
      pts.forEach(function (p) {
        var l = clean[clean.length - 1];
        if (l && Math.abs(l.x - p.x) < 0.5 && Math.abs(l.y - p.y) < 0.5) return;
        clean.push({ x: Math.round(p.x * 10) / 10, y: Math.round(p.y * 10) / 10 });
      });
      out[it.ci] = clean;
    });
    return out;
  }

  // v2: when nothing sits above the first row of devices (no controller, switch or top sensors) slide the finished drawing up, so the page
  // has no empty band under the title block (title, customer line and legend end at about y = 110)
  function normalizeTop(res) {
    var topMost = Infinity;
    res.nodes.forEach(function (n) { topMost = Math.min(topMost, n.y - 26); });
    res.cables.forEach(function (c) { (c.wps || []).forEach(function (p) { topMost = Math.min(topMost, p.y); }); });
    var shift = topMost > 120 ? Math.round(topMost - 120) : 0;
    if (!shift) return;
    res.nodes.forEach(function (n) { n.y -= shift; });
    res.cables = res.cables.map(function (c) { return Object.assign({}, c, { wps: (c.wps || []).map(function (p) { return { x: p.x, y: p.y - shift }; }) }); });
    res.bounds = { w: res.bounds.w, h: Math.max(560, res.bounds.h - shift) };
    res.score = score(res);
  }

  // wire in place: the devices keep the positions they have (nodes x / y); the same rules decide what is wired to what, the ports are matched to where the devices
  // sit, and the grid router draws every cable (each of its three routing orders is tried, the cleanest wins). A cable the router finds no way for (devices
  // drawn touching each other) keeps no waypoints, so draw.io routes it itself; res.unrouted counts them.
  function planKeep(nodes, opts) {
    var best = null, seen = {}, fallback = null;
    [0, 1, 2.5].forEach(function (up) {
      if (best && !best.score.crossings && !best.score.through && !best.score.overlaps && !best.unrouted) return;
      var base = planOnce(nodes.map(function (n) { return Object.assign({}, n); }), Object.assign({}, opts, { v: {}, keepUp: up }));
      base.routing = "hand";
      fallback = fallback || base;
      // a pull that changes no port gives the same drawing
      var sig = base.cables.map(function (c) { return c.src + ">" + c.tgt + "@" + c.ex + "," + c.ey; }).join("|");
      if (seen[sig]) return;
      seen[sig] = true;
      var clean = false;
      [0, 1, 2].forEach(function (mode) {
        if (clean) return;
        var routed;
        try { routed = gridRoute(base, mode, true); } catch (e) { return; }
        var alt = Object.assign({}, base, { cables: base.cables.map(function (c, i) { return Object.assign({}, c, { wps: routed[i] || [] }); }), routing: "grid" });
        alt.unrouted = routed.filter(function (r) { return !r; }).length;
        alt.score = score(alt);
        if (!alt.score.crossings && !alt.score.through && !alt.score.overlaps && !alt.unrouted) clean = true;
        if (!best || alt.unrouted < best.unrouted || (alt.unrouted === best.unrouted && alt.score.cost < best.score.cost)) best = alt;
      });
    });
    if (!best) {
      best = Object.assign({}, fallback, { cables: fallback.cables.map(function (c) { return Object.assign({}, c, { wps: [] }); }) });
      best.unrouted = best.cables.length;
      best.score = score(best);
    }
    var mx = 0, my = 0;
    best.nodes.forEach(function (n) { mx = Math.max(mx, n.x + n.w); my = Math.max(my, n.y + n.h); });
    best.cables.forEach(function (c) { (c.wps || []).forEach(function (p) { mx = Math.max(mx, p.x); my = Math.max(my, p.y); }); });
    best.bounds = { w: Math.round(Math.max(900, mx + 60)), h: Math.round(Math.max(560, my + 70)) };
    best.score = score(best);
    best.kept = true;
    return best;
  }

  // plans every candidate layout, grid-routes the most promising ones and keeps the lowest cost
  // (opts.quick: single default layout, hand routing only - for the live preview, which only needs capacity and warnings)
  function plan(nodes, opts) {
    if (opts && opts.quick) return planOnce(nodes.map(function (n) { return Object.assign({}, n); }), opts);
    if (opts && opts.keep) return planKeep(nodes, opts);
    var cands = [], seen = {};
    variantsFor(nodes).forEach(function (v) {
      var clone = nodes.map(function (n) { return Object.assign({}, n); });
      var res;
      try { res = planOnce(clone, Object.assign({}, opts, { v: v })); } catch (e) { return; }
      // most variants give the same drawing (an option that does not apply to this system): score each drawing once
      var sig = res.nodes.map(function (n) { return n.id + ":" + n.x + "," + n.y; }).join("|") + "#" +
        res.cables.map(function (c) { return (c.wps || []).map(function (w) { return Math.round(w.x) + "," + Math.round(w.y); }).join(";"); }).join("|");
      if (seen[sig]) return;
      seen[sig] = true;
      res.score = score(res); res.variant = v; res.routing = "hand";
      cands.push(res);
    });
    if (!cands.length) return planOnce(nodes.map(function (n) { return Object.assign({}, n); }), opts);
    cands.sort(function (a, b) { return a.score.cost - b.score.cost; });
    var best = cands[0];
    // every routed result, so a compact layout (masters wrapped into rows, sensors staggered in two tiers) can win when it is as clean
    var all = cands.slice();
    function family(r) { return (r.variant.stack ? "s" : "-") + (r.variant.stagger ? "g" + r.variant.stagger : "-") + (r.variant.side ? "d" : "-"); }
    if (!(opts && opts.noGrid)) {
      // the cheap ranking cannot see what the grid router will manage, so route the top few, one of each source order and the best of each layout family
      var pool = cands.slice(0, nodes.length > 18 ? 3 : 6), seen = {}, skipped = [];
      pool.forEach(function (r) { seen[r.variant.srcOrder] = true; seen[family(r)] = true; });
      cands.forEach(function (r) {
        if (!seen[r.variant.srcOrder]) { seen[r.variant.srcOrder] = true; pool.push(r); }
        // a compact family only matters when it is clearly smaller than the best layout (the final pick demands 0.03 more fit)
        if (!seen[family(r)]) {
          seen[family(r)] = true;
          if (r.score.fit >= cands[0].score.fit + 0.02) pool.push(r); else skipped.push(r);
        }
      });
      var routePool = function (list) { list.forEach(function (r) {
        var clean = false;
        [0, 1, 2].forEach(function (mode) {
          if (clean) return;
          try {
            var routed = gridRoute(r, mode);
            var alt = Object.assign({}, r, { cables: r.cables.map(function (c, i) { return routed[i] ? Object.assign({}, c, { wps: routed[i] }) : c; }) });
            alt.score = score(alt); alt.routing = "grid";
            all.push(alt);
            if (alt.score.cost < best.score.cost) best = alt;
            if (!alt.score.crossings && !alt.score.through && !alt.score.overlaps) clean = true;
          } catch (e) { /* keep the hand routing */ }
        });
      }); };
      routePool(pool);
      // the families skipped above rarely matter; when nothing came out clean they are the fallback
      if (best.score.crossings || best.score.through || best.score.overlaps) routePool(skipped);
    }
    var base = best, pick = best;
    all.forEach(function (c) {
      if ((base.tiered && !c.tiered) || c.score.order > base.score.order || c.score.crossings > base.score.crossings || c.score.through > base.score.through || c.score.overlaps > base.score.overlaps || c.score.labels > base.score.labels) return;
      // a more compact drawing must not be a loopier one: slide fit decides only between drawings that are as tidy
      if (c.score.loops > base.score.loops || c.score.detour > base.score.detour + 60) return;
      if (c.score.fit < base.score.fit + 0.03) return;
      if (c.score.fit > pick.score.fit + 0.005 || (Math.abs(c.score.fit - pick.score.fit) <= 0.005 && c.score.cost < pick.score.cost)) pick = c;
    });
    normalizeTop(pick);
    assignLabels(pick);
    if (opts && opts.debug) pick._all = all.map(function (c) { return { routing: c.routing, variant: c.variant, score: c.score, nodes: c.nodes.map(function (n) { return { id: n.id, label: n.label, x: n.x, y: n.y, w: n.w, h: n.h, role: n.role }; }), routes: routes(c) }; });
    return pick;
  }

  // ---- flipped pictures ---------------------------------------------------------------------------------------------------
  // A picture can be drawn mirrored (flipV: upside down, flipH: left to right); draw.io mirrors its connection points with it, so what changes is where the
  // ports face. A state is "", "v", "h" or "hv" (true means "v"). Two things use it:
  // - sensors with a single connector at the bottom of their picture (opts.flip: "0" off, "auto" per sensor, "1" all). Whether the flip helps depends on where
  //   the sensor ends up: above its master or hub the bottom connector already faces it, below it the flip keeps the cable from looping round the sensor. So:
  //   plan without flips and with all of them, flip every sensor that landed below its parent (and unflip those above it), repeat until that settles, then try
  //   toggling each sensor on its own while the time budget lasts.
  // - small devices whose ports can face any way, such as a power splitter: each of the four orientations is tried (the ids in opts.orient), because the cables
  //   that wrap round the body of a splitter facing the wrong way are the commonest loops.
  // The cheapest plan wins; at equal cost, fewer flips. nodes carry the library points; eligible / fixed are {id: true | state}: fixed ones keep their state,
  // eligible ones are decided. Returns {plan, flipped: {id: state}} (only the flipped ones).
  function stateOf(v) { return v === true ? "v" : (v || ""); }
  function planWithFlips(nodes, flipSet, opts) {
    return plan(nodes.map(function (n) {
      var c = Object.assign({}, n), st = stateOf(flipSet[n.id]);
      if (st) c.points = n.points.map(function (p) { return [st.indexOf("h") >= 0 ? 1 - p[0] : p[0], st.indexOf("v") >= 0 ? 1 - p[1] : p[1]].concat(p.slice(2)); });
      return c;
    }), opts);
  }
  function planAutoFlip(nodes, eligible, fixed, opts) {
    var mode = (opts && opts.flip) || "auto", budget = opts && opts.flipBudget != null ? opts.flipBudget : 2500, t0 = Date.now();
    var orient = (opts && opts.orient) || {};
    var ids = nodes.filter(function (n) { return eligible[n.id] && !fixed[n.id] && !orient[n.id]; }).map(function (n) { return n.id; });
    var oids = nodes.filter(function (n) { return orient[n.id] && !fixed[n.id]; }).map(function (n) { return n.id; });
    var both = ids.concat(oids), base = {};
    nodes.forEach(function (n) { if (fixed[n.id] && stateOf(fixed[n.id])) base[n.id] = stateOf(fixed[n.id]); });
    var cache = {};
    function size(r) { return Object.keys(r.flipped).length; }
    function run(set) {
      var key = both.map(function (id) { return stateOf(set[id]); }).join("|");
      if (!cache[key]) {
        var fl = Object.assign({}, base); both.forEach(function (id) { if (stateOf(set[id])) fl[id] = stateOf(set[id]); });
        cache[key] = { plan: planWithFlips(nodes, fl, opts), flipped: fl, key: key };
      }
      return cache[key];
    }
    function better(a, b) {
      var d = a.plan.score.cost - b.plan.score.cost;
      return d < -0.5 || (Math.abs(d) <= 0.5 && size(a) < size(b));
    }
    // a splitter turned round costs nothing in looks, so its orientation is judged by how tidy the cables are (crossings, loops, detours, bends: the score
    // without its length and page-fit terms), as long as the page does not get clearly worse and the cables not clearly longer; the sensors' flips keep the
    // whole score
    function tidy(r) { var sc = r.plan.score; return sc.cost - sc.length - 6000 * (1 - sc.fit) - 0.0004 * sc.area; }
    function betterOrient(a, b) {
      var sa = a.plan.score, sb = b.plan.score;
      if (sa.fit < sb.fit - 0.05 || sa.length > sb.length * 1.2 + 50) return false;
      var d = tidy(a) - tidy(b);
      return d < -0.5 || (Math.abs(d) <= 0.5 && size(a) < size(b));
    }
    function current(r) { var set = {}; both.forEach(function (id) { if (r.flipped[id]) set[id] = r.flipped[id]; }); return set; }
    var none = run({}), best = none;
    if (ids.length && mode !== "0") {
      var all = {}; ids.forEach(function (id) { all[id] = "v"; });
      var ra = run(all);
      if (mode === "1") best = ra;
      else {
        best = better(ra, none) ? ra : none;
        // a sensor below its parent gets flipped, one above it does not
        var suggest = function (r) {
          var set = current(r), at = {}; r.plan.nodes.forEach(function (n) { at[n.id] = n; });
          ids.forEach(function (id) {
            var n = at[id], par = null;
            r.plan.cables.forEach(function (c) { if (c.tgt === id) par = at[c.src]; else if (c.src === id && !par) par = at[c.tgt]; });
            if (n && par && n.y + n.h / 2 > par.y + par.h / 2) set[id] = "v"; else delete set[id];
          });
          return set;
        };
        [none, ra, best].forEach(function (r) { var c = run(suggest(r)); if (better(c, best)) best = c; });
        for (var it = 0; it < 3; it++) {
          var c = run(suggest(best));
          if (c === best || !better(c, best)) break;
          best = c;
        }
        // each sensor on its own: toggle it, keep the toggle when the plan gets cheaper
        for (var pass = 0; pass < 2; pass++) {
          var changed = false;
          for (var i = 0; i < ids.length && Date.now() - t0 < budget; i++) {
            var set = current(best);
            if (set[ids[i]]) delete set[ids[i]]; else set[ids[i]] = "v";
            var t = run(set);
            if (better(t, best)) { best = t; changed = true; }
          }
          if (!changed) break;
        }
      }
    }
    // each splitter in each of its orientations, in turn (a second round when the first changed something, as the splitters can affect each other)
    var t1 = Date.now();
    // opts.orientForce ("h", "v", "hv"): every such device gets that state, no search (for tests)
    if (opts && opts.orientForce && oids.length) { var fs = current(best); oids.forEach(function (id) { fs[id] = opts.orientForce; }); best = run(fs); oids.length = 0; }
    for (var round = 0; round < 2 && oids.length; round++) {
      var moved = false;
      oids.forEach(function (id) {
        ["h", "v", "hv", ""].forEach(function (st) {
          if (Date.now() - t1 > 1500 || (best.flipped[id] || "") === st) return;
          var set = current(best); if (st) set[id] = st; else delete set[id];
          var t = run(set);
          if (betterOrient(t, best)) { best = t; moved = true; }
        });
      });
      if (!moved) break;
    }
    return best;
  }

  return { planAutoFlip: planAutoFlip, planWithFlips: planWithFlips, setTune: setTune, setPortTable: setPortTable, setSplitterTable: setSplitterTable, splitterPinSpec: splitterPinSpec, evalSplitter: evalSplitter, setClassB: setClassB, needsClassB: needsClassB, splitDevLabel: splitDevLabel, tableFor: tableFor, setNonIoLink: setNonIoLink, isNonIoLink: isNonIoLink, isStandardSensor: isStandardSensor, splitterInfo: splitterInfo, isYCable: isYCable, signalsPerPort: signalsPerPort, plan: plan, planOnce: planOnce, gridRoute: gridRoute, score: score, routes: routes, variantsFor: variantsFor, labelHits: labelHits, routeSegs: routeSegs, labelBox: labelBox, isIoLinkDevice: isIoLinkDevice, classifyLabel: classifyLabel, portsFor: portsFor, ioCapacity: ioCapacity, COLORS: COLORS };
});
