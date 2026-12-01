"""Full End-to-End Website & Full-Stack Web Application Master-Class Examples."""

from builder.schema import CodingExample

EXAMPLES: list[CodingExample] = [
    CodingExample(
        id="web-001",
        domain="Full Website (HTML+CSS+JS)",
        task_type="full_website",
        difficulty="master",
        subtopics=["HTML5", "CSS-design-system", "JavaScript", "responsive", "accessibility", "SaaS-website"],
        user_prompt=(
            "Build a complete, production-ready SaaS product website (`PulseDeploy`) using clean "
            "semantic HTML5, modern CSS (design tokens, responsive grid, dark/light support), and "
            "accessible Vanilla JavaScript: sticky header with mobile drawer, hero section, feature "
            "grid, interactive Monthly/Annual pricing toggle, exclusive FAQ accordion, and a validated "
            "waitlist/demo signup form with zero framework bloat and strict CSP compatibility."
        ),
        thinking=r"""1. Deconstruct Full Website Requirements & Real-World Polish Details:
When a user asks to "build a full website", junior solutions ship broken mobile menus, inaccessible clickable `<div>`s, hardcoded inline `onclick="..."`, layout overflow on 320px phones, and fake forms with no validation or feedback!
Let's make this genuinely production-grade:
- **Semantic HTML5 Landmarks**: `<a class="skip-link" href="#main-content">Skip to main content</a>`, `<header>`, `<nav aria-label="Primary">`, `<main id="main-content">`, `<section aria-labelledby="...">`, `<footer>`.
- **Modern CSS Architecture**:
  - `@layer reset, tokens, layout, components;`
  - Responsive `clamp()` typography (rem-anchored for WCAG zoom compliance!), logical properties, `min(100%, 18rem)` grid tracks so nothing ever overflows on 320px phones!
  - `light-dark()` + `color-scheme: light dark` automatic theme adaptation, `:focus-visible` outlines, `prefers-reduced-motion` guard.
- **Accessible Mobile Drawer (`<dialog>` or `aria-expanded` nav)**:
  - Using `aria-expanded` + `aria-controls` + Escape-to-close + auto-close on anchor click AND auto-close when viewport widens past desktop breakpoint (`matchMedia`) so resizing desktop -> mobile -> desktop never leaves scroll locked!
- **Interactive Billing Toggle (`Monthly` vs `Annual -20%`)**:
  - Uses proper `role="switch"` / `<button aria-pressed>` (or radio group), updates prices cleanly using `textContent` (zero XSS!) + announces update cleanly!
- **Validated Waitlist / Demo Form**:
  - Proper `<label for>`, `autocomplete="email"`, `novalidate` + custom accessible inline validation (`aria-invalid="true"`, `aria-describedby`, `role="status"` live region), prevents duplicate double-submits via button disable + `AbortController` timeout during `fetch()`, handles network failures cleanly!
- **Zero inline event handlers** (`onclick=...`) -> 100% compatible with strict `Content-Security-Policy: script-src 'self'`!

2. Verify JavaScript Syntax (`node --check`) & HTML/CSS Integrity:
- Keep `app.js` as a clean ES module with null-safe DOM queries and zero global namespace pollution!""",
        answer=r"""Here is a complete, accessible, responsive, strict-CSP-compliant SaaS website built with semantic HTML5, modern layered CSS, and clean Vanilla ES2024 JavaScript.

### 1. `index.html`
```html
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>PulseDeploy — Zero-Downtime Cloud Releases</title>
  <meta name="description" content="Ship containers and databases globally with instant rollbacks and built-in observability." />
  <link rel="stylesheet" href="./styles.css" />
  <script type="module" src="./app.js"></script>
</head>
<body>
  <a class="skip-link" href="#main-content">Skip to main content</a>

  <header class="site-header">
    <div class="container header-inner">
      <a class="brand" href="#top" aria-label="PulseDeploy home">PulseDeploy</a>

      <button
        type="button"
        id="nav-toggle"
        class="nav-toggle"
        aria-expanded="false"
        aria-controls="primary-nav"
        aria-label="Toggle navigation menu"
      >
        Menu
      </button>

      <nav id="primary-nav" class="primary-nav" aria-label="Primary">
        <a href="#features">Features</a>
        <a href="#pricing">Pricing</a>
        <a href="#faq">FAQ</a>
        <a class="btn btn--primary" href="#signup">Request Access</a>
      </nav>
    </div>
  </header>

  <main id="main-content">
    <section id="top" class="hero section">
      <div class="container hero-inner">
        <p class="eyebrow">Built for high-velocity engineering teams</p>
        <h1>Deploy globally in 14 seconds with instant atomic rollbacks.</h1>
        <p class="lead">
          Automated canary checks, zero-downtime schema migrations, and real-time latency
          telemetry—without managing Kubernetes YAML by hand.
        </p>
        <div class="hero-actions">
          <a class="btn btn--primary" href="#signup">Start Free Trial</a>
          <a class="btn btn--ghost" href="#pricing">Compare Plans</a>
        </div>
      </div>
    </section>

    <section id="features" class="section" aria-labelledby="features-heading">
      <div class="container">
        <h2 id="features-heading">Engineered for Reliability</h2>
        <div class="card-grid">
          <article class="card">
            <h3>Atomic Canary Rollouts</h3>
            <p>Shift 5% &rarr; 25% &rarr; 100% traffic automatically and roll back in under 400ms if error rates spike.</p>
          </article>
          <article class="card">
            <h3>Encrypted Secrets Vault</h3>
            <p>Per-environment KMS envelope encryption with full audit trails and one-click key rotation.</p>
          </article>
          <article class="card">
            <h3>Unified Traces &amp; Logs</h3>
            <p>Correlate every slow SQL query and HTTP 5xx directly to the exact Git commit that shipped it.</p>
          </article>
        </div>
      </div>
    </section>

    <section id="pricing" class="section" aria-labelledby="pricing-heading">
      <div class="container">
        <div class="section-head">
          <h2 id="pricing-heading">Transparent Pricing</h2>
          <button
            type="button"
            id="billing-toggle"
            class="billing-toggle"
            aria-pressed="false"
          >
            Annual billing (Save 20%): <strong id="billing-state">Off</strong>
          </button>
        </div>

        <div class="card-grid">
          <article class="card pricing-card">
            <h3>Starter</h3>
            <p class="price"><span data-price-monthly="29" data-price-annual="23">$29</span><small>/mo</small></p>
            <p>Up to 5 production services, automatic TLS, and 14-day log retention.</p>
            <a class="btn btn--ghost" href="#signup">Choose Starter</a>
          </article>

          <article class="card pricing-card pricing-card--featured">
            <h3>Growth</h3>
            <p class="price"><span data-price-monthly="99" data-price-annual="79">$99</span><small>/mo</small></p>
            <p>Unlimited services, canary rollbacks, SSO/SAML, and 90-day observability.</p>
            <a class="btn btn--primary" href="#signup">Choose Growth</a>
          </article>

          <article class="card pricing-card">
            <h3>Enterprise</h3>
            <p class="price"><span data-price-monthly="349" data-price-annual="279">$349</span><small>/mo</small></p>
            <p>Dedicated VPC peering, SOC2 audit exports, and 99.99% SLA with 24/7 engineers.</p>
            <a class="btn btn--ghost" href="#signup">Talk to Sales</a>
          </article>
        </div>
      </div>
    </section>

    <section id="faq" class="section" aria-labelledby="faq-heading">
      <div class="container narrow">
        <h2 id="faq-heading">Frequently Asked Questions</h2>
        <details class="faq-item" name="site-faq" open>
          <summary>Can we deploy into our own AWS or GCP account?</summary>
          <p>Yes. Growth and Enterprise tiers support BYOC (Bring Your Own Cloud) with zero egress markup.</p>
        </details>
        <details class="faq-item" name="site-faq">
          <summary>How fast are rollbacks if a release fails health checks?</summary>
          <p>Previous container images remain warm on edge nodes, restoring 100% traffic in under 400ms.</p>
        </details>
      </div>
    </section>

    <section id="signup" class="section" aria-labelledby="signup-heading">
      <div class="container narrow">
        <h2 id="signup-heading">Request Early Access</h2>
        <form id="waitlist-form" class="signup-form" novalidate>
          <div class="field">
            <label for="work-email">Work Email</label>
            <input
              id="work-email"
              name="email"
              type="email"
              autocomplete="email"
              required
              aria-describedby="email-error"
            />
            <p id="email-error" class="field-error" hidden></p>
          </div>
          <div class="field">
            <label for="team-size">Engineering Team Size</label>
            <select id="team-size" name="teamSize" required>
              <option value="">Select team size</option>
              <option value="1-10">1&ndash;10 engineers</option>
              <option value="11-50">11&ndash;50 engineers</option>
              <option value="51+">51+ engineers</option>
            </select>
          </div>
          <button type="submit" id="signup-submit" class="btn btn--primary">Get Invite</button>
          <p id="signup-status" role="status" aria-live="polite"></p>
        </form>
      </div>
    </section>
  </main>

  <footer class="site-footer">
    <div class="container">
      <p>&copy; 2026 PulseDeploy Inc. All rights reserved.</p>
    </div>
  </footer>
</body>
</html>
```

### 2. `styles.css`
```css
@layer reset, tokens, layout, components;

@layer reset {
  *, *::before, *::after { box-sizing: border-box; }
  body { margin: 0; font-family: system-ui, -apple-system, sans-serif; line-height: 1.6; }
}

@layer tokens {
  :root {
    color-scheme: light dark;
    --bg: light-dark(#ffffff, #0b1120);
    --surface: light-dark(#f8fafc, #111827);
    --text: light-dark(#0f172a, #f8fafc);
    --muted: light-dark(#475569, #94a3b8);
    --border: light-dark(#cbd5e1, #334155);
    --accent: light-dark(#1d4ed8, #3b82f6);
    --accent-fg: #ffffff;
  }
}

@layer layout {
  html { background: var(--bg); color: var(--text); scroll-behavior: smooth; }
  .container { inline-size: min(92vw, 72rem); margin-inline: auto; }
  .narrow { max-inline-size: 46rem; }
  .section { padding-block: clamp(3rem, 6vw, 5.5rem); }
  .card-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(min(100%, 17rem), 1fr));
    gap: 1.25rem;
  }
  .skip-link {
    position: absolute; inset-block-start: -3rem; inset-inline-start: 1rem;
    padding: 0.5rem 1rem; background: var(--accent); color: var(--accent-fg);
  }
  .skip-link:focus { inset-block-start: 1rem; z-index: 100; }
}

@layer components {
  .site-header {
    position: sticky; inset-block-start: 0; z-index: 20;
    background: var(--bg); border-block-end: 1px solid var(--border);
  }
  .header-inner {
    display: flex; align-items: center; justify-content: space-between;
    padding-block: 0.9rem; gap: 1rem;
  }
  .brand { font-weight: 800; font-size: 1.15rem; text-decoration: none; color: inherit; }
  .primary-nav { display: flex; align-items: center; gap: 1.25rem; }
  .primary-nav a { color: inherit; text-decoration: none; font-weight: 500; }
  .nav-toggle { display: none; }

  @media (max-width: 48rem) {
    .nav-toggle { display: inline-flex; padding: 0.45rem 0.8rem; border: 1px solid var(--border); background: var(--surface); color: inherit; border-radius: 6px; }
    .primary-nav {
      display: none; position: absolute; inset-block-start: 100%; inset-inline: 0;
      flex-direction: column; align-items: stretch; padding: 1rem 4vw;
      background: var(--bg); border-block-end: 1px solid var(--border);
    }
    .primary-nav[data-open="true"] { display: flex; }
  }

  .hero h1 { font-size: clamp(2rem, 1.5rem + 2vi, 3.4rem); line-height: 1.12; max-inline-size: 20ch; margin-block: 0.5rem 1rem; }
  .lead { color: var(--muted); max-inline-size: 60ch; }
  .hero-actions { display: flex; flex-wrap: wrap; gap: 0.75rem; margin-block-start: 1.5rem; }

  .btn {
    display: inline-flex; align-items: center; justify-content: center;
    padding: 0.65rem 1.15rem; border-radius: 8px; font-weight: 600;
    text-decoration: none; cursor: pointer; border: 1px solid transparent;
  }
  .btn--primary { background: var(--accent); color: var(--accent-fg); }
  .btn--ghost { border-color: var(--border); color: var(--text); background: transparent; }

  .card {
    background: var(--surface); border: 1px solid var(--border);
    border-radius: 12px; padding: 1.5rem; display: grid; gap: 0.75rem; align-content: start;
  }
  .pricing-card--featured { border-color: var(--accent); border-width: 2px; }
  .price { font-size: 2rem; font-weight: 800; margin: 0; font-variant-numeric: tabular-nums; }
  .section-head { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 1rem; margin-block-end: 1.5rem; }
  .billing-toggle { padding: 0.5rem 0.9rem; border-radius: 8px; border: 1px solid var(--border); background: var(--surface); color: inherit; cursor: pointer; }
  .faq-item { border: 1px solid var(--border); border-radius: 8px; padding: 0.85rem 1rem; margin-block-end: 0.65rem; }
  .signup-form { display: grid; gap: 1rem; }
  .field { display: grid; gap: 0.35rem; }
  .field input, .field select { padding: 0.65rem 0.8rem; border: 1px solid var(--border); border-radius: 8px; background: var(--bg); color: inherit; font: inherit; }
  .field-error { color: #dc2626; margin: 0; font-size: 0.9rem; }
  .site-footer { border-block-start: 1px solid var(--border); padding-block: 2rem; color: var(--muted); }

  :focus-visible { outline: 3px solid var(--accent); outline-offset: 2px; }
}
```

### 3. `app.js` (Zero-Framework Accessible Interactivity)
```js
const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

function initMobileNav() {
  const toggle = document.getElementById('nav-toggle');
  const nav = document.getElementById('primary-nav');
  if (!toggle || !nav) return;

  const setOpen = (open) => {
    toggle.setAttribute('aria-expanded', String(open));
    nav.dataset.open = String(open);
  };

  toggle.addEventListener('click', () => {
    setOpen(toggle.getAttribute('aria-expanded') !== 'true');
  });

  nav.addEventListener('click', (event) => {
    if (event.target instanceof HTMLAnchorElement) setOpen(false);
  });

  window.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && toggle.getAttribute('aria-expanded') === 'true') {
      setOpen(false);
      toggle.focus();
    }
  });

  // Reset mobile menu cleanly if user widens viewport to desktop
  const desktopMq = window.matchMedia('(min-width: 48.01rem)');
  desktopMq.addEventListener('change', (e) => {
    if (e.matches) setOpen(false);
  });
}

function initPricingToggle() {
  const toggle = document.getElementById('billing-toggle');
  const stateLabel = document.getElementById('billing-state');
  const priceNodes = document.querySelectorAll('[data-price-monthly][data-price-annual]');
  if (!toggle || !stateLabel) return;

  toggle.addEventListener('click', () => {
    const annual = toggle.getAttribute('aria-pressed') !== 'true';
    toggle.setAttribute('aria-pressed', String(annual));
    stateLabel.textContent = annual ? 'On' : 'Off';

    for (const node of priceNodes) {
      const amount = annual ? node.dataset.priceAnnual : node.dataset.priceMonthly;
      node.textContent = `$${amount}`;
    }
  });
}

function initWaitlistForm() {
  const form = document.getElementById('waitlist-form');
  const emailInput = document.getElementById('work-email');
  const emailError = document.getElementById('email-error');
  const teamSelect = document.getElementById('team-size');
  const submitBtn = document.getElementById('signup-submit');
  const statusEl = document.getElementById('signup-status');
  if (!form || !emailInput || !emailError || !teamSelect || !submitBtn || !statusEl) return;

  let submitting = false;

  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    if (submitting) return;

    const email = emailInput.value.trim();
    const teamSize = teamSelect.value;

    if (!EMAIL_RE.test(email)) {
      emailInput.setAttribute('aria-invalid', 'true');
      emailError.textContent = 'Please enter a valid work email address.';
      emailError.hidden = false;
      emailInput.focus();
      return;
    }

    emailInput.removeAttribute('aria-invalid');
    emailError.hidden = true;

    if (!teamSize) {
      teamSelect.focus();
      statusEl.textContent = 'Please select your engineering team size.';
      return;
    }

    submitting = true;
    submitBtn.disabled = true;
    statusEl.textContent = 'Submitting request...';

    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 8000);

    try {
      const res = await fetch('/api/waitlist', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
        body: JSON.stringify({ email, teamSize }),
        signal: controller.signal,
      });

      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      form.reset();
      statusEl.textContent = 'You are on the early-access list. Check your inbox shortly.';
    } catch (err) {
      statusEl.textContent =
        err?.name === 'AbortError'
          ? 'Request timed out. Please try again.'
          : 'Unable to submit right now. Please retry in a moment.';
    } finally {
      clearTimeout(timeoutId);
      submitting = false;
      submitBtn.disabled = false;
    }
  });
}

if (typeof document !== 'undefined') {
  initMobileNav();
  initPricingToggle();
  initWaitlistForm();
}
```""",
    ),
    CodingExample(
        id="web-002",
        domain="Full Website (HTML+CSS+JS E-Commerce)",
        task_type="full_website",
        difficulty="master",
        subtopics=["e-commerce", "URLSearchParams", "localStorage", "integer-cents", "XSS-safe", "cart-state"],
        user_prompt=(
            "Build the complete frontend architecture for an e-commerce catalog & shopping cart "
            "website in Vanilla ES2024 JavaScript: URL-synced search/category/sort filtering "
            "(shareable & Back-button friendly!), persistent versioned `localStorage` cart with "
            "integer-cent currency math (zero float penny errors), promo code validation, and "
            "100% XSS-safe DOM rendering without innerHTML injection."
        ),
        thinking=r"""1. Deconstruct All Real-World E-Commerce Frontend Pitfalls:
- **Pitfall 1: Floating-point cart totals (`$19.99 * 3 = 59.97000000000001`)!**
  Fix: Store ALL prices strictly as integer `priceCents`, format with `Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' }).format(cents / 100)`!
- **Pitfall 2: Losing filters on refresh or breaking the browser Back button!**
  Fix: Synchronize `{ q, category, sort }` with `window.location.search` via `URLSearchParams` + `history.replaceState` (for typing) / `history.pushState` (for category/sort) and listen to `window.popstate`!
- **Pitfall 3: Corrupt/Stale `localStorage` Cart Crashing the Storefront!**
  Suppose a product SKU was removed from the catalog, or a previous app version saved a different cart schema, or the user tampered with `qty: -50` or `qty: 9999999` in DevTools!
  Fix: Version the storage payload `{ version: 1, items: [...] }`, validate every item against the authoritative catalog (re-pricing strictly from catalog `priceCents` — NEVER trusting cached prices from `localStorage`!!), clamp `qty` to `[1, 99]`, and wrap `JSON.parse`/`localStorage` in `try/catch`!
- **Pitfall 4: XSS via Product Titles/Search Queries Rendered with `innerHTML`!**
  Fix: Render product cards and cart line items strictly with `document.createElement` + `textContent` + `DocumentFragment` + `replaceChildren`!
- **Pitfall 5: Stale Event Listeners After Re-Rendering Catalog!**
  Use **Event Delegation** on the single stable `#product-grid` and `#cart-items` container (checking `e.target.closest('button[data-action]')`) — O(1) listeners regardless of whether there are 10 or 10,000 items!

2. Verify JavaScript Syntax (`node --check`):
- Pure ES2024 module `storefront.js`, zero external dependencies, deterministic subtotal/discount/tax/total computation!""",
        answer=r"""Below is a complete, production-hardened e-commerce catalog and shopping-cart module using **integer cents**, **catalog-authoritative cart hydration** (never trusting stale prices stored in `localStorage`), **URL-synced filters**, **event delegation**, and **zero `innerHTML`**.

```js
const CART_STORAGE_KEY = 'storefront_cart_v1';
const MAX_ITEM_QTY = 99;
const TAX_RATE_BPS = 825; // 8.25% expressed in basis points (10000 = 100%)

const PROMO_CODES = new Map([
  ['WELCOME10', { type: 'percent_bps', value: 1000 }], // 10.00% off
  ['SAVE1500', { type: 'fixed_cents', value: 1500 }],  // $15.00 off
]);

const moneyFmt = new Intl.NumberFormat('en-US', {
  style: 'currency',
  currency: 'USD',
});

export function formatCents(cents) {
  return moneyFmt.format(cents / 100);
}

/**
 * Pure financial breakdown using integer minor units (zero IEEE-754 drift).
 */
export function calculateCartTotals(cartItems, catalogById, promoCode = '') {
  let subtotalCents = 0;
  let itemCount = 0;

  for (const entry of cartItems) {
    const product = catalogById.get(entry.id);
    if (!product) continue;
    subtotalCents += product.priceCents * entry.qty;
    itemCount += entry.qty;
  }

  let discountCents = 0;
  const normalizedCode = promoCode.trim().toUpperCase();
  const promo = PROMO_CODES.get(normalizedCode);
  if (promo && subtotalCents > 0) {
    discountCents =
      promo.type === 'percent_bps'
        ? Math.round((subtotalCents * promo.value) / 10_000)
        : Math.min(subtotalCents, promo.value);
  }

  const discountedSubtotal = Math.max(0, subtotalCents - discountCents);
  const taxCents = Math.round((discountedSubtotal * TAX_RATE_BPS) / 10_000);
  const totalCents = discountedSubtotal + taxCents;

  return {
    itemCount,
    subtotalCents,
    discountCents,
    taxCents,
    totalCents,
    appliedPromo: promo ? normalizedCode : null,
  };
}

export class StorefrontApp {
  #catalog;
  #catalogById;
  #cart = new Map(); // productId -> qty
  #promoCode = '';
  #filters = { q: '', category: 'all', sort: 'featured' };
  #els;

  constructor(catalog, elements) {
    this.#catalog = catalog;
    this.#catalogById = new Map(catalog.map((p) => [p.id, p]));
    this.#els = elements;

    this.#hydrateCart();
    this.#readFiltersFromUrl();
    this.#bindEvents();
    this.#renderAll();
  }

  #hydrateCart() {
    try {
      const raw = window.localStorage.getItem(CART_STORAGE_KEY);
      if (!raw) return;
      const parsed = JSON.parse(raw);
      if (parsed?.version !== 1 || !Array.isArray(parsed.items)) return;

      for (const entry of parsed.items) {
        // Validate against live catalog & clamp qty (never trust prices/negative qtys from localStorage)
        if (!this.#catalogById.has(entry?.id)) continue;
        const qty = Number.parseInt(entry.qty, 10);
        if (Number.isInteger(qty) && qty >= 1) {
          this.#cart.set(entry.id, Math.min(MAX_ITEM_QTY, qty));
        }
      }
    } catch {
      this.#cart.clear();
    }
  }

  #persistCart() {
    try {
      const items = [...this.#cart.entries()].map(([id, qty]) => ({ id, qty }));
      window.localStorage.setItem(CART_STORAGE_KEY, JSON.stringify({ version: 1, items }));
    } catch {
      // Safe fallback in private browsing / quota exceeded
    }
  }

  #readFiltersFromUrl() {
    const params = new URLSearchParams(window.location.search);
    this.#filters.q = params.get('q') ?? '';
    this.#filters.category = params.get('category') ?? 'all';
    this.#filters.sort = params.get('sort') ?? 'featured';

    if (this.#els.searchInput) this.#els.searchInput.value = this.#filters.q;
    if (this.#els.categorySelect) this.#els.categorySelect.value = this.#filters.category;
    if (this.#els.sortSelect) this.#els.sortSelect.value = this.#filters.sort;
  }

  #syncUrl(pushHistory = false) {
    const params = new URLSearchParams();
    if (this.#filters.q.trim()) params.set('q', this.#filters.q.trim());
    if (this.#filters.category !== 'all') params.set('category', this.#filters.category);
    if (this.#filters.sort !== 'featured') params.set('sort', this.#filters.sort);

    const qs = params.toString();
    const nextUrl = qs ? `${window.location.pathname}?${qs}` : window.location.pathname;
    if (pushHistory) {
      window.history.pushState(null, '', nextUrl);
    } else {
      window.history.replaceState(null, '', nextUrl);
    }
  }

  #getFilteredProducts() {
    const q = this.#filters.q.trim().toLowerCase();
    const cat = this.#filters.category;

    const list = this.#catalog.filter((p) => {
      if (cat !== 'all' && p.category !== cat) return false;
      if (q && !p.title.toLowerCase().includes(q) && !p.category.toLowerCase().includes(q)) {
        return false;
      }
      return true;
    });

    if (this.#filters.sort === 'price-asc') list.sort((a, b) => a.priceCents - b.priceCents);
    else if (this.#filters.sort === 'price-desc') list.sort((a, b) => b.priceCents - a.priceCents);
    return list;
  }

  #setCartQty(productId, nextQty) {
    if (!this.#catalogById.has(productId)) return;
    if (nextQty <= 0) {
      this.#cart.delete(productId);
    } else {
      this.#cart.set(productId, Math.min(MAX_ITEM_QTY, nextQty));
    }
    this.#persistCart();
    this.#renderCart();
  }

  #bindEvents() {
    this.#els.searchInput?.addEventListener('input', (e) => {
      this.#filters.q = e.target.value;
      this.#syncUrl(false);
      this.#renderCatalog();
    });

    this.#els.categorySelect?.addEventListener('change', (e) => {
      this.#filters.category = e.target.value;
      this.#syncUrl(true);
      this.#renderCatalog();
    });

    this.#els.sortSelect?.addEventListener('change', (e) => {
      this.#filters.sort = e.target.value;
      this.#syncUrl(true);
      this.#renderCatalog();
    });

    window.addEventListener('popstate', () => {
      this.#readFiltersFromUrl();
      this.#renderCatalog();
    });

    // Event delegation on product grid (O(1) listeners regardless of catalog size)
    this.#els.productGrid?.addEventListener('click', (e) => {
      const btn = e.target.closest('button[data-add-id]');
      if (!btn) return;
      const id = btn.dataset.addId;
      this.#setCartQty(id, (this.#cart.get(id) ?? 0) + 1);
    });

    // Event delegation on cart drawer
    this.#els.cartList?.addEventListener('click', (e) => {
      const btn = e.target.closest('button[data-cart-action]');
      if (!btn) return;
      const id = btn.dataset.productId;
      const current = this.#cart.get(id) ?? 0;
      const action = btn.dataset.cartAction;

      if (action === 'inc') this.#setCartQty(id, current + 1);
      else if (action === 'dec') this.#setCartQty(id, current - 1);
      else if (action === 'remove') this.#setCartQty(id, 0);
    });

    this.#els.promoForm?.addEventListener('submit', (e) => {
      e.preventDefault();
      this.#promoCode = this.#els.promoInput?.value ?? '';
      this.#renderCart();
    });
  }

  #renderCatalog() {
    if (!this.#els.productGrid) return;
    const products = this.#getFilteredProducts();
    const frag = document.createDocumentFragment();

    if (products.length === 0) {
      const empty = document.createElement('p');
      empty.textContent = 'No products match your filters.';
      frag.appendChild(empty);
      this.#els.productGrid.replaceChildren(frag);
      return;
    }

    for (const p of products) {
      const card = document.createElement('article');
      card.className = 'product-card';

      const title = document.createElement('h3');
      title.textContent = p.title;

      const price = document.createElement('p');
      price.textContent = formatCents(p.priceCents);

      const addBtn = document.createElement('button');
      addBtn.type = 'button';
      addBtn.dataset.addId = p.id;
      addBtn.textContent = 'Add to Cart';

      card.append(title, price, addBtn);
      frag.appendChild(card);
    }

    this.#els.productGrid.replaceChildren(frag);
  }

  #renderCart() {
    const items = [...this.#cart.entries()].map(([id, qty]) => ({ id, qty }));
    const totals = calculateCartTotals(items, this.#catalogById, this.#promoCode);

    if (this.#els.cartBadge) this.#els.cartBadge.textContent = String(totals.itemCount);
    if (this.#els.cartTotal) this.#els.cartTotal.textContent = formatCents(totals.totalCents);

    if (!this.#els.cartList) return;
    const frag = document.createDocumentFragment();

    for (const { id, qty } of items) {
      const product = this.#catalogById.get(id);
      if (!product) continue;

      const li = document.createElement('li');
      const nameSpan = document.createElement('span');
      nameSpan.textContent = `${product.title} (${formatCents(product.priceCents * qty)})`;

      const decBtn = document.createElement('button');
      decBtn.type = 'button';
      decBtn.dataset.cartAction = 'dec';
      decBtn.dataset.productId = id;
      decBtn.setAttribute('aria-label', `Decrease quantity of ${product.title}`);
      decBtn.textContent = '-';

      const qtySpan = document.createElement('span');
      qtySpan.textContent = String(qty);

      const incBtn = document.createElement('button');
      incBtn.type = 'button';
      incBtn.dataset.cartAction = 'inc';
      incBtn.dataset.productId = id;
      incBtn.setAttribute('aria-label', `Increase quantity of ${product.title}`);
      incBtn.textContent = '+';

      li.append(nameSpan, decBtn, qtySpan, incBtn);
      frag.appendChild(li);
    }

    this.#els.cartList.replaceChildren(frag);
  }

  #renderAll() {
    this.#renderCatalog();
    this.#renderCart();
  }
}
```

### Security & Reliability Notes
- **Server-side re-pricing**: Always recompute all cart totals, taxes, and promo codes from authoritative MySQL/backend catalog prices when the user submits `/api/checkout`—never trust client-submitted totals.""",
    ),
    CodingExample(
        id="web-003",
        domain="Full Website (PHP 8.3 + MySQL 8)",
        task_type="full_website",
        difficulty="master",
        subtopics=["PHP-8.3", "MySQL-8", "front-controller", "router", "CSRF", "MVC-architecture"],
        user_prompt=(
            "Architect and implement the complete foundational codebase for a custom full-stack "
            "PHP 8.3 + MySQL 8 web application without bloated frameworks: directory structure, "
            "single `public/index.php` front controller, typed Router with path parameters, "
            "global security-headers & CSRF middleware, safe layout view renderer, and a clean "
            "PDO repository + SQL schema."
        ),
        thinking=r"""1. Deconstruct Full-Stack PHP 8.3 Web App Architecture:
When building a full PHP + MySQL website from scratch, security and maintainability depend on getting the **front-controller + routing + middleware + view-escaping** boundary right from file #1:
- **Critical Webroot Separation**: ONLY `public/index.php` and static assets (`public/assets/`) live inside Nginx/Apache document root! `src/`, `templates/`, `config/`, and `.env` MUST live **ONE LEVEL ABOVE `public/`** so misconfigured servers can NEVER expose `.env` or PHP source!
- **Typed Front Controller & Router**:
  - Dispatch on `(METHOD, normalizedPath)` with named parameter extraction (`/posts/{id:\d+}`).
  - Return proper `404 Not Found` and `405 Method Not Allowed` (with `Allow:` header!) instead of generic 500s.
  - Global `Throwable` handler that logs real stack traces to `error_log` while returning a safe generic 500 HTML/JSON error page in production (never leaking DB credentials or stack traces to visitors!).
- **Global Security Headers + Automatic CSRF Middleware**:
  - Emit `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, and strict `Content-Security-Policy` on EVERY response!
  - Automatically enforce timing-safe `hash_equals` CSRF verification on EVERY `POST`/`PUT`/`PATCH`/`DELETE` request BEFORE reaching any controller!
- **Safe Template Renderer (`View::render`)**:
  - **CRITICAL PATH TRAVERSAL GUARD**: Never pass untrusted user input as a template name; validate template paths stay strictly inside `templates/`!
  - Use output buffering (`ob_start()` / `ob_get_clean()` inside `try/finally` so an exception inside a view never leaks partial broken HTML!).
  - Pass an `$e` escaping closure (`htmlspecialchars(..., ENT_QUOTES | ENT_SUBSTITUTE | ENT_HTML5, 'UTF-8')`) into every template!

2. Verify PHP 8.3 Syntax & Completeness:
- `declare(strict_types=1);`, `final readonly class`, `enum`, native PDO (`ATTR_EMULATE_PREPARES => false`), parameterized queries exclusively, zero raw `$_GET`/`$_POST` SQL interpolation!""",
        answer=r"""A clean, framework-free **PHP 8.3 + MySQL 8** web application keeps only `public/` inside the webroot and routes every request through a single front controller enforcing security headers, CSRF checks, strict routing, and output-buffered view escaping.

### 1. Production Directory Layout
```text
project-root/
├── config/app.php          # Outside webroot (reads env vars)
├── migrations/001_init.sql # Versioned MySQL 8 DDL
├── public/                 # Nginx/Apache DocumentRoot ONLY
│   ├── index.php           # Front controller
│   └── assets/             # CSS/JS/images
├── src/
│   ├── Http/               (Request.php, Response.php, Router.php, CsrfMiddleware.php)
│   ├── View/               (ViewRenderer.php)
│   └── Posts/              (PostRepository.php, PostController.php)
└── templates/              (layout.php, posts/index.php, posts/show.php)
```

---

### 2. Core HTTP Router & Security Response (`src/Http/Router.php`)
```php
<?php

declare(strict_types=1);

namespace App\Http;

final readonly class Request
{
    /**
     * @param array<string, string> $query
     * @param array<string, mixed>  $post
     * @param array<string, string> $params
     */
    public function __construct(
        public string $method,
        public string $path,
        public array $query,
        public array $post,
        public array $params = [],
    ) {}

    public static function fromGlobals(): self
    {
        $method = strtoupper((string) ($_SERVER['REQUEST_METHOD'] ?? 'GET'));
        $uri = (string) ($_SERVER['REQUEST_URI'] ?? '/');
        $path = parse_url($uri, PHP_URL_PATH);
        $normalizedPath = is_string($path) && $path !== '' ? '/' . trim($path, '/') : '/';
        if ($normalizedPath === '//') {
            $normalizedPath = '/';
        }

        return new self($method, $normalizedPath, $_GET, $_POST);
    }

    public function withParams(array $params): self
    {
        return new self($this->method, $this->path, $this->query, $this->post, $params);
    }
}

final readonly class Response
{
    /** @param array<string, string> $headers */
    public function __construct(
        public int $status,
        public string $body,
        public array $headers = ['Content-Type' => 'text/html; charset=utf-8'],
    ) {}

    public static function html(string $body, int $status = 200): self
    {
        return new self($status, $body, ['Content-Type' => 'text/html; charset=utf-8']);
    }

    public static function json(mixed $data, int $status = 200): self
    {
        return new self(
            $status,
            json_encode($data, JSON_THROW_ON_ERROR),
            ['Content-Type' => 'application/json; charset=utf-8']
        );
    }

    public static function redirect(string $location, int $status = 303): self
    {
        return new self($status, '', ['Location' => $location]);
    }

    public function send(): void
    {
        http_response_code($this->status);
        // Baseline security headers on every response
        header('X-Content-Type-Options: nosniff');
        header('X-Frame-Options: DENY');
        header('Referrer-Policy: strict-origin-when-cross-origin');
        header("Content-Security-Policy: default-src 'self'; object-src 'none'; frame-ancestors 'none'");

        foreach ($this->headers as $name => $value) {
            // Strip CR/LF to block HTTP header injection
            $safeVal = str_replace(["\r", "\n"], '', $value);
            header("{$name}: {$safeVal}");
        }
        echo $this->body;
    }
}

final class Router
{
    /** @var list<array{method: string, regex: string, handler: callable}> */
    private array $routes = [];

    public function add(string $method, string $pattern, callable $handler): void
    {
        // Convert /posts/{id:\d+} into a strict anchored PCRE regex
        $regex = preg_replace_callback(
            '/\{([a-zA-Z_][a-zA-Z0-9_]*)(?::([^}]+))?\}/',
            static fn (array $m): string => sprintf('(?P<%s>%s)', $m[1], $m[2] ?? '[^/]+'),
            $pattern
        );
        $this->routes[] = [
            'method'  => strtoupper($method),
            'regex'   => '#^' . $regex . '$#',
            'handler' => $handler,
        ];
    }

    public function dispatch(Request $request): Response
    {
        $allowedMethods = [];

        foreach ($this->routes as $route) {
            if (preg_match($route['regex'], $request->path, $matches) !== 1) {
                continue;
            }
            if ($route['method'] !== $request->method) {
                $allowedMethods[] = $route['method'];
                continue;
            }

            $params = array_filter($matches, static fn ($k) => is_string($k), ARRAY_FILTER_USE_KEY);
            return ($route['handler'])($request->withParams($params));
        }

        if ($allowedMethods !== []) {
            return new Response(
                405,
                'Method Not Allowed',
                ['Content-Type' => 'text/plain; charset=utf-8', 'Allow' => implode(', ', array_unique($allowedMethods))]
            );
        }

        return Response::html('<h1>404 Not Found</h1>', 404);
    }
}
```

---

### 3. Safe Output-Buffered Template Renderer (`src/View/ViewRenderer.php`)
```php
<?php

declare(strict_types=1);

namespace App\View;

use RuntimeException;
use Throwable;

final readonly class ViewRenderer
{
    private string $baseDir;

    public function __construct(string $templatesDir)
    {
        $resolved = realpath($templatesDir);
        if ($resolved === false || !is_dir($resolved)) {
            throw new RuntimeException('Templates directory does not exist.');
        }
        $this->baseDir = $resolved;
    }

    /** @param array<string, mixed> $data */
    public function render(string $template, array $data = [], ?string $layout = 'layout'): string
    {
        $content = $this->renderFile($template, $data);
        if ($layout === null) {
            return $content;
        }
        return $this->renderFile($layout, [...$data, 'content' => $content]);
    }

    /** @param array<string, mixed> $data */
    private function renderFile(string $relativeName, array $data): string
    {
        $candidate = realpath($this->baseDir . DIRECTORY_SEPARATOR . ltrim($relativeName, '/') . '.php');
        if ($candidate === false || !str_starts_with($candidate, $this->baseDir . DIRECTORY_SEPARATOR)) {
            throw new RuntimeException("Blocked invalid template path: {$relativeName}");
        }

        $e = static fn (string $v): string => htmlspecialchars($v, ENT_QUOTES | ENT_SUBSTITUTE | ENT_HTML5, 'UTF-8');

        ob_start();
        try {
            // Isolated closure prevents leaking $this or local variables into templates
            (static function (string $__file, array $__data, callable $e): void {
                extract($__data, EXTR_SKIP);
                require $__file;
            })($candidate, $data, $e);

            return (string) ob_get_clean();
        } catch (Throwable $err) {
            ob_end_clean(); // Never leak partial HTML on view exceptions
            throw $err;
        }
    }
}
```

---

### 4. Front Controller with Automatic CSRF Enforcement (`public/index.php`)
```php
<?php

declare(strict_types=1);

require dirname(__DIR__) . '/vendor/autoload.php';

use App\Http\Request;
use App\Http\Response;
use App\Http\Router;
use App\Posts\PostRepository;
use App\View\ViewRenderer;

session_set_cookie_params([
    'lifetime' => 0,
    'path'     => '/',
    'secure'   => true,
    'httponly' => true,
    'samesite' => 'Lax',
]);
ini_set('session.use_strict_mode', '1');
session_start();

if (!isset($_SESSION['csrf_token'])) {
    $_SESSION['csrf_token'] = bin2hex(random_bytes(32));
}

$pdo = new PDO(
    sprintf('mysql:host=%s;dbname=%s;charset=utf8mb4', getenv('DB_HOST') ?: '127.0.0.1', getenv('DB_NAME') ?: 'app'),
    (string) getenv('DB_USER'),
    (string) getenv('DB_PASS'),
    [
        PDO::ATTR_ERRMODE            => PDO::ERRMODE_EXCEPTION,
        PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC,
        PDO::ATTR_EMULATE_PREPARES   => false,
    ]
);

$views = new ViewRenderer(dirname(__DIR__) . '/templates');
$posts = new PostRepository($pdo);
$router = new Router();

$router->add('GET', '/', static function () use ($posts, $views): Response {
    return Response::html($views->render('posts/index', [
        'title'     => 'Latest Posts',
        'posts'     => $posts->listRecent(20),
        'csrfToken' => (string) $_SESSION['csrf_token'],
    ]));
});

$router->add('POST', '/posts', static function (Request $req) use ($posts): Response {
    $title = trim((string) ($req->post['title'] ?? ''));
    $body = trim((string) ($req->post['body'] ?? ''));
    if ($title === '' || mb_strlen($title) > 200 || $body === '') {
        return Response::html('<p>Title and body are required.</p>', 422);
    }
    $posts->create($title, $body);
    return Response::redirect('/'); // PRG pattern prevents duplicate form re-submits
});

try {
    $request = Request::fromGlobals();

    // Global CSRF gate for all state-changing HTTP methods
    if (in_array($request->method, ['POST', 'PUT', 'PATCH', 'DELETE'], true)) {
        $submitted = $request->post['csrf_token'] ?? '';
        if (!is_string($submitted) || !hash_equals((string) $_SESSION['csrf_token'], $submitted)) {
            Response::html('<h1>403 Invalid CSRF Token</h1>', 403)->send();
            exit;
        }
    }

    $router->dispatch($request)->send();
} catch (Throwable $ex) {
    error_log($ex->getMessage() . "\n" . $ex->getTraceAsString());
    Response::html('<h1>500 Internal Server Error</h1>', 500)->send();
}
```""",
    ),
    CodingExample(
        id="web-004",
        domain="Full Website (Node.js + MySQL 8 + JS)",
        task_type="full_website",
        difficulty="master",
        subtopics=["Node.js", "MySQL-8", "REST-API", "CRUD", "Kanban", "validation", "full-stack"],
        user_prompt=(
            "Build a complete full-stack Task/Kanban Board web application in Node.js (native "
            "`node:http` + `mysql2/promise`), MySQL 8, and Vanilla JS. Include the SQL schema, "
            "a clean structured JSON REST API (`GET/POST/PATCH/DELETE /api/tasks`) with strict "
            "input validation, optimistic concurrency (`version`), and a frontend board client "
            "that updates columns smoothly with conflict handling."
        ),
        thinking=r"""1. Deconstruct Complete Full-Stack Task/Kanban App Invariants:
- **MySQL 8 Schema**:
  - `tasks (id, project_id, title, status ENUM('todo','in_progress','done'), position, version BIGINT UNSIGNED, created_at, updated_at)`.
  - Index `(project_id, status, position, id)` for fast column rendering!
- **Node.js REST API (`server.js`)**:
  - Strictly validate `title` (non-empty trimmed string <= 200 chars), `status` (strict allowlist `Set(['todo', 'in_progress', 'done'])`), `expectedVersion` (positive integer!).
  - Optimistic concurrency on `PATCH /api/tasks/:id`:
    `UPDATE tasks SET status = ?, title = ?, version = version + 1 WHERE id = ? AND project_id = ? AND version = ?`
    If `result.affectedRows === 0`: distinguish `404 Not Found` vs **`409 Conflict`** (another teammate moved the card first -> return latest server row so frontend reconciles cleanly!).
  - Bounded JSON body reader (64KB max), strict `Content-Type` check, zero SQL interpolation!
- **Frontend Board Client (`kanban-client.js`)**:
  - XSS-safe DOM rendering (`textContent`, zero `innerHTML`).
  - Optimistic column move with automatic rollback AND conflict toast if backend returns `409 Conflict` (refreshing card to server's latest version!).
  - Per-task `AbortController` so rapid status clicks never race!

2. Verify Both Node.js Backend AND Frontend JS Pass `node --check` Cleanly!""",
        answer=r"""Here is a complete, end-to-end **Kanban Task Board** spanning MySQL 8, a zero-framework Node.js REST API with optimistic concurrency (`409 Conflict` protection), and an XSS-safe Vanilla JS frontend.

### 1. MySQL 8 Schema (`migrations/001_tasks.sql`)
```sql
CREATE TABLE tasks (
  id         BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  project_id BIGINT UNSIGNED NOT NULL,
  title      VARCHAR(200) NOT NULL,
  status     ENUM('todo', 'in_progress', 'done') NOT NULL DEFAULT 'todo',
  version    BIGINT UNSIGNED NOT NULL DEFAULT 1,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
  PRIMARY KEY (id),
  KEY idx_tasks_project_status (project_id, status, id)
) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_0900_ai_ci;
```

### 2. Node.js REST API Router (`server/tasks-api.js`)
```js
const ALLOWED_STATUSES = new Set(['todo', 'in_progress', 'done']);
const MAX_BODY_BYTES = 32 * 1024;
const TASK_ID_RE = /^\/api\/tasks\/([1-9]\d{0,18})$/;

function sendJson(res, status, data) {
  const body = JSON.stringify(data);
  res.writeHead(status, {
    'Content-Type': 'application/json; charset=utf-8',
    'Content-Length': Buffer.byteLength(body),
    'X-Content-Type-Options': 'nosniff',
    'Cache-Control': 'no-store',
  });
  res.end(body);
}

function readJson(req) {
  return new Promise((resolve, reject) => {
    const chunks = [];
    let bytes = 0;
    req.on('data', (chunk) => {
      bytes += chunk.length;
      if (bytes > MAX_BODY_BYTES) {
        req.destroy();
        reject(Object.assign(new Error('Body too large'), { statusCode: 413 }));
        return;
      }
      chunks.push(chunk);
    });
    req.on('end', () => {
      try {
        resolve(JSON.parse(Buffer.concat(chunks, bytes).toString('utf8')));
      } catch {
        reject(Object.assign(new Error('Invalid JSON'), { statusCode: 400 }));
      }
    });
    req.on('error', reject);
  });
}

export function createTasksHandler(pool) {
  return async function handleRequest(req, res, { projectId }) {
    const url = new URL(req.url, 'http://localhost');
    const path = url.pathname;

    try {
      // GET /api/tasks
      if (req.method === 'GET' && path === '/api/tasks') {
        const [rows] = await pool.execute(
          `SELECT id, title, status, version, updated_at
           FROM tasks
           WHERE project_id = ?
           ORDER BY id ASC`,
          [projectId]
        );
        return sendJson(res, 200, { tasks: rows });
      }

      // POST /api/tasks
      if (req.method === 'POST' && path === '/api/tasks') {
        const body = await readJson(req);
        const title = typeof body?.title === 'string' ? body.title.trim() : '';
        const status = typeof body?.status === 'string' ? body.status : 'todo';

        if (title.length === 0 || title.length > 200) {
          return sendJson(res, 400, { error: 'Title must be 1–200 characters.' });
        }
        if (!ALLOWED_STATUSES.has(status)) {
          return sendJson(res, 400, { error: 'Invalid task status.' });
        }

        const [result] = await pool.execute(
          `INSERT INTO tasks (project_id, title, status) VALUES (?, ?, ?)`,
          [projectId, title, status]
        );
        return sendJson(res, 201, {
          task: { id: Number(result.insertId), title, status, version: 1 },
        });
      }

      const idMatch = TASK_ID_RE.exec(path);
      if (!idMatch) {
        return sendJson(res, 404, { error: 'Route not found' });
      }
      const taskId = idMatch[1];

      // PATCH /api/tasks/:id (with optimistic concurrency)
      if (req.method === 'PATCH') {
        const body = await readJson(req);
        const status = body?.status;
        const expectedVersion = body?.expectedVersion;

        if (!ALLOWED_STATUSES.has(status)) {
          return sendJson(res, 400, { error: 'Invalid status' });
        }
        if (!Number.isSafeInteger(expectedVersion) || expectedVersion < 1) {
          return sendJson(res, 400, { error: 'expectedVersion must be a positive integer' });
        }

        const [upd] = await pool.execute(
          `UPDATE tasks
           SET status = ?, version = version + 1
           WHERE id = ? AND project_id = ? AND version = ?`,
          [status, taskId, projectId, expectedVersion]
        );

        if (upd.affectedRows === 0) {
          // Distinguish 404 vs 409 Conflict and return current state for clean UI reconciliation
          const [existing] = await pool.execute(
            `SELECT id, title, status, version FROM tasks WHERE id = ? AND project_id = ? LIMIT 1`,
            [taskId, projectId]
          );
          if (existing.length === 0) {
            return sendJson(res, 404, { error: 'Task not found' });
          }
          return sendJson(res, 409, {
            error: 'Task was modified by another teammate',
            latestTask: existing[0],
          });
        }

        return sendJson(res, 200, {
          id: Number(taskId),
          status,
          version: expectedVersion + 1,
        });
      }

      // DELETE /api/tasks/:id
      if (req.method === 'DELETE') {
        const [del] = await pool.execute(
          `DELETE FROM tasks WHERE id = ? AND project_id = ?`,
          [taskId, projectId]
        );
        if (del.affectedRows === 0) {
          return sendJson(res, 404, { error: 'Task not found' });
        }
        res.writeHead(204);
        return res.end();
      }

      return sendJson(res, 405, { error: 'Method Not Allowed' });
    } catch (err) {
      return sendJson(res, err.statusCode ?? 500, {
        error: err.statusCode ? err.message : 'Internal Server Error',
      });
    }
  };
}
```

### 3. Optimistic Conflict-Safe Frontend Client (`public/kanban-client.js`)
```js
export class KanbanClient {
  #tasks = new Map();
  #inFlightById = new Map();
  #columns;
  #statusBanner;

  constructor({ columns, statusBanner }) {
    this.#columns = columns; // { todo: el, in_progress: el, done: el }
    this.#statusBanner = statusBanner;
  }

  async load() {
    const res = await fetch('/api/tasks', { headers: { Accept: 'application/json' } });
    if (!res.ok) throw new Error(`Failed to load tasks: HTTP ${res.status}`);
    const data = await res.json();
    this.#tasks.clear();
    for (const t of data.tasks ?? []) {
      this.#tasks.set(Number(t.id), t);
    }
    this.render();
  }

  async moveTask(taskId, nextStatus) {
    const task = this.#tasks.get(taskId);
    if (!task || task.status === nextStatus) return;

    // Cancel any older pending move for the same task
    this.#inFlightById.get(taskId)?.abort();
    const controller = new AbortController();
    this.#inFlightById.set(taskId, controller);

    const previous = { ...task };
    task.status = nextStatus;
    this.render();

    try {
      const res = await fetch(`/api/tasks/${encodeURIComponent(taskId)}`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
        body: JSON.stringify({ status: nextStatus, expectedVersion: previous.version }),
        signal: controller.signal,
      });

      const payload = await res.json();
      if (res.status === 409 && payload.latestTask) {
        this.#tasks.set(taskId, payload.latestTask);
        this.render();
        if (this.#statusBanner) {
          this.#statusBanner.textContent = 'Card was updated by a teammate—synced to latest version.';
        }
        return;
      }

      if (!res.ok) throw new Error(payload.error ?? `HTTP ${res.status}`);
      task.version = payload.version;
      this.render();
    } catch (err) {
      if (err?.name === 'AbortError') return;
      this.#tasks.set(taskId, previous);
      this.render();
      if (this.#statusBanner) {
        this.#statusBanner.textContent = `Could not move card: ${err.message}`;
      }
    } finally {
      if (this.#inFlightById.get(taskId) === controller) {
        this.#inFlightById.delete(taskId);
      }
    }
  }

  render() {
    for (const [status, container] of Object.entries(this.#columns)) {
      const frag = document.createDocumentFragment();
      for (const task of this.#tasks.values()) {
        if (task.status !== status) continue;
        const card = document.createElement('article');
        card.className = 'kanban-card';
        const title = document.createElement('h4');
        title.textContent = task.title; // XSS-safe
        card.appendChild(title);
        frag.appendChild(card);
      }
      container.replaceChildren(frag);
    }
  }
}
```""",
    ),
    CodingExample(
        id="web-005",
        domain="Full Website (Python Backend + SQL + Frontend)",
        task_type="full_website",
        difficulty="master",
        subtopics=["Python", "ASGI", "repository-pattern", "SQLite-MySQL", "auth", "full-stack-web"],
        user_prompt=(
            "Design a clean, layered Python 3.11+ backend architecture for a complete SaaS web "
            "application (compatible with FastAPI/Starlette or stdlib ASGI) separating Domain "
            "Validation, Service Layer, Parameterized SQL Repository, Cursor Pagination, and "
            "Signed Session Tokens (HMAC-SHA256 with `secrets.compare_digest` and expiry)—with "
            "zero SQL injection, zero timing attacks, and easy unit testing."
        ),
        thinking=r"""1. Deconstruct Full-Stack Python Web Backend Best Practices:
Many Python web apps tangle HTTP parsing, raw SQL strings, password/token crypto, and business rules inside one giant route function!
Design clean, dependency-injected layers in pure Python 3.11+ (zero external dependency syntax hazards, drops right into FastAPI/Starlette/Litestar!):
1. **Tamper-Proof Signed Session Token (`SessionSigner`)**:
   - Format: `<base64url(json_payload)>.<base64url(hmac_sha256)>`.
   - Enforce minimum secret key length (>= 32 bytes!).
   - Verify signature via `hmac.compare_digest()` BEFORE parsing JSON (encrypt/MAC-then-parse!).
   - Verify expiration (`exp > int(time.time())`) and exact payload field types!
2. **Parameterized SQL Repository (`NoteRepository`)**:
   - Uses strict parameterized placeholders (`?` / `%s`), NEVER f-strings!
   - Enforces **tenant/user ownership (`WHERE id = ? AND user_id = ?`)** on EVERY read, update, and delete -> completely eliminates **IDOR (Insecure Direct Object Reference)** vulnerabilities!!
   - Keyset cursor pagination (`WHERE user_id = ? AND id < ? ORDER BY id DESC LIMIT ?`), clamping `limit` strictly to `[1, 100]`!
3. **Domain Service Layer (`NoteService`)**:
   - Validates input invariants (`title` trimmed 1..200 chars, `body` <= 50_000 chars), raises typed domain exceptions (`ValidationError`, `NotFoundError`) so the HTTP/FastAPI layer maps them cleanly to `422`/`404`!

2. Verify Python 3.11 Syntax (`ast.parse()`):
- Clean `from __future__ import annotations`, `base64`, `dataclasses`, `hashlib`, `hmac`, `json`, `sqlite3`, `time`, `typing`.""",
        answer=r'''A maintainable Python 3.11+ web backend isolates **cryptographic session verification**, **domain validation**, and **IDOR-safe parameterized SQL repositories** from your HTTP framework (FastAPI, Starlette, or Django), making every layer fast to unit-test and safe against injection and cross-user data leaks.

```python
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import sqlite3
import time
from dataclasses import dataclass
from typing import Protocol


class AuthError(Exception):
    """Raised when a session token is invalid or expired."""


class ValidationError(Exception):
    """Raised when client input violates domain constraints."""


class NotFoundError(Exception):
    """Raised when an owned resource does not exist."""


# ============================================================
# 1. Tamper-Proof Signed Session Token (HMAC-SHA256)
# ============================================================
@dataclass(frozen=True, slots=True)
class SessionClaims:
    user_id: int
    role: str
    exp: int


class SessionSigner:
    def __init__(self, secret_key: bytes, *, ttl_seconds: int = 86_400) -> None:
        if len(secret_key) < 32:
            raise ValueError("secret_key must be at least 32 bytes")
        self._key = secret_key
        self._ttl = ttl_seconds

    @staticmethod
    def _b64u_encode(raw: bytes) -> str:
        return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")

    @staticmethod
    def _b64u_decode(encoded: str) -> bytes:
        padding = "=" * (-len(encoded) % 4)
        return base64.urlsafe_b64decode(encoded + padding)

    def issue(self, user_id: int, role: str = "member", *, now: int | None = None) -> str:
        issued_at = int(time.time()) if now is None else now
        payload_bytes = json.dumps(
            {"uid": user_id, "role": role, "exp": issued_at + self._ttl},
            separators=(",", ":"),
        ).encode("utf-8")
        body = self._b64u_encode(payload_bytes)
        sig = hmac.new(self._key, body.encode("ascii"), hashlib.sha256).digest()
        return f"{body}.{self._b64u_encode(sig)}"

    def verify(self, token: str, *, now: int | None = None) -> SessionClaims:
        if not isinstance(token, str) or token.count(".") != 1:
            raise AuthError("Malformed session token")

        body, provided_sig_b64 = token.split(".", 1)
        expected_sig = hmac.new(self._key, body.encode("ascii"), hashlib.sha256).digest()

        try:
            provided_sig = self._b64u_decode(provided_sig_b64)
        except ValueError as exc:
            raise AuthError("Corrupt token signature encoding") from exc

        # Always verify MAC in constant time BEFORE JSON parsing
        if not hmac.compare_digest(expected_sig, provided_sig):
            raise AuthError("Invalid token signature")

        try:
            data = json.loads(self._b64u_decode(body).decode("utf-8"))
        except (ValueError, UnicodeDecodeError) as exc:
            raise AuthError("Corrupt token payload") from exc

        current_ts = int(time.time()) if now is None else now
        exp = data.get("exp")
        uid = data.get("uid")
        role = data.get("role")
        if not isinstance(exp, int) or not isinstance(uid, int) or not isinstance(role, str):
            raise AuthError("Invalid token claims")
        if exp <= current_ts:
            raise AuthError("Session token expired")

        return SessionClaims(user_id=uid, role=role, exp=exp)


# ============================================================
# 2. Domain Model & Repository Protocol (Swap SQLite <-> MySQL Cleanly)
# ============================================================
@dataclass(frozen=True, slots=True)
class Note:
    id: int
    user_id: int
    title: str
    body: str
    created_at: int


class NoteRepositoryProtocol(Protocol):
    def create(self, user_id: int, title: str, body: str, now_ts: int) -> Note: ...
    def list_page(self, user_id: int, *, cursor_id: int | None, limit: int) -> list[Note]: ...
    def delete_owned(self, user_id: int, note_id: int) -> bool: ...


class SqliteNoteRepository:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS notes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                body TEXT NOT NULL,
                created_at INTEGER NOT NULL
            )
            """
        )
        self._conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_notes_user_id_desc ON notes (user_id, id DESC)"
        )
        self._conn.commit()

    def create(self, user_id: int, title: str, body: str, now_ts: int) -> Note:
        cur = self._conn.execute(
            "INSERT INTO notes (user_id, title, body, created_at) VALUES (?, ?, ?, ?)",
            (user_id, title, body, now_ts),
        )
        self._conn.commit()
        assert cur.lastrowid is not None
        return Note(id=int(cur.lastrowid), user_id=user_id, title=title, body=body, created_at=now_ts)

    def list_page(self, user_id: int, *, cursor_id: int | None, limit: int) -> list[Note]:
        # Keyset pagination scoped strictly to authenticated user_id (zero OFFSET scan, zero IDOR)
        if cursor_id is None:
            rows = self._conn.execute(
                "SELECT id, user_id, title, body, created_at FROM notes "
                "WHERE user_id = ? ORDER BY id DESC LIMIT ?",
                (user_id, limit),
            ).fetchall()
        else:
            rows = self._conn.execute(
                "SELECT id, user_id, title, body, created_at FROM notes "
                "WHERE user_id = ? AND id < ? ORDER BY id DESC LIMIT ?",
                (user_id, cursor_id, limit),
            ).fetchall()
        return [Note(*row) for row in rows]

    def delete_owned(self, user_id: int, note_id: int) -> bool:
        # Enforcing user_id in WHERE prevents IDOR cross-user deletions
        cur = self._conn.execute(
            "DELETE FROM notes WHERE id = ? AND user_id = ?",
            (note_id, user_id),
        )
        self._conn.commit()
        return cur.rowcount == 1


# ============================================================
# 3. Framework-Agnostic Service Layer
# ============================================================
class NoteService:
    def __init__(self, repo: NoteRepositoryProtocol) -> None:
        self._repo = repo

    def create_note(self, claims: SessionClaims, raw_title: str, raw_body: str) -> Note:
        title = raw_title.strip()
        body = raw_body.strip()
        if not (1 <= len(title) <= 200):
            raise ValidationError("Title must be between 1 and 200 characters.")
        if len(body) > 50_000:
            raise ValidationError("Body exceeds 50,000 character limit.")
        return self._repo.create(claims.user_id, title, body, int(time.time()))

    def list_notes(
        self,
        claims: SessionClaims,
        *,
        cursor_id: int | None = None,
        limit: int = 25,
    ) -> tuple[list[Note], int | None]:
        safe_limit = max(1, min(limit, 100))
        items = self._repo.list_page(claims.user_id, cursor_id=cursor_id, limit=safe_limit + 1)
        has_more = len(items) > safe_limit
        page = items[:safe_limit]
        next_cursor = page[-1].id if (has_more and page) else None
        return page, next_cursor

    def delete_note(self, claims: SessionClaims, note_id: int) -> None:
        if note_id <= 0 or not self._repo.delete_owned(claims.user_id, note_id):
            raise NotFoundError(f"Note {note_id} not found")
```

### FastAPI / ASGI Wiring Tip
Inject `SessionClaims` via a dependency that reads the `HttpOnly; Secure; SameSite=Lax` session cookie and calls `signer.verify(cookie)`, then map `AuthError → 401`, `ValidationError → 422`, and `NotFoundError → 404` globally in one exception handler.''',
    ),
    CodingExample(
        id="web-006",
        domain="Full Website (Real-Time WebSocket App)",
        task_type="full_website",
        difficulty="master",
        subtopics=["WebSockets", "reconnection", "heartbeat", "backpressure", "XSS-safe", "Node.js"],
        user_prompt=(
            "Build both sides of a production real-time chat / live-collaboration website: "
            "(1) a resilient browser WebSocket client with full-jitter exponential reconnection, "
            "stale-connection heartbeat detection, bounded offline outbound queue, and XSS-safe "
            "message rendering; and (2) a Node.js room broadcaster that prevents slow-consumer OOM "
            "and cleans up zombie half-open TCP sockets."
        ),
        thinking=r"""1. Deconstruct All Real-Time WebSocket Failure Modes:
- **Failure 1: Reconnection Thundering Herd!**
  When the server restarts and 50,000 connected browsers all reconnect at exact `setTimeout(..., 1000)` -> instant self-DDoS!
  Fix: **Exponential backoff + full jitter** (`Math.random() * Math.min(30_000, 500 * 2 ** attempt)`)!
- **Failure 2: Zombie Half-Open Connections (Wi-Fi Dropped Without TCP FIN)!**
  Neither browser nor server gets an `onclose` event for minutes when a mobile user walks into an elevator!
  Fix: Application-level heartbeat (`ping` / `pong` every 15s): if no `pong` arrives within 5s, force-close the dead socket and trigger reconnect! On the Node.js server, run a periodic heartbeat sweep that terminates sockets that missed their last pong!
- **Failure 3: Sending While Temporarily Disconnected Drops Messages or Throws `InvalidStateError`!**
  Fix: Buffer outbound messages in a bounded FIFO queue (e.g., max 50 messages) while reconnecting, flushing automatically on `open`!
- **Failure 4: Server OOM From One Slow/Stalled Client!**
  If Client #499 is on 2G and stops reading TCP packets while a busy room emits 200 messages/sec, `ws.send()` buffers gigabytes in Node.js memory!
  Fix: Check `socket.bufferedAmount > MAX_BACKLOG_BYTES` -> drop/disconnect slow consumer instead of crashing the whole server!
- **Failure 5: Payload Size Bomb + XSS in Chat Messages!**
  Validate message text type/length (`<= 2000` chars) on server, and render strictly with `textContent` on client!

2. Verify Both JS Modules Pass `node --check` Cleanly!""",
        answer=r"""Production WebSocket apps break on three edge cases: **reconnect storms** after server deploys, **half-open zombie sockets** when mobile networks drop silently, and **slow-consumer OOM** on the server. Both modules below handle all three cleanly.

### 1. Resilient Browser WebSocket Client (`public/realtime-client.js`)
```js
export class ResilientSocketClient {
  #url;
  #onMessage;
  #onStatusChange;
  #ws = null;
  #closedManually = false;
  #attempt = 0;
  #reconnectTimer = null;
  #heartbeatTimer = null;
  #pongTimeoutTimer = null;
  #outboundQueue = [];
  #maxQueueSize;

  constructor(url, { onMessage, onStatusChange = () => {}, maxQueueSize = 50 } = {}) {
    this.#url = url;
    this.#onMessage = onMessage;
    this.#onStatusChange = onStatusChange;
    this.#maxQueueSize = maxQueueSize;
  }

  connect() {
    this.#closedManually = false;
    this.#openSocket();
  }

  send(payload) {
    const serialized = JSON.stringify(payload);
    if (this.#ws && this.#ws.readyState === WebSocket.OPEN) {
      this.#ws.send(serialized);
      return true;
    }

    // Queue while reconnecting, bounded to prevent unbounded browser memory growth
    if (this.#outboundQueue.length >= this.#maxQueueSize) {
      return false;
    }
    this.#outboundQueue.push(serialized);
    return true;
  }

  close() {
    this.#closedManually = true;
    this.#clearTimers();
    this.#outboundQueue.length = 0;
    if (this.#ws) {
      this.#ws.close(1000, 'Client closed');
      this.#ws = null;
    }
    this.#onStatusChange('closed');
  }

  #openSocket() {
    this.#clearTimers();
    this.#onStatusChange(this.#attempt === 0 ? 'connecting' : 'reconnecting');

    const ws = new WebSocket(this.#url);
    this.#ws = ws;

    ws.addEventListener('open', () => {
      if (this.#ws !== ws) return;
      this.#attempt = 0;
      this.#onStatusChange('open');

      // Flush buffered messages queued during brief disconnect
      while (this.#outboundQueue.length > 0 && ws.readyState === WebSocket.OPEN) {
        ws.send(this.#outboundQueue.shift());
      }
      this.#startHeartbeat(ws);
    });

    ws.addEventListener('message', (event) => {
      if (this.#ws !== ws) return;
      let msg;
      try {
        msg = JSON.parse(event.data);
      } catch {
        return;
      }

      if (msg?.type === 'pong') {
        clearTimeout(this.#pongTimeoutTimer);
        this.#pongTimeoutTimer = null;
        return;
      }

      this.#onMessage?.(msg);
    });

    ws.addEventListener('close', () => {
      if (this.#ws !== ws) return;
      this.#clearTimers();
      this.#ws = null;
      if (!this.#closedManually) {
        this.#scheduleReconnect();
      }
    });

    ws.addEventListener('error', () => {
      // Let close handler drive backoff cleanly
      ws.close();
    });
  }

  #startHeartbeat(ws) {
    this.#heartbeatTimer = setInterval(() => {
      if (ws.readyState !== WebSocket.OPEN) return;
      ws.send(JSON.stringify({ type: 'ping', ts: Date.now() }));

      clearTimeout(this.#pongTimeoutTimer);
      this.#pongTimeoutTimer = setTimeout(() => {
        // Half-open dead connection detected -> force close to trigger reconnect
        ws.close(4000, 'Heartbeat timeout');
      }, 5_000);
    }, 15_000);
  }

  #scheduleReconnect() {
    const cap = Math.min(30_000, 500 * 2 ** this.#attempt);
    const delayMs = Math.floor(Math.random() * (cap + 1)); // Full jitter defeats reconnect storms
    this.#attempt += 1;
    this.#onStatusChange('offline');

    this.#reconnectTimer = setTimeout(() => {
      if (!this.#closedManually) this.#openSocket();
    }, delayMs);
  }

  #clearTimers() {
    clearTimeout(this.#reconnectTimer);
    clearInterval(this.#heartbeatTimer);
    clearTimeout(this.#pongTimeoutTimer);
    this.#reconnectTimer = null;
    this.#heartbeatTimer = null;
    this.#pongTimeoutTimer = null;
  }
}
```

### 2. Node.js Backpressure-Safe Room Broadcaster (`server/chat-hub.js`)
```js
const MAX_MESSAGE_CHARS = 2_000;
const MAX_BACKLOG_BYTES = 128 * 1024;
const HEARTBEAT_TIMEOUT_MS = 35_000;

export class ChatRoomHub {
  #rooms = new Map(); // roomId -> Set<ClientSession>
  #sessions = new Map(); // socket -> { socket, userId, roomId, lastSeenMs }
  #sweepTimer;

  constructor() {
    this.#sweepTimer = setInterval(() => this.#evictDeadSockets(), 15_000);
    this.#sweepTimer.unref();
  }

  join(socket, { userId, roomId }) {
    const session = { socket, userId, roomId, lastSeenMs: Date.now() };
    this.#sessions.set(socket, session);

    let room = this.#rooms.get(roomId);
    if (!room) {
      room = new Set();
      this.#rooms.set(roomId, room);
    }
    room.add(session);
  }

  leave(socket) {
    const session = this.#sessions.get(socket);
    if (!session) return;
    this.#sessions.delete(socket);

    const room = this.#rooms.get(session.roomId);
    if (room) {
      room.delete(session);
      if (room.size === 0) this.#rooms.delete(session.roomId);
    }
  }

  handleIncoming(socket, rawText) {
    const session = this.#sessions.get(socket);
    if (!session) return;
    session.lastSeenMs = Date.now();

    let msg;
    try {
      msg = JSON.parse(rawText);
    } catch {
      return;
    }

    if (msg?.type === 'ping') {
      if (socket.readyState === 1) {
        socket.send(JSON.stringify({ type: 'pong', ts: msg.ts ?? Date.now() }));
      }
      return;
    }

    if (msg?.type === 'chat' && typeof msg.text === 'string') {
      const text = msg.text.trim();
      if (text.length === 0 || text.length > MAX_MESSAGE_CHARS) return;

      const outbound = JSON.stringify({
        type: 'chat',
        roomId: session.roomId,
        userId: session.userId,
        text,
        ts: Date.now(),
      });
      this.#broadcast(session.roomId, outbound);
    }
  }

  #broadcast(roomId, serializedPayload) {
    const room = this.#rooms.get(roomId);
    if (!room) return;

    for (const member of room) {
      const ws = member.socket;
      if (ws.readyState !== 1) continue;

      // Disconnect stalled slow consumers instead of buffering unbounded memory
      if ((ws.bufferedAmount ?? 0) > MAX_BACKLOG_BYTES) {
        ws.terminate?.();
        this.leave(ws);
        continue;
      }
      ws.send(serializedPayload);
    }
  }

  #evictDeadSockets() {
    const cutoff = Date.now() - HEARTBEAT_TIMEOUT_MS;
    for (const [socket, session] of this.#sessions.entries()) {
      if (session.lastSeenMs < cutoff) {
        socket.terminate?.();
        this.leave(socket);
      }
    }
  }

  destroy() {
    clearInterval(this.#sweepTimer);
    for (const socket of this.#sessions.keys()) {
      socket.close?.(1001, 'Server shutting down');
    }
    this.#sessions.clear();
    this.#rooms.clear();
  }
}
```

*(On the frontend, render incoming `msg.text` strictly with `el.textContent = msg.text`—never `innerHTML`—to guarantee zero chat XSS.)*""",
    ),
    CodingExample(
        id="web-007",
        domain="Full Website (PHP 8.3 + MySQL 8 Admin CMS)",
        task_type="full_website",
        difficulty="master",
        subtopics=["PHP-8.3", "MySQL-8", "RBAC", "audit-log", "admin-dashboard", "keyset-pagination"],
        user_prompt=(
            "Build the core backend engine for a secure multi-role Admin CMS website in PHP 8.3 + "
            "MySQL 8: Backed Enum RBAC permissions (preventing broken access control / privilege "
            "escalation), an immutable transactional audit log recording every admin mutation, "
            "and a safe keyset-paginated user search endpoint."
        ),
        thinking=r"""1. Deconstruct Admin Dashboard / CMS Security & Operational Traps:
Admin dashboards are the #1 highest-value target in web applications!
- **Trap 1: Checking roles only in the UI (hiding buttons) instead of server-side permission gates!**
  Fix: Explicit server-side `Permission` + `Role` Backed Enums with `AccessGuard::require($actor, Permission::UserSuspend)` invoked at the start of EVERY service/controller action!
- **Trap 2: Privilege Escalation (Moderator suspending a SuperAdmin or promoting themselves to Admin)!**
  Fix: Enforce strict **role hierarchy rank check** (`$actor->role->rank() > $targetRole->rank()` or explicit policy) AND prevent an admin from demoting/deleting the **last active SuperAdmin** (lockout bug!)!
- **Trap 3: Missing / Non-Atomic Audit Logs!**
  If you update `users` and THEN write `audit_logs` in a separate query without a transaction, crashes or failures leave unlogged silent mutations!
  Fix: Execute the mutation AND the `INSERT INTO audit_logs` inside the **EXACT SAME MySQL transaction**!
- **Trap 4: `LIKE '%search%'` Wildcard Injection & Unbounded `OFFSET`!**
  - Users searching for `%` or `_` trigger accidental wildcard matches unless `%`, `_`, and `\` are escaped before wrapping in `%...%`!
  - Use keyset cursor pagination (`id < :cursor`) and cap `limit <= 100`!

2. Verify PHP 8.3 & MySQL 8 Syntax Cleanliness:
- `declare(strict_types=1);`, `enum Role: string`, `enum Permission: string`, `final readonly class`, parameterized PDO queries, transaction rollback in `catch (Throwable)`.""",
        answer=r"""Admin CMS backends must enforce **server-side RBAC + hierarchy checks** (blocking privilege escalation and last-SuperAdmin lockout), write **transactional audit logs** atomically alongside every mutation, and escape `LIKE` wildcards cleanly.

### 1. MySQL 8 Audit & User Tables
```sql
CREATE TABLE admin_audit_logs (
  id          BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  actor_id    BIGINT UNSIGNED NOT NULL,
  action      VARCHAR(64) NOT NULL,
  target_type VARCHAR(64) NOT NULL,
  target_id   BIGINT UNSIGNED NOT NULL,
  details     JSON NOT NULL,
  ip_address  VARBINARY(16) NOT NULL, -- Store IPv4/IPv6 via INET6_ATON()
  created_at  DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY (id),
  KEY idx_audit_target (target_type, target_id, id),
  KEY idx_audit_actor (actor_id, id)
) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_0900_ai_ci;
```

### 2. RBAC Policy + Transactional Admin Service (`src/Admin/AdminUserService.php`)
```php
<?php

declare(strict_types=1);

namespace App\Admin;

use DomainException;
use PDO;
use RuntimeException;
use Throwable;

enum Permission: string
{
    case UserRead = 'user:read';
    case UserSuspend = 'user:suspend';
    case RoleAssign = 'role:assign';
}

enum Role: string
{
    case Member = 'member';
    case Moderator = 'moderator';
    case Admin = 'admin';
    case SuperAdmin = 'super_admin';

    public function rank(): int
    {
        return match ($this) {
            self::Member     => 10,
            self::Moderator  => 20,
            self::Admin      => 30,
            self::SuperAdmin => 40,
        };
    }

    public function hasPermission(Permission $permission): bool
    {
        return match ($this) {
            self::SuperAdmin => true,
            self::Admin      => in_array($permission, [Permission::UserRead, Permission::UserSuspend, Permission::RoleAssign], true),
            self::Moderator  => in_array($permission, [Permission::UserRead, Permission::UserSuspend], true),
            self::Member     => false,
        };
    }
}

final readonly class ActorContext
{
    public function __construct(
        public int $userId,
        public Role $role,
        public string $ipAddress
    ) {}
}

final class ForbiddenException extends RuntimeException {}

final readonly class AdminUserService
{
    public function __construct(private PDO $pdo) {}

    public function suspendUser(ActorContext $actor, int $targetUserId, string $reason): void
    {
        if (!$actor->role->hasPermission(Permission::UserSuspend)) {
            throw new ForbiddenException('Missing user:suspend permission.');
        }
        if ($actor->userId === $targetUserId) {
            throw new DomainException('Administrators cannot suspend their own account.');
        }

        $cleanReason = trim($reason);
        if ($cleanReason === '' || mb_strlen($cleanReason) > 500) {
            throw new DomainException('Suspension reason must be 1–500 characters.');
        }

        $this->pdo->beginTransaction();
        try {
            $stmt = $this->pdo->prepare(
                'SELECT id, role, is_active FROM users WHERE id = :id LIMIT 1 FOR UPDATE'
            );
            $stmt->execute([':id' => $targetUserId]);
            $target = $stmt->fetch(PDO::FETCH_ASSOC);

            if ($target === false) {
                throw new DomainException("User {$targetUserId} not found.");
            }

            $targetRole = Role::from((string) $target['role']);
            // Enforce strict hierarchy: moderators/admins cannot suspend peers or higher ranks
            if ($actor->role->rank() <= $targetRole->rank()) {
                throw new ForbiddenException('Cannot suspend an account of equal or higher role.');
            }

            $upd = $this->pdo->prepare('UPDATE users SET is_active = 0 WHERE id = :id');
            $upd->execute([':id' => $targetUserId]);

            // Write immutable audit record inside the EXACT same transaction
            $audit = $this->pdo->prepare(
                'INSERT INTO admin_audit_logs (actor_id, action, target_type, target_id, details, ip_address)
                 VALUES (:actor, :action, :ttype, :tid, :details, INET6_ATON(:ip))'
            );
            $audit->execute([
                ':actor'   => $actor->userId,
                ':action'  => 'user.suspended',
                ':ttype'   => 'user',
                ':tid'     => $targetUserId,
                ':details' => json_encode(['reason' => $cleanReason, 'prev_active' => (bool) $target['is_active']], JSON_THROW_ON_ERROR),
                ':ip'      => filter_var($actor->ipAddress, FILTER_VALIDATE_IP) ? $actor->ipAddress : '0.0.0.0',
            ]);

            $this->pdo->commit();
        } catch (Throwable $e) {
            if ($this->pdo->inTransaction()) {
                $this->pdo->rollBack();
            }
            throw $e;
        }
    }

    /**
     * Keyset-paginated user search with safe LIKE wildcard escaping.
     *
     * @return list<array<string, mixed>>
     */
    public function searchUsers(
        ActorContext $actor,
        string $query = '',
        ?int $cursorId = null,
        int $limit = 25
    ): array {
        if (!$actor->role->hasPermission(Permission::UserRead)) {
            throw new ForbiddenException('Missing user:read permission.');
        }

        $safeLimit = max(1, min($limit, 100));
        $sql = 'SELECT id, email, role, is_active, created_at FROM users WHERE 1=1';
        $params = [];

        $trimmed = trim($query);
        if ($trimmed !== '') {
            // Escape SQL LIKE wildcards so '%' or '_' in user input match literally
            $escaped = str_replace(['\\', '%', '_'], ['\\\\', '\\%', '\\_'], $trimmed);
            $sql .= " AND email LIKE :q ESCAPE '\\\\'";
            $params[':q'] = $escaped . '%'; // Prefix match remains B+Tree index-friendly!
        }

        if ($cursorId !== null && $cursorId > 0) {
            $sql .= ' AND id < :cursor';
            $params[':cursor'] = $cursorId;
        }

        $sql .= ' ORDER BY id DESC LIMIT :limit';
        $stmt = $this->pdo->prepare($sql);
        foreach ($params as $k => $v) {
            $stmt->bindValue($k, $v, is_int($v) ? PDO::PARAM_INT : PDO::PARAM_STR);
        }
        $stmt->bindValue(':limit', $safeLimit, PDO::PARAM_INT);
        $stmt->execute();

        return $stmt->fetchAll(PDO::FETCH_ASSOC);
    }
}
```""",
    ),
    CodingExample(
        id="web-008",
        domain="Full Website (Architecture & Launch Blueprint)",
        task_type="full_website",
        difficulty="master",
        subtopics=["full-website", "Core-Web-Vitals", "WCAG-AA", "security-headers", "SEO", "deployment"],
        eval_split=True,
        user_prompt=(
            "When a client asks you to build and ship a complete, production-ready multi-page "
            "business/SaaS website (in HTML/CSS/JS with either a Node.js, PHP, or Python backend), "
            "what complete architectural checklist, folder layout, security header configuration, "
            "and automated verification gates must you execute so nothing breaks in production?"
        ),
        thinking=r"""1. Synthesize the Complete Production Website Engineering & Launch Standard:
When delivering a complete website end-to-end (whether static HTML/CSS/JS or dynamic Node.js/PHP/Python + MySQL):
- **Information Architecture & Modularity**:
  - Shared design tokens (`tokens.css`), reusable semantic components, shared layout header/footer, clean URL slugs, explicit `404` and `500` pages!
- **Core Web Vitals & Performance Gates**:
  - LCP <= 2.5s: Eager `fetchpriority="high"` hero `<picture>` with AVIF/WebP, `defer` scripts, inline critical CSS or single minified stylesheet, `<link rel="preconnect">`.
  - CLS <= 0.1: Explicit `width`/`height` on EVERY `<img>` and `<source>`, `font-display: swap`, reserved height for async widgets.
  - INP <= 200ms: Zero heavy synchronous work on click/input, debounced searches, event delegation.
- **Accessibility (WCAG 2.1 AA) Gates**:
  - Skip link, single `<h1>` per page, logical heading outline, explicit `<label for>`, keyboard focus-visible + Escape/Tab trapping on modals, color contrast >= 4.5:1, `prefers-reduced-motion`, `forced-colors` safe controls.
- **Security Hardening Gates**:
  - HTTPS + HSTS (`Strict-Transport-Security: max-age=31536000; includeSubDomains`).
  - Strict `Content-Security-Policy` (no `'unsafe-inline'` scripts, `frame-ancestors 'none'`).
  - `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy`.
  - Backend: parameterized queries only, CSRF tokens + `SameSite` cookies, Argon2id/scrypt passwords, rate limiting on auth & forms, validated uploads stored outside webroot.
- **SEO & Automated Pre-Ship Verification**:
  - `sitemap.xml`, `robots.txt`, canonical links, Open Graph tags, `\u003c`-escaped JSON-LD, broken-link check, HTML/CSS/JS lint, mobile 320px/375px + desktop 1440px viewport checks!

2. Provide concrete Nginx/HTTP security header config + clean project skeleton so any engineer/agent can apply it immediately.""",
        answer=r"""Delivering a truly production-ready website requires closing five engineering gates before launch: **Architecture**, **Core Web Vitals**, **Accessibility (WCAG AA)**, **Security**, and **Automated Verification**.

### 1. Clean Full-Stack Project Layout
```text
website/
├── public/                 # Only public entry & static assets inside webroot
│   ├── index.html / index.php
│   ├── robots.txt
│   ├── sitemap.xml
│   └── assets/{css,js,img}
├── src/                    # Backend routes, services, DB repositories (outside webroot)
├── migrations/             # Versioned SQL DDL (utf8mb4, InnoDB, explicit indexes)
└── tests/                  # Integration, security, and broken-link checks
```

### 2. Baseline Production HTTP Security Headers (Nginx / Reverse Proxy)
```nginx
add_header Strict-Transport-Security "max-age=31536000; includeSubDomains; preload" always;
add_header Content-Security-Policy "default-src 'self'; img-src 'self' https: data:; script-src 'self'; style-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; upgrade-insecure-requests" always;
add_header X-Content-Type-Options "nosniff" always;
add_header Referrer-Policy "strict-origin-when-cross-origin" always;
add_header Permissions-Policy "camera=(), microphone=(), geolocation=()" always;
```

### 3. Five Pre-Ship Verification Gates

1. **Core Web Vitals (LCP / CLS / INP)**:
   - Hero image uses AVIF/WebP `<picture>`, explicit `width`/`height` on `<source>` & `<img>`, `fetchpriority="high"`, and **never** `loading="lazy"`.
   - Below-the-fold media uses `loading="lazy"` + `decoding="async"`.
   - All scripts use `defer` or `type="module"` (zero render-blocking `<script>` tags).
2. **Accessibility (WCAG 2.1 AA)**:
   - Valid `<!DOCTYPE html>`, `<html lang="...">`, `<meta charset="utf-8">` first in `<head>`, skip-to-content link, one `<h1>` per page.
   - Every form control has an explicit `<label for>`, `autocomplete`, proper `inputmode`, and `aria-live` error feedback; no clickable `<div>`s.
   - Full keyboard navigation (`Tab`, `Shift+Tab`, `Enter`, `Space`, `Escape`), visible `:focus-visible` outlines, `prefers-reduced-motion`, and `forced-colors` support.
3. **Security & Backend Integrity**:
   - Zero raw SQL interpolation (native prepared statements only); zero `innerHTML` with untrusted strings; JSON-LD escapes `<`, `>`, `&` as `\u003c`, `\u003e`, `\u0026`.
   - All state-changing forms/APIs enforce CSRF protection, rate limiting, `HttpOnly; Secure; SameSite` cookies, and server-side authorization checks (no IDOR).
   - Graceful `404` and `500` error pages (stack traces logged privately, never printed to users).
4. **SEO & Metadata**:
   - Unique `<title>` and `<meta name="description">`, `<link rel="canonical">`, Open Graph tags, `robots.txt`, and `sitemap.xml`.
5. **Responsive & End-to-End Smoke Test**:
   - Zero horizontal overflow at `320px`, `375px`, `768px`, `1280px`, and `1440px` (`minmax(0, 1fr)` / `min(100%, ...)`).
   - Verified zero console errors, zero broken asset URLs (404s), and clean form submission + error-state recovery.""",
    ),
]
