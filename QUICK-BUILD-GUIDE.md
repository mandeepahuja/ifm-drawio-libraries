# Quick Build and Auto-Wire: a guide for sales engineers

Open the tool: **[quote-editor.html](https://mandeepahuja.github.io/ifm-drawio-libraries/quote-editor.html)**

Quick Build turns a list of ifm part numbers into a finished, wired architecture diagram in a few seconds. Auto-Wire arranges and wires a diagram you drew by hand. Both feed the **Generate Quote (.xlsx)** button.

New here? Read the one-page **[cheat sheet](QUICK-BUILD-CHEATSHEET.md)** first. Systems with adapters, splitters, port classes or gateways are covered in the **[advanced rules](QUICK-BUILD-ADVANCED.md)**.

---

## 1. Build a diagram in four steps

1. Click **Quick Build**.
2. Type part numbers in the boxes. Suggestions appear as you type; press **Enter** or **Tab** to accept one. Everything is capitalised for you.
3. Read the **Preview** at the bottom of the window (see section 3).
4. Click **Build Diagram**.

Not sure what to type? Open **How to type it** inside the window and click an example (**Basic system**, **With cable part numbers**, **Two masters, all features**, **Splitters and Y cables** or **Splitters with every cable**), then change the part numbers.

### The boxes

| Box | What goes in it | Example |
|---|---|---|
| PLC / Controller / Switch | The controller or Ethernet switch | `CONTROLLOGIX`, `CR1203`, `AL3050` |
| 24V DC Power Supply | The power supply | `DN4012` |
| IO-Link Master(s) | One or more masters | `AL1422`, `2x AL1422` |
| Sensors / Hubs / Devices | Everything else | `PN2094, SM6020, 2x VVB306` |
| Customer, Discount % | Optional. They print on the diagram and carry into the quote | `Acme Foods`, `10` |

### The language in one minute

| Type | Say it as | Example |
|---|---|---|
| `,` | "and" | `PN2094, SM6020` |
| `4x` | "four of" | `4x PN2094` |
| `( )` | "with ... on it" | `AL2301(4x IF6123)` |
| `@` | "using cable ..." | `PN2094 @ EVC108` |
| `\|` | "and 24 V cable ..." | `AL1422 @ E12283 \| EVCA21` |
| `+` before `@` | "on the same port" | `IF6123+IF6123` |
| `+` after `@` | "joined into one cable" | `O6D100 @ EVC810 + E11686 12 m + EVC812` |
| `-`, `X5:` | "empty port", "port 5" | `AL1422(PN2094, -, X5: SM6020)` |

**Outside the brackets plugs into the master. Inside the brackets hangs off the part before it. `@` is the cable that part is connected with, going toward the master.**

**`+` has two jobs, and the position decides.** Before `@` it puts two sensors or signals on one port (`IF6123+IF6123`, `DI+DO`). After `@` it joins parts into one cable (a wirable connector, bulk cable with a length, a second wirable connector). It never adds an accessory: a mounting clamp, adapter or gasket goes in the sensor's brackets, `PN2094(E10014)`. If you type `PN2094+E10014`, Quick Build tells you so.

### Typing tips

- **Several of one part:** `4x PN2094`.
- **Build it up step by step.** You do not need the whole system first. Type a hub with its sensors (`AL2384(4x TSM201)`) and build: the sensors are wired to the hub, and the preview says the hub's IO-Link input is open. Add an IO-Link master and build again: the hub is wired to it. Then add the power supply and the controller the same way. At every step the tool wires what it can and tells you what is still missing. Auto-Wire works the same on a canvas that is only partly drawn.
- **A hub with its own sensors:** `AL2301(4x IF6123)`. A hub is itself one IO-Link device that plugs into a master port. An IO-Link sensor also works on a hub port (as a digital or analog input), so you choose, and Quick Build keeps it where you typed it.
- **A sensor behind an adapter, an accessory on a sensor, two sensors on one port, splitters and Y cables:** see the [advanced rules](QUICK-BUILD-ADVANCED.md).
- **Which sensors go on which master, and on which port:** see *Several masters and ports* below.
- **Add to an existing diagram:** tick *Append as a new skid / zone*. Your current diagram stays and the new zone is added beside it.
- **Save, open and share:** see *Save, open and share* below.

### Several masters and ports

By default the sensors are spread over the masters automatically. To choose, put the sensors in brackets after each master. **The position in the brackets is the port number** (X1, X2, X3 ...). A four-port master has X1 to X4, an eight-port master X1 to X8.

| You type | What you get |
|---|---|
| `AL1422(PN2094, SM6020, -, O6D100, DI, DO)` | PN2094 on X1, SM6020 on X2, X3 left free (`-`), O6D100 on X4, a plain digital input on X5, a plain digital output on X6 |
| `AL1422(PN2094, X5: SM6020)` | `X5:` jumps to port 5 |
| `AL1422(PN2094, SM6020), AL1422(O6D100, TW2000)` | Two masters, each with its own sensors |
| `AL1422(PN2094) @ E12283 \| EVCA21, AL1422(TW2000) @ E12283 \| EVCA21` | The same, with the Ethernet and 24 V cable part numbers of each master |
| `AL1422(DP2200(PN2094), AL2301(4x IF6123), 2x SM6020)` | Adapters, hubs and quantities all work inside the brackets |
| `AL5121(16x IFS213)` | An AL5121 hub with 16 inductive sensors, one per pin |
| `AL2301(8x IFS213+IFS213)` | Two sensors on every port of an AL2301 (`+` = same port) |
| `AL2301(IF6123+IF6123 @ EBC113)` | The two sensors hang on the sockets A and B of a splitter, which is drawn |
| `AL2301(IF6123+IF6123 @ EVC682)` | A Y cable: two cables from one port, counted once in the quote. `AL1422(DO+DO @ EVC682)` puts one output on each leg (needs a Class B port, X1-X4) |

Good to know:

- **Type everything in the *IO-Link Master(s)* box.** That is the simplest way. You can type the cables before or after the brackets: `AL1422 @ E12283 | EVCA21 (PN2094)` and `AL1422(PN2094) @ E12283 | EVCA21` mean the same thing.
- If you type a plain master (for example `AL1422 @ E12283 | EVCA21`) in the master box and the masters with port lists in the *Sensors* box, the port lists are moved onto the plain master(s) in order. You do not get extra masters.
- Anything left in the *Sensors* box is placed automatically on a free port.
- `DI`, `DO`, `AI` and `AO` are drawn as grey boxes. They have no part number, so they are not in the quote. Quick Build warns if a digital signal does not fit its port (the Class A and B rules are in the [advanced rules](QUICK-BUILD-ADVANCED.md#2-digital-signals-and-port-classes)).
- A port number that does not exist, or is used twice, gives a warning and that device goes on a free port instead.
- `2x AL1422(...)` puts the brackets on the first master only. List masters separately when they differ.

---

### Save, open and share

At the top of the Quick Build window:

| Button | What it does |
|---|---|
| **Scenarios** + **Load** | Fills the boxes with a ready-made system from the team (pump skid, conveyor hub, splitters, control cabinet ...). Pick one, read the one-line description, click **Load**, change the part numbers and build. |
| **Save to file** | Saves what is typed as a small file, for example `Acme line 3.qb.json`, in your Downloads folder. Keep it, or send it by email or Teams. |
| **Open file...** | Opens a `.qb.json` file (yours or one a colleague sent) and fills the boxes. Then check the Preview and click **Build Diagram**. |
| **Copy Share Link** | A link that opens the page and builds the same diagram, with no file to send. |

- **Customer and discount are left out by default.** Tick *include customer and discount* if you want them in the file or link. Think about who you are sending it to: the discount % is part of what you would pass on.
- A Quick Build file holds only the text you typed. It has no prices or diagram, so it is tiny and always rebuilds with the current catalog.
- If the boxes already have text, Open and Load ask before they replace it.
- To use a file a colleague sent, they attach the `.qb.json` file to the message; you save it anywhere and use **Open file...**.

---

## 2. Putting cable part numbers on the diagram

Add `@` and the cable's part number after any device. The cable is labeled on the diagram and counted in the quote.

| You want | Type | What you get |
|---|---|---|
| A cable to one sensor | `PN2094 @ EVC108` | The cable from the master to that sensor is labeled `EVC108` |
| The same cable on 4 sensors | `4x PN2094 @ EVC108` | Four cables labeled `EVC108` |
| A master's two cables | `AL1422 @ E12283 \| EVCA21` | First part number = **Ethernet** cable, second = **24 V power** cable |
| A cable you will wire yourself | `O6D100 @ EVC810 + E11686 12 m + EVC812` | A wirable socket `EVC810` at the sensor, 12 m of bulk cable `E11686`, and a wirable plug `EVC812` at the master end |

### Which cable fits? Both ends matter

The first cable of a device (a sensor's cable, a hub's IO-Link cable, a master's Ethernet cable) runs between two ports, so it needs a **connector on both ends**. The ifm catalog names the types:

| Catalog type | Ends | Between two M12 devices? |
|---|---|---|
| **Patchcord / connection cable** (`EVC013` 2 m, `EVC014` 5 m, `EVC108` 10 m; Ethernet: `EVC905`, `E12283`) | M12 plug and M12 socket (or RJ45) | **Yes**: master port to sensor, hub port to sensor, Ethernet |
| **Y cable** (`EVC682`) | one plug, two sockets | Yes (`IF6123+IF6123 @ EVC682`) |
| **Cordset** (`EVC004`, `EVC354`, `EVCA21`) | M12 connector on one end, **flying leads** on the other | **No.** A cordset is for a device wired to a terminal block, a controller or a junction box |
| **Wirable connector + bulk cable** | you assemble it | Only with a connector on **both** ends: `EVC810 + E11686 12 m + EVC812` |

Quick Build warns when the first cable is a cordset ("EVC004 is a cordset: an M12 connector on one end and flying leads on the other, so it cannot connect SM6020 to a port") or a wirable connector with one end only. The 24 V cable is not checked this way: a cordset such as `EVCA21` is the right cable from a power supply with terminals (DN4012) to a master. If your sensor really has flying leads or a fixed cable, leave the cable off or ignore the warning.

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

### Finding the right cable part number

After typing `@`, just start typing. The list searches the whole ifm US connection-technology catalog (about 2,400 parts):

- a part number: `EVC35`
- words from the description: `ethernet`, `m12 5p`, `female cordset`
- a length: `5m` (shows cables that are exactly 5 m)

Each suggestion shows the description, the length, the connector, and the US list price.

### Wirable connectors

A **wirable connector** has no cable on it, so you build the cable yourself: a connector on each end and bulk cable between them.

- Type the connector, then `+`, then the **bulk cable** part number and the length in metres, then `+` and the connector for the other end: `O6D100 @ EVC810 + E11686 12 m + EVC812` (`EVC810` is the wirable M12 socket for the sensor, `EVC812` the wirable M12 plug for the master port).
- A single wirable connector with bulk cable has flying leads on the other end. That is only right for a device wired to a terminal block, so Quick Build warns when the first cable has a wirable connector on one end only.
- Bulk cable is sold on a reel. The quote adds up every length you used and tells you how many reels that is, for example "12 m needed = 1 reel(s)".
- The preview warns you if a wirable connector has no bulk cable, or a bulk cable has no length.

### Displays that cannot be powered without a power cable

The Performance displays with the 40-pole AMP connector (CR1074-CR1079, CR1102, CR1103, CR1150-CR1152, CR1202-CR1204, CR1213) cannot be powered without a power cable. When one of them is in the diagram, Quick Build puts the 0.6 m power cable **E70450** on its 24 V link and in the quote, and the preview says "added automatically". Auto-Wire does the same for an unlabeled 24 V cable to such a display.

- The display has one power socket, so use one power cable. Type it to replace the default: `CR1204 @ EVC904 | E70451` (5 m instead of 0.6 m), `| EC0705` (AMP cordset) or `| EC0706` (wirable AMP connector). Two of them, or any other part, gets a warning.
- `CR1204 @ E70450` is read as the 24 V cable.
- The cable is drawn with its ifm.com picture next to the display (needs an internet connection when you build), because the picture shows which connector goes on the display. The picture has no text, so the quote counts the part once, from the cable label. Auto-Wire moves the picture with its cable.
- The list comes from the accessory list of each display on ifm.com (`tools/library-rebuild/survey_hmi_power.py` reads it again). E70450 is the default chosen here; ifm.com does not list it for the CR1213.

---

## 3. Reading the preview

| What you see | What it means |
|---|---|
| Green **Exact** | The part number is in the catalog. The right picture is used |
| Yellow **Family** | The part is matched to its product family (for example `AL1422` to `AL14x2`) |
| Red **Not found** | The part is not in the catalog. It appears as an orange box with the text you typed. Check the spelling, or use *Request Missing Part* |
| "3 of 8 IO-Link ports used" | How full each master or hub is. Red means you added more devices than it has ports. The extras are shown as *unplaced* |
| Yellow warning boxes | Things to fix before you send the diagram, such as a wirable connector with no cable |

The tool never guesses a picture. A part it does not know is shown as an orange box, not a lookalike.

### What the preview knows about each port

Under every master, hub, Ethernet module, switch and power supply the preview shows a **Datasheet** line. It is read from that part's own ifm.com datasheet, one part at a time, and tells you what each port is for. For example an AL2605 is "IO-Link module · IO-Link in (M12 A, needs a Class A master port) · AUX 24 V (M12 L) · 8 ports, 2 signals each (16 DI, 16 DO, 8 AI (pin 2))".

What Quick Build and Auto-Wire do with it:

| Rule | What you get |
|---|---|
| **AUX power** | A hub or module with an AUX / second power socket (AL2605, AL2330, AL2537 ...) gets a 24 V cable from the power supply to that socket. Without it the module does not power its sensors or outputs. Type the cable after `\|`: `AL2605 @ EVC013 \| EVCA21` (first = IO-Link cable to the master, second = AUX cable) |
| **Ethernet modules** | AL4xxx are Ethernet modules with digital ports, not IO-Link masters. Their sensors get the blue standard cable, and an IO-Link hub is not placed on them. Some have output ports and input ports (AL4202: X1-X4 outputs, X5-X8 inputs): sensors go to the input ports, a `DO` to an output port |
| **Input and output modules** | A sensor on an output module (AL2330) or a `DO` on an input module (AL2240) is flagged |
| **Class B** | A hub that needs a Class B master port (AL2303, AL2323) goes on X1-X4 of an AL14xx. A Class A-only master (AL13xx) gets a warning |
| **Analog** | `AI` and `AO` are plain analog input and output (like `DI` and `DO`). Only a module with analog inputs or outputs takes them (AL2605: 8 AI, on pin 2) |
| **Coding** | A cable whose connectors are not the socket's coding (for example the A-coded `EVC108` as the 24 V cable of an L-coded AL1422) is flagged. A supply with A-coded outputs on an L-coded input is flagged too |

A part for which the datasheet gives no coding for a socket (a few AL13xx) is not checked for it; the preview shows "?" and never guesses.

---

## 4. Auto-Wire

Drew the diagram by hand, or dragged shapes from the library? Click **Auto-Wire**.

- It arranges the devices neatly and connects every port with the right cable color.
- It keeps any cable part-number labels you already typed.
- It understands what you drew by hand: a sensor cabled to an adapter stays behind it, a cable plugged into a specific master port keeps that port, and a part cabled to a sensor with no port of its own becomes an accessory. Diagrams made by Quick Build give the same wiring back. More in the [advanced rules](QUICK-BUILD-ADVANCED.md#6-auto-wire-details).
- **Sensors are never put on a hub automatically.** They go to IO-Link master ports. A hub only gets a sensor if you put it in the hub's brackets in Quick Build, or if you drew that cable to the hub yourself before clicking Auto-Wire.
- It needs at least one controller, IO-Link master, switch, or power supply on the canvas.

**Cable colors:**

| Color | Meaning |
|---|---|
| Green | Ethernet (M12) |
| Red | 24 V DC power |
| Black | IO-Link (M12) |
| Blue | Standard sensor: anything on a hub, and a sensor without IO-Link or a `DI` / `DO` on a master (M12) |

---

## 5. Generate the quote

Click **Generate Quote (.xlsx)** at the top. The Excel file has one line per part number:

| Column | What it holds |
|---|---|
| Part Number | The part number from the diagram, including cables |
| **Description** | What the part is, taken from ifm.com. Sensors show their key specs (for example "Electronic pressure sensor; -1...10 bar; ...") and cables show their **length** ("Female cordset, 10 m PUR-Cable; M12 Connector") |
| Qty | How many. Cables are counted from the labels. Bulk cable is converted to reels |
| List Price | Pre-filled from the ifm US catalog for almost every part. **Check it before you send the quote**: prices change, and a few parts (and family codes like `PNxxxx`) have no public price and stay blank |
| Discount % | From the Discount you entered |
| Cost, Total | Calculated automatically once a List Price is entered |
| ifm.com Link | Opens the product page |

Cables are also counted once for each cable label on the diagram. If the diagram shows `EVC108` on four cables, the quote shows quantity 4.

---

## 6. Things to know

- **Family codes.** Many sensors share one picture, so you may see codes like `PNxxxx` or `SMxxxx`. Your exact part number (for example `PN2094`) still prints on the diagram and goes into the quote.
- **Cable part numbers are only checked against the connection-technology catalog.** If you type something else after `@`, it still prints on the cable, and the preview shows it as *Not found*.
- **Cable fit is not checked.** The tool does not check that a cable's connector fits the sensor. Choose the cable the way you normally would.
- **Prices:** list prices come from the ifm US catalog as of the date printed under the quote table and can change. Check them before sending a quote.
- **Cable colour follows the sensor.** A sensor with no IO-Link on its ifm.com page (about 665 parts, for example SU7000, SF5300, TW7000 and most pressure, flow and temperature sensors with an analog output) and a plain `DI` or `DO` are wired with the blue standard cable wherever they go, on a hub or on a master port. IO-Link sensors on a master keep the black IO-Link cable; on a hub they are blue. Where a part goes is always your choice.
- **Cables without a part number.** The quote is still generated, but a yellow warning tells you how many cables have no part number (by type), so you can label them and generate again.
- **Missing a part?** Click **Request Missing Part** to send us the part number so it is added to the shared library.

## 7. If something looks wrong

| Problem | What to do |
|---|---|
| The suggestion list does not appear | Type at least two characters of a part number (cables: right after `@`). Click into the box again |
| A part shows **Not found** | Check the spelling. Type fewer characters and pick from the suggestions |
| A cable label is in the way | Drag the label on the diagram. It is a normal draw.io label |
| The diagram looks crowded after many edits | Click **Auto-Wire** to re-arrange it. Your cable labels are kept |
| The quote has no Description or price for a part | The part is a family code (for example `PNxxxx`) or is not in the catalog. Type the exact part number on the diagram, or fill it in by hand |
