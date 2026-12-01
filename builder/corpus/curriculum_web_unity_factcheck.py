"""70 Distinct Master-Class HTML5, CSS3, PHP 8.3, MySQL 8, C# .NET 8, Unity 6000 & Anti-Hallucination Fact-Check Examples."""

from __future__ import annotations

from builder.schema import CodingExample

# (id, domain, task_type, subtopics, eval_split, prompt, thinking, answer)
_RAW: list[tuple[str, str, str, list[str], bool, str, str, str]] = [
    # ==================== 10 HTML5 PRODUCTION BUG HUNTS & PATTERNS ====================
    (
        "web-cur-001", "HTML", "bug_hunt", ["HTML5", "button", "form-submit", "type-button"], False,
        "Why does clicking a `<button>` inside a `<form>` that opens a tooltip or toggles password visibility accidentally submit the form and reload the page?",
        r"""1. HTML5 Default `<button>` Type Trap:
- Inside a `<form>`, a `<button>` with NO `type` attribute defaults to **`type="submit"`** (NOT `type="button"`!)!
- Clicking any untyped icon button ("Show password", "Close", "+1") submits the form immediately!
2. Clean Fix:
- Always write explicit `type="button"` on non-submitting buttons and reserve `type="submit"` strictly for the primary form submit button!""",
        r"""A `<button>` without a `type` attribute defaults to `type="submit"` inside a `<form>`. Always specify `type="button"` on auxiliary controls:

```html
<form action="/login" method="post">
  <label for="pw">Password</label>
  <input id="pw" name="password" type="password" required />
  <button type="button" aria-pressed="false" aria-controls="pw" id="toggle-pw">Show</button>
  <button type="submit">Sign In</button>
</form>
```""",
    ),
    (
        "web-cur-002", "HTML", "bug_hunt", ["HTML5", "img", "alt", "decorative-images", "a11y"], False,
        "Explain the exact accessibility difference between omitting `alt` (`<img src='icon.svg'>`) versus setting empty `alt=\"\"` (`<img src='icon.svg' alt=''>`) on decorative icons.",
        r"""1. Screen-Reader Behavior Difference:
- **Missing `alt`**: Screen readers fall back to announcing the raw filename/URL (e.g., `"graphic, hero_bg_v3_final_2x.webp"`), polluting navigation!
- **Empty `alt=""`**: Explicitly marks the image as decorative (`role="presentation"`), so screen readers skip it cleanly!
- Never write redundant prefixes like `alt="Image of ..."` or `alt="Picture of ..."` because screen readers already announce the image role!""",
        r"""- **Decorative images/icons** (next to visible button text or purely visual flourishes): always set **`alt=""`** so screen readers ignore them cleanly.
- **Informative images**: write concise descriptive `alt` text conveying the image's meaning without saying "Image of".
- **Never omit `alt`**: missing `alt` causes screen readers to read raw filenames aloud.

```html
<button type="button">
  <img src="/icons/trash.svg" alt="" width="16" height="16" />
  Delete item
</button>
```""",
    ),
    (
        "web-cur-003", "HTML", "feature_engineering", ["HTML5", "dialog", "showModal", "backdrop"], False,
        "Write a semantic HTML5 confirmation modal using native `<dialog>` with `form method=\"dialog\"` so Cancel/Confirm buttons close the modal cleanly with a typed `dialog.returnValue` and zero custom Escape-key boilerplate.",
        r"""1. Native `<dialog>` Superpowers:
- Calling `dialog.showModal()` automatically renders in the browser Top Layer (ignoring parent `z-index` stacking contexts!), traps focus, makes background `inert`, and handles `Escape`!
- Using `<form method="dialog">` closes the dialog automatically on submit and sets `dialog.returnValue` to the clicked submit button's `value` (`"confirm"` vs `"cancel"`)!""",
        r"""```html
<dialog id="confirm-delete" aria-labelledby="dlg-title">
  <form method="dialog">
    <h2 id="dlg-title">Delete project?</h2>
    <p>This action permanently removes all builds.</p>
    <menu>
      <button value="cancel" type="submit">Cancel</button>
      <button value="confirm" type="submit">Delete permanently</button>
    </menu>
  </form>
</dialog>
```

Open via `dialog.showModal()` and listen to `dialog.addEventListener('close', () => { if (dialog.returnValue === 'confirm') ... })`.""",
    ),
    (
        "web-cur-004", "HTML", "feature_engineering", ["HTML5", "inputmode", "autocomplete", "mobile-UX"], False,
        "Write an HTML5 6-digit 2FA OTP verification form input that triggers the numeric keypad on iOS/Android AND enables automatic SMS one-time-code autofill without `<input type=\"number\">` spinner arrows or leading-zero stripping.",
        r"""1. Why `<input type="number">` Breaks OTP & Postal Codes:
- `type="number"` strips leading zeros (`042198 -> 42198`), accepts `'e'`, `'+'`, `'-'`, and lets mousewheel scroll accidentally change the code!
- Use `type="text"` + `inputmode="numeric"` + `pattern="[0-9]{6}"` + `autocomplete="one-time-code"` + `maxlength="6"`!""",
        r"""```html
<form action="/verify-otp" method="post">
  <label for="otp">6-digit verification code</label>
  <input
    id="otp"
    name="otp"
    type="text"
    inputmode="numeric"
    autocomplete="one-time-code"
    pattern="[0-9]{6}"
    maxlength="6"
    required
  />
  <button type="submit">Verify</button>
</form>
```

`type="text"` with `inputmode="numeric"` preserves leading zeros while opening the mobile digit keypad and enabling OS SMS autofill.""",
    ),
    (
        "web-cur-005", "HTML", "feature_engineering", ["HTML5", "picture", "srcset", "AVIF", "LCP"], False,
        "Write an LCP-optimized responsive HTML5 `<picture>` hero image with AVIF -> WebP -> JPEG fallbacks, `srcset` width descriptors, `sizes`, explicit `width`/`height`, and `fetchpriority=\"high\"` (NOT `loading=\"lazy\"`!).",
        r"""1. Hero Image LCP Optimization Rules:
- **NEVER put `loading="lazy"` on above-the-fold LCP hero images** — lazy-loading delays LCP discovery until layout finishes!
- Use `fetchpriority="high"` + `decoding="async"` + explicit `width`/`height` for zero CLS + `<source type="image/avif">` first!""",
        r"""```html
<picture>
  <source
    type="image/avif"
    srcset="/img/hero-640.avif 640w, /img/hero-1280.avif 1280w, /img/hero-1920.avif 1920w"
    sizes="(max-width: 768px) 100vw, 1200px"
  />
  <source
    type="image/webp"
    srcset="/img/hero-640.webp 640w, /img/hero-1280.webp 1280w, /img/hero-1920.webp 1920w"
    sizes="(max-width: 768px) 100vw, 1200px"
  />
  <img
    src="/img/hero-1280.jpg"
    alt="Dashboard showing real-time deployment telemetry"
    width="1280"
    height="720"
    fetchpriority="high"
    decoding="async"
  />
</picture>
```""",
    ),
    (
        "web-cur-006", "HTML", "feature_engineering", ["HTML5", "skip-link", "landmarks", "keyboard"], False,
        "Write the semantic HTML5 landmark shell (`header`, `nav`, `main`, `footer`) with a visually-hidden-until-focused 'Skip to main content' link targeting `<main id=\"main-content\" tabindex=\"-1\">`.",
        r"""1. Keyboard Skip-Link Invariants:
- Place `<a class="skip-link" href="#main-content">Skip to main content</a>` as the VERY FIRST focusable element inside `<body>`!
- Add `tabindex="-1"` on `<main id="main-content">` so programmatic focus moves reliably into `<main>` across every browser without putting `<main>` into normal Tab order!""",
        r"""```html
<body>
  <a class="skip-link" href="#main-content">Skip to main content</a>
  <header>
    <nav aria-label="Primary">
      <a href="/">Home</a>
      <a href="/docs">Docs</a>
    </nav>
  </header>
  <main id="main-content" tabindex="-1">
    <h1>Documentation</h1>
  </main>
  <footer><p>&copy; 2026 Example Corp</p></footer>
</body>
```""",
    ),
    (
        "web-cur-007", "HTML", "feature_engineering", ["HTML5", "popover", "native-tooltip", "light-dismiss"], False,
        "Build a zero-JavaScript accessible menu/popover in modern HTML5 using the native Popover API (`popover`, `popovertarget`, `popovertargetaction`) with automatic light-dismiss on outside clicks and Escape.",
        r"""1. Native HTML5 Popover API:
- Adding `popover` (equivalent to `popover="auto"`) promotes the element to the Top Layer, closes automatically on Escape or outside clicks, and auto-closes sibling popovers!
- Wire the trigger purely in HTML with `popovertarget="help-tip"` — zero JS event listeners required!""",
        r"""```html
<button type="button" popovertarget="account-menu" popovertargetaction="toggle">
  Account Menu
</button>

<nav id="account-menu" popover aria-label="Account actions">
  <ul>
    <li><a href="/profile">Profile</a></li>
    <li><a href="/billing">Billing</a></li>
    <li><button type="button" popovertarget="account-menu" popovertargetaction="hide">Close</button></li>
  </ul>
</nav>
```""",
    ),
    (
        "web-cur-008", "HTML", "feature_engineering", ["HTML5", "details", "summary", "exclusive-accordion"], False,
        "Create a zero-JavaScript exclusive FAQ accordion in modern HTML5 where opening one `<details>` automatically closes the others using the shared `name` attribute.",
        r"""1. Modern HTML5 Exclusive `<details name="...">`:
- Giving multiple `<details>` elements the exact same `name="faq"` links them into a mutually exclusive native accordion (just like radio buttons sharing `name`!) — accessible by keyboard out of the box with zero JavaScript!""",
        r"""```html
<section aria-label="Frequently Asked Questions">
  <details name="faq" open>
    <summary>Does QLoRA merge cleanly back to BF16?</summary>
    <p>Yes — dequantize the base model to BF16 and call <code>merge_and_unload()</code>.</p>
  </details>
  <details name="faq">
    <summary>Which Unity version is targeted?</summary>
    <p>Unity 6000 (Unity 6) with <code>Awaitable</code>, <code>linearVelocity</code>, and URP RenderGraph.</p>
  </details>
</section>
```""",
    ),
    (
        "web-cur-009", "HTML", "feature_engineering", ["HTML5", "aria-live", "toast", "status"], False,
        "Write an accessible HTML5 live-region container for async toast notifications explaining when to use `role=\"status\"` (`aria-live=\"polite\"`) versus `role=\"alert\"` (`aria-live=\"assertive\"`).",
        r"""1. Critical Live-Region Pitfall:
- Live regions MUST already exist in the DOM BEFORE text is injected into them! Dynamically appending a brand-new `<div role="status">Saved!</div>` often goes unannounced in screen readers!
- Use `role="status"` (`polite`) for non-urgent confirmations ("Saved"); reserve `role="alert"` (`assertive`) strictly for urgent errors ("Payment failed")!""",
        r"""Keep empty live-region containers mounted in the initial HTML and inject message text dynamically:

```html
<!-- Non-urgent updates (waits for screen reader to finish current sentence) -->
<div id="toast-polite" role="status" aria-live="polite" aria-atomic="true"></div>

<!-- Urgent failures (interrupts immediately) -->
<div id="toast-urgent" role="alert" aria-live="assertive" aria-atomic="true"></div>
```""",
    ),
    (
        "web-cur-010", "HTML", "bug_hunt", ["HTML5", "script", "defer", "module", "render-blocking"], True,
        "Compare plain `<script src>`, `<script defer>`, `<script async>`, and `<script type=\"module\">` in `<head>` — which block HTML parsing and which guarantee execution order?",
        r"""1. Exact Script Loading Matrix:
- **Plain `<script src>`**: Blocks HTML parsing immediately during download AND execution (hurts FCP/LCP!).
- **`<script async>`**: Downloads in parallel, pauses HTML parsing to execute as soon as ready; **execution order is NOT guaranteed** (use only for independent analytics!).
- **`<script defer>`**: Downloads in parallel, executes **in document order** after HTML parsing completes (before `DOMContentLoaded`).
- **`<script type="module">`**: Deferred **by default** (`defer` behavior built in!), runs in strict mode, and executes in document order!""",
        r"""- **`<script src="app.js">`**: Render-blocking; avoid in `<head>`.
- **`<script async src="metrics.js">`**: Non-blocking download, runs immediately when ready in unpredictable order.
- **`<script defer src="app.js">`**: Non-blocking download, runs in document order after HTML parsing completes.
- **`<script type="module" src="main.js">`**: Automatically deferred, strict mode, ESM imports, runs in document order.

```html
<head>
  <script type="module" src="/assets/app.js"></script>
</head>
```""",
    ),

    # ==================== 10 CSS3 PRODUCTION BUG HUNTS & PATTERNS ====================
    (
        "css-cur-001", "CSS", "bug_hunt", ["CSS", "position-sticky", "overflow-clip", "overflow-hidden"], False,
        "Why does `position: sticky; top: 0;` stop sticking whenever ANY ancestor has `overflow: hidden`, and what is the 1-line modern CSS fix?",
        r"""1. Root Cause:
- Setting `overflow: hidden` (or `auto`/`scroll`) on ANY ancestor turns that ancestor into a scroll container, trapping `position: sticky` inside that ancestor's height instead of the viewport!
2. Clean Modern Fix:
- Replace `overflow: hidden` (when used purely for visual clipping!) with **`overflow: clip`** (or `overflow-x: clip`) — `clip` clips paint visually WITHOUT creating a scroll container, so `position: sticky` keeps working!""",
        r"""`overflow: hidden` creates a scroll container that traps `position: sticky` inside that ancestor. Replace it with **`overflow: clip`** whenever you only want visual clipping:

```css
.page-wrapper {
  overflow-x: clip; /* Visual clipping without breaking descendant position: sticky */
}

.sticky-sidebar {
  position: sticky;
  inset-block-start: 1.5rem;
  align-self: start; /* Essential inside CSS Grid / Flexbox so height doesn't stretch */
}
```""",
    ),
    (
        "css-cur-002", "CSS", "bug_hunt", ["CSS", "Flexbox", "min-width-0", "truncation"], False,
        "Why does `text-overflow: ellipsis; overflow: hidden; white-space: nowrap;` fail to truncate text inside a Flex or CSS Grid item, causing the item to expand past its parent?",
        r"""1. Automatic Minimum Size Trap in Flex & Grid:
- Flex and Grid items default to **`min-width: auto`** (`min-inline-size: auto`), meaning they refuse to shrink smaller than their longest unbreakable text content!
2. Clean 1-Line Fix:
- Set **`min-inline-size: 0`** (or `min-width: 0`) on the flex/grid child (and `minmax(0, 1fr)` on Grid tracks!) so the item can shrink and trigger `text-overflow: ellipsis`!""",
        r"""Flex and Grid items default to `min-inline-size: auto`, preventing shrinking below intrinsic text width. Add **`min-inline-size: 0`**:

```css
.row {
  display: flex;
  align-items: center;
  gap: 0.75rem;
}

.row-title {
  flex: 1 1 auto;
  min-inline-size: 0; /* Allows flex child to shrink below content width */
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
}
```""",
    ),
    (
        "css-cur-003", "CSS", "feature_engineering", ["CSS", "cascade-layers", "@layer", "specificity"], False,
        "Structure a maintainable CSS architecture using `@layer reset, tokens, base, components, utilities;` so utility classes cleanly override component rules without `!important` wars.",
        r"""1. Why `@layer` Eliminates `!important` Wars:
- Earlier layers ALWAYS lose to later layers regardless of selector specificity (even `#sidebar .card .btn` inside `@layer components` yields to `.hidden` inside `@layer utilities`!)!
- Unlayered styles override ALL `@layer` rules, so keep your entire app CSS organized inside explicit layers declared at the top of the entry stylesheet!""",
        r"""```css
@layer reset, tokens, base, components, utilities;

@layer reset {
  *, *::before, *::after { box-sizing: border-box; }
}

@layer components {
  .card .title { margin-block-end: 1rem; }
}

@layer utilities {
  /* Overrides .card .title cleanly despite lower selector specificity */
  .mb-0 { margin-block-end: 0; }
}
```""",
    ),
    (
        "css-cur-004", "CSS", "feature_engineering", ["CSS", "fluid-typography", "clamp", "accessibility"], False,
        "Write WCAG-compliant fluid typography using `clamp()` for `h1` headings that still scales cleanly when users zoom to 200% in the browser (avoiding the pure-`vw` zoom-lock bug).",
        r"""1. WCAG 1.4.4 Text-Resize Trap:
- Writing `font-size: clamp(1.5rem, 4vw, 3rem)` uses a pure `vw` middle term, which ignores user browser text-size zoom (`rem`)!
- Always include a `rem` base inside the preferred value: **`clamp(1.75rem, 1rem + 2.5vw, 3.25rem)`** so text scales smoothly across viewports AND honors 200% browser zoom!""",
        r"""```css
h1 {
  /* Combining rem + vw respects user zoom settings while scaling fluidly */
  font-size: clamp(1.75rem, 1.1rem + 2.4vw, 3.25rem);
  line-height: 1.15;
  text-wrap: balance;
}

p {
  max-inline-size: 65ch;
  line-height: 1.65;
  text-wrap: pretty;
}
```""",
    ),
    (
        "css-cur-005", "CSS", "feature_engineering", ["CSS", "has-selector", "parent-selector", "forms"], False,
        "Use the modern CSS `:has()` relational selector to highlight an entire `.field` card when its nested input is `:user-invalid` or `:focus-visible`, with zero JavaScript class toggling.",
        r"""1. Modern `:has()` + `:user-invalid`:
- `:invalid` fires immediately on page load before the user has typed anything (bad UX!).
- `:user-invalid` ONLY triggers AFTER the user interacts with or submits the field!
- Combining `.field:has(:user-invalid)` styles the parent wrapper and label automatically in pure CSS!""",
        r"""```css
.field {
  padding: 0.75rem;
  border: 1px solid #cbd5e1;
  border-radius: 8px;
}

.field:has(:focus-visible) {
  border-color: #2563eb;
}

.field:has(:user-invalid) {
  border-color: #dc2626;
  background: color-mix(in oklch, #dc2626 6%, transparent);
}
```""",
    ),
    (
        "css-cur-006", "CSS", "feature_engineering", ["CSS", "scrollbar-gutter", "CLS", "layout-shift"], False,
        "Prevent the entire centered page from jumping 15px sideways when navigating between short pages and long scrollable pages (or opening a modal) using `scrollbar-gutter: stable`.",
        r"""1. Classic Scrollbar Width Jump:
- On Windows/Linux, a 15px classic scrollbar appears only when content overflows, shifting centered layouts left/right between routes!
- Declaring `html { scrollbar-gutter: stable; }` reserves consistent scrollbar space seamlessly with zero layout shift!""",
        r"""```css
html {
  scrollbar-gutter: stable;
}
```

`scrollbar-gutter: stable` reserves consistent gutter space on classic-scrollbar platforms (Windows/Linux) while taking 0px extra width on overlay scrollbars (macOS/mobile), preventing horizontal layout jumps.""",
    ),
    (
        "css-cur-007", "CSS", "feature_engineering", ["CSS", "logical-properties", "RTL", "i18n"], False,
        "Refactor physical CSS properties (`margin-left`, `padding-right`, `border-left`, `text-align: left`) into CSS Logical Properties so the exact same stylesheet automatically mirrors for Arabic/Urdu/Hebrew `dir=\"rtl\"` layouts.",
        r"""1. Logical Property Mapping:
- `left` / `right` -> `inline-start` / `inline-end`.
- `top` / `bottom` -> `block-start` / `block-end`.
- `width` / `height` -> `inline-size` / `block-size`.
- `text-align: left` -> `text-align: start`!""",
        r"""```css
.callout {
  padding-block: 0.85rem;
  padding-inline: 1rem 1.25rem;
  margin-inline-start: 0.5rem;
  border-inline-start: 4px solid #2563eb;
  text-align: start;
}
```

Switching `<html dir="rtl">` automatically flips the accent border, padding, and text alignment to the right edge with zero RTL override CSS.""",
    ),
    (
        "css-cur-008", "CSS", "feature_engineering", ["CSS", "isolation-isolate", "stacking-context", "z-index"], False,
        "Use `isolation: isolate` on reusable UI components to create a clean local stacking context so internal `z-index: -1` decorative pseudo-elements never disappear behind the page background.",
        r"""1. Why `z-index: -1` Vanishes Behind `<body>`:
- Without a local stacking context on `.badge`, `.badge::before { z-index: -1; }` drops behind its parent container's opaque background!
- `isolation: isolate` creates a fresh stacking context WITHOUT requiring `position: relative; z-index: 0` hacks or side effects like `transform`/`opacity`!""",
        r"""```css
.glow-card {
  position: relative;
  isolation: isolate; /* Confines child z-index: -1 strictly inside .glow-card */
  border-radius: 12px;
  padding: 1.5rem;
}

.glow-card::before {
  content: "";
  position: absolute;
  inset: -2px;
  z-index: -1;
  border-radius: inherit;
  background: linear-gradient(135deg, #3b82f6, #8b5cf6);
}
```""",
    ),
    (
        "css-cur-009", "CSS", "feature_engineering", ["CSS", "aspect-ratio", "video-embed", "responsive"], False,
        "Replace legacy `padding-bottom: 56.25%` iframe wrapper hacks with modern CSS `aspect-ratio: 16 / 9` for responsive embedded videos and canvases.",
        r"""1. Clean Modern `aspect-ratio` Embeds:
- `aspect-ratio: 16 / 9; inline-size: 100%; block-size: auto;` replaces nested absolute-positioned wrapper divs cleanly and prevents Cumulative Layout Shift immediately!""",
        r"""```css
.embed-16x9 {
  inline-size: 100%;
  aspect-ratio: 16 / 9;
  block-size: auto;
  border: 0;
  border-radius: 10px;
  display: block;
}
```

Works directly on `<iframe>`, `<video>`, and `<canvas>` elements with zero wrapper `<div>` padding hacks.""",
    ),
    (
        "css-cur-010", "CSS", "bug_hunt", ["CSS", "will-change", "GPU-memory", "performance"], True,
        "Why does putting `will-change: transform, opacity` globally on `*` or hundreds of list cards degrade mobile performance and cause browser crashes?",
        r"""1. Compositor Layer VRAM Explosion:
- Every `will-change: transform` promotes the element into its own GPU compositor texture layer in VRAM!
- Applying it globally to 500 DOM nodes allocates hundreds of megabytes of GPU memory, causing blurry text re-rasterization and mobile Safari tab crashes!
2. Rule:
- Use `will-change` sparingly as a **last resort**, only on 1–3 actively animating elements (like an open drawer), or toggle it strictly during interaction and remove it after!""",
        r"""`will-change` promotes elements to separate GPU texture layers, consuming VRAM per element and hurting rasterization quality if overused.

Apply it only to a single actively animated element when profiling proves a real repaint bottleneck:

```css
/* Good: targeted only on the single sliding drawer when active */
.drawer[data-animating="true"] {
  will-change: transform;
}
```""",
    ),

    # ==================== 10 PHP 8.3 PRODUCTION BUG HUNTS & PATTERNS ====================
    (
        "php-cur-001", "PHP", "bug_hunt", ["PHP-8.3", "strict-comparison", "type-juggling", "security"], False,
        "Explain why `md5($a) == md5($b)` or `'0e1234' == '0e9999'` is a classic PHP authentication bypass bug and show the exact strict/constant-time fix.",
        r"""1. PHP Loose Comparison (`==`) Type-Juggling Exploit:
- In PHP, `==` compares numeric-looking strings like `"0e462097431906509019562988736854"` and `"0e830400451993494058024219903391"` as scientific notation `0 * 10^... == 0`, returning **`true`**!
2. Fix:
- ALWAYS use **`===`** for value equality, and **`hash_equals($expected, $actual)`** for cryptographic hashes/tokens, plus `declare(strict_types=1);`!""",
        r"""Loose `==` treats `"0e..."` hashes as numeric `0.0 == 0.0` (`true`). Always use `hash_equals()` for MACs/hashes and `===` everywhere else:

```php
<?php

declare(strict_types=1);

function verifyTokenDigest(string $expectedHex, string $providedHex): bool
{
    return $expectedHex !== '' && hash_equals($expectedHex, $providedHex);
}
```""",
    ),
    (
        "php-cur-002", "PHP", "bug_hunt", ["PHP-8.3", "PDO", "EMULATE_PREPARES", "SQLi"], False,
        "Why must production PHP PDO connections explicitly set `PDO::ATTR_EMULATE_PREPARES => false` and `PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION` on MySQL 8?",
        r"""1. Why PDO Defaults Are Suboptimal for MySQL:
- With `ATTR_EMULATE_PREPARES => true` (the legacy default!), PDO interpolates parameters client-side into SQL strings (vulnerable to obscure charset/quoting edge cases AND returns integers/floats as strings!).
- Disabling emulation sends genuine native MySQL prepared statements, preserves native integer/float PHP types, and enforces strict `utf8mb4` charset in the DSN (`charset=utf8mb4`)!""",
        r"""```php
<?php

declare(strict_types=1);

function createMysqlPdo(string $host, string $db, string $user, string $pass): PDO
{
    $dsn = "mysql:host={$host};dbname={$db};charset=utf8mb4";
    return new PDO($dsn, $user, $pass, [
        PDO::ATTR_ERRMODE            => PDO::ERRMODE_EXCEPTION,
        PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC,
        PDO::ATTR_EMULATE_PREPARES   => false,
    ]);
}
```""",
    ),
    (
        "php-cur-003", "PHP", "security_audit", ["PHP-8.3", "sessions", "session-fixation", "cookies"], False,
        "Show the hardened PHP 8.3 login session setup defending against Session Fixation, XSS cookie theft, and CSRF.",
        r"""1. PHP Session Hardening Checklist:
- Set cookie params BEFORE `session_start()`: `httponly: true`, `secure: true`, `samesite: 'Lax'`, `use_strict_mode = 1`!
- Immediately upon successful login/privilege elevation, call **`session_regenerate_id(true)`** to destroy the pre-login session ID and defeat Session Fixation!""",
        r"""```php
<?php

declare(strict_types=1);

function startHardenedSession(): void
{
    ini_set('session.use_strict_mode', '1');
    ini_set('session.use_only_cookies', '1');
    session_set_cookie_params([
        'lifetime' => 0,
        'path'     => '/',
        'secure'   => true,
        'httponly' => true,
        'samesite' => 'Lax',
    ]);
    session_start();
}

function onLoginSuccess(int $userId): void
{
    session_regenerate_id(true); // Defeats session fixation
    $_SESSION['uid'] = $userId;
    $_SESSION['login_at'] = time();
}
```""",
    ),
    (
        "php-cur-004", "PHP", "bug_hunt", ["PHP-8.3", "json_decode", "JSON_THROW_ON_ERROR"], False,
        "Fix silent JSON decoding failures in PHP where `json_decode($raw, true)` returns `null` without throwing an error on malformed JSON.",
        r"""1. Silent `json_decode` Failure Trap:
- By default, `json_decode("{bad", true)` silently returns `null` (indistinguishable from valid JSON `"null"` unless you check `json_last_error()`!).
- Always pass `flags: JSON_THROW_ON_ERROR` (and a strict recursion `depth: 64`) on BOTH `json_decode` and `json_encode`!""",
        r"""```php
<?php

declare(strict_types=1);

/** @return array<string, mixed> */
function decodeJsonObject(string $raw): array
{
    $decoded = json_decode($raw, associative: true, depth: 64, flags: JSON_THROW_ON_ERROR);
    if (!is_array($decoded) || array_is_list($decoded)) {
        throw new InvalidArgumentException('Expected a JSON object.');
    }
    return $decoded;
}
```""",
    ),
    (
        "php-cur-005", "PHP", "security_audit", ["PHP-8.3", "unserialize", "RCE", "JSON"], False,
        "Why is calling PHP `unserialize($untrustedInput)` a critical Remote Code Execution (POP chain) vulnerability, and what should replace it?",
        r"""1. PHP Object Injection (POP Chains):
- `unserialize()` instantiates arbitrary classes and fires `__wakeup()` / `__destruct()` gadgets present anywhere in `vendor/` (Composer packages!), leading directly to RCE!
- Replace with `json_decode(..., JSON_THROW_ON_ERROR)` for all external/cookie/cache data; if legacy serialized data MUST be read, pass `['allowed_classes' => false]`!""",
        r"""Never pass untrusted input to `unserialize()` — Composer dependency magic methods (`__destruct`/`__wakeup`) form RCE gadget chains.

Use `json_decode(..., flags: JSON_THROW_ON_ERROR)` instead. For strictly legacy serialized payloads where migration is pending, disable object instantiation:

```php
<?php

declare(strict_types=1);

$safeLegacy = unserialize($legacyBlob, ['allowed_classes' => false]);
```""",
    ),
    (
        "php-cur-006", "PHP", "feature_engineering", ["PHP-8.3", "upload", "finfo", "image-validation"], False,
        "Validate an uploaded PNG/JPEG avatar in PHP 8.3 safely without trusting `$_FILES['avatar']['type']` or the original filename extension.",
        r"""1. File Upload Security Rules:
- `$_FILES['file']['type']` comes straight from the attacker's HTTP header and is trivially spoofed!
- Inspect real magic bytes on disk via `new finfo(FILEINFO_MIME_TYPE)`, enforce `UPLOAD_ERR_OK` + byte-size cap, allowlist exact MIME -> safe extension (`image/png` -> `.png`), and generate a random UUID/hex filename outside webroot!""",
        r"""```php
<?php

declare(strict_types=1);

function validateAvatarUpload(array $file, int $maxBytes = 2_097_152): string
{
    if (($file['error'] ?? UPLOAD_ERR_NO_FILE) !== UPLOAD_ERR_OK) {
        throw new RuntimeException('Upload failed.');
    }
    $tmp = (string) ($file['tmp_name'] ?? '');
    if ($tmp === '' || !is_uploaded_file($tmp) || filesize($tmp) > $maxBytes) {
        throw new RuntimeException('Invalid or oversized upload.');
    }
    $mime = (new finfo(FILEINFO_MIME_TYPE))->file($tmp);
    $ext = match ($mime) {
        'image/jpeg' => 'jpg',
        'image/png'  => 'png',
        'image/webp' => 'webp',
        default      => throw new RuntimeException('Unsupported image MIME type.'),
    };
    return bin2hex(random_bytes(16)) . '.' . $ext;
}
```""",
    ),
    (
        "php-cur-007", "PHP", "feature_engineering", ["PHP-8.3", "mbstring", "UTF-8", "strings"], False,
        "Fix UTF-8 corruption when truncating user bios in PHP (`substr($bio, 0, 100)` slicing mid-character on emoji/Arabic/Urdu) using `mb_strlen` and `mb_strimwidth`.",
        r"""1. Byte vs Character Truncation in PHP:
- `substr()` slices raw bytes, splitting multi-byte UTF-8 glyphs into invalid `` replacement bytes (which can even break `json_encode()`!)!
- Always use `mb_strlen($s, 'UTF-8')` and `mb_substr($s, 0, $max, 'UTF-8')`!""",
        r"""```php
<?php

declare(strict_types=1);

function truncateUtf8(string $text, int $maxChars, string $ellipsis = '…'): string
{
    if ($maxChars < 1) {
        return '';
    }
    if (mb_strlen($text, 'UTF-8') <= $maxChars) {
        return $text;
    }
    $cut = max(1, $maxChars - mb_strlen($ellipsis, 'UTF-8'));
    return rtrim(mb_substr($text, 0, $cut, 'UTF-8')) . $ellipsis;
}
```""",
    ),
    (
        "php-cur-008", "PHP", "feature_engineering", ["PHP-8.3", "Generator", "streaming", "PDO"], False,
        "Stream 1,000,000 rows from MySQL in PHP 8.3 using a `Generator` and unbuffered queries (`PDO::MYSQL_ATTR_USE_BUFFERED_QUERY => false`) with constant `O(1)` memory usage.",
        r"""1. Avoiding PHP `Allowed memory size exhausted` on Exports:
- `fetchAll()` loads all 1M rows into PHP arrays (~600 MB RAM!), crashing the worker!
- Yielding one row at a time from a `Generator` over an unbuffered PDO connection processes millions of rows in ~2 MB RAM!""",
        r"""```php
<?php

declare(strict_types=1);

/** @return Generator<int, array<string, mixed>> */
function streamPaidOrders(PDO $unbufferedPdo, string $sinceUtc): Generator
{
    $stmt = $unbufferedPdo->prepare(
        'SELECT id, user_id, total_cents, created_at FROM orders WHERE status = :s AND created_at >= :since'
    );
    $stmt->execute([':s' => 'paid', ':since' => $sinceUtc]);
    while (($row = $stmt->fetch(PDO::FETCH_ASSOC)) !== false) {
        yield $row;
    }
}
```""",
    ),
    (
        "php-cur-009", "PHP", "feature_engineering", ["PHP-8.3", "typed-class-constants", "enums"], False,
        "Use PHP 8.3's typed class constants and backed `enum` methods to model order state transitions cleanly without magic strings.",
        r"""1. PHP 8.3 Type Safety:
- PHP 8.3 added explicit type declarations on class/interface constants (`public const int MAX_RETRIES = 3;`), catching subclass type mismatches at compile time!
- Putting `canTransitionTo(self $next): bool` directly on a Backed Enum keeps state-machine rules centralized and exhaustive via `match`!""",
        r"""```php
<?php

declare(strict_types=1);

enum OrderState: string
{
    public const int MAX_ITEMS = 100;

    case Pending = 'pending';
    case Paid = 'paid';
    case Shipped = 'shipped';
    case Canceled = 'canceled';

    public function canTransitionTo(self $next): bool
    {
        return match ($this) {
            self::Pending  => in_array($next, [self::Paid, self::Canceled], true),
            self::Paid     => in_array($next, [self::Shipped, self::Canceled], true),
            self::Shipped, self::Canceled => false,
        };
    }
}
```""",
    ),
    (
        "php-cur-010", "PHP", "security_audit", ["PHP-8.3", "XSS", "htmlspecialchars", "ENT_QUOTES"], True,
        "Write a safe HTML output escaper in PHP 8.3 using `htmlspecialchars($s, ENT_QUOTES | ENT_SUBSTITUTE | ENT_HTML5, 'UTF-8')` and explain why bare `htmlspecialchars($s)` is unsafe inside single-quoted attributes.",
        r"""1. PHP `htmlspecialchars` Flags:
- Always include `ENT_QUOTES | ENT_SUBSTITUTE | ENT_HTML5` and `'UTF-8'` so BOTH `"` and `'` are escaped and invalid UTF-8 byte sequences are safely substituted rather than returning an empty string!""",
        r"""```php
<?php

declare(strict_types=1);

function e(string $value): string
{
    return htmlspecialchars($value, ENT_QUOTES | ENT_SUBSTITUTE | ENT_HTML5, 'UTF-8');
}
```

Use `e($val)` for every untrusted string rendered into HTML text or quoted attributes; for inline JSON inside `<script>`, use `json_encode($data, JSON_HEX_TAG | JSON_HEX_AMP | JSON_HEX_APOS | JSON_HEX_QUOT | JSON_THROW_ON_ERROR)`.""",
    ),

    # ==================== 10 MYSQL 8 PRODUCTION BUG HUNTS & OPTIMIZATIONS ====================
    (
        "sql-cur-001", "MySQL", "bug_hunt", ["MySQL-8", "sargable", "index-usage", "DATE"], False,
        "Why does `WHERE YEAR(created_at) = 2026 AND MONTH(created_at) = 12` ignore the B+Tree index on `created_at` in MySQL 8, and what is the sargable rewrite?",
        r"""1. Non-Sargable Function Wrap Trap:
- Wrapping an indexed column in `YEAR(created_at)` or `DATE(created_at)` prevents InnoDB from doing an index range seek — forcing a full index/table scan!
- Rewrite as a half-open range **`created_at >= '2026-12-01 00:00:00' AND created_at < '2027-01-01 00:00:00'`** so InnoDB executes an instant B+Tree range scan AND handles `DATETIME(6)` microseconds cleanly without `23:59:59` edge-case drops!""",
        r"""```sql
-- Sargable half-open range (uses B+Tree index on created_at and includes fractional microseconds):
SELECT id, customer_id, total_cents
FROM orders
WHERE created_at >= '2026-12-01 00:00:00'
  AND created_at <  '2027-01-01 00:00:00';
```""",
    ),
    (
        "sql-cur-002", "MySQL", "bug_hunt", ["MySQL-8", "NULL", "NOT-IN", "NOT-EXISTS"], False,
        "Explain why `SELECT * FROM users WHERE id NOT IN (SELECT user_id FROM banned)` silently returns ZERO rows whenever `banned.user_id` contains even a single `NULL`, and write the safe `NOT EXISTS` rewrite.",
        r"""1. SQL Three-Valued Logic (`UNKNOWN`) Trap:
- `5 NOT IN (1, 2, NULL)` expands to `5 <> 1 AND 5 <> 2 AND 5 <> NULL` -> `TRUE AND TRUE AND UNKNOWN` -> **`UNKNOWN`** (filtered out by `WHERE`!), returning 0 rows!
- Always use **`NOT EXISTS`** (anti-join!) which handles `NULL` safely and allows InnoDB to short-circuit on the first match!""",
        r"""```sql
SELECT u.id, u.email
FROM users AS u
WHERE NOT EXISTS (
  SELECT 1
  FROM banned AS b
  WHERE b.user_id = u.id
);
```

`NOT EXISTS` is immune to `NULL` values in `banned.user_id` and executes cleanly as an InnoDB anti-join using an index on `banned(user_id)`.""",
    ),
    (
        "sql-cur-003", "MySQL", "bug_hunt", ["MySQL-8", "utf8mb4", "utf8mb3", "emoji"], False,
        "Why does MySQL's legacy `utf8` (`utf8mb3`) charset fail with `Incorrect string value` on 4-byte emoji and many CJK characters, and what exact charset/collation should every MySQL 8 table use?",
        r"""1. MySQL `utf8` Historical Quirk:
- MySQL's `utf8` is an alias for `utf8mb3` (max 3 bytes per character), which CANNOT store 4-byte Unicode characters (emoji, math symbols, historic scripts)!
- Always declare `DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci` on databases/tables AND `charset=utf8mb4` on client connections!""",
        r"""```sql
CREATE DATABASE app_prod
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_0900_ai_ci;
```

Always use **`utf8mb4`** (true 4-byte UTF-8) rather than `utf8`/`utf8mb3` so emoji and full Unicode characters store without truncation or error 1366.""",
    ),
    (
        "sql-cur-004", "MySQL", "bug_hunt", ["MySQL-8", "OFFSET-pagination", "keyset-pagination"], False,
        "Why does `ORDER BY created_at DESC LIMIT 20 OFFSET 200000` slow to a crawl in MySQL 8, and how do you rewrite it with O(log N) keyset (cursor) pagination?",
        r"""1. Deep `OFFSET` Performance Cliff:
- `OFFSET 200000 LIMIT 20` forces InnoDB to scan and discard 200,020 rows before returning 20!
- **Keyset Pagination**: Pass the last row's `(created_at, id)` as a tuple cursor: `WHERE (created_at, id) < (?, ?) ORDER BY created_at DESC, id DESC LIMIT 20` — jumps directly via B+Tree index `(created_at DESC, id DESC)` in constant ~1ms even on page 10,000!""",
        r"""```sql
-- Composite index: INDEX idx_posts_created_id (created_at DESC, id DESC)
SELECT id, title, created_at
FROM posts
WHERE (created_at, id) < (?, ?)
ORDER BY created_at DESC, id DESC
LIMIT 20;
```

Keyset pagination stays `O(log N)` at any page depth and eliminates duplicate/skipped rows when new posts arrive mid-scroll.""",
    ),
    (
        "sql-cur-005", "MySQL", "bug_hunt", ["MySQL-8", "COUNT", "NULL", "LEFT-JOIN"], False,
        "Fix a subtle reporting bug where `SELECT u.id, COUNT(*) FROM users u LEFT JOIN orders o ON o.user_id = u.id GROUP BY u.id` reports `1` order for users who actually have `0` orders.",
        r"""1. `COUNT(*)` vs `COUNT(o.id)` on `LEFT JOIN`:
- `LEFT JOIN` produces 1 row with `o.id = NULL` for users with zero orders; `COUNT(*)` counts NULL rows -> returning `1` instead of `0`!
- Count a non-nullable right-table column (**`COUNT(o.id)`**) so NULL rows evaluate to `0`!""",
        r"""```sql
SELECT
  u.id,
  u.email,
  COUNT(o.id) AS order_count,
  COALESCE(SUM(o.total_cents), 0) AS lifetime_cents
FROM users AS u
LEFT JOIN orders AS o
  ON o.user_id = u.id
GROUP BY u.id, u.email;
```""",
    ),
    (
        "sql-cur-006", "MySQL", "optimization", ["MySQL-8", "SKIP-LOCKED", "job-queue", "concurrency"], False,
        "Write a MySQL 8 multi-worker queue claim query using `FOR UPDATE SKIP LOCKED` so 20 concurrent workers never claim the same job or block waiting on each other's row locks.",
        r"""1. High-Throughput MySQL 8 Job Queue:
- Plain `FOR UPDATE` blocks worker 2 until worker 1 commits!
- **`FOR UPDATE SKIP LOCKED`** tells InnoDB to skip already-locked rows immediately and hand worker 2 the next available `pending` job in sub-millisecond time!""",
        r"""```sql
-- Inside a short transaction (index on (status, run_at, id)):
SELECT id, job_type, payload
FROM jobs
WHERE status = 'pending'
  AND run_at <= UTC_TIMESTAMP(6)
ORDER BY run_at ASC, id ASC
LIMIT 1
FOR UPDATE SKIP LOCKED;
-- Then UPDATE jobs SET status = 'running', locked_at = UTC_TIMESTAMP(6) WHERE id = ?; COMMIT;
```""",
    ),
    (
        "sql-cur-007", "MySQL", "architecture", ["MySQL-8", "UUIDv7", "BINARY16", "InnoDB-clustering"], False,
        "Why do random UUIDv4 primary keys (`CHAR(36)`) fragment InnoDB clustered indexes and kill write throughput, and how do you fix this in MySQL 8 with `BINARY(16)` + time-ordered UUIDv7 / `UUID_TO_BIN(uuid, 1)`?",
        r"""1. InnoDB Clustered Index Fragmentation:
- Random UUIDv4 inserts scatter randomly across B+Tree leaf pages, causing 50% page splits, double buffer-pool footprint, AND bloating EVERY secondary index (because every secondary index stores the full PK)!
- Store **time-ordered UUIDv7** (or `UUID_TO_BIN(UUID(), 1)`) in **`BINARY(16)`** (16 bytes instead of 36-byte `CHAR(36)`!) for sequential append-only B+Tree inserts!""",
        r"""```sql
CREATE TABLE events (
  id         BINARY(16) NOT NULL, -- Store time-ordered UUIDv7 or UUID_TO_BIN(uuid, 1)
  tenant_id  BIGINT UNSIGNED NOT NULL,
  payload    JSON NOT NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY (id),
  KEY idx_events_tenant_created (tenant_id, created_at DESC)
) ENGINE=InnoDB;

-- Read back formatted UUID string cleanly:
SELECT BIN_TO_UUID(id, 1) AS event_uuid, created_at FROM events LIMIT 10;
```""",
    ),
    (
        "sql-cur-008", "MySQL", "bug_hunt", ["MySQL-8", "ONLY_FULL_GROUP_BY", "ANY_VALUE", "SQL-mode"], False,
        "Explain why MySQL 8 rejects `SELECT user_id, email, MAX(total_cents) FROM orders GROUP BY user_id` under `ONLY_FULL_GROUP_BY`, and show the right way to return the full highest-value order row.",
        r"""1. Why `ONLY_FULL_GROUP_BY` Saves You From Silent Bugs:
- Legacy MySQL silently returned a random indeterminate `email`/`order_id` from a DIFFERENT row than the `MAX(total_cents)` row!
- To fetch columns from the exact row achieving `MAX(total_cents)`, use a window function (`ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY total_cents DESC, id DESC)`) rather than disabling `ONLY_FULL_GROUP_BY`!""",
        r"""```sql
WITH ranked AS (
  SELECT
    id,
    user_id,
    total_cents,
    created_at,
    ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY total_cents DESC, id DESC) AS rn
  FROM orders
)
SELECT id, user_id, total_cents, created_at
FROM ranked
WHERE rn = 1;
```""",
    ),
    (
        "sql-cur-009", "MySQL", "optimization", ["MySQL-8", "type-mismatch", "implicit-cast", "index"], False,
        "Why does `WHERE phone = 5551234` (unquoted integer) on an indexed `phone VARCHAR(20)` column trigger a full table scan in MySQL 8?",
        r"""1. Implicit String-to-Float Conversion Trap:
- Comparing a `VARCHAR` column to an integer literal converts EVERY row's `phone` string to `DOUBLE`, disabling the B+Tree index AND risking false matches (`'00123' = 123`, `'123abc' = 123`)!
- Always bind string parameters matching the exact column type (`WHERE phone = '5551234'`)!""",
        r"""Comparing `VARCHAR` against an unquoted integer forces MySQL to cast every row to `DOUBLE`, preventing index seeks and matching malformed prefixes like `'5551234x'`.

Always bind matching string types:

```sql
SELECT id, name
FROM customers
WHERE phone = '5551234'; -- Uses B+Tree index on phone
```""",
    ),
    (
        "sql-cur-010", "MySQL", "feature_engineering", ["MySQL-8", "CHECK-constraint", "DECIMAL", "schema"], True,
        "Design a strict MySQL 8 `payments` table schema using enforced `CHECK` constraints (actually enforced in MySQL 8.0.16+!), `BIGINT` integer minor units, and `ENUM`/lookup integrity.",
        r"""1. MySQL 8.0.16+ Enforced `CHECK` Constraints:
- Earlier MySQL 5.7 silently parsed and IGNORED `CHECK` constraints — MySQL 8.0.16+ genuinely enforces them!
- Enforce `amount_cents > 0`, `refunded_cents >= 0 AND refunded_cents <= amount_cents`, and `CHAR(3)` ISO currency codes right at the storage engine boundary!""",
        r"""```sql
CREATE TABLE payments (
  id              BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  order_id        BIGINT UNSIGNED NOT NULL,
  currency        CHAR(3) NOT NULL,
  amount_cents    BIGINT UNSIGNED NOT NULL,
  refunded_cents  BIGINT UNSIGNED NOT NULL DEFAULT 0,
  status          ENUM('authorized', 'captured', 'refunded', 'failed') NOT NULL,
  created_at      DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY (id),
  KEY idx_payments_order (order_id),
  CONSTRAINT chk_payments_amount_pos CHECK (amount_cents > 0),
  CONSTRAINT chk_payments_refund_bounds CHECK (refunded_cents <= amount_cents)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
```""",
    ),

    # ==================== 10 C# (.NET 8) & 10 UNITY 6000 BUG HUNTS ====================
    (
        "cs-cur-001", "C#", "bug_hunt", ["C#-12", "async-void", "exceptions", "crash"], False,
        "Why is `async void ProcessOrderAsync()` dangerous in C# (outside top-level UI event handlers), and what should replace it?",
        r"""1. Why `async void` Crashes Processes:
- Callers cannot `await` an `async void` method, cannot know when it finishes, and any unhandled exception thrown inside it bypasses `try/catch` and crashes the entire .NET process!
- Always return **`Task`** (or **`ValueTask`**) from async methods, reserving `async void` strictly for UI event handlers wrapped in top-level `try/catch`!""",
        r"""```csharp
using System;
using System.Threading;
using System.Threading.Tasks;

public sealed class OrderProcessor
{
    // Return Task so callers can await completion and catch exceptions cleanly:
    public async Task ProcessOrderAsync(long orderId, CancellationToken ct = default)
    {
        await Task.Delay(10, ct).ConfigureAwait(false);
    }
}
```""",
    ),
    (
        "cs-cur-002", "C#", "bug_hunt", ["C#-12", "LINQ", "multiple-enumeration", "IEnumerable"], False,
        "Fix a subtle LINQ multiple-enumeration bug where calling `items.Any()` followed by `items.Count()` and `foreach (var x in items)` executes an expensive database/generator query three times.",
        r"""1. Deferred Execution Pitfall:
- `IEnumerable<T>` represents a lazy query pipeline, NOT a materialized collection! Enumerating it 3 times runs side effects or SQL queries 3 times!
- Accept `IReadOnlyCollection<T>` / `IReadOnlyList<T>` in method signatures OR materialize once at entry via `items as IReadOnlyList<T> ?? items.ToList()`!""",
        r"""```csharp
using System;
using System.Collections.Generic;
using System.Linq;

public static class BatchSummary
{
    public static (int Count, int Sum) Summarize(IEnumerable<int> source)
    {
        IReadOnlyList<int> list = source as IReadOnlyList<int> ?? source.ToList();
        if (list.Count == 0) return (0, 0);
        int sum = 0;
        for (int i = 0; i < list.Count; i++) sum += list[i];
        return (list.Count, sum);
    }
}
```""",
    ),
    (
        "cs-cur-003", "C#", "bug_hunt", ["C#-12", "StringComparison", "Turkish-I", "Ordinal"], False,
        "Explain the famous 'Turkish-I' bug (`\"FILE\".ToLower() == \"file\"` failing in `tr-TR` culture) and write culture-invariant string comparisons in C#.",
        r"""1. Culture-Sensitive Case Bug:
- In Turkish (`tr-TR`), `'I'.ToLower()` produces dotless `'ı'` (U+0131), NOT `'i'` — breaking protocol header/command checks like `"FILE".ToLower() == "file"`!
- ALWAYS compare programmatic identifiers, headers, URLs, and keys with **`StringComparison.Ordinal`** or **`StringComparison.OrdinalIgnoreCase`** (faster AND zero temporary lowercase string allocations!)!""",
        r"""```csharp
using System;

public static class HeaderChecks
{
    public static bool IsJsonContentType(string? contentType)
        => contentType is not null
        && contentType.StartsWith("application/json", StringComparison.OrdinalIgnoreCase);
}
```""",
    ),
    (
        "cs-cur-004", "C#", "bug_hunt", ["C#-12", "StringBuilder", "string-concat", "allocation"], False,
        "Replace an `O(N^2)` loop doing `result += line + \"\\n\";` in C# with a pre-sized `StringBuilder` (or `string.Join`) to eliminate quadratic Gen2 LOH string allocations.",
        r"""1. Quadratic String Allocation Cost:
- `string` is immutable in .NET; concatenating 5,000 strings with `+=` copies `1 + 2 + ... + 5000 = 12.5M` characters and floods the Large Object Heap!
- Use `string.Join('\n', lines)` or a pre-sized `new StringBuilder(estimatedCapacity)` for `O(N)` linear construction!""",
        r"""```csharp
using System.Collections.Generic;
using System.Text;

public static class CsvBuilder
{
    public static string BuildLines(IReadOnlyList<string> rows)
    {
        var sb = new StringBuilder(capacity: rows.Count * 32);
        for (int i = 0; i < rows.Count; i++)
        {
            if (i > 0) sb.Append('\n');
            sb.Append(rows[i]);
        }
        return sb.ToString();
    }
}
```""",
    ),
    (
        "cs-cur-005", "C#", "bug_hunt", ["C#-12", "ConcurrentDictionary", "GetOrAdd", "Lazy"], False,
        "Explain why `ConcurrentDictionary.GetOrAdd(key, k => ExpensiveInit(k))` can execute `ExpensiveInit` MULTIPLE times concurrently for the same key, and show the `Lazy<T>` fix.",
        r"""1. Subtle `ConcurrentDictionary.GetOrAdd` Concurrency Trap:
- `GetOrAdd`'s value factory runs **OUTSIDE** the internal bucket lock! Two threads hitting a cold key simultaneously BOTH run `ExpensiveInit(k)`, and one result is discarded (leaking an open socket/DB connection if disposable!)!
- Wrapping in `ConcurrentDictionary<string, Lazy<T>>` with `LazyThreadSafetyMode.ExecutionAndPublication` guarantees `ExpensiveInit` runs **EXACTLY ONCE** per key!""",
        r"""```csharp
using System;
using System.Collections.Concurrent;
using System.Threading;

public sealed class SingleInitCache<TKey, TVal> where TKey : notnull
{
    private readonly ConcurrentDictionary<TKey, Lazy<TVal>> _cache = new();

    public TVal GetOrCreateOnce(TKey key, Func<TKey, TVal> factory)
    {
        Lazy<TVal> lazy = _cache.GetOrAdd(
            key,
            static (k, fn) => new Lazy<TVal>(() => fn(k), LazyThreadSafetyMode.ExecutionAndPublication),
            factory);
        return lazy.Value;
    }
}
```""",
    ),
    (
        "u6-cur-001", "C# (Unity 6000)", "bug_hunt", ["Unity-6000", "null-coalescing", "UnityEngine.Object"], False,
        "Explain why C#'s `?.` and `??` null-coalescing operators behave unexpectedly on destroyed `UnityEngine.Object` references in Unity 6000, and show the safe explicit `if (obj != null)` check.",
        r"""1. Unity Native-Wrapper "Fake Null" Trap:
- Calling `Destroy(go)` destroys the native C++ object while the C# wrapper remains alive until GC!
- `UnityEngine.Object` overloads `==` / `!=` to return `true` for destroyed objects, BUT C#'s **`?.`** and **`??`** bypass overloaded operators and check raw CLR reference equality — throwing `MissingReferenceException` when accessing `destroyedObj?.transform`!
- Always use explicit `if (target != null)` (or `if (target)`) on `UnityEngine.Object` subclasses!""",
        r"""```csharp
using UnityEngine;

namespace Game.Core
{
    public sealed class SafeTargetTracker : MonoBehaviour
    {
        [SerializeField] private Transform target;

        public bool TryGetTargetPosition(out Vector3 position)
        {
            // Uses Unity's overloaded != operator (catches destroyed native objects safely):
            if (target != null)
            {
                position = target.position;
                return true;
            }
            position = Vector3.zero;
            return false;
        }
    }
}
```""",
    ),
    (
        "u6-cur-002", "C# (Unity 6000)", "bug_hunt", ["Unity-6000", "CompareTag", "zero-GC", "string"], False,
        "Why should Unity 6000 scripts ALWAYS use `other.CompareTag(\"Player\")` instead of `other.tag == \"Player\"` inside `OnTriggerEnter` / `Update`?",
        r"""1. Hidden GC Allocation in `.tag`:
- Reading `other.tag` marshals a brand-new managed `string` copy across the C++/C# boundary on EVERY call!
- `other.CompareTag("Player")` compares directly in native C++ with **ZERO GC allocation** AND logs a helpful error if the tag doesn't exist in TagManager!""",
        r"""```csharp
using UnityEngine;

namespace Game.Triggers
{
    public sealed class CheckpointTrigger : MonoBehaviour
    {
        private void OnTriggerEnter(Collider other)
        {
            // Zero-GC native tag comparison (never use other.tag == "Player"):
            if (other.CompareTag("Player"))
            {
                Debug.Log("Checkpoint reached!");
            }
        }
    }
}
```""",
    ),
    (
        "u6-cur-003", "C# (Unity 6000)", "bug_hunt", ["Unity-6000", "sqrMagnitude", "distance", "optimization"], False,
        "Replace `Vector3.Distance(a, b) < range` inside a hot Unity 6000 AI loop with squared distance (`sqrMagnitude`) to eliminate expensive `Mathf.Sqrt` calls.",
        r"""1. Avoiding `Mathf.Sqrt` in Tight Loops:
- `Vector3.Distance(a, b)` computes `Mathf.Sqrt((a - b).sqrMagnitude)`!
- Comparing `(a - b).sqrMagnitude <= range * range` gives the exact same boolean result with zero square roots!""",
        r"""```csharp
using UnityEngine;

namespace Game.Math
{
    public static class RangeChecks
    {
        public static bool IsWithinRange(Vector3 a, Vector3 b, float range)
        {
            Vector3 diff = a - b;
            return diff.sqrMagnitude <= range * range;
        }
    }
}
```""",
    ),
    (
        "u6-cur-004", "C# (Unity 6000)", "bug_hunt", ["Unity-6000", "Camera-main", "Update", "caching"], False,
        "Why should Unity 6000 components cache `GetComponent<T>()` and `Camera.main` in `Awake()` (and use `TryGetComponent`) rather than calling them inside `Update()`?",
        r"""1. Unity Component Lookup Cost:
- Repeatedly calling `GetComponent<T>()` inside `Update()` across 200 actors wastes main-thread CPU walking native component arrays; `TryGetComponent<T>(out var comp)` also avoids allocating dummy Editor warning strings when a component is absent!
- Cache owned components once in `Awake()`!""",
        r"""```csharp
using UnityEngine;

namespace Game.UI
{
    public sealed class WorldBillboard : MonoBehaviour
    {
        private Transform _camTransform;

        private void Awake()
        {
            Camera cam = Camera.main;
            if (cam != null) _camTransform = cam.transform;
        }

        private void LateUpdate()
        {
            if (_camTransform != null)
                transform.forward = _camTransform.forward;
        }
    }
}
```""",
    ),
    (
        "u6-cur-005", "C# (Unity 6000)", "bug_hunt", ["Unity-6000", "FixedUpdate", "Time.deltaTime", "physics"], True,
        "Explain the difference between `Update`, `FixedUpdate`, and `LateUpdate` in Unity 6000, and why camera follow belongs in `LateUpdate` while `Rigidbody.AddForce` belongs in `FixedUpdate`.",
        r"""1. Unity 6000 Execution Order Invariants:
- **`Update()`**: Variable frame rate — read player input, timers, UI, non-physics animations (`Time.deltaTime`).
- **`FixedUpdate()`**: Fixed physics step (default `0.02s` / 50 Hz) — apply `Rigidbody.linearVelocity` / `AddForce` (`Time.fixedDeltaTime`).
- **`LateUpdate()`**: Runs AFTER all `Update()` movement finishes — position follow-cameras here so the camera never trails 1 frame behind the player (zero camera jitter!)!""",
        r"""- **`Update()`**: Sample player inputs & UI state (variable framerate, `Time.deltaTime`).
- **`FixedUpdate()`**: Mutate `Rigidbody.linearVelocity` / `AddForce` (deterministic fixed step, `Time.fixedDeltaTime`).
- **`LateUpdate()`**: Update follow-cameras after player transforms finish moving for the frame to eliminate 1-frame camera jitter.

```csharp
using UnityEngine;

namespace Game.CameraSystem
{
    public sealed class SmoothFollowCamera : MonoBehaviour
    {
        [SerializeField] private Transform target;
        [SerializeField] private Vector3 offset = new(0f, 6f, -9f);
        [SerializeField] private float sharpness = 10f;

        private void LateUpdate()
        {
            if (target == null) return;
            // Frame-rate independent exponential damping:
            float t = 1f - Mathf.Exp(-sharpness * Time.deltaTime);
            transform.position = Vector3.Lerp(transform.position, target.position + offset, t);
        }
    }
}
```""",
    ),

    # ==================== 10 ANTI-HALLUCINATION & FACT-CHECKING EXAMPLES ====================
    (
        "fact-cur-001", "Fact-Checking (Unity 6000)", "fact_checking", ["fact-checking", "Unity-6000", "API-verification"], False,
        "A colleague says: 'In Unity 6000 (Unity 6), just keep using `Rigidbody.velocity` and `Rigidbody.drag` — Unity never renamed them, and `MaterialPropertyBlock` makes the URP SRP Batcher faster.' Fact-check EVERY claim accurately.",
        r"""1. Fact-Checking Each Claim Against Unity 6000:
- Claim 1 (`Rigidbody.velocity` / `Rigidbody.drag` unchanged): **FALSE!** Unity 6000 renamed `Rigidbody.velocity` -> **`Rigidbody.linearVelocity`**, `Rigidbody.drag` -> **`Rigidbody.linearDamping`**, and `Rigidbody.angularDrag` -> **`Rigidbody.angularDamping`** (same for `Rigidbody2D`!).
- Claim 2 (`MaterialPropertyBlock` makes URP SRP Batcher faster): **FALSE — EXACT OPPOSITE!** In URP, assigning a `MaterialPropertyBlock` **BREAKS SRP Batcher compatibility** for that renderer!""",
        r"""Both claims are **incorrect** for Unity 6000 (Unity 6):

1. **Physics API renames**: Unity 6000 deprecated `Rigidbody.velocity`, `Rigidbody.drag`, and `Rigidbody.angularDrag` in favor of **`Rigidbody.linearVelocity`**, **`Rigidbody.linearDamping`**, and **`Rigidbody.angularDamping`** (and matching renames on `Rigidbody2D`).
2. **URP SRP Batcher**: Applying a `MaterialPropertyBlock` to a renderer **disables** SRP Batcher fast-path batching in URP rather than accelerating it. Use shared materials or SRP-Batcher-compatible per-instance material properties instead.""",
    ),
    (
        "fact-cur-002", "Fact-Checking (MySQL 8)", "fact_checking", ["fact-checking", "MySQL-8", "CHECK-constraint", "VALUES"], False,
        "Fact-check these two MySQL 8 statements: (1) 'MySQL 8 ignores `CHECK` constraints just like MySQL 5.7.' (2) 'In MySQL 8.4, `ON DUPLICATE KEY UPDATE col = VALUES(col)` is the recommended modern syntax.'",
        r"""1. Verifying MySQL 8.0 / 8.4 Facts:
- Statement 1: **FALSE!** Starting in **MySQL 8.0.16**, `CHECK` constraints are genuinely enforced by the server (only 5.7 and <= 8.0.15 parsed and ignored them!).
- Statement 2: **FALSE!** `VALUES(col)` inside `ON DUPLICATE KEY UPDATE` was **deprecated in MySQL 8.0.20**; the modern MySQL 8.0.20+/8.4 syntax uses a row alias: `INSERT INTO t ... VALUES (...) AS new ON DUPLICATE KEY UPDATE col = new.col`!""",
        r"""Both statements are **outdated/incorrect** for MySQL 8:

1. **`CHECK` constraints**: Enforced since **MySQL 8.0.16+** (they were only ignored in MySQL 5.7 and 8.0.0–8.0.15).
2. **`ON DUPLICATE KEY UPDATE`**: `VALUES(col)` was deprecated in **MySQL 8.0.20**. Use row-alias syntax instead:
   ```sql
   INSERT INTO items (sku, qty) VALUES ('A1', 5) AS new
   ON DUPLICATE KEY UPDATE qty = new.qty;
   ```""",
    ),
    (
        "fact-cur-003", "Fact-Checking (JavaScript)", "fact_checking", ["fact-checking", "JavaScript", "const", "immutability"], False,
        "A junior dev says: 'Declaring `const user = { role: \"guest\" }` makes the object deeply immutable in JavaScript, and `typeof null` returns `\"null\"`.' Fact-check both statements.",
        r"""1. Verifying ECMAScript Spec Facts:
- Claim 1 (`const` makes objects deeply immutable): **FALSE!** `const` only prevents **reassigning the variable binding** (`user = ...` throws `TypeError`); `user.role = 'admin'` STILL mutates the object! Even `Object.freeze(user)` is only shallow!
- Claim 2 (`typeof null === "null"`): **FALSE!** Due to a historic 1995 JS spec quirk preserved for web compatibility, **`typeof null === "object"`**! Always check `value === null` explicitly!""",
        r"""Both statements are **false** in JavaScript:

1. **`const` binding vs immutability**: `const` only forbids reassigning the variable (`user = ...`). Properties remain mutable (`user.role = 'admin'` succeeds). Use `Object.freeze()` (shallow) or recursive deep-freezing for runtime immutability.
2. **`typeof null`**: Returns **`"object"`**, not `"null"`. Always test `val === null` explicitly before checking `typeof val === 'object'`.""",
    ),
    (
        "fact-cur-004", "Fact-Checking (Python)", "fact_checking", ["fact-checking", "Python", "GIL", "threading", "IO-bound"], False,
        "Fact-check: 'Because of Python's GIL, `threading` can NEVER speed up network HTTP requests or disk I/O in Python 3.11, and `list.sort()` returns a new sorted list.'",
        r"""1. Verifying Python 3.11 Runtime Facts:
- Claim 1 (GIL blocks I/O concurrency in threads): **FALSE!** CPython **releases the GIL** during blocking OS I/O syscalls (sockets, file reads/writes, `time.sleep`, and many C extensions like NumPy/zlib), so `ThreadPoolExecutor` speeds up I/O-bound workloads dramatically! (The GIL limits CPU-bound pure-Python bytecode across threads.)
- Claim 2 (`list.sort()` returns a new list): **FALSE!** `list.sort()` sorts **in place** and returns **`None`**! `sorted(iterable)` returns a new list!""",
        r"""Both statements are **false**:

1. **GIL & I/O-bound threads**: CPython releases the GIL around blocking OS I/O (network sockets, disk I/O, `sleep`), so `threading` / `ThreadPoolExecutor` accelerates I/O-bound code significantly. Only CPU-bound pure-Python bytecode is serialized by the GIL (use `multiprocessing` or C/Rust extensions there).
2. **`list.sort()` return value**: Sorts **in place** and returns **`None`**. Use `sorted(items)` when you want a new sorted list.""",
    ),
    (
        "fact-cur-005", "Fact-Checking (C / C++)", "fact_checking", ["fact-checking", "C17", "C++20", "UB", "signed-overflow"], False,
        "Fact-check: 'In C17 and C++20, signed integer overflow (`INT_MAX + 1`) is guaranteed to wrap around cleanly to `INT_MIN` on two's-complement x86_64 CPUs.'",
        r"""1. Crucial ISO C17 / C++20 Specification Fact:
- **FALSE!** Even though C++20 mandated two's-complement representation for signed integers, **signed integer overflow remains Undefined Behavior** in BOTH ISO C17 and ISO C++20!
- Only **unsigned** arithmetic (`uint32_t`, `uint64_t`) is guaranteed to wrap modulo `2^N`! With `-O2`, GCC/Clang routinely assume signed overflow never occurs and eliminate buggy post-overflow checks like `if (x + 1 < x)`!""",
        r"""**False.** Although C++20 standardized two's-complement representation, **signed integer overflow (`INT_MAX + 1`) is still Undefined Behavior** in both ISO C17 and C++20.

- Only **unsigned** integers (`uint32_t`, `uint64_t`) have defined modulo-`2^N` wrap-around.
- Optimizing compilers (`-O2`) exploit signed-overflow UB to delete post-hoc checks like `if (a + b < a)`. Always check preconditions before adding (or use `__builtin_add_overflow` / C23 `<stdckdint.h>`).""",
    ),
    (
        "fact-cur-006", "Fact-Checking (HTML / Security)", "fact_checking", ["fact-checking", "HTTP", "localStorage", "JWT", "XSS"], False,
        "Fact-check: 'Storing JWT session tokens in `localStorage` is safer against XSS than `HttpOnly` cookies, and `SameSite=Lax` cookies stop XSS attacks.'",
        r"""1. Web Security Fact-Check:
- Claim 1 (`localStorage` safer against XSS): **FALSE — EXACT OPPOSITE!** Any XSS script on the page can immediately execute `localStorage.getItem('token')` and exfiltrate the JWT! An **`HttpOnly; Secure; SameSite=Lax`** cookie CANNOT be read by `document.cookie` JS!
- Claim 2 (`SameSite=Lax` stops XSS): **FALSE!** `SameSite=Lax` mitigates **CSRF** (cross-site request forgery), NOT XSS (same-origin injected JS)!""",
        r"""Both statements are **false**:

1. **`localStorage` vs `HttpOnly` cookies**: `localStorage` is fully readable by any injected JavaScript (vulnerable to token theft under XSS). An **`HttpOnly; Secure; SameSite=Lax`** session cookie is inaccessible to `document.cookie`.
2. **`SameSite=Lax` purpose**: Defends against **CSRF**, not XSS. Defend against XSS via strict output escaping (`textContent`) and a strong **Content-Security-Policy (CSP)**.""",
    ),
    (
        "fact-cur-007", "Fact-Checking (CSS)", "fact_checking", ["fact-checking", "CSS", "display-none", "accessibility"], False,
        "Fact-check: 'Setting `opacity: 0` hides an element from keyboard Tab navigation and screen readers identically to `display: none` or the HTML `hidden` attribute.'",
        r"""1. CSS Visibility vs Accessibility Tree Matrix:
- **`opacity: 0`**: Element remains **in layout**, remains **clickable**, remains **keyboard-focusable via Tab**, AND remains **announced by screen readers**!
- **`display: none`** / HTML **`hidden`** (or `visibility: hidden` for focus/a11y): Removes the element from Tab order and the accessibility tree!""",
        r"""**False.** `opacity: 0` only makes an element visually transparent — it still occupies layout space, receives pointer clicks, stays in keyboard `Tab` order, and is read aloud by screen readers.

- To hide from **everyone** (visual, keyboard, screen readers): use `hidden` or `display: none` (or `visibility: hidden` / `inert`).
- To hide **visually only** while keeping accessible to screen readers (e.g., skip links, icon button labels): use a `.sr-only` clip pattern.""",
    ),
    (
        "fact-cur-008", "Fact-Checking (PHP 8.3)", "fact_checking", ["fact-checking", "PHP-8.3", "password_hash", "bcrypt-truncation"], False,
        "Fact-check: 'PHP's `password_hash($pw, PASSWORD_BCRYPT)` hashes passwords of arbitrary length with no truncation limit, and `md5($pw . $salt)` is equally secure.'",
        r"""1. Cryptographic Fact-Check:
- Claim 1 (`PASSWORD_BCRYPT` no truncation limit): **FALSE!** Bcrypt silently **truncates passwords at 72 bytes**! (Prefer `PASSWORD_ARGON2ID` when available, or pre-check/reject >72-byte passwords cleanly!)
- Claim 2 (`md5($pw . $salt)` equally secure): **FALSE!** MD5 is a fast hash crackable at tens of billions of guesses/sec on a single GPU; password hashing MUST use a slow memory-hard KDF (`PASSWORD_ARGON2ID` / `PASSWORD_BCRYPT`) via `password_hash()` + `password_verify()`!""",
        r"""Both statements are **false**:

1. **Bcrypt 72-byte limit**: `PASSWORD_BCRYPT` silently truncates passwords after **72 bytes**. Prefer **`PASSWORD_ARGON2ID`** (when compiled into PHP) or enforce explicit length validation.
2. **MD5 vs KDF**: Salted MD5 is trivially brute-forced on GPUs at billions of hashes/sec. Always use `password_hash()` (`PASSWORD_ARGON2ID` / `PASSWORD_DEFAULT`) and `password_verify()`.""",
    ),
    (
        "fact-cur-009", "Fact-Checking (Node.js)", "fact_checking", ["fact-checking", "Node.js", "JSON.parse", "EventLoop"], False,
        "Fact-check: 'Because Node.js is asynchronous, parsing a 200 MB JSON string with `JSON.parse()` runs automatically on a background thread without blocking other HTTP requests.'",
        r"""1. Node.js Event Loop Execution Fact:
- **FALSE!** `JSON.parse()` is **100% synchronous JavaScript execution on the single main event-loop thread**!
- Parsing a 200 MB JSON string freezes the entire Node.js server (blocking ALL other HTTP requests and healthchecks!) for seconds! Use streaming parsers (NDJSON / SAX-style chunked streams) or offload heavy parsing to `worker_threads` + enforce strict HTTP body size limits!""",
        r"""**False.** `JSON.parse()` executes **synchronously on Node.js's single main event-loop thread**.

Parsing a 200 MB payload stalls every concurrent HTTP request and timer until parsing completes. Enforce strict request body limits (`maxBytes`), stream large feeds as **NDJSON**, or offload heavy CPU transforms to `node:worker_threads`.""",
    ),
    (
        "fact-cur-010", "Fact-Checking (C# / .NET 8)", "fact_checking", ["fact-checking", "C#-12", "struct", "GC", "heap"], True,
        "Fact-check: 'In C#, value types (`struct`) are ALWAYS allocated on the stack and never live on the GC heap.'",
        r"""1. Classic C# Memory-Model Misconception:
- **FALSE!** Stack vs heap is an implementation detail determined by **lifetime and containment**, NOT merely `struct` vs `class`!
- A `struct` lives on the **GC heap** whenever it is: (1) a field inside a `class`, (2) an element of a `T[]` array or `List<T>`, (3) boxed to `object` or an interface, or (4) captured by a lambda closure or `async` state machine!
- What `struct` actually guarantees is **value semantics** (inline containment with no separate object header indirection when stored inside arrays/classes!).""",
        r"""**False.** A C# `struct` guarantees **value semantics** (inline storage), NOT stack allocation.

A `struct` is stored on the **GC heap** whenever it is:
- a field of a `class`,
- an element of an array (`MyStruct[]`) or `List<MyStruct>`,
- boxed to `object` or an interface (e.g., `IDisposable`), or
- captured in a closure or `async` method state machine.""",
    ),
]

EXAMPLES: list[CodingExample] = [
    CodingExample(
        id=eid,
        domain=domain,
        task_type=ttype,
        difficulty="master",
        thinking_style="concise" if (len(thinking.strip()) < 350 or len(answer.strip()) < 320) else "medium",
        subtopics=subtopics,
        eval_split=is_eval,
        user_prompt=prompt,
        thinking=thinking,
        answer=answer,
    )
    for eid, domain, ttype, subtopics, is_eval, prompt, thinking, answer in _RAW
]
