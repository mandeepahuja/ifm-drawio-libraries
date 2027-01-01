# ifm draw.io Shape Libraries

300+ official ifm product shapes (sensors, IO-Link masters, hubs, switches, vibration, power supplies, M12 cables, and machines) with transparent artwork and pre-configured M12/RJ45 connector snap points.

## Quick Setup (1 Minute)

### Option A — Web Browser (`app.diagrams.net`, fastest — needs internet)
1. Open [drawio-web-config.json](https://mandeepahuja.github.io/ifm-drawio-libraries/drawio-web-config.json) → press **Ctrl+A**, then **Ctrl+C**.
2. Open [app.diagrams.net](https://app.diagrams.net) → **Extras → Configuration…** → click the **`JSON`** tab (top-left).
3. Click inside the box → press **Ctrl+A**, then **Ctrl+V** → click **Apply** → refresh (**F5**).
4. Click **+ More Shapes** (bottom-left) → under **ifm**, check **ifm All Libraries** → click **Apply**.

### Option B — draw.io Desktop (works 100% offline on customer sites)
1. Open the internal SharePoint **Draw.io** folder and click **Sync**.
2. In **File Explorer** → **ifm electronic gmbh** → right-click **ifm.US.Product Management - Draw.io** → select **Always keep on this device**.
3. Open that folder and double-click **`Copy-drawio-config.bat`** *(copies your local config to the clipboard)*.
4. Open **draw.io Desktop** → **Extras → Configuration…** → **`JSON`** tab → **Ctrl+A**, **Ctrl+V** → **Apply**.
5. Close and reopen draw.io Desktop → click **Allow** on the one-time prompt → **+ More Shapes** → check **ifm All Libraries** → **Apply**.

### Option C — Architecture & Quote Generator (all libraries auto-loaded, zero setup)
Open **[quote-editor.html](https://mandeepahuja.github.io/ifm-drawio-libraries/quote-editor.html)** — a
standalone draw.io editor with all ifm libraries pre-loaded automatically
(no copy/paste config step at all), purpose-built for drawing IO-Link/sensor
architectures and turning them straight into a quote: a **Generate Quote
(.xlsx)** button reads the part numbers, quantities, and customer name off
your diagram and exports a BOM with a Discount % column and a direct ifm.com
link for each line, and a **Bring Cables to Front** button fixes any M12
cable that ended up visually hidden behind a device.
**Quick Build** turns a list of part numbers (with optional cable part numbers) into a finished, wired diagram, and **Auto-Wire** arranges and wires a diagram you drew by hand. Both handle IO-Link masters and hubs with their ports (including two sensors on one hub port, Y/T splitters, Y cables and L-coded power splitters), digital I/O, adapters and accessories, IoT gateways and several masters. Start with the one-page **[Quick Build cheat sheet](QUICK-BUILD-CHEATSHEET.md)**, then the **[guide](QUICK-BUILD-GUIDE.md)**: cables, wirable cables, adapters, accessories and splitters are in section 2, masters, hubs, ports and signals in section 3, power in section 4.
See [Generating a Quote from a Diagram](#generating-a-quote-from-a-diagram) below.

## Team scenarios and Quick Build files

Sales engineers save their own Quick Build text with **Save to file** (a small `.qb.json` file) and open a colleague's with **Open file...** inside Quick Build's **Start from** menu. The unified 1-click grouped examples gallery right above it (`#qbExampleList`: **Starter**, **Process & Sanitary**, **Machine & Monitoring**, **Cabinet & Gateways**) comes from [`scenarios.json`](scenarios.json) in this repo.

To add or change a team scenario, edit `scenarios.json` (each entry has `group`, `name`, `description`, `plc`, `psu`, `master`, `sensors` and `title`; the boxes use exactly the text you would type in Quick Build). Then run `python tools/scenarios/check_scenarios.py` (or add `quote-editor-beta.html` to test the beta page): it loads every scenario, reports parts that are not found, warnings, and any cable crossing, and exits with an error if something is wrong. Commit and push; the list updates on the live page after about 10 minutes.

**Documentation examples.** `python tools/scenarios/check_doc_examples.py` (or add `quote-editor-beta.html`) types every example written in the guide, the cheat sheet and the in-app help into the page and reports any that is Not found or gives a warning, except the ones the text shows as warnings on purpose. Run it after you change the documentation or a rule, so no document shows an example that does not work.

## Port table (what each master, hub, module, switch and power supply port does)

`ports-table.json` holds, per part, what its ports are, read from that part's own ifm.com datasheet: connector coding, power in / out and AUX sockets, IO-Link ports and their classes, input and output ports, signals per port, analog inputs and outputs, and the master port class a hub needs. Quick Build and Auto-Wire use it to wire the AUX power cable of a hub, treat the AL4xxx as digital Ethernet modules, put a Class B hub on a Class B port, and flag a cable that does not fit a socket. A socket is an M12 with a coding, an **RJ45**, or a **push-in terminal** (the cabinet masters AL19xx: sensors take a cordset, the Ethernet cable needs an RJ45 end); a PROFIBUS master (AL1010) has `pb` and no Ethernet; the power distribution modules (AC2950, AC2951, AC5050, AC5051 A-coded, EBF017, EBC171 L-coded) are type `pdm` (one `pin`, `outs`) and are drawn and wired like the power splitters, with their coding checked on both sides (`tools/scenarios/check_power_modules.py`). Auto-Wire runs the same cable checks as Quick Build on the cables that carry a part-number label (`autoWireCableChecks` in the page).

To refresh it, or to add a part:

0. A part that is not in a library yet (a new master): `tools/library-rebuild/add_new_masters.py` is the worked example. It adds the library entries (picture from ifm.com, one snap point per socket in the order `diagram-engine.js` expects of a master: Ethernet in, Ethernet out, power in, [power out], [IoT], then the IO-Link ports), maps the part numbers in `catalog-index.json`, and adds description and price to `parts-index.json`. ifm.com answers 403 to plain HTTP and to a hidden browser, so read pages and pictures with a visible Edge window (`HEADED=1`, and send `Referer: https://www.ifm.com/` for pictures). Measure each socket on a grid and check the points on the picture before applying.
1. `python tools/library-rebuild/survey_ports.py` reads the datasheet of every master, hub, module, switch and power supply of the libraries into `ports-map.json`. Give it a regular expression (`HEADED=1 python tools/library-rebuild/survey_ports.py "AL19\d\d"`) to read just those parts and keep the rest of the map.
2. `python tools/library-rebuild/build_ports_table.py` turns that into `ports-table.json` and lists what it could not decide (for example a socket with no coding on the datasheet). Check those parts by hand.
3. `node tools/library-rebuild/validate_ports.js` checks that the picture of each part has one snap point for every socket the datasheet lists, and `node tools/library-rebuild/check_engine_ports.js` that the engine derives the same ports. `node tools/layout-preview/ports_suite.js` tests the wiring rules, `node tools/layout-preview/incremental.js` tests building up step by step (a hub with sensors but no master, a master with no supply or controller, sensors only ...: every partial system must wire what it can and say what is missing), and `node tools/layout-preview/sweep_parts.js` loads every port of every master, hub and module with what its own pins can carry (it must be accepted) and with a signal it cannot carry (it must be refused). Run `python tools/layout-preview/extract_points.py` first when a library picture changed.

A part is never given a coding or a port the datasheet does not list.

## Splitter & Y-cable pin table (`splitters-table.json`)

[`splitters-table.json`](splitters-table.json) maps all **161** ifm splitters, Y-cables, power distribution blocks, and inline taps (compiled by [`tools/library-rebuild/build_splitters_table.py`](tools/library-rebuild/build_splitters_table.py) from their verified `ifm.com` `AN_i_*` connection schematics) down to individual copper pins (`dual` `C4→A4, C2→B4`, `dual_led` PNP indicator LEDs, `dual_bridge` pins `2+4` bridged, `dual_nc` NC-only pin `2`, `dual_passA`, `dual_valve`, `dual_leads`, plus non-dual `or_parallel`, `and_series`, `safety_series`, `loop_2w` 2-wire loop, `power_inj`, `iol_tap`/`pni_tap`, and mobile `deutsch`/`amp_mobile`/`hfm_rf` connectors). The engine (`evalSplitter` + directional `Socket A = pin 4, Socket B = pin 2` port placement in `diagram-engine.js`) and page use it across Quick Build (`DevA+DevB @ ` recommends pin-matched splitters & Y-cables; `| ` enforces 4/5-pin trunk cables), Pick Cables / Auto Pick Cables, Check Drawing, and the draggable `Inspect` card (`Alt+E`, showing pinout badges and pin-compatible splitter swaps). Guard: `python tools/scenarios/check_splitters_pins.py [page]` and `node tools/layout-preview/ports_suite.js`.

## Wiring quality (loops, hops)

A cable that has to cross another is drawn with a small **hop** (`jumpStyle=arc` on every cable), so one crossing is a small blemish, not a fault; what makes a diagram look untidy is a cable that goes round a device, back over itself or round the whole drawing. The layout planner scores both: a crossing costs 900, a **loop** (how far a cable strays more than 40 px outside the box between its two ends) 20 per pixel, a **detour** (length beyond the straight rectilinear distance) 2 per pixel and every bend beyond three 40, and the final pick between layouts may only prefer a more compact drawing over a tidier one when it is as tidy (`score` in `diagram-engine-v2.js`; the weights are `setTune`).

`node tools/layout-preview/loops_report.js [systems]` is an independent judge of this (it does not use the engine's own score): it plans random systems (a controller or display, a switch, a supply, a power distribution module, 1 to 3 masters, hubs, sensors) plus a few named ones, and reports loops, detour, bends, hops and "ugly cables" (a loop, a detour over 120 px or more than 4 bends) per system, by cable kind. `ENGINE=path` tests another engine file; `DUMP=folder` writes the ugliest systems as JSON for `tools/layout-preview/render.py`; `TUNE_CROSS`, `TUNE_COST`, `TUNE_LOOP`, `TUNE_DETOUR`, `TUNE_BEND` sweep the weights. `node tools/layout-preview/explain_case.js` lists the candidate layouts the planner compared for one system and why the winner won. Run the judge before and after any change to the layout or the router; it found, for example, that the final pick used to prefer the most compact layout whatever its loops.

On 80 random systems, live v48 averaged 448 px of loops per system, 1463 px of detour and 2.99 ugly cables; with these weights 22 px of loops, 405 px of detour and 1.67 ugly cables, at the same slide fit.

**Flipped sensors.** A sensor with a single connector at the bottom of its picture (788 of the catalog's part numbers) makes its cable loop round the device. Quick Build and Auto-Wire let the engine decide per sensor whether to mirror the picture (`flipV=1`): `Engine.planAutoFlip` plans without flips and with all, flips every sensor that landed below its parent (and unflips those above it) until that settles, then tries each sensor on its own within a 2.5 s budget, and keeps the cheapest plan (fewer flips at equal cost). It is **off by default** (a flip that only removes a small kink is not worth an upside-down picture); `?flip=auto` turns the per-sensor decision on, `?flip=1` flips all. The judge runs it with `FLIP=auto` (`FLIP=1` is the all-flipped simulation). draw.io mirrors the connection points with the picture, so the library points stay as they are and the cable end is written as `1 - y` of the planned end (`flipEnds`). Auto-Wire keeps a picture the user flipped, and swaps the label side when it changes a flip. **Power splitters.** A small power splitter (E12788, E12787 ...: a picture up to 100 px) is tried in each of its four orientations (none, `flipH`, `flipV`, both; `Engine.planAutoFlip` with `opts.orient`), always on (`?flipsplit=0` off, `?flipsplit=h|v|hv` forces one, for tests): turning a splitter round costs nothing in looks, and the cables that wrapped round a splitter facing the wrong way are among the commonest loops. The orientation is judged by tidiness (the score without its length and page-fit terms) provided the page fit does not drop by more than 0.05 and the cables get no more than 20 % longer. **Reading order.** The drawing reads top-down and left to right: controller, then switch, then masters and hubs, then sensors; the power supply and any power splitter sit beside or under the controller, never above it. In the planner: a controller (not a display) with a supply whose top is less than 30 px below the controller's top costs 500 (`ORDER_COST`, `order` in the score); the final pick, which prefers a more compact drawing among equally tidy ones, may not accept a layout with a higher `order`; a controller next to a supply puts the supply a little lower (`row`), or under the controller (`default`); the old placement, the supply above the controller, is only a candidate (`psu-first`) that has to win by more than the penalty. Displays are laid out by their own rules (bottom ports). Random systems, 100: ugly cables 1.59 to 1.54 per system. **Tiers.** The reading order as a layout (`srcOrder: "tiers"`, only with a controller that is not a display): row 1 the controller with the switches next to it, the IoT gateway at the top right of the last master (not at the page edge); row 2 the power supply with the power distribution modules next to it; row 3 the IO-Link masters, to the right of the power column; then the hubs and sensors. It is a strong preference, not a rule: it is one more candidate that gets a bonus (`TIER_BONUS` 3500) and the final pick keeps it over a more compact layout, but another layout wins when it is clearly cleaner (the cabinet scenario, with a display, and drawings where tiers adds label collisions are not tiered). Cost: tiered drawings are larger (random systems: slide fit 0.716 to 0.664) and the ugly cables fall from 1.54 to 1.46 per system. **Master over its hub.** A hub that is the last item left of its master, with nothing on the master's right side, sits right under the master (the master centred over the hub) instead of the master standing to the right of the hub's whole width, sensors and all (`overHub` in `diagram-engine-v2.js`). `node tools/layout-preview/explain_hub.js` lists the candidates for the 8-splitter hub example. **Controller on top.** With a controller (not a display), a switch and a supply the planner also tries the layout `ctl-top`: the supply and controller side by side as the top row, the switch below them, so the network reads top-down. Guard: `python tools/scenarios/check_autowire_flip.py [page.html]`. On 100 random systems: no flips 1.62 ugly cables per system, all flipped 1.34, per sensor 1.36 (detour 398, 251 and 250 px), so the per-sensor choice (`?flip=auto`) matches flipping everything on average and also keeps sensors above the master natural. With small splitters in the random systems (`SMALLSPLIT=0` leaves them out) and `ORIENT=1` for the judge: no `ctl-top`, no orientation 1.75 ugly cables per system, 29 px loops, detour 426 px; with `ctl-top` and orientation 1.59, 23 px, 392 px (worst loop 209 px down to 108 px).

## Quick Build window

Two panes: inputs left, result right; the Build button and the two menus (**Start from**, **Options**) stay in view at 1366 x 768, and the window never changes size while the preview fills in. The right pane shows a **draft diagram** (the same engine and pictures as the build; the layout runs in a Web Worker so typing never stalls, and a page where workers cannot start runs it after a pause; **Enlarge** fills the pane, **Draft diagram** switches it off), with the cable part numbers on the cables, then totals and problems as chips, then the parts one per line (**Show details** adds the datasheet and cable text). **Syntax help** is a panel over the preview, never open by itself. **Port by port** is a second way to enter a master and its ports (cards, a row per port): the text boxes stay the one source of truth, the cards are read from them with the same parser and written back as text (`serEntries`, `readPortModel`, `writePortModel` in the page). While the cards are showing, the devices box and the power supply box each have a twin (`qbOthers`, `qbPsuOthers`) that holds only what has no card, so nothing shows twice; the real boxes keep the full text, which is what the build, Save and Share read. A power distribution module with masters in its brackets is a group of cards.

Guards: `python tools/scenarios/check_quickbuild_layout.py [page]` (the window fits a laptop, Build in view, nothing resizes, the help is on demand, the draft shows every device and cable and puts each device where the build puts it) and `python tools/scenarios/check_quickbuild_ports.py [page]` (writing the text back from the cards is lossless for every guide example and scenario; every scenario builds the same drawing after the cards have written it back; the cards, Tab between boxes, add and remove a master).

## Cables that run too close together

Cables are routed on a 10 px grid, and until v56 a cable in the lane next to another's cost nothing, so a 24 V cable and the Ethernet cable (or two 24 V cables) often ran side by side with 6 px of air round each. The router now charges `PAR1` (15) per cell for running in the lane next to another cable's (and `PAR2`, 0, two lanes over) when an Ethernet or 24 V cable is one of the two, cables of the same net included; the layout score counts **tight pairs** (two stretches closer than 16 px for 30 px or more, one of them Ethernet or 24 V) at `TIGHT_COST` 800 each. Sensor cables are left out on purpose: the cables of a hub nest side by side by nature, and spreading them made the hub examples cross. The judge counts them independently (`node tools/layout-preview/loops_report.js`, "tight parallel pairs"; the named-system gate fails a system with more than the live engine), `suite.js` requires 0 (one known exception, `iotOnly1`). On 120 random systems: Ethernet/24 V pairs closer than 16 px fell from 150 in 77 systems to 45 in 25 (Ethernet beside 24 V from 53 to 2), at 1.27 to 1.31 ugly cables per system and the same crossings and loops. What is left is mostly two 24 V cables and pairs whose first turn is forced by a port stub. `TUNE_PAR1`, `TUNE_PAR2`, `TUNE_TIGHT` sweep the weights.

## Hub power cable from above

A hub's AUX power socket sits in the top row of its picture, level with the IO-Link input, with only the blank housing end above it. Until beta v49 its 24 V cable had to arrive from the side the socket faces, so a supply on the other side sent it round the hub (the largest group of ugly power cables: 51 of 94 in 150 random systems). It now arrives from above like the IO-Link cable (`auxPort`, `AUXTOP`; `TUNE_AUXTOP=0` in the judge turns it off). 150 random systems: ugly cables 1.28 to 1.01 per system, systems with a loop 77 to 60, looping power cables 94 to 52; 39 systems better, 4 worse (layout trades: one crossing fewer for longer sensor cables), the named systems no worse, the power distribution module scenario cleaner and the other scenarios unchanged. Beta v34 tried the same in December and was reverted because the module moved and its cables wrapped round the controller; with the module kept out of the masters' row (v32+) and the tier layout that no longer happens. The judge's `PERSYS=1` prints each system's numbers and `DUMPIDX=13,22` dumps given systems, for a before/after comparison of the same random systems.

## Third-party parts

`Third-party - Power distribution.xml` holds parts from other makers that a system needs: the Banner L-coded to A-coded power splitters `818405` (R50, 2 A-coded drops) and `818182` (R95, 4 A-coded drops), each with an L-coded plug in and an L-coded pass-through socket. They have no ifm datasheet, so their ports are hand-entered from the maker's manual (Banner 247576 and 253886) in `tools/library-rebuild/third_party_ports.json`, which `build_ports_table.py` merges into `ports-table.json` (`thru`: the pass-through, the last snap point). `tools/library-rebuild/add_third_party_power.py` builds the library entries (picture from the maker's site, scale 1.154 px per mm like the ifm power library; the R95 width is derived from its picture with a 95 mm housing), maps the part numbers in `catalog-index.json` (the library is appended to `libs`) and adds a description with no list price to `parts-index.json`. The engine feeds A-coded devices from the drops and the first device of the pass-through's coding from the pass-through; one that fits neither stays on the supply with a note (`assignCoded`). They lie flat, so they are tried in four orientations like the E12788 (`isOrientable`: width up to 170 px, height up to 100 px). Checks: `ports_suite.js` (Banner), `check_power_modules.py` (Quick Build and Auto-Wire). To add another third-party part, follow `add_third_party_power.py`.

## Several power splitters on one supply

Two splitters typed without brackets (`DN4237, E12787 @ E12772, 818405`) are each fed from the supply; neither takes over the other's input cable (before beta v51 the second one did, so an L-coded E12787 ended up on an A-coded Banner drop with the cable label on the wrong link). A device whose socket coding a splitter's outputs lack is left to another splitter on the same supply that has it (`splitCodes`: the port table, else the catalog text "socket 5p L"). A splitter's feed takes a free supply socket when the one it would inherit is still in use. The DN4234 / DN4237 pictures have mains plus the two 24 V outputs (Ch1/Ch2, Ch3/Ch4) and no point on Com, so the engine counts their outputs from the datasheet (it used to read Ch1/Ch2 as Com and draw every cable from one socket). In the router each 24 V source device is its own net (`PWRNET`, `TUNE_PWRNET` in the judge: 0 one 24 V net, 1 per socket, 2 per device, the default): the cables of one supply may still share a lane, but a cable from a splitter or a master's power out no longer runs on the supply's lines and looks joined to them; where they meet they cross with a hop. Two 24 V cables of one device are not counted as a tight pair (they leave neighbouring sockets). Judge, 150 random systems against v58: ugly cables 1.01 to 0.99, worst loop 108 to 81 px, power loops 1698 to 1493 px, tight pairs 12 to 10 (same measure), 24 V hops 267 to 301 junctions, named systems no worse; scenario 7 now uses both DN4237 sockets.

## The IO-Link port of a power supply

The DN4217, DN4218 and DN4237 have an IO-Link device socket (Com, A-coded; the port table has it as `inp`) for load, voltage and temperature in the PLC. It is wired only when asked: the Quick Build option *Wire the IO-Link port of the power supply* (`psuiol=1` in a share link) sets `iol` on the supply items, and Auto-Wire reads a cable drawn by hand from the supply's Com socket or to an IO-Link port of a master (`iolMaster`, `iolPort`). The engine (`portsFor` gives the supply `ports.iol`; step 0b of `planOnce`) keeps a master port for it before the other devices are placed: the port drawn by hand, else X1, else the first free Class A port, else any free port (`_resv`, counted in `free()` and the capacity), and draws a black IO-Link cable to it. Devices keep priority: when sensors are left without a port the supply gives its port back, with a note. Tags: Quick Build writes `qbiol=1` on the supply, Auto-Wire `qbiol=1;qbiolm=<master>;qbiolp=<port>`. The DN4237 picture got its Com snap point (second point, x 0.43), so the engine reads mains, Com, Ch1/Ch2, Ch3/Ch4. Cable labels are kept per cable kind (a supply has a 24 V and an IO-Link cable to its master): Quick Build labels only Ethernet and 24 V cables of a master, Auto-Wire keys the labels of its own cables by kind. Checks: `ports_suite.js` (supply IO-Link), `tools/scenarios/check_psu_iol.py`.

## Search Parts

**Search Parts** in the top bar (button id `btnAddPart`) finds a part by its part number or by words from its description ("pressure 10 bar", "IO-Link master EtherNet/IP", "PN 10 bar") and puts it on the open page with its **exact part number** as label, its library picture and its connection points. Dragging a family picture from the library ("PE/PN (PNxxxx) … 66 models") gives the label "PNxxxx", which the quote and Auto-Wire cannot resolve until it is retyped. Searched: the parts of `parts-index.json` that have a picture in `catalog-index.json` (with description and US list price), the controller names (aliases: CONTROLLOGIX, S7-1500, M580 ...) and the library shapes without a part number; family labels are never offered. Every word has to match the start of a word (a number as a whole number), parts where the words stand together come first. The part goes to the right of what is on the open page, level with its top row, through a full-file `merge` (the other pages stay, the open page stays open, the view moves to the new part). An added part cannot be undone with Ctrl+Z (draw.io's merge is not undoable): delete it. Check: `tools/scenarios/check_add_part.py` (real editor, visible window).

Inside Quick Build the same panel opens from **Search Parts** in the window's header (`qbSearchBtn`, `openPartPanel("qb")`, class `pQb` puts it above the window). A click types the part number into a box instead of adding it to the page (`qbTarget`, `qbInsertPart`): by the part's role (`Engine.classifyLabel`) a controller or switch goes to `qbPlc`, a supply or power splitter to `qbPsu` (`qbPsuOthers` in Port by port), a master to `qbMaster` (a new card in Port by port); a sensor, hub, splitter or gateway goes to the port, module or devices box the cursor was last in (`qbLastField`), at the cursor, else to the end of the devices box. Each result's button names the box ("Add to Sensors", "Add to port X3"). Library shapes without a part number are not offered there. The panel closes with the Quick Build window (a `MutationObserver` on `qbBackdrop`). Check: the Quick Build cases of `check_add_part.py`.

The descriptions come from the US price list, whose text for some families is generic (every AL13xx DataLine master read "IO-Link master DataLine; 152 x 59.3 ...", without its fieldbus, so "EtherNet/IP master" did not find an AL1324). `tools/library-rebuild/fix_part_titles.py` puts each part's datasheet name (`ports-map.json`, from `survey_ports.py`) in front of a description that lacks it: "IO-Link master with EtherNet/IP interface; DataLine; ...". It changed 57 descriptions (masters, switches, modules, AirBoxes); run it again after the parts index or the port survey is rebuilt. The quote lines show the same descriptions.

## Wire in Place (retained engine / API; toolbar button removed)

**Wire in Place** (`window.ifmWireInPlace()`, export mode `wireinplace`, `autoWireDiagramXml(xml, false, true)` — top-bar button removed in v102 while keeping the code intact) wires the open page like Auto-Wire but moves nothing: no position, no mirroring, no page shrink. The engine runs with `opts.keep` (`planKeep` in `diagram-engine-v2.js`):

- **What goes where:** the same rules as Auto-Wire (`planOnce` steps 0 to 2, the port rules and every warning). In keep mode the sensors nearest to a master choose first; a standard sensor (`isStandardSensor`, the catalog's `nio` list) drawn nearer to a hub than to any master goes on that hub. A relation remembered as a tag (`qbhub`, `qbmaster`: `softRel`) holds only while the device is still nearest to that hub or master; a cable drawn by hand overrides a tag.
- **Ports:** `keepAssign` matches the devices of each master or hub to its ports by where they sit: the exact shortest matching (dynamic programming over the sets of ports used), a cost for a device behind the port (on the master's other side) that grows with its distance, a tie-break that nests the cables (the outermost device takes the farthest port), then swaps on one side of the master while they remove crossings. A port must suit the device (Class B hub, the pins for its signals, DO+DO on X1 to X4) when such a port is free. Ports the user chose (`_userPort`) stay. `keepOut` gives each 24 V cable the nearest free supply output that faces the device; the Ethernet chain runs from the master nearest the switch or controller to the next nearest.
- **Cables:** all routed by `gridRoute`; three pulls towards the far ports (`keepUp` 0, 1, 2.5) times the three routing orders are tried and the cleanest drawing kept (about 0.3 s, at most about 0.6 s). With `tight`, a cable whose port stub sits in the 8 px margin of a device drawn close beside it is routed past the outlines; one with no room at all keeps no waypoints (draw.io routes it) and is counted in the message. The grid also starts left of or above the page origin when devices are there.
- **Quality** (`tools/layout-preview/keep_report.js`, 300 random systems plus the scenarios): on the engine's own layouts Wire in Place has as many crossings as the layout (150 against 150) and a little more loop length (3206 px against 2375); with two sensors swapped, every sensor jittered, or the drawing mirrored it stays usable. Check through the real editor: `tools/scenarios/check_wire_in_place.py`.

## Check Drawing

**Check Drawing** in the top bar looks for problems on the open page and moves nothing. What the engineer drew is checked as drawn: a device without a part number, a family label (`PNxxxx`, `AL14x2`) or a label that matches no ifm part (a part drawn on its family's picture, such as IFS213, is fine); a cable with a loose end; a cable to a master, hub, supply, switch or power splitter that ends on the outline instead of in a socket; two Ethernet or 24 V cables in one M12 socket (screw terminals and two sensor cables on one port, a Y cable, are fine); a device without a cable; a master without Ethernet (when there is a controller or switch) or without 24 V; a hub not on a master. The wiring rules come from a dry run of Auto-Wire (`autoWireDiagramXml(xml, true)`: coding, port classes, outputs per port, free ports, supply against power sockets), without Auto-Wire's own rewiring decisions ("... instead"). Each finding points at its device: click it (in the toast or the bell list) and the editor shows that place (`viewbox`). Cables without a part number are a note, not a problem. Labelled cables wrapped in `<UserObject tooltip="...">` are read through `edgeRawLabel`. No power budget yet (sensor currents are not in the data). The 9 team scenarios check clean. Check: `tools/scenarios/check_drawing.py` (a drawing with ten mistakes on purpose, the scenarios, and wrapped cables), and the button through the real editor in `check_add_part.py`.

## Paste BOM, Inspect Part, Cable helpers, Pick Cables, Auto Pick Cables, and tooltips

All three toolbar areas share a unified dark-slate (`#181E28`) + ifm-orange (`#F28C28`) segmented capsule design (`**Auto-Wire**` never picks cables):
- **Top bar (`#topbar`, single-row):** `[ Quick Build | Paste BOM ]`, wide inline Search pill with **`+ Missing?`** (`#topSearchShell`), `[ Auto-Wire | Check Drawing ]`, `[ Parts Table | Generate Quote (.xlsx) ]`, and `🔔`.
- **Middle file capsule (`#editorBar` beside draw.io's `Save`):** `[ Open .drawio | Export .png ]`.
- **Bottom-right canvas & cable dock (`#bottomTools`):** `[ Inspect | Auto Pick Cables | Pick Cables | Cables to Front | ● Live tips: On ]`.

- **Paste BOM (`#btnPasteBom`, plus `#qbPasteBtn` inside Quick Build):** accepts an entire raw customer email (paragraphs, greeting, signature, spelled-out counts like `two`, unit guards for `24V`/`8-port`/`5-pin`/`2m`, natural PLC names), copy-pasted Excel / SAP columns, CSV, or drag-and-dropped `.xlsx` / `.csv` files (even recovering Customer, Discount %, P&ID tags, and `DI`/`DO`/`AI`/`AO` signals from an exported Quote workbook's `IO List` tab). Automatically pairs compatible accessories (`compat-accessories.json`) round-robin onto their sensors, nests standard sensors into IO-Link hubs, pairs Ethernet, 24 V, 5-pin Class B, and sensor cables, optionally auto-adds a missing master/PSU/PLC, and builds a wired diagram in one click (or opens it in Quick Build). Check: `tools/scenarios/check_paste_bom.py`.
- **Inspect (`#btnInspectPart`, `#inspCard`, or `Alt+E` inside the canvas):** opens a compact floating corner card (draggable anywhere by its `⋮⋮` header bar, remembered in `localStorage`, double-click header to reset corner position) for whichever **part OR cable** is selected on the canvas (and while open, automatically switches between **Part Mode** and **Cable Mode** as you click any part or cable on the canvas via lightweight selection polling, or via `‹` / `›` step buttons).
  - **Part Mode:** shows US list price, `specs-index.json` badges, and `ifm.com ↗` datasheet link; edits/clears 2-line **P&ID / signal tags** in place (auto-widening `DI`/`DO`/`AI`/`AO` boxes); attaches or removes official **compatible mounts & accessories** (`+ E21336` / `✓ E21336`) right below the device with `qbvia=`; and **swaps family variants in place** (`OMH551 ↔ OMH554`) keeping wires, tags, and mounts intact.
  - **Cable Mode:** shows `<from> ↔ <to>`, endpoint coding rule + mismatch warning, 1-click **`1 m / 2 m / 5 m / 10 m / More`** length buttons + **`Auto / Industrial / Washdown / Welding`** environment selector, live endpoint-filtered cable/combo search + **Apply**, inline **`Combo`** builder (`End 1`, optional `Bulk + m`, `End 2`), price, and `ifm.com ↗` link. Check: `tools/scenarios/check_part_inspector.py`.
- **Live tips (`#helperCard`, `#helperToggle`):** watches draw.io's `autosave` XML as you draw (on by default, remembered in `localStorage`; header bar is also draggable anywhere with `localStorage` persistence and double-click reset). Dropping a family placeholder (`AL14x2`, `AL42x3`, `PNxxxx`) offers to open **Search Parts** in **Replace** mode (reloading the open page via `loadDiagramIntoEditor` so the visible label updates). Adding an unlabelled cable or typing a hint (`5m`, `2m PUR`, `EVC`, `?`) offers 3 matching cables (defaulting to standard **2 m / 5 m / 10 m** lengths) plus an inline search/custom cable box with **Apply**.
- **Pick Cables (`#btnPickCables`):** when one or more cables are selected on the canvas, opens straight onto a **`Selected (N)`** tab showing only those highlighted cables; otherwise shows **`Unlabelled (N)`** and **`All cables (M)`** tabs (auto-opening **`All cables`** when everything is already labelled so you can review or swap any existing cable; only changed rows are written back). Includes a device/cable search filter, **Environment** (`Auto` / `Industrial` / `Washdown / 316L` / `Welding`), **Jacket** (`Any` / `PUR` / `PVC` / `MPPE` / `TPE`), **Drag chain / Shielded / Silicone-free** checkboxes, and `1 m / 2 m / 5 m / 10 m` bulk **Set all shown** presets plus **per-row length buttons** (`1 m / 2 m / 5 m / 10 m` + a `More` dropdown for `0.3 / 0.5 / 0.6 / 1.5 / 3 / 15 / 20 / 25 m`, highlighting the current cable's length). All filters apply to both the presets and each row's live autocomplete. Custom text/wirable combos are kept as typed.
- **Auto Pick Cables (`#btnAutoPickCables`):** fills every unlabelled or hinted cable on the open page (never overwrites valid labels or wirable combos), respects typed hints (else defaults to **2 m**), ranks via `specs-index.json`, and prints every choice and its spec badges in the toast/bell list.
- **Hover tooltips:** every labelled cable is wrapped in `<UserObject label="..." tooltip="...">` showing description, length, `specs-index.json` badges, and US list price (multi-line wirable combos list each part). Devices stay plain `<mxCell>`.
- **Environment specs (`specs-index.json`):** 2,589 SKUs surveyed from `ifm.com` datasheets (`tools/library-rebuild/survey_specs.py` → `build_specs_index.py`): IP rating, application (`washdown/hygienic`, `welding`, `industrial`), 316L stainless, EPDM seal, drag-chain, silicone-free, shielded, current rating (A), and wire count × gauge. Washdown/316L/EPDM devices automatically prefer washdown/316L/EPDM cables (`EVF…`); standard devices prefer industrial cables (`EVC…`). Quick Build's `@` and `|` cable suggestions use the same data and distinguish IP67 M12 supplies (patchcords) from screw-terminal supplies (cordsets). Check: `tools/scenarios/check_helper.py` and `tools/scenarios/check_cable_suggest.py`.

## Saving a diagram, the image and the quote

The editor's **Save** button (or Ctrl+S), **Export Diagram (.png)** and **Generate Quote (.xlsx)** open the Windows "Save as" dialog where the browser offers it (Edge, Chrome: `showSaveFilePicker`, `saveBlobAs`), so the user chooses the name and the folder; every dialog opens in the folder of the last file saved, and Save offers the name chosen last. The image is named after the diagram, the quote after the customer. The dialog needs the user's click: the draw.io frame passes a click on its Save button on to the page, and the PNG and quote round trips stay within the browser's time limit (checked with the real editor: `navigator.userActivation.isActive` is true for all three). Cancelling saves nothing. Where the dialog is missing or refused, the name is asked and the file goes to the download folder. Check: `tools/scenarios/check_save.py` (the dialog is a stub).

## Messages, the bell, and pages

Every result and warning of Quick Build, Auto-Wire and the quote is shown as a toast: a title and, below it, one list item per warning (at most 6; the rest are counted). Warnings are amber, real errors red, results green. The toast stays while the pointer is over it, longer messages stay longer, and the cross closes it. The **bell** at the right of the top bar keeps every result and warning of this browser tab (newest first, up to 50; the short "working..." notes are not kept) and counts the unread ones with warnings; Clear empties it. `toast(msg, kind, ms)` reads the first line of `msg` as the title and the other lines as the list.

A drawing can have several pages. Quick Build, Auto-Wire and *Append as a new skid / zone* work on the page that is open (the editor's export reply carries `currentPage`; `pageModelOf`; Quick Build exports the open file first and `intoOpenPage` puts the new diagram on that page, keeping the page name), leave the other pages as they are, and go back to that page after the file is loaded again (`invokeAction nextPage`, `reopenPage`). A file with one page is replaced as before. The quote reads every page, as before. Check: `tools/scenarios/check_messages_pages.py` (runs against the real editor, so it needs internet and opens a visible browser window: embed.diagrams.net refuses hidden ones, and answers only the site in its `cors` parameter, so the local files are served under that address).

## Top bar and file tools

The single-row top bar holds grouped workflow capsules (`Quick Build | Paste BOM`, the wide inline Search pill with `+ Missing?`, `Auto-Wire | Check Drawing`, `Parts Table | Generate Quote (.xlsx)`, and the bell) and never wraps or scrolls: up to 1440 px wide it uses tighter padding and the shorter title "ifm Quote Generator". The file & image capsule (**Open .drawio | Export .png**) sits in the editor's own toolbar row, just left of draw.io's **Save** (`#editorBar`, placed over the editor frame: Save's box ends 160 px from the right and 34 px from the top), while **Cables to Front** joins the unified bottom-right cable & inspector dock (`#bottomTools`). The editor is in another origin, so how far draw.io's own tools reach cannot be measured from the page: `DRAWIO_TOOLS` holds the widths measured per window width (2026-12), and `layoutEditorBar` picks full labels, short labels or *Open* with a *More* menu, whichever fits without covering a draw.io tool. If a draw.io release moves its toolbar, measure again: `tools/scenarios/check_toolbar.py` (real editor, six window widths) fails when the tools cover one of draw.io's or the top bar scrolls.

## Updates
New sensors and devices added to existing `.xml` libraries sync automatically — no need to repeat setup.

## Generating a Quote from a Diagram

[quote-editor.html](https://mandeepahuja.github.io/ifm-drawio-libraries/quote-editor.html)
(the **ifm Architecture & Quote Generator**) reads the part numbers and
customer name you type directly onto the diagram and produces a downloadable
Excel BOM (`.xlsx`) with quantities, a Discount % column, and a direct
ifm.com link for each part — no backend server of ours, nothing is uploaded
anywhere. List prices are pre-filled from the ifm US catalog (dated on the quote; verify before sending); for
other parts (see [Notes](#notes) below for why) fill them in afterward from the linked
product pages or your own price list.

### 1. Label your diagram
Part-specific shapes in the libraries (like `AL1602`, `O6D100`, `SUCxxx`,
`CR1142`, etc.) **automatically show their 6-character ifm part number
underneath the icon** when you drop them onto the canvas — double-click the
shape at any time to change it (e.g. `SUCxxx` → `SUC200` or `AL1602 x2`).
For generic shapes (like a generic pressure sensor or PLC), type the
6-character ifm part number directly on the shape or in a text box next to
it. Two ways to indicate quantity are supported:

| What you type | Result |
| --- | --- |
| `AL1602` or `AL1602 - Master` | 1 unit of `AL1602` |
| `AL1602 x2`, `2x AL1602`, or `AL1602 (qty. 2)` | 2 units of `AL1602`, in a single label |
| `AL1602` **and**, placed nearby (or on the next line of the same box), `qty. 2` or `x2` | 2 units of `AL1602` — matched 1-to-1 to the closest part-number label on the same page |

If no quantity is given, the tool assumes **quantity 1**. Plain diagram notes,
titles, IP addresses, third-party PLC names (`S7-1500`), and the wire
`Legend` block are automatically ignored so you can annotate freely without
polluting the BOM. The same part number used multiple times with the same
discount is summed into one line item (or listed on separate rows if given
different per-part discounts).

Add a label anywhere on the canvas like **`Customer: Acme Corp`** (or
`Customer Name: Acme Corp`) to put the customer's name on the quote and in
the downloaded file name. If omitted, the quote still generates, with a
placeholder reminder in the Customer field.

Add a label like **`Discount: 10%`** near a specific part to pre-fill that
part's Discount % column — the nearest part-number label wins, same
proximity rule as quantity. If the diagram has exactly **one** `Discount:`
label in total, it's treated as applying to the whole quote and is used for
every line instead. With no discount label, the column is left blank to
fill in manually.

### 2. Generate the quote
Click **Generate Quote (.xlsx)**. A formatted workbook downloads with the
customer name at the top, one **Quote** sheet containing **#**, **Part
Number**, **Description** (key specs from ifm.com; for cables it includes the length),
**Qty**, **List Price** (pre-filled from the ifm US catalog where one is published, currency-formatted), **Discount %**
(pre-filled from any `Discount:` labels or blank, formatted as `0.0%`), live
**Cost** (`= List Price * (1 - Discount %)`) and **Total** (`= Qty * Cost`)
formulas, clickable `ifm.com` product links, and a bottom **Total** row with
`SUM` formulas. As soon as you type a List Price, Cost, line Total, and the
grand Total calculate automatically.

### Keeping cables on top
When a device is dropped onto the canvas on top of an existing M12 cable, or
moved there later, draw.io's default behaviour can leave the cable hidden
behind it. Click **Bring Cables to Front** at any time to select every cable
on the canvas and move them above all devices. This is a one-click action,
not automatic/continuous — draw.io doesn't support loading a custom plugin
in either Desktop or the hosted web editor, which is what true "always on
top while you edit" behaviour would require.

### Missing a part?
Two options, depending on how soon you need it:
- **For today's diagram**: draw.io has a built-in **Scratchpad** (top of the
  left shape panel). Drag any image onto the canvas (even a plain screenshot
  of the part), optionally right-click it → **Edit Connection Points** to add
  M12/cable snap points, then drag it onto the Scratchpad. It's saved to
  *your own browser* from then on — nothing is uploaded, and it's there the
  next time you open this tool on the same computer/browser.
- **To get it added to the shared library for everyone**: click
  **Request Missing Part**, type the part number, and your email client opens
  a pre-filled message with the part number and ifm.com product link ready to
  send. A fully automatic "type a part number and it just appears" isn't
  possible — `ifm.com` blocks cross-origin requests from any webpage (ours
  included) to both its product pages and its internal APIs, so a browser has
  no way to fetch it directly.

### Other quote-editor conveniences
- **Export Diagram (.png)** downloads a flattened image of the current
  canvas, handy for pasting into an email or a customer-facing doc.
- **Double-click empty canvas** opens draw.io's own shape picker with
  quick-insert text presets for `qty.`, `Customer:`, and `Discount:` labels,
  so you don't have to type the keywords from scratch every time.
- **Auto-recovery**: the editor stashes your diagram to this browser's
  `localStorage` as you work (nothing is uploaded anywhere) and offers a
  **Restore** banner if you come back to a blank editor after an accidental
  tab close/refresh. This is a convenience safety net, not a substitute for
  using **Save**/**Open .drawio** to keep your own copy of important work.

### Notes
- **Descriptions and prices are a dated snapshot.** They come from `parts-index.json` and `cables-index.json` (ifm US catalog, loaded only when the quote is generated, date printed under the quote). Live lookups are not possible because `ifm.com/us` blocks both automated
  requests and in-browser cross-origin fetches from a plain webpage, so a
  webpage alone cannot read live prices. A browser extension can bypass
  that, but on IT-managed laptops enterprise policy
  (`ExtensionInstallBlocklist`) blocks installing it anyway — so, for now,
  refresh the snapshot when ifm changes prices; until then use the
  ifm.com link on each line to look it up, or fill it in from your own
  price list.
- Use **Open .drawio** to load an existing diagram file (e.g. from the
  SharePoint `Draw.io` folder), and the editor's own **Save** button to
  download your work as a `.drawio` file.

