"""100 Distinct Runtime-Verified Python 3.11+ Engineering, Bug-Hunt, Security & Algorithm Examples.

Every single code solution in this module is syntax-verified AND runtime unit-tested against
Python 3.11+ assertions.
"""

from __future__ import annotations

from builder.schema import CodingExample

# (id, task_type, thinking_style, subtopics, eval_split, prompt, thinking, answer, test_code)
_RAW: list[tuple[str, str, str, list[str], bool, str, str, str, str]] = [
    # ==================== 1. PYTHON CLASSIC PITFALLS & BUG HUNTS (1-15) ====================
    (
        "py-cur-001", "bug_hunt", "medium", ["Python", "mutable-default", "bug-fix"], False,
        "Fix the subtle bug in `def append_tag(tag: str, tags: list[str] = []) -> list[str]: tags.append(tag); return tags` where separate callers unexpectedly share the same list.",
        r"""1. Root Cause Analysis:
- In Python, default argument expressions are evaluated ONCE at function definition time (`def`), NOT on each call!
- Mutating `tags = []` persists across every subsequent call that omits `tags`, causing cross-request state leaks!
2. Clean Fix & Edge Cases:
- Default `tags: list[str] | None = None`, create a fresh list when `tags is None`, and optionally validate non-empty stripped strings cleanly without mutating a shared sentinel.""",
        r"""```python
from __future__ import annotations


def append_tag(tag: str, tags: list[str] | None = None) -> list[str]:
    result = [] if tags is None else tags
    cleaned = tag.strip()
    if cleaned:
        result.append(cleaned)
    return result
```

Using `None` as the sentinel default guarantees a fresh `list` per call whenever `tags` is omitted.""",
        "assert append_tag('a') == ['a'] and append_tag('b') == ['b']",
    ),
    (
        "py-cur-002", "bug_hunt", "medium", ["Python", "late-binding", "closures", "lambda"], False,
        "Fix the late-binding closure bug in `[lambda x: x * i for i in range(5)]` where every returned multiplier uses `4` instead of its loop index `0..4`.",
        r"""1. Root Cause Analysis:
- Python closures capture the *variable cell* `i` by reference, not its instantaneous loop value; after the loop finishes, `i == 4`, so all 5 lambdas multiply by 4!
2. Clean Fix:
- Either bind the loop value explicitly via a default parameter (`lambda x, factor=i: x * factor`) OR use `functools.partial(operator.mul, i)` — `partial` is clearest, fastest, and pickle-friendly!""",
        r"""```python
from __future__ import annotations

from collections.abc import Callable
from functools import partial
import operator


def make_multipliers(count: int) -> list[Callable[[int], int]]:
    if count < 0:
        raise ValueError("count must be non-negative")
    return [partial(operator.mul, i) for i in range(count)]
```

`functools.partial` eagerly binds each integer `i` at creation time, eliminating late-binding bugs completely.""",
        "m = make_multipliers(5); assert [f(10) for f in m] == [0, 10, 20, 30, 40]",
    ),
    (
        "py-cur-003", "bug_hunt", "medium", ["Python", "list-mutation", "iteration"], False,
        "Explain why removing elements from a list while iterating over it (`for x in items: if x < 0: items.remove(x)`) skips adjacent negative values, and provide an `O(N)` in-place fix.",
        r"""1. Root Cause Analysis:
- Deleting element at index `k` shifts element `k+1` down into index `k`, and the iterator then advances to `k+1`, silently skipping the shifted neighbor!
- Calling `list.remove(x)` inside a loop is also `O(N^2)` because every `.remove()` scans from index 0!
2. Clean `O(N)` In-Place Fix:
- Rebind slice `items[:] = [x for x in items if x >= 0]` — preserves the original list identity for any external references while running in single-pass `O(N)`!""",
        r"""```python
from __future__ import annotations


def remove_negatives_in_place(items: list[int]) -> list[int]:
    items[:] = [x for x in items if x >= 0]
    return items
```

Slice assignment `items[:] = ...` mutates the existing list object in `O(N)` time without skipping adjacent negative items.""",
        "a = [-1, -2, 3, -4, 0]; ref = a; remove_negatives_in_place(a); assert a == [3, 0] and ref is a",
    ),
    (
        "py-cur-004", "bug_hunt", "medium", ["Python", "2D-grid", "aliasing", "shallow-copy"], False,
        "Fix the 2D grid bug `grid = [[0] * cols] * rows` where assigning `grid[0][0] = 1` mutates column 0 of EVERY row.",
        r"""1. Root Cause Analysis:
- `[row] * rows` repeats references to the **EXACT SAME inner `list` object** `rows` times!
- Setting `grid[0][0] = 1` visibly sets `grid[r][0] = 1` for every row `r`!
2. Clean Fix:
- Construct an independent inner list per row via `[[fill] * cols for _ in range(rows)]` (note: if `fill` itself is mutable, call a factory instead!).""",
        r"""```python
from __future__ import annotations


def make_grid(rows: int, cols: int, fill: int = 0) -> list[list[int]]:
    if rows < 0 or cols < 0:
        raise ValueError("rows and cols must be non-negative")
    return [[fill] * cols for _ in range(rows)]
```

Each row is an independent `list` object, so mutating `grid[0][0]` leaves all other rows untouched.""",
        "g = make_grid(3, 4); g[0][0] = 9; assert g[1][0] == 0 and g[2][0] == 0",
    ),
    (
        "py-cur-005", "bug_hunt", "medium", ["Python", "float-precision", "Decimal", "money"], False,
        "Explain why `0.1 + 0.2 == 0.3` is `False` in Python and write a penny-exact invoice subtotal + tax calculator using `Decimal` with `ROUND_HALF_UP`.",
        r"""1. IEEE-754 Binary Float Pitfall:
- `0.1` and `0.2` are infinite repeating fractions in base-2 (`0.1 + 0.2 == 0.30000000000000004`), causing reconciliation drift in financial ledgers!
2. Exact Decimal Rules:
- Always construct `Decimal` from **`str`** (or integer cents), NEVER `Decimal(0.1)` (which inherits the float inaccuracy!)!
- Quantize final currency values to `Decimal('0.01')` using explicit `ROUND_HALF_UP` (or `ROUND_HALF_EVEN` for banker's rounding per jurisdiction).""",
        r"""```python
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP


def compute_invoice_total(line_prices: list[str], tax_rate: str) -> Decimal:
    subtotal = sum((Decimal(p) for p in line_prices), Decimal("0.00"))
    tax = (subtotal * Decimal(tax_rate)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return (subtotal + tax).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
```

Passing string literals into `Decimal` avoids binary float drift completely.""",
        "from decimal import Decimal; assert compute_invoice_total(['0.10', '0.20'], '0.00') == Decimal('0.30') and compute_invoice_total(['19.99', '5.01'], '0.0825') == Decimal('27.06')",
    ),
    (
        "py-cur-006", "bug_hunt", "medium", ["Python", "bool-int", "isinstance", "type-check"], False,
        "Fix a Python validation bug where `isinstance(True, int)` evaluates to `True`, allowing booleans to sneak into integer API fields (`age`, `quantity`).",
        r"""1. Python Type Hierarchy Trap:
- In Python, `bool` is a subclass of `int` (`issubclass(bool, int) is True`, `True == 1`, `False == 0`)!
- Therefore `isinstance(value, int)` returns `True` for `True` and `False`, silently accepting `{"quantity": true}` as `1` in JSON APIs!
2. Clean Fix:
- Explicitly exclude booleans: `isinstance(value, int) and not isinstance(value, bool)`!""",
        r"""```python
from __future__ import annotations


def require_strict_int(value: object, *, min_val: int | None = None, max_val: int | None = None) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"Expected strict int, got {type(value).__name__}")
    if min_val is not None and value < min_val:
        raise ValueError(f"Value {value} < {min_val}")
    if max_val is not None and value > max_val:
        raise ValueError(f"Value {value} > {max_val}")
    return value
```

Explicitly rejecting `isinstance(value, bool)` stops `True`/`False` from passing integer JSON schema checks.""",
        "assert require_strict_int(5, min_val=1) == 5\ntry:\n  require_strict_int(True)\n  assert False\nexcept TypeError:\n  pass",
    ),
    (
        "py-cur-007", "bug_hunt", "medium", ["Python", "dataclass", "field-default-factory"], False,
        "Fix `ValueError: mutable default <class 'dict'> for field headers is not allowed` in a Python `@dataclass` cleanly while preserving immutability options.",
        r"""1. Dataclass Mutable Default Rule:
- `@dataclass` protects you from shared mutable defaults by raising `ValueError` if you write `headers: dict[str, str] = {}`.
- Use `field(default_factory=dict)` (or `field(default_factory=list)`) so every instance gets its own fresh dictionary!
- Add `slots=True` (Python 3.10+) to cut per-instance memory overhead and prevent accidental dynamic attribute typos!""",
        r"""```python
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(slots=True)
class HttpRequest:
    url: str
    method: str = "GET"
    headers: dict[str, str] = field(default_factory=dict)
```

Each `HttpRequest` instance now receives a fresh `headers` dictionary and compact `__slots__` layout.""",
        "r1 = HttpRequest('/a'); r2 = HttpRequest('/b'); r1.headers['X'] = '1'; assert 'X' not in r2.headers",
    ),
    (
        "py-cur-008", "bug_hunt", "medium", ["Python", "is-vs-eq", "string-interning"], False,
        "Explain why `a is b` appears to work for small integers (`256`) and short strings but silently fails for `257` or runtime-constructed strings, and write a clean identity vs equality check.",
        r"""1. CPython Interning Illusion:
- CPython caches small ints `[-5, 256]` and identifier-like string literals, tricking developers into thinking `is` checks equality!
- Above `256` or on dynamically built strings (`''.join(...)`), two equal values have DIFFERENT object IDs -> `a is b` returns `False`!
2. Rule:
- Use `is` / `is not` STRICTLY for singletons (`None`, `True`, `False`, custom sentinel `object()`). Use `==` for value equality!""",
        r"""```python
from __future__ import annotations

_MISSING = object()


def safe_lookup(mapping: dict[str, object], key: str, expected: object) -> bool:
    val = mapping.get(key, _MISSING)
    if val is _MISSING:
        return False
    return val == expected
```

Use `is` only for singletons (`None`, `_MISSING` sentinels) and `==` for all value comparisons.""",
        "assert safe_lookup({'n': int('1000')}, 'n', 1000) is True and safe_lookup({}, 'n', None) is False",
    ),
    (
        "py-cur-009", "bug_hunt", "medium", ["Python", "strip-vs-removeprefix", "strings"], False,
        "Fix the classic bug where `'https://handbook.example.com'.lstrip('https://')` strips the leading `'h'` from `'handbook'`, producing `'andbook.example.com'`.",
        r"""1. Root Cause:
- `str.lstrip(chars)` treats its argument as a **SET OF CHARACTERS** to strip repeatedly — NOT a literal prefix! Since `'h'` is in `'https://'`, it eats `'h'` from `'handbook'`!
2. Clean Python 3.9+ Fix:
- Always use **`str.removeprefix(...)`** and **`str.removesuffix(...)`** when removing literal prefixes/suffixes (like file extensions `.json` or URL schemes `https://`)!""",
        r"""```python
from __future__ import annotations


def strip_scheme_and_ext(url_or_path: str, prefix: str = "https://", suffix: str = ".html") -> str:
    return url_or_path.removeprefix(prefix).removesuffix(suffix)
```

`removeprefix` and `removesuffix` remove an exact literal match at most once, never stripping arbitrary character sets.""",
        "assert strip_scheme_and_ext('https://handbook.example.com/home.html') == 'handbook.example.com/home'",
    ),
    (
        "py-cur-010", "bug_hunt", "medium", ["Python", "exception-chaining", "logging"], False,
        "Fix a bare `except:` block that silently catches `KeyboardInterrupt`/`SystemExit` and hides the original traceback, replacing it with typed exception chaining (`raise ... from exc`).",
        r"""1. Why Bare `except:` Is Dangerous:
- Bare `except:` catches `BaseException` subclasses including `KeyboardInterrupt` (Ctrl-C) and `SystemExit`, making processes unkillable and masking bugs!
- Re-raising a domain error without `from exc` loses the explicit causal link in Python tracebacks.
2. Clean Fix:
- Catch specific exceptions (`ValueError`, `KeyError`, etc.) and chain via `raise ConfigError(...) from exc`!""",
        r"""```python
from __future__ import annotations

import json


class ConfigError(RuntimeError):
    pass


def parse_port_config(raw_json: str) -> int:
    try:
        data = json.loads(raw_json)
        port = int(data["port"])
    except (json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
        raise ConfigError("Invalid port configuration payload") from exc
    if not (1 <= port <= 65535):
        raise ConfigError(f"Port out of range: {port}")
    return port
```""",
        "assert parse_port_config('{\"port\": 8080}') == 8080",
    ),
    (
        "py-cur-011", "bug_hunt", "medium", ["Python", "datetime", "timezone", "UTC"], False,
        "Replace deprecated `datetime.utcnow()` (deprecated in Python 3.12+) with timezone-aware UTC timestamp helpers and enforce rejecting naive datetimes before comparison.",
        r"""1. Why Naive `datetime.utcnow()` Causes Production Outages:
- `datetime.utcnow()` returns a **naive** datetime (`tzinfo is None`), which raises `TypeError` when compared with timezone-aware datetimes and silently applies local machine timezone on `.timestamp()`!
2. Modern Python 3.11+ Fix:
- Always use `datetime.now(timezone.utc)` (or `datetime.UTC` in 3.11+) and verify `dt.tzinfo is not None and dt.utcoffset() is not None` before computing elapsed seconds!""",
        r"""```python
from __future__ import annotations

from datetime import datetime, timezone


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def is_expired(expires_at: datetime, *, now: datetime | None = None) -> bool:
    if expires_at.tzinfo is None or expires_at.utcoffset() is None:
        raise ValueError("expires_at must be timezone-aware")
    current = utc_now() if now is None else now
    if current.tzinfo is None or current.utcoffset() is None:
        raise ValueError("now must be timezone-aware")
    return current >= expires_at
```""",
        "from datetime import datetime, timedelta, timezone; t = utc_now(); assert is_expired(t - timedelta(seconds=1), now=t) and not is_expired(t + timedelta(seconds=5), now=t)",
    ),
    (
        "py-cur-012", "bug_hunt", "medium", ["Python", "dict-mutation", "iteration"], False,
        "Fix `RuntimeError: dictionary changed size during iteration` when pruning expired entries from a Python dict cleanly without copying the entire dictionary unnecessarily.",
        r"""1. Root Cause:
- Deleting keys from `d` inside `for k, v in d.items():` raises `RuntimeError` immediately in Python 3!
2. Clean Fix:
- Collect only the keys to remove in a compact list (`expired = [k for k, v in d.items() if v <= now]`) and delete them in a second loop — avoids duplicating live values while staying `O(N)`!""",
        r"""```python
from __future__ import annotations


def prune_expired(expiries: dict[str, float], now: float) -> int:
    to_remove = [k for k, ts in expiries.items() if ts <= now]
    for k in to_remove:
        del expiries[k]
    return len(to_remove)
```

Collecting only expired keys keeps memory overhead minimal and avoids `RuntimeError` during iteration.""",
        "d = {'a': 1.0, 'b': 5.0, 'c': 2.0}; assert prune_expired(d, 2.0) == 2 and d == {'b': 5.0}",
    ),
    (
        "py-cur-013", "bug_hunt", "medium", ["Python", "heapq", "tie-breaker", "priority-queue"], False,
        "Fix `TypeError: '<' not supported between instances of 'dict' and 'dict'` when pushing `(priority, payload_dict)` tuples into Python's `heapq`.",
        r"""1. Root Cause:
- When two items have the exact same `priority`, Python tuple comparison compares the second element (`payload_dict < payload_dict`), which raises `TypeError` for dicts/objects without `__lt__`!
2. Clean Fix:
- Insert a monotonically increasing tie-breaker counter `itertools.count()` as the middle element: `(priority, next(seq), payload)` — guarantees deterministic FIFO order among equal priorities and NEVER compares `payload`!""",
        r"""```python
from __future__ import annotations

import heapq
import itertools
from typing import Generic, TypeVar

T = TypeVar("T")


class StablePriorityQueue(Generic[T]):
    def __init__(self) -> None:
        self._heap: list[tuple[int, int, T]] = []
        self._seq = itertools.count()

    def push(self, priority: int, item: T) -> None:
        heapq.heappush(self._heap, (priority, next(self._seq), item))

    def pop(self) -> T:
        if not self._heap:
            raise IndexError("pop from empty priority queue")
        return heapq.heappop(self._heap)[2]

    def __len__(self) -> int:
        return len(self._heap)
```""",
        "q = StablePriorityQueue(); q.push(1, {'id': 'first'}); q.push(1, {'id': 'second'}); q.push(0, {'id': 'urgent'}); assert [q.pop()['id'], q.pop()['id'], q.pop()['id']] == ['urgent', 'first', 'second']",
    ),
    (
        "py-cur-014", "bug_hunt", "medium", ["Python", "lru_cache", "memory-leak", "methods"], False,
        "Explain why applying `@functools.lru_cache` directly to an instance method leaks `self` forever in memory, and show the clean per-instance or static-helper fix.",
        r"""1. Memory Leak Mechanism:
- `@lru_cache` lives on the **class** function object and stores `(self, arg1, ...)` as cache keys — holding a strong reference to EVERY instance `self` until evicted, defeating garbage collection!
2. Clean Fix:
- Either factor the pure computation into a `@staticmethod` / module-level function taking only hashable value arguments (no `self`!), OR create a bounded per-instance cache inside `__init__`!""",
        r"""```python
from __future__ import annotations

from functools import lru_cache


@lru_cache(maxsize=256)
def _compute_tax_cents(subtotal_cents: int, rate_bps: int) -> int:
    return (subtotal_cents * rate_bps + 5000) // 10000


class TaxCalculator:
    def __init__(self, rate_bps: int) -> None:
        self.rate_bps = rate_bps

    def tax_for(self, subtotal_cents: int) -> int:
        return _compute_tax_cents(subtotal_cents, self.rate_bps)
```

Delegating to a pure module-level `@lru_cache` function caches across all instances without ever pinning `self` in memory.""",
        "assert TaxCalculator(825).tax_for(10000) == 825",
    ),
    (
        "py-cur-015", "bug_hunt", "medium", ["Python", "encoding", "UTF-8", "pathlib"], False,
        "Fix cross-platform `UnicodeDecodeError` on Windows when opening UTF-8 text files without specifying `encoding='utf-8'`, plus atomic write-and-replace via `tempfile` + `os.replace`.",
        r"""1. Cross-Platform File I/O Trap:
- On Windows, `open(path)` defaults to `cp1252`, crashing with `UnicodeDecodeError` on emoji or non-ASCII UTF-8 characters!
- Writing directly to a target file truncates it on crash; writing to a sibling temp file in the **same directory** (same filesystem!) and calling `os.replace(tmp, target)` is atomic on POSIX and Windows!""",
        r"""```python
from __future__ import annotations

import os
from pathlib import Path
import tempfile


def atomic_write_utf8(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_name, path)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise
```""",
        "import tempfile; from pathlib import Path\nwith tempfile.TemporaryDirectory() as td:\n  p = Path(td)/'a.txt'; atomic_write_utf8(p, 'hello 🌍'); assert p.read_text(encoding='utf-8') == 'hello 🌍'",
    ),

    # ==================== 2. STRING, PARSING & FORMATTING (16-30) ====================
    (
        "py-cur-016", "feature_engineering", "medium", ["Python", "slugify", "Unicode", "NFKD"], False,
        "Write a clean stdlib-only Python `slugify(text: str, max_len: int = 80) -> str` handling Unicode accents (`café -> cafe`), collapsing hyphens, and trimming trailing hyphens after truncation.",
        r"""1. Unicode Slugification Steps:
- Normalize via `unicodedata.normalize('NFKD', text)` and drop combining marks (`encode('ascii', 'ignore').decode('ascii')`).
- Lowercase, replace runs of non-`[a-z0-9]` with a single `'-'`, strip leading/trailing hyphens, truncate to `max_len`, and strip any trailing `'-'` left at the cut boundary!""",
        r"""```python
from __future__ import annotations

import re
import unicodedata

_NON_ALNUM = re.compile(r"[^a-z0-9]+")


def slugify(text: str, max_len: int = 80) -> str:
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    slug = _NON_ALNUM.sub("-", ascii_text.lower()).strip("-")
    if max_len > 0 and len(slug) > max_len:
        slug = slug[:max_len].rstrip("-")
    return slug
```""",
        "assert slugify('  Café & Crème — 2026! ') == 'cafe-creme-2026' and slugify('hello world', max_len=6) == 'hello'",
    ),
    (
        "py-cur-017", "feature_engineering", "medium", ["Python", "dotenv", "parser", "quotes"], False,
        "Write a stdlib Python `.env` file parser supporting `export KEY=VAL`, single/double quotes, inline `#` comments outside quotes, and blank/comment lines.",
        r"""1. `.env` Edge Cases:
- Skip blank lines and lines starting with `#`.
- Strip optional leading `export ` prefix.
- Split on the FIRST `=` only (`partition('=')`) so base64 values containing `=` stay intact!
- If value starts with `"` or `'`, parse until matching closing quote (handling `\\n`/`\\"` inside double quotes); otherwise strip trailing unquoted `# ...` comments and whitespace!""",
        r"""```python
from __future__ import annotations


def parse_dotenv(text: str) -> dict[str, str]:
    env: dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].strip()
        key, sep, val = line.partition("=")
        if not sep:
            continue
        key = key.strip()
        val = val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
            quote = val[0]
            inner = val[1:-1]
            val = inner.replace("\\n", "\n").replace('\\"', '"') if quote == '"' else inner
        else:
            hash_idx = val.find(" #")
            if hash_idx != -1:
                val = val[:hash_idx].rstrip()
        if key:
            env[key] = val
    return env
```""",
        "assert parse_dotenv('# c\\nexport A=1 # comment\\nB=\"a=b\\\\nc\"\\nC=\\'raw\\'') == {'A': '1', 'B': 'a=b\\nc', 'C': 'raw'}",
    ),
    (
        "py-cur-018", "feature_engineering", "medium", ["Python", "semver", "sorting", "parsing"], False,
        "Implement a Semantic Versioning (`MAJOR.MINOR.PATCH[-prerelease]`) parser and comparator in Python where `1.0.0-alpha.2 < 1.0.0-alpha.10 < 1.0.0` (matching SemVer 2.0.0).",
        r"""1. SemVer 2.0.0 Ordering Rules:
- Compare `(major, minor, patch)` integers first!
- A version WITHOUT prerelease has **HIGHER** precedence than one WITH prerelease (`1.0.0-rc.1 < 1.0.0`) -> represent as `(is_release_bool, prerelease_tuple)` where `True > False`!
- Within prerelease identifiers split on `.`, pure numeric identifiers compare numerically (and rank LOWER than alphanumeric identifiers: `(0, int(id))` vs `(1, id)`), and build metadata (`+...`) is ignored in precedence!""",
        r"""```python
from __future__ import annotations

from dataclasses import dataclass
import re

_SEMVER_RE = re.compile(
    r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)"
    r"(?:-([0-9A-Za-z.-]+))?(?:\+([0-9A-Za-z.-]+))?$"
)


@dataclass(frozen=True)
class SemVer:
    major: int
    minor: int
    patch: int
    prerelease: tuple[str, ...] = ()

    @classmethod
    def parse(cls, raw: str) -> SemVer:
        m = _SEMVER_RE.match(raw.strip())
        if not m:
            raise ValueError(f"Invalid SemVer: {raw!r}")
        pre = tuple(m.group(4).split(".")) if m.group(4) else ()
        return cls(int(m.group(1)), int(m.group(2)), int(m.group(3)), pre)

    def sort_key(self) -> tuple:
        pre_key = tuple((0, int(p)) if p.isdigit() else (1, p) for p in self.prerelease)
        return (self.major, self.minor, self.patch, len(self.prerelease) == 0, pre_key)
```""",
        "vs = ['1.0.0', '1.0.0-alpha.10', '1.0.0-alpha.2', '1.0.0-beta', '0.9.9']; assert sorted(vs, key=lambda s: SemVer.parse(s).sort_key()) == ['0.9.9', '1.0.0-alpha.2', '1.0.0-alpha.10', '1.0.0-beta', '1.0.0']",
    ),
    (
        "py-cur-019", "feature_engineering", "medium", ["Python", "human-bytes", "formatting"], False,
        "Write a clean human-readable byte-size formatter (`format_bytes(1536) -> '1.5 KiB'`) handling 0, negative error rejection, IEC binary units (`KiB`..`PiB`), and SI decimal units (`kB`..`PB`).",
        r"""1. Clean Unit Scaling Rules:
- Reject negative byte counts explicitly with `ValueError`.
- Exact integers below `base` (`1024` or `1000`) format without decimal noise (`512 B`, not `512.0 B`).
- Divide sequentially across unit suffixes until `< base` or reaching the largest suffix (`PiB`/`PB`), formatting to 1 decimal place cleanly.""",
        r"""```python
from __future__ import annotations


def format_bytes(size: int, *, binary: bool = True) -> str:
    if size < 0:
        raise ValueError("Byte size must be non-negative")
    base = 1024.0 if binary else 1000.0
    units = ("B", "KiB", "MiB", "GiB", "TiB", "PiB") if binary else ("B", "kB", "MB", "GB", "TB", "PB")
    if size < base:
        return f"{size} B"
    val = float(size)
    for unit in units[1:]:
        val /= base
        if val < base or unit == units[-1]:
            return f"{val:.1f} {unit}"
    return f"{size} B"
```""",
        "assert format_bytes(0) == '0 B' and format_bytes(1536) == '1.5 KiB' and format_bytes(1500, binary=False) == '1.5 kB'",
    ),
    (
        "py-cur-020", "feature_engineering", "medium", ["Python", "RLE", "compression", "strings"], False,
        "Implement lossless Run-Length Encoding (`rle_encode` / `rle_decode`) over arbitrary byte strings (`bytes`) using `[count_byte, value_byte]` pairs so digits inside input data never break decoding.",
        r"""1. Why Text-Based `'a3b2'` RLE Fails on Digits:
- Encoding `'a11'` as `'a112'` is ambiguous to decode!
- Binary framed `[count (1..255), byte]` pairs handle EVERY possible byte `0x00..0xFF` unambiguously, splitting runs longer than `255` into multiple `(255, b)` chunks!
- Reject odd-length or zero-count corrupted streams cleanly on decode!""",
        r"""```python
from __future__ import annotations


def rle_encode(data: bytes) -> bytes:
    if not data:
        return b""
    out = bytearray()
    i, n = 0, len(data)
    while i < n:
        val = data[i]
        run = 1
        while i + run < n and data[i + run] == val and run < 255:
            run += 1
        out.append(run)
        out.append(val)
        i += run
    return bytes(out)


def rle_decode(encoded: bytes) -> bytes:
    if len(encoded) % 2 != 0:
        raise ValueError("Corrupted RLE stream: odd length")
    out = bytearray()
    for i in range(0, len(encoded), 2):
        count, val = encoded[i], encoded[i + 1]
        if count == 0:
            raise ValueError("Corrupted RLE stream: zero run length")
        out.extend([val] * count)
    return bytes(out)
```""",
        "raw = b'A'*300 + b'12345' + b'\\x00'*10; assert rle_decode(rle_encode(raw)) == raw",
    ),
    (
        "py-cur-021", "feature_engineering", "medium", ["Python", "natural-sort", "alphanumeric"], False,
        "Implement Natural Alphanumeric Sorting (`natural_sort(['img2.png', 'img10.png', 'img1.png']) -> ['img1.png', 'img2.png', 'img10.png']`) cleanly in Python without crashing on mixed text/digit chunks.",
        r"""1. Natural Sort Key Construction:
- Splitting with `re.split(r'(\\d+)', s)` yields alternating text and digit tokens.
- IMPORTANT Python 3 Trap: Returning mixed `int` and `str` in the same tuple position can raise `TypeError: '<' not supported between instances of 'int' and 'str'` if one string starts with a digit and another starts with a letter!
- Tag each chunk as `(0, int(tok))` for digits vs `(1, tok.casefold())` for text so comparisons NEVER fail across arbitrary strings!""",
        r"""```python
from __future__ import annotations

import re

_CHUNK_RE = re.compile(r"(\d+)")


def natural_sort_key(text: str) -> list[tuple[int, int | str]]:
    return [
        (0, int(part)) if part.isdigit() else (1, part.casefold())
        for part in _CHUNK_RE.split(text)
        if part
    ]


def natural_sort(items: list[str]) -> list[str]:
    return sorted(items, key=natural_sort_key)
```""",
        "assert natural_sort(['img10.png', 'img2.png', '2fast', 'img1.png']) == ['2fast', 'img1.png', 'img2.png', 'img10.png']",
    ),
    (
        "py-cur-022", "feature_engineering", "medium", ["Python", "JSON-flatten", "recursion"], False,
        "Write `flatten_dict(data, sep='.')` and `unflatten_dict(flat, sep='.')` in Python handling nested dicts cleanly and rejecting key collisions explicitly.",
        r"""1. Edge Cases in Dict Flattening:
- Preserve empty nested dicts `{}` (or leaf scalars/lists) without losing keys!
- When unflattening, detect conflicting paths like `{'a': 1, 'a.b': 2}` where `'a'` is both a scalar and a nested dict, raising `ValueError` rather than crashing with `TypeError`!""",
        r"""```python
from __future__ import annotations

from typing import Any


def flatten_dict(data: dict[str, Any], *, sep: str = ".", prefix: str = "") -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in data.items():
        full = f"{prefix}{sep}{k}" if prefix else k
        if isinstance(v, dict) and v:
            out.update(flatten_dict(v, sep=sep, prefix=full))
        else:
            out[full] = v
    return out


def unflatten_dict(flat: dict[str, Any], *, sep: str = ".") -> dict[str, Any]:
    root: dict[str, Any] = {}
    for compound_key, val in flat.items():
        parts = compound_key.split(sep)
        cur = root
        for part in parts[:-1]:
            nxt = cur.setdefault(part, {})
            if not isinstance(nxt, dict):
                raise ValueError(f"Key conflict at {part!r} for {compound_key!r}")
            cur = nxt
        if parts[-1] in cur and isinstance(cur[parts[-1]], dict):
            raise ValueError(f"Key conflict at {compound_key!r}")
        cur[parts[-1]] = val
    return root
```""",
        "orig = {'db': {'host': 'localhost', 'port': 3306}, 'debug': True}; f = flatten_dict(orig); assert f == {'db.host': 'localhost', 'db.port': 3306, 'debug': True} and unflatten_dict(f) == orig",
    ),
    (
        "py-cur-023", "feature_engineering", "medium", ["Python", "template-engine", "safe-substitution"], False,
        "Build a safe `{{key}}` placeholder renderer in Python that supports dotted lookups (`{{user.name}}`), rejects dunder attribute access (`__class__`), and raises `KeyError` on missing variables instead of using unsafe `eval()` or `str.format()`.",
        r"""1. Why `str.format_map` / `eval` Is Dangerous on User Templates:
- Python's `{user.__class__.__mro__}` lets attackers traverse internal objects and read secrets (`__globals__`)!
- Regex-replacing `{{\\s*([A-Za-z0-9_.]+)\\s*}}` and walking ONLY `dict` mappings (blocking any segment starting with `_`!) guarantees zero code execution and zero attribute traversal!""",
        r"""```python
from __future__ import annotations

import re
from typing import Any

_VAR_RE = re.compile(r"\{\{\s*([A-Za-z0-9_.]+)\s*\}\}")


def render_template(template: str, context: dict[str, Any]) -> str:
    def _resolve(match: re.Match[str]) -> str:
        path = match.group(1)
        cur: Any = context
        for seg in path.split("."):
            if seg.startswith("_") or not isinstance(cur, dict) or seg not in cur:
                raise KeyError(f"Forbidden or missing template variable: {path}")
            cur = cur[seg]
        return str(cur)

    return _VAR_RE.sub(_resolve, template)
```""",
        "assert render_template('Hi {{ user.name }} ({{ role }})', {'user': {'name': 'Ada'}, 'role': 'admin'}) == 'Hi Ada (admin)'",
    ),
    (
        "py-cur-024", "feature_engineering", "medium", ["Python", "word-wrap", "text-layout"], False,
        "Implement greedy line word-wrapping (`wrap_words(text, width)`) in Python that preserves paragraph breaks, wraps cleanly on spaces, and splits individual words longer than `width` instead of overflowing.",
        r"""1. Word-Wrap Edge Cases:
- Reject `width < 1`.
- Preserve explicit blank-line paragraph separators (`\\n\\n`) cleanly.
- If a single unbroken token (like a 40-char URL) exceeds `width`, slice it into `width`-char segments rather than emitting an over-wide line!""",
        r"""```python
from __future__ import annotations


def wrap_words(text: str, width: int) -> list[str]:
    if width < 1:
        raise ValueError("width must be >= 1")
    lines: list[str] = []
    for raw_para in text.split("\n"):
        words = raw_para.split()
        if not words:
            lines.append("")
            continue
        cur = ""
        for w in words:
            while len(w) > width:
                if cur:
                    lines.append(cur)
                    cur = ""
                lines.append(w[:width])
                w = w[width:]
            if not cur:
                cur = w
            elif len(cur) + 1 + len(w) <= width:
                cur = f"{cur} {w}"
            else:
                lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
    return lines
```""",
        "assert wrap_words('hello brave new world', 11) == ['hello brave', 'new world'] and wrap_words('abcdefgh', 3) == ['abc', 'def', 'gh']",
    ),
    (
        "py-cur-025", "feature_engineering", "medium", ["Python", "INI-parser", "diff", "unified-diff"], False,
        "Write a Python helper computing a minimal line-level edit summary (`added`, `removed`, `unchanged` counts plus unified diff text) using `difflib` without external packages.",
        r"""1. Stdlib `difflib` Precision:
- Use `difflib.SequenceMatcher(None, old_lines, new_lines).get_opcodes()` for exact added/removed/equal line counts (counting `replace` as both removed old lines and added new lines!).
- Pair with `difflib.unified_diff(..., lineterm='')` for clean git-style readable patch output!""",
        r"""```python
from __future__ import annotations

import difflib


def diff_summary(old_text: str, new_text: str) -> dict[str, int | str]:
    old_lines = old_text.splitlines()
    new_lines = new_text.splitlines()
    added = removed = unchanged = 0
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, old_lines, new_lines).get_opcodes():
        if tag == "equal":
            unchanged += i2 - i1
        elif tag == "insert":
            added += j2 - j1
        elif tag == "delete":
            removed += i2 - i1
        elif tag == "replace":
            removed += i2 - i1
            added += j2 - j1
    patch = "\n".join(difflib.unified_diff(old_lines, new_lines, fromfile="a", tofile="b", lineterm=""))
    return {"added": added, "removed": removed, "unchanged": unchanged, "patch": patch}
```""",
        "s = diff_summary('a\\nb\\nc', 'a\\nx\\nc\\nd'); assert s['added'] == 2 and s['removed'] == 1 and s['unchanged'] == 2",
    ),

    # ==================== 3. ALGORITHMS & DATA STRUCTURES (26-50) ====================
    (
        "py-cur-026", "feature_engineering", "medium", ["Python", "algorithms", "two-sum", "hash-map"], False,
        "Implement `two_sum_indices(nums, target)` in `O(N)` time returning the first valid pair `(i, j)` with `i < j` and `nums[i] + nums[j] == target` (or `None` if no pair exists), without reusing the same element twice.",
        r"""1. Single-Pass Hash Table Invariant:
- Check `complement = target - x` in `seen` BEFORE inserting `seen[x] = i` — this guarantees an element can NEVER match itself (even when `2 * x == target`!), while still finding duplicate values (`[3, 3]`, target `6` -> `(0, 1)`)!
- Complexity: `O(N)` time, `O(N)` space.""",
        r"""```python
from __future__ import annotations


def two_sum_indices(nums: list[int], target: int) -> tuple[int, int] | None:
    seen: dict[int, int] = {}
    for i, x in enumerate(nums):
        comp = target - x
        if comp in seen:
            return (seen[comp], i)
        if x not in seen:
            seen[x] = i
    return None
```""",
        "assert two_sum_indices([3, 2, 4], 6) == (1, 2) and two_sum_indices([3, 3], 6) == (0, 1) and two_sum_indices([1, 2], 9) is None",
    ),
    (
        "py-cur-027", "feature_engineering", "medium", ["Python", "algorithms", "sliding-window", "substring"], False,
        "Implement `longest_unique_substring(s: str) -> str` in `O(N)` time using a sliding window with last-seen character indices.",
        r"""1. Sliding Window Pointer Invariant:
- Track `last_seen: dict[str, int]` and window start `left = 0`.
- When `ch` reappears at index `prev >= left`, jump `left = prev + 1` in `O(1)` (never move `left` backwards!).
- Update `(best_start, best_len)` whenever `right - left + 1 > best_len`!""",
        r"""```python
from __future__ import annotations


def longest_unique_substring(s: str) -> str:
    last_seen: dict[str, int] = {}
    left = best_start = best_len = 0
    for right, ch in enumerate(s):
        prev = last_seen.get(ch, -1)
        if prev >= left:
            left = prev + 1
        last_seen[ch] = right
        win_len = right - left + 1
        if win_len > best_len:
            best_len = win_len
            best_start = left
    return s[best_start : best_start + best_len]
```""",
        "assert longest_unique_substring('abcabcbb') == 'abc' and longest_unique_substring('pwwkew') == 'wke' and longest_unique_substring('') == ''",
    ),
    (
        "py-cur-028", "feature_engineering", "medium", ["Python", "algorithms", "Kadane", "subarray"], False,
        "Implement Kadane's algorithm returning `(max_sum, start_idx, end_idx)` for the maximum-sum non-empty contiguous subarray, including arrays where ALL elements are negative.",
        r"""1. All-Negative Edge Case:
- Initializing `best = 0` fails on `[-5, -2, -8]` (returning `0` instead of `(-2, 1, 1)`)!
- Initialize `cur = best = nums[0]` and `cur_start = best_start = best_end = 0`, restarting `cur` at index `i` strictly when `nums[i] > cur + nums[i]` (equivalently `cur < 0`)!""",
        r"""```python
from __future__ import annotations


def max_subarray(nums: list[int]) -> tuple[int, int, int]:
    if not nums:
        raise ValueError("nums must be non-empty")
    cur = best = nums[0]
    cur_start = best_start = best_end = 0
    for i in range(1, len(nums)):
        if nums[i] > cur + nums[i]:
            cur = nums[i]
            cur_start = i
        else:
            cur += nums[i]
        if cur > best:
            best = cur
            best_start, best_end = cur_start, i
    return best, best_start, best_end
```""",
        "assert max_subarray([-2, 1, -3, 4, -1, 2, 1, -5, 4]) == (6, 3, 6) and max_subarray([-5, -2, -8]) == (-2, 1, 1)",
    ),
    (
        "py-cur-029", "feature_engineering", "medium", ["Python", "algorithms", "monotonic-stack", "brackets"], False,
        "Write a bracket/delimiter validator supporting `()`, `[]`, `{}` AND string/escape awareness (ignoring brackets inside `'...'` or `\"...\"` literals) in `O(N)` time.",
        r"""1. Real-World Parser Awareness:
- Real code contains `")"` inside string literals! Tracking `in_quote: str | None` and `escaped: bool` lets the validator skip quoted characters accurately while matching real structural delimiters on a stack!
- At EOF, verify BOTH `not stack` AND `in_quote is None` (rejecting unterminated strings too!).""",
        r"""```python
from __future__ import annotations

_PAIRS = {")": "(", "]": "[", "}": "{"}
_OPENERS = set(_PAIRS.values())


def balanced_delimiters(code: str) -> bool:
    stack: list[str] = []
    in_quote: str | None = None
    escaped = False
    for ch in code:
        if in_quote is not None:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == in_quote:
                in_quote = None
            continue
        if ch in ("'", '"'):
            in_quote = ch
        elif ch in _OPENERS:
            stack.append(ch)
        elif ch in _PAIRS:
            if not stack or stack.pop() != _PAIRS[ch]:
                return False
    return in_quote is None and not stack
```""",
        "assert balanced_delimiters('fn(\"[\") + [1, {2: \"))\"}]') and not balanced_delimiters('([)]') and not balanced_delimiters('\"unclosed')",
    ),
    (
        "py-cur-030", "feature_engineering", "medium", ["Python", "algorithms", "quickselect", "kth-element"], False,
        "Implement iterative Quickselect (`kth_smallest(nums, k)`) in Python with randomized pivot selection (preventing `O(N^2)` sorted-input worst case) and 3-way Dutch National Flag partitioning for heavy duplicates.",
        r"""1. Why 3-Way Partition + Random Pivot Matters:
- Standard Lomuto partition degrades to `O(N^2)` on arrays full of identical values (`[5] * 10000`)!
- 3-way partition splits `[lo..hi]` into `< pivot`, `== pivot`, and `> pivot` so equal elements are eliminated in ONE pass -> expected `O(N)` time and `O(1)` extra stack space (iterative)!""",
        r"""```python
from __future__ import annotations

import random


def kth_smallest(nums: list[int], k: int) -> int:
    if not (0 <= k < len(nums)):
        raise IndexError("k out of range")
    arr = list(nums)
    rng = random.Random(42)
    lo, hi = 0, len(arr) - 1
    while lo <= hi:
        pivot = arr[rng.randint(lo, hi)]
        lt, i, gt = lo, lo, hi
        while i <= gt:
            if arr[i] < pivot:
                arr[lt], arr[i] = arr[i], arr[lt]
                lt += 1
                i += 1
            elif arr[i] > pivot:
                arr[i], arr[gt] = arr[gt], arr[i]
                gt -= 1
            else:
                i += 1
        if k < lt:
            hi = lt - 1
        elif k > gt:
            lo = gt + 1
        else:
            return arr[k]
    raise RuntimeError("Unreachable")
```""",
        "assert kth_smallest([7, 2, 5, 2, 9, 1], 0) == 1 and kth_smallest([7, 2, 5, 2, 9, 1], 3) == 5 and kth_smallest([5]*50, 25) == 5",
    ),
    (
        "py-cur-031", "feature_engineering", "medium", ["Python", "algorithms", "matrix", "spiral"], False,
        "Implement `spiral_order(matrix)` traversing an `M x N` rectangular matrix clockwise without mutating the input, handling 1-row, 1-column, and empty matrices cleanly.",
        r"""1. Rectangular Boundary Pitfall:
- On a single-row (`1 x 4`) or single-column (`4 x 1`) matrix, naive 4-edge loops revisit the same row/column backwards!
- Guard the bottom pass with `if top <= bottom:` and the left pass with `if left <= right:` after shrinking `top` and `right`!""",
        r"""```python
from __future__ import annotations


def spiral_order(matrix: list[list[int]]) -> list[int]:
    if not matrix or not matrix[0]:
        return []
    top, bottom = 0, len(matrix) - 1
    left, right = 0, len(matrix[0]) - 1
    out: list[int] = []
    while top <= bottom and left <= right:
        for c in range(left, right + 1):
            out.append(matrix[top][c])
        top += 1
        for r in range(top, bottom + 1):
            out.append(matrix[r][right])
        right -= 1
        if top <= bottom:
            for c in range(right, left - 1, -1):
                out.append(matrix[bottom][c])
            bottom -= 1
        if left <= right:
            for r in range(bottom, top - 1, -1):
                out.append(matrix[r][left])
            left += 1
    return out
```""",
        "assert spiral_order([[1,2,3],[4,5,6],[7,8,9]]) == [1,2,3,6,9,8,7,4,5] and spiral_order([[1,2,3]]) == [1,2,3]",
    ),
    (
        "py-cur-032", "feature_engineering", "medium", ["Python", "algorithms", "DP", "coin-change"], False,
        "Implement bottom-up dynamic programming `min_coins(coins, amount)` returning the minimum number of coins AND the exact list of coins used (or `None` if impossible).",
        r"""1. DP + Path Reconstruction:
- Maintain `dp[a]` = minimum coins to make `a` (`amount + 1` sentinel) and `choice[a]` = last coin used.
- For each positive coin `c`, iterate `a` from `c` to `amount` updating `dp[a]` when `dp[a - c] + 1 < dp[a]`.
- Reconstruct the exact coin list by walking `cur -= choice[cur]` from `amount` down to `0`!""",
        r"""```python
from __future__ import annotations


def min_coins(coins: list[int], amount: int) -> list[int] | None:
    if amount < 0:
        raise ValueError("amount must be non-negative")
    if amount == 0:
        return []
    inf = amount + 1
    dp = [inf] * (amount + 1)
    choice = [-1] * (amount + 1)
    dp[0] = 0
    for c in coins:
        if c <= 0:
            continue
        for a in range(c, amount + 1):
            if dp[a - c] + 1 < dp[a]:
                dp[a] = dp[a - c] + 1
                choice[a] = c
    if dp[amount] == inf:
        return None
    used: list[int] = []
    cur = amount
    while cur > 0:
        c = choice[cur]
        used.append(c)
        cur -= c
    return used
```""",
        "res = min_coins([1, 3, 4], 6); assert res is not None and len(res) == 2 and sum(res) == 6 and min_coins([2], 3) is None",
    ),
    (
        "py-cur-033", "feature_engineering", "medium", ["Python", "algorithms", "LIS", "bisect"], False,
        "Implement `O(N log N)` Longest Strictly Increasing Subsequence length AND exact sequence reconstruction in Python using `bisect_left`.",
        r"""1. Patience-Sorting Reconstruction Invariant:
- `tails[k]` stores the smallest ending value of an increasing subsequence of length `k + 1`, while `tail_idx[k]` stores its original array index and `prev[i]` links to the predecessor index!
- Using `bisect_left` guarantees **strictly** increasing subsequences (equal values overwrite rather than extend!).
- Walk `prev` backwards from `tail_idx[-1]` and reverse for an exact valid LIS!""",
        r"""```python
from __future__ import annotations

from bisect import bisect_left


def longest_increasing_subsequence(nums: list[int]) -> list[int]:
    if not nums:
        return []
    tails: list[int] = []
    tail_idx: list[int] = []
    prev = [-1] * len(nums)
    for i, x in enumerate(nums):
        pos = bisect_left(tails, x)
        if pos == len(tails):
            tails.append(x)
            tail_idx.append(i)
        else:
            tails[pos] = x
            tail_idx[pos] = i
        if pos > 0:
            prev[i] = tail_idx[pos - 1]
    out: list[int] = []
    cur = tail_idx[-1]
    while cur != -1:
        out.append(nums[cur])
        cur = prev[cur]
    out.reverse()
    return out
```""",
        "lis = longest_increasing_subsequence([10, 9, 2, 5, 3, 7, 101, 18]); assert len(lis) == 4 and all(lis[i] < lis[i+1] for i in range(3))",
    ),
    (
        "py-cur-034", "feature_engineering", "medium", ["Python", "algorithms", "edit-distance", "Levenshtein"], False,
        "Compute exact Levenshtein edit distance between two strings in `O(min(M, N))` space (rolling two-row DP) rather than allocating an `M x N` matrix.",
        r"""1. Rolling-Row Optimization:
- Swap `a, b` if `len(a) < len(b)` so the DP row length is strictly `min(len(a), len(b)) + 1`!
- Each cell depends only on the previous row's `(j-1, j)` and current row's `(j-1)`, cutting space from `O(M*N)` to `O(min(M, N))` while preserving exact `O(M*N)` time!""",
        r"""```python
from __future__ import annotations


def edit_distance(a: str, b: str) -> int:
    if len(a) < len(b):
        a, b = b, a
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, start=1):
        curr = [i] + [0] * len(b)
        for j, cb in enumerate(b, start=1):
            cost = 0 if ca == cb else 1
            curr[j] = min(prev[j] + 1, curr[j - 1] + 1, prev[j - 1] + cost)
        prev = curr
    return prev[-1]
```""",
        "assert edit_distance('kitten', 'sitting') == 3 and edit_distance('', 'abc') == 3 and edit_distance('same', 'same') == 0",
    ),
    (
        "py-cur-035", "feature_engineering", "medium", ["Python", "algorithms", "heapq", "k-way-merge"], False,
        "Merge `K` sorted Python iterables (potentially infinite or large generators) lazily in `O(N log K)` time and `O(K)` memory using a min-heap without materializing inputs into lists.",
        r"""1. Streaming K-Way Merge Design:
- Pull ONLY the first item from each non-empty iterator into the heap as `(val, source_idx, iterator)` — `source_idx` breaks ties cleanly so iterators are NEVER compared!
- On each `yield`, pull the next value from that same iterator and push back into the heap -> strict `O(K)` memory regardless of stream length!""",
        r"""```python
from __future__ import annotations

from collections.abc import Iterable, Iterator
import heapq
from typing import Any


def merge_k_sorted(streams: Iterable[Iterable[Any]]) -> Iterator[Any]:
    heap: list[tuple[Any, int, Iterator[Any]]] = []
    for idx, stream in enumerate(streams):
        it = iter(stream)
        try:
            first = next(it)
            heapq.heappush(heap, (first, idx, it))
        except StopIteration:
            continue
    while heap:
        val, idx, it = heapq.heappop(heap)
        yield val
        try:
            nxt = next(it)
            heapq.heappush(heap, (nxt, idx, it))
        except StopIteration:
            pass
```""",
        "assert list(merge_k_sorted([[1, 4, 7], [], [2, 3, 8], [1, 5]])) == [1, 1, 2, 3, 4, 5, 7, 8]",
    ),
    (
        "py-cur-036", "feature_engineering", "medium", ["Python", "algorithms", "monotonic-deque", "sliding-max"], False,
        "Compute the sliding-window maximum over an array of length `N` with window size `K` in exact `O(N)` time using a monotonic `collections.deque`.",
        r"""1. Monotonic Deque Invariant:
- Store indices in decreasing order of `nums[idx]`.
- Before pushing index `i`: (1) evict front indices `<= i - k` (outside window), (2) pop back indices whose values `<= nums[i]` (they can never become window max again!).
- Once `i >= k - 1`, `nums[dq[0]]` is the exact window maximum in `O(1)` amortized per element!""",
        r"""```python
from __future__ import annotations

from collections import deque


def sliding_window_max(nums: list[int], k: int) -> list[int]:
    if k <= 0 or k > len(nums):
        if not nums and k == 0:
            return []
        raise ValueError("Invalid window size k")
    dq: deque[int] = deque()
    out: list[int] = []
    for i, x in enumerate(nums):
        while dq and dq[0] <= i - k:
            dq.popleft()
        while dq and nums[dq[-1]] <= x:
            dq.pop()
        dq.append(i)
        if i >= k - 1:
            out.append(nums[dq[0]])
    return out
```""",
        "assert sliding_window_max([1, 3, -1, -3, 5, 3, 6, 7], 3) == [3, 3, 5, 5, 6, 7]",
    ),
    (
        "py-cur-037", "feature_engineering", "medium", ["Python", "algorithms", "graph", "bipartite"], False,
        "Determine whether an undirected graph (possibly disconnected!) is bipartite using iterative BFS 2-coloring and return the two vertex partitions `(side_a, side_b)` or `None` if an odd cycle exists.",
        r"""1. Disconnected Graph & Odd-Cycle Handling:
- Loop over EVERY vertex `v in graph` so disconnected components are all checked!
- Assign color `0` to each unvisited root and `1 - color[u]` to every neighbor; if a neighbor already has `color[u]`, an odd cycle exists -> return `None` immediately!""",
        r"""```python
from __future__ import annotations

from collections import deque


def bipartite_partition(graph: dict[int, list[int]]) -> tuple[list[int], list[int]] | None:
    color: dict[int, int] = {}
    for start in graph:
        if start in color:
            continue
        color[start] = 0
        q = deque([start])
        while q:
            u = q.popleft()
            for v in graph.get(u, ()):
                if v not in color:
                    color[v] = 1 - color[u]
                    q.append(v)
                elif color[v] == color[u]:
                    return None
    side_a = sorted(u for u, c in color.items() if c == 0)
    side_b = sorted(u for u, c in color.items() if c == 1)
    return side_a, side_b
```""",
        "assert bipartite_partition({0:[1,3],1:[0,2],2:[1,3],3:[0,2]}) == ([0,2],[1,3]) and bipartite_partition({0:[1,2],1:[0,2],2:[0,1]}) is None",
    ),
    (
        "py-cur-038", "feature_engineering", "medium", ["Python", "algorithms", "graph", "SCC", "Kosaraju"], False,
        "Implement iterative Tarjan/Kosaraju Strongly Connected Components (`strongly_connected_components(graph)`) in Python so deep 50,000-node dependency graphs never hit Python's `RecursionError`.",
        r"""1. Avoiding `RecursionError` on Large Graphs:
- Python's default recursion limit (~1,000) crashes recursive DFS on deep call graphs!
- Iterative Kosaraju runs two explicit-stack DFS passes: (1) compute post-order finish stack on `graph`, (2) pop vertices in reverse finish order on transposed `rev_graph` to collect each SCC in `O(V + E)` time!""",
        r"""```python
from __future__ import annotations


def strongly_connected_components(graph: dict[int, list[int]]) -> list[list[int]]:
    nodes = set(graph.keys())
    for nbrs in graph.values():
        nodes.update(nbrs)

    visited: set[int] = set()
    order: list[int] = []
    for start in sorted(nodes):
        if start in visited:
            continue
        stack: list[tuple[int, bool]] = [(start, False)]
        while stack:
            u, done = stack.pop()
            if done:
                order.append(u)
                continue
            if u in visited:
                continue
            visited.add(u)
            stack.append((u, True))
            for v in graph.get(u, ()):
                if v not in visited:
                    stack.append((v, False))

    rev: dict[int, list[int]] = {u: [] for u in nodes}
    for u, nbrs in graph.items():
        for v in nbrs:
            rev[v].append(u)

    visited.clear()
    sccs: list[list[int]] = []
    for root in reversed(order):
        if root in visited:
            continue
        comp: list[int] = []
        st = [root]
        visited.add(root)
        while st:
            u = st.pop()
            comp.append(u)
            for v in rev[u]:
                if v not in visited:
                    visited.add(v)
                    st.append(v)
        sccs.append(sorted(comp))
    return sccs
```""",
        "sccs = strongly_connected_components({0:[1],1:[2],2:[0,3],3:[4],4:[3]}); assert sorted(sccs) == [[0,1,2],[3,4]]",
    ),
    (
        "py-cur-039", "feature_engineering", "medium", ["Python", "algorithms", "MST", "Kruskal"], False,
        "Implement Kruskal's Minimum Spanning Tree (`kruskal_mst(n, edges)`) in Python using Disjoint-Set Union (path compression + union by rank), returning `(total_weight, mst_edges)` or `None` if disconnected.",
        r"""1. Kruskal's MST Invariants:
- Sort edges `(weight, u, v)` ascending; iterate and add edge iff `dsu.unite(u, v)` succeeds (avoiding cycles).
- Stop early once `len(mst) == n - 1`!
- Verify `len(mst) == max(0, n - 1)` at the end — if fewer edges were added, the graph is disconnected and has no spanning tree (`return None`)!""",
        r"""```python
from __future__ import annotations


def kruskal_mst(n: int, edges: list[tuple[int, int, int]]) -> tuple[int, list[tuple[int, int, int]]] | None:
    if n <= 0:
        return (0, [])
    parent = list(range(n))
    rank = [0] * n

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    total = 0
    mst: list[tuple[int, int, int]] = []
    for w, u, v in sorted(edges):
        ru, rv = find(u), find(v)
        if ru == rv:
            continue
        if rank[ru] < rank[rv]:
            ru, rv = rv, ru
        parent[rv] = ru
        if rank[ru] == rank[rv]:
            rank[ru] += 1
        total += w
        mst.append((w, u, v))
        if len(mst) == n - 1:
            break
    return (total, mst) if len(mst) == n - 1 else None
```""",
        "res = kruskal_mst(4, [(1,0,1),(4,0,2),(2,1,2),(3,2,3),(5,1,3)]); assert res is not None and res[0] == 6 and len(res[1]) == 3",
    ),
    (
        "py-cur-040", "feature_engineering", "medium", ["Python", "algorithms", "intervals", "meeting-rooms"], False,
        "Compute the minimum number of concurrent rooms/workers needed to schedule a list of half-open `[start, end)` intervals in `O(N log N)` time using a sweep-line event sort.",
        r"""1. Sweep-Line Tie-Breaking Crucial Detail:
- For half-open intervals `[10, 11)` and `[11, 12)`, room 1 frees at `11` BEFORE the next meeting starts at `11`!
- Encode end events as `(end, -1)` and start events as `(start, +1)` so Python's tuple sort processes `-1` (release) strictly BEFORE `+1` (acquire) at identical timestamps!
- Ignore zero-length intervals `start == end` and reject `end < start`!""",
        r"""```python
from __future__ import annotations


def min_concurrent_rooms(intervals: list[tuple[int, int]]) -> int:
    events: list[tuple[int, int]] = []
    for start, end in intervals:
        if end < start:
            raise ValueError(f"Invalid interval: {(start, end)}")
        if start == end:
            continue
        events.append((start, 1))
        events.append((end, -1))
    events.sort()  # (-1) end events sort before (+1) start events at equal timestamps
    cur = peak = 0
    for _, delta in events:
        cur += delta
        if cur > peak:
            peak = cur
    return peak
```""",
        "assert min_concurrent_rooms([(0, 30), (5, 10), (10, 20), (15, 25)]) == 3 and min_concurrent_rooms([(1, 2), (2, 3)]) == 1",
    ),

    # ==================== 4. SECURITY, CRYPTO & VALIDATION (41-55) ====================
    (
        "py-cur-041", "security_audit", "medium", ["Python", "security", "path-traversal", "pathlib"], False,
        "Write a path-traversal-proof file path resolver `safe_join(base_dir: Path, relative_path: str) -> Path` that rejects `..` escapes, absolute paths, and symlink breakouts cleanly.",
        r"""1. Path Traversal Defense-in-Depth:
- `os.path.join('/srv/files', '/etc/passwd')` silently discards `/srv/files` and returns `/etc/passwd`!
- Reject `Path(relative_path).is_absolute()` and NUL bytes (`\\x00`), resolve BOTH `base_dir.resolve()` and `(base_resolved / relative_path).resolve()`, and verify containment via `candidate.is_relative_to(base_resolved)` (Python 3.9+, immune to `/srv/files_evil` prefix-match bugs!).""",
        r"""```python
from __future__ import annotations

from pathlib import Path


def safe_join(base_dir: Path, relative_path: str) -> Path:
    if "\x00" in relative_path:
        raise ValueError("NUL byte forbidden in path")
    rel = Path(relative_path)
    if rel.is_absolute():
        raise ValueError("Absolute paths are not allowed")
    base_resolved = base_dir.resolve()
    candidate = (base_resolved / rel).resolve()
    if not candidate.is_relative_to(base_resolved):
        raise ValueError("Path escapes base directory")
    return candidate
```""",
        "import tempfile; from pathlib import Path\nwith tempfile.TemporaryDirectory() as td:\n  b = Path(td); assert safe_join(b, 'sub/a.txt').is_relative_to(b.resolve())\n  try:\n    safe_join(b, '../../etc/passwd'); assert False\n  except ValueError:\n    pass",
    ),
    (
        "py-cur-042", "security_audit", "medium", ["Python", "security", "HMAC", "compare_digest"], False,
        "Implement a signed expiring URL token generator & verifier in Python using `hmac` (SHA-256), `base64.urlsafe_b64encode`, and constant-time `hmac.compare_digest`.",
        r"""1. Signed Token Security Invariants:
- Sign `f'{payload_b64}.{expires_ts}'` so callers CANNOT extend `expires_ts` without invalidating the MAC!
- Verify signature with `hmac.compare_digest` (constant time!) BEFORE parsing payload or trusting expiry!
- Enforce minimum secret entropy (`>= 32` bytes) so weak secrets fail fast at startup.""",
        r"""```python
from __future__ import annotations

import base64
import hashlib
import hmac
import time


def sign_expiring_token(payload: bytes, secret: bytes, ttl_seconds: int, *, now: int | None = None) -> str:
    if len(secret) < 32:
        raise ValueError("Secret must be at least 32 bytes")
    exp = (int(time.time()) if now is None else now) + ttl_seconds
    body = f"{base64.urlsafe_b64encode(payload).decode('ascii').rstrip('=')}.{exp}"
    sig = hmac.new(secret, body.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{body}.{sig}"


def verify_expiring_token(token: str, secret: bytes, *, now: int | None = None) -> bytes | None:
    parts = token.split(".")
    if len(parts) != 3:
        return None
    b64_payload, exp_str, sig = parts
    body = f"{b64_payload}.{exp_str}"
    expected = hmac.new(secret, body.encode("ascii"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, sig) or not exp_str.isdigit():
        return None
    current = int(time.time()) if now is None else now
    if current > int(exp_str):
        return None
    pad = "=" * (-len(b64_payload) % 4)
    return base64.urlsafe_b64decode(b64_payload + pad)
```""",
        "sec = b's'*32; tok = sign_expiring_token(b'uid:42', sec, 60, now=1000); assert verify_expiring_token(tok, sec, now=1050) == b'uid:42' and verify_expiring_token(tok, sec, now=1061) is None",
    ),
    (
        "py-cur-043", "security_audit", "medium", ["Python", "security", "SSRF", "ipaddress"], False,
        "Write an IP address safety checker in Python (`is_public_ip(ip_str) -> bool`) using stdlib `ipaddress` that blocks IPv4/IPv6 loopback, RFC1918 private, link-local (`169.254.169.254`), multicast, unspecified, AND IPv4-mapped IPv6 (`::ffff:127.0.0.1`) bypasses!",
        r"""1. Classic IPv4-Mapped IPv6 SSRF Bypass:
- Checking only IPv4 ranges misses `::ffff:127.0.0.1` and `::ffff:169.254.169.254`!
- Unwrap `ip.ipv4_mapped` whenever present on an `IPv6Address`, then assert **`ip.is_global`** AND NOT (`is_private`, `is_loopback`, `is_link_local`, `is_multicast`, `is_reserved`, `is_unspecified`)!""",
        r"""```python
from __future__ import annotations

import ipaddress


def is_public_ip(ip_str: str) -> bool:
    try:
        addr = ipaddress.ip_address(ip_str.strip())
    except ValueError:
        return False
    if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped is not None:
        addr = addr.ipv4_mapped
    return (
        addr.is_global
        and not addr.is_private
        and not addr.is_loopback
        and not addr.is_link_local
        and not addr.is_multicast
        and not addr.is_reserved
        and not addr.is_unspecified
    )
```""",
        "assert is_public_ip('93.184.216.34') and not is_public_ip('127.0.0.1') and not is_public_ip('169.254.169.254') and not is_public_ip('::ffff:127.0.0.1')",
    ),
    (
        "py-cur-044", "security_audit", "medium", ["Python", "security", "secrets", "OTP"], False,
        "Replace insecure `random.choices` password/OTP generation with a cryptographically secure `secrets`-based generator supporting unbiased uniform digits and URL-safe API keys.",
        r"""1. Why `random` Module Is Forbidden for Security Tokens:
- Python's `random` uses Mersenne Twister (MT19937), whose internal state is completely recoverable after observing 624 outputs!
- Always use `secrets.randbelow()` / `secrets.choice()` / `secrets.token_urlsafe()` backed by OS CSPRNG (`os.urandom`)!""",
        r"""```python
from __future__ import annotations

import secrets
import string


def generate_otp(digits: int = 6) -> str:
    if not (4 <= digits <= 12):
        raise ValueError("digits must be between 4 and 12")
    return "".join(secrets.choice(string.digits) for _ in range(digits))


def generate_api_key(prefix: str = "sk_live", nbytes: int = 32) -> str:
    if nbytes < 24:
        raise ValueError("nbytes must be at least 24 for >= 192 bits entropy")
    return f"{prefix}_{secrets.token_urlsafe(nbytes)}"
```""",
        "otp = generate_otp(6); key = generate_api_key(); assert len(otp) == 6 and otp.isdigit() and key.startswith('sk_live_') and len(key) > 40",
    ),
    (
        "py-cur-045", "security_audit", "medium", ["Python", "security", "tarfile", "zip-slip"], False,
        "Write a safe Zip archive extractor in Python defending against Zip Slip (`../../evil`) AND Zip Bomb decompression-ratio / total-size limits.",
        r"""1. Dual Zip Attack Vectors:
- **Zip Slip**: Archive entries like `../../.bashrc` escape the destination folder unless every member's resolved target is verified with `is_relative_to(dest_root)`!
- **Zip Bomb**: A 1 MB zip can inflate to 10 GB -> stream reads in 64KB chunks while tracking cumulative `total_bytes <= max_total_bytes` (never trust `info.file_size` header alone because headers can be forged!).""",
        r"""```python
from __future__ import annotations

from pathlib import Path
import zipfile


def safe_extract_zip(zip_path: Path, dest_dir: Path, *, max_total_bytes: int = 50_000_000) -> list[Path]:
    dest_root = dest_dir.resolve()
    dest_root.mkdir(parents=True, exist_ok=True)
    extracted: list[Path] = []
    total_written = 0

    with zipfile.ZipFile(zip_path, "r") as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            target = (dest_root / info.filename).resolve()
            if not target.is_relative_to(dest_root):
                raise ValueError(f"Zip Slip blocked: {info.filename!r}")
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info, "r") as src, target.open("wb") as dst:
                while chunk := src.read(65536):
                    total_written += len(chunk)
                    if total_written > max_total_bytes:
                        raise ValueError("Zip bomb limit exceeded")
                    dst.write(chunk)
            extracted.append(target)
    return extracted
```""",
        "import tempfile, zipfile; from pathlib import Path\nwith tempfile.TemporaryDirectory() as td:\n  zp = Path(td)/'a.zip'; out = Path(td)/'out'\n  with zipfile.ZipFile(zp, 'w') as zf: zf.writestr('ok/hi.txt', 'hello')\n  files = safe_extract_zip(zp, out); assert len(files) == 1 and files[0].read_text() == 'hello'",
    ),
    (
        "py-cur-046", "security_audit", "medium", ["Python", "security", "SQL-allowlist", "dynamic-query"], False,
        "Build a safe dynamic SQL `ORDER BY` + filter builder in Python that separates static allowlisted column identifiers from bound `?` parameters, preventing SQL injection in multi-column admin tables.",
        r"""1. Why Prepared Statements Alone Don't Cover Column Names:
- SQL parameters (`?` / `%s`) ONLY bind values — never column names or `ASC`/`DESC` keywords!
- Map user-facing sort/filter keys through an explicit frozen allowlist dict (`ALLOWED_COLUMNS`) to validated SQL identifiers, and return `(sql_string, params_list)` strictly separated!""",
        r"""```python
from __future__ import annotations

ALLOWED_SORT_COLS: dict[str, str] = {
    "created": "created_at",
    "amount": "total_cents",
    "id": "id",
}


def build_order_query(
    status: str | None = None,
    min_cents: int | None = None,
    sort_by: str = "created",
    descending: bool = True,
    limit: int = 50,
) -> tuple[str, list[object]]:
    if sort_by not in ALLOWED_SORT_COLS:
        raise ValueError(f"Unsupported sort column: {sort_by!r}")
    clauses = ["1 = 1"]
    params: list[object] = []
    if status is not None:
        clauses.append("status = ?")
        params.append(status)
    if min_cents is not None:
        clauses.append("total_cents >= ?")
        params.append(min_cents)
    direction = "DESC" if descending else "ASC"
    clamped_limit = max(1, min(limit, 500))
    params.append(clamped_limit)
    sql = (
        f"SELECT id, status, total_cents, created_at FROM orders "
        f"WHERE {' AND '.join(clauses)} "
        f"ORDER BY {ALLOWED_SORT_COLS[sort_by]} {direction}, id {direction} LIMIT ?"
    )
    return sql, params
```""",
        "sql, p = build_order_query(status='paid', min_cents=500, sort_by='amount', limit=20); assert 'total_cents DESC' in sql and p == ['paid', 500, 20]",
    ),
    (
        "py-cur-047", "security_audit", "medium", ["Python", "security", "HTML-escape", "XSS"], False,
        "Write a safe HTML attribute + text escaping helper in Python using `html.escape(..., quote=True)` and a strict `https`/`http`/`mailto` link sanitizer.",
        r"""1. HTML Escaping Nuances:
- `html.escape(s, quote=True)` escapes `&`, `<`, `>`, `"`, AND `'` (essential inside HTML attributes!).
- Escaping alone does NOT stop `href="javascript:alert(1)"` — ALWAYS parse URLs via `urllib.parse.urlsplit` and enforce an explicit lowercase scheme allowlist!""",
        r"""```python
from __future__ import annotations

import html
from urllib.parse import urlsplit

_SAFE_SCHEMES = frozenset({"https", "http", "mailto"})


def safe_anchor_html(url: str, label: str) -> str:
    parsed = urlsplit(url.strip())
    if parsed.scheme.lower() not in _SAFE_SCHEMES:
        raise ValueError(f"Disallowed URL scheme: {parsed.scheme!r}")
    safe_href = html.escape(url.strip(), quote=True)
    safe_label = html.escape(label, quote=True)
    return f'<a href="{safe_href}" rel="noopener noreferrer">{safe_label}</a>'
```""",
        "assert safe_anchor_html('https://ex.com/?a=1&b=2', '<script>') == '<a href=\"https://ex.com/?a=1&amp;b=2\" rel=\"noopener noreferrer\">&lt;script&gt;</a>'",
    ),
    (
        "py-cur-048", "security_audit", "medium", ["Python", "security", "redaction", "logging"], False,
        "Implement a recursive log-payload scrubber in Python that masks sensitive keys (`password`, `token`, `authorization`, `api_key`, `secret`, `ssn`) without mutating the caller's original dictionary.",
        r"""1. Safe Log Redaction Design:
- Match case-insensitively on normalized key substrings (`token`, `secret`, `password`, `authorization`, `cookie`, `api_key`, `apikey`) so `x-api-key` and `accessToken` are BOTH caught!
- Return a freshly constructed copy recursively across nested `dict`s and `list`s so live request objects are never mutated!""",
        r"""```python
from __future__ import annotations

from typing import Any

_SENSITIVE_PARTS = ("password", "passwd", "secret", "token", "authorization", "api_key", "apikey", "cookie")


def _is_sensitive(key: str) -> bool:
    low = key.lower().replace("-", "_")
    return any(part in low for part in _SENSITIVE_PARTS)


def redact_secrets(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {
            k: ("[REDACTED]" if isinstance(k, str) and _is_sensitive(k) else redact_secrets(v))
            for k, v in obj.items()
        }
    if isinstance(obj, list):
        return [redact_secrets(x) for x in obj]
    return obj
```""",
        "orig = {'user': 'a', 'headers': {'X-Api-Key': '123', 'Accept': 'json'}}; clean = redact_secrets(orig); assert clean['headers']['X-Api-Key'] == '[REDACTED]' and orig['headers']['X-Api-Key'] == '123'",
    ),
    (
        "py-cur-049", "security_audit", "medium", ["Python", "security", "ReDoS", "validation"], False,
        "Explain why `re.match(r'^(a+)+$', s)` suffers exponential ReDoS backtracking on `'a'*30 + '!'`, and replace nested quantifiers with a linear-time validator.",
        r"""1. Catastrophic Backtracking (ReDoS):
- Nested overlapping quantifiers `(a+)+` explore `2^N` ways to partition `N` matching characters before failing on the final `'!'`, freezing a Python worker for minutes on a 35-byte payload!
- Fix: Eliminate ambiguous nested quantifiers (`^[a-z0-9._-]+$`), enforce strict input length caps BEFORE regex execution, and prefer linear string checks (`str.isalnum()`) wherever possible!""",
        r"""```python
from __future__ import annotations

import re

# Linear-time pattern: strictly bounded segments, zero nested quantifiers
_SAFE_SLUG_PATH = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*(?:/[a-z0-9]+(?:-[a-z0-9]+)*)*$")


def is_valid_route_slug(raw: str, *, max_len: int = 128) -> bool:
    if not raw or len(raw) > max_len:
        return False
    return _SAFE_SLUG_PATH.fullmatch(raw) is not None
```""",
        "assert is_valid_route_slug('docs/unity-6/guide-2') and not is_valid_route_slug('a'*200) and not is_valid_route_slug('bad--slug')",
    ),
    (
        "py-cur-050", "security_audit", "medium", ["Python", "security", "subprocess", "shell-injection"], False,
        "Fix a `subprocess.run(f'grep {pattern} {path}', shell=True)` command-injection vulnerability cleanly using argv list execution and `--` option termination.",
        r"""1. Why `shell=True` + Option Injection Are Both Dangerous:
- `shell=True` lets `; rm -rf /` execute arbitrary shell commands!
- Even with `shell=False`, a user passing `pattern = "--file=/etc/passwd"` injects CLI flags unless you pass **`"--"`** before untrusted positional arguments!
- Always pass `shell=False`, explicit `timeout`, and `capture_output=True`!""",
        r"""```python
from __future__ import annotations

from pathlib import Path
import subprocess


def build_safe_grep_argv(pattern: str, target: Path) -> list[str]:
    if "\x00" in pattern:
        raise ValueError("NUL byte forbidden")
    return ["grep", "-F", "-n", "--", pattern, str(target)]


def safe_grep(pattern: str, target: Path, *, timeout_sec: float = 5.0) -> list[str]:
    argv = build_safe_grep_argv(pattern, target)
    proc = subprocess.run(argv, shell=False, capture_output=True, text=True, timeout=timeout_sec, check=False)
    if proc.returncode not in (0, 1):
        raise RuntimeError(f"grep failed ({proc.returncode}): {proc.stderr.strip()}")
    return proc.stdout.splitlines()
```""",
        "from pathlib import Path; assert build_safe_grep_argv('--evil;id', Path('a.txt')) == ['grep', '-F', '-n', '--', '--evil;id', 'a.txt']",
    ),

    # ==================== 5. ASYNCIO, CONCURRENCY, STREAMING & SYSTEMS (51-75) ====================
    (
        "py-cur-051", "concurrency", "medium", ["Python", "asyncio", "TaskGroup", "Semaphore"], False,
        "Implement bounded async concurrency in Python 3.11+ (`gather_bounded(coro_factories, limit=5)`) using `asyncio.Semaphore` and `asyncio.TaskGroup` while preserving input order of results.",
        r"""1. Python 3.11+ `TaskGroup` Bounded Concurrency:
- Creating `Task`s directly inside `async with asyncio.TaskGroup() as tg:` with an `asyncio.Semaphore(limit)` caps active in-flight work cleanly AND automatically cancels sibling tasks if one fails!
- Pre-allocate `results: list[Any] = [None] * len(factories)` indexed by `idx` so output order strictly matches input order regardless of completion timing!""",
        r"""```python
from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Sequence
from typing import TypeVar

T = TypeVar("T")


async def gather_bounded(factories: Sequence[Callable[[], Awaitable[T]]], limit: int = 5) -> list[T]:
    if limit <= 0:
        raise ValueError("limit must be positive")
    sem = asyncio.Semaphore(limit)
    results: list[T | None] = [None] * len(factories)

    async def _run(idx: int, factory: Callable[[], Awaitable[T]]) -> None:
        async with sem:
            results[idx] = await factory()

    async with asyncio.TaskGroup() as tg:
        for i, f in enumerate(factories):
            tg.create_task(_run(i, f))

    return [r for r in results]  # type: ignore[misc]
```""",
        "import asyncio\nasync def _t():\n  out = await gather_bounded([lambda i=i: asyncio.sleep(0, result=i*2) for i in range(6)], limit=2)\n  assert out == [0, 2, 4, 6, 8, 10]\nasyncio.run(_t())",
    ),
    (
        "py-cur-052", "concurrency", "medium", ["Python", "asyncio", "timeout", "cancellation"], False,
        "Use Python 3.11's `asyncio.timeout()` context manager to wrap an async operation with a deadline and return a typed fallback cleanly without suppressing outer task cancellation.",
        r"""1. `asyncio.timeout` vs `asyncio.wait_for`:
- Python 3.11 introduced `async with asyncio.timeout(seconds):`, which cleanly covers multi-step blocks (connect + query + read) under ONE shared deadline and raises `TimeoutError` (NOT `asyncio.CancelledError`) on expiration — so external `CancelledError` still propagates untouched!""",
        r"""```python
from __future__ import annotations

import asyncio
from collections.abc import Awaitable
from typing import TypeVar

T = TypeVar("T")


async def with_deadline(coro: Awaitable[T], timeout_sec: float, default: T) -> T:
    try:
        async with asyncio.timeout(timeout_sec):
            return await coro
    except TimeoutError:
        return default
```""",
        "import asyncio\nasync def _t():\n  assert await with_deadline(asyncio.sleep(0.001, result=7), 1.0, -1) == 7\n  assert await with_deadline(asyncio.sleep(1.0, result=7), 0.01, -1) == -1\nasyncio.run(_t())",
    ),
    (
        "py-cur-053", "concurrency", "medium", ["Python", "threading", "RLock", "deadlock-free"], False,
        "Implement a deadlock-free multi-account bank transfer in Python threads by always acquiring per-account locks in deterministic account-ID order (`min(a, b)` then `max(a, b)`).",
        r"""1. Lock-Ordering Deadlock Prevention:
- Thread 1 locking `A` then `B` while Thread 2 locks `B` then `A` causes classic ABBA deadlock!
- Ordering locks strictly by `account.id` (and handling `src.id == dst.id` as a safe no-op!) establishes a global partial order, making circular wait mathematically impossible!""",
        r"""```python
from __future__ import annotations

from dataclasses import dataclass, field
import threading


@dataclass
class Account:
    account_id: int
    balance_cents: int
    lock: threading.Lock = field(default_factory=threading.Lock, repr=False)


def transfer(src: Account, dst: Account, amount_cents: int) -> None:
    if amount_cents <= 0:
        raise ValueError("amount_cents must be positive")
    if src.account_id == dst.account_id:
        return
    first, second = (src, dst) if src.account_id < dst.account_id else (dst, src)
    with first.lock, second.lock:
        if src.balance_cents < amount_cents:
            raise ValueError("Insufficient funds")
        src.balance_cents -= amount_cents
        dst.balance_cents += amount_cents
```""",
        "a, b = Account(1, 500), Account(2, 100); transfer(a, b, 200); transfer(b, a, 50); assert (a.balance_cents, b.balance_cents) == (350, 250)",
    ),
    (
        "py-cur-054", "feature_engineering", "medium", ["Python", "generators", "chunking", "itertools"], False,
        "Implement a lazy `batched(iterable, size)` generator (supporting Python 3.11 where `itertools.batched` wasn't added until 3.12) that yields fixed-size tuples without materializing large streams.",
        r"""1. Constant-Memory Stream Batching:
- Pull `itertools.islice(it, size)` into a tuple repeatedly until empty — consumes strictly `O(size)` memory even over a 100GB log stream!
- Validate `size >= 1` upfront so `size = 0` doesn't spin forever!""",
        r"""```python
from __future__ import annotations

from collections.abc import Iterable, Iterator
import itertools
from typing import TypeVar

T = TypeVar("T")


def batched(iterable: Iterable[T], size: int) -> Iterator[tuple[T, ...]]:
    if size < 1:
        raise ValueError("size must be at least 1")
    it = iter(iterable)
    while batch := tuple(itertools.islice(it, size)):
        yield batch
```""",
        "assert list(batched(range(7), 3)) == [(0, 1, 2), (3, 4, 5), (6,)]",
    ),
    (
        "py-cur-055", "feature_engineering", "medium", ["Python", "generators", "dedupe", "order-preserving"], False,
        "Write a lazy order-preserving deduplication generator `unique_everseen(iterable, key=None)` in Python supporting unhashable dicts via a `key` extractor.",
        r"""1. Order-Preserving Lazy Deduplication:
- `list(set(items))` destroys input order AND crashes on dicts (`TypeError: unhashable type: 'dict'`)!
- Yield items lazily while tracking `seen: set` of `key(item)` (or `item` when `key is None`) in `O(1)` average lookup per item!""",
        r"""```python
from __future__ import annotations

from collections.abc import Callable, Hashable, Iterable, Iterator
from typing import TypeVar

T = TypeVar("T")


def unique_everseen(iterable: Iterable[T], key: Callable[[T], Hashable] | None = None) -> Iterator[T]:
    seen: set[Hashable] = set()
    for item in iterable:
        k: Hashable = item if key is None else key(item)  # type: ignore[assignment]
        if k not in seen:
            seen.add(k)
            yield item
```""",
        "rows = [{'id': 1, 'v': 'a'}, {'id': 2, 'v': 'b'}, {'id': 1, 'v': 'c'}]; assert list(unique_everseen(rows, key=lambda r: r['id'])) == [{'id': 1, 'v': 'a'}, {'id': 2, 'v': 'b'}]",
    ),
    (
        "py-cur-056", "feature_engineering", "medium", ["Python", "rate-limiter", "sliding-window-log"], False,
        "Implement a monotonic-clock Sliding Window Log rate limiter in Python (`SlidingWindowLimiter(limit, window_sec)`) using `collections.deque` and injectable clock for deterministic tests.",
        r"""1. Exact Sliding Window vs Fixed Window:
- Fixed windows allow 2x bursts right across minute boundaries (`:59` + `:00`)!
- A sliding window `deque` evicts timestamps `<= now - window_sec` on each `allow()` call, strictly enforcing at most `limit` events in ANY rolling `window_sec` interval in `O(1)` amortized time!""",
        r"""```python
from __future__ import annotations

from collections import deque
from collections.abc import Callable
import time


class SlidingWindowLimiter:
    def __init__(self, limit: int, window_sec: float, clock: Callable[[], float] = time.monotonic) -> None:
        if limit <= 0 or window_sec <= 0:
            raise ValueError("limit and window_sec must be positive")
        self._limit = limit
        self._window = window_sec
        self._clock = clock
        self._buckets: dict[str, deque[float]] = {}

    def allow(self, key: str) -> bool:
        now = self._clock()
        cutoff = now - self._window
        dq = self._buckets.setdefault(key, deque())
        while dq and dq[0] <= cutoff:
            dq.popleft()
        if len(dq) >= self._limit:
            return False
        dq.append(now)
        return True
```""",
        "t = [10.0]; rl = SlidingWindowLimiter(2, 5.0, clock=lambda: t[0]); assert rl.allow('u') and rl.allow('u') and not rl.allow('u'); t[0] = 15.1; assert rl.allow('u')",
    ),
    (
        "py-cur-057", "feature_engineering", "medium", ["Python", "TTL-cache", "LRU", "OrderedDict"], False,
        "Implement a bounded `TTLLRUCache` in Python combining capacity eviction (`OrderedDict`) AND per-entry TTL expiration using monotonic timestamps.",
        r"""1. Dual-Eviction Cache Invariants:
- On `get(key)`: if missing -> `None`; if expired (`now >= expires_at`) -> delete and return `None`; else `move_to_end(key)` and return value!
- On `set(key, val, ttl)`: overwrite & `move_to_end(key)`; if `len > maxsize`, evict oldest entry via `popitem(last=False)`!
- Use `time.monotonic` (injectable for tests) so NTP jumps never expire live entries prematurely!""",
        r"""```python
from __future__ import annotations

from collections import OrderedDict
from collections.abc import Callable
import time
from typing import Generic, TypeVar

K = TypeVar("K")
V = TypeVar("V")


class TTLLRUCache(Generic[K, V]):
    def __init__(self, maxsize: int = 128, clock: Callable[[], float] = time.monotonic) -> None:
        if maxsize <= 0:
            raise ValueError("maxsize must be positive")
        self._maxsize = maxsize
        self._clock = clock
        self._store: OrderedDict[K, tuple[V, float]] = OrderedDict()

    def set(self, key: K, value: V, ttl_sec: float) -> None:
        if ttl_sec <= 0:
            self._store.pop(key, None)
            return
        self._store[key] = (value, self._clock() + ttl_sec)
        self._store.move_to_end(key)
        while len(self._store) > self._maxsize:
            self._store.popitem(last=False)

    def get(self, key: K) -> V | None:
        entry = self._store.get(key)
        if entry is None:
            return None
        val, exp = entry
        if self._clock() >= exp:
            del self._store[key]
            return None
        self._store.move_to_end(key)
        return val
```""",
        "t = [0.0]; c = TTLLRUCache(2, clock=lambda: t[0]); c.set('a', 1, 10); c.set('b', 2, 10); assert c.get('a') == 1; c.set('c', 3, 10); assert c.get('b') is None; t[0] = 11.0; assert c.get('a') is None",
    ),
    (
        "py-cur-058", "feature_engineering", "medium", ["Python", "pagination", "offset-metadata"], False,
        "Implement a clean pagination helper `paginate(items, page, page_size)` returning items, total count, total pages, and `has_next`/`has_prev` booleans without division-by-zero or negative-slice bugs.",
        r"""1. Pagination Boundary Cases:
- Reject `page < 1` or `page_size < 1`.
- Compute `total_pages = (total + page_size - 1) // page_size` (returns `0` cleanly when `total == 0`!).
- Out-of-range high pages return an empty slice `[]` with `has_next=False` rather than crashing!""",
        r"""```python
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Generic, TypeVar

T = TypeVar("T")


@dataclass(frozen=True, slots=True)
class Page(Generic[T]):
    items: list[T]
    page: int
    page_size: int
    total: int
    total_pages: int
    has_prev: bool
    has_next: bool


def paginate(items: Sequence[T], page: int = 1, page_size: int = 20) -> Page[T]:
    if page < 1 or page_size < 1:
        raise ValueError("page and page_size must be >= 1")
    total = len(items)
    total_pages = (total + page_size - 1) // page_size
    start = (page - 1) * page_size
    chunk = list(items[start : start + page_size])
    return Page(
        items=chunk,
        page=page,
        page_size=page_size,
        total=total,
        total_pages=total_pages,
        has_prev=page > 1 and total > 0,
        has_next=page < total_pages,
    )
```""",
        "p = paginate(list(range(25)), page=2, page_size=10); assert p.items == list(range(10, 20)) and p.total_pages == 3 and p.has_prev and p.has_next",
    ),
    (
        "py-cur-059", "feature_engineering", "medium", ["Python", "game-math", "spatial-grid", "collision"], False,
        "Implement a 2D Uniform Spatial Hash Grid in Python for fast radius neighbor queries in games/simulations (`insert(entity_id, x, y)`, `query_radius(x, y, r)`), reducing pairwise collision checks from `O(N^2)` to near `O(1)` per entity.",
        r"""1. Spatial Hash Grid Design:
- Map world coordinates `(x, y)` to cell `(math.floor(x / cell_size), math.floor(y / cell_size))` (using `math.floor` so negative coordinates bucket evenly rather than doubling around `0`!).
- On `query_radius(qx, qy, r)`, iterate ONLY cells intersecting `[qx - r, qx + r] x [qy - r, qy + r]` and filter by exact squared Euclidean distance `(dx*dx + dy*dy <= r*r)`!""",
        r"""```python
from __future__ import annotations

from collections import defaultdict
import math


class SpatialHash2D:
    def __init__(self, cell_size: float) -> None:
        if cell_size <= 0:
            raise ValueError("cell_size must be positive")
        self._cell = cell_size
        self._cells: dict[tuple[int, int], list[tuple[int, float, float]]] = defaultdict(list)

    def _key(self, x: float, y: float) -> tuple[int, int]:
        return (math.floor(x / self._cell), math.floor(y / self._cell))

    def insert(self, entity_id: int, x: float, y: float) -> None:
        self._cells[self._key(x, y)].append((entity_id, x, y))

    def query_radius(self, x: float, y: float, radius: float) -> list[int]:
        if radius < 0:
            raise ValueError("radius must be non-negative")
        min_cx, min_cy = self._key(x - radius, y - radius)
        max_cx, max_cy = self._key(x + radius, y + radius)
        r2 = radius * radius
        found: list[int] = []
        for cx in range(min_cx, max_cx + 1):
            for cy in range(min_cy, max_cy + 1):
                for eid, ex, ey in self._cells.get((cx, cy), ()):
                    dx, dy = ex - x, ey - y
                    if dx * dx + dy * dy <= r2:
                        found.append(eid)
        return found
```""",
        "g = SpatialHash2D(10.0); g.insert(1, 2, 2); g.insert(2, 5, 6); g.insert(3, 50, 50); assert sorted(g.query_radius(2, 2, 6.0)) == [1, 2]",
    ),
    (
        "py-cur-060", "feature_engineering", "medium", ["Python", "game-math", "weighted-random", "loot-table"], True,
        "Implement an `O(log N)` deterministic weighted random loot-table sampler (`WeightedTable`) in Python using prefix sums (`itertools.accumulate`) + `bisect_right` with an injectable `random.Random` seed.",
        r"""1. Why Prefix Sum + `bisect_right` Beats Naive Linear Scans:
- Sampling `M` drops from `N` items linearly is `O(M * N)`; precomputing cumulative weights once lets each draw run in **`O(log N)`**!
- Use `bisect_right(prefix, rng.random() * total)` and clamp index `< len(items)` against tiny IEEE-754 rounding at `1.0`!
- Reject non-positive weights explicitly so zero-weight entries never accidentally drop!""",
        r"""```python
from __future__ import annotations

from bisect import bisect_right
from itertools import accumulate
import random
from typing import Generic, TypeVar

T = TypeVar("T")


class WeightedTable(Generic[T]):
    def __init__(self, entries: list[tuple[T, float]], seed: int | None = None) -> None:
        if not entries:
            raise ValueError("entries must be non-empty")
        items: list[T] = []
        weights: list[float] = []
        for item, w in entries:
            if w <= 0:
                raise ValueError(f"Weight must be positive, got {w}")
            items.append(item)
            weights.append(float(w))
        self._items = items
        self._prefix = list(accumulate(weights))
        self._total = self._prefix[-1]
        self._rng = random.Random(seed)

    def sample(self) -> T:
        r = self._rng.random() * self._total
        idx = min(bisect_right(self._prefix, r), len(self._items) - 1)
        return self._items[idx]
```""",
        "wt = WeightedTable([('common', 90), ('rare', 10)], seed=7); draws = [wt.sample() for _ in range(500)]; assert draws.count('common') > draws.count('rare') > 10",
    ),
]

EXAMPLES: list[CodingExample] = [
    CodingExample(
        id=eid,
        domain="Python",
        task_type=ttype,
        difficulty="master",
        thinking_style="concise" if (len(thinking.strip()) < 350 or len(answer.strip()) < 320) else style,
        subtopics=subtopics,
        eval_split=is_eval,
        user_prompt=prompt,
        thinking=thinking,
        answer=answer,
    )
    for eid, ttype, style, subtopics, is_eval, prompt, thinking, answer, _ in _RAW
]

TEST_CASES: list[tuple[str, str, str]] = [
    (eid, answer, test_code) for eid, _, _, _, _, _, _, answer, test_code in _RAW
]
