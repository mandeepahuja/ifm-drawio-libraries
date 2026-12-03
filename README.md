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

### Option C — Quote Generator (all libraries auto-loaded, zero setup)
Open **[quote-editor.html](https://mandeepahuja.github.io/ifm-drawio-libraries/quote-editor.html)** — a
standalone draw.io editor with all 12 ifm libraries pre-loaded automatically
(no copy/paste config step at all) plus a **Generate Quote (.xlsx)** button
that can pull **live ifm.com list prices** while you build the diagram (see
[price-lookup-extension](price-lookup-extension/README.md) — a one-time,
60-second browser extension install).
See [Generating a Quote from a Diagram](#generating-a-quote-from-a-diagram) below.

## Updates
New sensors and devices added to existing `.xml` libraries sync automatically — no need to repeat setup.

## Generating a Quote from a Diagram

[quote-editor.html](https://mandeepahuja.github.io/ifm-drawio-libraries/quote-editor.html)
reads the part numbers you type directly onto the diagram and produces a
downloadable Excel quote (`.xlsx`) with quantities and **live ifm.com list
prices** — no backend server of ours, nothing is uploaded anywhere.

### 1. Label your diagram
Since the same shape (e.g. a generic IO-Link master or sensor icon) can
represent many different part numbers, **you tell the tool which part number
each device is** by typing it as a label, either directly on the shape or in
a small text box next to it. Two ways to indicate quantity are supported:

| What you type | Result |
| --- | --- |
| `AL1602` | 1 unit of `AL1602` |
| `AL1602 x2` or `AL1602 (qty. 2)` | 2 units of `AL1602`, in a single label |
| `AL1602` **and**, placed nearby, a separate label `qty. 2` or `x2` | 2 units of `AL1602` — the quantity label is matched to the closest part-number label on the canvas |

If no quantity is given, the tool assumes **quantity 1**. The same part
number used multiple times anywhere in the diagram is automatically summed
into one line item.

### 2. (One time, recommended) Install the live pricing extension
Install the **[ifm Price Lookup](price-lookup-extension/README.md)** browser
extension (Chrome/Edge, "Load unpacked", ~60 seconds, no account needed).
Once installed, the status bar in the quote editor shows **"Live pricing: ON"**
and every quote pulls that part's current US list price and description
straight from `ifm.com` at the moment you click **Generate Quote** — nothing
to download, upload, or keep up to date.

If you skip this step (or a part has no public ifm.com price — some
quote-only items don't), you can still **Load Price List (.csv/.xlsx)** with
an internal list (at least `Part Number` and `List Price` columns; click
**Download Price Template** for a starter file) as a manual fallback. The
file is parsed entirely in your browser and cached locally (`localStorage`);
it is never uploaded anywhere.

### 3. Generate the quote
Click **Generate Quote (.xlsx)**. A workbook downloads with:
- **Quote** sheet: part number, description, quantity, unit price, extended
  price, a note (e.g. "Contact ifm Sales for pricing" for quote-only items),
  a link to the product page, and a grand total.
- **Not in Price List** sheet (only if applicable): every labeled part that
  wasn't found live on ifm.com *or* in your loaded price list, so nothing is
  silently missed.

### Notes
- **Live pricing requires the browser extension** (see step 2) — `ifm.com/us`
  blocks both automated requests and in-browser cross-origin fetches from a
  plain webpage, so a privileged extension context is what makes live lookup
  possible. Without it, pricing falls back to a manually loaded price list.
- Use **Open .drawio** to load an existing diagram file (e.g. from the
  SharePoint `Draw.io` folder), and the editor's own **Save** button to
  download your work as a `.drawio` file.

