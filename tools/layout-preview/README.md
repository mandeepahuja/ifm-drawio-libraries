# Layout tools

Judge and protect the auto-arrange / wiring engine (`diagram-engine.js`) without opening the editor.

```
python extract_shapes.py                    # once, and after any library change: sizes and snap points -> shapes.json
node suite.js                               # pass / fail regression: typical systems, hubs, splitters and odd inputs (run before every engine change)
node fuzz.js 300                            # random systems: share that comes out clean, mean length / area / fit / label hits, planning time
node keep_report.js 300                      # Wire in Place: each system's own layout re-wired in place (and with sensors swapped, jittered, mirrored) against the layout
node real.js big                            # plan a captured real system (big, ex3) from real-systems.json: size, length, crossings, label hits, ms
node dump.js screenshot out.json            # scenarios: screenshot basic two three switch2 ae cr hub2 al13
python render.py out.json out.png label     # draws it and prints length, crossings, cables through devices
node allvariants.js big                     # score every layout variant of a captured system
node dumpvariant.js big out.json psu-first 3  # route one variant and write it for render.py
node labelhits.js big                       # devices whose part number has no clear side
```

Set `ENGINE=<path to an engine file>` to run any of these against another copy of the engine
(for example `diagram-engine-v2.js` while experimenting). `extract_shapes.py` needs the drawio-ifm-library skill scripts on `PYTHONPATH`;
add a part to its `WANT` list when a test needs its picture.

## How the engine plans

All of it is scored the same way.

1. **Candidate layouts** are generated: hub side, left/right split, bottom-connector sensors on a top row, sources aligned to the master or in a
   column or side by side (`row`), power supply above or below the controller, two-tier staggered sensor rows, masters wrapped into two rows, and a
   "side" layout where plain sensors hang beside the master under their own port. Candidates that give the same drawing are scored once.
2. **Each is scored.** Crossings, cables through devices and overlapping devices cost a lot, then cable over a device label, then cable length,
   drawing size and how far the drawing has to shrink to fit a 16:9 slide. Two 24 V (or two Ethernet) cables of one bus meeting is a junction, not a
   crossing. A cable that runs through the middle of its own sensor (a bottom connector reached from above) counts as through-device.
3. **The best few are re-routed** with a grid router (orthogonal A* that avoids devices, keeps a small gap to them and avoids cables already routed).
   A second and third routing order are tried only when the first leaves a problem. Compact families (staggered, wrapped, side) are only routed when
   they could win on size, and are the fallback if nothing is clean.
4. **After the winner is chosen**, each device label takes the side (top, bottom, right, left) that is clear of cables and of other labels, and the
   drawing is slid up when nothing sits above the first row.

A good result has 0 crossings, 0 cables through a device, 0 label collisions and a short total cable length.

## Devices the engine knows

- **Masters, hubs and switches** take their ports from the order of the snap points on the library picture. Point 0 of a hub is the IO-Link input to the
  master. Sockets that do not take a sensor are skipped (auxiliary power on AL223x / AL233x / AL25xx / AL26xx, the AL200S address socket, the AL52xx
  air outlets). `signalsPerPort()` says how many sensors a hub port carries (two for the `8XMP/DX`, `8XDX/DX`, `6x2`, `10x2`, `8x2` and AirBox modules,
  one for the 16-pin AL50xx / AL51xx, the `4xTEMP` and the M8 modules), from the *Inputs / outputs* data on ifm.com.
- **Pairs.** A second sensor on the same hub port (`A+B`) rides next to the first and gets its own cable from the same socket.
- **Splitters.** A-coded Y/T splitters (`SPLIT` table, kind `s`) are sensors with all their sockets "behind" them: the port cable goes to the plug and two
  sensor cables go on from sockets A and B. L-coded power splitters (kind `p`, role `pwrsplit`) sit between the supply and the devices it powers directly.
  Y cables (`YCABLE`) are not devices; the page draws their two legs as two cables and prints the part once. The tables come from the ifm US catalog
  categories 280_030_020_010 and 280_010_020_030 (2026-12).
- **Adapters, accessories, hubs with sensors, IoT gateways and IoT-only masters** are described in `QUICK-BUILD-GUIDE.md`.

## Changing the engine

1. Edit `diagram-engine-v2.js` and `quote-editor-beta.html` (own autosave key, own share links, `noindex`, not linked from anywhere).
2. Run `node suite.js`, `node fuzz.js 150` and `node real.js big` / `ex3` with `ENGINE` pointing at the beta engine, and compare with the live engine.
   Rebuild a handful of scenarios on the beta page and export them with draw.io Desktop to look at real drawings.
3. Promote: copy `diagram-engine-v2.js` over `diagram-engine.js` without its first (BETA) line, copy the page changes into `quote-editor.html`
   (not the title, badge, `noindex`, autosave key or share URL), and bump the `diagram-engine.js?v=` tag in `quote-editor.html`.
4. Library changes (`ifm - *.xml`, `catalog-index.json`) go live with the push. Copy changed library files to the SharePoint folder as well.
