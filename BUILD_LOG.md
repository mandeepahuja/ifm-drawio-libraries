# Build log

## Current state

- **Live: v49** (`diagram-engine.js?v=49`). **Beta: v35** (`diagram-engine-v2.js?v=35`), which lays out like v49 (the only code difference is a test switch that forces the top row; it does nothing by default).
- Live has: datasheet port table (masters, hubs, modules, switches, supplies, power distribution modules), cabinet masters AL19xx, IP67 masters AL10xx, AL1322, Auto-Wire cable-coding checks, legend kept by Auto-Wire, hops on crossings, loop/detour-aware layout scoring, power distribution modules (AC2950/2951/5050/5051 A-coded, EBF017/EBC171 L-coded).
- Open, wiring (revisit): the layout judge (`tools/layout-preview/loops_report.js`) does not measure what makes some drawings look worse. Beta v34 (hub AUX cable from above) scored better on its numbers but was visibly worse on the power distribution module example, so it was reverted. Still to measure: a cable that runs close to a device it is not connected to (wraps round it), and how far a module sits from its supply. Until then, compare named examples side by side with the live version by eye before promoting any layout change.
- Open, other: controllers and displays have no port table; seven parts have no socket coding on their datasheet (AL1304, AL1340, AL1372, AL5020, AL5021, AL5121, AL5141); EBF017/EBC171 size is derived (152 mm), not from a datasheet; the module pictures in the library are small bitmaps.
- Sensors with a bottom connector (O6D100) cause about a third of the remaining ugly cables; mirroring their picture so the connector faces the master is an idea, not done (changes how real pictures look).

## Revisions (newest first)

| Version | What | Verified by |
|---|---|---|
| beta v35 | Revert of beta v34; judge gets a `BASE=` gate against the live engine | named systems identical to live; engine suites |
| beta v34 (reverted) | Hub AUX cable from above | random average better, example worse: dropped |
| live v49 | Hops on crossings, loop/detour/bend scoring, loop-aware final pick, module connectors re-measured | suites, 55 doc examples, scenarios, Auto-Wire checks; judge: loops 448 to 22 px, ugly cables 2.99 to 1.67 per system |
| live v48 | Power distribution module scenario | scenario guard |
| live v47 | Power distribution modules | `check_power_modules.py` |
| live v46 | Auto-Wire keeps the legend | `check_autowire_coding.py` |
| live v44-v45 | Missing masters, Auto-Wire cable checks | suites |

Details of each change are in the git history. Test suites and how to run them: README, sections "Port table" and "Wiring quality".
