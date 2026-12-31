// Checks ports-table.json against the library pictures: does the picture have one snap point for every socket the datasheet lists?
// A part where the counts differ is wired with the engine's old rules and listed here for review.   usage: node validate_ports.js
const fs = require("fs"), path = require("path");
const idx = JSON.parse(fs.readFileSync(path.join(__dirname, "..", "..", "catalog-index.json"), "utf8"));
const tbl = JSON.parse(fs.readFileSync(path.join(__dirname, "..", "..", "ports-table.json"), "utf8")).p;

// What a picture may draw beyond the datasheet (seen on the pictures, not assumed):
//   AirBox (AL52xx): two pneumatic outlets after the four sensor sockets
//   AL1350 / AL1351: the picture of the 4-port AL13xx family has a third Ethernet socket; these two have only two IoT sockets
//   AL1352 / AL1353: a fourth top socket that is not used
//   AL1060: the USB socket
const EXTRA = { AL5228: 2, AL5246: 2, AL5251: 2, AL5270: 2, AL1350: 1, AL1351: 1, AL1352: 1, AL1353: 1, AL1060: 1, AL200S: 1 };
// The power-out socket (XD2) of the AL4xxx modules is not drawn on their picture
const POUT_NOT_DRAWN = /^AL4/;

let ok = 0; const bad = [];
Object.keys(tbl).sort().forEach((p) => {
  const e = tbl[p], hit = idx.skus[p]; if (!hit) return;
  const t = idx.t[hit[0] + "," + hit[1]]; if (!t) return;
  let want = 0;
  const n = (o) => (o ? 1 : 0);
  if (e.t === "master" || e.t === "fbio") want = (e.eth ? e.eth.fb + e.eth.iot : 0) + (e.pb ? 2 : 0) + n(e.pin) + n(e.pout) + (e.io ? e.io.n : 0);
  else if (e.t === "hub") want = n(e.inp) + n(e.aux) + (e.io ? e.io.n : 0);
  else if (e.t === "switch") want = n(e.pin) + n(e.pout) + (e.eth ? e.eth.fb : 0);
  else if (e.t === "pdm") want = n(e.pin) + (e.outs ? e.outs.n : 0) + n(e.thru);
  else return;
  want += EXTRA[p] || 0;
  if (POUT_NOT_DRAWN.test(p) && e.pout) want -= 1;
  if (want === t[1]) ok++; else bad.push(`${p.padEnd(7)} ${e.t.padEnd(6)} picture has ${String(t[1]).padStart(2)} snap points, datasheet lists ${String(want).padStart(2)} sockets   ${e.title}`);
});
console.log(ok, "parts: picture and datasheet agree;", bad.length, "differ");
bad.forEach((b) => console.log("  " + b));
