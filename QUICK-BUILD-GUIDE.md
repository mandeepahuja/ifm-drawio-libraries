# Quick Build and Auto-Wire: a guide for sales engineers

Open the tool: **[quote-editor.html](https://mandeepahuja.github.io/ifm-drawio-libraries/quote-editor.html)**

Quick Build turns a list of ifm part numbers into a finished, wired architecture diagram in a few seconds. Auto-Wire arranges and wires a diagram you drew by hand. Both feed the **Generate Quote (.xlsx)** button.

New here? Read the one-page **[cheat sheet](QUICK-BUILD-CHEATSHEET.md)** first. This guide has everything else, in the order you need it.

## Contents

1. [Build a diagram in four steps](#1-build-a-diagram-in-four-steps)
2. [Cables, wirable cables, adapters, accessories and splitters](#2-cables-wirable-cables-adapters-accessories-and-splitters)
3. [Masters, hubs, ports and signals](#3-masters-hubs-ports-and-signals)
4. [Power](#4-power)
5. [IoT gateways and IoT-only masters](#5-iot-gateways-and-iot-only-masters)
6. [Reading the preview](#6-reading-the-preview)
7. [Auto-Wire](#7-auto-wire)
8. [Generate the quote](#8-generate-the-quote)
9. [Save, open and share](#9-save-open-and-share)
10. [Things to know, and if something looks wrong](#10-things-to-know-and-if-something-looks-wrong)

---

## 1. Build a diagram in four steps

1. Click **Quick Build**.
2. Type part numbers in the boxes. Suggestions appear as you type; press **Enter** or **Tab** to accept one. Everything is capitalised for you.
3. Read the **Preview** on the right of the window (section 6): a **draft of the diagram** as it will be built, the totals and the problems, then the list of parts.
4. Click **Build Diagram** (always at the bottom right of the window).

The window has two sides: you type on the left, you see the result on the right, and nothing moves when the preview fills in. At the top right are **Start from** (team scenarios, the five examples, open or save a file) and **Syntax help** (the cheat sheet, opened over the preview only when you ask for it).

Not sure what to type? Open **Start from** and pick an example (**Basic system**, **With cable part numbers**, **Two masters, all features**, **Splitters and Y cables** or **Splitters with every cable**) or a team scenario, then change the part numbers.

### Two ways to enter a master and its ports

Above the master box there are two tabs. **Type it** is the text box (everything in this guide). **Port by port** shows one card per master with a row for every port (X1, X2 ... with its Class A or B), a part box and a cable box in each row. Type a part number (or a hub with its sensors in brackets, `AL2301(4x IF6123)`), and the cable if you want one; leave a row empty to keep that port free. `4x PN2094` in a row covers the next three ports. **+ Add IO-Link master** adds a card, the cross removes one. It is the same text underneath: switching tabs loses nothing, and what you type on one side shows on the other. A master with a port list typed in the devices box moves onto its card. A power distribution module with masters in its brackets (`DN4218, AC2951(AL1322(PN2094), AL1322(O6D100), AL2305(PN2094))` in the power supply box) shows as a group: the module on top (its other members, such as a hub, in a box of their own and its cable below), and one card for each master it feeds; **+ master** in the group adds another. Devices without a port stay as text in the box under the cards, and the supply stays as text in the power supply box. The window remembers the tab you used last.

### The boxes

| Box | What goes in it | Example |
|---|---|---|
| PLC / Controller / Switch | The controller or Ethernet switch (PLCs from the Controllers library: `CONTROLLOGIX`, `S7-1500`, `S7-1200`, `LOGO`, `M580` / `SCHNEIDER M580`) | `CONTROLLOGIX`, `CR1203`, `AL3050` |
| 24V DC Power Supply | The power supply (and power splitters) | `DN4012` |
| IO-Link Master(s) | One or more masters | `AL1422`, `2x AL1422` |
| Sensors / Hubs / Devices | Everything else | `PN2094, SM6020, 2x VVB306` |
| Diagram details (title, customer, discount %) | Optional, in a section that opens when one is filled in. They print on the diagram and carry into the quote | `Acme Foods`, `10` |

### The language in one minute

| Type | Say it as | Example |
|---|---|---|
| `,` | "and" | `PN2094, SM6020` |
| `4x` | "four of" | `4x PN2094` |
| `( )` | "with ... on it" | `AL2301(4x IF6123)` |
| `@` | "using cable ..." | `PN2094 @ EVC108` |
| `\|` | "and 24 V cable ..." | `AL1422 @ E12283 \| EVCA21` |
| `+` before `@` | "on the same port" | `IF6123+IF6123` |
| `+` after `@` | "joined into one cable" | `PN2094 @ EVC810 + E11686 12 m + EVC812` |
| `-`, `X5:` | "empty port", "port 5" | `AL1422(PN2094, -, X5: SM6020)` |

**Outside the brackets plugs into the master. Inside the brackets hangs off the part before it. `@` is the cable that part is connected with, going toward the master.**

**`+` has two jobs, and the position decides.** Before `@` it puts two sensors or signals on one port (`IF6123+IF6123`, `DI+DO`). After `@` it joins parts into one cable. It never adds an accessory: a clamp, adapter or gasket goes in the sensor's brackets, `PN2094(E10014)`. If you type `PN2094+E10014`, Quick Build tells you so.

### Typing tips

- **Several of one part:** `4x PN2094`.
- **Build it up step by step.** You do not need the whole system first. Type a hub with its sensors (`AL2384(4x TSM201)`) and build: the sensors are wired to the hub, and the preview says the hub's IO-Link input is open. Add an IO-Link master and build again: the hub is wired to it. Then add the power supply and the controller the same way. At every step the tool wires what it can and tells you what is still missing. Auto-Wire works the same on a canvas that is only partly drawn.
- **Search Parts (top bar):** type a part number or a few words (`PN2094`, `pressure 10 bar`, `IO-Link master EtherNet/IP`) and click a result, or press Enter. The part is put on the page you have open with its exact part number, ready for Auto-Wire and the quote. Use it instead of dragging a family picture from the library, which arrives labelled `PNxxxx` and has to be retyped.
- **Search Parts inside Quick Build** (top right of the window, next to *Syntax help*): the same search, but a click types the part number into the box it belongs in. Each result says where: a controller or switch into *PLC / Controller / Switch*, a supply or power splitter into *24V DC Power Supply*, a master into *IO-Link Master(s)* (in *Port by port*: a new card), and a sensor, hub or splitter into the sensors box. If your cursor was in a port of a master card, or inside the brackets of a hub, the sensor goes right there. The panel stays open, so you can add one part after another.
- **Messages:** results and warnings appear at the top right as a short title and a list. Point at a message to keep it open; the cross closes it. Missed one? Click the **bell** at the right of the top bar: it keeps every result and warning since you opened the page, and its red number counts the ones you have not seen.
- **Add to an existing diagram:** tick *Append as a new skid / zone*. Your current diagram stays and the new zone is added beside it, on the page you have open.
- **Several pages:** Quick Build builds on the page you have open. The other pages of the drawing stay as they are.
- **Saving:** the **Save** button of the editor (or Ctrl+S), **Export Diagram (.png)** and **Generate Quote (.xlsx)** open the Windows "Save as" dialog in Edge and Chrome: choose the name and the folder. The next one opens in the same folder. In other browsers you are asked for a name and the file goes to your Downloads folder.
- **Where the file tools are:** **Open .drawio**, **Bring Cables to Front** and **Export Diagram (.png)** sit in the editor's toolbar, just left of its **Save** button. In a narrower window they show shorter names, or sit under **More** next to *Open .drawio*.
- **The IO-Link port of the power supply:** the DN4217, DN4218 and DN4237 have an IO-Link socket (Com) for load and diagnostics in the PLC. Tick *Wire the IO-Link port of the power supply* under **Options** and the supply gets an IO-Link cable to X1 of the first master. If X1 is taken by a device you typed, it uses the first free Class A port; if the masters are full, your devices keep their ports and the supply is not wired (a note says so). The port counts in the capacity chip. Off by default. A share link keeps the setting (`psuiol=1`).
- **Keep your work:** see [Save, open and share](#9-save-open-and-share).

---

## 2. Cables, wirable cables, adapters, accessories and splitters

### 2.1 What is this part?

Everything that sits between your devices, or on them, falls into one of these. The ifm catalog tells Quick Build which kind a part is, so you only choose how to type it.

| It is a ... | Examples | You type | What you get |
|---|---|---|---|
| **Cable** between two ports | patchcord `EVC013`, Ethernet `E12283` | `PN2094 @ EVC013` | The cable is labelled on the diagram and counted in the quote |
| **Wirable cable** you build yourself | wirable socket `EVC810`, bulk cable `E11686`, wirable plug `EVC812` | `PN2094 @ EVC810 + E11686 12 m + EVC812` | Three quote lines; the bulk cable becomes reels |
| **Adapter** (an inline device with a second connector: the sensor plugs into it) | `DP2200`, `SR0150`, `JN2200` | `DP2200(PN2094)` | The adapter sits on the master port (black IO-Link cable), the sensor on the adapter (blue cable); both are in the quote |
| **Accessory** (not electrical: clamp, bracket, gasket, thermowell, magnetic mount) | `E10014`, `E30448` | `PN2094(E10014)` | Hangs just below the sensor, takes no port and no cable, and is in the quote |
| **Splitter** (a small body: one plug, two sockets A and B) | `EBC113` | `IF6123+IF6123 @ EBC113` | The splitter is drawn between the port and the two sensors |
| **Y cable** (a cable with two legs) | `EVC682` | `IF6123+IF6123 @ EVC682` | Two cables from one port, labelled `(leg A)` and `(leg B)`, counted once |
| **Hub** (an IO module with its own ports) | `AL2301` | `AL2301(4x IF6123)` | The hub sits on a master port, its sensors on the hub (section 3) |
| **Power splitter** | `E12788` | in the *Power supply* box: `DN4012, E12788` | The splitter is wired between the supply and the devices it feeds |

Three questions settle most cases:

1. **Does the signal or power pass through the part?** Yes: it is a cable, adapter, splitter or hub. No: it is an accessory, and it goes in the brackets of the part it is mounted on.
2. **Do you buy the cable, or build it?** Buy it: `@ part number`. Build it: `@ connector + bulk cable + connector`.
3. **Two sensors on one port?** Use a splitter (drawn as a device) or a Y cable (drawn as two cables).

### 2.2 Cables

Add `@` and the cable's part number after any device. The cable is labelled on the diagram and counted in the quote.

| You want | Type | What you get |
|---|---|---|
| A cable to one sensor | `PN2094 @ EVC108` | The cable from the master to that sensor is labelled `EVC108` |
| The same cable on 4 sensors | `4x PN2094 @ EVC108` | Four cables labelled `EVC108` |
| A master's two cables | `AL1422 @ E12283 \| EVCA21` | First part number = **Ethernet** cable, second = **24 V power** cable (section 4) |

**Finding the cable.** After typing `@`, just start typing. The list searches the whole ifm US connection-technology catalog (about 2,400 parts):

- a part number: `EVC35`
- words from the description: `ethernet`, `m12 5p`, `patchcord`
- a length: `5m` (shows cables that are exactly 5 m)

Each suggestion shows the description, the length, the connector, and the US list price.

#### Which cable fits? Both ends matter

The first cable of a device (a sensor's cable, a hub's IO-Link cable, a master's Ethernet cable) runs between two ports, so it needs a **connector on both ends**. The ifm catalog names the types:

| Catalog type | Ends | Between two M12 devices? |
|---|---|---|
| **Patchcord / connection cable** (`EVC013` 2 m, `EVC014` 5 m, `EVC108` 10 m; Ethernet: `EVC905`, `E12283`) | M12 plug and M12 socket (or RJ45) | **Yes**: master port to sensor, hub port to sensor, Ethernet |
| **Y cable** (`EVC682`) | one plug, two sockets | Yes (section 2.6) |
| **Cordset** (`EVC004`, `EVC354`, `EVCA21`) | M12 connector on one end, **flying leads** on the other | **No.** A cordset is for a device wired to a terminal block, a controller or a junction box |
| **Wirable connector + bulk cable** | you assemble it | Only with a connector on **both** ends (section 2.3) |

Quick Build warns when the first cable is a cordset or a wirable connector with one end only. The 24 V cable is not checked this way: a cordset such as `EVCA21` is the right cable from a power supply with terminals (DN4012) to a master. If your sensor really has flying leads or a fixed cable, leave the cable off or ignore the warning.

**The connector coding is checked too.** A cable whose connectors do not match the socket (the A-coded `EVC108` as the 24 V cable of an L-coded AL1422, for example) is flagged, and so is a power supply with A-coded outputs feeding an L-coded input.

#### Try it: three cable checks

Fill the boxes once: **PLC** `CONTROLLOGIX`, **Power supply** `DN4012`, **IO-Link Master(s)** `AL1422`. Then type this in the **Sensors** box and look at the Preview:

| Sensors box | What you see |
|---|---|
| `PN2094 @ EVC004` | **Warning:** "EVC004 is a cordset: an M12 connector on one end and flying leads on the other, so it cannot connect PN2094 to a port. Use a patchcord with a connector on both ends, e.g. EVC013 (2 m), EVC014 (5 m) or EVC108 (10 m)." |
| `PN2094 @ EVC013` | **Clean.** `EVC013` is a patchcord (M12 plug and socket). The cable is labelled `EVC013` and counted in the quote |
| `O6D100 @ EVC810 + E11686 12 m` | **Warning:** "The cable built for O6D100 has a wirable connector on one end only; the other end has flying leads. Add a second wirable connector after the bulk cable, e.g. EVC810 + E11686 12 m + EVC812 (plug), or use a patchcord." |
| `O6D100 @ EVC810 + E11686 12 m + EVC812` | **Clean.** The quote has `EVC810` x1, `E11686` 12 m (1 reel) and `EVC812` x1 |
| `AL2301(PN2094) @ EVC004` | **Warning** for the hub's cable too: "EVC004 ... cannot connect AL2301 to a port". The check covers every cable that runs from a port to a device |
| `AL1422 @ E12283 \| EVCA21` in the *Master* box | **Clean**, although `EVCA21` is a cordset: the 24 V cable (after `\|`) is not checked |

### 2.3 Wirable cables

A **wirable connector** has no cable on it, so you build the cable yourself: a connector on each end and bulk cable between them. Type them after `@`, joined with `+`:

`PN2094 @ EVC810 + E11686 12 m + EVC812`

| Part | What it is |
|---|---|
| `EVC810` | wirable M12 **socket**, for the sensor end |
| `E11686 12 m` | **bulk cable**, with its length in metres |
| `EVC812` | wirable M12 **plug**, for the master or hub port end |

- **Both ends need a connector.** One wirable connector with bulk cable leaves flying leads on the other end, which is only right for a device wired to a terminal block. Quick Build warns when the first cable has a wirable connector on one end only.
- **Bulk cable is sold on a reel.** The quote adds up every length you used and tells you how many reels that is, for example "12 m needed = 1 reel(s)". Two sensors with 12 m each give 24 m of `E11686`, still one reel.
- **The preview warns** if a wirable connector has no bulk cable, or a bulk cable has no length.
- **The quote** lists each connector and the bulk cable as separate lines: two sensors give `EVC810` x2, `EVC812` x2 and `E11686` 24 m.

### 2.4 Adapters

An **adapter** is an inline device with a second connector at the other end: it plugs into a master port, and a sensor plugs into the adapter. IO-Link adapters let a plain analog or switching sensor speak IO-Link. Put the sensor in brackets after the adapter:

| You type | What you get |
|---|---|
| `DP2200(PN2094)` | The `DP2200` sits on a master port (black IO-Link cable); the `PN2094` plugs into the other end of the adapter (blue cable). Both go into the quote |
| `4x DP2200(PN2094)` | Four adapters, each with its own sensor |
| `DP2200(PN2094 @ EVC013) @ EVC108` | The same, with cable part numbers: the adapter is connected to the master with `EVC108`, and the sensor to the adapter with `EVC013` |

**Which parts are adapters?** The ones whose library picture shows a second connector: the inline IO-Link converters and displays (`DP12xx`, `DP16xx`, `DP2xxx`, `DP3xxx`, `EIO104`, `TP2017`), the control monitors for flow sensors (`SN0150`, `SR0150` and similar), the evaluation units for temperature sensors (`TP2001`, `TP3231`, `TRxxxx`), the inclination sensors with two M12 connectors (`JN220x`), the valve position sensors (`MVQ201`, `MVQ301`) and the vibration diagnostic electronics (`VSE...`). Any other sensor typed with something in brackets takes **accessories**, not a sensor.

### 2.5 Accessories

An **accessory** is a part that is mounted on a sensor but carries no signal: a mounting clamp, bracket, cover, welding adapter, gasket, thermowell or magnetic mount. Put it in the brackets of the sensor it belongs to:

| You type | What you get |
|---|---|
| `PN2094(E10014)` | The `E10014` clamp hangs just below the `PN2094`. It uses no port and no cable, and is in the quote |
| `PN2094(E10014) @ EVC108` | The same, with the sensor's cable named |
| `PN2094(E10014 @ EVC013) @ EVC108` | Only if the accessory really has a cable: a blue cable is drawn from the sensor to the accessory |
| `VVB306(E30448) @ EVC013` | A magnetic mount (library part) on a vibration sensor, with the sensor's cable named |

- **About 1,100 accessories are drawn with their own ifm.com picture:** the mounting accessories (clamps, brackets, mounting sets) and the process-connection accessories (adapters, welding adapters, gaskets, thermowells), with the description and list price in the quote. Quick Build fetches the picture when you build, so it needs an internet connection; without one the accessory is drawn as an orange box and the build says so. Type the part number in the brackets, or start typing it and pick it from the list.
- **Magnetic mounts and mounting accessories are never wired.** If you type one on its own, outside any sensor's brackets, it is drawn beside the diagram with a note, and gets no port and no cable: `PN2094(E30448)` is what you want.
- **Not an accessory:** if the part in the brackets is electrically connected (a sensor behind an adapter, section 2.4), it is a device, not an accessory.

### 2.6 Splitters and Y cables

Both give one port two sensors, A and B. A **splitter** is a small device, drawn with its two sockets. A **Y cable** is a cable with two legs, drawn as two cables from the port.

| You type | What you get |
|---|---|
| `AL2301(IF6123+IF6123 @ EBC113)` | The two sensors hang on the sockets A and B of an `EBC113` splitter, which is drawn between the hub port and the sensors |
| `AL1422(X5: EBC113(IF6123 @ EVC013, IF6123 @ EVC014) @ EVC108)` | The splitter typed as a device, so every cable can be named: `EVC108` runs from the port to the splitter, `EVC013` and `EVC014` from the splitter to each sensor. It is on `X5:` because two inputs need a Class A port (see below) |
| `AL2301(IF6123+IF6123 @ EVC682)` | A Y cable: two cables from the port, labelled `(leg A)` and `(leg B)`. The quote counts the part once |
| `AL1422(DO+DO @ EVC682)` | The same for plain signals: one output on each leg. `DO+DO @ EBC113` does the same on a splitter |
| `AL2301(8x EBC113(IF6123 @ EVC013, IF6123 @ EVC012) @ EVC013)` | Eight splitters on a hub, every cable named, each counted in the quote |

- **Quick Build knows the parts from the ifm catalog:** 21 A-coded signal splitters (`EBC...`, `EBF...`, `EBT...` and a few `E1...`) and 125 Y cables. The two PNI T splitters (`E11566`, `E11696`) fan one pressure sensor out to two ports and are only counted in the quote.
- **A port must have a pin for every signal.** On an AL14xx, X1 to X4 are Class B (pin 2 is an output) and X5 to X8 are Class A (pin 2 is an input). So a splitter or Y cable with **two inputs** goes on X5 to X8 (`X5:` jumps to port 5), and **two outputs** (`DO+DO`) need X1 to X4. On the wrong port Quick Build warns with the pins of that port. On a hub (`AL2301`) every port takes either. A `DO+DO` with no cable named stays one grey box.
- **A splitter or Y cable on a port that carries one signal** (the AL5121 pins, the temperature modules), or more than two sensors on one, gets a warning. An IO-Link sensor may use a splitter too: it then runs as a plain switching signal.
- **The splitter's pin assignment** follows the ifm A-coded splitter (plug pin 4 to socket A, pin 2 to socket B). Check the datasheet for other variants. The coding of the splitter's connectors is not compared with the port.
- **Y-cable labels** `(leg A)` and `(leg B)` may sit on top of a sensor name. Drag a label if it is in the way.
- **Examples:** the *Splitters and Y cables* and *Splitters with every cable* examples in *Start from* show three splitter styles (orange `EBC113`, white food-grade `EBF007`, `EBT006` typed as a device with its own cable), a Y cable and an L-coded power splitter together.

---

## 3. Masters, hubs, ports and signals

### 3.1 A hub with its own sensors

`AL2301(4x IF6123)`. A hub is itself one IO-Link device that plugs into a master port. An IO-Link sensor also works on a hub port (as a digital or analog input), so you choose, and Quick Build keeps it where you typed it. A sensor with no IO-Link is wired with the blue standard cable wherever it goes.

A hub with no IO-Link master in the system yet is drawn on its own with its sensors wired, and the preview says its IO-Link input is open. Add a master and it is wired to it.

### 3.2 Several masters and ports

By default the sensors are spread over the masters automatically. To choose, put the sensors in brackets after each master. **The position in the brackets is the port number** (X1, X2, X3 ...). A four-port master has X1 to X4, an eight-port master X1 to X8.

| You type | What you get |
|---|---|
| `AL1422(PN2094, SM6020, -, O6D100, DI, DO)` | PN2094 on X1, SM6020 on X2, X3 left free (`-`), O6D100 on X4, a plain digital input on X5, a plain digital output on X6 |
| `AL1422(PN2094, X5: SM6020)` | `X5:` jumps to port 5 |
| `AL1422(PN2094, SM6020), AL1422(O6D100, TW2000)` | Two masters, each with its own sensors |
| `AL1422(PN2094) @ E12283 \| EVCA21, AL1422(TW2000) @ EVC905 \| EVCA42` | The same, with the Ethernet and 24 V cable part numbers of each master (first from PLC/supply, second chained M12-to-M12) |
| `AL1422(DP2200(PN2094), AL2301(4x IF6123), 2x SM6020)` | Adapters, hubs and quantities all work inside the brackets |
| `AL5121(16x IFS213)` | An AL5121 hub with 16 inductive sensors, one per pin |

Good to know:

- **Type everything in the *IO-Link Master(s)* box.** That is the simplest way. You can type the cables before or after the brackets: `AL1422 @ E12283 | EVCA21 (PN2094)` and `AL1422(PN2094) @ E12283 | EVCA21` mean the same thing.
- If you type a plain master in the master box and masters with port lists in the *Sensors* box, the port lists are moved onto the plain master(s) in order. You do not get extra masters.
- Anything left in the *Sensors* box is placed automatically on a free port.
- A port number that does not exist, or is used twice, gives a warning and that device goes on a free port instead.
- `2x AL1422(...)` puts the brackets on the first master only. List masters separately when they differ.

### 3.3 Plain signals: DI, DO, AI, AO

`DI`, `DO`, `AI` and `AO` are a plain digital or analog input or output. They are drawn as grey boxes, have no part number and are not in the quote.

- **Every master port has two signal pins**, so `DI+DI`, `DI+DO` or `DO+DO` puts two plain signals on one port: `AL1422(DO+DO, X5: DI+DI, DI+DO)` (`DO+DO` on X1, a Class B port; `DI+DI` on X5 and `DI+DO` on X6, Class A ports).
- **Class A and Class B ports are different.** On the AL14xx, X5 to X8 are Class A: DI on pin 2, and IO-Link or **one** DO on pin 4. X1 to X4 are Class B: an output on pin 2, so only **they** take `DO+DO`. A `DO+DO` with no port number is placed on the first free Class B port; the AL16xx ports can be set to A or B each.
- **The pins decide.** Every port is checked against the pins in its own datasheet. For example an AL2350 carries one `AI` (pin 2) and one `AO` (pin 4) per port, so `AI+AO` fits but `AI+AI` does not.
- An `AI` or `AO` needs a hub with analog inputs or outputs (AL2605, AL2350); an IO-Link master has none.

### 3.4 Two sensors on one hub port

IO modules with two input pins per port (AL2301, AL2321 and the other `8XMP/DX` and `8XDX/DX` modules, the `6x2` and `10x2` DI/DO modules, AL2401, AL2841) take two sensors on one port: `AL2301(8x IFS213+IFS213)`. The second sensor rides next to the first and gets its own cable from the same socket.

Modules with one signal per port or pin (AL5121 and AL5141 with 16 pins, AL5020 and AL5021, the temperature modules AL2284 and AL2384, the M8 modules) take one sensor each, so `AL5121(16x IFS213)` fills the 16 pins. A pair typed on such a module is split onto separate pins and Quick Build says so.

### 3.5 What the preview knows about each port

Under every master, hub, Ethernet module, switch and power supply the preview shows a **Datasheet** line. It is read from that part's own ifm.com datasheet, one part at a time, and tells you what each port is for. For example an AL2605 is "IO-Link module · IO-Link in (M12 A, needs a Class A master port) · AUX 24 V (M12 L) · 8 ports: X1-X8 (pin 2 DI/DO/AI, pin 4 DI/DO) [16 DI, 16 DO, 8 AI]".

What Quick Build and Auto-Wire do with it:

| Rule | What you get |
|---|---|
| **AUX power** | A hub or module with an AUX / second power socket (AL2605, AL2330, AL2537 ...) gets a 24 V cable from the power supply to that socket. Without it the module does not power its sensors or outputs. Type the cable after `\|`: `AL2605 @ EVC013 \| EVCA21` (first = IO-Link cable to the master, second = AUX cable) |
| **Ethernet modules** | AL4xxx are Ethernet modules with digital ports, not IO-Link masters. Their sensors get the blue standard cable, and an IO-Link hub is not placed on them. Some have output ports and input ports (AL4202: X1-X4 outputs, X5-X8 inputs): sensors go to the input ports, a `DO` to an output port |
| **Input and output modules** | A sensor on an output module (AL2330) or a `DO` on an input module (AL2240) is flagged |
| **Class B** | A hub that needs a Class B master port (AL2303, AL2323) goes on X1-X4 of an AL14xx, or X5-X8 of an AL1000, AL1010, AL1020 or AL1030 (4 Class A + 4 Class B ports). A Class A-only master (AL13xx) gets a warning |
| **Cabinet masters (AL1901, AL1921, AL1930, AL1940, AL1950, AL1970)** | IP20 masters for the control cabinet. The Ethernet sockets are **RJ45** (3 on the AL19x1, 2 IoT on the AL1950) and the supply and the eight IO-Link ports are **push-in terminals**, not M12 sockets. So the Ethernet cable needs an RJ45 end (`E12283` is M12 to RJ45) and each sensor or hub needs a **cordset**: an M12 connector on the device and flying leads into the terminal (`EVC001` 2 m, `EVC002` 5 m, `EVC003` 10 m). `AL1921 @ E12283 (PN2094 @ EVC001, SM6020 @ EVC002)` is right; `AL1921 (PN2094 @ EVC013)` is flagged, because `EVC013` has a connector on both ends. The terminals and RJ45 sockets are drawn without an M12 plug. The AL1950 is IoT only (section 5) |
| **IP67 masters AL1000, AL1010, AL1020, AL1030** | The older generation: 4 Class A and 4 Class B ports (Class B has the extra supply on pin 2, no digital input), and a **T-coded** 24 V in and out, so a supply with A or L-coded outputs gets the coding warning. The AL1010 is a **PROFIBUS** master: it has no Ethernet port, so the controller is not wired to it (the preview says so) and a cable typed first for it is flagged |
| **Pins** | Each port's pins are checked as in section 3.3 |
| **Coding** | Cable and supply coding is checked as in section 2.2 |

A part for which the datasheet gives no coding for a socket (a few AL13xx) is not checked for it; the preview shows "?" and never guesses.

---

## 4. Power

- **The 24 V cable** is the second cable of a master, after `|`: `AL1422 @ E12283 | EVCA21`. The AL1422 power input is L-coded, so the cable must be too (`EVCA21` is). A cordset with flying leads is right here, because the supply end is a terminal block (DN4012).
- **Hubs with an AUX socket** get their own 24 V cable from the supply (section 3.5).
- **Chaining power between masters.** A master with a power-out socket passes its power on to the next master, but only to a power input of the same coding. An AL1422 (L-coded out) feeds the next AL1422. It cannot feed an A-coded AL13xx, and ifm has no cable or adapter between the two, so the second master gets its own cable from the supply and the preview says why.
- **Power splitters** (L-coded Y and H: `E12787`, `E12788`, `E12789`). Type them in the *Power supply* box next to the supply: `DN4012, E12788`. The supply feeds the splitter and the splitter feeds the first devices the supply would have powered directly (two outputs for the Y, three for the H).
- **Power distribution modules** (`AC2950` and `AC5050` with 4 outputs, `AC2951` and `AC5051` with 8: A-coded; `EBF017` and `EBC171` with 7: L-coded). Type one in the *Power supply* box after the supply: `DN4218, AC2951`. The supply feeds the module, and the module feeds the devices that need 24 V, one per output: the masters, the AUX socket of a hub, switches and displays. To choose which devices it feeds, write them in brackets after the module: `DN4218, AC2951(AL1322(PN2094, SM6020), AL2305(PN2094))`. Only those are fed from it, and the preview says "(24 V from AC2951)". The coding is checked on both sides, the supply into the module and the module into each device: an AL14xx 24 V input is L-coded, so an A-coded module cannot feed it directly (use `EBF017` or `EBC171`, or power that master from an L-coded supply). More devices than outputs gives a warning.
- **L-coded to A-coded power splitters (Banner, third-party library)**: `818405` (R50: 2 A-coded drops) and `818182` (R95: 4 A-coded drops) take an L-coded supply (16 A, e.g. `DN4237`) and give A-coded 4-pin power drops (4 A each) for A-coded masters and hubs, plus one L-coded pass-through socket. Type one in the *Power supply* box like a module: `DN4237, 818182(AL1322(PN2094), AL1322, AL2605(PN2094))`. The A-coded devices get the drops; the first L-coded device (an AL14xx, or the L-coded AUX socket of an AL2605) gets the pass-through. A second L-coded device, or more A-coded devices than drops, stays on the supply with a note. The R95 drops carry pins 1 and 3 only (US). They have no list price in the quote: enter it by hand.
- **Displays with a 40-pole AMP connector** (CR1074-CR1079, CR1102, CR1103, CR1150-CR1152, CR1202-CR1204, CR1213) cannot be powered without a power cable. When one is in the diagram, Quick Build puts the 0.6 m power cable **E70450** on its 24 V link and in the quote, and the preview says "added automatically". Auto-Wire does the same for an unlabelled 24 V cable to such a display.
  - The display has one power socket, so use one power cable. Type it to replace the default: `CR1204 @ EVC904 | E70451` (5 m instead of 0.6 m), `| EC0705` (AMP cordset) or `| EC0706` (wirable AMP connector). Two of them, or any other part, gets a warning. `CR1204 @ E70450` is read as the 24 V cable.
  - The cable is drawn with its ifm.com picture next to the display (needs an internet connection when you build), because the picture shows which connector goes on the display. The picture has no text, so the quote counts the part once, from the cable label. Auto-Wire moves the picture with its cable.
  - The list comes from the accessory list of each display on ifm.com (`tools/library-rebuild/survey_hmi_power.py` reads it again). E70450 is the default chosen here; ifm.com does not list it for the CR1213.

---

## 5. IoT gateways and IoT-only masters

- **IoT gateways (AE21xx, AE24xx)** are placed to the right of the IO-Link masters and wired to the **IoT port** of the nearest master (AL13xx has one, AL159x has two). If the master has no IoT port, the gateway goes to the master's right-hand top Ethernet port instead. AE31xx and AE34xx are treated as controllers.
- **IoT-only masters (AL1352, AL1353)** have no fieldbus port. Their two top Ethernet ports are IoT ports, so several can be daisy-chained, and the chain connects to an IoT gateway. The tool shows a warning if there is no gateway.

---

## 6. Reading the preview

| What you see | What it means |
|---|---|
| Green **Exact** | The part number is in the catalog. The right picture is used |
| Yellow **Family** | The part is matched to its product family (for example `AL1422` to `AL14x2`) |
| Green **Accessory** | An ifm.com accessory. It is drawn with its ifm.com picture |
| Red **Not found** | The part is not in the catalog. It appears as an orange box with the text you typed. Check the spelling, or use *Request Missing Part* |
| "3 of 8 IO-Link ports used" | How full each master or hub is. Red means you added more devices than it has ports. The extras are shown as *unplaced* |
| **Datasheet** line | What the ports of a master, hub, module, switch or supply are (section 3.5) |
| Yellow warning boxes | Things to fix before you send the diagram: a cable that cannot connect two ports, a wirable connector with no bulk cable, a signal a port cannot carry, a missing master or supply |

The tool never guesses a picture. A part it does not know is shown as an orange box, not a lookalike.

Where two cables have to cross, the one drawn later hops over the other with a small arc. The tool prefers a hop to a cable that circles a device, so you will see an occasional hop, but few long detours.

A sensor whose only connector is at the bottom of its picture (most position and motion sensors) can be **drawn flipped** (off by default; add `?flip=auto` to the page address to try it), decided sensor by sensor: a sensor below its master or hub is flipped so its connector faces up and the cable arrives from above instead of looping round it, while a sensor above the master keeps its natural picture, its connector already facing down to the port. The picture is mirrored (the housing appears upside down), nothing else changes, and Auto-Wire keeps or applies the same flip. `?flip=1` flips all of them.

The drawing reads top-down: the controller first, then the switch, the masters and hubs, and the sensors; the power supply sits beside or under the controller, not above it.

A small power splitter (such as an E12788) is turned round when that makes its cables run cleaner, for instance a supply cable that would otherwise wrap round the splitter. With a controller, a switch and a supply, the controller and supply can also sit side by side in the top row with the switch below them.

---

## 7. Auto-Wire

Drew the diagram by hand, or dragged shapes from the library? Click **Auto-Wire**.

- It arranges the devices neatly and connects every port with the right cable colour.
- It keeps any cable part-number labels you already typed.
- **It understands what you drew by hand.** A sensor you cabled to an adapter stays behind that adapter. A part cabled to a sensor with no port of its own (a bracket, cover ...) becomes an accessory of that sensor. A cable you plugged into a specific master port keeps that port. Diagrams made by Quick Build carry the same information, so running Auto-Wire on them gives the same wiring back.
- **Digital inputs and outputs:** a box labelled `DI`, `DO` or `DI+DO` (two signals on one port) is wired to a master port like any sensor, with the same Class A/B rules and warnings as Quick Build.
- **Splitters and power splitters:** a splitter with sensors cabled to its sockets keeps them on that splitter, and a power splitter on the canvas is wired between the supply and the devices it feeds. Two sensors typed as a pair on one hub port stay a pair.
- **Power distribution modules** (section 4): a module on the canvas is wired between the supply and the devices it feeds, one per output, and its coding is checked on both sides. Draw a cable from the module to a device to assign that device to it; the other devices are fed from the supply.
- **The IO-Link port of the power supply:** draw a cable from the supply's Com socket (or from the supply to an IO-Link port of a master) and Auto-Wire wires the supply's IO-Link port to that master port; a 24 V cable you draw to the master's power input is not read as one. A drawing made by Quick Build with the option ticked keeps it too.
- **Sensors are never put on a hub automatically.** They go to IO-Link master ports. A hub only gets a sensor if you put it in the hub's brackets in Quick Build, or if you drew that cable to the hub yourself before clicking Auto-Wire.
- **It checks the cables you labelled.** A cable with a part number on it (`EVC013`, one per line, optional length `(2 m)`) is checked against the sockets it plugs into, exactly as Quick Build checks the cables you type: coding (an A-coded cable on an L-coded 24 V input), a connector on both ends (a cordset used as a port cable), an RJ45 socket that needs an RJ45 cable, a cabinet master that needs a cordset. The supply is checked against the power sockets of every device, with or without labels. The problems are listed in the message after the layout. A cable with no label gets no check and no part, except the power cable of an AMP-connector display.
- It needs at least one controller, IO-Link master, hub, switch or power supply on the canvas.
- **It works on the page you have open.** With several pages in one drawing, Auto-Wire arranges and wires the open page only, and stays on it.
- **Check Drawing** (next to Auto-Wire) looks for problems without moving anything: unfinished or wrong part numbers, loose cables, cables not in a socket, two cables in one socket, devices without a cable, masters without Ethernet or 24 V, hubs not on a master, and the same wiring rules as Auto-Wire (coding, port classes). Click a problem in the list to see it on the drawing.

### Wire in Place

Arranged the page the way you want it? Click **Wire in Place** (next to Auto-Wire). It draws every cable and **leaves every device exactly where you put it**. Nothing is moved, turned round or resized.

- **Each device goes on what it is drawn beside.** A sensor goes on the nearest IO-Link master with a free port. A standard sensor (no IO-Link) or a `DI` / `DO` drawn closer to a hub than to any master goes on that hub. An IO-Link sensor stays on a master, where it keeps its IO-Link.
- **Ports follow the drawing.** A sensor to the right of a master gets a port on the master's right side, one to the left a port on the left side, and the ports are ordered so the cables do not cross. A 24 V cable takes the supply output nearest to the device.
- **What you drew by hand wins.** A cable you plugged into a specific port keeps that port. A relation remembered from an earlier Quick Build or Auto-Wire (which hub or master a sensor belongs to) is kept only while the sensor still sits nearest to that hub or master: move a sensor next to another master and Wire in Place wires it there.
- **The same rules and checks as Auto-Wire:** coding, port classes, outputs per port, cable labels, power splitters and modules, the IO-Link port of the supply.
- **Devices drawn touching each other:** a cable with no room between them is left for draw.io to route, and the message says so. Move the devices apart a little and click Wire in Place again.
- Use **Auto-Wire** when you want the tool to arrange the page for you; use **Wire in Place** when the arrangement is yours.

**Cable colours:**

| Colour | Meaning |
|---|---|
| Green | Ethernet (M12) |
| Red | 24 V DC power |
| Black | IO-Link (M12) |
| Blue | Standard sensor: anything on a hub, and a sensor without IO-Link or a `DI` / `DO` on a master (M12) |

### Picking cables and live tips (bottom right)

**Auto-Wire** and **Wire in Place** never pick cables for you. Three separate buttons in the bottom-right corner help you pick and label them:

- **Live tips: On/Off:** as you draw, a small card at the bottom left reacts to two things:
  - A **family placeholder shape** (`AL14x2`, `AL42x3`, `PNxxxx`) — opens **Search Parts** in **Replace** mode and swaps the shape in place with the exact part number.
  - An **unlabelled cable** or a **hint** you typed on a cable (`5m`, `2m PUR`, `EVC`, `?`) — shows 3 matching cables (defaulting to **2 m / 5 m / 10 m**) plus a search box where you can type any cable part number and click **Apply**.
- **Pick Cables:** lists **Unlabelled** cables or **All cables** (opens straight onto **All cables** if everything already has a part number, so you can swap any existing cable — only changed rows update). Filter by **device or cable name**, **Environment** (`Auto`, `Industrial`, `Washdown / 316L`, `Welding`), **Jacket** (`PUR`, `PVC`, `MPPE`, `TPE`), **Drag chain / Shielded / Silicone-free**, or click **Set all shown: 1 m / 2 m / 5 m / 10 m** as a starting point, then adjust individual cables using each row's own **1 m / 2 m / 5 m / 10 m** buttons or **More** length menu (`0.3` to `25 m`). Each box also accepts any custom cable part number or wirable combo.
- **Auto Pick Cables:** labels every unlabelled or hinted cable in one click (never overwrites valid cables), respects any typed hint (else picks **2 m**), and lists every choice and its specs in the message/bell panel.
- **Washdown vs. industrial & hover tooltips:** when either end is a hygienic/washdown device (like `AL1423` or `AL42x3`), suggestions automatically prefer washdown / 316L stainless / EPDM cables (`EVF…`); standard devices prefer industrial cables (`EVC…`). Hover over any labelled cable on the canvas to see its description, length, ratings (`IP69K · Drag · 4 A · 4×0.34`), and US list price.
- **In Quick Build:** typing `@` (or `|` for a master's 24 V cable) filters suggestions by both socket coding and power supply type — M12 IP67 supplies (`DN4237`, `DN4217`, `DN4218`) suggest **patchcords**, while screw-terminal supplies (`DN4012`) suggest **cordsets**.

---

## 8. Generate the quote

Click **Generate Quote (.xlsx)** at the top. The Excel file has one line per part number:

| Column | What it holds |
|---|---|
| Part Number | The part number from the diagram, including cables, connectors and accessories |
| **Description** | What the part is, taken from ifm.com. Sensors show their key specs and cables show their **length** ("Connection cable, 2 m PUR-Cable; M12 Connector") |
| Qty | How many. Cables are counted from the labels. Bulk cable is converted to reels |
| List Price | Pre-filled from the ifm US catalog for almost every part. **Check it before you send the quote**: prices change, and a few parts (and family codes like `PNxxxx`) have no public price and stay blank |
| Discount % | From the Discount you entered |
| Cost, Total | Calculated automatically once a List Price is entered |
| ifm.com Link | Opens the product page |

Cables are counted once for each cable label on the diagram. If the diagram shows `EVC108` on four cables, the quote shows quantity 4. The second leg of a Y cable carries the same part number and is counted once.

---

## 9. Save, open and share

At the top of the Quick Build window:

| Button | What it does |
|---|---|
| **Scenarios** + **Load** | Fills the boxes with a ready-made system from the team (pump skid, conveyor hub, splitters, control cabinet ...). Pick one, read the one-line description, click **Load**, change the part numbers and build |
| **Save to file** | Saves what is typed as a small file, for example `Acme line 3.qb.json`, in your Downloads folder. Keep it, or send it by email or Teams |
| **Open file...** | Opens a `.qb.json` file (yours or one a colleague sent) and fills the boxes. Then check the Preview and click **Build Diagram** |
| **Copy Share Link** | A link that opens the page and builds the same diagram, with no file to send |

- **Customer and discount are left out by default.** Tick *include customer and discount* if you want them in the file or link. Think about who you are sending it to: the discount % is part of what you would pass on.
- A Quick Build file holds only the text you typed. It has no prices or diagram, so it is tiny and always rebuilds with the current catalog.
- If the boxes already have text, Open and Load ask before they replace it.
- To use a file a colleague sent, they attach the `.qb.json` file to the message; you save it anywhere and use **Open file...**.

---

## 10. Things to know, and if something looks wrong

### Things to know

- **Family codes.** Many sensors share one picture, so you may see codes like `PNxxxx` or `SMxxxx`. Your exact part number (for example `PN2094`) still prints on the diagram and goes into the quote.
- **What is checked about cables.** The part number is checked against the connection-technology catalog (anything else still prints on the cable, and the preview shows it as *Not found*). The first cable must have a connector on both ends (section 2.2), the connector coding must match the socket, and the supply must match the power input (section 4). Not checked: the length, the pin count and M8 against M12, and whether the sensor has its own fixed cable.
- **Prices:** list prices come from the ifm US catalog as of the date printed under the quote table and can change. Check them before sending a quote.
- **Cable colour follows the sensor.** A sensor with no IO-Link on its ifm.com page (about 665 parts, for example SU7000, SF5300, TW7000 and most pressure, flow and temperature sensors with an analog output) and a plain `DI` or `DO` are wired with the blue standard cable wherever they go, on a hub or on a master port. IO-Link sensors on a master keep the black IO-Link cable; on a hub they are blue. Where a part goes is always your choice.
- **Cables without a part number.** The quote is still generated, but a yellow warning tells you how many cables have no part number (by type), so you can label them and generate again.
- **Pictures from ifm.com** (accessories and the display power cable) need an internet connection when you build. Without one you get an orange box and a message.
- **Hub and IO module pictures and ports** come from the ifm product data: sockets that do not take a sensor (the IO-Link input, auxiliary power sockets, AirBox air outlets) are not counted as ports. The AL5020 and AL5021 have loose wires, not sockets; their 16 channels are drawn as pins on the module body. Display pictures follow ifm.com, so parts that share one picture there (for example CR1202, CR1203 and CR1213) share one library entry here.
- **Missing a part?** Click **Request Missing Part** to send us the part number so it is added to the shared library.

### If something looks wrong

| Problem | What to do |
|---|---|
| The suggestion list does not appear | Type at least two characters of a part number (cables: right after `@`). Click into the box again |
| A part shows **Not found** | Check the spelling. Type fewer characters and pick from the suggestions |
| A yellow warning about a cable | Read it: it names the part and what to use instead (section 2.2). Ignore it if your sensor really has flying leads |
| An accessory is drawn beside the diagram | It was typed on its own. Put it in the brackets of the sensor: `PN2094(E10014)` |
| A cable label is in the way | Drag the label on the diagram. It is a normal draw.io label |
| The diagram looks crowded after many edits | Click **Auto-Wire** to re-arrange it. Your cable labels are kept |
| The quote has no Description or price for a part | The part is a family code (for example `PNxxxx`) or is not in the catalog. Type the exact part number on the diagram, or fill it in by hand |
