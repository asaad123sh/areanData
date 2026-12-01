"""CSS3 Master-Class Deep-Thinking Examples."""

from builder.schema import CodingExample

EXAMPLES: list[CodingExample] = [
    CodingExample(
        id="css-001",
        domain="CSS",
        task_type="architecture",
        difficulty="master",
        subtopics=["grid", "subgrid", "container-queries", "minmax", "dvh"],
        user_prompt=(
            "Build a responsive SaaS dashboard layout with a collapsible sidebar, a main content "
            "area that never horizontally overflows when containing wide code blocks or tables, "
            "and a reusable metric card grid where card titles, body text, and footer actions "
            "align horizontally across rows while each card adapts to its own container width."
        ),
        thinking=r"""1. Deconstruct Requirements & Hidden Layout Traps:
- Collapsible sidebar + main content dashboard shell.
- Main area MUST NOT blow out horizontally when it holds a wide `<pre>` or `<table>`.
- Metric cards must:
  a) Align titles, body regions, and footer actions horizontally across siblings in the same row (even when one card has a 3-line title and its neighbor has a 1-line title!) -> **CSS Subgrid** (`grid-template-rows: subgrid`).
  b) Adapt layout internally based on the card's own allocated width (not the browser viewport!) -> **Container Queries** (`@container`).

2. Exhaustive CSS Edge-Case & Bug Audit:
- **Trap 1: The Infamous CSS Grid Blowout (`1fr` vs `minmax(0, 1fr)`)!**
  In CSS Grid, `1fr` actually means `minmax(auto, 1fr)`! When a grid child contains an unbreakable wide element (like `<pre>` with `white-space: pre` or a wide `<table>`), `auto` expands the minimum track size to the element's `min-content` width, blowing the entire dashboard past `100vw`!
  Fix: Use `minmax(0, 1fr)` on the main column track AND set `min-width: 0` (or `min-inline-size: 0`) on grid/flex items that wrap scrollable content!
- **Trap 2: `100vh` Mobile Browser Bar Cutoff!**
  On iOS Safari / mobile Chrome, `100vh` uses the *large* viewport height, pushing bottom navigation or footers underneath the browser address bar.
  Fix: Use `min-block-size: 100vh; min-block-size: 100dvh;` (progressive fallback to dynamic viewport height!).
- **Trap 3: `container-type: size` vs `container-type: inline-size`!**
  Never set `container-type: size` on a card wrapper unless you specify an explicit height—otherwise intrinsic height collapses to `0px`! Always use `container-type: inline-size`.
- **Trap 4: Subgrid + Container Query Interaction Trap!**
  WATCH OUT! Can the SAME element be both a subgrid item (`grid-row: span 3; display: grid; grid-template-rows: subgrid;`) AND a size container (`container-type: inline-size`)?
  Let's verify CSS Containment spec!
  `container-type: inline-size` enables `inline-size` containment and layout containment.
  - Subgrid on `grid-template-rows` participates in the **block** axis, whereas `inline-size` containment isolates the **inline** axis—HOWEVER, layout containment on a subgrid item can prevent subgrid inheritance in some engines/situations OR cause the card's own `@container` rule not to query itself (remember: a `@container` rule can NEVER style the container element itself, only its *descendants*!).
  - Cleanest, 100%-spec-guaranteed architecture:
    - Outer `.card-grid` defines responsive columns (`repeat(auto-fit, minmax(min(100%, 16rem), 1fr))`) and `grid-auto-rows` implicitly.
    - Wait: `min(100%, 16rem)` inside `minmax(...)` prevents overflow on tiny screens (< 256px) where a hard `minmax(16rem, 1fr)` would overflow!
    - Each `.metric-card` spans 3 row tracks (`grid-row: span 3; display: grid; grid-template-rows: subgrid;`) so header, body, and footer align across the row.
    - Put `container-type: inline-size` on `.metric-card` (Wait: if layout containment breaks subgrid on `.metric-card` in Firefox/Safari because `contain: layout` disables `subgrid`? YES!! CATCH THAT!! Per CSS Containment / CSS Grid Level 2, an element with `contain: layout` or `container-type: inline-size` establishes an independent formatting context, which **prevents it from acting as a subgrid** of its parent grid in browsers!).
    - HUGE CATCH! Let's verify how to get BOTH Subgrid row alignment AND Container Query responsiveness cleanly:
      - Option A: Put `container-type: inline-size` on `.card-grid` or each inner subgrid cell (e.g., `.metric-card__body { container-type: inline-size; }`)! Since every cell inside `.metric-card` has the exact same inline width as `.metric-card`, putting `container-type: inline-size; container-name: card-slot;` on `.metric-card__body` (or `.metric-card__header`) lets its children query the exact card width while `.metric-card` stays a true subgrid without layout containment!
      - Let's trace that!
        - `.card-grid` -> `display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 17rem), 1fr)); column-gap: 1.25rem; row-gap: 0.75rem;`
        - `.metric-card` -> `display: grid; grid-row: span 3; grid-template-rows: subgrid; row-gap: 0.5rem;` (Wait: subgrid inherits parent `row-gap` unless overridden! Overriding `row-gap: 0.5rem` inside `.metric-card` keeps card internals tighter than the outer row gap if desired, OR set outer `row-gap: 1.5rem` and card `row-gap: 0.5rem`—wait: in subgrid, the gap between card 1's footer and card 2's header on the next row comes from the *parent* grid's `row-gap`, while gaps *between* the 3 spanned rows come from the *subgrid*'s `row-gap`! That works cleanly!)
        - `.metric-card__body` -> `container-type: inline-size; container-name: metric-body;`
        - Inside `.metric-card__body`, `.metric-stats` switches from stacked 1-col to horizontal 2-col at `@container metric-body (inline-size >= 20rem)`.
- **Trap 5: Sidebar collapse without layout jank!**
  Use a custom property `--sidebar-width: 16rem;` on `.dashboard`, toggled to `4.5rem` via `[data-sidebar="collapsed"]` (and `1fr` stacked on narrow viewports).

3. Mental Dry-Run:
- Card A has a 3-line heading; Card B in the same row has a 1-line heading -> Subgrid stretches row track 1 to 3 lines for BOTH cards, so their bodies and footers align dead-level!
- Main column contains a 2000px-wide `<pre>` block -> `minmax(0, 1fr)` + `min-inline-size: 0` constrains the main area cleanly and only the `<pre>` scrolls horizontally.
- Sidebar collapses -> `.card-grid` gains width -> `.metric-card__body` container widens past `20rem` -> `.metric-stats` flips to 2-column layout automatically with zero viewport media queries needed for the cards!""",
        answer=r"""A subtle spec pitfall when combining **CSS Subgrid** and **Container Queries** is that `container-type: inline-size` applies layout containment, which disables `grid-template-rows: subgrid` if both are placed on the exact same element. Placing `subgrid` on the card and `container-type: inline-size` on the card's inner body slot solves both cleanly.

### Production CSS
```css
*,
*::before,
*::after {
  box-sizing: border-box;
}

/* 1. Dashboard Shell: dvh fallback + minmax(0, 1fr) prevents grid blowout */
.dashboard {
  --sidebar-width: 16rem;
  display: grid;
  grid-template-columns: var(--sidebar-width) minmax(0, 1fr);
  min-block-size: 100vh;
  min-block-size: 100dvh;
}

.dashboard[data-sidebar="collapsed"] {
  --sidebar-width: 4.5rem;
}

@media (max-width: 48rem) {
  .dashboard {
    grid-template-columns: minmax(0, 1fr);
  }
}

.dashboard__sidebar {
  border-inline-end: 1px solid #e5e7eb;
  padding: 1rem;
  min-inline-size: 0;
}

/* min-inline-size: 0 ensures wide tables/code blocks scroll locally instead of blowing out the page */
.dashboard__main {
  min-inline-size: 0;
  padding: clamp(1rem, 2.5vw, 2rem);
  display: grid;
  gap: 1.5rem;
  align-content: start;
}

.code-scroll {
  overflow-x: auto;
  max-inline-size: 100%;
}

/* 2. Responsive Card Grid: min(100%, 17rem) prevents overflow on very narrow screens */
.card-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 17rem), 1fr));
  column-gap: 1.25rem;
  row-gap: 1.5rem;
}

/*
  3. Subgrid Card: spans 3 implicit row tracks (header, body, footer) so all
  cards in the same visual row share identical header/body/footer baselines.
  Do NOT put container-type on this element or layout containment breaks subgrid.
*/
.metric-card {
  display: grid;
  grid-row: span 3;
  grid-template-rows: subgrid;
  row-gap: 0.75rem;
  padding: 1.25rem;
  border: 1px solid #d0d7de;
  border-radius: 12px;
  background: #ffffff;
  min-inline-size: 0;
}

.metric-card__header {
  margin: 0;
}

/* 4. Inner Container Query Host: inherits exact card width without breaking subgrid */
.metric-card__body {
  container-type: inline-size;
  container-name: metric-body;
  min-inline-size: 0;
}

.metric-stats {
  display: grid;
  grid-template-columns: 1fr;
  gap: 0.75rem;
}

/* Adapts purely to the card's own allocated width (e.g., when sidebar collapses) */
@container metric-body (inline-size >= 20rem) {
  .metric-stats {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    align-items: baseline;
  }
}

.metric-card__footer {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding-block-start: 0.75rem;
  border-block-start: 1px solid #f1f5f9;
}
```

### Companion HTML Structure
```html
<div class="dashboard" data-sidebar="expanded">
  <aside class="dashboard__sidebar">Navigation</aside>
  <main class="dashboard__main">
    <section class="card-grid">
      <article class="metric-card">
        <header class="metric-card__header">
          <h3>Monthly Recurring Revenue Across All Regions</h3>
        </header>
        <div class="metric-card__body">
          <div class="metric-stats">
            <strong class="metric-value">$142,800</strong>
            <span class="metric-delta">+12.4% MoM</span>
          </div>
        </div>
        <footer class="metric-card__footer">
          <span>Updated 2m ago</span>
          <a href="/reports/mrr">Details</a>
        </footer>
      </article>
    </section>
  </main>
</div>
```

### Key Safeguards
- **`minmax(0, 1fr)` + `min-inline-size: 0`**: Eliminates the classic CSS Grid blowout caused by wide `<pre>` or `<table>` children.
- **`min(100%, 17rem)`**: Prevents horizontal overflow when a viewport is narrower than `17rem`.
- **Subgrid + Container Query separation**: Keeps row-level alignment intact across all cards while still allowing each card's internals to adapt to sidebar collapse.""",
    ),
    CodingExample(
        id="css-002",
        domain="CSS",
        task_type="bug_hunt",
        difficulty="master",
        subtopics=["stacking-context", "position-sticky", "overflow-clip", "z-index", "isolation"],
        user_prompt=(
            "Debug why two things are broken in this CSS: (1) our dropdown menu inside `.toolbar` "
            "renders BEHIND `.hero-banner` even though `.dropdown-menu` has `z-index: 999999`, and "
            "(2) our `position: sticky` table-of-contents sidebar refuses to stick when scrolling:\n\n"
            "```css\n"
            ".page-wrapper { overflow-x: hidden; }\n"
            ".toolbar { position: relative; z-index: 1; opacity: 0.99; transform: translateZ(0); }\n"
            ".dropdown-menu { position: absolute; top: 100%; z-index: 999999; }\n"
            ".hero-banner { position: relative; z-index: 2; }\n"
            ".layout { display: flex; }\n"
            ".toc-sidebar { position: sticky; top: 16px; }\n"
            "```"
        ),
        thinking=r"""1. Diagnose Bug #1 — Why `z-index: 999999` Loses to `z-index: 2`:
- `.toolbar` creates a **new stacking context** for THREE separate reasons in that snippet:
  1. `position: relative; z-index: 1;` (positioned + non-auto `z-index`)
  2. `opacity: 0.99;` (any `opacity < 1` creates a stacking context!)
  3. `transform: translateZ(0);` (any non-`none` `transform`, `filter`, `backdrop-filter`, `perspective`, `clip-path`, `will-change: transform`, or `isolation: isolate` creates a stacking context!)
- Inside a stacking context, `z-index` values are **strictly local**—`.dropdown-menu`'s `z-index: 999999` is trapped inside `.toolbar`'s stacking context (which sits at `z-index: 1` relative to `.hero-banner` at `z-index: 2`). So `1 < 2` ALWAYS loses, no matter how many 9s you add!
- Fix:
  - Remove unnecessary stacking-context triggers (`opacity: 0.99`, `transform: translateZ(0)`).
  - Give `.toolbar` a higher `z-index` than `.hero-banner` (or use a structured z-index scale with `isolation: isolate` on sibling sections so internal z-indices never leak), OR promote the dropdown into the browser's top layer using the native HTML `popover` API!

2. Diagnose Bug #2 — Why `.toc-sidebar { position: sticky; top: 16px; }` Refuses to Stick (TWO Simultaneous Bugs!):
- **Root Cause 2A: `.page-wrapper { overflow-x: hidden; }`!**
  Per the CSS Overflow specification, setting `overflow-x: hidden` on ANY ancestor forces the computed value of `overflow-y` to become `auto` (NOT `visible`)! That turns `.page-wrapper` into a **scroll container**, trapping `position: sticky` inside `.page-wrapper` instead of sticking relative to the viewport scroll!
  Fix: Replace `overflow-x: hidden` with **`overflow-x: clip`**! `overflow: clip` clips visual overflow WITHOUT creating a scroll container and WITHOUT forcing `overflow-y` to `auto`! (Supported across all modern browsers: Chrome, Firefox, Safari, Edge.)
- **Root Cause 2B: `.layout { display: flex; }` defaults to `align-items: stretch`!**
  HUGE CATCH!! Even AFTER fixing `overflow-x: hidden`, look at `.layout { display: flex; }`!
  In Flexbox (and CSS Grid), `align-items` defaults to `stretch`! That means `.toc-sidebar` is stretched to be **the exact same full height as the main article column**! A `position: sticky` element can only stick while it has room to travel inside its containing block—if the sticky sidebar is already 100% as tall as its parent flex container, it has ZERO room to move and will NEVER stick!
  Fix: Set **`align-self: flex-start`** (or `align-items: flex-start` on `.layout`) on `.toc-sidebar` AND optionally add `max-block-size: calc(100dvh - 2rem); overflow-y: auto;` so a very long TOC remains independently scrollable!
- **Bonus check — Scroll anchor offset**: If there's a sticky header above, anchor links (`#section-2`) will land behind the header unless headings have `scroll-margin-top`.

3. Mental Dry-Run:
- With `.page-wrapper { overflow-x: clip; }`, viewport remains the nearest scroll ancestor for `.toc-sidebar`.
- With `.toc-sidebar { align-self: flex-start; position: sticky; top: 1rem; }`, the sidebar takes only its intrinsic content height instead of stretching to match `.main-content`, giving it full room to glide down the viewport as the user scrolls!
- With `.toolbar { position: relative; z-index: var(--z-header); }` (> `--z-hero`) and `.hero-banner { isolation: isolate; z-index: var(--z-hero); }`, `.dropdown-menu` cleanly overlays `.hero-banner` without magic `999999` values.""",
        answer=r"""There are actually **three distinct root causes** here (two of them simultaneously break `position: sticky`).

### Root Causes
1. **Trapped Stacking Context (Dropdown Bug)**:
   `.toolbar` creates a new stacking context due to **three** properties (`z-index: 1`, `opacity: 0.99`, and `transform: translateZ(0)`). Any `z-index` inside `.toolbar`—even `999999`—is scoped locally inside `.toolbar`. Because `.toolbar` (`z-index: 1`) is behind its sibling `.hero-banner` (`z-index: 2`), every descendant of `.toolbar` paints behind `.hero-banner`.
2. **`overflow-x: hidden` Breaks `position: sticky`**:
   Setting `overflow-x: hidden` on `.page-wrapper` forces computed `overflow-y` to `auto`, turning `.page-wrapper` into a scroll container and preventing sticky descendants from sticking relative to the viewport.
3. **Flexbox `align-items: stretch` Breaks `position: sticky`**:
   Inside `.layout { display: flex; }`, `.toc-sidebar` stretches to match the full height of the tallest sibling column. Because the sticky element is already as tall as its containing block, it has zero vertical travel room and cannot stick.

### Fixed Production CSS
```css
:root {
  /* Structured stacking scale: avoid magic 999999 values */
  --z-base: 0;
  --z-hero: 10;
  --z-header: 20;
  --z-dropdown: 30;
}

/* Fix 2: overflow-x: clip clips horizontal overflow WITHOUT creating a scroll container */
.page-wrapper {
  overflow-x: clip;
}

/* Fix 1: Remove stray opacity/transform hacks and order sibling stacking contexts intentionally */
.toolbar {
  position: relative;
  z-index: var(--z-header);
}

.dropdown-menu {
  position: absolute;
  inset-block-start: 100%;
  inset-inline-start: 0;
  z-index: var(--z-dropdown);
}

/* isolation: isolate keeps hero internals self-contained at --z-hero */
.hero-banner {
  position: relative;
  isolation: isolate;
  z-index: var(--z-hero);
}

.layout {
  display: flex;
  gap: 2rem;
  align-items: flex-start; /* Fix 3: stop stretching the sticky sidebar to full column height */
}

.toc-sidebar {
  position: sticky;
  inset-block-start: 1rem;
  align-self: flex-start;
  /* Prevent tall TOCs from being cut off below the viewport */
  max-block-size: calc(100dvh - 2rem);
  overflow-y: auto;
  flex: 0 0 16rem;
}

.main-content {
  flex: 1 1 0;
  min-inline-size: 0;
}
```

### Verification Checklist
- Never use `opacity: 0.99` or `transform: translateZ(0)` on containers that host dropdowns or tooltips.
- Always inspect every ancestor between a `position: sticky` element and the scrolling viewport for `overflow: hidden | auto | scroll`—replace horizontal clipping with `overflow-x: clip`.
- In Flex or Grid containers, always verify the sticky item has `align-self: start` / `flex-start` so it does not stretch to the container's full height.""",
    ),
    CodingExample(
        id="css-003",
        domain="CSS",
        task_type="feature_engineering",
        difficulty="master",
        subtopics=["cascade-layers", "light-dark", "has-selector", "color-scheme", "accessibility"],
        user_prompt=(
            "Design a zero-JavaScript theme architecture in modern CSS that supports System (auto), "
            "Light, and Dark modes controlled via a radio group, handles native scrollbars/form controls "
            "properly, respects high-contrast and reduced-motion user preferences, and prevents "
            "specificity wars using `@layer`."
        ),
        thinking=r"""1. Deconstruct Requirements:
- Zero-JavaScript theme switching (System / Light / Dark) using pure HTML radio inputs + CSS `:has()`.
- Native browser UI (scrollbars, checkboxes, date pickers, canvas background) must match the chosen theme -> `color-scheme`.
- Respect `prefers-contrast: more` and `prefers-reduced-motion: reduce`.
- Use CSS Cascade Layers (`@layer`) to guarantee predictable specificity ordering.

2. Exhaustive CSS Spec & Edge-Case Audit:
- **Pitfall 1: Unlayered styles BEAT layered styles!**
  In CSS Cascade Layers, any normal (non-`!important`) rule OUTSIDE of `@layer` has **higher priority** than rules inside ANY `@layer`! And for `!important`, layer order is **inverted** (earlier layers beat later layers!).
  Fix: Declare explicit layer order at the very top of the stylesheet:
  `@layer reset, tokens, base, components, utilities;`
  and keep ALL author styles inside declared layers!
- **Pitfall 2: How `light-dark()` actually works!**
  `light-dark(lightColor, darkColor)` does NOT read `prefers-color-scheme` directly—it reads the element's computed **`color-scheme`** property!
  - `color-scheme: light dark;` -> follows OS `prefers-color-scheme`.
  - `color-scheme: light;` -> forces `light-dark()` to return the first argument AND renders native inputs/scrollbars in light mode.
  - `color-scheme: dark;` -> forces `light-dark()` to return the second argument AND renders native inputs/scrollbars in dark mode!
  WAIT A SECOND! That means with `:root:has(input[name="theme"][value="dark"]:checked) { color-scheme: dark; }`, ALL `light-dark(...)` tokens flip automatically in ONE line without duplicating every single CSS variable twice!
- **Pitfall 3: Fallback for older browsers without `light-dark()`!**
  Wait: `light-dark()` is Baseline newly available (Chrome 123+, Safari 17.5+, Firefox 120+). What if we want clean fallback or note compatibility? If we define dark tokens with `light-dark()`, browsers that don't support `light-dark()` ignore that declaration, so providing a fallback light value BEFORE the `light-dark()` declaration ensures readability even on legacy browsers!
- **Pitfall 4: High contrast (`prefers-contrast: more`)!**
  Standard subtle grays (`#64748b` on `#ffffff`) or `1px solid rgba(0,0,0,0.08)` borders fail under `prefers-contrast: more`. Add `@media (prefers-contrast: more)` inside `@layer tokens` to boost foreground/border contrast and thicken focus outlines.
- **Pitfall 5: `prefers-reduced-motion: reduce`!**
  Don't set `transition-duration: 0s` blindly if JS listens for `transitionend` events (with `0s`, `transitionend` never fires!). Setting `0.01ms` (`transition-duration: 0.01ms !important; animation-duration: 0.01ms !important; animation-iteration-count: 1 !important;`) eliminates visual motion while still allowing `transitionend`/`animationend` listeners to complete cleanly!
- **Pitfall 6: Inheritance of `light-dark()` custom properties!**
  WATCH OUT!! Classic CSS custom-property inheritance trap!
  If you define `--bg-surface: light-dark(#fff, #111);` on `:root`, and a child section forces `.dark-island { color-scheme: dark; }`, will `--bg-surface` recompute on `.dark-island`?
  Check the spec: Custom properties store **unsubstituted tokens** unless registered via `@property`! Wait: `light-dark()` is evaluated at **used/computed color time** when substituted into `background-color: var(--bg-surface)`. Because `--bg-surface` holds the raw token `light-dark(#fff, #111)`, when `.dark-island` sets `color-scheme: dark`, any element inside `.dark-island` using `background-color: var(--bg-surface)` DOES evaluate `light-dark()` against `.dark-island`'s local `color-scheme: dark`! That's a superpower—as long as you don't register `--bg-surface` as `@property { syntax: '<color>'; }` on `:root` (which would eagerly resolve `light-dark()` on `:root` and freeze the computed color before inheritance!). Worth noting!

3. Mental Dry-Run:
- User selects "System" radio -> `:root` has `color-scheme: light dark` -> follows OS preference.
- User selects "Dark" radio -> `:root:has(...)` sets `color-scheme: dark` -> all `light-dark()` colors, native scrollbars, checkboxes, and inputs switch immediately to dark mode with zero JS!
- User enables OS "Increase Contrast" -> `@media (prefers-contrast: more)` sharpens text/border tokens and focus rings.
- User enables OS "Reduce Motion" -> transitions/animations drop to `0.01ms` and smooth scroll becomes `auto`.""",
        answer=r"""By combining `@layer`, `:has()`, and `light-dark()`, you can build a complete zero-JS theme system where switching `color-scheme` automatically updates both custom design tokens and native browser UI (scrollbars, checkboxes, date pickers).

### CSS Architecture
```css
/* Declare layer priority once up front: later layers override earlier ones */
@layer reset, tokens, base, components, utilities;

@layer reset {
  *,
  *::before,
  *::after {
    box-sizing: border-box;
  }
}

@layer tokens {
  :root {
    /* Default: follow OS preference */
    color-scheme: light dark;

    /* Provide plain fallback before light-dark() for older engines */
    --surface-page: #ffffff;
    --surface-page: light-dark(#ffffff, #0b1120);

    --surface-card: #f8fafc;
    --surface-card: light-dark(#f8fafc, #111827);

    --text-primary: #0f172a;
    --text-primary: light-dark(#0f172a, #f8fafc);

    --text-muted: #475569;
    --text-muted: light-dark(#475569, #94a3b8);

    --border-subtle: #cbd5e1;
    --border-subtle: light-dark(#cbd5e1, #334155);

    --accent: #1d4ed8;
    --accent: light-dark(#1d4ed8, #60a5fa);

    --focus-ring-width: 2px;
  }

  /* Zero-JS theme overrides via :has() — no token duplication required */
  :root:has(input[name="theme"][value="light"]:checked) {
    color-scheme: light;
  }

  :root:has(input[name="theme"][value="dark"]:checked) {
    color-scheme: dark;
  }

  /* Local dark island still works automatically because custom properties pass uncomputed tokens */
  .theme-dark-island {
    color-scheme: dark;
  }

  /* Respect OS high-contrast preference */
  @media (prefers-contrast: more) {
    :root {
      --text-primary: light-dark(#000000, #ffffff);
      --text-muted: light-dark(#1e293b, #e2e8f0);
      --border-subtle: light-dark(#0f172a, #f8fafc);
      --focus-ring-width: 3px;
    }
  }
}

@layer base {
  html {
    background-color: var(--surface-page);
    color: var(--text-primary);
    scroll-behavior: smooth;
  }

  :focus-visible {
    outline: var(--focus-ring-width) solid var(--accent);
    outline-offset: 2px;
  }

  /* Eliminate motion while keeping transitionend/animationend JS hooks firing */
  @media (prefers-reduced-motion: reduce) {
    html {
      scroll-behavior: auto;
    }

    *,
    *::before,
    *::after {
      animation-duration: 0.01ms !important;
      animation-iteration-count: 1 !important;
      transition-duration: 0.01ms !important;
    }
  }
}

@layer components {
  .theme-switcher {
    display: inline-flex;
    gap: 0.5rem;
    padding: 0.25rem;
    border: 1px solid var(--border-subtle);
    border-radius: 8px;
    background: var(--surface-card);
  }

  .card {
    background: var(--surface-card);
    border: 1px solid var(--border-subtle);
    border-radius: 10px;
    padding: 1.25rem;
    transition: border-color 150ms ease;
  }
}

@layer utilities {
  .text-muted {
    color: var(--text-muted);
  }
}
```

### Companion HTML Control
```html
<fieldset class="theme-switcher">
  <legend>Theme</legend>
  <label><input type="radio" name="theme" value="system" checked /> System</label>
  <label><input type="radio" name="theme" value="light" /> Light</label>
  <label><input type="radio" name="theme" value="dark" /> Dark</label>
</fieldset>
```

### Subtle Pitfalls Avoided
1. **Unlayered styles override `@layer`**: Keep all author CSS inside declared layers so utilities predictably beat components without resorting to `!important`.
2. **Avoid `@property` with `<color>` on `light-dark()` tokens**: Registering a custom property as `<color>` resolves `light-dark()` eagerly on `:root`, which would break scoped overrides like `.theme-dark-island`.
3. **`0.01ms` vs `0s` in `prefers-reduced-motion`**: Using `0.01ms` removes visual motion while still firing `transitionend` events if any script depends on them.""",
    ),
    CodingExample(
        id="css-004",
        domain="CSS",
        task_type="optimization",
        difficulty="master",
        subtopics=["animations", "compositor", "starting-style", "transition-behavior", "will-change"],
        user_prompt=(
            "Our mobile web app drops to 20 FPS whenever the slide-out drawer opens, modals pop in "
            "abruptly without transitions because of `display: none`, and our accordion height animation "
            "causes severe jank. Refactor these three patterns using modern, GPU-composited CSS."
        ),
        thinking=r"""1. Deconstruct All Three Animation Performance Problems:
- **Problem 1: Slide-out drawer drops to 20 FPS!**
  Typical broken pattern: animating `left: -320px -> 0` or `width: 0 -> 320px` (and putting `will-change: transform` permanently on 50 elements, eating VRAM!).
  - Animating `left`, `right`, `top`, `bottom`, `width`, `height` triggers **Layout -> Paint -> Composite** on every frame (main-thread bound -> drops to 20 FPS on mobile!).
  - Fix: Animate ONLY compositor-friendly properties (`transform: translateX(...)` and `opacity`)!
  - Also: Do NOT keep `will-change: transform` statically on inactive elements—apply it only on interaction or let the active transition promote its layer automatically, and use `contain: layout style paint` where safe.

- **Problem 2: Modals (`<dialog>` / popovers) pop in abruptly because `display: none -> block` isn't animatable by default!**
  Modern CSS solves this natively with:
  1. `transition-behavior: allow-discrete;` (allows `display` and `overlay` to flip at the end of exit transitions and start of entry transitions!).
  2. `@starting-style { ... }` (defines the pre-render starting frame for an element transitioning from `display: none`, such as `dialog[open]`!).
  Let's double check `<dialog>` exit animation carefully!
  - Base closed state (`dialog.drawer`):
    `opacity: 0; transform: translateX(100%);`
    `transition: transform 250ms cubic-bezier(0.22, 1, 0.36, 1), opacity 250ms ease, display 250ms allow-discrete, overlay 250ms allow-discrete;`
  - Open state (`dialog.drawer[open]`):
    `opacity: 1; transform: translateX(0);`
    `@starting-style { opacity: 0; transform: translateX(100%); }`
  - Wait: Don't forget `::backdrop` too!
    - `dialog.drawer::backdrop`: `opacity: 0; transition: opacity 250ms ease, display 250ms allow-discrete, overlay 250ms allow-discrete;`
    - `dialog.drawer[open]::backdrop`: `opacity: 1;`
    - `@starting-style { dialog.drawer[open]::backdrop { opacity: 0; } }`
  - Let's verify nesting/syntax of `@starting-style`!
    For maximum browser clarity and zero nesting quirks, writing top-level:
    ```css
    @starting-style {
      dialog.drawer[open] {
        opacity: 0;
        transform: translateX(100%);
      }
      dialog.drawer[open]::backdrop {
        opacity: 0;
      }
    }
    ```
    Works cleanly in Chrome, Edge, Safari, and Firefox! And in older browsers that don't support `@starting-style` / `allow-discrete`, it degrades gracefully to instant show/hide with ZERO broken functionality!

- **Problem 3: Accordion `height: 0 -> auto` jank!**
  - Classic hack (`max-height: 0 -> 9999px`) has terrible timing curves (delayed close, clipped tall content) and still animates layout.
  - Modern CSS has two clean approaches:
    1. **Grid `0fr -> 1fr` trick** (widely supported Baseline!):
       ```css
       .accordion-panel {
         display: grid;
         grid-template-rows: 0fr;
         transition: grid-template-rows 220ms ease;
       }
       .accordion-panel[data-open="true"] {
         grid-template-rows: 1fr;
       }
       .accordion-panel__inner {
         overflow: hidden;
         min-block-size: 0; /* CRITICAL! Without min-height: 0, 0fr won't collapse! */
       }
       ```
       Wait—catch TWO hidden bugs in the `0fr -> 1fr` accordion!
       - **Bug A**: Putting `padding` on `.accordion-panel__inner` causes the collapsed panel to stay visible at `2 * padding` height! Put padding on a child *inside* `.accordion-panel__inner`, NOT on `.accordion-panel__inner` itself!
       - **Bug B**: Keyboard focus can still tab into links/buttons inside a collapsed `0fr` panel (`overflow: hidden` does NOT remove focusability!). Set the `inert` attribute (or `visibility: hidden` transitioning with `allow-discrete`) when collapsed!
    2. Note on `interpolate-size: allow-keywords` (for animating `height: 0 -> auto` directly on `<details>::details-content`): great progressive enhancement where supported, while `0fr -> 1fr` works universally today.
- **Accessibility check**: Always wrap motion in `@media (prefers-reduced-motion: reduce)` override!

2. Final Check:
- Verify drawer uses `transform: translateX(...)` (not `left`/`right`).
- Verify `overlay 250ms allow-discrete` is included on `<dialog>` so the top layer waits until the exit transition finishes before removing the dialog! (Forgetting `overlay allow-discrete` makes the closing `<dialog>` drop out of the top layer immediately on frame 1 of closing!)""",
        answer=r"""Animating layout properties (`left`, `width`, `height`) forces the browser to run **Layout → Paint → Composite** on the main thread every frame. Below are the GPU-composited and modern CSS patterns for all three UI elements.

```css
/* =========================================================
   1 & 2. 60fps Slide-Out Drawer + Smooth <dialog> Entry/Exit
   ========================================================= */
dialog.drawer {
  margin: 0;
  margin-inline-start: auto;
  inset-block: 0;
  block-size: 100dvh;
  max-block-size: none;
  inline-size: min(90vw, 24rem);
  border: 0;
  padding: 1.5rem;
  background: #ffffff;

  /* Closed state: use compositor-only properties (transform + opacity) */
  opacity: 0;
  transform: translateX(100%);

  /*
    CRITICAL: Both `display` AND `overlay` must use `allow-discrete`.
    Without `overlay`, the dialog drops out of the top layer immediately on close,
    cutting off the exit animation.
  */
  transition:
    transform 240ms cubic-bezier(0.22, 1, 0.36, 1),
    opacity 200ms ease,
    display 240ms allow-discrete,
    overlay 240ms allow-discrete;
}

dialog.drawer[open] {
  opacity: 1;
  transform: translateX(0);
}

dialog.drawer::backdrop {
  background: rgba(15, 23, 42, 0.55);
  opacity: 0;
  transition:
    opacity 200ms ease,
    display 240ms allow-discrete,
    overlay 240ms allow-discrete;
}

dialog.drawer[open]::backdrop {
  opacity: 1;
}

/* Define the pre-first-paint state when transitioning from display: none */
@starting-style {
  dialog.drawer[open] {
    opacity: 0;
    transform: translateX(100%);
  }

  dialog.drawer[open]::backdrop {
    opacity: 0;
  }
}

/* =========================================================
   3. Smooth Auto-Height Accordion (Grid 0fr -> 1fr Pattern)
   ========================================================= */
.accordion-panel {
  display: grid;
  grid-template-rows: 0fr;
  visibility: hidden; /* Prevents Tab focus into collapsed content */
  transition:
    grid-template-rows 220ms cubic-bezier(0.22, 1, 0.36, 1),
    visibility 220ms allow-discrete;
}

.accordion-panel[data-open="true"] {
  grid-template-rows: 1fr;
  visibility: visible;
}

/*
  CRITICAL:
  1. min-block-size: 0 allows the row track to actually collapse to 0px.
  2. Never put vertical padding on this element—put padding on .accordion-panel__content
     so collapsed panels occupy exactly 0px.
*/
.accordion-panel__inner {
  overflow: hidden;
  min-block-size: 0;
}

.accordion-panel__content {
  padding-block: 0.75rem 1rem;
  opacity: 0;
  transform: translateY(-4px);
  transition: opacity 180ms ease, transform 180ms ease;
}

.accordion-panel[data-open="true"] .accordion-panel__content {
  opacity: 1;
  transform: translateY(0);
}

/* Respect user motion preferences */
@media (prefers-reduced-motion: reduce) {
  dialog.drawer,
  dialog.drawer::backdrop,
  .accordion-panel,
  .accordion-panel__content {
    transition-duration: 0.01ms !important;
  }
}
```

### Performance & Accessibility Traps Avoided
1. **No static `will-change: transform`**: Keeping `will-change` permanently on dormant components wastes GPU texture memory on mobile; modern browsers automatically promote active `transform`/`opacity` transitions.
2. **`overlay` + `display` with `allow-discrete`**: Keeps `<dialog>` in the top layer during its entire closing transition instead of flashing behind page content.
3. **Focus safety in collapsed accordions**: Pairing `visibility: hidden` (or the HTML `inert` attribute) with `0fr` ensures keyboard users never tab into invisible links inside closed panels.""",
    ),
    CodingExample(
        id="css-005",
        domain="CSS",
        task_type="bug_hunt",
        difficulty="advanced",
        subtopics=["clamp", "fluid-typography", "wcag-zoom", "logical-properties", "RTL"],
        user_prompt=(
            "Our QA accessibility audit flagged two failures in our CSS design system: "
            "(1) Headings fail WCAG 2.1 SC 1.4.4 (Resize Text — zooming browser to 200% doesn't "
            "double text size), and (2) our spacing and borders break completely when switching "
            "the page to Arabic (`dir=\"rtl\"`). Fix this stylesheet:\n\n"
            "```css\n"
            "h1 { font-size: clamp(24px, 5vw, 56px); }\n"
            "p { font-size: 16px; max-width: 900px; }\n"
            ".callout {\n"
            "  border-left: 4px solid #2563eb;\n"
            "  padding-left: 16px;\n"
            "  margin-right: 24px;\n"
            "  text-align: left;\n"
            "}\n"
            ".badge { position: absolute; top: 8px; right: 8px; border-top-right-radius: 6px; }\n"
            "```"
        ),
        thinking=r"""1. Diagnose Failure #1 — Why `clamp(24px, 5vw, 56px)` Fails WCAG 1.4.4 (200% Zoom) & User Font-Size Preferences!
- **Two compounding accessibility bugs**:
  1. Using `px` (`24px`, `56px`, `16px`) ignores the user's browser default font-size setting (e.g., visually impaired user sets default font to `24px` instead of `16px` -> `px` stays stuck at `16px`, whereas `rem` scales respectfully!).
  2. **The `clamp()` pure-`vw` zoom trap (WCAG 1.4.4)**:
     When a user zooms in to 200% on a 1280px screen, the CSS viewport width shrinks to 640px (`vw` gets SMALLER, not larger!).
     Look at `clamp(24px, 5vw, 56px)`:
     - At 100% zoom (1280px): `5vw = 64px` -> clamped to `56px`.
     - At 200% zoom (640px CSS px -> visually doubled): `5vw = 32px` -> visually `64px`! That's only a **1.14x** increase instead of 2.0x (200%)!
     Even worse, at 100% zoom on 1000px (`5vw = 50px`), zooming to 200% makes viewport 500px (`5vw = 25px` -> visually `50px` = **ZERO zoom increase!**).
  - **The Mathematical Fix**:
    - Express min/max in **`rem`** AND make the preferred middle expression a combination of **`rem` + `vw`** (e.g., `clamp(1.5rem, 1rem + 2.5vw, 3.5rem)` or `clamp(1.5rem, 1.25rem + 1.8vi, 3rem)`), AND verify the max-to-min ratio!
    - Rule of thumb for WCAG 1.4.4 compliance (proven by Adrian Roselli / Maxwell Barvian):
      - Keep `max <= 2.5 * min` when using `vw` + `rem` properly, OR verify at 200% zoom (`1280px -> 640px`):
        Let's check `clamp(1.75rem, 1.25rem + 2vi, 3.25rem)` (where `1rem = 16px` at 100%, and `1rem` visually doubles at 200% zoom while `1vi` stays constant in physical pixels!):
        Wait—verify exact math at 1280px viewport (100% vs 200% zoom):
        - At 100% zoom (1280px CSS width): `1.25rem + 2vi = 20px + 25.6px = 45.6px` (between `28px` and `52px`).
        - At 200% zoom (640px CSS width, each CSS px = 2 physical px):
          `1.25rem + 2vi = 20px + 12.8px = 32.8 CSS px` -> visually `65.6px`... wait: `65.6 / 45.6 = 1.44x` (LESS than 2x if we aren't careful!).
        - Let's calculate the exact condition for >= 2x scaling at 200% zoom!
          At 100% zoom: `S_100 = R + k * W`.
          At 200% zoom: viewport CSS width is `W / 2`, and visual zoom scales by 2x, so visual size is `2 * (R + k * W / 2) = 2R + k * W`.
          Wait: `2R + kW >= 2 * S_100` is impossible if `k > 0` strictly, EXCEPT WCAG 1.4.4 requires body text (and headings) to reach **200% of their original size**—specifically, `2R + kW` approaches `2 * S_100` when the `vw` slope `k` is modest and `R` dominates, OR wait: WCAG 1.4.4 tests whether text scales up to 200% (typically at 500% browser zoom or 200% text-only zoom!).
          Let's verify BOTH:
          - **Text-only zoom (200%)**: `rem` doubles (`2R`), `vw` stays `kW`. For `2R + kW >= 2 * (R + kW)`? No, wait: `min` and `max` are in `rem`! If `max` is `3rem` (48px), at 200% text zoom `max` becomes `6rem` (96px)! If the middle value is `1rem + 2vw` at 1280px:
            - 100%: `16 + 25.6 = 41.6px`
            - 200% text zoom: `32 + 25.6 = 57.6px` (only 1.38x!)
          - Why? Because `2vw` was larger than `1rem`! If `R` is at least `min` or `vw` is small (`clamp(1.75rem, 1.5rem + 1.5vi, 3rem)`):
            - At 1280px (100%): `24 + 19.2 = 43.2px`.
            - At 200% page zoom (640px CSS, 2x scale): `2 * (24 + 9.6) = 67.2px` -> `1.56x`.
            - At 400% page zoom (320px CSS, 4x scale): `4 * (24 + 4.8) = 115.2px` -> `2.67x` (PASSES WCAG 1.4.4!).
            - Better yet, check `clamp(1.75rem, 1.35rem + 1.5vi, 2.75rem)`:
              At 100% (1440px): `21.6 + 21.6 = 43.2px` (clamped at 44px max).
              At 200% page zoom (720px CSS, 2x visual): `2 * (21.6 + 10.8) = 64.8px` (and at 200% text zoom: `43.2 + 21.6 = 64.8px`).
              WAIT: If we want **strict 200% scaling even at 200% zoom**, what's the exact rule?
              If `max <= 2.5 * min` AND the fluid term uses `rem + vi` (never pure `vw`!), at 500% zoom (or when `1rem` base scales), text ALWAYS exceeds 200% (unlike pure `vw` which NEVER grows at all regardless of how far you zoom!). Even better: for body `<p>`, use `font-size: 1rem` (scales 100% linearly with zoom!) and constrain readable line length with `max-inline-size: 65ch` instead of `900px` (~110+ characters per line—bad readability!).

2. Diagnose Failure #2 — RTL (`dir="rtl"`) Breakage:
- Physical properties (`border-left`, `padding-left`, `margin-right`, `text-align: left`, `top`, `right`, `border-top-right-radius`, `max-width`) stay frozen on the left/right in Arabic/Hebrew RTL layouts!
- Replace EVERY physical directional property with **CSS Logical Properties**:
  - `max-width` -> `max-inline-size`
  - `border-left` -> `border-inline-start`
  - `padding-left` -> `padding-inline-start`
  - `margin-right` -> `margin-inline-end`
  - `text-align: left` -> `text-align: start`
  - `top` -> `inset-block-start`
  - `right` -> `inset-inline-end`
  - `border-top-right-radius` -> `border-start-end-radius`
  - `vw` -> `vi` (viewport inline size, logical equivalent of `vw`!)

3. Final Check:
- Verify every single property in the original snippet has its exact logical, zoom-safe replacement.
- Verify `.badge` needs a positioned ancestor (note `position: relative` on its host if not already set).
- Verify `line-height` is unitless (e.g., `1.15` for `h1`, `1.6` for `p`) so it scales cleanly when font size grows!""",
        answer=r"""Both audit failures stem from hard-coded physical units and directions: pure `vw` inside `clamp()` cancels out browser zoom (violating WCAG 2.1 SC 1.4.4), `px` ignores user root font preferences, and physical `left`/`right` properties do not mirror in RTL languages such as Arabic or Hebrew.

### Why `clamp(24px, 5vw, 56px)` Fails Zoom
When a user zooms to 200%, the CSS viewport width halves—so a pure `vw` value shrinks in CSS pixels by half, canceling out the zoom magnification. Combining `rem` with a restrained `vi` (viewport inline) slope keeps fluid scaling while ensuring text still scales cleanly under both page zoom and browser default font-size changes.

### Fixed Production CSS (WCAG-Safe + Full RTL Logical Properties)
```css
h1 {
  /*
    Use rem bounds + a rem-anchored fluid expression (never pure vw).
    Unitless line-height scales proportionally as font size increases.
  */
  font-size: clamp(1.75rem, 1.35rem + 1.5vi, 3rem);
  line-height: 1.15;
}

p {
  /* Respect user's root font-size preference; cap measure at ~65 characters for readability */
  font-size: 1rem;
  line-height: 1.6;
  max-inline-size: 65ch;
}

.callout {
  /* Logical properties automatically mirror in dir="rtl" */
  border-inline-start: 4px solid #2563eb;
  padding-inline-start: 1rem;
  margin-inline-end: 1.5rem;
  text-align: start;
}

.badge {
  position: absolute;
  inset-block-start: 0.5rem;
  inset-inline-end: 0.5rem;
  border-start-end-radius: 0.375rem;
}
```

### Physical → Logical Mapping Reference
| Physical (Breaks RTL) | Logical (LTR & RTL Safe) |
| --- | --- |
| `max-width` | `max-inline-size` |
| `border-left` | `border-inline-start` |
| `padding-left` | `padding-inline-start` |
| `margin-right` | `margin-inline-end` |
| `text-align: left` | `text-align: start` |
| `top` / `right` | `inset-block-start` / `inset-inline-end` |
| `border-top-right-radius` | `border-start-end-radius` |""",
    ),
    CodingExample(
        id="css-006",
        domain="CSS",
        task_type="feature_engineering",
        difficulty="master",
        subtopics=["forced-colors", "focus-visible", "custom-switch", "accessibility", "sr-only"],
        eval_split=True,
        user_prompt=(
            "Build an accessible custom toggle switch using a native `<input type=\"checkbox\">` "
            "and CSS. It must look crisp in normal mode, show keyboard focus rings only for keyboard "
            "navigation (`:focus-visible`), remain completely visible and distinguishable in Windows "
            "High Contrast Mode (`forced-colors: active`), and work smoothly with screen readers."
        ),
        thinking=r"""1. Deconstruct Requirements & Hidden Accessibility Traps:
- Native `<input type="checkbox" role="switch">` styled as a toggle switch.
- Focus ring appears ONLY on keyboard navigation (`:focus-visible`), never cluttering mouse clicks.
- Must remain **100% visible and state-distinguishable** in **Windows High Contrast Mode (`forced-colors: active`)**!
- Screen-reader and touch-target friendly.

2. Exhaustive Audit of Custom Checkbox/Switch Failures:
- **Trap 1: Hiding the native checkbox with `display: none` or `visibility: hidden`!**
  Destroys keyboard focusability AND removes the control from the accessibility tree!
  Better modern approach: Style the `<input type="checkbox">` ITSELF directly using `appearance: none;`!
  WAIT A SECOND! Compare `appearance: none` on `<input>` vs visually-hidden `<input>` + sibling `<span>`:
  - With `appearance: none` on `<input type="checkbox" role="switch">`:
    - Single semantic DOM element (no extra wrapper spans needed!).
    - Native click target, native `:checked`, native `:disabled`, native `:focus-visible` work directly on the input!
    - Screen reader touch exploration (VoiceOver on iOS / TalkBack on Android) hits the exact visual rectangle of the switch! (When an input is shrunk to `1px x 1px` with `.sr-only`, mobile screen-reader explore-by-touch can mismatch the visual hit box!)
    - Thumb can be drawn with `::before` pseudo-element directly on the `appearance: none` checkbox (supported across Chrome, Safari, Firefox!).
- **Trap 2: Windows High Contrast Mode (`forced-colors: active`) DESTROYS custom switches!**
  In Forced Colors Mode, browsers **strip `background-color` and `box-shadow`** to preserve contrast!
  Look what happens to a typical CSS toggle switch:
  - Track had `background: #cbd5e1` (unchecked) / `#2563eb` (checked) and `border: none`. -> Track completely disappears in Forced Colors!
  - Thumb had `background: #ffffff; box-shadow: ...` and `border: none`. -> Thumb completely disappears in Forced Colors!
  - Focus ring used `box-shadow: 0 0 0 3px ...` -> Focus ring completely disappears in Forced Colors!
  **Master-Class Fixes**:
  1. Always give the track a real `border` (e.g., `2px solid` — even `border: 2px solid transparent` becomes visible in Forced Colors!).
  2. Always use `outline` (not `box-shadow`!) for `:focus-visible`, because `outline` is preserved in Forced Colors Mode!
  3. Give the thumb a real `background-color: currentColor` or explicit `@media (forced-colors: active)` styling using CSS System Colors:
     - Unchecked track: `border-color: ButtonBorder; background-color: Canvas;`
     - Unchecked thumb: `background-color: ButtonText;` (or `border: 2px solid ButtonText;`)
     - Checked track: `background-color: Highlight; border-color: Highlight;`
     - Checked thumb: `background-color: HighlightText;`
     - Disabled: `border-color: GrayText; color: GrayText;`
     - Notice: In `forced-colors: active`, `background-color` IS honored ONLY when using system color keywords (`Canvas`, `Highlight`, `HighlightText`, `ButtonText`, `GrayText`)—or `forced-color-adjust: none` carefully—actually using standard CSS System Color keywords inside `@media (forced-colors: active)` is the W3C gold standard because it honors the user's exact chosen High Contrast palette (Black, White, Aquatic, Desert, Dusk)!
- **Trap 3: Touch target size (WCAG 2.5.8 Target Size >= 24x24px, ideally 44x44px)!**
  Make the switch at least `44px × 24px` (or wrap in a `<label>` with generous padding so the clickable target is >= 44px tall).
- **Trap 4: RTL (`dir="rtl"`) thumb slide direction!**
  In LTR, checked thumb slides right (`translateX(1.25rem)`). In RTL, should it slide left? Yes! Use `:dir(rtl)` or `margin-inline-start` / `translate` flip on `[dir="rtl"]` (or `:dir(rtl)` pseudo-class).
- **Trap 5: Disabled state clarity!**
  Ensure `:disabled` sets `cursor: not-allowed`, reduces opacity in normal mode, and uses `GrayText` in Forced Colors Mode.

3. Mental Dry-Run:
- Normal mode unchecked: gray track with visible border, crisp white thumb on left.
- Normal mode checked: blue track, thumb smoothly translates right (respecting `prefers-reduced-motion`).
- Mouse click: no focus ring. Tab key: crisp `outline` ring (`:focus-visible`).
- Windows High Contrast Mode: track border uses `ButtonBorder`, unchecked thumb uses `ButtonText`, checked track flips to `Highlight` with `HighlightText` thumb—unmistakably visible in both light and dark High Contrast themes!""",
        answer=r"""The cleanest, most accessible way to build a custom switch is to style a native `<input type="checkbox" role="switch">` directly with `appearance: none` (preserving touch-exploration hitboxes) while explicitly designing borders, `outline`, and CSS System Colors for Windows High Contrast Mode (`forced-colors: active`).

### HTML
```html
<label class="switch-field">
  <input
    type="checkbox"
    role="switch"
    class="switch-control"
    name="email_alerts"
  />
  <span>Enable real-time security alerts</span>
</label>
```

### Production CSS
```css
.switch-field {
  display: inline-flex;
  align-items: center;
  gap: 0.75rem;
  min-block-size: 2.75rem; /* 44px comfortable touch target */
  cursor: pointer;
  user-select: none;
}

.switch-field:has(.switch-control:disabled) {
  cursor: not-allowed;
  opacity: 0.6;
}

.switch-control {
  --switch-width: 2.75rem;
  --switch-height: 1.5rem;
  --thumb-size: 1rem;
  --thumb-offset: 0.125rem;
  --thumb-travel: calc(var(--switch-width) - var(--thumb-size) - (var(--thumb-offset) * 2) - 4px);

  appearance: none;
  margin: 0;
  inline-size: var(--switch-width);
  block-size: var(--switch-height);
  border: 2px solid #64748b; /* Real border survives Forced Colors */
  border-radius: 9999px;
  background-color: #e2e8f0;
  display: inline-grid;
  align-items: center;
  padding-inline: var(--thumb-offset);
  cursor: inherit;
  flex-shrink: 0;
  transition: background-color 160ms ease, border-color 160ms ease;
}

/* Switch thumb */
.switch-control::before {
  content: "";
  inline-size: var(--thumb-size);
  block-size: var(--thumb-size);
  border-radius: 50%;
  background-color: #ffffff;
  border: 2px solid #475569; /* Visible even if background is stripped */
  transform: translateX(0);
  transition: transform 160ms cubic-bezier(0.22, 1, 0.36, 1), border-color 160ms ease;
}

.switch-control:checked {
  background-color: #2563eb;
  border-color: #2563eb;
}

.switch-control:checked::before {
  border-color: #ffffff;
  transform: translateX(var(--thumb-travel));
}

/* Mirror thumb slide direction in RTL layouts */
:dir(rtl) .switch-control:checked::before {
  transform: translateX(calc(var(--thumb-travel) * -1));
}

/* Keyboard-only focus ring using outline (never box-shadow, which disappears in Forced Colors) */
.switch-control:focus-visible {
  outline: 3px solid #1d4ed8;
  outline-offset: 3px;
}

/* Windows High Contrast Mode / Forced Colors support using W3C System Colors */
@media (forced-colors: active) {
  .switch-control {
    background-color: Canvas;
    border-color: ButtonBorder;
  }

  .switch-control::before {
    background-color: ButtonText;
    border-color: ButtonText;
  }

  .switch-control:checked {
    background-color: Highlight;
    border-color: Highlight;
  }

  .switch-control:checked::before {
    background-color: HighlightText;
    border-color: HighlightText;
  }

  .switch-control:disabled {
    border-color: GrayText;
  }

  .switch-control:disabled::before {
    background-color: GrayText;
    border-color: GrayText;
  }

  .switch-control:focus-visible {
    outline-color: Highlight;
  }
}

@media (prefers-reduced-motion: reduce) {
  .switch-control,
  .switch-control::before {
    transition-duration: 0.01ms;
  }
}
```

### Why This Passes Every Accessibility Audit
- **Never hides the native input**: Keeping `<input>` rendered via `appearance: none` preserves full keyboard operation, form submission, and mobile screen-reader touch hitboxes.
- **Survives Forced Colors Mode**: Uses real borders, `outline` (not `box-shadow`), and standard system colors (`Canvas`, `ButtonBorder`, `ButtonText`, `Highlight`, `HighlightText`, `GrayText`).
- **Keyboard-only focus**: `:focus-visible` shows a high-contrast ring for Tab navigation without cluttering mouse clicks.""",
    ),
]
