# Quick Build cheat sheet

Type part numbers, get a wired diagram. A few symbols are all you need.

## Where to type

| Box | What goes in it |
|---|---|
| PLC / Controller / Switch | `CONTROLLOGIX`, `CR1203`, `AL3050` |
| 24V DC Power Supply | `DN4012` (and power splitters such as `E12788`) |
| IO-Link Master(s) | `AL1422` |
| Sensors / Hubs / Devices | everything else: `PN2094, SM6020` |

## The symbols (`+` has two jobs)

| Type | Say it as | Example | You get |
|---|---|---|---|
| `,` | "and" | `PN2094, SM6020` | two sensors |
| `4x` | "four of" | `4x PN2094` | four sensors |
| `( )` | "with ... on it" | `AL2301(4x IF6123)` | a hub with four sensors on it |
| `@` | "using cable ..." | `PN2094 @ EVC108` | the cable is labelled `EVC108` and goes in the quote |
| `\|` | "and 24 V cable ..." | `AL1422 @ E12283 \| EVCA21` | Ethernet cable `E12283`, 24 V cable `EVCA21` (L-coded, like the AL1422 power input) |
| `+` before `@` | "on the same port" | `IF6123+IF6123` | two sensors share one hub port |
| `+` after `@` | "joined into one cable" | `PN2094 @ EVC810 + E11686 12 m + EVC812` | wirable socket + 12 m bulk cable + wirable plug |
| `-`, `X5:`, `DI`, `DO`, `AI`, `AO` | "empty", "port 5", "a switch signal", "an analog signal" | `AL1422(PN2094, -, X5: SM6020)` | skip a port, jump to port 5 |

## The one rule

**Outside the brackets plugs into the master. Inside the brackets hangs off the part before it. `@` is the cable that part is connected with, going toward the master.**

`AL2301(IF6123 @ EVC013) @ EVC108` reads: "an AL2301 hub, connected to the master with `EVC108`, with an `IF6123` on it, connected to the hub with `EVC013`."

## What is this part? How do I type it?

| It is a ... | You type | What you get |
|---|---|---|
| **Cable** | `PN2094 @ EVC013` | The cable is labelled and counted in the quote. Use a **patchcord** (a connector on both ends: `EVC013`, `EVC014`, `EVC108`), not a cordset with flying leads (`EVC004`) |
| **Wirable cable** (you build it) | `PN2094 @ EVC810 + E11686 12 m + EVC812` | Wirable socket + bulk cable with its length + wirable plug. One connector only gets a warning. Bulk cable is sold in reels |
| **Adapter** (inline device, the sensor plugs into it: `DP2200`, `SR0150`, `JN2200`) | `DP2200(PN2094)` | The adapter on the master port, the sensor on the adapter |
| **Accessory** (clamp, bracket, gasket, thermowell, magnetic mount: nothing electrical) | `PN2094(E10014)` | Hangs below the sensor, no port, no cable, in the quote. **Never use `+` for it** |
| **Splitter** (one plug, two sockets A and B, drawn as a device) | `IF6123+IF6123 @ EBC113` | The splitter between the port and two sensors |
| **Y cable** (a cable with two legs) | `IF6123+IF6123 @ EVC682` | Two cables from one port, counted once in the quote |
| **Hub** | `AL2301(4x IF6123)` | The hub on a master port, the sensors on the hub |

Ask: does the signal pass **through** the part? Yes: cable, adapter, splitter or hub. No: accessory, in the brackets. The 24 V cable after `\|` may be a cordset (a supply with terminals needs one); every other cable needs a connector on both ends.

## Learn it in five steps

Keep **PLC** `CONTROLLOGIX`, **Power supply** `DN4012`, and press **Build Diagram** after each step.

| Step | Master box | Sensors box | What changes |
|---|---|---|---|
| 1 | `AL1422` | `PN2094, SM6020` | A master with two sensors |
| 2 | `AL1422` | `2x PN2094, SM6020` | Three sensors: two `PN2094` and one `SM6020` |
| 3 | `AL1422` | `2x PN2094, SM6020, AL2301(4x IF6123)` | A hub with four sensors on it |
| 4 | `AL1422 @ E12283 \| EVCA21` | `2x PN2094 @ EVC108, SM6020 @ EVC108, AL2301(4x IF6123) @ EVC108` | Every cable labelled; the quote counts them |
| 5 | `AL1422 @ E12283 \| EVCA21` | `2x PN2094 @ EVC108, SM6020 @ EVC108, AL2301(IF6123+IF6123 @ EBC113, 2x IF6123) @ EVC108` | Two sensors on one hub port through a splitter |

Step 5 looks like this:

![Quick Build result of step 5](docs/quick-build-example.png)

The quote for step 5 has `EVC108` x4, `E12283` x1, `EVCA21` x1 and `EBC113` x1.

## When stuck

- **Read the yellow and red messages in the Preview.** They say what the tool changed or could not do, and name the part to use instead.
- **A red "Not found"** means a spelling mistake or a part that is not in the catalog. Retype fewer characters and pick from the suggestions.
- **Cables:** after `@`, type a length (`5m`), words (`m12 5p`, `patchcord`), or part of a part number (`EVC35`) to search the catalog.
- **Not sure how to write it?** Open *Start from* in the Quick Build window and pick an example (*Syntax help* has this cheat sheet). Then change the part numbers.
- **Build it up step by step.** A hub with sensors and no master still wires. Add the master, the supply and the controller one at a time.
- **Draw it by hand instead:** put the shapes on the canvas and click **Auto-Wire**.
- **Start from a ready-made system:** pick one under *Scenarios* in the Quick Build window and click **Load**.
- **Keep or send your own:** **Save to file** makes a small `.qb.json` file; a colleague opens it with **Open file...**.

More: the **[full guide](QUICK-BUILD-GUIDE.md)**. Cables, wirable cables, adapters, accessories and splitters are in section 2; masters, hubs, ports and signals in section 3; power in section 4.
