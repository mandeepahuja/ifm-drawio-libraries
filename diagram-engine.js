/*
 * ifm diagram engine: shared layout + M12 wiring planner.
 * Used by Quick Build (from part numbers) and Auto-Wire (from an existing canvas).
 * Pure functions only (no DOM) so it can be unit-tested in Node.
 *
 * plan(nodes, opts) -> { nodes, cables, warnings, stats, capacity, bounds }
 *   node: { id, label, role, w, h, points:[[x,y],..], x, y, hubId?, isCr? }
 *   role: plc | cr | psu | switch | master | hub | sensor
 *   opts: { sequential: true when nodes have no meaningful positions (Quick Build) }
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.IfmEngine = factory();
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  var COLORS = { eth: "#5FB98E", pwr: "#FF0000", io: "#2E2E2E", sio: "#1F6FD1" };
  var L = {
    leftX: 56, plcY: 120, switchY: 100, masterY: 290, topRowBottom: 255,
    rowGap: 90, sensorGap: 150, hubKidGap: 140, startNoSwitch: 250
  };

  // ------------------------------------------------------------------
  // Classification from a part-number label
  // ------------------------------------------------------------------
  function classifyLabel(label) {
    var s = String(label || "").toUpperCase().replace(/\s+/g, " ").trim();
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
  function isIoLinkDevice(label) {
    var s = String(label || "").toUpperCase().replace(/^\s+/, "");
    return /^(PN|PQ|SM|SA|SB|SD|SF|SI|SU|SV|SL|SP|TW|TN|TA|TV|TM|TD|TT|TP|LR|LMT|LMC|LDL|LDH|LK|LT|VVB|VVQ|VSA|VSE|VSP|O6D|O5D|O3D|O2D|O1D|OGD|R1D|JN|DI)\w*/.test(s) || /IO-LINK/.test(s);
  }

  function classifyOne(s) {    if (/\bMANAGED SWITCH\b|\bETHERNET SWITCH\b|^AL3[01]\w\w$/.test(s)) return "switch";
    if (/^CR1\d{3}$|^E2M\w{3}$/.test(s)) return "cr";
    if (/CONTROLLOGIX|ROCKWELL|SIEMENS|S7-1[25]00|LOGO!|SINUMERIK|EDGE PC|\bPLC\b/.test(s) ||
        /^CR(7\d\d|4\d\d|0\d{3}|25\d\d)S?$/.test(s) || /^AE(21|24|31|34)\w\w$|^QHA2\w\w$/.test(s)) return "plc";
    if (/^AL(11|13|14|15|16|19|4[0-3])\w\w$/.test(s)) return "master";
    if (/^AL(2\d|5\d)\w\w$/.test(s)) return "hub";
    if (/^(DN4\w{3}|DN1\w{3}|E84\w{3}|E801\w\w)$/.test(s) || /POWER SUPPLY/.test(s)) return "psu";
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
        var isAl159 = /^AL159\d$/.test(label), isAl13 = /^AL13/.test(label);
        var pwrCount = isAl13 ? 1 : ((len >= 12 || (len === 8 && /^AL14/.test(label))) ? 2 : 1);
        var iotCount = isAl159 ? 2 : (isAl13 ? 1 : 0);
        out.ethIn = sidePort(pts[0]);
        out.ethOut = sidePort(pts[1]);
        out.pwrIn = sidePort(pts[2]);
        out.pwrOut = pwrCount === 2 ? sidePort(pts[3]) : null;
        out.iot = [];
        for (i = 2 + pwrCount; i < 2 + pwrCount + iotCount; i++) out.iot.push(sidePort(pts[i]));
        out.io = [];
        for (i = 2 + pwrCount + iotCount; i < len; i++) out.io.push(sidePort(pts[i]));
      } else {
        out.ethIn = len ? sidePort(pts[0]) : { x: 0, y: 0.5, dir: "west", m12: false };
        out.ethOut = null; out.pwrIn = null; out.pwrOut = null; out.io = [];
      }
    } else if (n.role === "hub") {
      out.inPort = len ? sidePort(pts[0]) : null;
      // the hub IN cable arrives from above, like any top-connector device
      out.entry = len ? { x: pts[0][0], y: pts[0][1], dir: "north", m12: true } : { x: 0.255, y: 0.19, dir: "north", m12: true };
      out.io = [];
      for (i = 1; i < len; i++) out.io.push(sidePort(pts[i]));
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
      if (len >= 4) { for (i = 1; i < len; i++) out.outs.push(vertPort(pts[i])); out.acIn = vertPort(pts[0]); }
      else if (len >= 2) out.outs.push(vertPort(pts[0]));
      else if (len === 1) out.outs.push(vertPort(pts[0]));
      else out.outs.push({ x: 0.5, y: 0.025, dir: "north", m12: false });
    } else if (n.role === "cr" || n.isCr) {
      if (isEdgeBox(n)) {
        // AE2400/AE3400 shape: pts[0] power in (top left), pts[1..2] USB, pts[3..6] M12 Ethernet.
        // Bottom row left to right is X3 X2 X0 X1; X1 (pts[6]) takes the local Ethernet devices, X2 (pts[3]) is for the Internet / AE9001
        out.eth = { x: pts[6][0], y: pts[6][1], dir: "south", m12: true };
        out.pwr = { x: pts[0][0], y: pts[0][1], dir: "west", m12: true };
      } else {
        out.eth = { x: 0.65, y: 0.98, dir: "south", m12: true };
        out.pwr = { x: 0.35, y: 0.98, dir: "south", m12: true };
      }
    } else if (n.role === "plc") {
      out.eth = len ? { x: pts[0][0], y: pts[0][1], dir: pts[0][0] >= 0.5 ? "east" : "west", m12: true }
                    : { x: 1, y: 0.5, dir: "east", m12: false };
    } else {
      out.entry = len ? vertPort(pts[0]) : { x: 0.5, y: 0.02, dir: "north", m12: true };
    }
    return out;
  }

  function ioCapacity(n) {
    var p = portsFor(n);
    return p.io ? p.io.length : 0;
  }

  // ------------------------------------------------------------------
  // plan()
  // ------------------------------------------------------------------
  function plan(nodes, opts) {
    opts = opts || {};
    var sequential = !!opts.sequential;
    var warnings = [];
    var cables = [];
    var stats = { eth: 0, pwr: 0, io: 0, sio: 0, unplaced: 0 };
    var R = { plc: [], cr: [], psu: [], switch: [], master: [], hub: [], sensor: [] };
    var byId = {};

    nodes.forEach(function (n, i) {
      n._i = i; n.kids = []; n.parent = null;
      n._ox = n.x || 0; n._oy = n.y || 0;
      n.isCr = n.role === "cr" || isEdgeBox(n);
      n.ports = portsFor(n);
      byId[n.id] = n;
      (R[n.role] || R.sensor).push(n);
    });

    var plcs = R.plc.slice();
    var displays = R.cr.slice();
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

    masters.forEach(function (m) { m.cap = m.ports.io.length; });
    hubs.forEach(function (h) { h.cap = h.ports.io.length; });

    function free(p) { return p.cap - p.kids.length; }
    function dist(a, b) {
      return Math.abs((a._ox + a.w / 2) - (b._ox + b.w / 2)) + Math.abs((a._oy + a.h / 2) - (b._oy + b.h / 2));
    }

    // 1. hubs consume one master IO-Link port each
    var orphanHubs = [];
    hubs.forEach(function (h) {
      var best = null;
      masters.forEach(function (m) {
        if (free(m) <= 0) return;
        if (!best) { best = m; return; }
        if (sequential ? free(m) > free(best) : dist(h, m) < dist(h, best)) best = m;
      });
      if (best) { best.kids.push(h); h.parent = best; }
      else orphanHubs.push(h);
    });

    // 2. sensors: only explicitly tagged ones go on a hub (standard sensors); IO-Link sensors fill masters
    var freeSensors = [];
    R.sensor.slice().sort(byPos).forEach(function (s) {
      var h = s.hubId && byId[s.hubId];
      if (h && h.role === "hub" && isIoLinkDevice(s.label)) {
        warnings.push(s.label + " is an IO-Link device and cannot connect to hub " + h.label + " (hub ports take standard sensors). It is placed on an IO-Link master port instead.");
        freeSensors.push(s);
      }
      else if (h && h.role === "hub" && h.parent && free(h) > 0) { h.kids.push(s); s.parent = h; }
      else freeSensors.push(s);
    });

    var placedHubs = hubs.filter(function (h) { return h.parent; });
    var unplaced = [];
    if (masters.length) {
      if (sequential) {
        var per = Math.ceil(freeSensors.length / masters.length), idx = 0;
        masters.forEach(function (m) {
          var take = Math.min(per, free(m), freeSensors.length - idx);
          for (var t = 0; t < take; t++) { var s = freeSensors[idx++]; m.kids.push(s); s.parent = m; }
        });
        var leftovers = freeSensors.slice(idx);
        leftovers.forEach(function (s) {
          var target = null;
          masters.forEach(function (p) { if (!target && free(p) > 0) target = p; });
          if (target) { target.kids.push(s); s.parent = target; } else unplaced.push(s);
        });
      } else {
        freeSensors.forEach(function (s) {
          var best = null;
          masters.concat(placedHubs).forEach(function (p) {
            if (free(p) <= 0) return;
            if (!best || dist(s, p) < dist(s, best)) best = p;
          });
          if (best) { best.kids.push(s); s.parent = best; } else unplaced.push(s);
        });
      }
    } else {
      unplaced = freeSensors.slice();
    }
    unplaced = unplaced.concat(orphanHubs);
    stats.unplaced = unplaced.length;
    if (unplaced.length) {
      warnings.push(unplaced.length + " device(s) have no free IO-Link port (" +
        unplaced.map(function (u) { return u.label; }).join(", ") + "). Add another IO-Link master.");
    }

    // 3. layout -----------------------------------------------------
    var y = L.plcY;
    plcs.forEach(function (n) { n.x = L.leftX; n.y = y; y += n.h + 70; });
    var psuY = Math.max(400, y);
    psus.forEach(function (n) { n.x = L.leftX + 14; n.y = psuY; psuY += n.h + 60; });
    displays.forEach(function (n) { n.x = L.leftX; n.y = psuY; psuY += n.h + 60; });

    var swX = L.leftX + 240, swRight = 0;
    switches.forEach(function (n, i) {
      n.x = swX; n.y = L.switchY + i * (n.h + 40);
      swRight = Math.max(swRight, n.x + n.w);
    });
    var cursor = switches.length ? swRight + 40 : L.startNoSwitch;

    function entrySouth(k) { return k.ports.entry && k.ports.entry.y > 0.5; }
    // width of one sensor slot under a hub
    function kidW(h) {
      var m = 0;
      h._part.left.concat(h._part.right).forEach(function (k) { m = Math.max(m, k.w); });
      return Math.max(110, m + 24);
    }
    function slotW(d) {
      if (d.role === "hub" && d._part) {
        return Math.max(L.sensorGap, d._part.left.length * kidW(d) + 36 + d.w + 36 + d._part.right.length * kidW(d));
      }
      return Math.max(L.sensorGap, d.w + 50);
    }

    // splits the kids of a parent into top / left / right groups and assigns ports
    function partition(P, allowTop) {
      var east = P.ports.io.filter(function (p) { return p.dir === "east"; }).sort(function (a, b) { return a.y - b.y; });
      var west = P.ports.io.filter(function (p) { return p.dir === "west"; }).sort(function (a, b) { return a.y - b.y; });
      var top = [], bottom = [];
      P.kids.forEach(function (k) {
        if (allowTop && k.role !== "hub" && entrySouth(k) && top.length < east.length) top.push(k);
        else bottom.push(k);
      });
      var nb = bottom.length;
      // wide items (hubs with their own sensors) go to the right, so the master stays close to the controller
      var wide = bottom.filter(function (k) { return k.role === "hub"; });
      var narrow = bottom.filter(function (k) { return k.role !== "hub"; });
      var eastLeft = east.length - top.length;
      var kLeft = Math.min(west.length, narrow.length, Math.floor(nb / 2));
      var leftList = narrow.slice(0, kLeft);
      var rightList = wide.concat(narrow.slice(kLeft));
      if (rightList.length > eastLeft) {
        var move = Math.min(rightList.length - eastLeft, west.length - leftList.length);
        leftList = leftList.concat(rightList.splice(rightList.length - move, move));
      }
      return { east: east, west: west, top: top, left: leftList, right: rightList };
    }

    var blocks = [];
    var maxX = 0, maxY = 0, topMin = L.topRowBottom - 100;

    // hub kids are split into a left and a right cluster that flank the hub
    hubs.forEach(function (h) { if (h.parent) h._part = partition(h, false); });
    function placeIn(d, slotStart, sw, rowY) {
      if (d.role === "hub" && d._part) {
        d.x = Math.round(slotStart + d._part.left.length * kidW(d) + 36);
      } else {
        d.x = Math.round(slotStart + sw / 2 - d.w / 2);
      }
      d.y = rowY;
    }

    masters.forEach(function (m) {
      var part = partition(m, true);
      var leftW = 0;
      part.left.forEach(function (d) { leftW += slotW(d); });
      m.x = cursor + leftW + 110;
      m.y = L.masterY;
      var rowY = m.y + m.h + L.rowGap;

      part.top.forEach(function (k, i) {
        k.x = m.x + m.w + 100 + i * L.sensorGap + Math.round((80 - k.w) / 2);
        k.y = L.topRowBottom - k.h;
        topMin = Math.min(topMin, k.y);
      });
      var lx = m.x - 40 - leftW;
      part.left.forEach(function (d) { var sw = slotW(d); placeIn(d, lx, sw, rowY); lx += sw; });
      var rx = m.x + m.w + 30;
      part.right.forEach(function (d) { var sw = slotW(d); placeIn(d, rx, sw, rowY); rx += sw; });
      var end = Math.max(m.x + m.w + 60, rx,
        part.top.length ? m.x + m.w + 100 + part.top.length * L.sensorGap : 0);
      m._part = part;

      // hubs: sensors sit in two clusters on either side of the hub, one row below it
      part.left.concat(part.right).forEach(function (h) {
        if (h.role !== "hub" || !h._part) return;
        var kidY = h.y + h.h + L.rowGap, hp = h._part, kw = kidW(h);
        hp.left.forEach(function (k, i) {
          var c = h.x - 36 - kw / 2 - (hp.left.length - 1 - i) * kw;
          k.x = Math.round(c - k.w / 2); k.y = kidY;
        });
        hp.right.forEach(function (k, i) {
          var c = h.x + h.w + 36 + kw / 2 + i * kw;
          k.x = Math.round(c - k.w / 2); k.y = kidY;
        });
      });
      blocks.push({ master: m, end: end });
      cursor = end + 90;
    });

    // devices that could not be placed
    var ux = cursor;
    unplaced.forEach(function (u) { u.x = ux; u.y = L.masterY + 40; ux += 130; });
    if (!masters.length && !unplaced.length) { /* nothing to place */ }

    // 3b. bring the controllers, switches and power supplies next to the first master instead of leaving
    // them in a far-left column (the master is pushed right by everything hanging below-left of it)
    var srcShift = 0;
    if (masters.length) {
      var m0 = masters[0];
      var srcNodes = plcs.concat(psus, switches);
      var lead = !switches.length && plcs[0] && !plcs[0].isCr && plcs[0].ports.eth && plcs[0].ports.eth.dir === "east" ? plcs[0] : null;
      if (lead && m0.ports.ethIn) {
        // controller level with the master's Ethernet port (straight cable), power supply right beside it
        var ethY0 = m0.y + m0.h * m0.ports.ethIn.y;
        var dy = Math.max(0, Math.round(ethY0 - lead.h * lead.ports.eth.y - lead.y));
        plcs.forEach(function (p) { p.y += dy; });
        var px = lead.x + lead.w + 50, pwrY0 = m0.ports.pwrIn ? m0.y + m0.h * m0.ports.pwrIn.y : ethY0 + 30;
        psus.forEach(function (p) { p.x = px; p.y = Math.max(p.y, Math.round(pwrY0 + 50)); });
      }
      var srcRight = 0;
      srcNodes.forEach(function (n) { srcRight = Math.max(srcRight, n.x + n.w); });
      var nLeft = m0._part ? m0._part.left.length : 0;
      var wantGap = Math.max(150, 110 + 14 * nLeft);
      srcShift = Math.round(m0.x - wantGap - srcRight);
      if (srcShift > 0) srcNodes.forEach(function (n) { n.x += srcShift; });
      else srcShift = 0;
    }

    nodes.forEach(function (n) {
      if (n.x == null) n.x = 0;
      if (n.y == null) n.y = 0;
      maxX = Math.max(maxX, n.x + n.w); maxY = Math.max(maxY, n.y + n.h);
    });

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
    var busX = L.leftX + 140 + srcShift;

    // 4a. Ethernet
    function ethTargetPort(n) { return n.ports.ethIn || n.ports.eth; }
    var firstMaster = masters[0];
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
      var w2 = overTop
        ? [{ x: pm.x + pm.w + 22, y: greenY }, { x: cm.x - 44, y: greenY }, { x: cm.x - 44, y: tIn.y }]
        : [];
      cable("eth", pm, cm, COLORS.eth, pm.ports.ethOut, cm.ports.ethIn, w2);
    }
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
    var psuUse = 0, powered = {}, busUsed = false;

    function feedFromPsu(target, tport, isFirst) {
      var psu = psuFor(psuUse);
      if (!psu) return;
      var k = psuUse++;
      var op = psuOut(psu, k), oa = ab(psu, op), ta = ab(target, tport);
      var wps;
      if (isFirst) {
        if (op.dir === "north") wps = [{ x: oa.x, y: ta.y }];
        else {
          var by = psu.y + psu.h + 26 + k * 12;
          wps = [{ x: oa.x, y: by }, { x: target.x - 90, y: by }, { x: target.x - 90, y: ta.y }];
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
      if (mi > 0 && prev && prev.ports.pwrOut && powered[prev.id]) {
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
      var op = psuOut(psu, k), oa = ab(psu, op), ta = ab(s, s.ports.pwrIn);
      var sy = psu.y - 24 - k * 10;
      cable("pwr", psu, s, COLORS.pwr, op, s.ports.pwrIn,
        [{ x: oa.x, y: sy }, { x: s.x - 70, y: sy }, { x: s.x - 70, y: ta.y }]);
    });
    plcs.concat(displays).forEach(function (d) {
      if (!d.isCr || !d.ports.pwr || !psus.length) return;
      var psu = psuFor(psuUse), k = psuUse++;
      var op = psuOut(psu, k), oa = ab(psu, op);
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
    if (!psus.length && masters.length) warnings.push("No 24 V DC power supply: master power ports are left open.");
    if (!plcs.length && !sw && masters.length) warnings.push("No PLC or switch: master Ethernet ports are left open.");

    // 4c. IO-Link
    function ioCables(P, part, isHub) {
      // a hub is itself one IO-Link device; its ports take standard (non IO-Link) sensors on plain M12 cables
      var ik = isHub ? "sio" : "io", ic = isHub ? COLORS.sio : COLORS.io;
      var topPorts = part.east.slice(0, part.top.length);
      var rightPorts = part.east.slice(part.top.length);
      part.top.forEach(function (k, i) {
        var kp = k.ports.entry, ka = ab(k, kp), pa = ab(P, topPorts[i]);
        cable(ik, P, k, ic, topPorts[i], kp, [{ x: ka.x, y: pa.y }]);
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
        cable(ik, P, k, ic, port, kp, wps);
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
        cable(ik, P, k, ic, port, kp, wps);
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

    // hub entry cables already created through the master's partition (entry port = ports.inPort)
    var capacity = masters.concat(placedHubs).map(function (p) {
      return { id: p.id, label: p.label, role: p.role, used: p.kids.length, total: p.cap };
    });

    // page bounds (include lanes margin)
    return {
      nodes: nodes, cables: cables, warnings: warnings, stats: stats, capacity: capacity,
      bounds: { w: Math.max(1120, maxX + 80), h: Math.max(780, maxY + 100) }
    };
  }

  return { plan: plan, classifyLabel: classifyLabel, portsFor: portsFor, ioCapacity: ioCapacity, COLORS: COLORS };
});
