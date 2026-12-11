# Layout tools

Judge and protect the auto-arrange / wiring engine (`diagram-engine.js`) without opening the editor.

```
python extract_shapes.py                    # once: sizes and snap points from the libraries -> shapes.json
node suite.js                               # pass / fail regression: typical systems and odd inputs (run before every engine change)
node fuzz.js 300                            # random systems: what share comes out clean, how long planning takes
node dump.js screenshot out.json            # scenarios: screenshot basic two three switch2 ae cr hub2 al13
python render.py out.json out.png label     # draws it and prints length, crossings, cables through devices
```

**How the engine plans** (all of it is scored the same way):

1. Several candidate layouts are generated (hub side, left/right split, bottom-connector sensors on the top row,
   sources aligned to the master or in a column, power supply above or below the controller).
2. Each is scored: crossings, cables through devices and overlapping devices cost a lot, then cable length and diagram size.
   Two 24 V (or two Ethernet) cables of one bus meeting is a junction, not a crossing. The power supply sits top left above the controller,
   so its 24 V cable crosses the controller's Ethernet cable once on the way to the master; that crossover is accepted (small cost).
3. The best few are re-routed with a grid router (orthogonal A* that avoids devices and already-routed cables), in three routing orders,
   and the lowest-scoring result wins.

A good result has 0 crossings, 0 cables through a device and a short total cable length.

**Beta copy for the layout rewrite.** The live tool is quote-editor.html + diagram-engine.js. Experiments go in quote-editor-beta.html + diagram-engine-v2.js (own autosave key, own share links, not linked from anywhere). Point any tool at the beta engine with ENGINE=C:\Git\ifm-drawio-libraries\diagram-engine-v2.js node real.js ex3. Promote by copying diagram-engine-v2.js over diagram-engine.js (drop the first comment line) once it beats the live engine on suite.js, uzz.js and eal.js.

Beta-only additions (diagram-engine-v2.js): labels pick their own side (top, bottom, right or left) and cable-over-label collisions are scored; a "side" layout hangs plain sensors beside the master under their own port and lets a hub's sensor cluster tuck under shorter neighbours; sources sit closer to the first master. Tools: allvariants.js (score every variant), dumpvariant.js (route and write one variant for render.py), labelhits.js (devices whose label has no clean side). fuzz.js prints mean length, area, fit and label hits so two engines can be compared on the same random systems.

Also in the beta: a "row" source arrangement (power supply and controller side by side, bottoms level, so bottom-port cables stay short instead of one source wrapping around the other), and the grid router charges a little for cells next to a device body so cables keep a gap.
After the winner is chosen, the finished drawing is slid up when nothing sits above the first row of devices (no empty band under the title).
