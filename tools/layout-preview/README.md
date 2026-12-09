# Layout preview

Plans a few typical systems with `diagram-engine.js` and draws them with metrics, so layout and wiring
changes can be judged without opening the editor.

```
python extract_shapes.py                       # once: sizes and snap points from the libraries
node dump.js screenshot out.json               # scenarios: screenshot, basic, two, switch2, ae, cr, three, hub2
python render.py out.json out.png label        # prints: cable length, crossings, cables through a device
```

A good layout has 0 crossings, 0 cables through a device and a short total cable length.
