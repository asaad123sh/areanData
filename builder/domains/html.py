"""HTML5 Master-Class Deep-Thinking Examples."""

from builder.schema import CodingExample

EXAMPLES: list[CodingExample] = [
    CodingExample(
        id="html-001",
        domain="HTML",
        task_type="feature_engineering",
        difficulty="master",
        subtopics=["dialog", "accessibility", "focus-management", "form-method-dialog", "inert"],
        user_prompt=(
            "Build a production-grade confirmation modal using the native HTML `<dialog>` element "
            "for deleting an account. It must support keyboard accessibility, return the user's "
            "choice cleanly, handle backdrop clicks and Escape properly, and avoid common focus and "
            "form submission pitfalls."
        ),
        thinking=r"""1. Deconstruct Requirements & Hidden Constraints:
- Native `<dialog>` confirmation modal for a destructive action ("Delete Account").
- Must be keyboard-accessible (screen readers, Tab trapping, focus restoration to trigger).
- Must return the user's choice cleanly (`dialog.returnValue`).
- Must handle backdrop click and Escape key cleanly without accidentally confirming deletion.
- Must avoid common HTML `<dialog>` pitfalls.

2. Architectural & API Analysis:
- Native `<dialog>` opened via `showModal()` (NOT `.show()`!) automatically:
  - Places the dialog in the top layer (no `z-index` wars).
  - Makes everything outside the dialog `inert` automatically (blocks Tab focus and screen reader traversal outside the modal).
  - Renders a `::backdrop` pseudo-element.
  - Handles the `Escape` key by firing a cancelable `cancel` event and then closing the dialog.
- Using `<form method="dialog">` inside `<dialog>` lets submit buttons automatically close the dialog and set `dialog.returnValue` to the clicked button's `value` attribute (or `formmethod="dialog"` on individual buttons).

3. Exhaustive Error, Edge-Case & Accessibility Audit:
- **Pitfall 1: Default button submits destructive action on Enter!**
  If the "Delete Account" button comes first in DOM order inside `<form method="dialog">`, pressing Enter inside an input (e.g., confirmation phrase input) will accidentally trigger deletion! Fix: either put the safe "Cancel" button first, OR require typing `"DELETE"` and keep the destructive button disabled until valid, AND ensure Cancel has `formnovalidate` so HTML constraint validation (`required`, `pattern`) never blocks cancelling!
- **Pitfall 2: `autofocus` on the destructive button!**
  Never put `autofocus` on a destructive button—a stray Space/Enter keystroke would delete the account. Put `autofocus` on the safe Cancel button or the non-destructive confirmation input (or the dialog container / close button).
- **Pitfall 3: Escape key leaves stale `returnValue`!**
  In browsers, pressing `Escape` closes the dialog WITHOUT resetting `dialog.returnValue`—if the user previously confirmed or interacted with the dialog, `dialog.returnValue` can retain the OLD value from an earlier open! Fix: explicitly reset `dialog.returnValue = ''` immediately before `showModal()` AND set `dialog.returnValue = 'cancel'` in the `cancel` event handler.
- **Pitfall 4: Backdrop click detection bug!**
  A naive `dialog.addEventListener('click', (e) => { if (e.target === dialog) dialog.close('cancel'); })` breaks if the `<dialog>` itself has padding (clicking the padding inside the visible box has `e.target === dialog`!) or if the user starts selecting text inside the dialog and releases the mouse outside on the backdrop. Fix: wrap all dialog interior content in an inner `.dialog-surface` with `dialog { padding: 0; }`, OR check bounding-box coordinates (`e.clientX`/`e.clientY`), AND verify `mousedown` started on the backdrop (`e.target === dialog`) to prevent drag-selection accidental closes.
- **Pitfall 5: Focus restoration & screen reader semantics.**
  Browsers generally restore focus when `showModal()` closes, EXCEPT if the trigger element was removed or moved, or in older Safari quirks. Explicitly capture `previouslyFocused = document.activeElement` and restore it on `close` if `isConnected`. Also attach `aria-labelledby` (pointing to heading) and `aria-describedby` (pointing to warning copy), NOT `role="dialog"` (redundant on `<dialog>`)—actually `role="alertdialog"` is appropriate for urgent destructive confirmations requiring an explicit decision.
- **Pitfall 6: Background page scrolling.**
  `showModal()` blocks interaction but does NOT prevent background scroll on all browsers unless CSS applies `html:has(dialog[open]) { overflow: hidden; scrollbar-gutter: stable; }`.
- **Pitfall 7: Form reset between opens.**
  If the user types `"DELETE"`, cancels, and reopens the modal, the input still says `"DELETE"` and the button stays enabled! Reset the form and disable the confirm button every time the dialog opens.

4. Mental Trace:
- User clicks "Delete Account" trigger -> JS resets form, clears `returnValue = ''`, disables confirm button, stores `lastTrigger`, calls `dialog.showModal()`.
- Focus lands on Cancel or text input -> Screen reader announces `alertdialog`, title, and warning description.
- User presses Escape -> `cancel` event sets `returnValue = 'cancel'`, dialog closes, `close` handler sees `'cancel'`, restores focus to trigger.
- User clicks Cancel while input is empty -> `formnovalidate` bypasses `required` constraint, closes dialog with `returnValue = 'cancel'`.
- User drags text inside modal and releases outside -> `pointerdown` target was not `dialog`, so modal stays open.
- User clicks cleanly on backdrop -> `pointerdown` and `click` both targeted `dialog`, closes with `'cancel'`.
- User types `DELETE`, clicks "Permanently Delete" -> form validates, closes with `returnValue = 'confirm'`, `close` handler executes the async delete call.

5. Final Verification:
- Valid semantic HTML5, zero inline event handlers (CSP-safe), accessible labels, no stale state, no accidental destructive submits.""",
        answer=r"""Here is a production-grade destructive confirmation modal using native HTML `<dialog>`, designed to prevent stale `returnValue` bugs, accidental destructive submissions, constraint-validation lockouts, and focus/backdrop edge cases.

### HTML
```html
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Account Settings</title>
  <style>
    /* Prevent background scroll without layout shift when modal is open */
    html:has(dialog[open]) {
      overflow: hidden;
      scrollbar-gutter: stable;
    }

    /* Zero padding on <dialog> itself so backdrop clicks only hit the dialog element */
    dialog.confirm-dialog {
      padding: 0;
      border: 1px solid #d0d7de;
      border-radius: 12px;
      max-width: min(92vw, 440px);
      width: 100%;
      box-shadow: 0 20px 50px rgba(0, 0, 0, 0.25);
    }

    dialog.confirm-dialog::backdrop {
      background: rgba(15, 23, 42, 0.6);
      backdrop-filter: blur(2px);
    }

    .dialog-surface {
      padding: 1.5rem;
      display: grid;
      gap: 1rem;
    }

    .dialog-actions {
      display: flex;
      justify-content: flex-end;
      gap: 0.75rem;
      margin-top: 0.5rem;
    }

    .btn-danger {
      background: #dc2626;
      color: #ffffff;
      border: 1px solid transparent;
      padding: 0.5rem 1rem;
      border-radius: 6px;
      cursor: pointer;
    }

    .btn-danger:disabled {
      opacity: 0.5;
      cursor: not-allowed;
    }
  </style>
</head>
<body>
  <main>
    <button type="button" id="open-delete-btn" class="btn-danger">
      Delete Account
    </button>
    <p id="status-region" role="status" aria-live="polite"></p>
  </main>

  <!-- Use role="alertdialog" for destructive confirmations requiring an explicit choice -->
  <dialog
    id="delete-account-dialog"
    class="confirm-dialog"
    role="alertdialog"
    aria-modal="true"
    aria-labelledby="delete-dialog-title"
    aria-describedby="delete-dialog-desc"
  >
    <form method="dialog" id="delete-account-form" class="dialog-surface">
      <header>
        <h2 id="delete-dialog-title">Permanently delete account?</h2>
      </header>

      <p id="delete-dialog-desc">
        This action cannot be undone. All projects, billing records, and API keys
        will be permanently erased. Type <strong>DELETE</strong> below to confirm.
      </p>

      <div>
        <label for="confirm-phrase">Confirmation phrase</label>
        <input
          id="confirm-phrase"
          name="confirmPhrase"
          type="text"
          autocomplete="off"
          spellcheck="false"
          required
          pattern="DELETE"
          aria-describedby="confirm-hint"
        />
        <small id="confirm-hint">Must match DELETE in uppercase.</small>
      </div>

      <menu class="dialog-actions">
        <!--
          Put safe Cancel first or guard with formnovalidate so required/pattern
          validation never blocks cancelling. Autofocus the safe option, never Delete.
        -->
        <button
          type="submit"
          value="cancel"
          formnovalidate
          autofocus
        >
          Cancel
        </button>

        <button
          type="submit"
          id="confirm-delete-btn"
          class="btn-danger"
          value="confirm"
          disabled
        >
          Permanently Delete
        </button>
      </menu>
    </form>
  </dialog>

  <script>
    const openBtn = document.getElementById('open-delete-btn');
    const dialog = document.getElementById('delete-account-dialog');
    const form = document.getElementById('delete-account-form');
    const phraseInput = document.getElementById('confirm-phrase');
    const confirmBtn = document.getElementById('confirm-delete-btn');
    const statusRegion = document.getElementById('status-region');

    let previouslyFocused = null;
    let pointerDownOnBackdrop = false;

    function openDeleteModal() {
      previouslyFocused = document.activeElement;
      form.reset();
      confirmBtn.disabled = true;
      // Clear stale returnValue from any prior open
      dialog.returnValue = '';
      dialog.showModal();
    }

    openBtn.addEventListener('click', openDeleteModal);

    // Enable destructive button only when exact phrase matches
    phraseInput.addEventListener('input', () => {
      confirmBtn.disabled = phraseInput.value !== 'DELETE';
    });

    // Ensure Escape explicitly records 'cancel' rather than retaining a stale value
    dialog.addEventListener('cancel', () => {
      dialog.returnValue = 'cancel';
    });

    // Backdrop click handling immune to drag-selection release outside the modal
    dialog.addEventListener('pointerdown', (event) => {
      pointerDownOnBackdrop = event.target === dialog;
    });

    dialog.addEventListener('click', (event) => {
      if (pointerDownOnBackdrop && event.target === dialog) {
        dialog.close('cancel');
      }
      pointerDownOnBackdrop = false;
    });

    // Single authoritative completion handler for buttons, Escape, and backdrop
    dialog.addEventListener('close', () => {
      const result = dialog.returnValue;

      if (previouslyFocused instanceof HTMLElement && previouslyFocused.isConnected) {
        previouslyFocused.focus();
      }
      previouslyFocused = null;

      if (result === 'confirm') {
        statusRegion.textContent = 'Account deletion requested.';
        // Invoke your authenticated DELETE API call here
      } else {
        statusRegion.textContent = 'Account deletion cancelled.';
      }
    });
  </script>
</body>
</html>
```

### Key Safeguards Included
1. **No stale `returnValue`**: Resetting `dialog.returnValue = ''` before `showModal()` and setting `'cancel'` on the `cancel` event prevents Escape from inheriting a previous `'confirm'` value.
2. **`formnovalidate` on Cancel**: Ensures `required` and `pattern="DELETE"` never trap the user from closing the modal.
3. **Zero-padding `<dialog>` + `pointerdown` guard**: Clicking modal padding or dragging text out onto the backdrop will never accidentally close the dialog.
4. **Safe `autofocus`**: Focus lands on Cancel rather than the destructive action, preventing accidental deletion via stray keypresses.""",
    ),
    CodingExample(
        id="html-002",
        domain="HTML",
        task_type="bug_hunt",
        difficulty="advanced",
        subtopics=["forms", "accessibility", "autocomplete", "inputmode", "validation"],
        user_prompt=(
            "Audit and fix this checkout form HTML. Users report mobile keyboards are wrong, "
            "clicking 'Apply Coupon' submits the entire order, screen readers can't tell what inputs "
            "are for or when errors occur, and password managers fail to autofill shipping and card fields:\n\n"
            "```html\n"
            "<form action=\"/checkout\" method=\"POST\">\n"
            "  <div class=\"section-title\">Shipping</div>\n"
            "  <input type=\"text\" placeholder=\"Full Name\" name=\"n\">\n"
            "  <input type=\"number\" placeholder=\"Postal Code\" name=\"zip\">\n"
            "  <input type=\"text\" placeholder=\"Phone\" name=\"p\">\n"
            "  <div class=\"section-title\">Coupon</div>\n"
            "  <input type=\"text\" placeholder=\"Promo Code\" name=\"coupon\">\n"
            "  <button onclick=\"applyCoupon()\">Apply Coupon</button>\n"
            "  <div class=\"section-title\">Payment</div>\n"
            "  <input type=\"number\" placeholder=\"Card Number\" name=\"card\">\n"
            "  <input type=\"number\" placeholder=\"CVC\" name=\"cvc\">\n"
            "  <div id=\"err\" style=\"color:red\"></div>\n"
            "  <button>Pay Now</button>\n"
            "</form>\n"
            "```"
        ),
        thinking=r"""1. Deconstruct All Bugs in the Provided HTML:
Let's inspect every single line systematically!

- **Bug 1: `<button onclick="applyCoupon()">Apply Coupon</button>` submits the form!**
  Inside a `<form>`, a `<button>` with NO `type` attribute defaults to `type="submit"`! Clicking "Apply Coupon" immediately triggers form submission to `/checkout`. Also inline `onclick="..."` violates strict Content Security Policy (`script-src` without `'unsafe-inline'`). Fix: `type="button"` and attach listeners via external JS/event listener using `id` or `data-action`.

- **Bug 2: `<input type="number">` used for Postal Code, Card Number, and CVC!**
  This is one of the worst HTML form anti-patterns:
  - Strips leading zeros! (e.g., ZIP `02138` becomes `2138`; CVC `042` becomes `42`!).
  - Breaks international alphanumeric postal codes (UK `SW1A 1AA`, Canada `K1A 0B1`).
  - Allows scientific notation (`e`, `+`, `-`, `.`) and mouse-wheel accidental increment/decrement!
  - IEEE 754 precision loss / spinner arrows on 16-digit card numbers.
  Fix: Use `type="text"` with `inputmode="numeric"` (for Card Number / CVC) or `inputmode="text"` (for international postal codes, or `numeric` only if strictly US), plus appropriate `pattern` and `maxlength`.

- **Bug 3: Missing `<label>` elements (relying only on `placeholder`)!**
  Placeholders disappear the moment the user starts typing, fail color contrast guidelines, and are NOT reliable accessible names for screen readers. Every control MUST have an explicit `<label for="...">` matching its `id`.

- **Bug 4: Missing `<fieldset>` and `<legend>` grouping!**
  `<div class="section-title">` conveys zero semantic grouping to assistive technology. Replacing with `<fieldset>` + `<legend>` gives screen readers context ("Shipping, grouping...").

- **Bug 5: Missing standard `autocomplete` tokens!**
  Cryptic names (`n`, `p`) with no `autocomplete` attribute break browser autofill & password managers.
  Standard HTML WHATWG autofill tokens:
  - `autocomplete="shipping name"`
  - `autocomplete="shipping postal-code"`
  - `autocomplete="shipping tel"` (with `type="tel"` for phone keypad on mobile!)
  - `autocomplete="cc-number"`
  - `autocomplete="cc-csc"` (for CVC/CVV)
  - `autocomplete="off"` on coupon code so autofill doesn't paste a username/address there.

- **Bug 6: Error container `<div id="err">` is invisible to screen readers!**
  Dynamically injecting error text into a plain `<div>` is never announced. Needs `role="alert"` (or `aria-live="assertive"` / `aria-atomic="true"`), and per-field errors should be linked via `aria-describedby` + `aria-invalid="true"` when invalid.

- **Bug 7: Security / PCI-DSS note on raw card fields & CSRF!**
  Wait: In real production checkout forms, submitting raw PAN (`card`) and `cvc` directly to your own `/checkout` POST endpoint brings your server into full PCI-DSS SAQ-D scope (and you should include a CSRF token for server-rendered POST forms). Mentioning a hidden CSRF token field AND warning about PCI-compliant tokenization (Stripe Elements / Braintree / Adyen hosted fields) shows true master-class engineering awareness!

- **Bug 8: Pay button lacks explicit `type="submit"` and `id`!**
  Explicit `type="submit"` makes intent crystal clear and prevents accidental refactors.

2. Mental Check of Every Input's Mobile Keyboard & Attributes:
- Full Name: `type="text"`, `autocomplete="shipping name"`, `required`
- Postal Code: `type="text"`, `autocomplete="shipping postal-code"`, `required` (alphanumeric safe!)
- Phone: `type="tel"`, `inputmode="tel"`, `autocomplete="shipping tel"`, `required`
- Coupon: `type="text"`, `autocomplete="off"`, `autocapitalize="characters"`, `spellcheck="false"`
- Card Number: `type="text"`, `inputmode="numeric"`, `autocomplete="cc-number"`, `pattern="[0-9\s]{13,19}"`, `maxlength="19"`, `required`
- CVC: `type="text"`, `inputmode="numeric"`, `autocomplete="cc-csc"`, `pattern="[0-9]{3,4}"`, `maxlength="4"`, `required`

3. Verify Accessibility & Validation Flow:
- All labels explicitly paired with unique `id`s.
- All `<button>` elements have explicit `type` (`button` vs `submit`).
- Live regions separated: `role="alert"` for urgent form-level errors, `role="status"` (`aria-live="polite"`) for coupon status feedback.
- No inline JS handlers.""",
        answer=r"""Every issue reported stems from specific HTML semantic and form-control mistakes:

1. **Unintentional form submission**: `<button>` defaults to `type="submit"` inside a `<form>`, so clicking **Apply Coupon** submitted the entire order. Inline `onclick` also violates strict Content Security Policy (CSP).
2. **Broken mobile keyboards & data corruption**: `<input type="number">` strips leading zeros (breaking ZIPs like `02138` and CVCs like `042`), rejects alphanumeric postal codes (UK/Canada), permits `e`/`+`/`-`, and increments on scroll wheel.
3. **Missing accessible labels & grouping**: `placeholder` is not a substitute for `<label>`, and `<div class="section-title">` provides no semantic grouping (`<fieldset>`/`<legend>`).
4. **Broken autofill**: Missing WHATWG `autocomplete` tokens (`shipping name`, `shipping postal-code`, `shipping tel`, `cc-number`, `cc-csc`).
5. **Silent error messages**: `<div id="err">` lacks `role="alert"` / `aria-live`, and fields lack `aria-describedby` / `aria-invalid` hooks.

### Fixed Production HTML
```html
<form id="checkout-form" action="/checkout" method="POST" novalidate>
  <!-- Include a server-generated anti-CSRF token on state-changing POST forms -->
  <input type="hidden" name="csrf_token" value="{{CSRF_TOKEN}}" />

  <!-- Accessible form-level error summary -->
  <div id="checkout-errors" role="alert" aria-atomic="true" hidden></div>

  <fieldset>
    <legend>Shipping Information</legend>

    <div class="field">
      <label for="shipping-name">Full Name</label>
      <input
        id="shipping-name"
        name="shipping_name"
        type="text"
        autocomplete="shipping name"
        required
        aria-describedby="shipping-name-error"
      />
      <p id="shipping-name-error" class="field-error" hidden></p>
    </div>

    <div class="field">
      <label for="shipping-postal">Postal / ZIP Code</label>
      <!-- type="text" preserves leading zeros and supports alphanumeric international codes -->
      <input
        id="shipping-postal"
        name="shipping_postal_code"
        type="text"
        autocomplete="shipping postal-code"
        autocapitalize="characters"
        spellcheck="false"
        required
        aria-describedby="shipping-postal-error"
      />
      <p id="shipping-postal-error" class="field-error" hidden></p>
    </div>

    <div class="field">
      <label for="shipping-tel">Phone Number</label>
      <input
        id="shipping-tel"
        name="shipping_phone"
        type="tel"
        inputmode="tel"
        autocomplete="shipping tel"
        required
        aria-describedby="shipping-tel-error"
      />
      <p id="shipping-tel-error" class="field-error" hidden></p>
    </div>
  </fieldset>

  <fieldset>
    <legend>Discount Code</legend>

    <div class="field">
      <label for="coupon-code">Promo Code (optional)</label>
      <input
        id="coupon-code"
        name="coupon_code"
        type="text"
        autocomplete="off"
        autocapitalize="characters"
        spellcheck="false"
      />
      <!-- Explicit type="button" prevents accidental form submission; bind listener in JS -->
      <button type="button" id="apply-coupon-btn">Apply Coupon</button>
      <p id="coupon-status" role="status" aria-live="polite"></p>
    </div>
  </fieldset>

  <fieldset>
    <legend>Payment Details</legend>
    <!--
      PCI-DSS Warning: In production, replace raw card inputs with hosted/tokenized
      fields (e.g., Stripe Elements, Adyen, Braintree) so raw PAN/CVC never touch your server.
    -->
    <div class="field">
      <label for="cc-number">Card Number</label>
      <input
        id="cc-number"
        name="card_number"
        type="text"
        inputmode="numeric"
        autocomplete="cc-number"
        pattern="[0-9\s]{13,19}"
        maxlength="19"
        required
        aria-describedby="cc-number-error"
      />
      <p id="cc-number-error" class="field-error" hidden></p>
    </div>

    <div class="field">
      <label for="cc-csc">Security Code (CVC)</label>
      <input
        id="cc-csc"
        name="card_cvc"
        type="text"
        inputmode="numeric"
        autocomplete="cc-csc"
        pattern="[0-9]{3,4}"
        maxlength="4"
        required
        aria-describedby="cc-csc-error"
      />
      <p id="cc-csc-error" class="field-error" hidden></p>
    </div>
  </fieldset>

  <button type="submit" id="pay-now-btn">Pay Now</button>
</form>
```

### Companion JavaScript Hook (CSP-Safe)
When validating client-side (since `novalidate` disables inconsistent native tooltip bubbles), set `aria-invalid="true"` on invalid controls, reveal their associated `#*-error` paragraph, and move focus to the first invalid field or the `#checkout-errors` alert container so screen reader and keyboard users immediately know what to fix.""",
    ),
    CodingExample(
        id="html-003",
        domain="HTML",
        task_type="optimization",
        difficulty="advanced",
        subtopics=["picture", "srcset", "sizes", "LCP", "CLS", "fetchpriority"],
        user_prompt=(
            "Our landing page has a terrible LCP (4.2s) and CLS (0.31) caused by our hero banner "
            "and below-the-fold product gallery images. Write the optimal HTML markup for both: "
            "(1) a full-bleed art-directed hero image (portrait crop on mobile, landscape on desktop, "
            "AVIF + WebP + JPEG fallback) and (2) a responsive 3-column below-the-fold product grid."
        ),
        thinking=r"""1. Deconstruct Performance Bottlenecks (LCP & CLS):
- **LCP (Largest Contentful Paint)** is hurt by:
  - Putting `loading="lazy"` on the hero image! (Classic catastrophic mistake—defers fetch until layout/intersection runs).
  - Not setting `fetchpriority="high"` on the hero `<img>` (browser assigns medium/low priority until layout completes).
  - Sending a massive 2400px desktop JPEG to a 375px mobile device (missing art direction & `srcset`/`sizes`).
  - Not preloading or discovering the hero image early (or misconfiguring `<link rel="preload">` without matching `imagesrcset`/`imagesizes` — wait: if `<picture>` has `<source media>` art direction, a naive `<link rel="preload" as="image" href="...">` will double-download the wrong format/crop! If you preload with art direction, you must use `media`, `imagesrcset`, `imagesizes`, and `type="image/avif"`, or better yet, keep the `<picture>` early in SSR HTML with `fetchpriority="high"` so the preload scanner discovers it immediately!).
- **CLS (Cumulative Layout Shift)** is hurt by:
  - Missing intrinsic `width` and `height` attributes on `<img>` AND `<source>`!
  - WAIT A SECOND! Huge subtlety with art-directed `<picture>`!
    If mobile shows a 3:4 portrait crop (`600x800`) and desktop shows a 16:9 landscape crop (`1600x900`), putting `width="1600" height="900"` ONLY on `<img>` causes CLS on mobile because the browser reserves a 16:9 box before the 3:4 mobile `<source>` loads!
    Modern HTML allows `width` and `height` attributes directly on `<source>` elements inside `<picture>` (supported across Chromium, Firefox, Safari)! Combining `<source width="..." height="...">` with CSS `img { width: 100%; height: auto; }` gives the exact right aspect ratio per breakpoint with ZERO CLS!

2. Check Format Ordering Inside `<picture>`:
- Browser picks the FIRST matching `<source>` whose `media` matches AND whose `type` is supported.
- Therefore, for each breakpoint (`media="(min-width: 768px)"`), list most-compressed format FIRST:
  1. `type="image/avif"` (desktop)
  2. `type="image/webp"` (desktop)
  3. `type="image/jpeg"` (desktop) — WAIT: if we omit the desktop JPEG `<source>`, a legacy desktop browser without AVIF/WebP would fall back to `<img>`! So if `<img>` is the desktop JPEG fallback, then mobile needs `<source media="(max-width: 767.98px)">`!
  Let's trace carefully!
  - Desktop `media="(min-width: 48rem)"`:
    - `<source media="(min-width: 48rem)" type="image/avif" srcset="..." sizes="100vw" width="1600" height="900">`
    - `<source media="(min-width: 48rem)" type="image/webp" srcset="..." sizes="100vw" width="1600" height="900">`
    - `<source media="(min-width: 48rem)" type="image/jpeg" srcset="..." sizes="100vw" width="1600" height="900">`
  - Mobile (no `media` needed because desktop already matched above, or explicit `media="(max-width: 47.99rem)"`):
    - `<source type="image/avif" srcset="..." sizes="100vw" width="600" height="800">`
    - `<source type="image/webp" srcset="..." sizes="100vw" width="600" height="800">`
    - `<img src="hero-mobile-800.jpg" srcset="hero-mobile-400.jpg 400w, hero-mobile-800.jpg 800w" sizes="100vw" width="600" height="800" ...>`
  Let's dry-run every browser scenario on this order:
  - Modern Desktop (supports AVIF, width >= 768px): Matches #1 (desktop AVIF, 1600x900). Zero CLS!
  - Older Desktop (WebP only, width >= 768px): Skips #1, matches #2 (desktop WebP, 1600x900).
  - Ancient Desktop (JPEG only, width >= 768px): Skips #1, #2, matches #3 (desktop JPEG, 1600x900).
  - Modern Mobile (AVIF, width < 768px): Skips #1, #2, #3 (media false), matches #4 (mobile AVIF, 600x800). Zero CLS!
  - Older Mobile (WebP only): Matches #5 (mobile WebP, 600x800).
  - Ancient Mobile (JPEG only): Falls through to `<img>` (mobile JPEG, 600x800).
  Every single browser + viewport combination gets the exact right format, exact right crop, and exact right aspect ratio!

3. Check Decoding & Loading Attributes:
- Hero image:
  - `loading="eager"` (or omit `loading`, NEVER `lazy`!)
  - `fetchpriority="high"`
  - `decoding="sync"` or `decoding="auto"` (avoid forcing `async` on the LCP hero if you want immediate paint once fetched, though `decoding="sync"` ensures it paints on the first frame it's ready; `decoding="async"` is best for below-the-fold gallery images so decoding doesn't block scrolling).
- Below-the-fold product grid (3 columns on desktop >= 64rem, 2 columns >= 40rem, 1 column mobile, inside max-width 1280px container):
  - Calculate exact `sizes`:
    `sizes="(min-width: 80rem) 400px, (min-width: 64rem) 31vw, (min-width: 40rem) 48vw, 94vw"`
  - `loading="lazy"`
  - `decoding="async"`
  - `fetchpriority="low"` (optional, or omit so browser prioritizes hero first)
  - Explicit `width="800" height="800"` (1:1 aspect ratio) so zero CLS as user scrolls!
  - Meaningful `alt` text (empty `alt=""` ONLY for purely decorative images, never omit `alt` attribute completely).

4. Final Verification:
- Double check CSS companion snippet (`img { display: block; max-width: 100%; height: auto; }`) to avoid inline-baseline gap and preserve aspect ratio.
- Ensure no `loading="lazy"` on LCP hero, no missing `width`/`height` on `<source>`.""",
        answer=r"""To fix both **LCP** and **CLS**, you need two opposite loading strategies: eager, high-priority discovery for the hero, and lazy async decoding for below-the-fold cards—plus explicit `width`/`height` on both `<source>` and `<img>` elements so art-directed crops never shift layout.

### 1. Art-Directed Hero Image (Optimal LCP + Zero CLS)
```html
<!-- Keep this early in server-rendered HTML so the browser preload scanner discovers it immediately -->
<section class="hero" aria-labelledby="hero-heading">
  <picture>
    <!-- Desktop landscape crop (16:9) — ordered best compression first -->
    <source
      media="(min-width: 48rem)"
      type="image/avif"
      srcset="/img/hero-desk-1200.avif 1200w, /img/hero-desk-1920.avif 1920w, /img/hero-desk-2560.avif 2560w"
      sizes="100vw"
      width="1600"
      height="900"
    />
    <source
      media="(min-width: 48rem)"
      type="image/webp"
      srcset="/img/hero-desk-1200.webp 1200w, /img/hero-desk-1920.webp 1920w, /img/hero-desk-2560.webp 2560w"
      sizes="100vw"
      width="1600"
      height="900"
    />
    <source
      media="(min-width: 48rem)"
      type="image/jpeg"
      srcset="/img/hero-desk-1200.jpg 1200w, /img/hero-desk-1920.jpg 1920w"
      sizes="100vw"
      width="1600"
      height="900"
    />

    <!-- Mobile portrait crop (3:4) -->
    <source
      type="image/avif"
      srcset="/img/hero-mob-480.avif 480w, /img/hero-mob-800.avif 800w"
      sizes="100vw"
      width="600"
      height="800"
    />
    <source
      type="image/webp"
      srcset="/img/hero-mob-480.webp 480w, /img/hero-mob-800.webp 800w"
      sizes="100vw"
      width="600"
      height="800"
    />

    <!-- Fallback <img>: NEVER set loading="lazy" on the LCP hero -->
    <img
      src="/img/hero-mob-800.jpg"
      srcset="/img/hero-mob-480.jpg 480w, /img/hero-mob-800.jpg 800w"
      sizes="100vw"
      width="600"
      height="800"
      alt="Runners crossing a coastal bridge at sunrise wearing Apex Glide shoes"
      fetchpriority="high"
      decoding="sync"
    />
  </picture>
</section>
```

### 2. Below-the-Fold 3-Column Product Gallery (Lazy + Zero CLS)
```html
<section class="product-grid" aria-label="Featured products">
  <article class="product-card">
    <picture>
      <source
        type="image/avif"
        srcset="/img/shoe-400.avif 400w, /img/shoe-800.avif 800w"
        sizes="(min-width: 80rem) 400px, (min-width: 64rem) 31vw, (min-width: 40rem) 48vw, 94vw"
      />
      <source
        type="image/webp"
        srcset="/img/shoe-400.webp 400w, /img/shoe-800.webp 800w"
        sizes="(min-width: 80rem) 400px, (min-width: 64rem) 31vw, (min-width: 40rem) 48vw, 94vw"
      />
      <img
        src="/img/shoe-800.jpg"
        srcset="/img/shoe-400.jpg 400w, /img/shoe-800.jpg 800w"
        sizes="(min-width: 80rem) 400px, (min-width: 64rem) 31vw, (min-width: 40rem) 48vw, 94vw"
        width="800"
        height="800"
        alt="Apex Glide running shoe in slate blue"
        loading="lazy"
        decoding="async"
      />
    </picture>
    <h3>Apex Glide Pro</h3>
  </article>
</section>
```

### Required Companion CSS
```css
img {
  display: block;
  max-width: 100%;
  height: auto;
}
```

### Why This Eliminates Both LCP and CLS
- **`width` and `height` on `<source>`**: Prevents mobile devices from reserving the desktop 16:9 box before swapping to the 3:4 portrait crop.
- **`fetchpriority="high"` + no `loading="lazy"` on hero**: Tells the browser to elevate the hero image request immediately in the critical path instead of waiting for layout.
- **Desktop JPEG `<source>` before mobile `<source>`**: Ensures legacy desktop browsers without AVIF/WebP still get the desktop landscape crop instead of falling through to the mobile `<img>`.
- **Accurate `sizes` on gallery items**: Prevents mobile and desktop grid columns from downloading full-viewport 1920px images when each card is only ~400px wide.""",
    ),
    CodingExample(
        id="html-004",
        domain="HTML",
        task_type="architecture",
        difficulty="advanced",
        subtopics=["tables", "accessibility", "aria-sort", "headers-id", "responsive"],
        user_prompt=(
            "Build an accessible financial quarterly comparison table in HTML5 with grouped column "
            "headers (Q1 and Q2 each split into Revenue and Margin), sortable columns, a totals footer, "
            "and horizontal scrolling on small viewports without breaking keyboard or screen-reader table semantics."
        ),
        thinking=r"""1. Deconstruct Requirements:
- Financial quarterly comparison table with multi-level grouped headers:
  - Top header row: Region (`rowspan="2"`), Q1 (`colspan="2"`), Q2 (`colspan="2"`).
  - Sub-header row: Revenue, Margin (for Q1) and Revenue, Margin (for Q2).
- Sortable columns with proper ARIA semantics (`aria-sort`).
- Totals footer (`<tfoot>`).
- Horizontal scroll on small screens WITHOUT destroying table semantics or keyboard access.

2. Exhaustive Accessibility & Edge-Case Audit:
- **Pitfall 1: Breaking table semantics with CSS `display: block` on `<table>`!**
  A notorious mistake is setting `table { display: block; overflow-x: auto; }`—in Safari/WebKit and older AT, changing `display` on `<table>`, `<tr>`, `<td>`, `<th>` strips their implicit ARIA table/row/cell roles!
  Fix: Keep `<table>` untouched and wrap it in a scrollable container `<div class="table-scroll" role="region" aria-labelledby="table-caption" tabindex="0">`.
- **Pitfall 2: Keyboard users cannot scroll an `overflow-x: auto` container!**
  Without `tabindex="0"` on the scrollable wrapper, keyboard-only users cannot focus the region and press Left/Right arrow keys to scroll horizontally. Adding `role="region"` + `aria-labelledby` ensures screen readers announce why that container is focusable.
- **Pitfall 3: Multi-level headers (`colspan`/`rowspan`) confuse screen readers without `scope="colgroup"` and explicit `headers`/`id`!**
  For simple tables, `scope="col"` / `scope="row"` suffices. For multi-level headers (Q1 -> Revenue), use `scope="colgroup"` on the spanning `<th colspan="2">`, `scope="col"` on sub-headers, AND explicit `id` + `headers="q1 q1-rev region-na"` on `<td>` cells so every screen reader (NVDA, JAWS, VoiceOver) accurately reads "North America, Q1, Revenue: $1.24M".
- **Pitfall 4: Putting `aria-sort` on the `<button>` instead of the `<th>`!**
  According to WAI-ARIA, `aria-sort` (`ascending`, `descending`, `none`) MUST be placed on the `<th>` columnheader element, NEVER on the `<button>` inside it! And only the actively sorted column should have `aria-sort="ascending"` or `"descending"` (others omit it or use `"none"`).
- **Pitfall 5: Sort button label ambiguity!**
  Two columns are both named "Revenue" (one under Q1, one under Q2). Visually it's obvious, but a screen reader listing buttons hears "Revenue, button; Revenue, button"! Fix: include visually-hidden context or `aria-label="Sort by Q1 Revenue"`.
- **Pitfall 6: `<caption>` placement!**
  `<caption>` MUST be the very first child of `<table>`.
- **Pitfall 7: Tabular numeric alignment!**
  CSS `font-variant-numeric: tabular-nums` and right alignment for numeric cells prevents jittery column comparison.

3. Mental Trace:
- Check `headers` IDs carefully to verify zero typos:
  - `id="col-region"`
  - `id="col-q1"`, `id="col-q1-rev"`, `id="col-q1-mgn"`
  - `id="col-q2"`, `id="col-q2-rev"`, `id="col-q2-mgn"`
  - Row headers: `id="row-na"`, `id="row-emea"`, `id="row-total"`
  - Every `<td>` references `<group> <subcol> <row>` (e.g. `headers="col-q1 col-q1-rev row-na"`).
- Verify totals row is inside `<tfoot>` with `<th scope="row" id="row-total">Total</th>`.
- Verify live region (`aria-live="polite"`) exists so when JS sorts the table, screen readers announce "Table sorted by Q1 Revenue descending".""",
        answer=r"""When building multi-level responsive data tables, never apply `display: block` to `<table>` (which strips table semantics in Safari/VoiceOver), always put `aria-sort` on the `<th>` (not the `<button>`), and pair `scope="colgroup"` with explicit `id`/`headers` associations for unambiguous screen-reader announcements.

```html
<style>
  .table-scroll {
    overflow-x: auto;
    max-width: 100%;
    border: 1px solid #d0d7de;
    border-radius: 8px;
  }

  .table-scroll:focus-visible {
    outline: 3px solid #2563eb;
    outline-offset: 2px;
  }

  .finance-table {
    width: 100%;
    min-width: 640px;
    border-collapse: collapse;
    font-variant-numeric: tabular-nums;
  }

  .finance-table th,
  .finance-table td {
    padding: 0.75rem 1rem;
    border-bottom: 1px solid #e5e7eb;
    text-align: left;
  }

  .finance-table td.num,
  .finance-table th.num {
    text-align: right;
  }

  .sort-btn {
    background: none;
    border: 0;
    font: inherit;
    font-weight: 600;
    cursor: pointer;
    padding: 0;
  }

  .sr-only {
    position: absolute;
    width: 1px;
    height: 1px;
    padding: 0;
    margin: -1px;
    overflow: hidden;
    clip-path: inset(50%);
    white-space: nowrap;
    border: 0;
  }
</style>

<!-- Scrollable wrapper with tabindex="0" lets keyboard users scroll horizontally without breaking table roles -->
<div class="table-scroll" role="region" aria-labelledby="finance-caption" tabindex="0">
  <table class="finance-table">
    <caption id="finance-caption">
      Quarterly Regional Performance (USD Millions, FY 2026)
    </caption>

    <thead>
      <tr>
        <th id="col-region" scope="col" rowspan="2">Region</th>
        <th id="col-q1" scope="colgroup" colspan="2">Q1 2026</th>
        <th id="col-q2" scope="colgroup" colspan="2">Q2 2026</th>
      </tr>
      <tr>
        <!-- aria-sort belongs on <th>, never on <button> -->
        <th id="col-q1-rev" scope="col" class="num" aria-sort="descending">
          <button type="button" class="sort-btn" data-sort-col="q1_rev" aria-label="Sort by Q1 2026 Revenue">
            Revenue <span aria-hidden="true">▼</span>
          </button>
        </th>
        <th id="col-q1-mgn" scope="col" class="num" aria-sort="none">
          <button type="button" class="sort-btn" data-sort-col="q1_mgn" aria-label="Sort by Q1 2026 Margin">
            Margin <span aria-hidden="true">⇅</span>
          </button>
        </th>
        <th id="col-q2-rev" scope="col" class="num" aria-sort="none">
          <button type="button" class="sort-btn" data-sort-col="q2_rev" aria-label="Sort by Q2 2026 Revenue">
            Revenue <span aria-hidden="true">⇅</span>
          </button>
        </th>
        <th id="col-q2-mgn" scope="col" class="num" aria-sort="none">
          <button type="button" class="sort-btn" data-sort-col="q2_mgn" aria-label="Sort by Q2 2026 Margin">
            Margin <span aria-hidden="true">⇅</span>
          </button>
        </th>
      </tr>
    </thead>

    <tbody>
      <tr>
        <th id="row-na" scope="row">North America</th>
        <td class="num" headers="row-na col-q1 col-q1-rev">$14.20M</td>
        <td class="num" headers="row-na col-q1 col-q1-mgn">28.4%</td>
        <td class="num" headers="row-na col-q2 col-q2-rev">$15.85M</td>
        <td class="num" headers="row-na col-q2 col-q2-mgn">29.1%</td>
      </tr>
      <tr>
        <th id="row-emea" scope="row">EMEA</th>
        <td class="num" headers="row-emea col-q1 col-q1-rev">$9.60M</td>
        <td class="num" headers="row-emea col-q1 col-q1-mgn">24.0%</td>
        <td class="num" headers="row-emea col-q2 col-q2-rev">$10.30M</td>
        <td class="num" headers="row-emea col-q2 col-q2-mgn">25.2%</td>
      </tr>
    </tbody>

    <tfoot>
      <tr>
        <th id="row-total" scope="row">Total / Weighted Avg</th>
        <td class="num" headers="row-total col-q1 col-q1-rev">$23.80M</td>
        <td class="num" headers="row-total col-q1 col-q1-mgn">26.6%</td>
        <td class="num" headers="row-total col-q2 col-q2-rev">$26.15M</td>
        <td class="num" headers="row-total col-q2 col-q2-mgn">27.6%</td>
      </tr>
    </tfoot>
  </table>
</div>

<!-- Polite live region to announce sort changes made by JS -->
<p id="sort-announcement" class="sr-only" role="status" aria-live="polite"></p>
```

### Key Safeguards
- **Explicit `headers` + `id`**: Guarantees every data cell is announced with its row, parent quarter group, and metric sub-header.
- **Disambiguated sort buttons**: `aria-label="Sort by Q1 2026 Revenue"` prevents duplicate "Revenue" button labels in assistive tech lists.
- **Focusable scroll container**: `tabindex="0"` + `role="region"` + `aria-labelledby` allows keyboard-only users to scroll wide tables horizontally while preserving native `<table>` semantics.""",
    ),
    CodingExample(
        id="html-005",
        domain="HTML",
        task_type="feature_engineering",
        difficulty="advanced",
        subtopics=["popover", "details", "accordion", "progressive-enhancement", "zero-js"],
        user_prompt=(
            "Build a zero-JavaScript FAQ exclusive accordion and an interactive help tooltip/menu "
            "using modern native HTML (`<details name>` and the Popover API). Explain any subtle "
            "accessibility or browser traps to watch out for."
        ),
        thinking=r"""1. Deconstruct Requirements:
- Zero-JavaScript exclusive accordion (opening one item automatically closes siblings) using `<details name="...">`.
- Interactive help popover / menu using native HTML Popover API (`popover`, `popovertarget`, `popovertargetaction`).
- Identify and guard against real accessibility and UX traps.

2. Technical Verification of Modern HTML Specs:
- **Exclusive Accordion**: `<details name="faq-group">` — when multiple `<details>` share the same `name` attribute in the same document/shadow root, opening one automatically closes the others (Baseline widely supported across Chrome, Edge, Safari, Firefox!).
- **Popover API**:
  - Trigger: `<button type="button" popovertarget="help-popover" popovertargetaction="toggle">...</button>`
  - Target: `<div id="help-popover" popover="auto">...</div>`
  - `popover="auto"` (the default when just `popover` is written) gives automatic top-layer promotion, Escape-to-dismiss, light-dismiss (click outside closes it), and automatically closes other `popover="auto"` elements when a new one opens!
  - `popover="manual"` does NOT light-dismiss or auto-close others (requires explicit close button or JS).

3. Exhaustive Trap & Edge-Case Audit:
- **Trap 1: Putting headings or interactive controls carelessly inside `<summary>`!**
  In ARIA, `<summary>` has an implicit `role="button"`. Putting a link `<a>` or another `<button>` inside `<summary>` creates illegal nested interactive elements! Also, putting `<h3>` inside `<summary>` works in HTML5, though screen readers flatten `<summary>`'s children into button text—still acceptable if you want heading navigation, OR wrap `<details>` inside a `<section>` with appropriate structure. Best practice: keep `<summary>` clean text (no nested buttons/links).
- **Trap 2: Browser Ctrl+F / find-in-page behavior!**
  Great bonus of `<details>`: browsers automatically expand closed `<details>` when a user searches with Ctrl+F (`hidden="until-found"` behavior built in)—unlike custom `display: none` JS accordions!
- **Trap 3: `popover` is NOT a modal dialog and does NOT trap focus!**
  Never use `popover` for destructive confirmations or blocking auth modals—use `<dialog>.showModal()` for those. Popovers are for non-modal menus, tooltips, help cards, and toast notifications.
- **Trap 4: Popover positioning without JS!**
  By default, browsers center a `popover` in the viewport (like `<dialog>`), which looks awkward for a help card next to a button unless styled—or positioned with CSS Anchor Positioning (`anchor-name` / `position-anchor`), with a clean centered/inset fallback for browsers without anchor positioning!
- **Trap 5: `popover="auto"` vs `popover="hint"` and screen reader roles!**
  A `<div popover>` has NO semantic landmark or role by itself. If it contains interactive links/help info, give it a clear accessible heading or `role="region"` + `aria-labelledby` (or `role="dialog"` only if appropriate, avoiding `aria-modal="true"` since it's non-modal). Also include an explicit `<button type="button" popovertarget="help-popover" popovertargetaction="hide">` close button inside for touch/screen-reader users who don't rely on light-dismiss!
- **Trap 6: Progressive enhancement when `<details name>` isn't supported in very old browsers!**
  Graceful degradation: in older browsers that ignore `name`, `<details>` still opens and closes cleanly as a normal multi-open accordion—zero breakage!

4. Mental Trace:
- User clicks FAQ #1 `<summary>` -> opens FAQ #1.
- User clicks FAQ #2 `<summary>` -> FAQ #1 closes automatically, FAQ #2 opens.
- User clicks "Billing Help" button -> `#billing-help` opens in top layer.
- User presses Escape or clicks outside or clicks the internal Close button -> popover closes and focus returns cleanly to trigger.
- Zero JS required, 100% strict-CSP compliant.""",
        answer=r"""Modern HTML lets you build both exclusive accordions and top-layer popovers with zero JavaScript, full keyboard support, and strict-CSP compliance.

```html
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Native HTML Accordion &amp; Popover</title>
  <style>
    .faq-list {
      max-width: 65ch;
      display: grid;
      gap: 0.5rem;
    }

    details.faq-item {
      border: 1px solid #d0d7de;
      border-radius: 8px;
      padding: 0.75rem 1rem;
    }

    details.faq-item > summary {
      font-weight: 600;
      cursor: pointer;
      list-style-position: outside;
    }

    details.faq-item > summary:focus-visible {
      outline: 2px solid #2563eb;
      outline-offset: 4px;
      border-radius: 4px;
    }

    /* Native popover styling: reset default UA margins/borders cleanly */
    .help-popover {
      margin: auto; /* Safe centered fallback if CSS Anchor Positioning is unsupported */
      padding: 1.25rem;
      max-width: min(90vw, 360px);
      border: 1px solid #d0d7de;
      border-radius: 10px;
      box-shadow: 0 12px 32px rgba(0, 0, 0, 0.18);
      background: #ffffff;
      color: #111827;
    }

    .help-popover::backdrop {
      background: rgba(15, 23, 42, 0.25);
    }

    .popover-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 1rem;
      margin-bottom: 0.5rem;
    }
  </style>
</head>
<body>
  <main>
    <section aria-labelledby="faq-heading">
      <div style="display: flex; align-items: center; gap: 0.75rem;">
        <h2 id="faq-heading">Frequently Asked Questions</h2>

        <!-- Native Popover trigger: zero JS, automatic aria-expanded handling in modern browsers -->
        <button
          type="button"
          popovertarget="billing-help-popover"
          popovertargetaction="toggle"
        >
          Billing Help
        </button>
      </div>

      <!--
        popover="auto" provides:
        1. Top-layer rendering (immune to parent overflow: hidden or z-index)
        2. Light-dismiss on outside click and Escape key
        3. Mutual exclusion with other popover="auto" elements
      -->
      <aside
        id="billing-help-popover"
        class="help-popover"
        popover="auto"
        aria-labelledby="billing-help-title"
      >
        <div class="popover-header">
          <h3 id="billing-help-title">Need Billing Support?</h3>
          <!-- Explicit close button for touch and assistive-tech users -->
          <button
            type="button"
            popovertarget="billing-help-popover"
            popovertargetaction="hide"
            aria-label="Close billing help"
          >
            ✕
          </button>
        </div>
        <p>
          Invoices are issued on the 1st of each month in UTC. Email
          <a href="mailto:billing@example.com">billing@example.com</a> with your account ID.
        </p>
      </aside>

      <!-- Exclusive accordion: sharing name="billing-faq" closes siblings automatically -->
      <div class="faq-list">
        <details class="faq-item" name="billing-faq" open>
          <summary>How do I upgrade my plan?</summary>
          <p>
            Go to Workspace Settings &rarr; Billing and select your new tier. Prorated
            charges apply immediately for the remainder of the cycle.
          </p>
        </details>

        <details class="faq-item" name="billing-faq">
          <summary>Can I export VAT-compliant invoices?</summary>
          <p>
            Yes. Add your tax ID in Billing Profile before the next cycle; PDF receipts
            include itemized VAT details automatically.
          </p>
        </details>

        <details class="faq-item" name="billing-faq">
          <summary>What happens if a payment fails?</summary>
          <p>
            We retry automatically over 7 days and notify workspace owners before pausing
            paid features.
          </p>
        </details>
      </div>
    </section>
  </main>
</body>
</html>
```

### Subtle Traps Avoided
1. **Never nest interactive controls inside `<summary>`**: `<summary>` maps to an interactive button role; putting links or buttons inside it breaks keyboard and screen-reader behavior.
2. **Don't misuse `popover` for blocking modals**: Popovers are non-modal and do not make background content `inert`. Use `<dialog>` with `showModal()` for blocking or destructive workflows.
3. **Always provide an explicit `popovertargetaction="hide"` button**: Light-dismiss via outside click is convenient for mouse users, but touch and screen-reader users benefit from an explicit close control.
4. **Graceful degradation**: Older browsers that do not recognize `<details name>` still render a fully functional standard accordion without crashing.""",
    ),
    CodingExample(
        id="html-006",
        domain="HTML",
        task_type="security_audit",
        difficulty="master",
        subtopics=["security", "JSON-LD-XSS", "SRI", "CSP", "SEO", "charset"],
        eval_split=True,
        user_prompt=(
            "Review and harden this HTML5 `<head>` and external link/JSON-LD template for a public "
            "SaaS article page. Find every security, encoding, performance, and SEO bug:\n\n"
            "```html\n"
            "<html>\n"
            "<head>\n"
            "  <title>Article</title>\n"
            "  <!-- 1.5KB of analytics comments and meta tags omitted -->\n"
            "  <meta charset=\"utf-8\">\n"
            "  <link rel=\"stylesheet\" href=\"https://cdn.example.com/app.css\">\n"
            "  <script src=\"https://cdn.example.com/lib.js\"></script>\n"
            "  <script type=\"application/ld+json\">\n"
            "    {\"@context\":\"https://schema.org\",\"@type\":\"Article\",\"headline\":\"{{USER_TITLE}}\"}\n"
            "  </script>\n"
            "</head>\n"
            "<body>\n"
            "  <a href=\"https://external.example/ref\" target=\"_blank\">Read source</a>\n"
            "</body>\n"
            "</html>\n"
            "```"
        ),
        thinking=r"""1. Audit Every Line with Extreme Precision:

- **Bug 1: Missing `<!DOCTYPE html>`!**
  Without `<!DOCTYPE html>`, browsers render the page in **Quirks Mode** (broken CSS box model, legacy table inheritance, inconsistent layout!).

- **Bug 2: Missing `lang` attribute on `<html>`!**
  Breaks screen-reader pronunciation engines, hyphenation, translation prompts, and SEO locale signals. Must be `<html lang="en">`.

- **Bug 3: `<meta charset="utf-8">` appears AFTER 1.5KB of comments/tags!**
  Per the HTML Living Standard, the browser's prescan only looks for `<meta charset>` within the **first 1024 bytes** of the document! Placing it later can trigger a full page re-parse (flash/delay) or mojibake/UTF-7 legacy encoding quirks if the HTTP `Content-Type` header lacks `charset=utf-8`. Fix: `<meta charset="utf-8">` MUST be the very first element inside `<head>`.

- **Bug 4: Missing `<meta name="viewport" content="width=device-width, initial-scale=1">`!**
  Mobile browsers will render at a zoomed-out ~980px desktop virtual viewport, ruining mobile UX and Core Web Vitals.

- **Bug 5: CRITICAL XSS VULNERABILITY in `<script type="application/ld+json">`!**
  Even if `{{USER_TITLE}}` is JSON-encoded with `JSON.stringify` or `json_encode`, an attacker who sets the title to:
  `</script><script>alert(document.cookie)</script>`
  breaks straight out of the HTML `<script>` element during HTML parsing BEFORE the JSON parser ever sees it!
  Fix: Escape `<` as `\u003c` (and `>` as `\u003e`, `&` as `\u0026`, plus U+2028/U+2029) when serializing JSON inside any HTML `<script>` tag! In PHP: `json_encode($data, JSON_HEX_TAG | JSON_HEX_AMP | JSON_HEX_APOS | JSON_HEX_QUOT | JSON_THROW_ON_ERROR)`. In JS: `JSON.stringify(data).replace(/</g, '\\u003c')`.

- **Bug 6: Render-blocking `<script>` without `defer` and third-party CDN assets without Subresource Integrity (SRI)!**
  - `<script src="...">` in `<head>` without `defer` or `async` blocks HTML parsing and delays First Contentful Paint / LCP.
  - Loading CSS and JS from `https://cdn.example.com` without `integrity="sha384-..."` and `crossorigin="anonymous"` leaves the app completely exposed to CDN supply-chain compromise! (Note: `crossorigin="anonymous"` is REQUIRED for SRI checks on cross-origin resources.)

- **Bug 7: Missing `rel="noopener noreferrer"` on `target="_blank"`!**
  While modern browsers implicitly treat `target="_blank"` as `noopener`, older browsers expose `window.opener` (reverse tabnabbing), and `noreferrer` also prevents leaking sensitive internal URL paths/query tokens via the `Referer` header. Adding `rel="noopener noreferrer"` is defense-in-depth.

- **Bug 8: Missing SEO essentials & CSP awareness!**
  - Missing `<link rel="canonical" href="...">` (causes duplicate-content indexing with UTM parameters).
  - Missing `<meta name="description" content="...">` and Open Graph tags.
  - Note on Content Security Policy: prefer delivering strict CSP via HTTP `Content-Security-Policy` response header (since `<meta http-equiv="Content-Security-Policy">` cannot enforce `frame-ancestors`, `report-uri`, or `sandbox`).

2. Mental Check:
- Verify order inside `<head>`:
  1. `<meta charset="utf-8" />` (first!)
  2. `<meta name="viewport" ... />`
  3. `<title>...</title>`
  4. `<meta name="description" ... />` and `<link rel="canonical" ... />`
  5. `<link rel="preconnect" ... />` + SRI stylesheet
  6. `defer` script with SRI
  7. Properly `\u003c`-escaped JSON-LD
- Confirm no raw unescaped `</script>` can survive in JSON-LD.""",
        answer=r"""The snippet has **7 distinct security, rendering, performance, and SEO defects**—including a critical **Stored XSS** vulnerability inside the JSON-LD block.

### Issues Identified
1. **Missing `<!DOCTYPE html>`**: Forces browsers into Quirks Mode, breaking standard CSS box-model calculations.
2. **Missing `lang` on `<html>`**: Breaks screen-reader voice selection and language detection.
3. **`<meta charset="utf-8">` beyond 1024 bytes**: HTML parsers only prescan the first 1024 bytes for charset declarations; placing it later can trigger re-parsing or encoding bugs.
4. **Missing viewport meta tag**: Causes mobile devices to render a zoomed-out desktop layout.
5. **JSON-LD Script Breakout XSS**: Standard JSON serialization does **not** escape `</script>`. A title containing `</script><script>/* payload */</script>` closes the JSON-LD tag during HTML tokenization and executes arbitrary JavaScript.
6. **Render-blocking JS + missing SRI**: `<script>` in `<head>` without `defer` stalls HTML parsing, and third-party CDN assets without `integrity` + `crossorigin="anonymous"` are vulnerable to CDN compromise.
7. **Missing `rel="noopener noreferrer"` & SEO metadata**: Leaves legacy reverse-tabnabbing / referrer leakage open and omits canonical URLs.

### Hardened Production HTML5 Template
```html
<!DOCTYPE html>
<html lang="en">
<head>
  <!-- 1. Must be first inside <head> (within the first 1024 bytes) -->
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />

  <title>Hardening Production Web Apps | Acme Docs</title>
  <meta
    name="description"
    content="Practical guide to securing HTML5 templates, subresource integrity, and structured data."
  />
  <link rel="canonical" href="https://example.com/articles/hardening-web-apps" />

  <!-- Warm up TLS connection to third-party CDN -->
  <link rel="preconnect" href="https://cdn.example.com" crossorigin />

  <!-- Subresource Integrity (SRI) requires crossorigin="anonymous" for cross-origin assets -->
  <link
    rel="stylesheet"
    href="https://cdn.example.com/app.css"
    integrity="sha384-REPLACE_WITH_ACTUAL_SHA384_HASH"
    crossorigin="anonymous"
  />

  <!-- Non-render-blocking script with SRI -->
  <script
    src="https://cdn.example.com/lib.js"
    integrity="sha384-REPLACE_WITH_ACTUAL_SHA384_HASH"
    crossorigin="anonymous"
    defer
  ></script>

  <!--
    Safe JSON-LD: server-side serializer MUST escape '<', '>', and '&' as Unicode escapes
    (\u003c, \u003e, \u0026) so untrusted strings can never close the </script> tag.
    - JS:  JSON.stringify(obj).replace(/[<>&]/g, c => `\\u${c.charCodeAt(0).toString(16).padStart(4, '0')}`)
    - PHP: json_encode($obj, JSON_HEX_TAG | JSON_HEX_AMP | JSON_HEX_APOS | JSON_HEX_QUOT | JSON_THROW_ON_ERROR)
  -->
  <script type="application/ld+json">
    {"@context":"https://schema.org","@type":"Article","headline":"Safe Title \u003c/script\u003e Neutralized"}
  </script>
</head>
<body>
  <main>
    <a
      href="https://external.example/ref"
      target="_blank"
      rel="noopener noreferrer"
    >
      Read source
    </a>
  </main>
</body>
</html>
```

### Additional HTTP Header Hardening (Recommended)
Deliver `Content-Security-Policy` via an HTTP response header rather than a `<meta>` tag so directives like `frame-ancestors 'none'` (anti-clickjacking) and violation reporting are enforced.""",
    ),
]
