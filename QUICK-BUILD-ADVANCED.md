# Quick Build and Auto-Wire: advanced rules

Everything here is optional. Start with the [cheat sheet](QUICK-BUILD-CHEATSHEET.md) and the [guide](QUICK-BUILD-GUIDE.md); come here when a system needs adapters, splitters, port classes or gateways.

## Contents

1. [Adapters and accessories](#1-adapters-and-accessories)
2. [Digital signals and port classes](#2-digital-signals-and-port-classes)
3. [Two sensors on one hub port](#3-two-sensors-on-one-hub-port)
4. [Splitters, Y cables and power splitters](#4-splitters-y-cables-and-power-splitters)
5. [IoT gateways and IoT-only masters](#5-iot-gateways-and-iot-only-masters)
6. [Auto-Wire details](#6-auto-wire-details)
7. [Notes on pictures and ports](#7-notes-on-pictures-and-ports)

## 1. Adapters and accessories

- **A sensor that needs an IO-Link adapter:** put the sensor in brackets after the adapter, for example `DP2200(PN2094)`. The adapter plugs into a master port (black IO-Link cable) and the sensor plugs into the other end of the adapter (blue cable). Both go into the quote. `4x DP2200(PN2094)` gives four adapters, each with its own sensor. Add cable part numbers the usual way: `DP2200(PN2094 @ EVC013) @ EVC108`.
- **Brackets and cables:** outside = what plugs into the master, inside = what hangs off it. The cable after a part (`@`) is the cable that part is connected with, going toward the master. So `DP2200(PN2094 @ EVC013) @ EVC108` means: the DP2200 connects to the master with EVC108, and the PN2094 connects to the DP2200 with EVC013.
- **The three signs that look alike.** Brackets hang a part off another (`PN2094(E10014)`: an accessory, or a sensor behind an adapter). `+` before `@` puts two sensors or signals on one port (`IF6123+IF6123 @ EVC682`). `+` after `@` joins parts into one cable (`EVC810 + E11686 12 m + EVC812`). Typing an accessory with `+` (`PN2094+E10014`) is refused with a hint to use brackets.
- **Cable ends.** A cable between two M12 devices needs a connector on both ends: a patchcord (`EVC013`), a Y cable (`EVC682`) or a wirable connector at each end of bulk cable. A cordset (`EVC004`, one end flying leads) or a single wirable connector is flagged. The 24 V cable (after `|`) is not checked: a cordset is right from a power supply with terminals.
- **Accessories.** If the part in the brackets is not electrically connected, it is an accessory (a bracket, cover, clamp ...): `PN2094(E10014) @ EVC108` draws the accessory just below the sensor, uses no port and no cable, and puts it in the quote. Give an accessory a cable only if it really has one: `PN2094(E10014 @ EVC013) @ EVC108`. It works the same for any sensor, hub or adapter. Which of the two it is depends on the library picture: a device with a second connector at the other end (the DP2200 family) takes a cabled sensor; any other sensor takes accessories.
  Accessory pictures: about 1,100 mounting accessories (clamps, brackets, mounting sets) and process-connection accessories (adapters, welding adapters, gaskets, thermowells) are drawn with their own ifm.com picture, with the description and list price in the quote. Quick Build fetches the picture from ifm.com when you build, so it needs an internet connection; without one the accessory is drawn as an orange box and the build says so. Type the part number in the brackets as above, or start typing it and pick it from the list.

## 2. Digital signals and port classes

- `DI` and `DO` are drawn as grey boxes. They have no part number, so they are not in the quote.
- **Digital signals share a port.** Every master port has two signal pins, so `DI+DI`, `DI+DO` or `DO+DO` puts two plain signals on one port. Class A ports (AL11, AL13, and X5 to X8 of the 8-port AL14 and AL15) take DI on pin 2 and either IO-Link or **one** DO on pin 4. Two DO on one port (`DO+DO`) need a Class B port: X1 to X4 of the 8-port AL14 and AL15 (a `DO+DO` with no port number is placed on the first free one), plus AL12 and AL16 (AL16 ports are set to A or B individually). Quick Build warns if a Class A port is given two DO, or if more than two signals share a port.

## 3. Two sensors on one hub port

IO modules with two input pins per port (AL2301, AL2321 and the other `8XMP/DX` and `8XDX/DX` modules, the `6x2` and `10x2` DI/DO modules, AL2401, AL2841) take two sensors on one port: `AL2301(8x IFS213+IFS213)`. The second sensor rides next to the first and gets its own cable from the same socket. Modules with one signal per port or pin (AL5121 and AL5141 with 16 pins, AL5020 and AL5021, the 4xTEMP modules, the M8 modules) take one sensor each, so `AL5121(16x IFS213)` fills the 16 pins; a pair typed on such a module is split onto separate pins and Quick Build says so. The signals-per-port values come from the *Inputs / outputs* data on ifm.com.

## 4. Splitters, Y cables and power splitters

- **Splitters (Y / T) and Y cables.** A splitter gives one port two sensors, A and B, and is drawn as its own device with a cable on each side. Put the splitter after `@`: `AL2301(IF6123+IF6123 @ EBC113)` hangs the two sensors on its sockets. To label the cables yourself, type the splitter as a device with its sensors in brackets: `AL1422(EBC113(IF6123 @ EVC013, IF6123 @ EVC014) @ EVC108)` (EVC108 is the cable from the port to the splitter). A **Y cable** is a cable, not a device: `AL2301(IF6123+IF6123 @ EVC682)` draws two cables from the port and labels them `(leg A)` and `(leg B)`; the quote counts the part once. The same works for plain signals: `AL1422(DO+DO @ EVC682)` is two separate outputs, one per leg (and `DO+DO @ EBC113` the same on a splitter). Two outputs need a port with two output pins, which is a Class B port (X1-X4 of an AL14xx); on a Class A port (X5-X8) Quick Build warns, because pin 2 is an input only there. A `DO+DO` with no cable named stays one grey box. The 22 A-coded signal splitters and the Y cables (121 parts) are recognised from the ifm catalog. Quick Build warns if a splitter is put on a port that carries one signal (AL5121 pins, temperature modules) or if more than two sensors share one. An IO-Link sensor may use a splitter too (it runs as a plain switching signal). The two PNI T splitters (E11566, E11696) fan one pressure sensor out to two ports; they are only counted in the quote.
- **Power splitters (L-coded Y and H: E12787, E12788, E12789).** Type them in the power supply box next to the supply, `DN4012, E12788`. The supply feeds the splitter and the splitter feeds the first devices the supply would have powered directly (two outputs for the Y, three for the H).
- **Fit is not checked.** The tool does not check that the connectors match (M12 or M8, 3, 4 or 5 pins, A or L coding). Choose them the way you normally would. Pin assignment follows the ifm wiring of the A-coded splitter (plug pin 4 to socket A, pin 2 to socket B); check the data sheet for other variants.
- **Y-cable labels.** The two legs are labeled `(leg A)` and `(leg B)` on the cables and may sit on top of a sensor name; drag a label if it is in the way. The quote prints the part number once per Y cable.
- **Examples.** The *Splitters and Y cables* and *Splitters with every cable* buttons in *How to type it* show these styles working together: three splitter styles (`EBC113`, white food-grade `EBF007`, `EBT006` typed as a device with its own cable), a Y cable (`EVC682`), and an L-coded power splitter (`E12788`); and an `AL2301` with eight `EBC113` splitters with every cable named: `AL2301(8x EBC113(IF6123 @ EVC013, IF6123 @ EVC012) @ EVC013)` (the port cable, and one cable to each sensor, each counted once in the quote).

## 5. IoT gateways and IoT-only masters

- **IoT gateways (AE21xx, AE24xx)** are placed to the right of the IO-Link masters and wired to the **IoT port** of the nearest master (AL13xx has one, AL159x has two). If the master has no IoT port, the gateway goes to the master's right-hand top Ethernet port instead. AE31xx and AE34xx are treated as controllers.
- **IoT-only masters (AL1352, AL1353)** have no fieldbus port. Their two top Ethernet ports are IoT ports, so several can be daisy-chained, and the chain connects to an IoT gateway. The tool shows a warning if there is no gateway.

## 6. Auto-Wire details

- **It understands what you drew by hand.** A sensor you cabled to an IO-Link adapter (the DP2200 family) stays behind that adapter. A part cabled to a sensor with no port of its own (a bracket, cover ...) becomes an accessory of that sensor. A cable you plugged into a specific master port keeps that port. Diagrams made by Quick Build carry the same information, so running Auto-Wire on them gives the same wiring back.
- **Digital inputs and outputs:** a box labeled `DI`, `DO` or `DI+DO` (two signals on one port) is wired to a master port like any sensor, with the same Class A/B rules and warnings as Quick Build.
- **Splitters and power splitters:** a splitter with sensors cabled to its sockets keeps them on that splitter, and a power splitter (E12787, E12788, E12789) on the canvas is wired between the supply and the devices it feeds. Two sensors typed as a pair on one hub port stay a pair.
- **Sensors are never put on a hub automatically.** They go to IO-Link master ports. A hub only gets a sensor if you put it in the hub's brackets in Quick Build, or if you drew that cable to the hub yourself before clicking Auto-Wire.
- It needs at least one controller, IO-Link master, switch, or power supply on the canvas.

## 7. Notes on pictures and ports

- **Hub and IO module ports** are taken from the ifm product data: sockets that do not take a sensor (the IO-Link input to the master, auxiliary power sockets, AirBox air outlets) are not counted as ports, and the picture sizes follow the real housing lengths.
- **AL5020 and AL5021** have loose wires, not sockets. Their 16 channels are drawn as pins on the module body, as the best available picture.
- **Display pictures** follow ifm.com: parts that share one picture there (for example CR1202, CR1203 and CR1213) share one library entry here.
