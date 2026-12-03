# ifm Price Lookup extension

A tiny Chrome/Edge browser extension that lets the
[ifm draw.io Quote Generator](https://mandeepahuja.github.io/ifm-drawio-libraries/quote-editor.html)
read **live** US list prices and descriptions straight from ifm.com, at the
moment you click **Generate Quote (.xlsx)**. There is no server, no cache
file, and nothing for anyone to keep up to date &mdash; it reads ifm.com the
instant you need it, every time.

## Why an extension (and not just a webpage doing this)

A plain webpage cannot read ifm.com directly: ifm.com's servers don't send
the CORS headers that would let a cross-origin page's JavaScript read the
response, and ifm.com's bot-protection also blocks plain script/`curl`-style
requests outright. A browser extension that explicitly declares
`host_permissions` for `ifm.com` is exempt from both: its background
requests travel over the same browser/TLS stack as a normal tab (so they're
not bot-blocked) and are not subject to the page CORS policy (so the
response is readable). This is a standard, intentional part of the Chrome
extension platform &mdash; not a workaround.

## Install (one time, per laptop)

1. Download/clone this repo (or just this `price-lookup-extension` folder).
2. In Chrome or Edge, go to `chrome://extensions` (or `edge://extensions`).
3. Turn on **Developer mode** (top-right toggle).
4. Click **Load unpacked** and select this `price-lookup-extension` folder.
5. Open the
   [quote generator](https://mandeepahuja.github.io/ifm-drawio-libraries/quote-editor.html) &mdash;
   the status line should switch to **"Live pricing: ON"**.

That's it. No sign-in, no account, no configuration. The extension only
talks to `ifm.com` (to look up parts) and to the quote-editor page (to
receive part numbers and send back prices) &mdash; nothing else, and it sends
no data anywhere outside your own browser.

## What it does when a quote is generated

For every distinct part number found in your diagram, the extension fetches
`https://www.ifm.com/us/en/product/<PART>` and reads the official
`schema.org/Product` data ifm.com embeds in the page: the catalog
description (`alternateName`) and the list price (`offers.price`, USD). Some
parts (quote-only/restricted items) have no public price; those come back
as recognized but unpriced, and the quote shows "contact ifm Sales" instead
of a blank "not found" line.

If the extension isn't installed, the quote generator still works exactly
as before using a manually loaded price list (**Load Price List** button) &mdash;
the extension only adds automatic, always-current pricing on top of that.

## Files

- `manifest.json` &mdash; MV3 manifest. The `key` field pins a stable extension
  ID (`iefimlliiidnmkijhecmekgdkcgbaaee`, see `extension-id.txt`) so the
  quote-editor page can message this extension by a fixed ID regardless of
  which laptop it's loaded on.
- `background.js` &mdash; the service worker that fetches ifm.com and parses the
  JSON-LD product data.
