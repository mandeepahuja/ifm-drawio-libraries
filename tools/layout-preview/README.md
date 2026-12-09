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
