# Quick Build and Auto-Wire: a guide for sales engineers

Open the tool: **[quote-editor.html](https://mandeepahuja.github.io/ifm-drawio-libraries/quote-editor.html)**

Quick Build turns a list of ifm part numbers into a finished, wired architecture diagram in a few seconds. Auto-Wire arranges and wires a diagram you drew by hand. Both feed the **Generate Quote (.xlsx)** button.

---

## 1. Build a diagram in four steps

1. Click **Quick Build**.
2. Type part numbers in the boxes. Suggestions appear as you type; press **Enter** or **Tab** to accept one. Everything is capitalised for you.
3. Read the **Preview** at the bottom of the window (see section 4).
4. Click **Build Diagram**.

Not sure what to type? Open **How to type it** inside the window and click **Basic system**, **With cable part numbers**, **Two masters, all features**, **Splitters and Y cables** or **Splitters with every cable** to see a working example. **Splitters and Y cables** shows three splitter styles (`EBC113`, white food-grade `EBF007`, `EBT006` typed as a device with its own cable), a Y cable (`EVC682`), and an L-coded power splitter (`E12788`) feeding a switch and a master. **Splitters with every cable** fills an `AL2301` with eight `EBC113` splitters and names all three cables of each one (`AL2301(8x EBC113(IF6123 @ EVC001, IF6123 @ EBC001) @ EVC001)`): the port cable, and one cable to each sensor. The quote counts every cable once. Cable labels slide along the cable when the middle would sit on another label or device.

### The boxes

| Box | What goes in it | Example |
|---|---|---|
| PLC / Controller / Switch | The controller or Ethernet switch | `CONTROLLOGIX`, `CR1203`, `AL3050` |
| 24V DC Power Supply | The power supply | `DN4012` |
| IO-Link Master(s) | One or more masters | `AL1422`, `2x AL1422` |
| Sensors / Hubs / Devices | Everything else | `PN2094, SM6020, 2x VVB306` |
| Customer, Discount % | Optional. They print on the diagram and carry into the quote | `Acme Foods`, `10` |

### Typing tips

- **Several of one part:** `4x PN2094`.
- **A hub with its own sensors:** `AL2301(4x IF6123)`. A hub is itself one IO-Link device that plugs into a master port. Only standard (non IO-Link) sensors can plug into a hub. If you put an IO-Link sensor on a hub, the tool moves it to a master and tells you.
- **A sensor that needs an IO-Link adapter:** put the sensor in brackets after the adapter, for example `DP2200(PN2094)`. The adapter plugs into a master port (black IO-Link cable) and the sensor plugs into the other end of the adapter (blue cable). Both go into the quote. `4x DP2200(PN2094)` gives four adapters, each with its own sensor. Add cable part numbers the usual way: `DP2200(PN2094 @ EVC001) @ EVC354`.
- **A rule for brackets: outside = what plugs into the master, inside = what hangs off it.** The cable after a part (`@`) is the cable that part is connected with, going toward the master. So `DP2200(PN2094 @ EVC001) @ EVC354` means: the DP2200 connects to the master with EVC354, and the PN2094 connects to the DP2200 with EVC001. If the part in the brackets is not electrically connected, it is an accessory (a bracket, cover, clamp ...): `PN2094(E21043) @ EVC354` draws the accessory just below the sensor, uses no port and no cable, and puts it in the quote. Give an accessory a cable only if it really has one: `PN2094(E21043 @ EVC001) @ EVC354`. It works the same for any sensor, hub or adapter. Which of the two it is depends on the library picture: a device with a second connector at the other end (the DP2200 family) takes a cabled sensor; any other sensor takes accessories.
- **Which sensors go on which master, and on which port:** see *Several masters and ports* below.
- **Add to an existing diagram:** tick *Append as a new skid / zone*. Your current diagram stays and the new zone is added beside it.
- **Share your setup:** **Copy Share Link** gives a link that rebuilds the same diagram for a colleague.

### Several masters and ports

By default the sensors are spread over the masters automatically. To choose, put the sensors in brackets after each master. **The position in the brackets is the port number** (X1, X2, X3 ...). A four-port master has X1 to X4, an eight-port master X1 to X8.

| You type | What you get |
|---|---|
| `AL1422(PN2094, SM6020, -, O6D100, DI, DO)` | PN2094 on X1, SM6020 on X2, X3 left free (`-`), O6D100 on X4, a plain digital input on X5, a plain digital output on X6 |
| `AL1422(PN2094, X5: SM6020)` | `X5:` jumps to port 5 |
| `AL1422(PN2094, SM6020), AL1422(O6D100, TW7000)` | Two masters, each with its own sensors |
| `AL1422(PN2094) @ E12283 \| EVC354, AL1422(TW7000) @ E12283 \| EVC354` | The same, with the Ethernet and 24 V cable part numbers of each master |
| `AL1422(DP2200(PN2094), AL2301(4x IF6123), 2x SM6020)` | Adapters, hubs and quantities all work inside the brackets |
| `AL5121(16x IFS213)` | An AL5121 hub with 16 inductive sensors, one per pin |
| `AL2301(8x IFS213+IFS213)` | Two sensors on every port of an AL2301 (`+` = same port) |
| `AL2301(IF6123+IF6123 @ EBC113)` | The two sensors hang on the sockets A and B of a splitter, which is drawn |
| `AL2301(IF6123+IF6123 @ EVC682)` | A Y cable: two cables from one port, counted once in the quote |

Good to know:

- **Type everything in the *IO-Link Master(s)* box.** That is the simplest way. You can type the cables before or after the brackets: `AL1422 @ E12283 | EVC354 (PN2094)` and `AL1422(PN2094) @ E12283 | EVC354` mean the same thing.
- If you type a plain master (for example `AL1422 @ E12283 | EVC354`) in the master box and the masters with port lists in the *Sensors* box, the port lists are moved onto the plain master(s) in order. You do not get extra masters.
- Anything left in the *Sensors* box is placed automatically on a free port.
- `DI` and `DO` are drawn as grey boxes. They have no part number, so they are not in the quote.
- **Digital signals share a port.** Every master port has two signal pins, so `DI+DI`, `DI+DO` or `DO+DO` puts two plain signals on one port. Class A ports (AL11, AL13, and X5 to X8 of the 8-port AL14 and AL15) take DI on pin 2 and either IO-Link or **one** DO on pin 4. Two DO on one port (`DO+DO`) need a Class B port: X1 to X4 of the 8-port AL14 and AL15 (a `DO+DO` with no port number is placed on the first free one), plus AL12 and AL16 (AL16 ports are set to A or B individually). Quick Build warns if a Class A port is given two DO, or if more than two signals share a port.
- **Two sensors on one hub port.** IO modules with two input pins per port (AL2301, AL2321 and the other `8XMP/DX` and `8XDX/DX` modules, the `6x2` and `10x2` DI/DO modules, AL2401, AL2841) take two sensors on one port: `AL2301(8x IFS213+IFS213)`. The second sensor rides next to the first and gets its own cable from the same socket. Modules with one signal per port or pin (AL5121 and AL5141 with 16 pins, AL5020 and AL5021, the 4xTEMP modules, the M8 modules) take one sensor each, so `AL5121(16x IFS213)` fills the 16 pins; a pair typed on such a module is split onto separate pins and Quick Build says so. The signals-per-port values come from the *Inputs / outputs* data on ifm.com.
- **Splitters (Y / T) and Y cables.** A splitter gives one port two sensors, A and B, and is drawn as its own device with a cable on each side. Put the splitter after `@`: `AL2301(IF6123+IF6123 @ EBC113)` hangs the two sensors on its sockets. To label the cables yourself, type the splitter as a device with its sensors in brackets: `AL1422(EBC113(IF6123 @ EVC001, IF6123 @ EVC002) @ EVC003)` (EVC003 is the cable from the port to the splitter). A **Y cable** is a cable, not a device: `AL2301(IF6123+IF6123 @ EVC682)` draws two cables from the port and labels them `(leg A)` and `(leg B)`; the quote counts the part once. The 22 A-coded signal splitters and the Y cables (121 parts) are recognised from the ifm catalog. Quick Build warns if a splitter is put on a port that carries one signal (AL5121 pins, temperature modules), if an IO-Link sensor is put on a splitter, or if more than two sensors share one. The two PNI T splitters (E11566, E11696) fan one pressure sensor out to two ports; they are only counted in the quote.
- **Power splitters (L-coded Y and H: E12787, E12788, E12789).** Type them in the power supply box next to the supply, `DN4012, E12788`. The supply feeds the splitter and the splitter feeds the first devices the supply would have powered directly (two outputs for the Y, three for the H).
- A port number that does not exist, or is used twice, gives a warning and that device goes on a free port instead.
- `2x AL1422(...)` puts the brackets on the first master only. List masters separately when they differ.

---

## 2. Putting cable part numbers on the diagram

Add `@` and the cable's part number after any device. The cable is labeled on the diagram and counted in the quote.

| You want | Type | What you get |
|---|---|---|
| A cable to one sensor | `PN2094 @ EVC354` | The cable from the master to that sensor is labeled `EVC354` |
| The same cable on 4 sensors | `4x PN2094 @ EVC354` | Four cables labeled `EVC354` |
| A master's two cables | `AL1422 @ E12283 \| EVC354` | First part number = **Ethernet** cable, second = **24 V power** cable |
| A cable you will wire yourself | `O6D100 @ EVC810 + E11686 12 m` | Wirable connector `EVC810` plus 12 m of bulk cable `E11686` |

### Finding the right cable part number

After typing `@`, just start typing. The list searches the whole ifm US connection-technology catalog (about 2,400 parts):

- a part number: `EVC35`
- words from the description: `ethernet`, `m12 5p`, `female cordset`
- a length: `5m` (shows cables that are exactly 5 m)

Each suggestion shows the description, the length, the connector, and the US list price.

### Wirable connectors

A **wirable connector** has no cable on it, so you need to add cable.

- Type the connector, then `+`, then the **bulk cable** part number and the length in metres.
- Bulk cable is sold on a reel. The quote adds up every length you used and tells you how many reels that is, for example "12 m needed = 1 reel(s)".
- The preview warns you if a wirable connector has no bulk cable, or a bulk cable has no length.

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

---

## 4. Auto-Wire

Drew the diagram by hand, or dragged shapes from the library? Click **Auto-Wire**.

- It arranges the devices neatly and connects every port with the right cable color.
- It keeps any cable part-number labels you already typed.
- **It understands what you drew by hand.** A sensor you cabled to an IO-Link adapter (the DP2200 family) stays behind that adapter. A part cabled to a sensor with no port of its own (a bracket, cover ...) becomes an accessory of that sensor. A cable you plugged into a specific master port keeps that port. Diagrams made by Quick Build carry the same information, so running Auto-Wire on them gives the same wiring back.
- **Digital inputs and outputs:** a box labeled `DI`, `DO` or `DI+DO` (two signals on one port) is wired to a master port like any sensor, with the same Class A/B rules and warnings as Quick Build.
- **Splitters and power splitters:** a splitter with sensors cabled to its sockets keeps them on that splitter, and a power splitter (E12787, E12788, E12789) on the canvas is wired between the supply and the devices it feeds. Two sensors typed as a pair on one hub port stay a pair.
- **Sensors are never put on a hub automatically.** They go to IO-Link master ports. A hub only gets a sensor if you put it in the hub's brackets in Quick Build, or if you drew that cable to the hub yourself before clicking Auto-Wire.
- It needs at least one controller, IO-Link master, switch, or power supply on the canvas.

**Cable colors:**

| Color | Meaning |
|---|---|
| Green | Ethernet (M12) |
| Red | 24 V DC power |
| Black | IO-Link (M12) |
| Blue | Standard sensor on a hub (M12) |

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

Cables are also counted once for each cable label on the diagram. If the diagram shows `EVC354` on four cables, the quote shows quantity 4.

---

## 6. Things to know

- **Family codes.** Many sensors share one picture, so you may see codes like `PNxxxx` or `SMxxxx`. Your exact part number (for example `PN2094`) still prints on the diagram and goes into the quote.
- **Cable part numbers are only checked against the connection-technology catalog.** If you type something else after `@`, it still prints on the cable, and the preview shows it as *Not found*.
- **Cable fit is not checked.** The tool does not check that a cable's connector fits the sensor. Choose the cable the way you normally would.
- **Prices:** list prices come from the ifm US catalog as of the date printed under the quote table and can change. Check them before sending a quote.
- **IO-Link sensors cannot be placed on a hub.** The tool moves them to a master port and shows a warning.
- **Cables without a part number.** The quote is still generated, but a yellow warning tells you how many cables have no part number (by type), so you can label them and generate again.
- **IoT gateways (AE21xx, AE24xx)** are placed to the right of the IO-Link masters and wired to the **IoT port** of the nearest master (AL13xx has one, AL159x has two). If the master has no IoT port, the gateway goes to the master's right-hand top Ethernet port instead. AE31xx and AE34xx are treated as controllers.
- **IoT-only masters (AL1352, AL1353)** have no fieldbus port. Their two top Ethernet ports are IoT ports, so several can be daisy-chained, and the chain connects to an IoT gateway. The tool shows a warning if there is no gateway.
- **Splitters and Y cables: fit is not checked.** The tool does not check that the connectors match (M12 or M8, 3, 4 or 5 pins, A or L coding). Choose them the way you normally would. Pin assignment follows the ifm wiring of the A-coded splitter (plug pin 4 to socket A, pin 2 to socket B); check the data sheet for other variants.
- **Y-cable labels.** The two legs are labeled `(leg A)` and `(leg B)` on the cables and may sit on top of a sensor name; drag a label if it is in the way. The quote prints the part number once per Y cable.
- **Hub and IO module ports** are taken from the ifm product data: sockets that do not take a sensor (the IO-Link input to the master, auxiliary power sockets, AirBox air outlets) are not counted as ports, and the picture sizes follow the real housing lengths.
- **AL5020 and AL5021** have loose wires, not sockets. Their 16 channels are drawn as pins on the module body, as the best available picture.
- **Missing a part?** Click **Request Missing Part** to send us the part number so it is added to the shared library.

## 7. If something looks wrong

| Problem | What to do |
|---|---|
| The suggestion list does not appear | Type at least two characters of a part number (cables: right after `@`). Click into the box again |
| A part shows **Not found** | Check the spelling. Type fewer characters and pick from the suggestions |
| A cable label is in the way | Drag the label on the diagram. It is a normal draw.io label |
| The diagram looks crowded after many edits | Click **Auto-Wire** to re-arrange it. Your cable labels are kept |
| The quote has no Description or price for a part | The part is a family code (for example `PNxxxx`) or is not in the catalog. Type the exact part number on the diagram, or fill it in by hand |
