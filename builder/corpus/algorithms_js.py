"""30 Distinct Master-Class JavaScript (ES2024+) & Node.js ESM Algorithms, UI/Game Engines & Security Examples."""

from __future__ import annotations

from builder.schema import CodingExample

# (id, domain, task_type, subtopics, eval_split, prompt, thinking, code, explanation)
_SPECS: list[tuple[str, str, str, list[str], bool, str, str, str, str]] = [
    (
        "js-alg-001",
        "JavaScript",
        "algorithms",
        ["JavaScript", "Quadtree", "game-dev", "spatial-index"],
        False,
        "Implement a 2D Quadtree spatial index in ES2024 JavaScript supporting `insert(item)` (`{x, y, id}`), `queryRange(rect)` returning all items inside a bounding rectangle, and a `maxDepth` guard to prevent infinite subdivision on identical coordinates.",
        r"""1. Game-Engine Quadtree Pitfall:
- If 10 entities spawn at the EXACT same `(x, y)` coordinate and there is no `maxDepth`, subdividing forever causes a `RangeError: Maximum call stack size exceeded`! Always cap `depth < maxDepth`!
- Keep half-open or inclusive AABB intersection clean (`!(rx + rw < bx || rx > bx + bw || ry + rh < by || ry > by + bh)`).
- Return found items into a caller-supplied `out = []` array to avoid extra allocations during recursive traversal!""",
        r'''export class Quadtree {
  constructor(bounds, { capacity = 8, maxDepth = 8, depth = 0 } = {}) {
    this.bounds = bounds; // { x, y, w, h }
    this.capacity = capacity;
    this.maxDepth = maxDepth;
    this.depth = depth;
    this.items = [];
    this.children = null;
  }

  #contains(b, p) {
    return p.x >= b.x && p.x <= b.x + b.w && p.y >= b.y && p.y <= b.y + b.h;
  }

  #intersects(a, b) {
    return !(a.x + a.w < b.x || a.x > b.x + b.w || a.y + a.h < b.y || a.y > b.y + b.h);
  }

  #subdivide() {
    const { x, y, w, h } = this.bounds;
    const hw = w / 2;
    const hh = h / 2;
    const opts = { capacity: this.capacity, maxDepth: this.maxDepth, depth: this.depth + 1 };
    this.children = [
      new Quadtree({ x, y, w: hw, h: hh }, opts),
      new Quadtree({ x: x + hw, y, w: hw, h: hh }, opts),
      new Quadtree({ x, y: y + hh, w: hw, h: hh }, opts),
      new Quadtree({ x: x + hw, y: y + hh, w: hw, h: hh }, opts),
    ];
  }

  insert(item) {
    if (!this.#contains(this.bounds, item)) return false;
    if (!this.children && (this.items.length < this.capacity || this.depth >= this.maxDepth)) {
      this.items.push(item);
      return true;
    }
    if (!this.children) {
      this.#subdivide();
      const existing = this.items;
      this.items = [];
      for (const prev of existing) {
        for (const child of this.children) {
          if (child.insert(prev)) break;
        }
      }
    }
    for (const child of this.children) {
      if (child.insert(item)) return true;
    }
    return false;
  }

  queryRange(range, out = []) {
    if (!this.#intersects(this.bounds, range)) return out;
    for (const item of this.items) {
      if (this.#contains(range, item)) out.push(item);
    }
    if (this.children) {
      for (const child of this.children) child.queryRange(range, out);
    }
    return out;
  }
}
''',
        "Guards against infinite recursion on stacked coordinates via `maxDepth` and accumulates range matches into a single reusable output array.",
    ),
    (
        "js-alg-002",
        "JavaScript",
        "algorithms",
        ["JavaScript", "reactive-signals", "fine-grained-reactivity", "frontend"],
        False,
        "Build a minimal fine-grained reactive Signals engine (`createSignal`, `createComputed`, `createEffect`) in ES2024 JavaScript with automatic dependency tracking, nested effect stack safety, and disposal cleanup.",
        r"""1. Reactivity Pitfalls:
- Use an explicit stack `activeStack` (not a single scalar variable!) so nested `computed` reads inside an `effect` restore the outer subscriber properly!
- Clean up stale subscriptions before each re-run (dynamic conditional branches like `flag() ? a() : b()` shouldn't stay subscribed to `b` when `flag` is true!).
- Use `Object.is(value, next)` so setting a signal to the exact same value (or `NaN` -> `NaN`) skips redundant notifications!
- Snapshot subscribers `[...subs]` during notification so re-subscribing during iteration never causes an infinite `Set` loop!""",
        r'''const observerStack = [];

export function createSignal(initialValue) {
  let value = initialValue;
  const subscribers = new Set();

  function read() {
    const active = observerStack.at(-1);
    if (active) {
      subscribers.add(active);
      active.deps.add(subscribers);
    }
    return value;
  }

  function write(next) {
    const resolved = typeof next === 'function' ? next(value) : next;
    if (Object.is(value, resolved)) return;
    value = resolved;
    for (const sub of [...subscribers]) {
      sub.execute();
    }
  }

  return [read, write];
}

export function createEffect(fn) {
  const effect = {
    deps: new Set(),
    disposed: false,
    cleanup() {
      for (const depSet of this.deps) depSet.delete(this);
      this.deps.clear();
    },
    execute() {
      if (this.disposed) return;
      this.cleanup();
      observerStack.push(this);
      try {
        fn();
      } finally {
        observerStack.pop();
      }
    },
  };
  effect.execute();
  return () => {
    effect.disposed = true;
    effect.cleanup();
  };
}

export function createComputed(fn) {
  const [get, set] = createSignal(undefined);
  createEffect(() => set(fn()));
  return get;
}
''',
        "Tracks dynamic branches cleanly by clearing prior dependencies before each re-run, uses `Object.is` for equality, and snapshots subscriber sets during notification.",
    ),
    (
        "js-alg-003",
        "JavaScript",
        "algorithms",
        ["JavaScript", "deepEqual", "cycles", "Map-Set-Date"],
        False,
        "Write a cycle-safe structural `deepEqual(a, b)` function in ES2024 JavaScript that handles primitives (`NaN`, `+0/-0` via `Object.is`), plain objects, arrays, `Date`, `RegExp`, `Map`, `Set`, and circular references without stack overflow.",
        r"""1. Subtle JS Equality Traps:
- `NaN === NaN` is false, whereas `Object.is(NaN, NaN)` is true!
- Circular objects (`a.self = a; b.self = b`) cause infinite recursion unless tracked in a `WeakMap` (`seen.get(a) === b`)!
- `Object.getPrototypeOf(a) !== Object.getPrototypeOf(b)` distinguishes plain objects vs class instances vs arrays cleanly.
- `RegExp`: compare both `.source` AND `.flags`! `Date`: compare `Object.is(a.getTime(), b.getTime())` (handles Invalid Date `NaN`!).""",
        r'''export function deepEqual(a, b, seen = new WeakMap()) {
  if (Object.is(a, b)) return true;
  if (a === null || b === null || typeof a !== 'object' || typeof b !== 'object') {
    return false;
  }
  if (Object.getPrototypeOf(a) !== Object.getPrototypeOf(b)) return false;

  if (seen.get(a) === b) return true;
  seen.set(a, b);

  if (a instanceof Date) return Object.is(a.getTime(), b.getTime());
  if (a instanceof RegExp) return a.source === b.source && a.flags === b.flags;

  if (Array.isArray(a)) {
    if (a.length !== b.length) return false;
    for (let i = 0; i < a.length; i++) {
      if (!deepEqual(a[i], b[i], seen)) return false;
    }
    return true;
  }

  if (a instanceof Map) {
    if (a.size !== b.size) return false;
    for (const [k, v] of a) {
      if (!b.has(k) || !deepEqual(v, b.get(k), seen)) return false;
    }
    return true;
  }

  if (a instanceof Set) {
    if (a.size !== b.size) return false;
    for (const v of a) {
      if (!b.has(v)) return false;
    }
    return true;
  }

  const keysA = Object.keys(a);
  const keysB = Object.keys(b);
  if (keysA.length !== keysB.length) return false;
  for (const k of keysA) {
    if (!Object.hasOwn(b, k) || !deepEqual(a[k], b[k], seen)) return false;
  }
  return true;
}
''',
        "Tracks visited pairs in a `WeakMap` to handle circular graphs safely and compares `Date`, `RegExp`, `Map`, `Set`, arrays, and `Object.hasOwn` keys accurately.",
    ),
    (
        "js-alg-004",
        "JavaScript",
        "algorithms",
        ["JavaScript", "debounce", "throttle", "timers"],
        False,
        "Implement production `debounce(fn, waitMs, { leading, trailing })` with `.cancel()` and `.flush()` methods in ES2024 JavaScript, preserving `this` context and latest arguments cleanly.",
        r"""1. Debounce Edge Cases:
- Leading + trailing: if invoked ONLY once with `{ leading: true, trailing: true }`, it MUST fire once on leading edge and NOT fire a duplicate trailing call! Only fire trailing if additional calls arrived during the wait window!
- `.cancel()` clears pending timer & stored args so destroyed UI components never fire stale callbacks!
- `.flush()` immediately executes pending trailing invocation and clears timer.""",
        r'''export function debounce(fn, waitMs, { leading = false, trailing = true } = {}) {
  let timer = null;
  let lastArgs = null;
  let lastThis = null;
  let hasPendingTrailing = false;

  function invoke() {
    const args = lastArgs;
    const ctx = lastThis;
    lastArgs = null;
    lastThis = null;
    hasPendingTrailing = false;
    return fn.apply(ctx, args);
  }

  function debounced(...args) {
    lastArgs = args;
    lastThis = this;
    const callNow = leading && timer === null;

    if (timer !== null) clearTimeout(timer);
    hasPendingTrailing = !callNow;

    timer = setTimeout(() => {
      timer = null;
      if (trailing && hasPendingTrailing) invoke();
    }, waitMs);

    if (callNow) return invoke();
    return undefined;
  }

  debounced.cancel = () => {
    if (timer !== null) clearTimeout(timer);
    timer = null;
    lastArgs = null;
    lastThis = null;
    hasPendingTrailing = false;
  };

  debounced.flush = () => {
    if (timer === null) return undefined;
    clearTimeout(timer);
    timer = null;
    return trailing && hasPendingTrailing ? invoke() : undefined;
  };

  return debounced;
}
''',
        "Prevents duplicate double-firing on single calls when both `leading` and `trailing` are enabled, and provides `.cancel()` and `.flush()` lifecycle controls.",
    ),
    (
        "js-alg-005",
        "JavaScript",
        "algorithms",
        ["JavaScript", "undo-redo", "command-pattern", "editor"],
        False,
        "Implement a bounded Undo/Redo Command History stack in ES2024 JavaScript supporting `execute(cmd)`, `undo()`, `redo()`, `maxHistory` eviction, and automatic redo-stack clearing whenever a new command executes after undo.",
        r"""1. Undo/Redo Invariants:
- When a new command runs after `undo()`, the entire redo branch MUST be cleared (otherwise redo jumps to an inconsistent timeline!).
- Bounding `maxHistory` prevents unbounded RAM growth in long-lived editors/games!
- Wrap `cmd.execute()` so if it throws, the failed command is NEVER pushed onto the undo stack!
2. Edge Cases & Trace:
- Calling `undo()` or `redo()` when the respective stack is empty returns `false` safely.
- Evicting the oldest undo entry (`shift()`) keeps long-running game level editors and web apps memory-bounded.""",
        r'''export class CommandHistory {
  #undoStack = [];
  #redoStack = [];
  #maxHistory;

  constructor(maxHistory = 100) {
    this.#maxHistory = Math.max(1, maxHistory);
  }

  get canUndo() { return this.#undoStack.length > 0; }
  get canRedo() { return this.#redoStack.length > 0; }

  execute(command) {
    command.do();
    this.#undoStack.push(command);
    if (this.#undoStack.length > this.#maxHistory) {
      this.#undoStack.shift();
    }
    this.#redoStack.length = 0;
  }

  undo() {
    if (!this.canUndo) return false;
    const cmd = this.#undoStack.pop();
    cmd.undo();
    this.#redoStack.push(cmd);
    return true;
  }

  redo() {
    if (!this.canRedo) return false;
    const cmd = this.#redoStack.pop();
    cmd.do();
    this.#undoStack.push(cmd);
    return true;
  }
}
''',
        "Enforces strict stack invariants: failed commands never corrupt history, redo clears on branch divergence, and `maxHistory` caps memory.",
    ),
    (
        "js-alg-006",
        "JavaScript",
        "algorithms",
        ["JavaScript", "virtual-list", "UI-performance", "windowing"],
        False,
        "Write a pure Virtual List viewport window calculator in ES2024 JavaScript for variable-height rows using prefix sums + binary search (`O(log N)` scroll lookup) with configurable `overscan` buffer.",
        r"""1. Why Variable-Height Virtualization Needs Prefix Sums + Binary Search:
- Scanning 100,000 item heights linearly on every scroll frame (`O(N)`) drops frames!
- Precompute `offsets[i]` (cumulative top pixel offset of item `i`, length `N + 1` so `totalHeight = offsets[N]`).
- Binary-search `offsets` in `O(log N)` for the first item whose bottom exceeds `scrollTop` and the last item whose top is `< scrollTop + viewportHeight`, then expand by `overscan` clamped to `[0, N - 1]`!""",
        r'''export class VirtualListMetrics {
  #offsets;
  #count;

  constructor(heights) {
    this.#count = heights.length;
    this.#offsets = new Float64Array(this.#count + 1);
    for (let i = 0; i < this.#count; i++) {
      this.#offsets[i + 1] = this.#offsets[i] + Math.max(0, heights[i]);
    }
  }

  get totalHeight() {
    return this.#offsets[this.#count];
  }

  #findIndexAtOffset(px) {
    let lo = 0;
    let hi = this.#count - 1;
    while (lo <= hi) {
      const mid = (lo + hi) >>> 1;
      if (this.#offsets[mid + 1] <= px) lo = mid + 1;
      else hi = mid - 1;
    }
    return Math.min(lo, this.#count - 1);
  }

  getVisibleRange(scrollTop, viewportHeight, overscan = 3) {
    if (this.#count === 0 || viewportHeight <= 0) {
      return { startIndex: 0, endIndex: -1, offsetTop: 0, totalHeight: 0 };
    }
    const clampedTop = Math.max(0, Math.min(scrollTop, this.totalHeight));
    const first = this.#findIndexAtOffset(clampedTop);
    const last = this.#findIndexAtOffset(clampedTop + viewportHeight);
    const startIndex = Math.max(0, first - overscan);
    const endIndex = Math.min(this.#count - 1, last + overscan);
    return {
      startIndex,
      endIndex,
      offsetTop: this.#offsets[startIndex],
      totalHeight: this.totalHeight,
    };
  }
}
''',
        "Computes variable-height scroll windows in `O(log N)` time using a compact `Float64Array` prefix-offset table.",
    ),
    (
        "js-alg-007",
        "Node.js",
        "algorithms",
        ["Node.js", "router", "radix-trie", "URL-params"],
        False,
        "Build a fast zero-regex HTTP Path Router in Node.js ESM using a segment trie supporting static routes (`/users/me`), named parameters (`/users/:id`), and trailing wildcards (`/files/*path`), with strict static > param > wildcard precedence.",
        r"""1. Routing Precedence & Security:
- Always match static segments BEFORE `:param`, and `:param` BEFORE `*wildcard` so `/users/me` never accidentally hits `/users/:id`!
- Decode URL parameters cleanly via `decodeURIComponent` inside `try/catch` (returning `null` on malformed `%E0%A4%A` encodings instead of throwing uncaught `URIError`!).
- Normalize leading/trailing slashes consistently.""",
        r'''export class PathRouter {
  #roots = new Map(); // method -> trie node

  #makeNode() {
    return { static: new Map(), param: null, wildcard: null, handler: null };
  }

  #split(path) {
    const clean = path.split('?')[0].replace(/^\/+|\/+$/g, '');
    return clean === '' ? [] : clean.split('/');
  }

  add(method, pattern, handler) {
    const m = method.toUpperCase();
    let node = this.#roots.get(m);
    if (!node) {
      node = this.#makeNode();
      this.#roots.set(m, node);
    }

    for (const seg of this.#split(pattern)) {
      if (seg.startsWith('*')) {
        node.wildcard = { name: seg.slice(1) || 'wildcard', handler };
        return;
      }
      if (seg.startsWith(':')) {
        if (!node.param) node.param = { name: seg.slice(1), node: this.#makeNode() };
        node = node.param.node;
      } else {
        let next = node.static.get(seg);
        if (!next) {
          next = this.#makeNode();
          node.static.set(seg, next);
        }
        node = next;
      }
    }
    node.handler = handler;
  }

  match(method, path) {
    const root = this.#roots.get(method.toUpperCase());
    if (!root) return null;
    const segments = this.#split(path);
    const params = Object.create(null);

    function search(node, idx) {
      if (idx === segments.length) {
        return node.handler ? { handler: node.handler, params } : null;
      }
      const seg = segments[idx];

      // 1. Static route takes highest precedence
      const staticNext = node.static.get(seg);
      if (staticNext) {
        const hit = search(staticNext, idx + 1);
        if (hit) return hit;
      }

      // 2. Named parameter
      if (node.param) {
        let decoded;
        try {
          decoded = decodeURIComponent(seg);
        } catch {
          return null;
        }
        params[node.param.name] = decoded;
        const hit = search(node.param.node, idx + 1);
        if (hit) return hit;
        delete params[node.param.name];
      }

      // 3. Catch-all wildcard
      if (node.wildcard) {
        try {
          params[node.wildcard.name] = segments.slice(idx).map(decodeURIComponent).join('/');
        } catch {
          return null;
        }
        return { handler: node.wildcard.handler, params };
      }
      return null;
    }

    return search(root, 0);
  }
}
''',
        "Enforces deterministic static → `:param` → `*wildcard` precedence, uses prototype-free `params`, and safely handles malformed percent-encoding without throwing `URIError`.",
    ),
    (
        "js-alg-008",
        "JavaScript",
        "security_audit",
        ["JavaScript", "XSS", "tagged-template", "HTML-escaping"],
        False,
        "Build a safe HTML tagged template literal `html` in ES2024 JavaScript that automatically escapes all interpolated values against XSS while supporting explicit `rawHtml()` opt-in and array flattening.",
        r"""1. Context-Safe Auto-Escaping Design:
- Every untrusted interpolated string MUST escape `&`, `<`, `>`, `"`, and `'`!
- Arrays (`items.map(i => html`<li>${i}</li>`)`) should join cleanly without stray commas while preserving rawness ONLY for values constructed via `html` or explicit `rawHtml` (tagged via an unforgeable `Symbol` so attackers injecting JSON `{ __raw: ... }` can NEVER bypass escaping!!).""",
        r'''const SAFE_HTML = Symbol('SAFE_HTML');

const ESCAPE_MAP = {
  '&': '&amp;',
  '<': '&lt;',
  '>': '&gt;',
  '"': '&quot;',
  "'": '&#39;',
};

export function escapeHtml(input) {
  return String(input).replace(/[&<>"']/g, (ch) => ESCAPE_MAP[ch]);
}

export function rawHtml(trustedMarkup) {
  return Object.freeze({ [SAFE_HTML]: true, value: String(trustedMarkup) });
}

function renderValue(val) {
  if (val === null || val === undefined || val === false) return '';
  if (Array.isArray(val)) return val.map(renderValue).join('');
  if (typeof val === 'object' && val[SAFE_HTML] === true) return val.value;
  return escapeHtml(val);
}

export function html(strings, ...values) {
  let out = '';
  for (let i = 0; i < strings.length; i++) {
    out += strings[i];
    if (i < values.length) out += renderValue(values[i]);
  }
  return rawHtml(out);
}
''',
        "Marks trusted markup with an unforgeable `Symbol` (blocking JSON spoofing), flattens arrays cleanly, and escapes all untrusted interpolations automatically.",
    ),
    (
        "js-alg-009",
        "Node.js",
        "security_audit",
        ["Node.js", "JWT", "HS256", "HMAC", "timingSafeEqual"],
        False,
        "Implement a strict, zero-dependency HS256 JWT signer and verifier in Node.js ESM using `node:crypto` (`timingSafeEqual`), rejecting `alg: 'none'` attacks, mismatched algorithms, expired tokens (`exp`), and not-before (`nbf`) violations.",
        r"""1. Classic JWT CVEs Prevented:
- **`alg: "none"` / algorithm confusion**: NEVER trust the `alg` field to pick the verification algorithm; explicitly assert `header.alg === 'HS256'`!
- **Timing side-channel**: Compare decoded signature buffers via `crypto.timingSafeEqual` (checking equal `byteLength` first so `timingSafeEqual` never throws `RangeError`!).
- **Verify MAC BEFORE trusting payload JSON** (`exp`, `nbf`).
- Require secret key >= 32 bytes!""",
        r'''import crypto from 'node:crypto';

function b64uEncode(buf) {
  return Buffer.from(buf).toString('base64url');
}

function b64uDecodeJson(str) {
  return JSON.parse(Buffer.from(str, 'base64url').toString('utf8'));
}

export function signJwtHs256(payload, secret, { expiresInSec = 3600, nowSec = Math.floor(Date.now() / 1000) } = {}) {
  const key = Buffer.isBuffer(secret) ? secret : Buffer.from(secret, 'utf8');
  if (key.byteLength < 32) throw new RangeError('HS256 secret must be at least 32 bytes');

  const headerPart = b64uEncode(JSON.stringify({ alg: 'HS256', typ: 'JWT' }));
  const payloadPart = b64uEncode(JSON.stringify({ ...payload, iat: nowSec, exp: nowSec + expiresInSec }));
  const signingInput = `${headerPart}.${payloadPart}`;
  const sig = crypto.createHmac('sha256', key).update(signingInput).digest('base64url');
  return `${signingInput}.${sig}`;
}

export function verifyJwtHs256(token, secret, { nowSec = Math.floor(Date.now() / 1000), clockToleranceSec = 5 } = {}) {
  if (typeof token !== 'string') throw new Error('Token must be a string');
  const parts = token.split('.');
  if (parts.length !== 3) throw new Error('Malformed JWT');

  const key = Buffer.isBuffer(secret) ? secret : Buffer.from(secret, 'utf8');
  const [headerPart, payloadPart, sigPart] = parts;

  // 1. Constant-time MAC verification before trusting payload claims
  const expectedSig = crypto.createHmac('sha256', key).update(`${headerPart}.${payloadPart}`).digest();
  const actualSig = Buffer.from(sigPart, 'base64url');
  if (expectedSig.byteLength !== actualSig.byteLength || !crypto.timingSafeEqual(expectedSig, actualSig)) {
    throw new Error('Invalid JWT signature');
  }

  const header = b64uDecodeJson(headerPart);
  if (header?.alg !== 'HS256') throw new Error('Unsupported JWT algorithm');

  const payload = b64uDecodeJson(payloadPart);
  if (typeof payload?.exp === 'number' && nowSec >= payload.exp + clockToleranceSec) {
    throw new Error('JWT expired');
  }
  if (typeof payload?.nbf === 'number' && nowSec + clockToleranceSec < payload.nbf) {
    throw new Error('JWT not yet valid');
  }
  return payload;
}
''',
        "Enforces constant-time MAC verification before parsing claims, pins `HS256` against algorithm-confusion attacks, and enforces `exp`/`nbf` bounds.",
    ),
    (
        "js-alg-010",
        "Node.js",
        "security_audit",
        ["Node.js", "cookies", "HTTP", "Set-Cookie", "SameSite"],
        False,
        "Write a secure HTTP `Cookie` header parser and `Set-Cookie` serializer in Node.js ESM that blocks CRLF header injection, validates cookie names/values per RFC 6265, and defaults to `HttpOnly; Secure; SameSite=Lax; Path=/`.",
        r"""1. Cookie Security Traps:
- Unsanitized `\r`, `\n`, `;` in cookie name or value enables HTTP response splitting and cookie attribute injection!
- Use `Object.create(null)` when parsing `Cookie:` headers so `__proto__` or `constructor` cookie names never pollute the returned map!
- Split each `key=val` on the FIRST `=` only (cookie values like Base64 contain `=` characters!).""",
        r'''const VALID_NAME_RE = /^[!#$%&'*+\-.^_`|~0-9A-Za-z]+$/;
const VALID_VALUE_RE = /^[\x21\x23-\x2B\x2D-\x3A\x3C-\x5B\x5D-\x7E]*$/;

export function parseCookieHeader(header = '') {
  const out = Object.create(null);
  if (typeof header !== 'string' || header.length === 0) return out;

  for (const pair of header.split(';')) {
    const eq = pair.indexOf('=');
    if (eq <= 0) continue;
    const name = pair.slice(0, eq).trim();
    const rawVal = pair.slice(eq + 1).trim();
    if (!VALID_NAME_RE.test(name) || Object.hasOwn(out, name)) continue;
    try {
      out[name] = decodeURIComponent(rawVal);
    } catch {
      out[name] = rawVal;
    }
  }
  return out;
}

export function serializeSetCookie(
  name,
  value,
  {
    maxAge,
    path = '/',
    httpOnly = true,
    secure = true,
    sameSite = 'Lax',
  } = {}
) {
  if (!VALID_NAME_RE.test(name)) throw new Error('Invalid cookie name');
  const encoded = encodeURIComponent(String(value));
  if (!VALID_VALUE_RE.test(encoded)) throw new Error('Invalid cookie value');
  if (/[\r\n;]/.test(path)) throw new Error('Invalid cookie path');

  const parts = [`${name}=${encoded}`, `Path=${path}`];
  if (Number.isInteger(maxAge)) parts.push(`Max-Age=${maxAge}`);
  if (httpOnly) parts.push('HttpOnly');
  if (secure) parts.push('Secure');
  if (['Strict', 'Lax', 'None'].includes(sameSite)) {
    parts.push(`SameSite=${sameSite}`);
  } else {
    throw new Error('Invalid SameSite attribute');
  }
  return parts.join('; ');
}
''',
        "Blocks CRLF/semicolon injection, handles Base64 `=` inside cookie values, avoids `__proto__` pollution, and applies secure defaults (`HttpOnly; Secure; SameSite=Lax`).",
    ),
    (
        "js-alg-011",
        "JavaScript",
        "algorithms",
        ["JavaScript", "PubSub", "wildcards", "event-bus"],
        False,
        "Implement a Topic Pub/Sub broker in ES2024 JavaScript supporting MQTT-style wildcards (`+` matches one dot-separated segment, `#` matches zero or more trailing segments), returning an `unsubscribe()` handle.",
        r"""1. Wildcard Matching Rules:
- Exact: `orders.us.created`
- Single-segment wildcard `+`: `orders.+.created` matches `orders.us.created` and `orders.eu.created`, NOT `orders.us.west.created`.
- Multi-segment trailing wildcard `#`: `orders.#` matches `orders`, `orders.us`, and `orders.us.created`.
- Isolate listener errors or snapshot listeners before firing so unsubscribing inside a callback never skips sibling handlers!""",
        r'''export class TopicBroker {
  #subs = new Set();

  static matches(pattern, topic) {
    const p = pattern.split('.');
    const t = topic.split('.');
    let i = 0;
    while (i < p.length) {
      if (p[i] === '#') return i === p.length - 1;
      if (i >= t.length) return false;
      if (p[i] !== '+' && p[i] !== t[i]) return false;
      i++;
    }
    return i === t.length;
  }

  subscribe(pattern, handler) {
    const entry = { pattern, handler };
    this.#subs.add(entry);
    return () => {
      this.#subs.delete(entry);
    };
  }

  publish(topic, payload) {
    let delivered = 0;
    for (const entry of [...this.#subs]) {
      if (TopicBroker.matches(entry.pattern, topic)) {
        entry.handler(payload, topic);
        delivered++;
      }
    }
    return delivered;
  }
}
''',
        "Supports `+` single-segment and `#` multi-segment topic wildcards and snapshots subscriptions during publish for safe in-callback unsubscription.",
    ),
    (
        "js-alg-012",
        "JavaScript",
        "algorithms",
        ["JavaScript", "MinHeap", "priority-queue", "A-star"],
        False,
        "Implement a generic binary Min-Heap in ES2024 JavaScript with custom comparator support, O(N) heapify initialization, O(log N) `push`/`pop`, and O(1) `peek`.",
        r"""1. Binary Heap Engineering:
- Bottom-up Floyd heapify (`for (i = (n >> 1) - 1; i >= 0; i--) siftDown(i)`) builds a heap from an array in exact `O(N)` time!
- Custom comparator `compare(a, b) < 0` lets callers use it cleanly for min-heap, max-heap, or A* `{ f, node }` structs!
- Return `undefined` on `pop()`/`peek()` of an empty heap without corrupting array length.""",
        r'''export class BinaryHeap {
  #data;
  #compare;

  constructor(compare = (a, b) => a - b, initialItems = []) {
    this.#compare = compare;
    this.#data = [...initialItems];
    for (let i = (this.#data.length >> 1) - 1; i >= 0; i--) {
      this.#siftDown(i);
    }
  }

  get size() { return this.#data.length; }
  peek() { return this.#data[0]; }

  push(item) {
    this.#data.push(item);
    this.#siftUp(this.#data.length - 1);
  }

  pop() {
    if (this.#data.length === 0) return undefined;
    const top = this.#data[0];
    const last = this.#data.pop();
    if (this.#data.length > 0) {
      this.#data[0] = last;
      this.#siftDown(0);
    }
    return top;
  }

  #siftUp(i) {
    while (i > 0) {
      const parent = (i - 1) >> 1;
      if (this.#compare(this.#data[i], this.#data[parent]) >= 0) break;
      [this.#data[i], this.#data[parent]] = [this.#data[parent], this.#data[i]];
      i = parent;
    }
  }

  #siftDown(i) {
    const n = this.#data.length;
    while (true) {
      let best = i;
      const left = (i << 1) + 1;
      const right = left + 1;
      if (left < n && this.#compare(this.#data[left], this.#data[best]) < 0) best = left;
      if (right < n && this.#compare(this.#data[right], this.#data[best]) < 0) best = right;
      if (best === i) break;
      [this.#data[i], this.#data[best]] = [this.#data[best], this.#data[i]];
      i = best;
    }
  }
}
''',
        "Builds in `O(N)` via bottom-up heapify and accepts any custom comparator for priority queues, Dijkstra, or A* pathfinding.",
    ),
    (
        "js-alg-013",
        "JavaScript",
        "algorithms",
        ["JavaScript", "A-star", "game-dev", "8-directional", "pathfinding"],
        False,
        "Implement an 8-directional A* grid pathfinder in ES2024 JavaScript with octile heuristic AND corner-cutting prevention (blocking diagonal moves that squeeze between two orthogonal walls).",
        r"""1. Classic Game-Dev A* Bug (Corner Cutting!):
- On 8-directional tile grids, moving diagonally from `(r, c)` to `(r+1, c+1)` when `(r+1, c)` OR `(r, c+1)` is a wall lets enemies clip through wall corners!
- Fix: allow diagonal `(dr, dc)` ONLY when BOTH `(r + dr, c)` AND `(r, c + dc)` are passable!
- Use exact octile heuristic: `D * (dx + dy) + (D2 - 2 * D) * Math.min(dx, dy)` where `D = 1, D2 = Math.SQRT2` — admissible & consistent!""",
        r'''const DIRS = [
  [-1, 0, 1], [1, 0, 1], [0, -1, 1], [0, 1, 1],
  [-1, -1, Math.SQRT2], [-1, 1, Math.SQRT2], [1, -1, Math.SQRT2], [1, 1, Math.SQRT2],
];

export function astarOctile(grid, start, goal) {
  const rows = grid.length;
  const cols = rows > 0 ? grid[0].length : 0;
  const inBounds = (r, c) => r >= 0 && r < rows && c >= 0 && c < cols;
  const passable = (r, c) => inBounds(r, c) && grid[r][c] === 0;

  if (!passable(start[0], start[1]) || !passable(goal[0], goal[1])) return null;
  const key = (r, c) => r * cols + c;
  const startK = key(start[0], start[1]);
  const goalK = key(goal[0], goal[1]);
  if (startK === goalK) return [start];

  const h = (r, c) => {
    const dx = Math.abs(r - goal[0]);
    const dy = Math.abs(c - goal[1]);
    return (dx + dy) + (Math.SQRT2 - 2) * Math.min(dx, dy);
  };

  const gScore = new Float64Array(rows * cols).fill(Infinity);
  const parent = new Int32Array(rows * cols).fill(-1);
  gScore[startK] = 0;

  const open = [{ k: startK, r: start[0], c: start[1], g: 0, f: h(start[0], start[1]) }];

  while (open.length > 0) {
    let bestIdx = 0;
    for (let i = 1; i < open.length; i++) {
      if (open[i].f < open[bestIdx].f) bestIdx = i;
    }
    const cur = open.splice(bestIdx, 1)[0];
    if (cur.g > gScore[cur.k]) continue;
    if (cur.k === goalK) {
      const path = [];
      for (let k = goalK; k !== -1; k = parent[k]) {
        path.push([Math.floor(k / cols), k % cols]);
      }
      return path.reverse();
    }

    for (const [dr, dc, cost] of DIRS) {
      const nr = cur.r + dr;
      const nc = cur.c + dc;
      if (!passable(nr, nc)) continue;
      // Prevent diagonal corner-cutting between orthogonal walls
      if (dr !== 0 && dc !== 0 && (!passable(cur.r + dr, cur.c) || !passable(cur.r, cur.c + dc))) {
        continue;
      }
      const nk = key(nr, nc);
      const ng = cur.g + cost;
      if (ng < gScore[nk]) {
        gScore[nk] = ng;
        parent[nk] = cur.k;
        open.push({ k: nk, r: nr, c: nc, g: ng, f: ng + h(nr, nc) });
      }
    }
  }
  return null;
}
''',
        "Uses flat `Float64Array`/`Int32Array` maps, an admissible octile heuristic, and strict orthogonal clearance checks to prevent diagonal corner-cutting.",
    ),
    (
        "js-alg-014",
        "JavaScript",
        "algorithms",
        ["JavaScript", "token-bucket", "rate-limiter", "game-networking"],
        False,
        "Implement a monotonic Token Bucket rate limiter in ES2024 JavaScript supporting burst capacity, continuous refill rate (`tokensPerSec`), injectable clock, and `tryConsume(cost)` returning `{ allowed, remaining, retryAfterMs }`.",
        r"""1. Token Bucket Math:
- Track `tokens` as a float capped at `capacity` and `lastRefillMs`.
- On each call: `elapsedSec = Math.max(0, (nowMs - lastRefillMs) / 1000)` -> `tokens = Math.min(capacity, tokens + elapsedSec * refillPerSec)`.
- If `cost > capacity`: permanently impossible -> return `{ allowed: false, retryAfterMs: Infinity }` instead of stalling!
- If `tokens >= cost`: deduct `cost` and allow; else compute exact `retryAfterMs = Math.ceil(((cost - tokens) / refillPerSec) * 1000)`.""",
        r'''export class TokenBucket {
  #capacity;
  #refillPerSec;
  #tokens;
  #lastRefillMs;
  #now;

  constructor({ capacity, refillPerSec, now = () => Date.now() }) {
    if (capacity <= 0 || refillPerSec <= 0) {
      throw new RangeError('capacity and refillPerSec must be positive');
    }
    this.#capacity = capacity;
    this.#refillPerSec = refillPerSec;
    this.#tokens = capacity;
    this.#now = now;
    this.#lastRefillMs = now();
  }

  #refill() {
    const current = this.#now();
    const elapsedSec = Math.max(0, (current - this.#lastRefillMs) / 1000);
    this.#tokens = Math.min(this.#capacity, this.#tokens + elapsedSec * this.#refillPerSec);
    this.#lastRefillMs = current;
  }

  tryConsume(cost = 1) {
    if (cost <= 0) throw new RangeError('cost must be positive');
    this.#refill();
    if (cost > this.#capacity) {
      return { allowed: false, remaining: this.#tokens, retryAfterMs: Infinity };
    }
    if (this.#tokens >= cost) {
      this.#tokens -= cost;
      return { allowed: true, remaining: this.#tokens, retryAfterMs: 0 };
    }
    const deficit = cost - this.#tokens;
    return {
      allowed: false,
      remaining: this.#tokens,
      retryAfterMs: Math.ceil((deficit / this.#refillPerSec) * 1000),
    };
  }
}
''',
        "Continuously refills tokens lazily without background `setInterval` timers and returns exact `retryAfterMs` wait durations.",
    ),
    (
        "js-alg-015",
        "Node.js",
        "algorithms",
        ["Node.js", "EventEmitter", "AbortSignal", "async-timeout"],
        False,
        "Write an `waitForEvent(emitter, eventName, { timeoutMs, signal, filter })` helper in Node.js ESM that resolves when a matching event fires, cleans up BOTH its listener and timer on resolution/timeout/abort (zero listener leaks!), and handles pre-aborted signals.",
        r"""1. Event Listener Leak Traps:
- Always check `signal?.aborted` BEFORE attaching any listener!
- Remove `emitter.off(eventName, onEvent)`, `clearTimeout(timer)`, and `signal?.removeEventListener('abort', onAbort)` inside ONE shared `cleanup()` helper invoked on EVERY exit path!
- Support an optional `filter(payload)` predicate so callers can await a specific message ID cleanly.""",
        r'''export function waitForEvent(emitter, eventName, { timeoutMs = 5000, signal, filter } = {}) {
  return new Promise((resolve, reject) => {
    if (signal?.aborted) {
      reject(signal.reason ?? new Error('Aborted'));
      return;
    }

    let timer = null;

    const cleanup = () => {
      emitter.off(eventName, onEvent);
      if (timer !== null) clearTimeout(timer);
      signal?.removeEventListener('abort', onAbort);
    };

    const onEvent = (...args) => {
      if (filter && !filter(...args)) return;
      cleanup();
      resolve(args.length <= 1 ? args[0] : args);
    };

    const onAbort = () => {
      cleanup();
      reject(signal.reason ?? new Error('Aborted'));
    };

    emitter.on(eventName, onEvent);
    signal?.addEventListener('abort', onAbort, { once: true });

    if (timeoutMs > 0 && Number.isFinite(timeoutMs)) {
      timer = setTimeout(() => {
        cleanup();
        reject(new Error(`Timed out waiting for event "${eventName}" after ${timeoutMs}ms`));
      }, timeoutMs);
      timer.unref?.();
    }
  });
}
''',
        "Guarantees zero leaked listeners or dangling timers across resolve, timeout, and `AbortSignal` cancellation paths.",
    ),
    (
        "js-alg-016",
        "JavaScript",
        "algorithms",
        ["JavaScript", "schema-validator", "forms", "API-validation"],
        False,
        "Build a lightweight, composable Schema Validator in ES2024 JavaScript (`v.string()`, `v.number()`, `v.object({...})`, `v.array(...)`) returning `{ ok: true, value }` or `{ ok: false, errors: [{ path, message }] }` without throwing on user input.",
        r"""1. Validation Design Invariants:
- Collect ALL field errors in an object/array pass rather than stopping at the first field (critical for form UX!).
- Reject `NaN` and `Infinity` inside `v.number()` (`typeof x === 'number' && Number.isFinite(x)`).
- Return a fresh prototype-clean object with ONLY declared schema keys (mass-assignment / unexpected-field stripping!).""",
        r'''export const v = {
  string({ min = 0, max = Infinity, trim = false } = {}) {
    return (input, path = '$') => {
      if (typeof input !== 'string') return { ok: false, errors: [{ path, message: 'Expected string' }] };
      const val = trim ? input.trim() : input;
      if (val.length < min) return { ok: false, errors: [{ path, message: `Min length ${min}` }] };
      if (val.length > max) return { ok: false, errors: [{ path, message: `Max length ${max}` }] };
      return { ok: true, value: val };
    };
  },

  number({ min = -Infinity, max = Infinity, integer = false } = {}) {
    return (input, path = '$') => {
      if (typeof input !== 'number' || !Number.isFinite(input)) {
        return { ok: false, errors: [{ path, message: 'Expected finite number' }] };
      }
      if (integer && !Number.isInteger(input)) {
        return { ok: false, errors: [{ path, message: 'Expected integer' }] };
      }
      if (input < min || input > max) {
        return { ok: false, errors: [{ path, message: `Must be within [${min}, ${max}]` }] };
      }
      return { ok: true, value: input };
    };
  },

  array(itemSchema, { maxItems = 1000 } = {}) {
    return (input, path = '$') => {
      if (!Array.isArray(input)) return { ok: false, errors: [{ path, message: 'Expected array' }] };
      if (input.length > maxItems) return { ok: false, errors: [{ path, message: `Max ${maxItems} items` }] };
      const out = [];
      const errors = [];
      for (let i = 0; i < input.length; i++) {
        const res = itemSchema(input[i], `${path}[${i}]`);
        if (res.ok) out.push(res.value);
        else errors.push(...res.errors);
      }
      return errors.length ? { ok: false, errors } : { ok: true, value: out };
    };
  },

  object(shape) {
    return (input, path = '$') => {
      if (input === null || typeof input !== 'object' || Array.isArray(input)) {
        return { ok: false, errors: [{ path, message: 'Expected object' }] };
      }
      const out = {};
      const errors = [];
      for (const [key, fieldSchema] of Object.entries(shape)) {
        const res = fieldSchema(input[key], `${path}.${key}`);
        if (res.ok) out[key] = res.value;
        else errors.push(...res.errors);
      }
      return errors.length ? { ok: false, errors } : { ok: true, value: out };
    };
  },
};
''',
        "Strips undeclared properties (preventing mass assignment), rejects `NaN`/`Infinity`, and aggregates all nested field errors with exact JSON paths.",
    ),
    (
        "js-alg-017",
        "JavaScript",
        "algorithms",
        ["JavaScript", "binary-search", "lower-bound", "upper-bound"],
        False,
        "Implement `lowerBound`, `upperBound`, and `countRange(sortedArr, minVal, maxVal)` in ES2024 JavaScript using overflow-safe midpoint math (`(lo + hi) >>> 1`) in `O(log N)` time.",
        r"""1. Binary Search Invariants:
- `lowerBound(arr, target)`: first index `i` where `arr[i] >= target` (or `arr.length`).
- `upperBound(arr, target)`: first index `i` where `arr[i] > target` (or `arr.length`).
- Half-open `[lo, hi)` invariant (`hi = arr.length`, loop `while (lo < hi)`) completely avoids off-by-one infinite loops!
- `countRange(arr, minVal, maxVal)` = `Math.max(0, upperBound(arr, maxVal) - lowerBound(arr, minVal))` in exact `O(log N)`!""",
        r'''export function lowerBound(arr, target) {
  let lo = 0;
  let hi = arr.length;
  while (lo < hi) {
    const mid = (lo + hi) >>> 1;
    if (arr[mid] < target) lo = mid + 1;
    else hi = mid;
  }
  return lo;
}

export function upperBound(arr, target) {
  let lo = 0;
  let hi = arr.length;
  while (lo < hi) {
    const mid = (lo + hi) >>> 1;
    if (arr[mid] <= target) lo = mid + 1;
    else hi = mid;
  }
  return lo;
}

export function countRange(sortedArr, minVal, maxVal) {
  if (minVal > maxVal) return 0;
  return upperBound(sortedArr, maxVal) - lowerBound(sortedArr, minVal);
}
''',
        "Uses half-open `[lo, hi)` bounds with unsigned right-shift midpoints for clean, off-by-one-free `O(log N)` range queries.",
    ),
    (
        "js-alg-018",
        "JavaScript",
        "algorithms",
        ["JavaScript", "LRU-cache", "TTL", "Map"],
        False,
        "Implement an O(1) LRU + TTL Cache in ES2024 JavaScript leveraging `Map`'s insertion-order guarantee, supporting `get`, `set(k, v, ttlMs)`, and lazy expiration without memory leaks.",
        r"""1. JavaScript `Map` LRU Idiom:
- `Map` iterates in insertion order: delete + re-set promotes a key to Most Recently Used in `O(1)`; `map.keys().next().value` gives the Least Recently Used key in `O(1)`!
- Store `{ value, expiresAt }` using an injectable clock (`now = () => Date.now()`). If expired on `get()`, delete immediately and return `undefined`!""",
        r'''export class LruTtlCache {
  #cap;
  #defaultTtlMs;
  #now;
  #map = new Map();

  constructor({ capacity = 256, defaultTtlMs = 60_000, now = () => Date.now() } = {}) {
    if (capacity < 1) throw new RangeError('capacity must be >= 1');
    this.#cap = capacity;
    this.#defaultTtlMs = defaultTtlMs;
    this.#now = now;
  }

  get size() { return this.#map.size; }

  get(key) {
    const entry = this.#map.get(key);
    if (!entry) return undefined;
    if (entry.expiresAt <= this.#now()) {
      this.#map.delete(key);
      return undefined;
    }
    this.#map.delete(key);
    this.#map.set(key, entry);
    return entry.value;
  }

  set(key, value, ttlMs = this.#defaultTtlMs) {
    if (this.#map.has(key)) this.#map.delete(key);
    else if (this.#map.size >= this.#cap) {
      const oldestKey = this.#map.keys().next().value;
      this.#map.delete(oldestKey);
    }
    this.#map.set(key, { value, expiresAt: this.#now() + ttlMs });
  }
}
''',
        "Combines `Map` O(1) insertion-order promotion with per-entry TTL expiration and deterministic clock injection.",
    ),
    (
        "js-alg-019",
        "Node.js",
        "algorithms",
        ["Node.js", "async-queue", "concurrency", "backpressure"],
        False,
        "Implement a bounded `AsyncQueue` (producer-consumer channel) in Node.js ESM where `push(item)` suspends producers when the buffer is full (`maxSize`), `pop()` suspends consumers when empty, and `close()` cleanly drains remaining items before signaling EOF.",
        r"""1. Channel / Backpressure Invariants:
- Direct handoff fast path: if a consumer is already waiting in `#takers` when `push(item)` runs, resolve that consumer directly without buffering!
- If buffer is full (`#buffer.length >= #maxSize`), park the producer in `#putters` until a consumer pops!
- On `close()`: reject any blocked producers (`Error('Queue closed')`), resolve all waiting consumers with `{ done: true, value: undefined }`, and allow subsequent `pop()` calls to drain buffered items before returning `{ done: true }`!""",
        r'''export class AsyncQueue {
  #maxSize;
  #buffer = [];
  #takers = [];
  #putters = [];
  #closed = false;

  constructor(maxSize = 16) {
    if (maxSize < 1) throw new RangeError('maxSize must be >= 1');
    this.#maxSize = maxSize;
  }

  async push(item) {
    if (this.#closed) throw new Error('Cannot push to closed AsyncQueue');
    if (this.#takers.length > 0) {
      const resolveTake = this.#takers.shift();
      resolveTake({ done: false, value: item });
      return;
    }
    if (this.#buffer.length < this.#maxSize) {
      this.#buffer.push(item);
      return;
    }
    await new Promise((resolve, reject) => {
      this.#putters.push({ item, resolve, reject });
    });
  }

  async pop() {
    if (this.#buffer.length > 0) {
      const value = this.#buffer.shift();
      if (this.#putters.length > 0) {
        const nextPut = this.#putters.shift();
        this.#buffer.push(nextPut.item);
        nextPut.resolve();
      }
      return { done: false, value };
    }
    if (this.#closed) return { done: true, value: undefined };
    return new Promise((resolve) => {
      this.#takers.push(resolve);
    });
  }

  close() {
    if (this.#closed) return;
    this.#closed = true;
    while (this.#putters.length > 0) {
      this.#putters.shift().reject(new Error('AsyncQueue closed'));
    }
    while (this.#takers.length > 0) {
      this.#takers.shift()({ done: true, value: undefined });
    }
  }

  async *[Symbol.asyncIterator]() {
    while (true) {
      const { done, value } = await this.pop();
      if (done) return;
      yield value;
    }
  }
}
''',
        "Implements Go/C#-style bounded backpressure channels in Node.js with `for await...of` async iteration and graceful draining on `close()`.",
    ),
    (
        "js-alg-020",
        "JavaScript",
        "algorithms",
        ["JavaScript", "Trie", "autocomplete", "prefix"],
        False,
        "Implement a Prefix Autocomplete Trie in ES2024 JavaScript with case-insensitive matching, ranking by frequency score, and safe Unicode codepoint iteration (`for...of`).",
        r"""1. Unicode & Ranking Details:
- Iterating strings with `for (const ch of str)` splits by Unicode codepoints (handling emojis/surrogate pairs cleanly instead of corrupting UTF-16 halves!).
- Store original display casing on terminal nodes while indexing lowercase keys for case-insensitive lookup!
2. Complexity & Edge Cases:
- Empty `prefix` returns the top `limit` highest-scoring terms; missing prefix returns `[]` cleanly.
- Iterative DFS stack avoids recursion limits even on long dictionary words.""",
        r'''export class AutocompleteTrie {
  #root = { children: new Map(), entry: null };

  insert(word, score = 1) {
    let node = this.#root;
    for (const ch of word.toLowerCase()) {
      let next = node.children.get(ch);
      if (!next) {
        next = { children: new Map(), entry: null };
        node.children.set(ch, next);
      }
      node = next;
    }
    node.entry = { word, score };
  }

  suggest(prefix, limit = 5) {
    let node = this.#root;
    for (const ch of prefix.toLowerCase()) {
      node = node.children.get(ch);
      if (!node) return [];
    }
    const found = [];
    const stack = [node];
    while (stack.length > 0) {
      const cur = stack.pop();
      if (cur.entry) found.push(cur.entry);
      for (const child of cur.children.values()) stack.push(child);
    }
    found.sort((a, b) => (b.score - a.score) || a.word.localeCompare(b.word));
    return found.slice(0, Math.max(0, limit)).map((e) => e.word);
  }
}
''',
        "Iterates full Unicode codepoints via `for...of`, preserves display casing on terminal nodes, and ranks suggestions deterministically.",
    ),
    (
        "js-alg-021",
        "JavaScript",
        "algorithms",
        ["JavaScript", "UnionFind", "DSU", "graphs"],
        False,
        "Implement a typed-array Disjoint Set Union (`Int32Array`) in ES2024 JavaScript for high-throughput graph connectivity and procedural dungeon room linking.",
        r"""1. Performance in JS Engines:
- Using `Int32Array` for `parent` and `size` avoids boxed JS arrays and GC pressure — ideal for procedural map generation and Kruskal's MST!
- Iterative path halving prevents recursion stack issues.
2. Edge Cases & Invariants:
- Path halving flattens chains on every `find(x)` for `O(alpha(N))` amortized performance.
- Union by size keeps tree height bounded by `log2(N)`, and `#components` decrements only when merging distinct sets.""",
        r'''export class FastDisjointSet {
  #parent;
  #size;
  #components;

  constructor(n) {
    this.#parent = new Int32Array(n);
    this.#size = new Int32Array(n).fill(1);
    for (let i = 0; i < n; i++) this.#parent[i] = i;
    this.#components = n;
  }

  get components() { return this.#components; }

  find(x) {
    while (this.#parent[x] !== x) {
      this.#parent[x] = this.#parent[this.#parent[x]];
      x = this.#parent[x];
    }
    return x;
  }

  union(a, b) {
    let ra = this.find(a);
    let rb = this.find(b);
    if (ra === rb) return false;
    if (this.#size[ra] < this.#size[rb]) [ra, rb] = [rb, ra];
    this.#parent[rb] = ra;
    this.#size[ra] += this.#size[rb];
    this.#components--;
    return true;
  }
}
''',
        "Backed by contiguous `Int32Array` buffers with iterative path halving and union-by-size.",
    ),
    (
        "js-alg-022",
        "JavaScript",
        "algorithms",
        ["JavaScript", "PRNG", "Mulberry32", "seeded-random", "game-dev"],
        False,
        "Implement a deterministic seeded Mulberry32 PRNG utility in ES2024 JavaScript (since `Math.random()` cannot be seeded) providing `nextFloat()`, `nextInt(min, max)`, `shuffle(arr)` (Fisher-Yates), and `pickWeighted(items)` for reproducible games and procedural levels.",
        r"""1. Why Seeded PRNG Matters for Games & Tests:
- `Math.random()` is unseedable -> impossible to replay procedural dungeons or deterministic simulations!
- Mulberry32 produces uniform 32-bit floats in `[0, 1)` cleanly via unsigned `>>> 0` bit arithmetic (`state / 4294967296`).
- Fisher-Yates shuffle MUST pick `j = nextInt(0, i)` (downwards from `len - 1` to `1`) for exact uniform permutation!""",
        r'''export class SeededRng {
  #state;

  constructor(seed = 1) {
    this.#state = seed >>> 0;
  }

  nextFloat() {
    this.#state = (this.#state + 0x6d2b79f5) >>> 0;
    let t = Math.imul(this.#state ^ (this.#state >>> 15), 1 | this.#state);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  }

  nextInt(minInclusive, maxInclusive) {
    const span = maxInclusive - minInclusive + 1;
    return minInclusive + Math.floor(this.nextFloat() * span);
  }

  shuffle(array) {
    const copy = [...array];
    for (let i = copy.length - 1; i > 0; i--) {
      const j = this.nextInt(0, i);
      [copy[i], copy[j]] = [copy[j], copy[i]];
    }
    return copy;
  }

  pickWeighted(entries) {
    const total = entries.reduce((acc, e) => acc + Math.max(0, e.weight), 0);
    if (total <= 0) return undefined;
    let roll = this.nextFloat() * total;
    for (const entry of entries) {
      roll -= Math.max(0, entry.weight);
      if (roll < 0) return entry.item;
    }
    return entries.at(-1)?.item;
  }
}
''',
        "Provides reproducible game randomness via Mulberry32, unbiased Fisher-Yates shuffling, and weighted loot/spawn selection.",
    ),
    (
        "js-alg-023",
        "JavaScript",
        "algorithms",
        ["JavaScript", "topological-sort", "DAG", "build-graph"],
        False,
        "Implement a deterministic topological DAG resolver in ES2024 JavaScript that detects cycles and returns the exact cycle nodes when resolution fails.",
        r"""1. Graph Resolution Details:
- Input: `{ taskA: ['dep1', 'dep2'], dep1: [], dep2: [] }` (dependencies must come BEFORE dependents!).
- Reverse edges (`dep -> dependent`) to build `inDegree[task] = prereqs.size`.
- Verify `order.length === nodes.size`; otherwise throw an Error listing the unresolved cyclic nodes.
2. Edge Cases & Trace:
- Duplicate dependencies in an array are deduplicated via `Set` so `inDegree` is never over-counted.
- Sorting ready queues makes build/orchestrator execution 100% deterministic across JS runtimes.""",
        r'''export function resolveDependencyOrder(depMap) {
  const inDegree = new Map();
  const dependents = new Map();

  for (const [task, deps] of Object.entries(depMap)) {
    if (!inDegree.has(task)) inDegree.set(task, 0);
    if (!dependents.has(task)) dependents.set(task, new Set());
    for (const dep of deps) {
      if (!inDegree.has(dep)) inDegree.set(dep, 0);
      if (!dependents.has(dep)) dependents.set(dep, new Set());
      if (!dependents.get(dep).has(task)) {
        dependents.get(dep).add(task);
        inDegree.set(task, inDegree.get(task) + 1);
      }
    }
  }

  const ready = [...inDegree.entries()].filter(([, deg]) => deg === 0).map(([k]) => k).sort();
  const order = [];

  while (ready.length > 0) {
    const node = ready.shift();
    order.push(node);
    const newlyReady = [];
    for (const next of dependents.get(node)) {
      const rem = inDegree.get(next) - 1;
      inDegree.set(next, rem);
      if (rem === 0) newlyReady.push(next);
    }
    if (newlyReady.length > 0) {
      ready.push(...newlyReady);
      ready.sort();
    }
  }

  if (order.length !== inDegree.size) {
    const stuck = [...inDegree.entries()].filter(([, d]) => d > 0).map(([k]) => k).sort();
    throw new Error(`Dependency cycle detected: ${stuck.join(', ')}`);
  }
  return order;
}
''',
        "Guarantees deterministic lexicographical execution order and clearly identifies all nodes stuck in any dependency cycle.",
    ),
    (
        "js-alg-024",
        "Node.js",
        "algorithms",
        ["Node.js", "circuit-breaker", "resilience", "async"],
        False,
        "Implement an async Circuit Breaker (`CLOSED / OPEN / HALF_OPEN`) in Node.js ESM with single-probe half-open gating so recovering downstream APIs are never stampeded.",
        r"""1. Async Circuit Breaker Rules:
- Track `#state`, `#failures`, `#openedAt`, `#probeActive`.
- In `HALF_OPEN`, allow ONLY 1 concurrent probe (`#probeActive`); reject all others fast until the probe settles!
- Injectable `now` clock makes cooldown unit testing instant and deterministic.
2. Edge Cases & Trace:
- If the single `HALF_OPEN` probe throws, the breaker immediately re-opens and resets `#openedAt` to avoid hammering an unhealthy upstream; if it succeeds, failures reset to `0` and state returns to `CLOSED`.""",
        r'''export class CircuitBreaker {
  #state = 'CLOSED';
  #failures = 0;
  #openedAt = 0;
  #probeActive = false;
  #threshold;
  #cooldownMs;
  #now;

  constructor({ failureThreshold = 5, cooldownMs = 30_000, now = () => Date.now() } = {}) {
    this.#threshold = Math.max(1, failureThreshold);
    this.#cooldownMs = Math.max(100, cooldownMs);
    this.#now = now;
  }

  get state() {
    if (this.#state === 'OPEN' && this.#now() - this.#openedAt >= this.#cooldownMs) {
      return 'HALF_OPEN';
    }
    return this.#state;
  }

  async exec(fn) {
    if (this.#state === 'OPEN') {
      if (this.#now() - this.#openedAt < this.#cooldownMs) {
        throw new Error('CircuitBreaker OPEN');
      }
      this.#state = 'HALF_OPEN';
      this.#probeActive = false;
    }

    if (this.#state === 'HALF_OPEN') {
      if (this.#probeActive) throw new Error('CircuitBreaker HALF_OPEN probe busy');
      this.#probeActive = true;
    }

    try {
      const result = await fn();
      this.#failures = 0;
      this.#state = 'CLOSED';
      this.#probeActive = false;
      return result;
    } catch (err) {
      this.#probeActive = false;
      this.#failures += 1;
      if (this.#state === 'HALF_OPEN' || this.#failures >= this.#threshold) {
        this.#state = 'OPEN';
        this.#openedAt = this.#now();
      }
      throw err;
    }
  }
}
''',
        "Fails fast during outages and gates recovery traffic to a single half-open probe before closing.",
    ),
    (
        "js-alg-025",
        "JavaScript",
        "algorithms",
        ["JavaScript", "semver", "versioning", "comparator"],
        False,
        "Write a SemVer 2.0.0 comparator `compareSemVer(a, b)` in ES2024 JavaScript returning `-1`, `0`, or `1`, strictly following pre-release and `+build` metadata rules.",
        r"""1. SemVer Rules:
- Strip `+build` metadata completely before comparing.
- Compare `(major, minor, patch)` numerically.
- Release > any pre-release (`1.0.0 > 1.0.0-rc.1`).
- Pre-release tokens: numeric < non-numeric (`1 < alpha`), numeric compared as numbers (`2 < 10`), shorter tuple < longer tuple if prefix matches!
2. Edge Cases & Trace:
- Leading zeros (`01.0.0`) fail the strict anchored regex immediately.
- Verify ordering: `1.0.0-1 < 1.0.0-alpha < 1.0.0-alpha.1 < 1.0.0-alpha.beta < 1.0.0` and `1.0.0+a == 1.0.0+b`.""",
        r'''const SEMVER_RE = /^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:-([0-9A-Za-z.-]+))?(?:\+[0-9A-Za-z.-]+)?$/;

function parseSemVer(str) {
  const m = SEMVER_RE.exec(str.trim());
  if (!m) throw new Error(`Invalid SemVer: ${str}`);
  return {
    core: [Number(m[1]), Number(m[2]), Number(m[3])],
    pre: m[4] ? m[4].split('.').map((p) => (/^\d+$/.test(p) ? Number(p) : p)) : [],
  };
}

export function compareSemVer(aStr, bStr) {
  const a = parseSemVer(aStr);
  const b = parseSemVer(bStr);

  for (let i = 0; i < 3; i++) {
    if (a.core[i] !== b.core[i]) return a.core[i] < b.core[i] ? -1 : 1;
  }
  if (a.pre.length === 0 && b.pre.length === 0) return 0;
  if (a.pre.length === 0) return 1;
  if (b.pre.length === 0) return -1;

  const len = Math.max(a.pre.length, b.pre.length);
  for (let i = 0; i < len; i++) {
    if (i >= a.pre.length) return -1;
    if (i >= b.pre.length) return 1;
    const x = a.pre[i];
    const y = b.pre[i];
    if (x === y) continue;
    const xNum = typeof x === 'number';
    const yNum = typeof y === 'number';
    if (xNum && yNum) return x < y ? -1 : 1;
    if (xNum !== yNum) return xNum ? -1 : 1;
    return x < y ? -1 : 1;
  }
  return 0;
}
''',
        "Ignores `+build` metadata, ranks releases above pre-releases, and orders numeric pre-release tokens before alphanumeric ones per SemVer 2.0.0.",
    ),
    (
        "js-alg-026",
        "JavaScript",
        "algorithms",
        ["JavaScript", "intervals", "calendar", "conflict-detection"],
        False,
        "Implement a calendar availability finder `findFreeSlots(busyIntervals, dayStart, dayEnd, minDuration)` in ES2024 JavaScript that merges overlapping busy meetings and returns all free slots at least `minDuration` long.",
        r"""1. Edge Cases:
- Busy meetings may start before `dayStart` or end after `dayEnd` -> clamp each busy interval to `[dayStart, dayEnd]` and ignore intervals completely outside `[dayStart, dayEnd]`!
- Merge overlapping/touching clamped busy intervals first, then collect every gap `>= minDuration` (including before the first busy slot and after the last busy slot)!""",
        r'''export function findFreeSlots(busyIntervals, dayStart, dayEnd, minDuration) {
  if (dayEnd <= dayStart || minDuration <= 0) return [];

  const clamped = [];
  for (const [s, e] of busyIntervals) {
    const cs = Math.max(dayStart, s);
    const ce = Math.min(dayEnd, e);
    if (ce > cs) clamped.push([cs, ce]);
  }
  clamped.sort((a, b) => (a[0] - b[0]) || (a[1] - b[1]));

  const merged = [];
  for (const [s, e] of clamped) {
    if (merged.length === 0 || s > merged.at(-1)[1]) merged.push([s, e]);
    else merged.at(-1)[1] = Math.max(merged.at(-1)[1], e);
  }

  const free = [];
  let cursor = dayStart;
  for (const [s, e] of merged) {
    if (s - cursor >= minDuration) free.push([cursor, s]);
    cursor = Math.max(cursor, e);
  }
  if (dayEnd - cursor >= minDuration) free.push([cursor, dayEnd]);
  return free;
}
''',
        "Clamps out-of-window busy meetings, merges overlaps in `O(N log N)`, and returns all gaps meeting `minDuration`.",
    ),
    (
        "js-alg-027",
        "JavaScript",
        "algorithms",
        ["JavaScript", "CSV", "RFC-4180", "parser"],
        False,
        "Write an RFC-4180 CSV parser in ES2024 JavaScript handling quoted commas, `\"\"` escaped quotes, CRLF/LF endings, and multi-line quoted cells without regex backtracking.",
        r"""1. RFC-4180 State Machine:
- Single linear `O(N)` pass tracking `inQuotes`, `field`, `row`, `rows`.
- Validate unclosed quote at end of input (`throw new SyntaxError('Unclosed quote')`)!
2. Edge Cases & Trace:
- Handles empty input (`[]`), trailing final row without newline, CRLF (`\r\n`) without leaving stray `\r` in fields, and embedded commas/newlines inside double-quoted values.""",
        r'''export function parseCsv(text) {
  if (!text) return [];
  const rows = [];
  let row = [];
  let field = '';
  let inQuotes = false;

  for (let i = 0; i < text.length; i++) {
    const ch = text[i];
    if (inQuotes) {
      if (ch === '"') {
        if (text[i + 1] === '"') {
          field += '"';
          i++;
        } else {
          inQuotes = false;
        }
      } else {
        field += ch;
      }
    } else if (ch === '"' && field.length === 0) {
      inQuotes = true;
    } else if (ch === ',') {
      row.push(field);
      field = '';
    } else if (ch === '\r' || ch === '\n') {
      row.push(field);
      field = '';
      rows.push(row);
      row = [];
      if (ch === '\r' && text[i + 1] === '\n') i++;
    } else {
      field += ch;
    }
  }

  if (inQuotes) throw new SyntaxError('Unclosed quoted CSV field');
  if (field.length > 0 || row.length > 0) {
    row.push(field);
    rows.push(row);
  }
  return rows;
}
''',
        "Linear-time RFC-4180 state machine handling escaped quotes, embedded newlines, and CRLF line breaks cleanly.",
    ),
    (
        "js-alg-028",
        "JavaScript",
        "algorithms",
        ["JavaScript", "BFS", "shortest-path", "graphs"],
        False,
        "Implement an unweighted Graph BFS shortest-path finder in ES2024 JavaScript using a head-pointer queue (avoiding `O(N)` `Array.shift()`) that returns the exact node path from `start` to `goal`.",
        r"""1. Why Head-Pointer Queue Matters:
- Calling `queue.shift()` in a tight BFS loop degrades to `O(V^2)` on large graphs! Using `let head = 0; const cur = queue[head++];` keeps BFS strictly `O(V + E)`!
- Mark `visited` / `parent` WHEN ENQUEUING (not when dequeuing!) so nodes are never enqueued multiple times!
2. Edge Cases & Trace:
- Handles `start === goal` (`[start]`), disconnected/unreachable targets (`null`), cycles in the graph (skipped via `parent.has(next)`), and missing adjacency entries (`graph[node] ?? []`).""",
        r'''export function bfsShortestPath(graph, start, goal) {
  if (start === goal) return [start];
  const parent = new Map([[start, null]]);
  const queue = [start];
  let head = 0;

  while (head < queue.length) {
    const node = queue[head++];
    for (const next of graph[node] ?? []) {
      if (parent.has(next)) continue;
      parent.set(next, node);
      if (next === goal) {
        const path = [];
        for (let cur = goal; cur !== null; cur = parent.get(cur)) path.push(cur);
        return path.reverse();
      }
      queue.push(next);
    }
  }
  return null;
}
''',
        "Avoids `O(N)` `Array.shift()` overhead via a head pointer and marks visited nodes on enqueue for strict `O(V + E)` execution.",
    ),
    (
        "js-alg-029",
        "Node.js",
        "algorithms",
        ["Node.js", "consistent-hashing", "crypto", "distributed-systems"],
        False,
        "Implement a deterministic SHA-256 Consistent Hashing Ring in Node.js ESM (`node:crypto`) supporting virtual nodes, node add/remove, and `getNodes(key, replicas)` returning distinct physical servers.",
        r"""1. Node.js Ring Implementation:
- Hash with `crypto.createHash('sha256').update(str).digest().readUInt32BE(0)` for fast unsigned 32-bit ring positions!
- Binary search sorted `#ring` array in `O(log(N*V))` and walk clockwise collecting unique physical hosts!
2. Edge Cases & Trace:
- Removing a node filters all of its vnodes cleanly; requesting more replicas than physical nodes caps at `this.#nodes.size` instead of looping infinitely or returning duplicate servers.""",
        r'''import crypto from 'node:crypto';

export class ConsistentHashRing {
  #vnodes;
  #nodes = new Set();
  #ring = []; // sorted [{ hash, node }]

  constructor(vnodes = 100) {
    this.#vnodes = Math.max(1, vnodes);
  }

  #hash(str) {
    return crypto.createHash('sha256').update(str).digest().readUInt32BE(0);
  }

  addNode(node) {
    if (this.#nodes.has(node)) return;
    this.#nodes.add(node);
    for (let i = 0; i < this.#vnodes; i++) {
      this.#ring.push({ hash: this.#hash(`${node}#${i}`), node });
    }
    this.#ring.sort((a, b) => a.hash - b.hash);
  }

  removeNode(node) {
    if (!this.#nodes.delete(node)) return;
    this.#ring = this.#ring.filter((entry) => entry.node !== node);
  }

  getNodes(key, count = 1) {
    if (this.#ring.length === 0 || count <= 0) return [];
    const target = Math.min(count, this.#nodes.size);
    const h = this.#hash(key);
    let lo = 0;
    let hi = this.#ring.length;
    while (lo < hi) {
      const mid = (lo + hi) >>> 1;
      if (this.#ring[mid].hash < h) lo = mid + 1;
      else hi = mid;
    }

    const out = [];
    const seen = new Set();
    for (let step = 0; step < this.#ring.length && out.length < target; step++) {
      const candidate = this.#ring[(lo + step) % this.#ring.length].node;
      if (!seen.has(candidate)) {
        seen.add(candidate);
        out.push(candidate);
      }
    }
    return out;
  }
}
''',
        "Distributes keys deterministically across SHA-256 virtual nodes and walks clockwise to pick distinct physical replicas.",
    ),
    (
        "js-alg-030",
        "JavaScript",
        "algorithms",
        ["JavaScript", "batch-scheduler", "microtask", "frontend-performance"],
        True,
        "Implement a deduplicating Microtask Batcher `createMicrotaskBatcher(flushFn)` in ES2024 JavaScript that coalesces rapid synchronous state/DOM updates within the same tick into a single batched callback while handling re-entrant enqueues cleanly.",
        r"""1. Batching & Re-entrancy Edge Cases:
- If `flushFn(batch)` itself schedules MORE items, those new items MUST go into a **fresh** queue for the next microtask rather than mutating the active batch being iterated!
- Clear `#scheduled = false` and swap `#pending = new Set()` BEFORE invoking `flushFn(batch)` so even if `flushFn` throws, future batches still schedule cleanly!""",
        r'''export function createMicrotaskBatcher(flushFn) {
  let pending = new Set();
  let scheduled = false;

  return function enqueue(item) {
    pending.add(item);
    if (scheduled) return;
    scheduled = true;

    queueMicrotask(() => {
      const batch = [...pending];
      pending = new Set();
      scheduled = false;
      flushFn(batch);
    });
  };
}
''',
        "Swaps the pending `Set` and resets `scheduled` before invoking `flushFn`, ensuring re-entrant updates queue cleanly into the next microtask and errors never wedge the batcher.",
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
        answer=f"```js\n{code.strip()}\n```\n\n{expl}",
    )
    for eid, domain, ttype, subtopics, is_eval, prompt, thinking, code, expl in _SPECS
]
