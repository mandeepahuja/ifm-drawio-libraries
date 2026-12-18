# Build log

## Current state

- **Live: v53** (`diagram-engine.js?v=53`) = **Beta v42** (`diagram-engine-v2.js?v=42`): v52 plus the tier layout (controller + switches, then supply + modules, then masters, hubs below; gateway top right of the last master; `TIER_BONUS`; hubs are not yet forced into their own row 4: they sit under or beside their master as in v41) and the master centred over its hub (`overHub`; scenario 4, Splitters with every cable named; named judge systems no worse than live, fuzz unchanged). Live v52 = layout as v49 (sensor flipping off unless `?flip=auto`) plus (3) reading order, controller higher than the supply (`ORDER_COST`, the supply goes under or lower beside the controller; the old supply-above placement stays a candidate; fuzz 199/200 clean as live; pump skid and Y-cable examples rendered clean; random systems ugly 1.59 to 1.54), and (1) small power splitters tried in four orientations (`flipH`/`flipV`, `Engine.planAutoFlip` `opts.orient`), (2) layout `ctl-top` (controller and supply in the top row, switch below). Judge, 100 random systems: ugly 1.75 to 1.59, loops 29 to 23 px, worst loop 209 to 108 px; named systems unchanged. Cabinet scenario: the splitter no longer has cables wrapped round it. Y-cable scenario: splitter turned, the U-loops under it are gone, the controller is in the top row, but the supply cable and Ethernet still cross near the switch; open. Not promoted yet: next live version would be v50.
- Live has: datasheet port table (masters, hubs, modules, switches, supplies, power distribution modules), cabinet masters AL19xx, IP67 masters AL10xx, AL1322, Auto-Wire cable-coding checks, legend kept by Auto-Wire, hops on crossings, loop/detour-aware layout scoring, power distribution modules (AC2950/2951/5050/5051 A-coded, EBF017/EBC171 L-coded).
- Open, wiring (revisit): the layout judge (`tools/layout-preview/loops_report.js`) does not measure what makes some drawings look worse. Beta v34 (hub AUX cable from above) scored better on its numbers but was visibly worse on the power distribution module example, so it was reverted. Still to measure: a cable that runs close to a device it is not connected to (wraps round it), and how far a module sits from its supply. Until then, compare named examples side by side with the live version by eye before promoting any layout change.
- Open, other: controllers and displays have no port table; seven parts have no socket coding on their datasheet (AL1304, AL1340, AL1372, AL5020, AL5021, AL5121, AL5141); EBF017/EBC171 size is derived (152 mm), not from a datasheet; the module pictures in the library are small bitmaps.
- Flipped sensors (off by default since v51; `?flip=auto` on, `?flip=1` all; the user judged flipping not worth it unless it saves real space, e.g. a smaller page, so a future version could flip only when the page gets clearly smaller): a sensor with one bottom connector is drawn flipV when the planned drawing is cheaper that way (Quick Build and Auto-Wire; `?flip=0`/`?flip=1` override). Open: no on-page toggle; a separate text label of a hand-drawn sensor is not moved when Auto-Wire changes a flip; a second Auto-Wire can settle one sensor differently (it arranges from where devices stand); judge named case 1 reads one ugly cable more than live (loops +5 px, detour -47 px) with the flip; planning costs up to 2.5 s on drawings with many bottom-connector sensors; verified in draw.io Desktop, not yet on embed.diagrams.net.

## Revisions (newest first)

| Version | What | Verified by |
|---|---|---|
| live v53 (= beta v42) | Tier layout as a strongly preferred candidate | judge (ugly 1.54 to 1.46, fit 0.716 to 0.664; named gate: one system 4 bends more, no ugly cables), fuzz 199/200, page checks, scenarios 0, 4, 5, 7, 8 rendered |
| beta v41 | Master centred over its hub when the hub is the last left item and the master's right side is empty | `explain_hub.js`, judge `BASE=` gate (0 worse), fuzz 199/200, page checks, scenarios 2, 3, 4, 8 rendered |
| live v52 (= beta v40) | Reading order: controller above the supply (`order` score term, `row` with lower supply, final-pick guard) | judge, fuzz, `check_scenarios.py`, scenarios 0, 5, 7 rendered next to live |
| beta v39 | Splitter orientation search, `ctl-top` layout, tidy-based orientation choice | `check_autowire_flip.py` (forced orientations in Quick Build and Auto-Wire, cable ends vs library points), suites, judge with `ORIENT=1`, scenarios 5 and 7 rendered next to live |
| live v51 | Flipping off by default (`?flip=auto` / `?flip=1` opt in) | check_autowire_flip.py (default flips nothing, ?flip=auto does), scenarios |
| live v50 (= beta v37) | Flipped bottom-connector sensors, chosen per sensor by `Engine.planAutoFlip`; Auto-Wire reads and sets `flipV` | `check_autowire_flip.py`, scenarios, 55 doc examples, Auto-Wire coding and module checks; scenarios 3, 6, 8 rendered next to live |
| beta v35 | Revert of beta v34; judge gets a `BASE=` gate against the live engine | named systems identical to live; engine suites |
| beta v34 (reverted) | Hub AUX cable from above | random average better, example worse: dropped |
| live v49 | Hops on crossings, loop/detour/bend scoring, loop-aware final pick, module connectors re-measured | suites, 55 doc examples, scenarios, Auto-Wire checks; judge: loops 448 to 22 px, ugly cables 2.99 to 1.67 per system |
| live v48 | Power distribution module scenario | scenario guard |
| live v47 | Power distribution modules | `check_power_modules.py` |
| live v46 | Auto-Wire keeps the legend | `check_autowire_coding.py` |
| live v44-v45 | Missing masters, Auto-Wire cable checks | suites |

Details of each change are in the git history. Test suites and how to run them: README, sections "Port table" and "Wiring quality".
