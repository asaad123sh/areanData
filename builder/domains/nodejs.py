"""Node.js (v20/v22+ ESM) Master-Class Deep-Thinking Examples."""

from builder.schema import CodingExample

EXAMPLES: list[CodingExample] = [
    CodingExample(
        id="node-001",
        domain="Node.js",
        task_type="optimization",
        difficulty="master",
        subtopics=["streams", "backpressure", "pipeline", "UTF-8", "NDJSON", "memory-safety"],
        user_prompt=(
            "Our Node.js service crashes with `FATAL ERROR: Reached heap limit` when filtering and "
            "reformatting 4GB NDJSON log files, and our earlier `.pipe()` attempt leaked file "
            "descriptors whenever a malformed JSON line occurred. Write a backpressure-safe, "
            "constant-memory streaming ETL pipeline using modern Node.js."
        ),
        thinking=r"""1. Deconstruct Requirements & Root Causes:
- Processing 4GB NDJSON files in constant memory (O(1) RAM regardless of file size).
- Must handle backpressure properly (fast disk read -> slower gzip/write destination must NOT buffer gigabytes in RAM!).
- Must NOT leak file descriptors or leave partial corrupt output files on error!
- Must handle multi-byte UTF-8 characters split across chunk boundaries AND arbitrarily long lines without DoS/OOM!

2. Exhaustive Audit of Classic Node.js Stream Traps:
- **Trap 1: `source.pipe(transform).pipe(dest)` leaks streams & FDs on error!**
  `.pipe()` does NOT forward errors or destroy upstream/downstream streams when one stream emits `'error'`! If `transform` throws on line 500, `source` and `dest` stay open leaking file descriptors!
  Fix: Always use **`stream/promises` `pipeline()`**! `pipeline()` automatically manages backpressure, forwards errors, destroys EVERY stream in the chain on failure, and returns a Promise you can `await` cleanly (plus accepts `{ signal }` for cancellation!).
- **Trap 2: Splitting chunks naively with `chunk.toString('utf8').split('\n')` corrupts multi-byte UTF-8 characters!**
  A 4-byte emoji or accented UTF-8 character can be split across two 64KB `Buffer` chunks! Calling `chunk.toString('utf8')` directly turns split bytes into U+FFFD replacement characters (``)!
  Fix: Use Node's built-in `StringDecoder('utf8')` (or set `encoding: 'utf8'` on the ReadStream) which buffers incomplete trailing UTF-8 byte sequences cleanly until the next chunk arrives!
- **Trap 3: Forgetting the final trailing line without `\n`!**
  In `_transform`, the last element of `split('\n')` is an incomplete line carried over in `this.remainder`. If you don't emit `this.remainder` inside `_flush()`, the final record of the file is SILENTLY DROPPED!
- **Trap 4: Unbounded line length OOM!**
  What if a corrupt file has a 2GB line with NO newline `\n`? `this.remainder` would grow to 2GB and OOM!
  Fix: Enforce a `maxLineBytes` guard (e.g., 1MB) in `_transform` and fail cleanly with a descriptive error if exceeded!
- **Trap 5: Partial corrupt output file on mid-stream failure!**
  If line 1,000,000 fails, writing directly to `output.ndjson.gz` leaves a truncated half-written file at the final destination path!
  Fix: Write to a temporary file in the same directory (`${outputPath}.tmp-${process.pid}-${Date.now()}`), `await pipeline(...)`, then atomically `await fs.rename(tempPath, outputPath)` on success—and `await fs.rm(tempPath, { force: true })` in `catch`!
- **Trap 6: `\r\n` CRLF line endings & empty lines!**
  Strip trailing `\r` (`line.endsWith('\r') ? line.slice(0, -1) : line`) and skip blank lines safely.
- **Trap 7: Handling malformed JSON lines cleanly!**
  Either fail fast (strict mode) or route bad lines to a `stats.skippedMalformed` counter / dead-letter callback—let's make `onMalformedLine` configurable (`'throw'` vs `'skip'`) so callers can choose strict vs resilient ETL!

3. Mental Dry-Run:
- 4GB NDJSON -> `createReadStream(inputPath, { highWaterMark: 64 * 1024 })` -> `NdjsonFilterTransform` (uses `StringDecoder('utf8')`, caps `remainder`, handles `\r\n` and `_flush`) -> optional `createGzip()` -> `createWriteStream(tempPath)`.
- Slow destination -> `pipeline` pauses `ReadStream` automatically via backpressure -> heap stays flat (~25-40MB) for the entire 4GB run!
- Error on line 500 -> `pipeline` destroys read stream, transform, and write stream (closing all FDs!) -> `catch` deletes `tempPath` -> rethrows error cleanly with line number!""",
        answer=r"""Using `stream/promises`'s `pipeline()` eliminates the `.pipe()` file-descriptor leak, enforces end-to-end backpressure, and pairs cleanly with `StringDecoder` and atomic temp-file replacement so malformed input never leaves corrupted partial output behind.

```js
import { createReadStream, createWriteStream } from 'node:fs';
import { rename, rm } from 'node:fs/promises';
import { Transform } from 'node:stream';
import { pipeline } from 'node:stream/promises';
import { StringDecoder } from 'node:string_decoder';
import { createGzip } from 'node:zlib';

class NdjsonFilterTransform extends Transform {
  #decoder = new StringDecoder('utf8');
  #remainder = '';
  #lineNumber = 0;
  #maxLineChars;
  #transformRecord;
  #skipMalformed;
  #stats;

  constructor({ transformRecord, maxLineChars = 1_048_576, skipMalformed = false, stats }) {
    super({ highWaterMark: 64 * 1024 });
    this.#transformRecord = transformRecord;
    this.#maxLineChars = maxLineChars;
    this.#skipMalformed = skipMalformed;
    this.#stats = stats;
  }

  #processLine(rawLine) {
    this.#lineNumber += 1;
    const line = rawLine.endsWith('\r') ? rawLine.slice(0, -1) : rawLine;
    if (line.trim().length === 0) {
      return;
    }

    let parsed;
    try {
      parsed = JSON.parse(line);
    } catch (err) {
      if (this.#skipMalformed) {
        this.#stats.malformed += 1;
        return;
      }
      throw new Error(`Malformed JSON at line ${this.#lineNumber}: ${err.message}`, {
        cause: err,
      });
    }

    this.#stats.read += 1;
    const mapped = this.#transformRecord(parsed);
    if (mapped !== null && mapped !== undefined) {
      this.#stats.written += 1;
      this.push(`${JSON.stringify(mapped)}\n`);
    }
  }

  _transform(chunk, _encoding, callback) {
    try {
      // StringDecoder preserves multi-byte UTF-8 characters split across Buffer boundaries
      const text = this.#remainder + this.#decoder.write(chunk);
      const lines = text.split('\n');
      this.#remainder = lines.pop() ?? '';

      if (this.#remainder.length > this.#maxLineChars) {
        throw new RangeError(
          `Line ${this.#lineNumber + 1} exceeded maxLineChars (${this.#maxLineChars})`
        );
      }

      for (const line of lines) {
        this.#processLine(line);
      }
      callback();
    } catch (err) {
      callback(err);
    }
  }

  _flush(callback) {
    try {
      const tail = this.#remainder + this.#decoder.end();
      this.#remainder = '';
      if (tail.length > 0) {
        this.#processLine(tail);
      }
      callback();
    } catch (err) {
      callback(err);
    }
  }
}

/**
 * Streams, filters, and reformats arbitrarily large NDJSON files in O(1) memory.
 */
export async function transformNdjsonFile({
  inputPath,
  outputPath,
  transformRecord,
  gzipOutput = false,
  skipMalformed = false,
  signal = undefined,
}) {
  const tempPath = `${outputPath}.tmp-${process.pid}-${Date.now()}`;
  const stats = { read: 0, written: 0, malformed: 0 };

  const streams = [
    createReadStream(inputPath, { highWaterMark: 64 * 1024 }),
    new NdjsonFilterTransform({ transformRecord, skipMalformed, stats }),
  ];

  if (gzipOutput) {
    streams.push(createGzip({ level: 6 }));
  }

  // flags: 'wx' prevents clobbering an existing temp file
  streams.push(createWriteStream(tempPath, { flags: 'wx', highWaterMark: 64 * 1024 }));

  try {
    await pipeline(...streams, { signal });
    // Atomic rename in same directory ensures consumers never read half-written output
    await rename(tempPath, outputPath);
    return stats;
  } catch (err) {
    await rm(tempPath, { force: true }).catch(() => {});
    throw err;
  }
}
```

### Bugs Prevented
1. **No FD leaks**: `pipeline()` automatically destroys every stream in the chain on error or abort.
2. **No UTF-8 corruption**: `StringDecoder('utf8')` buffers split multi-byte characters cleanly across chunk boundaries.
3. **No silent last-line loss**: `_flush()` drains both `#remainder` and `#decoder.end()`.
4. **No single-line OOM**: `#maxLineChars` prevents a corrupted file with no newlines from exhausting the V8 heap.""",
    ),
    CodingExample(
        id="node-002",
        domain="Node.js",
        task_type="security_audit",
        difficulty="master",
        subtopics=["security", "timingSafeEqual", "graceful-shutdown", "CORS", "DoS", "HTTP"],
        user_prompt=(
            "Audit and harden this Node.js HTTP API server. It has subtle security flaws "
            "(authentication timing leak, CORS misconfiguration, body-size DoS) and drops in-flight "
            "requests during Kubernetes rolling deploys:\n\n"
            "```js\n"
            "import http from 'node:http';\n"
            "const API_KEY = process.env.API_KEY;\n"
            "const server = http.createServer((req, res) => {\n"
            "  res.setHeader('Access-Control-Allow-Origin', req.headers.origin || '*');\n"
            "  res.setHeader('Access-Control-Allow-Credentials', 'true');\n"
            "  if (req.headers['x-api-key'] !== API_KEY) {\n"
            "    res.statusCode = 401; return res.end('nope');\n"
            "  }\n"
            "  let body = '';\n"
            "  req.on('data', chunk => { body += chunk; });\n"
            "  req.on('end', () => {\n"
            "    const data = JSON.parse(body);\n"
            "    res.end(JSON.stringify({ ok: true, id: data.id }));\n"
            "  });\n"
            "});\n"
            "server.listen(3000);\n"
            "```"
        ),
        thinking=r"""1. Exhaustive Security, Crash & Operational Audit:

- **Vulnerability 1: Catastrophic CORS Reflection Bug!**
  `res.setHeader('Access-Control-Allow-Origin', req.headers.origin || '*');`
  `res.setHeader('Access-Control-Allow-Credentials', 'true');`
  Reflecting ANY arbitrary `req.headers.origin` while setting `Access-Control-Allow-Credentials: true` lets **ANY malicious website on the internet** make authenticated credentialed cross-origin requests and read responses!
  Fix: Validate `req.headers.origin` against an explicit exact-match `ALLOWED_ORIGINS` Set (and ALWAYS set `Vary: Origin` so CDNs/caches don't poison responses across origins!).

- **Vulnerability 2: Timing Attack + Missing `API_KEY` Startup Check!**
  1. If `process.env.API_KEY` is undefined/empty, `req.headers['x-api-key'] !== undefined` could accidentally authenticate requests with NO header (`undefined === undefined`)! Fail fast at startup if `API_KEY` is missing or too short!
  2. `!==` short-circuits on the first mismatching byte -> timing side-channel.
  3. **Subtle `crypto.timingSafeEqual` Trap**: `crypto.timingSafeEqual(a, b)` THROWS `RangeError` if `a.length !== b.length` (which itself leaks secret length if you short-circuit on length)!
     Fix: Hash BOTH inputs with `SHA-256` (fixed 32-byte digests, e.g., `hmac` or `sha256` with a random per-process key or `createHash('sha256')`) and compare the 32-byte digests with `crypto.timingSafeEqual`! Zero length leak, zero `RangeError`!

- **Vulnerability 3: Unbounded Body Memory DoS + Slowloris Attack!**
  1. `body += chunk` with no byte limit lets an attacker stream 2GB of POST data and OOM-crash the server!
  2. Default/infinite timeouts allow Slowloris attacks holding sockets open forever!
  Fix: Track `totalBytes` using `Buffer` chunks (`Buffer.concat(chunks)`), immediately abort & return `413 Payload Too Large` and destroy/drain stream if `totalBytes > MAX_BODY_BYTES` (e.g., 64KB); configure `server.requestTimeout`, `server.headersTimeout`, `server.keepAliveTimeout`!

- **Vulnerability 4: Uncaught `JSON.parse(body)` Crash (DoS)!**
  Sending `{bad json` throws an uncaught synchronous exception inside the `'end'` listener, crashing the entire Node.js process! Also check `Content-Type: application/json` and handle `req.on('error')`!

- **Vulnerability 5: Missing Security Response Headers & Content-Type!**
  Returning JSON without `Content-Type: application/json; charset=utf-8` and `X-Content-Type-Options: nosniff` enables MIME-sniffing XSS attacks!

- **Vulnerability 6: Zero Graceful Shutdown (Dropped Requests on Kubernetes `SIGTERM`)!**
  During rolling deploys, Kubernetes sends `SIGTERM`. Without a handler, Node exits abruptly (or drops keep-alive requests), returning HTTP 502s!
  Fix: Handle `SIGTERM` and `SIGINT` idempotently:
  1. Mark `isShuttingDown = true` (so `/healthz/ready` immediately returns `503` for K8s readiness probe removal, and new keep-alive requests get `Connection: close`).
  2. Call `server.close(...)` to stop accepting new TCP connections while letting in-flight requests finish!
  3. Call `server.closeIdleConnections()` (built into Node.js 18.2+!) to immediately close idle HTTP keep-alive sockets so `server.close()` doesn't hang waiting for keep-alive timeouts!
  4. Arm a forced shutdown timeout (e.g., 15s, `.unref()`'d) that calls `server.closeAllConnections()` and exits cleanly if a rogue connection stalls.

2. Mental Dry-Run:
- Startup without `API_KEY` -> immediately exits with clear error instead of accepting unauthenticated traffic.
- `OPTIONS` preflight request -> handled before API key check if browser CORS preflight is needed (remember browsers NEVER send custom headers like `x-api-key` on CORS `OPTIONS` preflight!). HUGE CATCH!
- Request with 100KB body -> stops reading immediately past 64KB, returns `413`, never OOMs.
- Request with invalid JSON -> returns `400 Bad Request` JSON cleanly without crashing process.
- `SIGTERM` arrives while 2 requests are mid-flight -> `isShuttingDown = true`, idle keep-alive sockets closed, 2 in-flight requests finish cleanly, DB/resources close, process exits `0`!""",
        answer=r"""The original server contains **6 production-critical flaws**: arbitrary CORS origin reflection with credentials, an authentication bypass if `API_KEY` is unset plus a timing side-channel, unbounded body OOM DoS, process-crashing `JSON.parse`, missing security headers, and zero graceful shutdown on `SIGTERM`.

```js
import http from 'node:http';
import { createHash, timingSafeEqual } from 'node:crypto';

const API_KEY = process.env.API_KEY;
if (typeof API_KEY !== 'string' || API_KEY.length < 32) {
  throw new Error('Fatal: API_KEY env var must be set and at least 32 characters long');
}

const ALLOWED_ORIGINS = new Set(
  (process.env.ALLOWED_ORIGINS ?? 'https://app.example.com')
    .split(',')
    .map((o) => o.trim())
    .filter(Boolean)
);

const MAX_BODY_BYTES = 64 * 1024; // 64 KiB
const SHUTDOWN_TIMEOUT_MS = 15_000;
const EXPECTED_KEY_DIGEST = createHash('sha256').update(API_KEY, 'utf8').digest();

let isShuttingDown = false;

/**
 * Constant-time API key comparison immune to both timing attacks and length leaks.
 */
function verifyApiKey(providedHeader) {
  if (typeof providedHeader !== 'string' || providedHeader.length === 0) {
    return false;
  }
  const candidateDigest = createHash('sha256').update(providedHeader, 'utf8').digest();
  return timingSafeEqual(candidateDigest, EXPECTED_KEY_DIGEST);
}

function sendJson(res, statusCode, payload) {
  const body = JSON.stringify(payload);
  res.statusCode = statusCode;
  res.setHeader('Content-Type', 'application/json; charset=utf-8');
  res.setHeader('Content-Length', Buffer.byteLength(body));
  res.setHeader('X-Content-Type-Options', 'nosniff');
  res.setHeader('Cache-Control', 'no-store');
  if (isShuttingDown) {
    res.setHeader('Connection', 'close');
  }
  res.end(body);
}

function readJsonBody(req, maxBytes) {
  return new Promise((resolve, reject) => {
    const chunks = [];
    let totalBytes = 0;
    let settled = false;

    const fail = (err) => {
      if (settled) return;
      settled = true;
      req.destroy();
      reject(err);
    };

    req.on('data', (chunk) => {
      totalBytes += chunk.length;
      if (totalBytes > maxBytes) {
        const err = new Error('Payload too large');
        err.statusCode = 413;
        fail(err);
        return;
      }
      chunks.push(chunk);
    });

    req.on('end', () => {
      if (settled) return;
      settled = true;
      const raw = Buffer.concat(chunks, totalBytes).toString('utf8');
      if (raw.length === 0) {
        const err = new Error('Empty JSON body');
        err.statusCode = 400;
        reject(err);
        return;
      }
      try {
        resolve(JSON.parse(raw));
      } catch {
        const err = new Error('Malformed JSON payload');
        err.statusCode = 400;
        reject(err);
      }
    });

    req.on('error', (err) => fail(err));
  });
}

const server = http.createServer(async (req, res) => {
  // Always vary on Origin so caches never mix CORS responses
  res.setHeader('Vary', 'Origin');

  const origin = req.headers.origin;
  if (origin && ALLOWED_ORIGINS.has(origin)) {
    res.setHeader('Access-Control-Allow-Origin', origin);
    res.setHeader('Access-Control-Allow-Credentials', 'true');
    res.setHeader('Access-Control-Allow-Headers', 'Content-Type, X-API-Key');
    res.setHeader('Access-Control-Allow-Methods', 'POST, OPTIONS');
  }

  // Readiness probe for Kubernetes rolling updates
  if (req.method === 'GET' && req.url === '/healthz/ready') {
    return sendJson(res, isShuttingDown ? 503 : 200, { ready: !isShuttingDown });
  }

  // Handle CORS preflight before auth (browsers omit custom headers on OPTIONS)
  if (req.method === 'OPTIONS') {
    res.statusCode = 204;
    return res.end();
  }

  if (!verifyApiKey(req.headers['x-api-key'])) {
    return sendJson(res, 401, { error: 'Unauthorized' });
  }

  if (req.method !== 'POST') {
    return sendJson(res, 405, { error: 'Method Not Allowed' });
  }

  const contentType = req.headers['content-type'] ?? '';
  if (!contentType.toLowerCase().startsWith('application/json')) {
    return sendJson(res, 415, { error: 'Content-Type must be application/json' });
  }

  try {
    const data = await readJsonBody(req, MAX_BODY_BYTES);
    if (typeof data !== 'object' || data === null || typeof data.id !== 'string') {
      return sendJson(res, 400, { error: 'Field "id" must be a string' });
    }
    return sendJson(res, 200, { ok: true, id: data.id });
  } catch (err) {
    if (!res.headersSent && !res.destroyed) {
      return sendJson(res, err.statusCode ?? 500, {
        error: err.statusCode ? err.message : 'Internal Server Error',
      });
    }
  }
});

// Slowloris & keep-alive hardening (keepAliveTimeout > ALB idle timeout if behind a LB)
server.headersTimeout = 10_000;
server.requestTimeout = 30_000;
server.keepAliveTimeout = 5_000;

function initiateGracefulShutdown(signal) {
  if (isShuttingDown) return;
  isShuttingDown = true;
  console.log(`Received ${signal}; draining in-flight requests...`);

  // Close idle keep-alive sockets immediately so server.close() doesn't stall
  server.closeIdleConnections();

  const forceTimer = setTimeout(() => {
    console.error('Graceful shutdown timed out; forcing remaining sockets closed.');
    server.closeAllConnections();
    process.exit(1);
  }, SHUTDOWN_TIMEOUT_MS);
  forceTimer.unref();

  server.close((err) => {
    clearTimeout(forceTimer);
    if (err) {
      console.error('Error closing HTTP server:', err);
      process.exit(1);
    }
    // Close DB pools / Redis clients here before exiting
    process.exit(0);
  });
}

process.on('SIGTERM', () => initiateGracefulShutdown('SIGTERM'));
process.on('SIGINT', () => initiateGracefulShutdown('SIGINT'));

server.listen(Number(process.env.PORT ?? 3000), '0.0.0.0');
```

### Security & Reliability Upgrades
- **Strict CORS allowlist + `Vary: Origin`**: Blocks cross-origin credential theft.
- **SHA-256 + `timingSafeEqual`**: Eliminates timing side-channels and avoids `RangeError` length leaks.
- **Bounded `readJsonBody` + HTTP timeouts**: Stops memory-exhaustion payloads and Slowloris attacks.
- **Zero-drop shutdown**: Marks `/healthz/ready` as `503`, closes idle keep-alive sockets via `server.closeIdleConnections()`, drains active requests, and enforces a hard deadline.""",
    ),
    CodingExample(
        id="node-003",
        domain="Node.js",
        task_type="architecture",
        difficulty="master",
        subtopics=["worker_threads", "event-loop", "cpu-bound", "pool", "timeouts", "crash-recovery"],
        user_prompt=(
            "Our Node.js API latency spikes from 15ms to 4 seconds whenever users export PDFs or "
            "run heavy cryptographic/JSON-parsing jobs—even though the functions are marked `async`. "
            "Explain why `async` didn't help and build a resilient, bounded `WorkerPool` using "
            "`node:worker_threads` with queue limits, per-task timeouts, automatic worker crash "
            "recovery, and clean shutdown."
        ),
        thinking=r"""1. Diagnose Why `async` Didn't Prevent the 4-Second Event Loop Freeze:
- Marking a CPU-bound function `async` does **NOT** move it off the main V8 thread! Everything synchronous inside an `async` function runs on the single JavaScript event loop thread, blocking ALL incoming HTTP requests, timers, health checks, and keep-alive heartbeats!
- To run JS CPU work in parallel in Node.js, you must offload it to **`node:worker_threads`** (each worker has its own V8 isolate and event loop).

2. Architect a Production-Grade `WorkerPool`:
Never spawn `new Worker()` per HTTP request (spawning a V8 isolate takes ~30-80ms and ~20-40MB RAM—a burst of 100 requests would OOM the server!).
Instead, maintain a **fixed-size pool** (e.g., `Math.max(1, os.availableParallelism() - 1)` workers!).

3. Exhaustive Concurrency, Error & Edge-Case Audit:
- **Edge Case 1: Unbounded task queue OOM!**
  If requests arrive faster than workers finish, an unbounded queue grows infinitely and causes OOM. Add `maxQueueSize` and immediately reject excess work with a backpressure error (caller returns HTTP 503 `Retry-After`)!
- **Edge Case 2: Hung / Infinite-Loop Task Timeout!**
  A malicious regex (ReDoS) or pathological input can hang a worker forever. If a task exceeds `taskTimeoutMs`:
  1. Reject the caller's promise with a timeout error.
  2. **Terminate the hung worker** (`worker.terminate()`) because you cannot interrupt synchronous JS inside a hung isolate!
  3. Spawn a fresh replacement worker automatically so pool capacity stays intact!
- **Edge Case 3: Worker crashes unexpectedly (uncaught exception / OOM exit)!**
  If a worker exits non-zero while running a task:
  1. Reject ONLY that task's promise cleanly (clearing its timeout timer!).
  2. Remove the dead worker from the pool.
  3. If the pool is NOT shutting down, spawn a replacement worker and immediately dispatch the next queued task!
- **Edge Case 4: `unref()` trap vs graceful shutdown!**
  Don't lose track of active tasks on `close()`. When `pool.destroy()` is called:
  1. Reject all queued (not-yet-started) tasks cleanly.
  2. Reject any in-flight tasks (or wait briefly if graceful drain requested) and `await Promise.allSettled([...workers].map(w => w.terminate()))`.
  3. Clear every pending timeout timer so Node exits immediately!
- **Edge Case 5: Race between timeout firing and worker finishing simultaneously!**
  Use a `settled` guard on each active task record so `clearTimeout` + resolving/rejecting happens AT MOST ONCE!
- **Edge Case 6: `os.availableParallelism()` inside containers!**
  In Node 19.4+ / 20+ / 22+, `os.availableParallelism()` is preferred over `os.cpus().length` because it respects cgroup CPU quotas better (still allow overriding `poolSize` explicitly via config).

4. Mental Dry-Run:
- Pool created with 2 workers, `maxQueueSize = 50`, `taskTimeoutMs = 5000`.
- 5 tasks submitted: 2 start immediately on Worker A & B; 3 enter `#queue`.
- Task on Worker A finishes -> `#onWorkerMessage` clears timeout, resolves Task 1, marks Worker A idle, immediately pops Task 3 from `#queue`!
- Task on Worker B hangs > 5000ms -> timeout rejects Task 2, detaches Worker B from pool, calls `workerB.terminate()`, spawns replacement Worker C, assigns Task 4 to Worker C!
- Pool `destroy()` called -> marks `#closed = true`, rejects remaining queued tasks, clears all timers, terminates all workers cleanly!""",
        answer=r"""### Why `async` Didn't Help
Marking a CPU-heavy function `async` only wraps its return value in a `Promise`; the synchronous computation still runs on Node's single main event-loop thread, starving every concurrent HTTP request and health check. True JS parallelism requires `node:worker_threads` with a **bounded worker pool** (spawning a new V8 isolate per request adds ~40–80ms latency and risks OOM under load).

### Production-Grade `WorkerPool` (`worker-pool.js`)
```js
import { availableParallelism } from 'node:os';
import { Worker } from 'node:worker_threads';

export class WorkerPool {
  #workerUrl;
  #poolSize;
  #maxQueueSize;
  #defaultTimeoutMs;
  #workers = new Set();
  #idleWorkers = [];
  #queue = [];
  #activeTasks = new Map(); // Worker -> { resolve, reject, timerId, settled }
  #closed = false;

  constructor(
    workerUrl,
    {
      poolSize = Math.max(1, availableParallelism() - 1),
      maxQueueSize = 100,
      defaultTimeoutMs = 10_000,
    } = {}
  ) {
    this.#workerUrl = workerUrl;
    this.#poolSize = poolSize;
    this.#maxQueueSize = maxQueueSize;
    this.#defaultTimeoutMs = defaultTimeoutMs;

    for (let i = 0; i < this.#poolSize; i++) {
      this.#spawnWorker();
    }
  }

  #spawnWorker() {
    if (this.#closed) return;

    const worker = new Worker(this.#workerUrl);
    this.#workers.add(worker);
    this.#idleWorkers.push(worker);

    worker.on('message', (msg) => {
      const task = this.#activeTasks.get(worker);
      if (!task || task.settled) return;

      task.settled = true;
      clearTimeout(task.timerId);
      this.#activeTasks.delete(worker);

      if (msg?.ok) {
        task.resolve(msg.result);
      } else {
        const err = new Error(msg?.error?.message ?? 'Worker task failed');
        if (msg?.error?.name) err.name = msg.error.name;
        task.reject(err);
      }

      if (!this.#closed) {
        this.#idleWorkers.push(worker);
        this.#dispatch();
      }
    });

    worker.on('error', (err) => {
      this.#handleWorkerFailure(worker, err);
    });

    worker.on('exit', (code) => {
      if (code !== 0 && this.#workers.has(worker)) {
        this.#handleWorkerFailure(worker, new Error(`Worker exited unexpectedly with code ${code}`));
      }
    });

    this.#dispatch();
  }

  #handleWorkerFailure(worker, err) {
    if (!this.#workers.has(worker)) return;

    this.#workers.delete(worker);
    const idleIdx = this.#idleWorkers.indexOf(worker);
    if (idleIdx !== -1) {
      this.#idleWorkers.splice(idleIdx, 1);
    }

    const task = this.#activeTasks.get(worker);
    if (task && !task.settled) {
      task.settled = true;
      clearTimeout(task.timerId);
      this.#activeTasks.delete(worker);
      task.reject(err);
    }

    // Automatically restore pool capacity after a crash or forced timeout termination
    if (!this.#closed) {
      this.#spawnWorker();
    }
  }

  #dispatch() {
    while (!this.#closed && this.#idleWorkers.length > 0 && this.#queue.length > 0) {
      const worker = this.#idleWorkers.pop();
      const job = this.#queue.shift();

      const active = {
        resolve: job.resolve,
        reject: job.reject,
        settled: false,
        timerId: null,
      };

      active.timerId = setTimeout(() => {
        if (active.settled) return;
        active.settled = true;
        this.#activeTasks.delete(worker);
        this.#workers.delete(worker);

        active.reject(new Error(`Worker task timed out after ${job.timeoutMs}ms`));
        // A hung synchronous worker cannot be interrupted cooperatively; terminate & replace it
        worker.terminate().catch(() => {});
        if (!this.#closed) {
          this.#spawnWorker();
        }
      }, job.timeoutMs);

      this.#activeTasks.set(worker, active);
      worker.postMessage(job.payload, job.transferList);
    }
  }

  run(payload, { timeoutMs = this.#defaultTimeoutMs, transferList = [] } = {}) {
    if (this.#closed) {
      return Promise.reject(new Error('WorkerPool has been shut down'));
    }
    if (this.#queue.length >= this.#maxQueueSize) {
      const err = new Error('WorkerPool queue full (backpressure limit reached)');
      err.code = 'POOL_OVERLOADED';
      return Promise.reject(err);
    }

    return new Promise((resolve, reject) => {
      this.#queue.push({ payload, timeoutMs, transferList, resolve, reject });
      this.#dispatch();
    });
  }

  async destroy() {
    if (this.#closed) return;
    this.#closed = true;

    const shutdownErr = new Error('WorkerPool destroyed');
    for (const job of this.#queue.splice(0)) {
      job.reject(shutdownErr);
    }

    for (const [worker, task] of this.#activeTasks.entries()) {
      if (!task.settled) {
        task.settled = true;
        clearTimeout(task.timerId);
        task.reject(shutdownErr);
      }
      this.#activeTasks.delete(worker);
    }

    this.#idleWorkers.length = 0;
    const terminations = [...this.#workers].map((w) => w.terminate());
    this.#workers.clear();
    await Promise.allSettled(terminations);
  }
}
```

### Matching Worker Entry (`compute-worker.js`)
```js
import { parentPort } from 'node:worker_threads';

if (!parentPort) {
  throw new Error('compute-worker.js must run inside a Worker thread');
}

parentPort.on('message', async (payload) => {
  try {
    // Perform CPU-intensive work here without blocking the main HTTP server
    const result = payload.values.reduce((acc, n) => acc + Math.sqrt(Math.abs(n)), 0);
    parentPort.postMessage({ ok: true, result });
  } catch (err) {
    parentPort.postMessage({
      ok: false,
      error: { name: err?.name ?? 'Error', message: err?.message ?? String(err) },
    });
  }
});
```

### Operational Safeguards
- **Backpressure (`POOL_OVERLOADED`)**: Prevents unbounded queue growth during traffic spikes (map this to HTTP `503 Service Unavailable`).
- **Timeout + isolate replacement**: Automatically kills runaway/ReDoS workers and respawns clean replacements without reducing pool capacity.
- **No event-loop hangs on exit**: `destroy()` clears every active timer and terminates all worker isolates cleanly.""",
    ),
    CodingExample(
        id="node-004",
        domain="Node.js",
        task_type="security_audit",
        difficulty="master",
        subtopics=["authentication", "scrypt", "refresh-token-rotation", "replay-detection", "cookies"],
        user_prompt=(
            "Design a secure authentication token & password module in Node.js (zero third-party "
            "crypto dependencies, using `node:crypto`). It must implement memory-hard `scrypt` "
            "password hashing and a rotating refresh-token flow that detects stolen token replay "
            "and immediately revokes the entire token family."
        ),
        thinking=r"""1. Deconstruct Security Requirements:
- Zero third-party crypto dependencies -> use Node's built-in `node:crypto` (`scrypt`, `randomBytes`, `createHash`, `timingSafeEqual`).
- Memory-hard password hashing (`scrypt`) with unique per-password salt, strong parameters (`N`, `r`, `p`), stored in self-describing format so parameters can be upgraded later!
- Refresh-token rotation with **reuse/replay detection**:
  - Each login creates a `familyId` and a random opaque 256-bit refresh token.
  - Database stores ONLY the **SHA-256 hash** of the refresh token (NEVER store raw refresh tokens in DB—if DB leaks, attackers shouldn't get valid refresh tokens!).
  - When a client refreshes with Token #1:
    - If Token #1 is valid & unused & unexpired -> mark Token #1 as `used` (`replacedByTokenHash = hash(Token #2)`), issue Token #2 in the SAME `familyId`!
    - **BREACH DETECTION**: If someone later presents Token #1 AGAIN (already marked `used`!) -> either the legitimate user or an attacker reused an already-rotated token! Immediately **REVOKE THE ENTIRE `familyId`** (all active refresh tokens in that session family) and force re-authentication!

2. Exhaustive Security & Edge-Case Audit:
- **Trap 1: `crypto.scrypt` default `maxmem` limit!**
  Node's `crypto.scrypt` defaults `maxmem` to `32 * 1024 * 1024` (32MB). If you set `N = 2 ** 15` (32768), `r = 8`, `p = 1`, memory required is `128 * N * r = 33,554,432` bytes—which EXCEEDS `maxmem` and throws `ERR_CRYPTO_INVALID_SCRYPT_PARAMS` unless you pass `maxmem` explicitly (e.g., `maxmem: 64 * 1024 * 1024`)!
  Let's check `N = 16384 (2**14), r = 8, p = 1`: `128 * 16384 * 8 = 16MB` (well within 32MB, fast ~40ms, OWASP compliant with `p=1` or `N=32768, r=8, p=1, maxmem=64MB`). Passing explicit `maxmem: 128 * N * r * 2` guarantees zero runtime surprise!
- **Trap 2: Synchronous `scryptSync` blocks the event loop!**
  Always use async `promisify(scrypt)` (runs on libuv threadpool—doesn't block HTTP event loop!).
- **Trap 3: Password length DoS (10MB password hashing attack)!**
  Cap password byte length (e.g., `Buffer.byteLength(password, 'utf8') > 1024` -> reject or validate) and enforce minimum length (e.g., >= 12 chars) on registration. Also normalize Unicode (`password.normalize('NFKC')` or `'NFC'`) consistently!
- **Trap 4: Race condition on concurrent refresh requests!**
  In real browsers, two tabs can fire `/refresh` simultaneously with Token #1!
  - The database operation MUST be **atomic** (e.g., `UPDATE refresh_tokens SET used_at = NOW() WHERE token_hash = ? AND used_at IS NULL AND revoked_at IS NULL` checking `affectedRows === 1`, inside a transaction!).
  - Otherwise two concurrent requests both read `used_at === null`, both succeed, and both mint new tokens!
  - In our storage repository interface, model `consumeAndRotateAtomic` cleanly so the invariant is enforced atomically!
- **Trap 5: Cookie security attributes!**
  Refresh token cookies MUST use `HttpOnly; Secure; SameSite=Strict` (or `Lax` if cross-site top-level navigation needs it) and narrow `Path=/api/auth/refresh` so the refresh token is NEVER transmitted on normal API requests!
- **Trap 6: Timing side-channel on password verification!**
  Use `timingSafeEqual` on the derived key buffers (verifying equal byte lengths first!).

3. Mental Dry-Run:
- `hashPassword("CorrectHorseBatteryStaple!")`: generates 16-byte random salt, computes 64-byte `scrypt` key with `N=32768, r=8, p=1, maxmem=64MB`, encodes as `scrypt$32768$8$1$<saltHex>$<keyHex>`.
- `verifyPassword(pw, stored)`: parses params, validates format strictly, recomputes `scrypt` with stored `N, r, p`, checks length match + `timingSafeEqual`.
- `rotateRefreshToken(rawToken)`: hashes with SHA-256 -> looks up token -> if missing, reject; if already `used` or `revoked`, revoke entire `familyId` & throw `TokenReuseDetectedError`!; if expired, revoke & reject; otherwise atomically mark current token used and insert new token in same `familyId`!""",
        answer=r"""Using Node's built-in `node:crypto`, you can implement OWASP-grade async `scrypt` hashing and a refresh-token rotation engine that stores only SHA-256 token hashes and automatically revokes an entire session family if a rotated token is ever replayed.

```js
import { createHash, randomBytes, randomUUID, scrypt, timingSafeEqual } from 'node:crypto';
import { promisify } from 'node:util';

const scryptAsync = promisify(scrypt);

// OWASP-aligned scrypt parameters (32 MiB memory cost -> must raise maxmem above Node's 32 MiB default)
const SCRYPT_PARAMS = Object.freeze({
  N: 32768, // 2^15
  r: 8,
  p: 1,
  keyLen: 64,
  maxmem: 64 * 1024 * 1024,
});

const MAX_PASSWORD_BYTES = 1024;
const REFRESH_TOKEN_TTL_MS = 14 * 24 * 60 * 60 * 1000; // 14 days

export class TokenReuseDetectedError extends Error {
  constructor(familyId) {
    super('Refresh token reuse detected; entire token family revoked');
    this.name = 'TokenReuseDetectedError';
    this.familyId = familyId;
  }
}

export async function hashPassword(password) {
  if (typeof password !== 'string' || password.length < 12) {
    throw new RangeError('Password must be a string of at least 12 characters');
  }
  const normalized = password.normalize('NFC');
  if (Buffer.byteLength(normalized, 'utf8') > MAX_PASSWORD_BYTES) {
    throw new RangeError('Password exceeds maximum allowed length');
  }

  const salt = randomBytes(16);
  const { N, r, p, keyLen, maxmem } = SCRYPT_PARAMS;
  const derivedKey = await scryptAsync(normalized, salt, keyLen, { N, r, p, maxmem });

  return `scrypt$${N}$${r}$${p}$${salt.toString('hex')}$${derivedKey.toString('hex')}`;
}

export async function verifyPassword(password, storedHash) {
  if (typeof password !== 'string' || typeof storedHash !== 'string') {
    return false;
  }
  const normalized = password.normalize('NFC');
  if (Buffer.byteLength(normalized, 'utf8') > MAX_PASSWORD_BYTES) {
    return false;
  }

  const parts = storedHash.split('$');
  if (parts.length !== 6 || parts[0] !== 'scrypt') {
    return false;
  }

  const N = Number(parts[1]);
  const r = Number(parts[2]);
  const p = Number(parts[3]);
  if (!Number.isInteger(N) || !Number.isInteger(r) || !Number.isInteger(p) || N < 1024) {
    return false;
  }

  const salt = Buffer.from(parts[4], 'hex');
  const expectedKey = Buffer.from(parts[5], 'hex');
  if (salt.length === 0 || expectedKey.length === 0) {
    return false;
  }

  const maxmem = Math.max(64 * 1024 * 1024, 128 * N * r * 2);
  const actualKey = await scryptAsync(normalized, salt, expectedKey.length, { N, r, p, maxmem });

  return actualKey.length === expectedKey.length && timingSafeEqual(actualKey, expectedKey);
}

export function hashOpaqueToken(rawToken) {
  return createHash('sha256').update(rawToken, 'utf8').digest('hex');
}

export function generateRefreshToken() {
  return randomBytes(32).toString('base64url');
}

/**
 * Refresh token rotation service with replay detection.
 * `store` must back `atomicRotate` with a database transaction (SELECT ... FOR UPDATE).
 */
export class RefreshTokenService {
  #store;

  constructor(store) {
    this.#store = store;
  }

  async issueInitialSession(userId, nowMs = Date.now()) {
    const rawToken = generateRefreshToken();
    const record = {
      tokenHash: hashOpaqueToken(rawToken),
      familyId: randomUUID(),
      userId,
      createdAt: nowMs,
      expiresAt: nowMs + REFRESH_TOKEN_TTL_MS,
      usedAt: null,
      revokedAt: null,
    };

    await this.#store.insert(record);
    return { rawToken, familyId: record.familyId, expiresAt: record.expiresAt };
  }

  async rotate(rawToken, nowMs = Date.now()) {
    if (typeof rawToken !== 'string' || rawToken.length < 32) {
      throw new Error('Invalid refresh token format');
    }

    const tokenHash = hashOpaqueToken(rawToken);
    const nextRawToken = generateRefreshToken();
    const nextTokenHash = hashOpaqueToken(nextRawToken);
    const nextExpiresAt = nowMs + REFRESH_TOKEN_TTL_MS;

    // Store executes inside a single DB transaction with row locking to prevent double-rotation races
    const outcome = await this.#store.atomicRotate({
      tokenHash,
      nextTokenHash,
      nowMs,
      nextExpiresAt,
    });

    if (outcome.status === 'NOT_FOUND') {
      throw new Error('Unknown refresh token');
    }

    if (outcome.status === 'REUSE_DETECTED') {
      // Token was already rotated or revoked -> treat as theft; entire family is now revoked
      throw new TokenReuseDetectedError(outcome.familyId);
    }

    if (outcome.status === 'EXPIRED') {
      throw new Error('Refresh token expired');
    }

    return {
      userId: outcome.userId,
      familyId: outcome.familyId,
      rawToken: nextRawToken,
      expiresAt: nextExpiresAt,
    };
  }
}

/**
 * Recommended hardened cookie header builder for refresh tokens.
 */
export function buildRefreshCookieHeader(rawToken, maxAgeSeconds = 14 * 86400) {
  return [
    `refresh_token=${rawToken}`,
    `Max-Age=${maxAgeSeconds}`,
    'Path=/api/auth/refresh',
    'HttpOnly',
    'Secure',
    'SameSite=Strict',
  ].join('; ');
}
```

### Critical Security Details
1. **Explicit `maxmem` in `scrypt`**: Prevents `ERR_CRYPTO_INVALID_SCRYPT_PARAMS` when using OWASP-recommended `N=32768, r=8`.
2. **Async `scrypt` via `promisify`**: Runs on the libuv thread pool so password hashing never stalls HTTP requests.
3. **Hash-only DB storage + atomic rotation**: A database dump cannot be replayed directly, and concurrent refresh requests are serialized inside a transaction so only one succeeds while true replay triggers full family revocation.""",
    ),
    CodingExample(
        id="node-005",
        domain="Node.js",
        task_type="feature_engineering",
        difficulty="master",
        subtopics=["mysql2", "transactions", "idempotency", "deadlock-retry", "connection-pooling"],
        user_prompt=(
            "Write a production-grade Node.js + MySQL (`mysql2/promise`) wallet transfer function "
            "`transferFunds({ fromAccountId, toAccountId, amountCents, idempotencyKey })`. "
            "It must prevent double-spending, handle duplicate client retries idempotently, avoid "
            "InnoDB deadlocks when A->B and B->A run concurrently, retry transient MySQL deadlocks "
            "(errno 1213), and never leak pooled connections."
        ),
        thinking=r"""1. Deconstruct Requirements & Financial Correctness Invariants:
- Transfer `amountCents` (strict positive safe integer—NEVER float!) from `fromAccountId` to `toAccountId`.
- Idempotent via `idempotencyKey`: if the client retries after a network timeout, return the **exact original transfer result** without charging twice!
- Concurrency safety:
  - Prevent overdraft (balance must stay >= 0).
  - Prevent classic A->B + B->A deadlock!
  - Retry transient InnoDB deadlock (`ER_LOCK_DEADLOCK`, errno 1213) and lock wait timeout (`ER_LOCK_WAIT_TIMEOUT`, errno 1205) cleanly!
- Zero connection leaks from `mysql2/promise` pool.

2. Exhaustive Concurrency, SQL & Edge-Case Audit:
- **Edge Case 1: Invalid inputs!**
  - `amountCents` MUST be a positive safe integer (`Number.isSafeInteger(amountCents) && amountCents > 0`). Reject floats (`10.5`), `0`, negative numbers, `NaN`, `Infinity`!
  - `fromAccountId === toAccountId` -> reject immediately (self-transfer bug / useless lock!).
  - Empty `idempotencyKey` -> reject!
- **Edge Case 2: Classic A->B vs B->A Deadlock!**
  Tx1 locks Account 1 then tries to lock Account 2. Tx2 locks Account 2 then tries to lock Account 1 -> instant InnoDB deadlock!
  Fix: **Deterministic Lock Ordering**! Always lock the two account rows in ascending primary-key order (`const [firstId, secondId] = fromAccountId < toAccountId ? [fromAccountId, toAccountId] : [toAccountId, fromAccountId];` and `SELECT id, balance_cents FROM accounts WHERE id IN (?, ?) ORDER BY id ASC FOR UPDATE`)!
  WAIT A SECOND! Verify that `WHERE id IN (?, ?) ORDER BY id ASC FOR UPDATE` locks rows in ascending PK order in InnoDB! Yes, InnoDB's primary key B+Tree index scan visits `firstId` before `secondId` consistently for BOTH Tx1 (`1->2`) and Tx2 (`2->1`)!
- **Edge Case 3: Idempotency Race Condition!**
  Suppose two identical HTTP retries with the same `idempotencyKey = 'abc'` arrive at the exact same millisecond!
  If you only do `SELECT * FROM transfers WHERE idempotency_key = ?` first, BOTH transactions see "not found" and BOTH try to debit!
  Fix: Put a **`UNIQUE KEY (idempotency_key)`** on `transfers` AND verify:
  - Inside the transaction, `INSERT INTO transfers (idempotency_key, from_account_id, to_account_id, amount_cents, status) VALUES (?, ?, ?, ?, 'COMPLETED')` (or insert `'PENDING'` first / handle `ER_DUP_ENTRY` errno `1062`!).
  - Wait: Trace what happens if Tx1 inserts into `transfers` with `UNIQUE(idempotency_key)` and commits, while Tx2 arrives simultaneously:
    - Tx2 blocks on the unique index S-lock until Tx1 commits -> then Tx2 gets `ER_DUP_ENTRY` (errno 1062)!
    - Tx2 rolls back, then queries the committed `transfers` row by `idempotency_key` AND **verifies the request fingerprint** (`fromAccountId`, `toAccountId`, `amountCents` match the original transfer—if someone reuses an idempotency key with DIFFERENT parameters, throw a `409 Conflict` error instead of silently returning the wrong transfer!).
    - Even cleaner: checking `SELECT ... FROM transfers WHERE idempotency_key = ?` first handles normal retries fast, and catching `ER_DUP_ENTRY` (1062) handles simultaneous millisecond race retries safely!
- **Edge Case 4: Connection Leak on Exception / Retry!**
  MUST call `conn.release()` in `finally` on EVERY attempt! And if `conn.rollback()` itself throws (e.g., broken TCP socket after server disconnect), wrap `rollback()` in `try/catch` inside `catch` so `finally` STILL runs cleanly (and if socket died, `mysql2` destroys unhealthy connections automatically or via `conn.destroy()`).
- **Edge Case 5: Checking `balance_cents` Overflow on Recipient?**
  Use `BIGINT` in MySQL, and verify `fromRow.balance_cents < amountCents` -> throw non-retryable `InsufficientFundsError`!
- **Edge Case 6: Parameterized Queries Only!**
  Never interpolate values into SQL (`?` placeholders exclusively).

3. Mental Dry-Run:
- Tx1 (`1 -> 2`, $50, key `k1`) and Tx2 (`2 -> 1`, $20, key `k2`) start together:
  - Both lock Account `1` first, then Account `2` -> zero deadlock, strictly serialized!
- Retry of `k1` arrives while Tx1 is committing:
  - Gets `ER_DUP_ENTRY` -> rolls back -> fetches committed `k1` -> verifies `(from=1, to=2, amount=5000)` matches -> returns `{ transferId, status: 'COMPLETED', idempotentReplay: true }`!
- Retry of `k1` with WRONG amount ($99):
  - Detects parameter mismatch -> throws `IdempotencyConflictError`!
- Transient InnoDB deadlock (1213) occurs from another unrelated query:
  - Rolls back, releases connection, sleeps jittered backoff, retries up to `maxRetries`!""",
        answer=r"""A financially sound transfer endpoint requires **integer minor units** (`amountCents`), **deterministic lock ordering** to prevent A→B / B→A deadlocks, a **database `UNIQUE(idempotency_key)` constraint** with parameter-match validation, **deadlock retry (`ER_LOCK_DEADLOCK` / 1213)**, and guaranteed `conn.release()` in `finally`.

### Required MySQL 8 Schema
```sql
CREATE TABLE accounts (
  id BIGINT UNSIGNED PRIMARY KEY,
  balance_cents BIGINT NOT NULL CHECK (balance_cents >= 0),
  updated_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)
) ENGINE=InnoDB;

CREATE TABLE transfers (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  idempotency_key VARCHAR(128) NOT NULL,
  from_account_id BIGINT UNSIGNED NOT NULL,
  to_account_id BIGINT UNSIGNED NOT NULL,
  amount_cents BIGINT UNSIGNED NOT NULL,
  created_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  UNIQUE KEY uq_transfers_idempotency_key (idempotency_key),
  CONSTRAINT fk_transfers_from FOREIGN KEY (from_account_id) REFERENCES accounts(id),
  CONSTRAINT fk_transfers_to FOREIGN KEY (to_account_id) REFERENCES accounts(id)
) ENGINE=InnoDB;
```

### Node.js (`mysql2/promise`) Implementation
```js
const MYSQL_ERR_DUP_ENTRY = 1062;
const MYSQL_ERR_LOCK_WAIT_TIMEOUT = 1205;
const MYSQL_ERR_LOCK_DEADLOCK = 1213;

export class InsufficientFundsError extends Error {
  constructor() {
    super('Insufficient account balance');
    this.name = 'InsufficientFundsError';
  }
}

export class IdempotencyConflictError extends Error {
  constructor() {
    super('Idempotency key was already used with different transfer parameters');
    this.name = 'IdempotencyConflictError';
  }
}

function assertMatchesRequest(existing, { fromAccountId, toAccountId, amountCents }) {
  if (
    Number(existing.from_account_id) !== fromAccountId ||
    Number(existing.to_account_id) !== toAccountId ||
    Number(existing.amount_cents) !== amountCents
  ) {
    throw new IdempotencyConflictError();
  }
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

export async function transferFunds(
  pool,
  { fromAccountId, toAccountId, amountCents, idempotencyKey },
  { maxDeadlockRetries = 4 } = {}
) {
  if (!Number.isSafeInteger(fromAccountId) || fromAccountId <= 0) {
    throw new RangeError('fromAccountId must be a positive integer');
  }
  if (!Number.isSafeInteger(toAccountId) || toAccountId <= 0) {
    throw new RangeError('toAccountId must be a positive integer');
  }
  if (fromAccountId === toAccountId) {
    throw new RangeError('Cannot transfer funds to the same account');
  }
  if (!Number.isSafeInteger(amountCents) || amountCents <= 0) {
    throw new RangeError('amountCents must be a positive integer');
  }
  if (typeof idempotencyKey !== 'string' || idempotencyKey.trim().length < 8) {
    throw new RangeError('idempotencyKey must be a string of at least 8 characters');
  }

  // Deterministic lock order prevents A->B vs B->A circular deadlocks
  const [firstId, secondId] =
    fromAccountId < toAccountId ? [fromAccountId, toAccountId] : [toAccountId, fromAccountId];

  for (let attempt = 0; attempt <= maxDeadlockRetries; attempt++) {
    const conn = await pool.getConnection();
    let txActive = false;

    try {
      await conn.beginTransaction();
      txActive = true;

      // Fast path: return previously completed transfer on client retry
      const [existingRows] = await conn.execute(
        `SELECT id, from_account_id, to_account_id, amount_cents
         FROM transfers
         WHERE idempotency_key = ?
         LIMIT 1`,
        [idempotencyKey]
      );

      if (existingRows.length > 0) {
        await conn.rollback();
        txActive = false;
        assertMatchesRequest(existingRows[0], { fromAccountId, toAccountId, amountCents });
        return { transferId: Number(existingRows[0].id), idempotentReplay: true };
      }

      // Lock both accounts in ascending primary-key order
      const [accountRows] = await conn.execute(
        `SELECT id, balance_cents
         FROM accounts
         WHERE id IN (?, ?)
         ORDER BY id ASC
         FOR UPDATE`,
        [firstId, secondId]
      );

      if (accountRows.length !== 2) {
        throw new Error('One or both accounts do not exist');
      }

      const fromRow = accountRows.find((r) => Number(r.id) === fromAccountId);
      if (BigInt(fromRow.balance_cents) < BigInt(amountCents)) {
        throw new InsufficientFundsError();
      }

      const [insertResult] = await conn.execute(
        `INSERT INTO transfers (idempotency_key, from_account_id, to_account_id, amount_cents)
         VALUES (?, ?, ?, ?)`,
        [idempotencyKey, fromAccountId, toAccountId, amountCents]
      );

      await conn.execute(
        `UPDATE accounts SET balance_cents = balance_cents - ? WHERE id = ?`,
        [amountCents, fromAccountId]
      );

      await conn.execute(
        `UPDATE accounts SET balance_cents = balance_cents + ? WHERE id = ?`,
        [amountCents, toAccountId]
      );

      await conn.commit();
      txActive = false;

      return { transferId: Number(insertResult.insertId), idempotentReplay: false };
    } catch (err) {
      if (txActive) {
        await conn.rollback().catch(() => {});
      }

      // Simultaneous duplicate retry collided on UNIQUE(idempotency_key)
      if (err?.errno === MYSQL_ERR_DUP_ENTRY) {
        const [rows] = await pool.execute(
          `SELECT id, from_account_id, to_account_id, amount_cents
           FROM transfers
           WHERE idempotency_key = ?
           LIMIT 1`,
          [idempotencyKey]
        );
        if (rows.length > 0) {
          assertMatchesRequest(rows[0], { fromAccountId, toAccountId, amountCents });
          return { transferId: Number(rows[0].id), idempotentReplay: true };
        }
      }

      const isTransientLockError =
        err?.errno === MYSQL_ERR_LOCK_DEADLOCK || err?.errno === MYSQL_ERR_LOCK_WAIT_TIMEOUT;

      if (isTransientLockError && attempt < maxDeadlockRetries) {
        const backoffMs = Math.floor(Math.random() * (40 * 2 ** attempt)) + 15;
        await sleep(backoffMs);
        continue;
      }

      throw err;
    } finally {
      // Guaranteed connection return to the pool on every path
      conn.release();
    }
  }
}
```

### Financial Safeguards Verified
- **Zero floating-point drift**: Uses strictly validated integer cents and `BigInt` balance comparison.
- **No A→B / B→A deadlocks**: Locks both accounts via `ORDER BY id ASC FOR UPDATE`.
- **Race-proof idempotency**: Handles both sequential retries and millisecond-simultaneous retries via `UNIQUE(idempotency_key)`, rejecting mismatched parameters with `IdempotencyConflictError`.""",
    ),
    CodingExample(
        id="node-006",
        domain="Node.js",
        task_type="security_audit",
        difficulty="master",
        subtopics=["SSRF", "DNS-rebinding", "HTTP-client", "circuit-breaker", "AbortSignal"],
        eval_split=True,
        user_prompt=(
            "We need a Node.js backend service that fetches user-supplied webhook/avatar URLs. "
            "Write a hardened outbound HTTP fetch wrapper that defends against SSRF (including "
            "private IPs, cloud metadata `169.254.169.254`, IPv6-mapped IPv4 bypasses, HTTP "
            "redirect bypasses, and DNS rebinding), enforces per-request timeouts, and bounds "
            "downloaded response bytes to prevent memory exhaustion."
        ),
        thinking=r"""1. Deconstruct ALL SSRF Attack Vectors & Bypass Techniques:
Attackers bypass naive URL checks (`if (url.includes('localhost'))`) in at least **7 classic ways**:
1. **Non-HTTP(S) schemes**: `file:///etc/passwd`, `gopher://`, `data:`, `ftp://`.
   Fix: Strictly allow ONLY `https:` (or `http:` + `https:` if explicitly permitted).
2. **Alternative IP encodings**: Decimal IP (`http://2130706433/`), octal (`http://0177.0.0.1/`), hex (`http://0x7f000001/`), shorthand (`http://127.1/`), IPv6 loopback (`http://[::1]/`), **IPv4-mapped IPv6** (`http://[::ffff:127.0.0.1]/` or `http://[::ffff:169.254.169.254]/` or hex form `::ffff:7f00:1`)!
   Fix: Never regex the hostname string—**resolve DNS to actual IP addresses** and validate the canonical IP bytes against comprehensive private/reserved CIDR ranges (loopback `127.0.0.0/8`, RFC1918 `10/8`, `172.16/12`, `192.168/16`, link-local/cloud metadata `169.254/16`, CGNAT `100.64/10`, `0.0.0.0/8`, multicast/reserved `224/4`+`240/4`, IPv6 `::`, `::1`, `fc00::/7` ULA, `fe80::/10` link-local, `ff00::/8` multicast, AND extract/validate embedded IPv4 inside `::ffff:0:0/96`!).
3. **DNS Rebinding (TOCTOU Attack!)**:
   If you call `dns.lookup(hostname)` first, verify it's public, and THEN call `fetch(url)` normally: `fetch` resolves DNS a **SECOND time**! An attacker's DNS server returns `93.184.216.34` on lookup #1 and `169.254.169.254` (TTL 0) on lookup #2!
   Fix: Use Node's `node:http` / `node:https` with a **custom `lookup` function** passed to `http.request` / `https.request`! When the socket connects, Node invokes OUR `lookup` callback ONCE, we validate EVERY returned IP (using `dns.lookup(..., { all: true })` and rejecting if ANY resolved IP is private/blocked), and pass that exact validated IP straight to the TCP socket (while preserving the original `Host` header and TLS `servername` SNI for HTTPS certificate validation!). Zero TOCTOU window!
4. **HTTP 301/302/307/308 Redirect Bypass**:
   `https://attacker.com/avatar.png` resolves to a public IP, then returns `302 Location: http://169.254.169.254/latest/meta-data/`!
   Fix: Handle redirects **manually** (max e.g. 3 hops), re-running the full URL scheme + DNS + IP validation on EVERY redirect target! (And strip `Authorization`/`Cookie` headers across redirects!)
5. **Response Body OOM Bomb (or Gzip Bomb)**:
   A malicious server streams 10GB of zeros or declares no `Content-Length`!
   Fix: Enforce `maxResponseBytes` while reading chunks AND immediately call `req.destroy()` the moment `totalBytes > maxResponseBytes`!
6. **Slow/Hanging Socket Timeout**:
   Enforce an overall deadline across all redirects (using `AbortController` / `setTimeout`) so an attacker can't chain 3 slow redirects to multiply timeouts!
7. **Port Restriction**:
   Restrict outbound ports to standard `80` / `443` (blocking Redis `6379`, Postgres `5432`, SSH `22`, internal admin ports!).

2. Double-Check IPv4 & IPv6 Parsing Logic:
- `net.isIP(ip)` returns `4` for IPv4, `6` for IPv6, `0` otherwise.
- For IPv4 (`a.b.c.d`): convert to 4 octets `[a, b, c, d]`:
  - `a === 0` (`0.0.0.0/8`)
  - `a === 10` (`10.0.0.0/8`)
  - `a === 100 && b >= 64 && b <= 127` (`100.64.0.0/10` CGNAT)
  - `a === 127` (`127.0.0.0/8` loopback)
  - `a === 169 && b === 254` (`169.254.0.0/16` link-local / AWS+GCP+Azure metadata!)
  - `a === 172 && b >= 16 && b <= 31` (`172.16.0.0/12`)
  - `a === 192 && b === 168` (`192.168.0.0/16`)
  - `a === 192 && b === 0 && (c === 0 || c === 2)` (IETF protocol / TEST-NET-1)
  - `a === 198 && (b === 18 || b === 19)` (benchmarking `198.18.0.0/15`)
  - `a >= 224` (multicast + reserved + broadcast `255.255.255.255`)
- For IPv6: expand full 8 groups of 16-bit hex integers (`expandIpv6`) so EVERY compressed/mixed form (`::1`, `::ffff:127.0.0.1`, `::ffff:7f00:1`, `0:0:0:0:0:ffff:a9fe:a9fe`, `fe80::1`, `fc00::1`, `fd12::1`, `64:ff9b::/96` NAT64!) is caught cleanly!
  - Let's verify `expandIpv6`:
    - Handle embedded dotted IPv4 at end (e.g. `::ffff:169.254.169.254` -> convert last 4 octets into two 16-bit hex groups `a9fe:a9fe`!).
    - Expand `::` into exact missing `0` groups to get 8 `uint16` numbers!
    - Check:
      - Unspecified `::` (all 0) & Loopback `::1` (first 7 are 0, last is 1)
      - IPv4-mapped `::ffff:0:0/96` (`g[0..4]==0 && g[5]==0xffff`) -> extract IPv4 octets from `g[6], g[7]` and run `isBlockedIpv4`!
      - NAT64 `64:ff9b::/96` (`g[0]==0x0064 && g[1]==0xff9b && g[2..5]==0`) -> extract IPv4 and check!
      - Unique Local `fc00::/7` (`(g[0] & 0xfe00) === 0xfc00`)
      - Link-Local `fe80::/10` (`(g[0] & 0xffc0) === 0xfe80`)
      - Site-Local deprecated `fec0::/10` (`(g[0] & 0xffc0) === 0xfec0`)
      - Multicast `ff00::/8` (`(g[0] & 0xff00) === 0xff00`)
      - Documentation `2001:db8::/32` (`g[0] === 0x2001 && g[1] === 0x0db8`)

3. Mental Dry-Run:
- `http://[::ffff:169.254.169.254]/` -> `expandIpv6` converts to `[0,0,0,0,0,0xffff,0xa9fe,0xa9fe]` -> extracts `169.254.169.254` -> BLOCKED!
- `https://evil.com/redir` -> resolves to public IP -> returns `302 Location: http://127.0.0.1:8080/admin` -> redirect loop validates target -> blocked on both port `8080` and loopback IP!
- DNS rebinding -> custom `lookup` validates the exact IP handed straight to `net.Socket.connect()`, with TLS `servername` preserving cert verification!
- 50MB response -> aborts as soon as bytes exceed `maxResponseBytes` (e.g., 2MB).""",
        answer=r"""Defending against SSRF in Node.js requires eliminating **DNS rebinding (TOCTOU)** by validating DNS results inside the socket's `lookup` hook itself, parsing canonical IPv4/IPv6 bytes (including IPv4-mapped IPv6 addresses like `::ffff:169.254.169.254`), re-validating every HTTP redirect hop, restricting schemes/ports, and capping downloaded bytes.

```js
import dns from 'node:dns/promises';
import http from 'node:http';
import https from 'node:https';
import net from 'node:net';

const ALLOWED_PROTOCOLS = new Set(['https:', 'http:']);
const ALLOWED_PORTS = new Set(['', '80', '443']);

function isBlockedIpv4Octets(a, b, c, _d) {
  return (
    a === 0 || // 0.0.0.0/8 ("this network")
    a === 10 || // 10.0.0.0/8 RFC1918
    (a === 100 && b >= 64 && b <= 127) || // 100.64.0.0/10 CGNAT
    a === 127 || // 127.0.0.0/8 loopback
    (a === 169 && b === 254) || // 169.254.0.0/16 link-local & cloud metadata
    (a === 172 && b >= 16 && b <= 31) || // 172.16.0.0/12 RFC1918
    (a === 192 && b === 168) || // 192.168.0.0/16 RFC1918
    (a === 192 && b === 0 && (c === 0 || c === 2)) || // IETF / TEST-NET-1
    (a === 198 && (b === 18 || b === 19)) || // Benchmarking
    a >= 224 // Multicast, reserved, broadcast
  );
}

function expandIpv6(ip) {
  // Strip zone index if present (e.g., fe80::1%eth0)
  const clean = ip.split('%')[0].toLowerCase();
  let normalized = clean;

  // Convert trailing embedded IPv4 (e.g., ::ffff:169.254.169.254) into two hex groups
  const lastColon = normalized.lastIndexOf(':');
  if (lastColon !== -1 && normalized.slice(lastColon + 1).includes('.')) {
    const v4Parts = normalized.slice(lastColon + 1).split('.').map(Number);
    if (v4Parts.length !== 4 || v4Parts.some((n) => !Number.isInteger(n) || n < 0 || n > 255)) {
      return null;
    }
    const hi = ((v4Parts[0] << 8) | v4Parts[1]).toString(16);
    const lo = ((v4Parts[2] << 8) | v4Parts[3]).toString(16);
    normalized = `${normalized.slice(0, lastColon)}:${hi}:${lo}`;
  }

  const halves = normalized.split('::');
  if (halves.length > 2) return null;

  const left = halves[0] ? halves[0].split(':') : [];
  const right = halves.length === 2 && halves[1] ? halves[1].split(':') : [];
  const missing = 8 - (left.length + right.length);
  if (missing < 0 || (halves.length === 1 && missing !== 0)) return null;

  const groups = [...left, ...Array(missing).fill('0'), ...right].map((g) => parseInt(g, 16));
  if (groups.length !== 8 || groups.some((n) => Number.isNaN(n) || n < 0 || n > 0xffff)) {
    return null;
  }
  return groups;
}

export function isBlockedIp(ip) {
  const family = net.isIP(ip);
  if (family === 4) {
    const [a, b, c, d] = ip.split('.').map(Number);
    return isBlockedIpv4Octets(a, b, c, d);
  }
  if (family === 6) {
    const g = expandIpv6(ip);
    if (!g) return true; // Fail closed on unparseable IP

    const allZeroPrefix7 = g.slice(0, 7).every((x) => x === 0);
    if (allZeroPrefix7 && (g[7] === 0 || g[7] === 1)) return true; // :: and ::1

    // IPv4-mapped (::ffff:0:0/96) and NAT64 (64:ff9b::/96)
    const isV4Mapped = g.slice(0, 5).every((x) => x === 0) && g[5] === 0xffff;
    const isNat64 = g[0] === 0x0064 && g[1] === 0xff9b && g.slice(2, 6).every((x) => x === 0);
    if (isV4Mapped || isNat64) {
      return isBlockedIpv4Octets(g[6] >> 8, g[6] & 0xff, g[7] >> 8, g[7] & 0xff);
    }

    if ((g[0] & 0xfe00) === 0xfc00) return true; // fc00::/7 Unique Local
    if ((g[0] & 0xffc0) === 0xfe80) return true; // fe80::/10 Link-Local
    if ((g[0] & 0xffc0) === 0xfec0) return true; // fec0::/10 Site-Local
    if ((g[0] & 0xff00) === 0xff00) return true; // ff00::/8 Multicast
    if (g[0] === 0x2001 && g[1] === 0x0db8) return true; // Documentation
    return false;
  }
  return true; // Not a valid IP -> fail closed
}

/**
 * Custom socket DNS lookup that eliminates DNS-rebinding TOCTOU windows.
 */
function safeLookup(hostname, options, callback) {
  const cb = typeof options === 'function' ? options : callback;
  const wantAll = typeof options === 'object' && options !== null && Boolean(options.all);

  dns
    .lookup(hostname, { all: true, verbatim: true })
    .then((records) => {
      if (records.length === 0) {
        throw new Error(`DNS returned no records for ${hostname}`);
      }
      for (const rec of records) {
        if (isBlockedIp(rec.address)) {
          throw new Error(`SSRF blocked: ${hostname} resolved to restricted IP ${rec.address}`);
        }
      }
      if (wantAll) {
        cb(null, records);
      } else {
        cb(null, records[0].address, records[0].family);
      }
    })
    .catch((err) => cb(err));
}

function singleRequest(parsedUrl, { timeoutMs, maxResponseBytes }) {
  return new Promise((resolve, reject) => {
    const client = parsedUrl.protocol === 'https:' ? https : http;
    let settled = false;

    const done = (fn, value) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      fn(value);
    };

    const req = client.request(
      parsedUrl,
      {
        method: 'GET',
        lookup: safeLookup,
        // Preserve SNI for HTTPS certificate verification
        servername: parsedUrl.protocol === 'https:' ? parsedUrl.hostname : undefined,
        headers: { 'User-Agent': 'HardenedFetcher/1.0' },
      },
      (res) => {
        const status = res.statusCode ?? 0;
        if (status >= 300 && status < 400 && res.headers.location) {
          res.resume(); // Drain redirect body to release socket
          return done(resolve, { redirectLocation: res.headers.location, status });
        }

        const chunks = [];
        let totalBytes = 0;

        res.on('data', (chunk) => {
          totalBytes += chunk.length;
          if (totalBytes > maxResponseBytes) {
            req.destroy();
            done(reject, new Error(`Response exceeded maxResponseBytes (${maxResponseBytes})`));
            return;
          }
          chunks.push(chunk);
        });

        res.on('end', () => {
          done(resolve, {
            status,
            headers: res.headers,
            body: Buffer.concat(chunks, totalBytes),
          });
        });

        res.on('error', (err) => done(reject, err));
      }
    );

    const timer = setTimeout(() => {
      req.destroy();
      done(reject, new Error(`Request timed out after ${timeoutMs}ms`));
    }, timeoutMs);

    req.on('error', (err) => done(reject, err));
    req.end();
  });
}

/**
 * Fetches an untrusted user URL with full SSRF, redirect, timeout, and size protection.
 */
export async function safeFetchUrl(
  rawUrl,
  { maxRedirects = 3, timeoutMs = 5_000, maxResponseBytes = 2 * 1024 * 1024 } = {}
) {
  const deadline = Date.now() + timeoutMs;
  let currentUrl = new URL(rawUrl);

  for (let hop = 0; hop <= maxRedirects; hop++) {
    if (!ALLOWED_PROTOCOLS.has(currentUrl.protocol)) {
      throw new Error(`Disallowed URL scheme: ${currentUrl.protocol}`);
    }
    if (!ALLOWED_PORTS.has(currentUrl.port)) {
      throw new Error(`Disallowed port: ${currentUrl.port}`);
    }
    if (currentUrl.username || currentUrl.password) {
      throw new Error('Credentials in URL are not allowed');
    }

    const remainingMs = deadline - Date.now();
    if (remainingMs <= 0) {
      throw new Error('Overall fetch deadline exceeded');
    }

    const result = await singleRequest(currentUrl, {
      timeoutMs: remainingMs,
      maxResponseBytes,
    });

    if (result.redirectLocation) {
      if (hop === maxRedirects) {
        throw new Error(`Exceeded maximum redirects (${maxRedirects})`);
      }
      currentUrl = new URL(result.redirectLocation, currentUrl);
      continue;
    }

    return result;
  }
}
```

### Attack Vectors Neutralized
- **DNS Rebinding**: `safeLookup` validates the exact IP returned to the TCP socket in a single resolution step.
- **IPv4-mapped IPv6 & Encodings**: Canonical IP expansion catches `::ffff:169.254.169.254`, `::1`, NAT64 `64:ff9b::`, decimal/octal IPv4s, and cloud metadata ranges.
- **Redirect & Memory Attacks**: Every redirect hop is re-validated against an overall shared deadline, and bodies larger than `maxResponseBytes` abort the socket immediately.""",
    ),
]
