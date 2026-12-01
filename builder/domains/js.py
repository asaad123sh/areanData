"""JavaScript (ES2024+) Master-Class Deep-Thinking Examples."""

from builder.schema import CodingExample

EXAMPLES: list[CodingExample] = [
    CodingExample(
        id="js-001",
        domain="JavaScript",
        task_type="bug_hunt",
        difficulty="master",
        subtopics=["AbortController", "race-condition", "debounce", "XSS", "fetch"],
        user_prompt=(
            "Fix all concurrency, security, memory, and UX bugs in this typeahead search script. "
            "Users report stale results flashing over newer queries, errors when typing fast, "
            "and a security scanner flagged XSS:\n\n"
            "```js\n"
            "const cache = {};\n"
            "input.addEventListener('input', async (e) => {\n"
            "  const q = e.target.value;\n"
            "  if (cache[q]) { list.innerHTML = cache[q]; return; }\n"
            "  const res = await fetch('/api/search?q=' + q);\n"
            "  const data = await res.json();\n"
            "  const html = data.items.map(i => `<li>${i.title}</li>`).join('');\n"
            "  cache[q] = html;\n"
            "  list.innerHTML = html;\n"
            "});\n"
            "```"
        ),
        thinking=r"""1. Exhaustive Bug, Race Condition, Security & Memory Audit:

- **Bug 1: Classic Async Out-of-Order Race Condition!**
  User types `"re"` (Request #1 takes 800ms) then `"react"` (Request #2 takes 100ms). Request #2 renders `"react"` results, then 700ms later Request #1 resolves and OVERWRITES the UI with stale `"re"` results!
  Fix: Use **`AbortController`** to cancel the previous in-flight `fetch()` on every new input AND maintain a monotonic `requestSeq` token (defense-in-depth in case a response already completed right before abort or returned from cache).

- **Bug 2: Stored/Reflected DOM XSS Vulnerability!**
  `list.innerHTML = ...` with `${i.title}` executes arbitrary `<img src=x onerror=...>` if an item title contains HTML!
  Fix: Render DOM nodes safely with `document.createElement('li')` + `li.textContent = item.title` inside a `DocumentFragment`, replacing children via `list.replaceChildren(fragment)` (zero HTML parsing, zero XSS, single reflow!).

- **Bug 3: URL Injection / Query Encoding Bug!**
  `'/api/search?q=' + q` breaks if the user searches for `C++`, `a&b`, `#hash`, or `?foo`!
  Fix: Always use `encodeURIComponent(q)` or `new URLSearchParams({ q })`.

- **Bug 4: Missing `res.ok` Check & Missing Error Handling!**
  `fetch()` does NOT reject on HTTP 404/500/429! Calling `res.json()` on a 502 HTML error page throws an unhandled `SyntaxError`. And aborting a fetch throws `DOMException` with `err.name === 'AbortError'`, which must be silently ignored (NOT shown as a user error!).

- **Bug 5: Unbounded Object Cache + Prototype Collision Bug!**
  `const cache = {}` has TWO bugs:
  1. If a user types `"constructor"`, `"toString"`, or `"__proto__"`, `cache[q]` is truthy (returns `Object.prototype.toString` function!) and corrupts `list.innerHTML`!
  2. Never evicts entries -> unbounded memory growth over long sessions!
  Fix: Use a bounded LRU `Map` (never collides with `Object.prototype`!) storing raw parsed `items` (NOT prebuilt HTML), capped at e.g. 100 entries.

- **Bug 6: Missing Debounce + Empty/Whitespace Query Bug!**
  Firing a request on every single keystroke hammers the backend, and backspacing to `""` still fires `/api/search?q=`.
  Fix: Trim input, abort pending request and clear results immediately if empty, and debounce network calls (e.g., 200ms) while keeping cache hits instant.

- **Bug 7: Cleanup / Lifecycle Support!**
  Return a `destroy()` function (or accept an `AbortSignal`) so SPA frameworks can remove the event listener, clear the debounce timer, and abort in-flight fetches when unmounting to avoid memory leaks!

2. Mental Trace:
- User types `"c++"` -> trimmed `"c++"`, debounce schedules fetch after 200ms.
- 50ms later user types `"c++20"` -> previous timer cleared, previous `AbortController` aborted, new timer scheduled.
- 200ms passes -> `fetch('/api/search?q=c%2B%2B20', { signal })` starts with `seq = 2`.
- Response returns 200 JSON -> verify `seq === activeSeq && !signal.aborted` -> cache `items` (evicting oldest if > 100) -> render via `textContent` + `DocumentFragment`.
- User clears input -> timer cleared, in-flight fetch aborted, `activeSeq++`, list cleared immediately.
- User searches `"constructor"` -> `cache.get("constructor")` returns `undefined` (safe `Map`), fetches normally, renders safely.

3. Syntax Verification:
- Valid modern ES2024 JavaScript, clean JSDoc/structure, zero external dependencies.""",
        answer=r"""The original script has **6 serious defects**: an async race condition (stale responses overwriting newer queries), DOM XSS via `innerHTML`, `Object.prototype` collisions in the `{}` cache (typing `"toString"` or `"constructor"` breaks the UI), missing URL encoding, missing `res.ok` / `AbortError` handling, and unbounded memory growth.

### Production-Grade Fix
```js
/**
 * Attaches a race-free, XSS-safe, debounced typeahead search controller.
 * Returns a destroy() cleanup function for SPA unmounting.
 */
export function attachTypeaheadSearch({
  input,
  list,
  statusEl = null,
  endpoint = '/api/search',
  debounceMs = 200,
  maxCacheEntries = 100,
}) {
  // Map avoids Object.prototype collisions ("constructor", "toString", "__proto__")
  const cache = new Map();
  let debounceTimerId = null;
  let activeController = null;
  let activeSeq = 0;

  function setCache(key, items) {
    if (cache.has(key)) {
      cache.delete(key); // Refresh LRU recency
    } else if (cache.size >= maxCacheEntries) {
      const oldestKey = cache.keys().next().value;
      cache.delete(oldestKey);
    }
    cache.set(key, items);
  }

  function renderItems(items) {
    const fragment = document.createDocumentFragment();
    for (const item of items) {
      const li = document.createElement('li');
      // textContent prevents DOM XSS regardless of API payload contents
      li.textContent = typeof item?.title === 'string' ? item.title : '';
      fragment.appendChild(li);
    }
    list.replaceChildren(fragment);
  }

  function setStatus(message) {
    if (statusEl) {
      statusEl.textContent = message;
    }
  }

  function cancelPending() {
    if (debounceTimerId !== null) {
      clearTimeout(debounceTimerId);
      debounceTimerId = null;
    }
    if (activeController !== null) {
      activeController.abort();
      activeController = null;
    }
  }

  async function executeSearch(query, seq) {
    const controller = new AbortController();
    activeController = controller;
    setStatus('Searching...');

    try {
      const params = new URLSearchParams({ q: query });
      const res = await fetch(`${endpoint}?${params.toString()}`, {
        signal: controller.signal,
        headers: { Accept: 'application/json' },
      });

      if (!res.ok) {
        throw new Error(`Search request failed with HTTP ${res.status}`);
      }

      const data = await res.json();
      const items = Array.isArray(data?.items) ? data.items : [];

      // Defense-in-depth: ignore stale completions even if abort raced with resolution
      if (seq !== activeSeq || controller.signal.aborted) {
        return;
      }

      setCache(query, items);
      renderItems(items);
      setStatus(items.length === 0 ? 'No results found.' : `${items.length} results.`);
    } catch (err) {
      if (err?.name === 'AbortError') {
        return; // Expected cancellation when user keeps typing
      }
      if (seq === activeSeq) {
        setStatus('Search unavailable. Please try again.');
      }
    } finally {
      if (activeController === controller) {
        activeController = null;
      }
    }
  }

  function handleInput(event) {
    const query = event.target.value.trim();
    cancelPending();
    const seq = ++activeSeq;

    if (query.length === 0) {
      list.replaceChildren();
      setStatus('');
      return;
    }

    if (cache.has(query)) {
      const cached = cache.get(query);
      setCache(query, cached); // Promote in LRU
      renderItems(cached);
      setStatus(`${cached.length} results.`);
      return;
    }

    debounceTimerId = setTimeout(() => {
      debounceTimerId = null;
      executeSearch(query, seq);
    }, debounceMs);
  }

  input.addEventListener('input', handleInput);

  return function destroy() {
    cancelPending();
    activeSeq++;
    input.removeEventListener('input', handleInput);
    cache.clear();
  };
}
```

### Key Safeguards
- **No stale overwrites**: Cancels previous requests via `AbortController` and verifies a monotonic `activeSeq` counter before mutating the DOM.
- **Zero XSS**: Builds `<li>` nodes via `textContent` and swaps atomically with `replaceChildren(fragment)`.
- **Safe bounded LRU cache**: `Map` eliminates `"constructor"` / `"__proto__"` collisions and caps memory at `maxCacheEntries`.""",
    ),
    CodingExample(
        id="js-002",
        domain="JavaScript",
        task_type="feature_engineering",
        difficulty="master",
        subtopics=["concurrency", "retry", "backoff", "jitter", "AbortSignal", "promises"],
        user_prompt=(
            "Implement a reusable, production-grade `runWithConcurrency` utility in JavaScript "
            "that processes an iterable of async tasks with a configurable concurrency cap, preserves "
            "input result order, supports per-task retry with exponential backoff + full jitter "
            "(retrying only retryable errors), and cleanly cancels pending work via `AbortSignal`."
        ),
        thinking=r"""1. Deconstruct Requirements & Hidden Edge Cases:
- Inputs: `items` (any iterable, not just Array!), `worker(item, index, signal)`, options `{ concurrency, maxRetries, baseDelayMs, maxDelayMs, shouldRetry, signal }`.
- Output: Promise resolving to an array of results in the **exact original input order**.
- Concurrency cap: At most `concurrency` workers executing simultaneously.
- Retry: Exponential backoff + full jitter (`Math.random() * Math.min(maxDelayMs, baseDelayMs * 2 ** attempt)`), ONLY when `shouldRetry(err)` is true (e.g., never retry 400 Bad Request, 401, or `AbortError`!).
- Cancellation: External `AbortSignal` immediately stops starting new tasks, aborts active sleep timers, and rejects cleanly without leaving dangling `setTimeout` handles or unhandled promise rejections!

2. Exhaustive Error & Edge-Case Audit:
- **Edge Case 1: Invalid options!**
  What if `concurrency <= 0`, `NaN`, or non-integer? Or `maxRetries < 0`? Validate upfront and throw `RangeError`!
- **Edge Case 2: Empty input iterable `[]`!**
  Must resolve immediately to `[]` (NOT hang forever waiting for workers!). Check `signal?.aborted` even before returning `[]`? Yes—if already aborted, throw `signal.reason` immediately!
- **Edge Case 3: Fail-fast cancellation when ONE task fails permanently!**
  Suppose 100 tasks are queued with concurrency 5, and task #2 fails with a fatal 401 error. If we don't have an internal `AbortController`, the other 4 workers keep hammering the API for tasks 3..100 even though the outer Promise already rejected!
  Fix: Create an internal `internalController = new AbortController()` linked to the caller's external `signal` (using `AbortSignal.any([signal, internalController.signal])` or manual forwarding with proper cleanup in `finally` to prevent listener leaks on long-lived caller signals!).
  WAIT A SECOND! Check listener leak with manual forwarding vs `AbortSignal.any`:
  If we attach `signal.addEventListener('abort', onExternalAbort, { once: true })`, we MUST call `signal.removeEventListener('abort', onExternalAbort)` in `finally`! Otherwise a long-lived app-wide `AbortSignal` accumulates dead closures on every call!
- **Edge Case 4: `sleep(ms, signal)` timer & listener leak!**
  Naive `new Promise(r => setTimeout(r, ms))` ignores `AbortSignal` and holds the event loop open during backoff!
  Fix: Build `abortableSleep(ms, signal)` that:
  - Immediately rejects with `signal.reason` if `signal.aborted`.
  - Registers `{ once: true }` abort handler that calls `clearTimeout(id)` and rejects.
  - On normal timer completion, calls `signal.removeEventListener('abort', onAbort)` and resolves! Zero leaked timers, zero leaked listeners!
- **Edge Case 5: Worker throws synchronously!**
  Because `executeWithRetry` is `async`, a synchronous throw inside `worker(...)` is caught inside `try/catch` automatically.
- **Edge Case 6: `Promise.all` worker-pool pattern vs naive chunking!**
  Chunking (`Promise.all(batch1)` then `Promise.all(batch2)`) suffers from head-of-line blocking (1 slow task stalls the whole batch!).
  Instead, spawn `Math.min(concurrency, tasks.length)` concurrent worker loops pulling `const i = nextIndex++` (atomic in JS's single-threaded event loop!). When any task finishes, that worker immediately pulls the next index—100% optimal throughput!
- **Edge Case 7: Unhandled rejection when multiple workers fail concurrently!**
  If Worker A fails permanently, it sets `firstError`, triggers `internalController.abort(err)`, and exits. Worker B sees `combinedSignal.aborted` and exits cleanly without throwing a second unhandled rejection. All workers resolve cleanly or are awaited via `Promise.all(workers)`, and if `hasFailed` is true, we throw `firstError` once!

3. Mental Dry-Run:
- `items = [A, B, C, D]`, `concurrency = 2`, `maxRetries = 2`.
- Worker 0 gets index 0 (A), Worker 1 gets index 1 (B).
- B fails with 503 (`shouldRetry` -> true) -> attempt 0 backoff sleeps jittered `0..baseDelayMs` -> retries -> succeeds -> writes `results[1]`.
- A succeeds -> writes `results[0]`, grabs index 2 (C).
- Caller aborts external signal during C's backoff sleep -> `abortableSleep` clears timer immediately and rejects -> both workers exit -> outer `finally` removes external abort listener -> rejects with `signal.reason`.
- Happy path -> returns `[resA, resB, resC, resD]` in exact input order!""",
        answer=r"""A classic mistake with concurrency pools is batching with `Promise.all` chunks (which suffers from head-of-line blocking) or forgetting to clean up abort listeners and backoff timers. The worker-loop pattern below maintains peak utilization, preserves exact input order, fails fast across all workers, and leaks zero timers or event listeners.

```js
function abortableSleep(ms, signal) {
  if (signal?.aborted) {
    return Promise.reject(signal.reason ?? new DOMException('Aborted', 'AbortError'));
  }

  return new Promise((resolve, reject) => {
    const onAbort = () => {
      clearTimeout(timerId);
      reject(signal.reason ?? new DOMException('Aborted', 'AbortError'));
    };

    const timerId = setTimeout(() => {
      signal?.removeEventListener('abort', onAbort);
      resolve();
    }, ms);

    signal?.addEventListener('abort', onAbort, { once: true });
  });
}

function defaultShouldRetry(err) {
  if (err?.name === 'AbortError') return false;
  if (typeof err?.status === 'number') {
    return err.status === 429 || (err.status >= 500 && err.status <= 599);
  }
  return true; // Retry transient network errors by default
}

/**
 * Executes an async worker over an iterable with bounded concurrency,
 * order preservation, full-jitter exponential backoff, and fail-fast cancellation.
 */
export async function runWithConcurrency(
  iterable,
  worker,
  {
    concurrency = 4,
    maxRetries = 3,
    baseDelayMs = 150,
    maxDelayMs = 10_000,
    shouldRetry = defaultShouldRetry,
    signal: externalSignal = null,
  } = {}
) {
  if (!Number.isInteger(concurrency) || concurrency < 1) {
    throw new RangeError('concurrency must be a positive integer');
  }
  if (!Number.isInteger(maxRetries) || maxRetries < 0) {
    throw new RangeError('maxRetries must be a non-negative integer');
  }
  if (externalSignal?.aborted) {
    throw externalSignal.reason ?? new DOMException('Aborted', 'AbortError');
  }

  const items = Array.from(iterable);
  if (items.length === 0) {
    return [];
  }

  const internalController = new AbortController();
  const onExternalAbort = () => {
    internalController.abort(
      externalSignal.reason ?? new DOMException('Aborted', 'AbortError')
    );
  };
  externalSignal?.addEventListener('abort', onExternalAbort, { once: true });

  const combinedSignal = internalController.signal;
  const results = new Array(items.length);
  let nextIndex = 0;
  let hasFailed = false;
  let firstError = null;

  async function runOneWithRetry(item, index) {
    let attempt = 0;

    while (true) {
      if (combinedSignal.aborted) {
        throw combinedSignal.reason;
      }

      try {
        return await worker(item, index, combinedSignal);
      } catch (err) {
        if (combinedSignal.aborted) {
          throw combinedSignal.reason;
        }
        if (attempt >= maxRetries || !shouldRetry(err, attempt)) {
          throw err;
        }

        // Exponential backoff with full jitter to avoid synchronized retry storms
        const expDelay = Math.min(maxDelayMs, baseDelayMs * 2 ** attempt);
        const jitteredDelay = Math.floor(Math.random() * (expDelay + 1));
        attempt += 1;

        await abortableSleep(jitteredDelay, combinedSignal);
      }
    }
  }

  async function workerLoop() {
    while (!combinedSignal.aborted) {
      const currentIndex = nextIndex++;
      if (currentIndex >= items.length) {
        return;
      }

      try {
        results[currentIndex] = await runOneWithRetry(items[currentIndex], currentIndex);
      } catch (err) {
        if (!hasFailed) {
          hasFailed = true;
          firstError = err;
          // Fail fast: cancel sibling workers and pending backoff timers
          internalController.abort(err);
        }
        return;
      }
    }
  }

  try {
    const workerCount = Math.min(concurrency, items.length);
    await Promise.all(Array.from({ length: workerCount }, () => workerLoop()));

    if (hasFailed) {
      throw firstError;
    }
    return results;
  } finally {
    // Always detach from long-lived external AbortSignals to avoid memory leaks
    externalSignal?.removeEventListener('abort', onExternalAbort);
  }
}
```

### Edge Cases Handled
1. **No head-of-line blocking**: Workers pull the next task dynamically as soon as they finish.
2. **Zero listener/timer leaks**: Both `abortableSleep` and the outer `finally` detach abort handlers immediately on completion.
3. **Fail-fast sibling cancellation**: A fatal error on one task aborts sibling in-flight requests and backoff timers instead of wasting upstream quota.""",
    ),
    CodingExample(
        id="js-003",
        domain="JavaScript",
        task_type="bug_hunt",
        difficulty="master",
        subtopics=["memory-leaks", "WeakMap", "AbortController", "setInterval", "closures"],
        user_prompt=(
            "Our single-page dashboard's memory climbs from 80MB to 1.4GB over 4 hours and API "
            "polling requests start piling up simultaneously. Identify every memory leak and "
            "concurrency bug in this widget class and rewrite it cleanly:\n\n"
            "```js\n"
            "const widgetMeta = new Map();\n"
            "class LiveChartWidget {\n"
            "  constructor(el, endpoint) {\n"
            "    this.el = el;\n"
            "    this.endpoint = endpoint;\n"
            "    this.bigCache = new Float64Array(500_000);\n"
            "    widgetMeta.set(el, { createdAt: Date.now(), widget: this });\n"
            "    window.addEventListener('resize', () => this.render());\n"
            "    this.timer = setInterval(async () => {\n"
            "      const res = await fetch(this.endpoint);\n"
            "      this.data = await res.json();\n"
            "      this.render();\n"
            "    }, 2000);\n"
            "  }\n"
            "  render() { /* updates this.el */ }\n"
            "  destroy() {\n"
            "    window.removeEventListener('resize', () => this.render());\n"
            "    this.el.remove();\n"
            "  }\n"
            "}\n"
            "```"
        ),
        thinking=r"""1. Hunt Down EVERY SINGLE Leak & Concurrency Bug in `LiveChartWidget`:

- **Bug 1: `window.removeEventListener('resize', () => this.render())` DOES NOTHING!**
  Each arrow function `() => this.render()` creates a **brand-new function reference**! `removeEventListener` looks for that exact reference, doesn't find it, and silently leaves the original listener permanently attached to `window`! That closure captures `this` -> which retains the detached DOM node `this.el` AND the 4MB `Float64Array` (`this.bigCache`) forever!
  Fix: Use a single `AbortController` (`this.#abortController`) and pass `{ signal: this.#abortController.signal }` to `addEventListener`! Calling `this.#abortController.abort()` automatically removes EVERY attached event listener cleanly (no manual bound reference juggling!).

- **Bug 2: `setInterval` NEVER cleared in `destroy()`!**
  Even after `destroy()`, the interval fires every 2 seconds forever, keeping `this`, `this.el`, and `this.bigCache` alive and hitting the backend indefinitely!

- **Bug 3: `setInterval(async () => ...)` causes overlapping request pile-up!**
  When the network slows down (> 2s latency), `setInterval` does NOT wait for the previous `fetch()` to finish—it spawns a brand-new concurrent `fetch()` every 2 seconds, piling up requests and rendering out-of-order stale data!
  Fix: Replace `setInterval` with a **self-scheduling recursive `setTimeout`** that schedules the next poll ONLY in `finally` AFTER the previous poll completes (and only if not destroyed!), AND pass `this.#abortController.signal` to `fetch()` so in-flight requests abort immediately on `destroy()`! Also pause polling when `document.hidden` (Page Visibility API) optionally or check `this.#destroyed`.

- **Bug 4: Strong `Map` keyed by DOM element (`widgetMeta.set(el, { ..., widget: this })`) retains detached DOM trees forever!**
  Because `widgetMeta` is a module-level strong `Map` and `destroy()` never deletes `el`, even if every listener and timer were cleaned up, `widgetMeta` permanently anchors `el` AND `this` (plus the 4MB `Float64Array`) in memory!
  Fix: Use **`WeakMap`** keyed by `el` (or delete in `destroy()` too)—WAIT A SECOND! Check for a subtle `WeakMap` retain cycle!
  In `WeakMap`, if the key is `el` and the value holds `widget` which holds `this.el`: does a `WeakMap` handle key->value->key cycles? YES! Per ECMAScript Ephemeron semantics, a `WeakMap` entry's value is ONLY kept strongly reachable while the key `el` is reachable from OUTSIDE the `WeakMap`! Once `el` is removed from the DOM and no external references to `el` or `widget` exist, the entire cycle is collected! Still, explicitly nulling `this.#el = null` and deleting from `WeakMap` in `destroy()` is even cleaner so `bigCache` can be collected immediately even if someone holds a stray reference to `el`!

- **Bug 5: Missing `res.ok` check & `try/catch` inside polling loop!**
  If a single poll fails (offline / 503), an unhandled rejection occurs and if we use recursive `setTimeout` without `try/catch/finally`, polling would silently die forever! Wrap poll in `try/catch/finally`, ignore `AbortError`, apply backoff or keep polling safely.

- **Bug 6: Idempotent `destroy()`!**
  Calling `destroy()` twice shouldn't crash (e.g., if `this.#el` is already `null`).

2. Mental Dry-Run:
- Instantiate widget -> registers `resize` with `{ signal }`, stores metadata in `WeakMap`, starts single sequential poll loop.
- Slow network (5s response) -> zero overlapping requests! Next 2s timer starts only AFTER the 5s response finishes.
- `destroy()` called mid-fetch -> sets `#destroyed = true`, clears pending timeout, aborts `#abortController` (detaching `resize` listener AND cancelling in-flight `fetch()`), deletes `WeakMap` entry, releases `#bigCache = null` and `#el = null`. Memory immediately drops back to baseline on GC!""",
        answer=r"""There are **5 distinct memory leaks and concurrency bugs** causing both the 1.4GB memory growth and the piling-up API requests:

1. **Broken `removeEventListener`**: Passing a fresh arrow function `() => this.render()` never matches the original listener, permanently pinning `this`, the detached DOM subtree, and the 4MB `Float64Array` to `window`.
2. **Uncancelled `setInterval`**: `destroy()` never clears `this.timer`, so polling continues forever on destroyed widgets.
3. **Overlapping `setInterval(async ...)` pile-up**: `setInterval` fires every 2s regardless of whether the prior `fetch()` completed, stacking concurrent requests whenever latency exceeds 2s.
4. **Strong module-level `Map` leak**: `widgetMeta.set(el, { ..., widget: this })` permanently anchors every detached DOM node and widget instance in memory.
5. **Unhandled fetch failures & uncancelled in-flight requests**: Non-2xx responses and network failures throw unhandled rejections, and in-flight requests continue after `destroy()`.

### Leak-Free, Non-Overlapping Rewrite
```js
// WeakMap prevents detached DOM nodes from being pinned in memory
const widgetMeta = new WeakMap();

export class LiveChartWidget {
  #el;
  #endpoint;
  #pollIntervalMs;
  #abortController;
  #pollTimerId = null;
  #destroyed = false;
  #bigCache;
  #data = null;

  constructor(el, endpoint, { pollIntervalMs = 2000 } = {}) {
    if (!(el instanceof Element)) {
      throw new TypeError('LiveChartWidget requires a valid DOM Element');
    }

    this.#el = el;
    this.#endpoint = endpoint;
    this.#pollIntervalMs = pollIntervalMs;
    this.#abortController = new AbortController();
    this.#bigCache = new Float64Array(500_000);

    widgetMeta.set(el, { createdAt: Date.now() });

    // Passing { signal } guarantees clean listener removal on abort()
    window.addEventListener('resize', () => this.render(), {
      signal: this.#abortController.signal,
      passive: true,
    });

    // Pause polling while browser tab is hidden to save battery & server load
    document.addEventListener(
      'visibilitychange',
      () => {
        if (!document.hidden && !this.#destroyed && this.#pollTimerId === null) {
          this.#poll();
        }
      },
      { signal: this.#abortController.signal }
    );

    this.#poll();
  }

  async #poll() {
    if (this.#destroyed || document.hidden) {
      return;
    }

    try {
      const res = await fetch(this.#endpoint, {
        signal: this.#abortController.signal,
        headers: { Accept: 'application/json' },
      });

      if (!res.ok) {
        throw new Error(`HTTP ${res.status}`);
      }

      const payload = await res.json();
      if (this.#destroyed) {
        return;
      }

      this.#data = payload;
      this.render();
    } catch (err) {
      if (err?.name === 'AbortError') {
        return;
      }
      // Log or surface transient errors without terminating the poll loop
      console.error('LiveChartWidget poll failed:', err);
    } finally {
      // Schedule next poll ONLY after the current one finishes (zero overlap)
      if (!this.#destroyed && !document.hidden) {
        this.#pollTimerId = setTimeout(() => {
          this.#pollTimerId = null;
          this.#poll();
        }, this.#pollIntervalMs);
      }
    }
  }

  render() {
    if (this.#destroyed || !this.#el) {
      return;
    }
    // Render using this.#data and this.#bigCache safely
  }

  destroy() {
    if (this.#destroyed) {
      return; // Idempotent
    }
    this.#destroyed = true;

    if (this.#pollTimerId !== null) {
      clearTimeout(this.#pollTimerId);
      this.#pollTimerId = null;
    }

    // Simultaneously removes all event listeners and aborts any in-flight fetch()
    this.#abortController.abort();

    if (this.#el) {
      widgetMeta.delete(this.#el);
      this.#el.remove();
      this.#el = null;
    }

    // Release large buffers immediately for GC
    this.#bigCache = null;
    this.#data = null;
  }
}
```

### Verification Summary
- **`AbortController` `{ signal }`**: Eliminates bound-reference mismatches in `removeEventListener` and aborts active network calls in one step.
- **Sequential `setTimeout` in `finally`**: Guarantees at most 1 in-flight request per widget at any time, regardless of network latency.
- **`WeakMap` + explicit buffer release**: Ensures zero retained references after `destroy()`.""",
    ),
    CodingExample(
        id="js-004",
        domain="JavaScript",
        task_type="security_audit",
        difficulty="master",
        subtopics=["prototype-pollution", "deep-merge", "deep-clone", "security", "WeakMap"],
        user_prompt=(
            "Write a secure `safeDeepMerge(target, source)` function in JavaScript that merges "
            "untrusted JSON-derived user configuration objects into a defaults object. It must be "
            "100% immune to Prototype Pollution, handle circular references safely without stack "
            "overflow, avoid mutating inputs, and preserve special types like `Date` and `RegExp`."
        ),
        thinking=r"""1. Deconstruct Security & Correctness Requirements:
- Merge untrusted user config `source` into `target` WITHOUT mutating either `target` or `source`.
- 100% immune to **Prototype Pollution** (`__proto__`, `constructor`, `prototype`).
- Immune to **circular reference infinite recursion** (`RangeError: Maximum call stack size exceeded`) and **depth-bomb DoS** (e.g., 10,000-level nested JSON payload).
- Preserve `Date`, `RegExp`, `Array` (cloning rather than sharing mutable references!).

2. Exhaustive Security & Edge-Case Audit:
- **Security Trap 1: Classic Prototype Pollution!**
  Payload: `JSON.parse('{"__proto__": {"isAdmin": true}}')` or `{"constructor": {"prototype": {"isAdmin": true}}}`.
  If a naive merge runs `result[key] = safeDeepMerge(result[key], source[key])`, accessing `result["__proto__"]` resolves to `Object.prototype`, and recursing mutates `Object.prototype.isAdmin = true` globally for the entire Node.js process!
  Fix (Defense-in-Depth):
  1. Explicitly block dangerous keys: `const FORBIDDEN_KEYS = new Set(['__proto__', 'constructor', 'prototype']);`.
  2. Iterate ONLY own enumerable keys via `Object.keys(obj)` (never `for...in` without `Object.hasOwn`!).
  3. Define properties on plain objects via `Object.defineProperty(out, key, { value, enumerable: true, writable: true, configurable: true })` (unlike `out[key] = value`, `Object.defineProperty` NEVER triggers the `__proto__` setter even if a key slipped past!).
  4. Verify `isPlainObject(val)` strictly: `val !== null && typeof val === 'object' && (Object.getPrototypeOf(val) === Object.prototype || Object.getPrototypeOf(val) === null)`.
- **Security Trap 2: Deeply nested JSON DoS (Stack Overflow)!**
  An attacker sends `{"a":{"a":{"a":...}}}` nested 5,000 levels deep -> crashes server with `RangeError`.
  Fix: Enforce an explicit `maxDepth` limit (default e.g. `32` or `64`), throwing a clear `RangeError` when exceeded!
- **Correctness Trap 3: Circular references!**
  Track visited objects in a `WeakMap` (`seen`) during cloning/merging (or track active ancestor stack `WeakSet` during merge so sibling shared references still clone cleanly without false circular positives!).
  WAIT A SECOND! That's a classic subtle distinction:
  - A diamond DAG `{ a: shared, b: shared }` is NOT circular—if you reject every revisit with a `WeakSet`, diamond objects break!
  - In `cloneValue(val, seenMap)`: a `WeakMap` mapping `original -> cloned` handles BOTH true cycles AND diamond DAGs accurately!
  - During `mergeObjects(base, patch, seenPair, depth)`: if `base` or `patch` is already in an active ancestor chain (`activePath = new WeakSet()`), stop/clone instead of recursing infinitely, and delete from `activePath` on stack unwind!
- **Correctness Trap 4: `Date` and `RegExp` cloning!**
  - `new Date(val.getTime())` (check: handles Invalid Date `NaN` cleanly too!).
  - `new RegExp(val.source, val.flags)` (preserving `lastIndex` if desired: `re.lastIndex = val.lastIndex`).
- **Correctness Trap 5: Arrays!**
  Should arrays merge index-by-index or replace? For configuration overrides, replacing the target array with a deep clone of the source array is overwhelmingly safer and more predictable (index merging causes bizarre hybrid lists when user overrides `allowedRoles: ["viewer"]` over `["admin", "editor"]` -> index merge would produce `["viewer", "editor"]`, a security bug!). Deep-clone the source array to replace target array cleanly!
- **Correctness Trap 6: `null` or primitive overrides!**
  If `target = { tls: { enabled: true } }` and `source = { tls: null }`, `source.tls` is NOT a plain object, so `result.tls` becomes `null` (intentional override) rather than crashing on `Object.keys(null)`.

3. Mental Trace:
- Attack 1: `safeDeepMerge({}, JSON.parse('{"__proto__":{"polluted":true}}'))` -> `__proto__` skipped -> `({}).polluted === undefined`!
- Attack 2: `safeDeepMerge({}, JSON.parse('{"constructor":{"prototype":{"polluted":true}}}'))` -> `constructor` skipped -> `({}).polluted === undefined`!
- Mutation check: Mutating returned object's nested fields or arrays does NOT mutate `target` or `source`.
- Circular check: `const a = {}; a.self = a; safeDeepMerge({}, a);` -> does not stack overflow, handles cleanly via `WeakMap`.""",
        answer=r"""A secure deep merge must defend against **Prototype Pollution** (`__proto__`, `constructor`, `prototype`), **input mutation** (shared nested references), **circular references**, and **deep-nesting stack overflow DoS**—and should replace arrays rather than index-merging them (index-merging permission arrays like `['admin', 'editor']` with `['viewer']` would silently produce `['viewer', 'editor']`).

```js
const FORBIDDEN_KEYS = new Set(['__proto__', 'constructor', 'prototype']);

function isPlainObject(value) {
  if (value === null || typeof value !== 'object') {
    return false;
  }
  const proto = Object.getPrototypeOf(value);
  return proto === Object.prototype || proto === null;
}

function safeSet(obj, key, value) {
  // Object.defineProperty never triggers prototype setters such as __proto__
  Object.defineProperty(obj, key, {
    value,
    enumerable: true,
    writable: true,
    configurable: true,
  });
}

function deepClone(value, seen, depth, maxDepth) {
  if (depth > maxDepth) {
    throw new RangeError(`Maximum nesting depth (${maxDepth}) exceeded`);
  }

  if (value === null || typeof value !== 'object') {
    return value;
  }

  if (seen.has(value)) {
    return seen.get(value);
  }

  if (value instanceof Date) {
    return new Date(value.getTime());
  }

  if (value instanceof RegExp) {
    const copy = new RegExp(value.source, value.flags);
    copy.lastIndex = value.lastIndex;
    return copy;
  }

  if (Array.isArray(value)) {
    const arrCopy = [];
    seen.set(value, arrCopy);
    for (let i = 0; i < value.length; i++) {
      arrCopy[i] = deepClone(value[i], seen, depth + 1, maxDepth);
    }
    return arrCopy;
  }

  if (isPlainObject(value)) {
    const objCopy = {};
    seen.set(value, objCopy);
    for (const key of Object.keys(value)) {
      if (FORBIDDEN_KEYS.has(key)) {
        continue;
      }
      safeSet(objCopy, key, deepClone(value[key], seen, depth + 1, maxDepth));
    }
    return objCopy;
  }

  // Fallback for unsupported non-plain objects: return as-is without mutating prototypes
  return value;
}

function mergeInternal(target, source, activeSources, depth, maxDepth) {
  if (depth > maxDepth) {
    throw new RangeError(`Maximum merge depth (${maxDepth}) exceeded`);
  }

  if (!isPlainObject(target) || !isPlainObject(source)) {
    return deepClone(source, new WeakMap(), depth, maxDepth);
  }

  if (activeSources.has(source)) {
    throw new TypeError('Circular reference detected in untrusted merge source');
  }

  activeSources.add(source);
  try {
    const result = deepClone(target, new WeakMap(), depth, maxDepth);

    for (const key of Object.keys(source)) {
      if (FORBIDDEN_KEYS.has(key)) {
        continue;
      }

      const sourceVal = source[key];
      const hasTargetKey = Object.hasOwn(result, key);
      const targetVal = hasTargetKey ? result[key] : undefined;

      if (isPlainObject(targetVal) && isPlainObject(sourceVal)) {
        safeSet(
          result,
          key,
          mergeInternal(targetVal, sourceVal, activeSources, depth + 1, maxDepth)
        );
      } else {
        // Arrays, Dates, RegExps, primitives, and null replace target cleanly via deep clone
        safeSet(result, key, deepClone(sourceVal, new WeakMap(), depth + 1, maxDepth));
      }
    }

    return result;
  } finally {
    activeSources.delete(source);
  }
}

/**
 * Immutably and securely merges untrusted plain-object configuration into defaults.
 */
export function safeDeepMerge(target, source, { maxDepth = 32 } = {}) {
  if (!isPlainObject(target)) {
    throw new TypeError('target must be a plain object');
  }
  if (source === undefined) {
    return deepClone(target, new WeakMap(), 0, maxDepth);
  }
  if (!isPlainObject(source)) {
    throw new TypeError('source must be a plain object');
  }

  return mergeInternal(target, source, new WeakSet(), 0, maxDepth);
}
```

### Security Guarantees
- **Immune to Prototype Pollution**: Blocks `__proto__`, `constructor`, and `prototype`, iterates only `Object.keys`, and writes exclusively with `Object.defineProperty`.
- **Immune to Depth-Bomb DoS & Cycles**: Caps recursion at `maxDepth` and tracks active ancestor objects with a `WeakSet` (while still permitting benign shared DAG references).
- **Zero Input Mutation**: Deep-clones `target`, `source`, nested arrays, `Date`, and `RegExp` values.""",
    ),
    CodingExample(
        id="js-005",
        domain="JavaScript",
        task_type="optimization",
        difficulty="master",
        subtopics=["event-loop", "microtasks", "Web-Workers", "Transferable", "ArrayBuffer"],
        user_prompt=(
            "Explain why our browser UI completely freezes (cannot scroll, click, or paint) when "
            "we 'yield' using `await Promise.resolve()` inside a heavy 10-million-item data "
            "processing loop, and provide two real solutions: (1) true main-thread chunked yielding "
            "and (2) zero-copy offloading to a Web Worker with `Transferable` `ArrayBuffer`."
        ),
        thinking=r"""1. Diagnose the Root Cause (Event Loop Microtask Starvation!):
- Many JS developers mistakenly think `await Promise.resolve()` yields to the browser renderer!
- **Why that completely freezes the UI**:
  - `Promise` callbacks run in the **Microtask Queue**, NOT the Macrotask Queue!
  - The browser's Event Loop specification requires draining the **ENTIRE microtask queue to empty** (including any newly queued microtasks!) BEFORE the browser can ever run `requestAnimationFrame`, handle user input events, or repaint!
  - Therefore, a loop calling `await Promise.resolve()` 10 million times queues 10 million microtasks in a row—the browser CANNOT paint a single frame until ALL 10 million iterations finish! It actually makes the freeze WORSE than a synchronous loop because of microtask allocation overhead!

2. Solution 1 — True Main-Thread Cooperative Yielding:
- To let the browser handle clicks, scrolling, and painting, you MUST yield to the **macrotask queue** (or modern Prioritized Task Scheduling API `scheduler.yield()`).
- Best practice:
  - Don't yield every single iteration (yielding 10M times adds huge overhead!). Instead, process in time-sliced chunks using a frame budget (e.g., `const BUDGET_MS = 8;` measured via `performance.now()`).
  - When `performance.now() - sliceStart >= BUDGET_MS`, yield via:
    - `await scheduler.yield()` if `globalThis.scheduler?.yield` exists (Chromium / modern browsers—preserves task continuation priority without getting starved behind third-party scripts!).
    - Otherwise fallback to a macrotask (`MessageChannel` or `setTimeout(r, 0)`—note: `setTimeout(r, 0)` gets clamped to **4ms** after 5 nested calls per HTML spec! `MessageChannel` has **0ms** clamping, making it much faster when yielding repeatedly!).
  - Support `AbortSignal` so the user can cancel long-running computation cleanly.

3. Solution 2 — True Parallelism via Web Worker + Zero-Copy `Transferable` `ArrayBuffer`:
- Even with chunked yielding, heavy math still competes with the main thread. A **Web Worker** runs on a separate OS thread!
- **Critical Performance Trap**: Calling `worker.postMessage(largeFloat64Array)` **structured-clones (copies)** the entire 80MB buffer across threads, stalling both threads and doubling peak RAM!
- **Zero-Copy Transfer**: Pass `[buffer]` as the second `transfer` argument:
  `worker.postMessage({ buffer }, [buffer]);`
  - Transfers ownership in **O(1)** (~0.1ms regardless of size!).
  - **CRITICAL GOTCHA**: Immediately after transfer, the sender's `buffer` becomes **detached (`buffer.byteLength === 0`)**! Attempting to read it on the main thread afterwards yields empty data / errors. The worker transfers the result buffer back `[result.buffer]` when done!
- **CRITICAL LIFECYCLE GOTCHA**: Always attach `worker.onerror` and `worker.onmessageerror` handlers, clean up listeners/reject pending promises on error or abort, and call `worker.terminate()` when done or cancelled so you don't leak OS threads!

4. Mental Verification:
- Check Solution 1: `yieldToMain()` uses `scheduler.yield()` fallback to `MessageChannel` (avoiding 4ms `setTimeout` nesting clamp!).
- Check Solution 2: Main-thread wrapper handles `message`, `error`, `messageerror`, and `AbortSignal` (calling `worker.terminate()` on abort to stop CPU immediately!). Verify detached-buffer guard (`if (data.buffer.byteLength === 0)`).""",
        answer=r"""### Why `await Promise.resolve()` Still Freezes the UI
`Promise` continuations run in the **Microtask Queue**, and the browser event loop must drain the **entire microtask queue** before it is allowed to handle input events, run `requestAnimationFrame`, or repaint. Calling `await Promise.resolve()` inside a loop simply chains microtasks back-to-back, starving the renderer completely—and adding microtask overhead on top.

---

### Solution 1: Time-Sliced Macrotask Yielding (Main Thread)
Yield only when a time slice exceeds a frame budget (e.g., `8ms`), using `scheduler.yield()` when available and falling back to `MessageChannel` (which avoids the HTML spec's 4ms clamping imposed on nested `setTimeout(..., 0)` calls).

```js
const yieldChannel = typeof MessageChannel !== 'undefined' ? new MessageChannel() : null;

function yieldToMain() {
  if (globalThis.scheduler?.yield) {
    return globalThis.scheduler.yield();
  }
  if (yieldChannel) {
    return new Promise((resolve) => {
      yieldChannel.port1.onmessage = () => resolve();
      yieldChannel.port2.postMessage(null);
    });
  }
  return new Promise((resolve) => setTimeout(resolve, 0));
}

/**
 * Processes a large Float64Array cooperatively without blocking paint or input.
 */
export async function processInSlices(data, { budgetMs = 8, signal = null } = {}) {
  let sum = 0;
  let sliceStart = performance.now();

  for (let i = 0; i < data.length; i++) {
    // Example heavy work
    sum += Math.sqrt(Math.abs(data[i])) * 1.0001;

    // Check time budget periodically (every 4096 items avoids calling performance.now() per item)
    if ((i & 4095) === 4095 && performance.now() - sliceStart >= budgetMs) {
      if (signal?.aborted) {
        throw signal.reason ?? new DOMException('Aborted', 'AbortError');
      }
      await yieldToMain();
      sliceStart = performance.now();
    }
  }

  return sum;
}
```

---

### Solution 2: True Off-Thread Execution with Zero-Copy `Transferable`
Passing `[typedArray.buffer]` as the second argument to `postMessage` transfers memory ownership in O(1) without cloning 80MB across threads.

#### `compute-worker.js`
```js
self.addEventListener('message', (event) => {
  const { buffer } = event.data;
  const input = new Float64Array(buffer);
  const output = new Float64Array(input.length);

  for (let i = 0; i < input.length; i++) {
    output[i] = Math.sqrt(Math.abs(input[i])) * 1.0001;
  }

  // Transfer output buffer back to main thread with zero copy
  self.postMessage({ buffer: output.buffer }, [output.buffer]);
});
```

#### Main Thread Caller
```js
export function runTransformInWorker(float64Array, { signal = null } = {}) {
  if (float64Array.buffer.byteLength === 0) {
    return Promise.reject(new TypeError('Input ArrayBuffer is already detached or empty'));
  }
  if (signal?.aborted) {
    return Promise.reject(signal.reason ?? new DOMException('Aborted', 'AbortError'));
  }

  // Guard against transferring a slice view that shares a larger underlying ArrayBuffer
  const isFullBufferView =
    float64Array.byteOffset === 0 &&
    float64Array.byteLength === float64Array.buffer.byteLength;
  const transferableBuffer = isFullBufferView
    ? float64Array.buffer
    : float64Array.slice().buffer;

  return new Promise((resolve, reject) => {
    const worker = new Worker(new URL('./compute-worker.js', import.meta.url), {
      type: 'module',
    });

    const cleanup = () => {
      signal?.removeEventListener('abort', onAbort);
      worker.terminate();
    };

    const onAbort = () => {
      cleanup();
      reject(signal.reason ?? new DOMException('Aborted', 'AbortError'));
    };

    signal?.addEventListener('abort', onAbort, { once: true });

    worker.addEventListener('message', (event) => {
      const result = new Float64Array(event.data.buffer);
      cleanup();
      resolve(result);
    });

    worker.addEventListener('error', (errEvent) => {
      cleanup();
      reject(new Error(`Worker execution failed: ${errEvent.message}`));
    });

    worker.addEventListener('messageerror', () => {
      cleanup();
      reject(new Error('Worker failed to deserialize message payload'));
    });

    // Zero-copy transfer: transferableBuffer is now detached (byteLength === 0) on this thread
    worker.postMessage({ buffer: transferableBuffer }, [transferableBuffer]);
  });
}
```

### Critical Gotchas Handled
- **Subarray view safety**: If `float64Array` is a view over part of a larger `ArrayBuffer`, transferring `float64Array.buffer` would silently detach unrelated views; checking `byteOffset`/`byteLength` prevents data corruption.
- **Immediate thread termination on abort**: Cancelling the `AbortSignal` calls `worker.terminate()` immediately so background CPU stops burning cycles.""",
    ),
    CodingExample(
        id="js-006",
        domain="JavaScript",
        task_type="architecture",
        difficulty="master",
        subtopics=["state-machine", "event-emitter", "reentrancy", "error-cause", "immutability"],
        eval_split=True,
        user_prompt=(
            "Build a robust finite state machine (`createStateMachine`) in vanilla ES2024 for an "
            "order lifecycle (`draft -> pending -> paid -> shipped -> delivered`, plus `cancelled` / "
            "`refunded`). Guard against invalid transitions, re-entrant transitions triggered inside "
            "listeners, listeners unsubscribing themselves mid-dispatch, and exceptions thrown by "
            "individual subscribers breaking state consistency."
        ),
        thinking=r"""1. Deconstruct Requirements & Subtle Runtime Hazards:
- Finite state machine with explicit allowed transition graph and optional guard predicates.
- Subscribers notified on every valid state transition.
- Must defend against **4 notoriously nasty production bugs**:
  1. **Invalid transitions**: e.g., `delivered -> draft` or unknown event -> must throw a descriptive error (or return typed failure) without corrupting state.
  2. **Re-entrant transitions triggered inside a listener!**
     Suppose we transition `draft -> pending`, and Listener A synchronously calls `machine.transition('PAY')` *while* `draft -> pending` is still notifying Listener B!
     Without protection, Listener B receives `pending -> paid` BEFORE it ever receives `draft -> pending` (inverted event order — catastrophic in financial/order systems!).
     Fix: Maintain a `#isDispatching` flag + FIFO `#pendingQueue` (or explicitly disallow synchronous re-entrancy / queue nested transitions to run strictly AFTER all listeners finish seeing the current transition!). Queuing nested transitions in FIFO order guarantees **causal event ordering** for every listener! (Also cap max queue depth to prevent infinite ping-pong transition loops!)
  3. **Listeners mutating the subscriber set during dispatch (unsubscribing themselves or another listener mid-emit)!**
     If you iterate a live `Array` with `for (let i = 0; i < arr.length; i++)` and listener 0 splices itself out, listener 1 shifts to index 0 and gets **SKIPPED**!
     Fix: Store listeners in a `Set` AND snapshot `[...listeners]` before iterating (also check `listeners.has(fn)` before calling each snapshotted listener in case an earlier listener unsubscribed a later one during the same emit!).
  4. **One subscriber throwing an exception breaks subsequent subscribers & leaves `#isDispatching = true` forever!**
     If Listener A throws and you don't isolate subscriber errors or use `try/finally`:
     - Listener B never hears about a state change that ALREADY happened!
     - `#isDispatching` gets stuck `true` forever, bricking the state machine!
     Fix: Run every listener inside its own `try/catch`, collect errors (or invoke an `onListenerError` hook / rethrow an `AggregateError` after finishing dispatch), and ALWAYS reset `#isDispatching = false` in `finally`!
  5. **State/context mutation by listeners!**
     If listeners receive a direct reference to internal mutable `context`, one buggy listener can corrupt shared state. Pass a frozen shallow snapshot (`Object.freeze({ ...context })`) in transition events.

2. Mental Dry-Run:
- Define order transitions:
  - `draft`: `{ SUBMIT: 'pending', CANCEL: 'cancelled' }`
  - `pending`: `{ PAY: 'paid', CANCEL: 'cancelled' }`
  - `paid`: `{ SHIP: 'shipped', REFUND: 'refunded' }`
  - `shipped`: `{ DELIVER: 'delivered', REFUND: 'refunded' }`
  - `delivered`: `{ REFUND: 'refunded' }`
  - `cancelled`: `{}` (terminal)
  - `refunded`: `{}` (terminal)
- Trace re-entrant transition:
  - `machine.send('SUBMIT')` -> state becomes `pending`.
  - `#isDispatching = true`.
  - Listener 1 runs, sees `draft -> pending`, calls `machine.send('PAY')` -> queued because `#isDispatching` is true!
  - Listener 2 runs, sees `draft -> pending` (correct causal order!).
  - Current dispatch finishes -> loop pops queued `'PAY'` -> state becomes `paid` -> Listener 1 & 2 both see `pending -> paid`!
- Trace infinite loop guard:
  - If Listener 1 keeps triggering cyclic transitions endlessly, queue depth cap (`maxQueuedTransitions = 100`) trips and throws a `RangeError`, resetting `#isDispatching` cleanly in `finally`.
- Trace Listener 1 unsubscribing Listener 2 during dispatch:
  - Snapshot has `[L1, L2]`. L1 unsubscribes L2 (`listeners.delete(L2)`). Next loop step checks `if (!listeners.has(fn)) continue;` -> L2 is cleanly skipped!""",
        answer=r"""A naive event-driven state machine breaks subtly in production when listeners unsubscribe mid-emit, throw exceptions, or trigger nested transitions (which invert event order for sibling subscribers). The implementation below enforces strict causal ordering via a bounded FIFO dispatch queue, isolates subscriber errors, and snapshots listeners safely.

```js
export class InvalidTransitionError extends Error {
  constructor(state, event, options) {
    super(`Invalid transition: event "${event}" is not allowed from state "${state}"`, options);
    this.name = 'InvalidTransitionError';
    this.state = state;
    this.event = event;
  }
}

export function createStateMachine({
  initialState,
  transitions,
  initialContext = {},
  onListenerError = null,
  maxQueuedTransitions = 100,
}) {
  if (!Object.hasOwn(transitions, initialState)) {
    throw new RangeError(`Initial state "${initialState}" is not defined in transitions`);
  }

  let currentState = initialState;
  let context = { ...initialContext };
  const listeners = new Set();
  const pendingQueue = [];
  let isDispatching = false;

  function applySingleTransition(event, payload) {
    const stateTransitions = transitions[currentState];
    if (!stateTransitions || !Object.hasOwn(stateTransitions, event)) {
      throw new InvalidTransitionError(currentState, event);
    }

    const rule = stateTransitions[event];
    const targetState = typeof rule === 'string' ? rule : rule.target;
    const guard = typeof rule === 'object' ? rule.guard : null;
    const reduce = typeof rule === 'object' ? rule.reduce : null;

    if (!Object.hasOwn(transitions, targetState)) {
      throw new RangeError(`Target state "${targetState}" is not defined in transitions`);
    }

    if (typeof guard === 'function') {
      const allowed = guard(Object.freeze({ ...context }), payload);
      if (!allowed) {
        throw new InvalidTransitionError(currentState, event, {
          cause: new Error(`Guard rejected event "${event}" in state "${currentState}"`),
        });
      }
    }

    const prevState = currentState;
    let nextContext = context;
    if (typeof reduce === 'function') {
      try {
        const updated = reduce(Object.freeze({ ...context }), payload);
        nextContext = updated && typeof updated === 'object' ? { ...updated } : context;
      } catch (err) {
        throw new Error(`Context reducer failed for "${prevState}" -> "${event}"`, {
          cause: err,
        });
      }
    }

    // Commit state and context atomically only after guard and reducer succeed
    currentState = targetState;
    context = nextContext;

    const snapshotEvent = Object.freeze({
      from: prevState,
      to: currentState,
      event,
      payload,
      context: Object.freeze({ ...context }),
    });

    // Snapshot listeners so add/delete during dispatch never skips or double-calls
    const subscriberErrors = [];
    for (const fn of [...listeners]) {
      if (!listeners.has(fn)) {
        continue; // Unsubscribed by an earlier listener during this dispatch
      }
      try {
        fn(snapshotEvent);
      } catch (err) {
        if (typeof onListenerError === 'function') {
          onListenerError(err, snapshotEvent);
        } else {
          subscriberErrors.push(err);
        }
      }
    }

    if (subscriberErrors.length > 0) {
      throw new AggregateError(
        subscriberErrors,
        `${subscriberErrors.length} listener(s) failed during "${prevState}" -> "${currentState}"`
      );
    }
  }

  return {
    get state() {
      return currentState;
    },

    get context() {
      return Object.freeze({ ...context });
    },

    can(event) {
      const stateTransitions = transitions[currentState];
      return Boolean(stateTransitions && Object.hasOwn(stateTransitions, event));
    },

    subscribe(listener) {
      if (typeof listener !== 'function') {
        throw new TypeError('Listener must be a function');
      }
      listeners.add(listener);
      return () => {
        listeners.delete(listener);
      };
    },

    send(event, payload) {
      // Queue re-entrant transitions so every listener sees events in strict causal order
      if (isDispatching) {
        if (pendingQueue.length >= maxQueuedTransitions) {
          throw new RangeError(
            `Exceeded maxQueuedTransitions (${maxQueuedTransitions}); check for cyclic listener loops`
          );
        }
        pendingQueue.push({ event, payload });
        return currentState;
      }

      isDispatching = true;
      try {
        applySingleTransition(event, payload);

        while (pendingQueue.length > 0) {
          const next = pendingQueue.shift();
          applySingleTransition(next.event, next.payload);
        }
      } finally {
        pendingQueue.length = 0;
        isDispatching = false;
      }

      return currentState;
    },
  };
}

// Example: Order lifecycle configuration
export function createOrderMachine(orderId) {
  return createStateMachine({
    initialState: 'draft',
    initialContext: { orderId, paidAt: null, trackingId: null },
    transitions: {
      draft: { SUBMIT: 'pending', CANCEL: 'cancelled' },
      pending: {
        PAY: {
          target: 'paid',
          guard: (_ctx, payload) => Number.isFinite(payload?.amountCents) && payload.amountCents > 0,
          reduce: (ctx, payload) => ({ ...ctx, paidAt: Date.now(), amountCents: payload.amountCents }),
        },
        CANCEL: 'cancelled',
      },
      paid: {
        SHIP: {
          target: 'shipped',
          guard: (_ctx, payload) => typeof payload?.trackingId === 'string' && payload.trackingId.length > 0,
          reduce: (ctx, payload) => ({ ...ctx, trackingId: payload.trackingId }),
        },
        REFUND: 'refunded',
      },
      shipped: { DELIVER: 'delivered', REFUND: 'refunded' },
      delivered: { REFUND: 'refunded' },
      cancelled: {},
      refunded: {},
    },
  });
}
```

### Safeguards Verified
- **Causal event order**: Re-entrant `send()` calls inside listeners are queued FIFO so sibling listeners never observe `pending -> paid` before `draft -> pending`.
- **Safe mid-dispatch unsubscription**: Iterating a snapshot while checking `listeners.has(fn)` prevents skipped indices and avoids calling already-unsubscribed listeners.
- **Fault isolation**: A throwing subscriber never prevents remaining listeners from running and never leaves `isDispatching` stuck `true`.""",
    ),
]
