// ifm Price Lookup - background service worker
//
// Runs with host_permissions for https://www.ifm.com/*, so fetches made
// here are a privileged extension-origin request: Chrome exempts them from
// CORS entirely (no Access-Control-Allow-Origin needed from ifm.com), and
// they go out over the same browser/TLS stack a normal tab uses, so they
// are not blocked by ifm.com's bot-detection the way a plain curl/script
// request is. This is what lets the quote-editor page get a LIVE price at
// the moment the user clicks "Generate Quote", with no server of ours in
// the loop and nothing for us to keep in sync.
//
// ifm.com product pages embed a schema.org Product block:
//   <script type="application/ld+json">{ "@type":"Product", "sku":"...",
//     "alternateName":"...", "offers": { "price":"...", "priceCurrency":"USD" } }</script>
// alternateName is used as the one-line description (it is ifm's own
// catalog-style name, e.g. "Laser distance sensor, O6DLFCKG/IO-LINK/AS/4P").
// Some parts (e.g. quote-only / restricted items) have no "offers" block at
// all - those come back with found:true but price:null, which the page
// renders as "contact ifm Sales" rather than treating as unrecognized.

var JSONLD_RE = /<script type="application\/ld\+json">([\s\S]*?)<\/script>/g;
var CONCURRENCY = 4; // be polite to ifm.com when a diagram has many distinct parts

async function fetchProductData(part) {
  var url = "https://www.ifm.com/us/en/product/" + encodeURIComponent(part);
  var resp;
  try {
    resp = await fetch(url, { credentials: "omit" });
  } catch (e) {
    return { part: part, found: false, error: "network error: " + e.message };
  }
  if (resp.status === 404) {
    return { part: part, found: false, error: "no such product on ifm.com (US)" };
  }
  if (!resp.ok) {
    return { part: part, found: false, error: "HTTP " + resp.status };
  }
  var html = await resp.text();
  var match;
  JSONLD_RE.lastIndex = 0;
  while ((match = JSONLD_RE.exec(html)) !== null) {
    var data;
    try {
      data = JSON.parse(match[1]);
    } catch (e) {
      continue; // not valid JSON (or not the block we want) - keep scanning
    }
    if (data && data["@type"] === "Product") {
      var offers = data.offers || {};
      var priceNum = offers.price != null && offers.price !== "" ? parseFloat(offers.price) : null;
      return {
        part: part,
        found: true,
        sku: data.sku || part,
        description: data.alternateName || data.name || "",
        price: isNaN(priceNum) ? null : priceNum,
        currency: offers.priceCurrency || "USD",
        url: offers.url || url
      };
    }
  }
  return { part: part, found: false, error: "no product data found on page (part may not exist, or page layout changed)" };
}

async function lookupAll(partNumbers) {
  var parts = Array.from(new Set(partNumbers.map(function (p) { return String(p).trim().toUpperCase(); }).filter(Boolean)));
  var results = {};
  var i = 0;
  async function worker() {
    while (i < parts.length) {
      var idx = i++;
      var part = parts[idx];
      results[part] = await fetchProductData(part);
    }
  }
  var workers = [];
  for (var w = 0; w < Math.min(CONCURRENCY, parts.length); w++) workers.push(worker());
  await Promise.all(workers);
  return results;
}

chrome.runtime.onMessageExternal.addListener(function (message, sender, sendResponse) {
  if (!message || message.type !== "ifm-price-lookup" || !Array.isArray(message.partNumbers)) {
    sendResponse({ error: "bad request" });
    return false;
  }
  lookupAll(message.partNumbers).then(function (results) {
    sendResponse({ results: results });
  }).catch(function (e) {
    sendResponse({ error: e.message });
  });
  return true; // keep the message channel open for the async sendResponse above
});

// Lets the page do a cheap "is the extension installed/alive?" ping
// without triggering any ifm.com fetches.
chrome.runtime.onMessageExternal.addListener(function (message, sender, sendResponse) {
  if (message && message.type === "ifm-price-lookup-ping") {
    sendResponse({ alive: true, version: chrome.runtime.getManifest().version });
    return false;
  }
});
