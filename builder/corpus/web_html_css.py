"""30 Distinct Master-Class HTML5 & CSS3 Production Engineering Examples (15 HTML5 + 15 CSS3)."""

from __future__ import annotations

from builder.schema import CodingExample

# (id, domain, task_type, subtopics, eval_split, prompt, thinking, answer)
_SPECS: list[tuple[str, str, str, list[str], bool, str, str, str]] = [
    # ==================== 15 HTML5 EXAMPLES ====================
    (
        "html-exp-001",
        "HTML",
        "feature_engineering",
        ["HTML5", "ARIA-tabs", "roving-tabindex", "accessibility"],
        False,
        "Write the complete, WAI-ARIA compliant semantic HTML5 markup for a 3-panel Tabbed Interface (`tablist`, `tab`, `tabpanel`) using roving `tabindex` (`0` on active, `-1` on inactive) so keyboard users navigate tabs with Arrow keys and enter the active panel with `Tab`.",
        r"""1. WAI-ARIA Tabs Pattern Invariants:
- Container uses `role="tablist"` with `aria-label` or `aria-labelledby`.
- Each tab MUST be a real `<button type="button" role="tab">` (never a `<div>`!), with `aria-selected="true|false"`, `aria-controls="<panel-id>"`, and roving `tabindex="0"` ONLY on the active tab (`tabindex="-1"` on inactive tabs!).
- Each panel uses `role="tabpanel"`, `aria-labelledby="<tab-id>"`, `tabindex="0"` (so keyboard users can focus panel text if it contains no focusable controls), and `hidden` on inactive panels!""",
        r"""```html
<section class="tabs" aria-label="Account settings">
  <div role="tablist" aria-label="Settings sections">
    <button type="button" role="tab" id="tab-profile" aria-selected="true" aria-controls="panel-profile" tabindex="0">
      Profile
    </button>
    <button type="button" role="tab" id="tab-security" aria-selected="false" aria-controls="panel-security" tabindex="-1">
      Security
    </button>
    <button type="button" role="tab" id="tab-billing" aria-selected="false" aria-controls="panel-billing" tabindex="-1">
      Billing
    </button>
  </div>

  <div role="tabpanel" id="panel-profile" aria-labelledby="tab-profile" tabindex="0">
    <h2>Profile Details</h2>
    <p>Update your display name and timezone.</p>
  </div>
  <div role="tabpanel" id="panel-security" aria-labelledby="tab-security" tabindex="0" hidden>
    <h2>Security</h2>
    <p>Manage passkeys, 2FA, and active sessions.</p>
  </div>
  <div role="tabpanel" id="panel-billing" aria-labelledby="tab-billing" tabindex="0" hidden>
    <h2>Billing</h2>
    <p>Download invoices and update payment methods.</p>
  </div>
</section>
```

Pair this markup with Left/Right/Home/End keyboard handling that swaps `aria-selected`, `tabindex`, and the `hidden` attribute in lockstep.""",
    ),
    (
        "html-exp-002",
        "HTML",
        "feature_engineering",
        ["HTML5", "breadcrumbs", "SEO", "aria-current"],
        False,
        "Write accessible HTML5 Breadcrumb navigation markup with `aria-current=\"page\"` and matching `BreadcrumbList` JSON-LD structured data, avoiding duplicate separator announcements for screen readers.",
        r"""1. Breadcrumb Accessibility & SEO Rules:
- Wrap in `<nav aria-label="Breadcrumb">` containing an `<ol>` (ordered hierarchy matters!).
- Mark the final current page with `aria-current="page"` (and omit `href` or keep as link with `aria-current="page"`).
- Visual `/` separators should be CSS `::before` with `content: "/" / ""` (CSS alt-text syntax) or `aria-hidden="true"` so screen readers do NOT read "slash" aloud between every crumb!""",
        r"""```html
<nav aria-label="Breadcrumb">
  <ol class="breadcrumbs">
    <li><a href="/">Home</a></li>
    <li><a href="/docs">Docs</a></li>
    <li><a href="/docs/unity-6" aria-current="page">Unity 6000 Guide</a></li>
  </ol>
</nav>
```

```css
.breadcrumbs { display: flex; flex-wrap: wrap; list-style: none; padding: 0; gap: 0.4rem; }
.breadcrumbs li + li::before { content: "/" / ""; margin-inline-end: 0.4rem; opacity: 0.6; }
```

Using `content: "/" / ""` provides empty alt text so screen readers announce a clean 3-item list without reading separator characters.""",
    ),
    (
        "html-exp-003",
        "HTML",
        "feature_engineering",
        ["HTML5", "video", "captions", "track", "CLS"],
        False,
        "Write a production-ready responsive HTML5 `<video>` element with AV1/MP4 codec fallbacks, explicit `width`/`height` (zero CLS), `poster`, `preload=\"metadata\"`, and WebVTT `<track>` captions + transcripts fallback.",
        r"""1. HTML5 Video Performance & Accessibility Rules:
- Always set `width` and `height` + `poster` so the browser reserves the exact aspect ratio immediately (zero CLS!).
- Use `preload="metadata"` (never `preload="auto"` on landing pages unless hero background!) to avoid wasting megabytes of mobile data before the user clicks Play!
- Order `<source>` from best compression (AV1/WebM) to universal fallback (H.264 MP4) with explicit `codecs` MIME strings, and include `<track kind="captions" srclang="en" label="English" default>`!""",
        r"""```html
<figure class="video-player">
  <video
    controls
    playsinline
    preload="metadata"
    width="1280"
    height="720"
    poster="/media/demo-poster.webp"
  >
    <source src="/media/demo-av1.mp4" type='video/mp4; codecs="av01.0.08M.08, mp4a.40.2"' />
    <source src="/media/demo-h264.mp4" type='video/mp4; codecs="avc1.42E01E, mp4a.40.2"' />
    <track kind="captions" src="/media/demo-en.vtt" srclang="en" label="English" default />
    <p>
      Your browser does not support HTML5 video.
      <a href="/media/demo-h264.mp4" download>Download the MP4 (14 MB)</a>.
    </p>
  </video>
  <figcaption>Product walkthrough (<a href="/media/demo-transcript">Read full transcript</a>)</figcaption>
</figure>
```""",
    ),
    (
        "html-exp-004",
        "HTML",
        "feature_engineering",
        ["HTML5", "inert", "modal", "accessibility"],
        False,
        "Explain how the native HTML `inert` attribute prevents background keyboard focus, clicks, and screen-reader traversal when a non-`<dialog>` drawer opens, with a complete markup & JS toggle pattern.",
        r"""1. Why `inert` Replaces Brittle Focus-Trap Hacks:
- Previously, custom drawers had to manually hunt every focusable element outside the drawer to set `tabindex="-1"` and `aria-hidden="true"`!
- Setting `appRoot.inert = true` (Baseline across all modern browsers) atomically removes the entire background subtree from tab order, pointer events, text selection, AND the accessibility tree!
- CRITICAL TRAP: Place the drawer as a **sibling** of `<div id="app-shell">`, NEVER inside it — otherwise setting `inert` on `#app-shell` makes the drawer itself unclickable!""",
        r"""Keep the drawer as a **sibling** of `#app-shell` so marking `#app-shell` `inert` leaves the drawer fully interactive:

```html
<body>
  <div id="app-shell">
    <header><button type="button" id="open-drawer">Open Cart</button></header>
    <main>...</main>
  </div>

  <aside id="cart-drawer" role="dialog" aria-modal="true" aria-labelledby="cart-title" hidden>
    <h2 id="cart-title">Your Cart</h2>
    <button type="button" id="close-drawer">Close</button>
  </aside>
</body>
```

```js
export function setDrawerOpen(open, { shell, drawer, triggerBtn, closeBtn }) {
  drawer.hidden = !open;
  shell.inert = open;
  if (open) closeBtn.focus();
  else triggerBtn.focus();
}
```""",
    ),
    (
        "html-exp-005",
        "HTML",
        "feature_engineering",
        ["HTML5", "fieldset", "legend", "radio-group", "accessibility"],
        False,
        "Write an accessible HTML5 radio-button shipping-method selector using `<fieldset>` and `<legend>` with price/ETA hints linked via `aria-describedby` so screen readers announce both group name and option details cleanly.",
        r"""1. Radio Group Semantics:
- Every radio group MUST be wrapped in `<fieldset>` with a `<legend>` (otherwise screen readers read "Standard, radio button 1 of 3" without saying *what* question is being answered!).
- Share one `name="shipping"` across all options so keyboard Arrow keys cycle smoothly within the group, and put `required` on the group so HTML validation works natively!
- Attach delivery ETA via `aria-describedby` on each `<input type="radio">`!""",
        r"""```html
<fieldset class="shipping-options">
  <legend>Choose shipping speed</legend>

  <div class="radio-row">
    <input id="ship-std" type="radio" name="shipping" value="standard" aria-describedby="ship-std-desc" checked required />
    <label for="ship-std">Standard Shipping — Free</label>
    <span id="ship-std-desc">Arrives in 5–7 business days</span>
  </div>

  <div class="radio-row">
    <input id="ship-exp" type="radio" name="shipping" value="express" aria-describedby="ship-exp-desc" />
    <label for="ship-exp">Express Shipping — $14.00</label>
    <span id="ship-exp-desc">Arrives in 2 business days</span>
  </div>
</fieldset>
```""",
    ),
    (
        "html-exp-006",
        "HTML",
        "feature_engineering",
        ["HTML5", "output", "range-slider", "live-calculation"],
        False,
        "Build a semantic HTML5 pricing estimator form using `<input type=\"range\">` and `<output for=\"...\">` so screen readers and browsers natively associate computed totals with their source controls.",
        r"""1. Native `<output>` Semantics:
- `<output>` implicitly carries `role="status"` in modern browsers (polite live region) AND takes a space-separated `for="seats months"` attribute listing the IDs of contributing inputs!
- Keep `step`, `min`, `max` explicit on range inputs and update `output.value` via JS `input` listener (never `innerHTML`!).
- Always pair `inputmode="numeric"` on number inputs so mobile keyboards show digits cleanly, and format currency safely via `toLocaleString` without `innerHTML`.""",
        r"""```html
<form id="calc-form">
  <label for="seats">Team seats: <strong id="seats-val">10</strong></label>
  <input id="seats" name="seats" type="range" min="1" max="100" step="1" value="10" />

  <label for="rate">Price per seat ($/mo)</label>
  <input id="rate" name="rate" type="number" min="5" max="500" value="15" inputmode="numeric" />

  <p>Estimated monthly total: <output id="total" name="total" for="seats rate">$150</output></p>
</form>
```

```js
export function bindEstimator(form) {
  const seats = form.elements.namedItem('seats');
  const rate = form.elements.namedItem('rate');
  const total = form.elements.namedItem('total');
  const seatsLabel = document.getElementById('seats-val');

  const update = () => {
    const s = Number(seats.value) || 0;
    const r = Number(rate.value) || 0;
    if (seatsLabel) seatsLabel.textContent = String(s);
    total.value = `$${(s * r).toLocaleString('en-US')}`;
  };
  form.addEventListener('input', update);
  update();
}
```""",
    ),
    (
        "html-exp-007",
        "HTML",
        "feature_engineering",
        ["HTML5", "table", "aria-sort", "sortable-table"],
        False,
        "Write accessible HTML5 markup for a sortable financial data table using `<th scope=\"col\" aria-sort=\"...\">` with inner `<button>` controls so keyboard and screen-reader users know which column is sorted and in which direction.",
        r"""1. Sortable Table Accessibility Pitfalls:
- NEVER attach `onclick` directly to `<th>`! Keyboard users can't focus `<th>`! Put a `<button type="button">` INSIDE `<th>`!
- Place `aria-sort="ascending" | "descending" | "none"` on the **`<th>`** element (NOT on the `<button>`!), and ensure at most ONE primary sorted column holds `"ascending"` or `"descending"` at a time!
- Always include `<caption>` describing the table and `scope="col"` / `scope="row"`.""",
        r"""```html
<table>
  <caption>Q4 Regional Revenue (USD)</caption>
  <thead>
    <tr>
      <th scope="col" aria-sort="none">
        <button type="button" data-sort-col="region">Region</button>
      </th>
      <th scope="col" aria-sort="descending">
        <button type="button" data-sort-col="revenue">Revenue</button>
      </th>
      <th scope="col" aria-sort="none">
        <button type="button" data-sort-col="growth">YoY Growth</button>
      </th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">North America</th>
      <td>$4,250,000</td>
      <td>+18.4%</td>
    </tr>
  </tbody>
</table>
```""",
    ),
    (
        "html-exp-008",
        "HTML",
        "optimization",
        ["HTML5", "resource-hints", "preload", "preconnect", "LCP"],
        False,
        "Explain the exact difference between `<link rel=\"preconnect\">`, `<link rel=\"preload\">`, and `<link rel=\"prefetch\">` in HTML5, including the common `crossorigin` double-download font bug.",
        r"""1. Resource Hint Semantics & Subtle Bugs:
- **`preconnect`**: Performs DNS + TCP + TLS handshake early to a critical third-party origin (e.g., CDN/API). Keep to <= 2–4 origins; include `crossorigin` when fetching CORS resources like fonts!
- **`preload`**: High-priority fetch for a resource guaranteed to be needed on the **CURRENT** page (e.g., hero LCP image or critical `.woff2` font). **CRITICAL BUG**: Preloading a font WITHOUT `crossorigin` causes browsers to download the font **TWICE** because CSS `@font-face` ALWAYS fetches fonts in CORS mode!
- **`prefetch`**: Low-priority idle hint for a resource likely needed on the **NEXT** navigation!""",
        r"""```html
<head>
  <meta charset="utf-8" />
  <!-- 1. Early TLS handshake to critical CDN origin -->
  <link rel="preconnect" href="https://cdn.example.com" crossorigin />

  <!-- 2. High-priority fetch for CURRENT page LCP font (crossorigin prevents double download!) -->
  <link
    rel="preload"
    href="https://cdn.example.com/fonts/inter-var.woff2"
    as="font"
    type="font/woff2"
    crossorigin
  />

  <!-- 3. High-priority fetch for CURRENT page hero image -->
  <link rel="preload" href="/img/hero-1200.avif" as="image" type="image/avif" fetchpriority="high" />

  <!-- 4. Low-priority idle cache warm-up for NEXT likely route -->
  <link rel="prefetch" href="/pricing" as="document" />
</head>
```""",
    ),
    (
        "html-exp-009",
        "HTML",
        "feature_engineering",
        ["HTML5", "meter", "progress", "semantics"],
        False,
        "Explain when to use `<meter>` versus `<progress>` in HTML5, with exact semantic attributes (`min`, `max`, `low`, `high`, `optimum`) for a disk-storage health gauge vs an async upload bar.",
        r"""1. `<meter>` vs `<progress>` Distinction:
- **`<progress>`**: Represents completion progress of a **task over time** (e.g., file upload `value="65" max="100"`, or indeterminate spinner when `value` is omitted!).
- **`<meter>`**: Represents a **scalar measurement within a known range** (disk quota, password strength, battery, temperature) with built-in green/yellow/red thresholds (`low`, `high`, `optimum`)!
- Always include an explicit `<label for>` and readable fallback text inside both tags.""",
        r"""```html
<!-- Scalar gauge: disk usage (lower is healthier -> optimum="20") -->
<label for="disk-meter">Disk usage (84%):</label>
<meter id="disk-meter" min="0" max="100" low="60" high="80" optimum="20" value="84">
  84% used
</meter>

<!-- Task completion: active file upload -->
<label for="upload-prog">Uploading archive (62%):</label>
<progress id="upload-prog" max="100" value="62">62%</progress>
```

Setting `optimum="20"` tells the browser that values below `low` (60) are optimal (green), `60–80` are cautionary (yellow), and above `high` (80) are critical (red).""",
    ),
    (
        "html-exp-010",
        "HTML",
        "security_audit",
        ["HTML5", "iframe", "sandbox", "security", "CSP"],
        False,
        "How do you safely embed untrusted third-party HTML previews inside an `<iframe>` using the HTML `sandbox` attribute, and what single flag combination completely defeats the sandbox?",
        r"""1. Critical `iframe sandbox` Security Trap:
- NEVER combine **`allow-scripts`** AND **`allow-same-origin`** on a same-origin `<iframe>`! If both are present, the embedded script can access `window.frameElement`, remove its own `sandbox` attribute, reload, and execute full same-origin XSS!
- Host untrusted user previews on a separate isolated origin (or use `srcdoc` with `sandbox="allow-scripts"` WITHOUT `allow-same-origin`, so the iframe gets an opaque `null` origin!), plus `referrerpolicy="no-referrer"` and `allow=""` restricting camera/mic/geolocation!""",
        r"""Never combine **`allow-scripts` + `allow-same-origin`** on a same-origin iframe—untrusted JS can strip its own `sandbox` attribute and escape into the parent origin.

For untrusted HTML/JS previews, omit `allow-same-origin` (forcing an opaque `null` origin) or serve from a dedicated sandbox domain:

```html
<iframe
  title="Sandboxed user preview"
  sandbox="allow-scripts"
  referrerpolicy="no-referrer"
  loading="lazy"
  allow="camera 'none'; microphone 'none'; geolocation 'none'"
  srcdoc="<!doctype html><p>Isolated preview</p>"
></iframe>
```""",
    ),
    (
        "html-exp-011",
        "HTML",
        "feature_engineering",
        ["HTML5", "combobox", "ARIA", "autocomplete"],
        False,
        "Write the WAI-ARIA 1.2 compliant HTML5 markup for an accessible Search Combobox (`role=\"combobox\"`, `aria-expanded`, `aria-controls`, `aria-activedescendant`, `role=\"listbox\"`) without breaking keyboard navigation.",
        r"""1. WAI-ARIA 1.2 Combobox Rules:
- Put `role="combobox"` directly on the `<input type="text">` (ARIA 1.2 simplified the old 1.1 wrapper pattern!).
- Include `aria-autocomplete="list"`, `aria-expanded="true|false"`, `aria-controls="city-listbox"`, and dynamically update `aria-activedescendant="opt-2"` as the user presses ArrowDown/ArrowUp so focus stays inside the `<input>` while screen readers announce the highlighted option!
- Disable browser native dropdown interference with `autocomplete="off"`.""",
        r"""```html
<div class="combobox-wrap">
  <label for="city-input">Destination city</label>
  <input
    id="city-input"
    type="text"
    role="combobox"
    autocomplete="off"
    aria-autocomplete="list"
    aria-expanded="true"
    aria-controls="city-listbox"
    aria-activedescendant="city-opt-1"
  />
  <ul id="city-listbox" role="listbox" aria-label="Matching cities">
    <li id="city-opt-0" role="option" aria-selected="false">Lahore</li>
    <li id="city-opt-1" role="option" aria-selected="true">London</li>
    <li id="city-opt-2" role="option" aria-selected="false">Lisbon</li>
  </ul>
</div>
```""",
    ),
    (
        "html-exp-012",
        "HTML",
        "feature_engineering",
        ["HTML5", "Web-Components", "template", "Shadow-DOM", "slots"],
        False,
        "Write a clean, reusable `<alert-banner>` HTML5 Web Component using `<template>`, Shadow DOM, named `<slot>`s, and CSS `::part()` so external stylesheets can theme it safely without leaking styles.",
        r"""1. Web Component Best Practices:
- Clone a cached `<template>` node (`template.content.cloneNode(true)`) rather than parsing HTML strings on every element upgrade!
- Expose explicit styling hooks via `part="container title"` rather than forcing callers to pierce Shadow DOM!
- Guard `customElements.get('alert-banner')` before calling `define()` so hot-module reload never throws `NotSupportedError`!""",
        r"""```js
const tpl = document.createElement('template');
tpl.innerHTML = `
  <style>
    :host { display: block; }
    .banner { padding: 0.85rem 1rem; border-radius: 8px; border: 1px solid currentColor; }
    .title { font-weight: 700; margin: 0 0 0.25rem; }
  </style>
  <div class="banner" part="container" role="status">
    <p class="title" part="title"><slot name="title">Notice</slot></p>
    <div part="body"><slot></slot></div>
  </div>
`;

export class AlertBanner extends HTMLElement {
  constructor() {
    super();
    const shadow = this.attachShadow({ mode: 'open' });
    shadow.appendChild(tpl.content.cloneNode(true));
  }
}

if (typeof customElements !== 'undefined' && !customElements.get('alert-banner')) {
  customElements.define('alert-banner', AlertBanner);
}
```

Usage: `<alert-banner><span slot="title">Saved</span>Settings updated.</alert-banner>`.""",
    ),
    (
        "html-exp-013",
        "HTML",
        "feature_engineering",
        ["HTML5", "multi-step-form", "wizard", "accessibility"],
        False,
        "Design the semantic HTML5 structure for a 3-step onboarding wizard with an accessible progress indicator (`aria-current=\"step\"`), per-step `<fieldset>` boundaries, and live validation feedback.",
        r"""1. Accessible Multi-Step Wizard Rules:
- Represent progress with `<nav aria-label="Onboarding steps"><ol>` and mark the active step with `aria-current="step"`!
- Separate each step into its own `<fieldset>` with `<legend>` and `hidden` on inactive steps so screen readers and native form validation stay scoped cleanly.
- Move focus to the next step's `<legend tabindex="-1">` (or first field) upon transition so keyboard users don't lose their place!""",
        r"""```html
<nav aria-label="Checkout steps">
  <ol class="stepper">
    <li><span aria-current="step">1. Account</span></li>
    <li><span>2. Shipping</span></li>
    <li><span>3. Confirm</span></li>
  </ol>
</nav>

<form id="wizard-form" novalidate>
  <fieldset data-step="1">
    <legend tabindex="-1">Step 1: Account Details</legend>
    <label for="wiz-email">Email</label>
    <input id="wiz-email" name="email" type="email" autocomplete="email" required />
    <button type="button" data-next-step="2">Continue to Shipping</button>
  </fieldset>

  <fieldset data-step="2" hidden>
    <legend tabindex="-1">Step 2: Shipping Address</legend>
    <label for="wiz-addr">Street Address</label>
    <input id="wiz-addr" name="address" type="text" autocomplete="street-address" required />
    <button type="button" data-prev-step="1">Back</button>
    <button type="submit">Place Order</button>
  </fieldset>
</form>
```""",
    ),
    (
        "html-exp-014",
        "HTML",
        "feature_engineering",
        ["HTML5", "datalist", "autocomplete", "forms"],
        False,
        "Compare `<datalist>` vs `<select>` in HTML5 and show how to combine `<input list=\"...\">` with `<datalist>` for free-form + suggested input cleanly.",
        r"""1. Semantic Distinction:
- **`<select>`**: Forces the user to pick STRICTLY from a closed set of predefined options (e.g., country code, billing tier).
- **`<datalist>`**: Provides **suggestions** for a free-form `<input>` (text, search, email, color, range) while still allowing custom entries not in the list!
- Remember: `<datalist>` is NOT a validation constraint by itself — always validate on the server (and client `pattern`/JS if needed)!""",
        r"""Use **`<select>`** when only listed values are valid; use **`<datalist>`** when offering autocomplete hints while still allowing custom values:

```html
<label for="framework-input">Primary engine or framework</label>
<input id="framework-input" name="framework" list="framework-suggestions" autocomplete="off" />
<datalist id="framework-suggestions">
  <option value="Unity 6000"></option>
  <option value="Godot 4"></option>
  <option value="Unreal Engine 5"></option>
  <option value="Custom C++20 Engine"></option>
</datalist>
```""",
    ),
    (
        "html-exp-015",
        "HTML",
        "security_audit",
        ["HTML5", "links", "noopener", "target-blank", "tabnabbing"],
        True,
        "Explain the security implications of external `<a target=\"_blank\">`, `<a download>`, and `<a href>` with untrusted user URLs in HTML5, and write the hardened markup + URL sanitizer.",
        r"""1. HTML5 Link Security Checklist:
- Always include `rel="noopener noreferrer"` on untrusted external `target="_blank"` links (defends older browsers against `window.opener` reverse tabnabbing and prevents leaking sensitive query-string tokens via the `Referer` header!).
- NEVER render user-supplied URLs directly into `<a href="...">` without strict protocol allowlisting (`https:`, `http:`, `mailto:` ONLY — blocking `javascript:`, `data:`, and `vbscript:` XSS payloads!).
- `<a download>` only works for same-origin URLs (ignored cross-origin by browsers for security; serve `Content-Disposition: attachment` from the backend for guaranteed downloads!).""",
        r"""```html
<a href="https://docs.example.com/guide" target="_blank" rel="noopener noreferrer">
  External Security Guide (opens in new tab)
</a>
```

Always validate user-provided link URLs with `new URL()` and an explicit protocol allowlist before assigning `.href`:

```js
const ALLOWED_PROTOCOLS = new Set(['https:', 'http:', 'mailto:']);

export function sanitizeHref(rawUrl, baseOrigin = 'https://example.com') {
  try {
    const parsed = new URL(String(rawUrl).trim(), baseOrigin);
    return ALLOWED_PROTOCOLS.has(parsed.protocol) ? parsed.href : null;
  } catch {
    return null;
  }
}
```""",
    ),
    # ==================== 15 CSS3 EXAMPLES ====================
    (
        "css-exp-001",
        "CSS",
        "feature_engineering",
        ["CSS", "container-queries", "cqi", "responsive-components"],
        False,
        "Build a genuinely reusable product card using CSS Container Queries (`container-type: inline-size` and `@container`) so the exact same component switches from stacked vertical to horizontal layout based on its parent sidebar/grid width rather than viewport media queries.",
        r"""1. Container Query Trap (Must Avoid!):
- You CANNOT query a container from rules targeting that container itself — always wrap the component in a `.card-container { container-type: inline-size; container-name: card; }` parent and style its `.card` child inside `@container card (min-width: 28rem)`!
- Setting `container-type: inline-size` enables inline containment without collapsing block height (never use `container-type: size` on auto-height cards or height collapses to 0!).""",
        r"""```css
.card-shell {
  container-type: inline-size;
  container-name: product-card;
}

.product-card {
  display: grid;
  grid-template-columns: 1fr;
  gap: 1rem;
  padding: 1rem;
  border: 1px solid #cbd5e1;
  border-radius: 12px;
}

.product-card img {
  inline-size: 100%;
  aspect-ratio: 16 / 10;
  object-fit: cover;
  border-radius: 8px;
}

/* Switches to horizontal split whenever the parent container reaches 28rem */
@container product-card (min-width: 28rem) {
  .product-card {
    grid-template-columns: 11rem minmax(0, 1fr);
    align-items: center;
  }
  .product-card img {
    aspect-ratio: 1 / 1;
  }
}
```""",
    ),
    (
        "css-exp-002",
        "CSS",
        "feature_engineering",
        ["CSS", "scroll-driven-animations", "GPU-composited", "reduced-motion"],
        False,
        "Build a zero-JavaScript, 60fps GPU-composited reading-progress bar at the top of an article using CSS Scroll-Driven Animations (`animation-timeline: scroll()`) with proper `@supports` and `prefers-reduced-motion` guards.",
        r"""1. Performance & Progressive Enhancement:
- Animate `transform: scaleX(0)` → `scaleX(1)` with `transform-origin: left` (never `width`, which triggers layout reflow every scroll pixel!).
- Guard with `@supports (animation-timeline: scroll())` AND `@media (prefers-reduced-motion: no-preference)` so unsupported browsers show nothing broken and motion-sensitive users aren't distracted!""",
        r"""```css
.reading-progress {
  position: fixed;
  inset-block-start: 0;
  inset-inline: 0;
  block-size: 4px;
  background: #2563eb;
  transform-origin: 0% 50%;
  transform: scaleX(0);
  z-index: 100;
  pointer-events: none;
}

@supports (animation-timeline: scroll()) {
  @media (prefers-reduced-motion: no-preference) {
    .reading-progress {
      animation: grow-progress linear both;
      animation-timeline: scroll(root block);
    }
  }
}

@keyframes grow-progress {
  from { transform: scaleX(0); }
  to   { transform: scaleX(1); }
}
```""",
    ),
    (
        "css-exp-003",
        "CSS",
        "feature_engineering",
        ["CSS", "sticky-table", "z-index", "overflow-clip"],
        False,
        "Write production CSS for a horizontally and vertically scrollable data table with BOTH a frozen sticky header row AND a frozen first column (`th[scope='row']`), getting the corner `z-index` overlap right.",
        r"""1. Sticky Table Pitfalls:
- Corner cell (`thead th:first-child`) MUST have higher `z-index` (e.g., `3`) than both `thead th` (`2`) and `tbody th:first-child` (`1`), otherwise scrolling diagonally draws rows on top of the top-left corner cell!
- Use `border-collapse: separate; border-spacing: 0;` because `border-collapse: collapse` breaks sticky cell borders in multiple browsers!
- Give sticky cells an opaque `background` so scrolling text doesn't bleed through!""",
        r"""```css
.table-scroll {
  overflow: auto;
  max-block-size: 28rem;
  border: 1px solid #cbd5e1;
}

.data-table {
  border-collapse: separate;
  border-spacing: 0;
  inline-size: 100%;
}

.data-table th,
.data-table td {
  padding: 0.65rem 0.9rem;
  border-block-end: 1px solid #e2e8f0;
  border-inline-end: 1px solid #e2e8f0;
  white-space: nowrap;
}

.data-table thead th {
  position: sticky;
  inset-block-start: 0;
  z-index: 2;
  background: #f8fafc;
}

.data-table tbody th:first-child {
  position: sticky;
  inset-inline-start: 0;
  z-index: 1;
  background: #ffffff;
}

.data-table thead th:first-child {
  inset-inline-start: 0;
  z-index: 3; /* Sits above both frozen row header and frozen column header */
}
```""",
    ),
    (
        "css-exp-004",
        "CSS",
        "feature_engineering",
        ["CSS", "accordion", "grid-template-rows", "animation"],
        False,
        "Animate an accordion panel smoothly from height `0` to `auto` in pure CSS without hardcoding `max-height: 9999px` hacks, using the `grid-template-rows: 0fr -> 1fr` technique.",
        r"""1. Why `max-height: 9999px` Breaks Accordion Timing:
- Transitioning `max-height` from `0` to `9999px` causes awkward closing delays while `9999px` animates down to the actual content height!
- Transitioning `grid-template-rows: 0fr` → `1fr` with an inner wrapper having `overflow: hidden; min-block-size: 0;` smoothly animates to the exact intrinsic content height with zero JS height measurements!
- Guard transition duration under `prefers-reduced-motion: reduce`!""",
        r"""```css
.accordion-panel {
  display: grid;
  grid-template-rows: 0fr;
  transition: grid-template-rows 220ms ease;
}

.accordion-panel[data-open="true"] {
  grid-template-rows: 1fr;
}

.accordion-inner {
  overflow: hidden;
  min-block-size: 0; /* Required so 0fr collapses to exact 0px */
}

@media (prefers-reduced-motion: reduce) {
  .accordion-panel { transition: none; }
}
```""",
    ),
    (
        "css-exp-005",
        "CSS",
        "feature_engineering",
        ["CSS", "color-mix", "design-tokens", "oklch"],
        False,
        "Generate an entire interactive button palette (hover, active, subtle tinted background, border, and disabled) from a single `--brand` custom property using modern CSS `color-mix(in oklch, ...)`.",
        r"""1. Modern Design-Token Engineering:
- Mixing in **`oklch`** (perceptually uniform color space) produces vivid, balanced hover/tint shades without the muddy gray midtones of `srgb`!
- Changing ONE `--brand` variable dynamically re-themes every hover, active, subtle badge, and focus ring automatically!
- Add a fallback solid color declaration before `color-mix()` only when targeting pre-2023 engines; all evergreen Chrome/Safari/Firefox support `color-mix(in oklch, ...)` natively.""",
        r"""```css
:root {
  --brand: #2563eb;
  --brand-hover: color-mix(in oklch, var(--brand) 88%, black);
  --brand-active: color-mix(in oklch, var(--brand) 76%, black);
  --brand-tint: color-mix(in oklch, var(--brand) 12%, transparent);
  --brand-border: color-mix(in oklch, var(--brand) 35%, transparent);
}

.btn-brand {
  background: var(--brand);
  color: #ffffff;
  border: 1px solid var(--brand-border);
}
.btn-brand:hover:not(:disabled)  { background: var(--brand-hover); }
.btn-brand:active:not(:disabled) { background: var(--brand-active); }
.btn-brand:disabled              { opacity: 0.5; cursor: not-allowed; }
```""",
    ),
    (
        "css-exp-006",
        "CSS",
        "feature_engineering",
        ["CSS", "mobile-viewport", "dvh", "safe-area-inset"],
        False,
        "Fix the classic iOS/Android mobile browser `100vh` bottom-bar clipping bug and notch overlap using `100dvh` and `env(safe-area-inset-*)` with graceful fallback.",
        r"""1. Mobile Viewport Traps:
- `100vh` equals the *largest* viewport (URL bar hidden), pushing fixed bottom CTAs behind the iOS Safari toolbar!
- Declare `min-block-size: 100vh;` first as fallback, then override with `min-block-size: 100dvh;` (dynamic viewport height).
- Pad fixed bottom bars with `max(0.75rem, env(safe-area-inset-bottom))` (paired with `viewport-fit=cover` in `<meta name="viewport">`) so the iOS home indicator never covers buttons!""",
        r"""```css
.app-layout {
  display: grid;
  grid-template-rows: auto 1fr auto;
  min-block-size: 100vh;  /* Fallback for legacy browsers */
  min-block-size: 100dvh; /* Tracks dynamic mobile browser chrome */
}

.mobile-sticky-bar {
  position: sticky;
  inset-block-end: 0;
  padding-block: 0.75rem max(0.75rem, env(safe-area-inset-bottom));
  padding-inline: max(1rem, env(safe-area-inset-left)) max(1rem, env(safe-area-inset-right));
  background: var(--surface, #ffffff);
  border-block-start: 1px solid var(--border, #cbd5e1);
}
```""",
    ),
    (
        "css-exp-007",
        "CSS",
        "feature_engineering",
        ["CSS", "print-stylesheet", "media-print", "pagination"],
        False,
        "Write a clean `@media print` stylesheet for an invoice/report web page that hides navigation chrome, prevents cards and table rows from splitting mid-page (`break-inside: avoid`), repeats table headers on every printed page, and forces crisp black-on-white contrast.",
        r"""1. Print Layout Pitfalls:
- Dark-mode sites burn toner unless `@media print` resets `background: #fff !important; color: #000 !important;`!
- `thead { display: table-header-group; }` ensures multi-page invoice tables repeat column headers automatically at the top of page 2+!
- `break-after: avoid` on headings stops orphan headings stranded at the bottom of a page, and `break-inside: avoid` keeps rows/totals intact!""",
        r"""```css
@media print {
  @page { margin: 1.5cm; }

  body { background: #ffffff !important; color: #000000 !important; font-size: 11pt; }
  .site-header, .site-nav, .no-print { display: none !important; }

  h1, h2, h3 { break-after: avoid; }
  tr, .invoice-summary { break-inside: avoid; }
  thead { display: table-header-group; }

  a[href^="http"]::after {
    content: " (" attr(href) ")";
    font-size: 9pt;
    color: #334155;
  }
}
```""",
    ),
    (
        "css-exp-008",
        "CSS",
        "feature_engineering",
        ["CSS", "skeleton-loader", "animation", "reduced-motion"],
        False,
        "Create a 60fps GPU-composited skeleton loading placeholder in CSS that never causes layout shift (CLS), animates strictly via `transform`, and degrades gracefully under `prefers-reduced-motion: reduce`.",
        r"""1. Skeleton Performance Rule:
- Animating `background-position` triggers paint on every frame on many devices!
- Instead, animate an `::after` shimmer pseudo-element via `transform: translateX(-100%)` → `translateX(100%)` inside `overflow: hidden` — 100% GPU compositor-thread only!
- Match exact aspect-ratio/line-height dimensions of real content so swapping in data causes zero CLS!""",
        r"""```css
.skeleton {
  position: relative;
  overflow: hidden;
  background: #e2e8f0;
  border-radius: 6px;
}

.skeleton::after {
  content: "";
  position: absolute;
  inset: 0;
  transform: translateX(-100%);
  background: linear-gradient(90deg, transparent, rgb(255 255 255 / 0.55), transparent);
  animation: shimmer 1.4s infinite;
}

@keyframes shimmer {
  100% { transform: translateX(100%); }
}

@media (prefers-reduced-motion: reduce) {
  .skeleton::after { animation: none; display: none; }
}
```""",
    ),
    (
        "css-exp-009",
        "CSS",
        "feature_engineering",
        ["CSS", "line-clamp", "truncation", "overflow-wrap"],
        False,
        "Write clean CSS for multi-line card excerpt truncation (clamping cleanly to 3 lines with ellipsis) while preventing unbroken long URLs from overflowing the card horizontally.",
        r"""1. Multi-Line Clamp Edge Cases:
- Standard `display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 3; overflow: hidden;` (also paired with modern `line-clamp: 3`) works across all modern browsers!
- ALWAYS combine with `overflow-wrap: anywhere;` so a single 90-character token or URL wraps inside the 3 lines instead of blowing out grid column width!""",
        r"""```css
.excerpt-3 {
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 3;
  line-clamp: 3;
  overflow: hidden;
  overflow-wrap: anywhere;
}
```

Note: Pair `.excerpt-3` with `min-inline-size: 0` on its parent flex/grid item so long unbroken tokens wrap inside the column rather than expanding the entire grid track.""",
    ),
    (
        "css-exp-010",
        "CSS",
        "feature_engineering",
        ["CSS", "focus-visible", "accessibility", "double-ring"],
        False,
        "Design a high-contrast dual-ring `:focus-visible` indicator in CSS that remains clearly visible on BOTH light and dark backgrounds and inside Windows Forced Colors Mode.",
        r"""1. Why Single-Color Focus Outlines Fail on Mixed Surfaces:
- A blue `#2563eb` focus ring disappears on a blue primary button!
- Combining a light inner gap (`box-shadow: 0 0 0 2px #ffffff`) + dark/accent outer outline (`outline: 3px solid #1d4ed8; outline-offset: 2px;`) guarantees >= 3:1 WCAG 2.2 Focus Appearance contrast on EVERY surface!
- Keeping `outline` (instead of `box-shadow` alone!) preserves visibility in Windows `forced-colors: active` mode where `box-shadow` is stripped!""",
        r"""```css
:is(a, button, input, select, textarea, summary, [tabindex]):focus-visible {
  outline: 3px solid var(--focus-ring, #1d4ed8);
  outline-offset: 2px;
  box-shadow: 0 0 0 2px var(--bg, #ffffff);
}

/* Never strip outline globally with outline: none; keep focus visible for keyboard users */
:focus:not(:focus-visible) {
  outline: none;
  box-shadow: none;
}
```""",
    ),
    (
        "css-exp-011",
        "CSS",
        "feature_engineering",
        ["CSS", "subgrid", "alignment", "card-grid"],
        False,
        "Use CSS Grid `subgrid` so a 3-column row of feature cards aligns its headings, body paragraphs, and bottom CTA buttons horizontally across all cards even when one card has a 3-line title and another has a 1-line title.",
        r"""1. Why Flexbox `margin-top: auto` Only Aligns the Footer:
- Flexbox aligns bottom buttons, NOT middle headings and descriptions!
- With CSS `subgrid`, each `.card` spans 3 parent row tracks (`grid-row: span 3;`) and declares `grid-template-rows: subgrid;` so row 1 (heading), row 2 (description), and row 3 (footer button) lock into horizontal alignment across the entire row!""",
        r"""```css
.feature-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 17rem), 1fr));
  gap: 1.5rem;
}

.feature-card {
  display: grid;
  grid-row: span 3;
  grid-template-rows: subgrid;
  gap: 0.75rem;
  padding: 1.25rem;
  border: 1px solid #cbd5e1;
  border-radius: 12px;
}

.feature-card .cta {
  align-self: end;
}
```""",
    ),
    (
        "css-exp-012",
        "CSS",
        "feature_engineering",
        ["CSS", "aspect-ratio", "object-fit", "responsive-media"],
        False,
        "Write responsive avatar and hero-thumbnail CSS using `aspect-ratio`, `object-fit: cover`, and `object-position` so user-uploaded portrait and landscape photos crop cleanly around faces without stretching or CLS.",
        r"""1. Media Cropping Best Practices:
- Set `aspect-ratio` directly alongside `inline-size: 100%; block-size: auto;` so containers reserve exact geometry immediately.
- `object-fit: cover` prevents distortion; `object-position: 50% 20%` keeps human faces/heads framed cleanly in portrait avatars instead of chopping off foreheads!
- Adding `display: block` eliminates the 4px inline descender gap beneath images inside flex/grid wrappers, preventing subtle alignment drift.""",
        r"""```css
.avatar {
  inline-size: 4rem;
  aspect-ratio: 1 / 1;
  border-radius: 50%;
  object-fit: cover;
  object-position: 50% 20%; /* Biases toward faces rather than dead center */
  display: block;
}

.hero-thumb {
  inline-size: 100%;
  aspect-ratio: 16 / 9;
  object-fit: cover;
  border-radius: 10px;
  display: block;
}
```""",
    ),
    (
        "css-exp-013",
        "CSS",
        "feature_engineering",
        ["CSS", "tabular-nums", "typography", "dashboards", "games"],
        False,
        "Prevent live timers, stock tickers, and game HUD score counters from jittering horizontally on every frame using OpenType font features (`font-variant-numeric: tabular-nums`) and `ch` width reservation.",
        r"""1. Dashboard & Game HUD Anti-Jitter Technique:
- Proportional fonts render `1` narrower than `8`, making `00:11` jump left/right every second!
- `font-variant-numeric: tabular-nums lining-nums;` forces equal-width digit glyphs without switching away from your clean sans-serif UI font!
- Reserving `min-inline-size: 8ch` (or matching the maximum formatted string width) stops adjacent labels from shifting left and right as digits change from `99` to `100`.""",
        r"""```css
.hud-counter,
.price-cell {
  font-variant-numeric: tabular-nums lining-nums;
  font-feature-settings: "tnum" 1, "lnum" 1;
  text-align: end;
  min-inline-size: 8ch;
}
```

Using `tabular-nums` keeps every digit (`0`–`9`) at identical advance width so timers, prices, and game HUD counters stay rock-steady at 60fps without needing a monospace font.""",
    ),
    (
        "css-exp-014",
        "CSS",
        "feature_engineering",
        ["CSS", "dark-mode", "SVG", "currentColor", "images"],
        False,
        "Handle SVG icons and bright photography gracefully in dark mode using `currentColor` for inline SVGs and subtle brightness/contrast tuning for dark-theme photos.",
        r"""1. Dark-Mode Visual Ergonomics:
- Hardcoded `fill="#111"` on icons vanishes on dark backgrounds -> set `fill: currentColor` (or `stroke: currentColor`) so icons inherit button/text color automatically, including in Forced Colors Mode!
- Bright white-background photos glare harshly in dark mode -> gently apply `filter: brightness(0.88) contrast(1.06);` inside `@media (prefers-color-scheme: dark)` (or `[data-theme="dark"]`) while avoiding `invert()` on photos!""",
        r"""```css
.icon {
  inline-size: 1.25em;
  block-size: 1.25em;
  fill: currentColor;
  flex-shrink: 0;
}

@media (prefers-color-scheme: dark) {
  img:not([data-no-dim]) {
    filter: brightness(0.88) contrast(1.06);
  }
}
```

Because inline `<svg>` icons inherit `currentColor`, swapping light/dark tokens automatically updates every icon with zero duplicate asset files, while dimming photographs prevents eye strain.""",
    ),
    (
        "css-exp-015",
        "CSS",
        "bug_hunt",
        ["CSS", "scroll-margin-top", "sticky-header", "anchor-links"],
        True,
        "When users click a Table-of-Contents anchor link (`#pricing`) on a page with a 64px sticky header, the sticky header covers the section heading. What is the clean 1-line modern CSS fix without JS scroll offsets?",
        r"""1. Anchor Offset Without JS Hacks:
- Instead of negative-margin padding hacks or JS `window.scrollTo` listeners, CSS Scroll Snap/Margins provides **`scroll-margin-top`** (or logical **`scroll-margin-block-start`**) on targeted headings/sections AND **`scroll-padding-block-start`** on `html`!
- Setting `scroll-padding-block-start: calc(var(--header-h, 4rem) + 1rem);` on `html` fixes EVERY `#anchor` link AND keyboard focus scroll automatically across the whole site!""",
        r"""Set **`scroll-padding-block-start`** on `html` (matching your sticky header height plus breathing room) so both `#anchor` jumps and keyboard focus scrolling clear the sticky header automatically:

```css
:root {
  --header-height: 4rem;
}

html {
  scroll-padding-block-start: calc(var(--header-height) + 1rem);
}

/* Optional per-section override */
section[id] {
  scroll-margin-block-start: calc(var(--header-height) + 1rem);
}
```""",
    ),
]

EXAMPLES: list[CodingExample] = [
    CodingExample(
        id=eid,
        domain=domain,
        task_type=ttype,
        difficulty="master",
        thinking_style="medium",
        subtopics=subtopics,
        eval_split=is_eval,
        user_prompt=prompt,
        thinking=thinking,
        answer=answer,
    )
    for eid, domain, ttype, subtopics, is_eval, prompt, thinking, answer in _SPECS
]
