"""30 Distinct Master-Class Python 3.11+ Algorithms, Data Structures, Parsing & Systems Examples."""

from __future__ import annotations

from builder.schema import CodingExample

# Each tuple: (id, task_type, subtopics, eval_split, user_prompt, thinking, code, explanation)
_SPECS: list[tuple[str, str, list[str], bool, str, str, str, str]] = [
    (
        "py-alg-001",
        "algorithms",
        ["Python", "Dijkstra", "graphs", "heapq", "shortest-path"],
        False,
        "Implement Dijkstra's shortest-path algorithm in Python 3.11+ returning both minimum distances and exact reconstructed path from `start` to `goal`, rejecting negative edge weights cleanly.",
        r"""1. Requirements & Edge Cases:
- Standard Dijkstra requires non-negative edge weights (`w >= 0`); negative weights break the greedy settled-node invariant -> raise `ValueError` immediately if encountered!
- Handle `start == goal` (`distance = 0.0, path = [start]`), unreachable `goal` (`None`), and stale heap entries cleanly (`if dist > best[u]: continue` avoids O(N) heap decrease-key!).
- Time complexity: `O((V + E) log V)`, space: `O(V)`.
2. Trace:
- Push `(0.0, start)`, track `best: dict[str, float]` and `parent: dict[str, str]`.
- Early exit as soon as `goal` is popped with its settled shortest distance!""",
        r'''from __future__ import annotations

import heapq
from collections.abc import Mapping, Sequence


def dijkstra_shortest_path(
    graph: Mapping[str, Sequence[tuple[str, float]]],
    start: str,
    goal: str,
) -> tuple[float, list[str]] | None:
    if start == goal:
        return (0.0, [start])

    best: dict[str, float] = {start: 0.0}
    parent: dict[str, str] = {}
    heap: list[tuple[float, str]] = [(0.0, start)]

    while heap:
        dist, node = heapq.heappop(heap)
        if dist > best.get(node, float("inf")):
            continue  # Stale heap entry
        if node == goal:
            path = [goal]
            cur = goal
            while cur in parent:
                cur = parent[cur]
                path.append(cur)
            path.reverse()
            return (dist, path)

        for nxt, weight in graph.get(node, ()):
            if weight < 0:
                raise ValueError(f"Negative edge weight ({weight}) is invalid for Dijkstra")
            cand = dist + weight
            if cand < best.get(nxt, float("inf")):
                best[nxt] = cand
                parent[nxt] = node
                heapq.heappush(heap, (cand, nxt))

    return None
''',
        "Uses lazy stale-entry skipping (`dist > best[node]`) for `O((V + E) log V)` performance, guards against negative weights, and reconstructs the exact path on early exit when `goal` settles.",
    ),
    (
        "py-alg-002",
        "algorithms",
        ["Python", "topological-sort", "Kahn", "DAG", "cycle-detection"],
        False,
        "Write a deterministic Kahn's topological sort in Python 3.11+ that breaks ties lexicographically using a min-heap and raises a `ValueError` listing remaining cyclic nodes if a cycle exists.",
        r"""1. Edge Cases:
- Standard `deque` Kahn's sort depends on dict iteration order; using `heapq` gives deterministic lexicographical ordering across runs!
- Include nodes appearing ONLY as dependencies (`dst`) that might not be keys in `edges`!
- Avoid double-counting duplicate edges (`u -> v` repeated) by deduplicating neighbor sets.
- If `len(order) != len(nodes)`, the remaining nodes with `in_degree > 0` contain at least one cycle -> raise `ValueError`!""",
        r'''from __future__ import annotations

import heapq
from collections.abc import Iterable, Mapping


def topological_sort(edges: Mapping[str, Iterable[str]]) -> list[str]:
    adj: dict[str, set[str]] = {}
    in_degree: dict[str, int] = {}

    for u, neighbors in edges.items():
        adj.setdefault(u, set())
        in_degree.setdefault(u, 0)
        for v in neighbors:
            adj.setdefault(v, set())
            in_degree.setdefault(v, 0)
            if v not in adj[u]:
                adj[u].add(v)
                in_degree[v] += 1

    ready = [n for n, deg in in_degree.items() if deg == 0]
    heapq.heapify(ready)
    order: list[str] = []

    while ready:
        node = heapq.heappop(ready)
        order.append(node)
        for nxt in adj[node]:
            in_degree[nxt] -= 1
            if in_degree[nxt] == 0:
                heapq.heappush(ready, nxt)

    if len(order) != len(in_degree):
        blocked = sorted(n for n, deg in in_degree.items() if deg > 0)
        raise ValueError(f"Cycle detected involving nodes: {blocked}")
    return order
''',
        "Deduplicates edges, guarantees deterministic lexicographical order via `heapq`, and reports the exact nodes blocked by any dependency cycle.",
    ),
    (
        "py-alg-003",
        "algorithms",
        ["Python", "union-find", "DSU", "path-compression"],
        False,
        "Implement a Disjoint Set Union (Union-Find) in Python 3.11+ with iterative path halving, union by size, component count tracking, and `component_size(x)` in near-O(1) amortized time.",
        r"""1. Design & Pitfalls:
- Recursive `find()` hits Python's 1000-frame recursion limit on deep chains before compression! Iterative path compression (halving `parent[x] = parent[parent[x]]`) guarantees zero stack overflow and `O(alpha(N))` amortized time!
- Validate indices `0 <= x < n` clearly.
- Track `_components` count and `_size` array so `component_size(x)` and `components` are O(1)!""",
        r'''from __future__ import annotations


class DisjointSet:
    __slots__ = ("_parent", "_size", "_components")

    def __init__(self, n: int) -> None:
        if n < 0:
            raise ValueError("n must be non-negative")
        self._parent = list(range(n))
        self._size = [1] * n
        self._components = n

    @property
    def components(self) -> int:
        return self._components

    def find(self, x: int) -> int:
        if not (0 <= x < len(self._parent)):
            raise IndexError(f"Element {x} out of range")
        while self._parent[x] != x:
            self._parent[x] = self._parent[self._parent[x]]  # Path halving
            x = self._parent[x]
        return x

    def union(self, a: int, b: int) -> bool:
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return False
        if self._size[ra] < self._size[rb]:
            ra, rb = rb, ra
        self._parent[rb] = ra
        self._size[ra] += self._size[rb]
        self._components -= 1
        return True

    def connected(self, a: int, b: int) -> bool:
        return self.find(a) == self.find(b)

    def component_size(self, x: int) -> int:
        return self._size[self.find(x)]
''',
        "Iterative path halving avoids Python recursion limits while union-by-size delivers `O(α(n))` amortized operations and O(1) component queries.",
    ),
    (
        "py-alg-004",
        "algorithms",
        ["Python", "Trie", "autocomplete", "prefix-search"],
        False,
        "Build a memory-compact Trie in Python 3.11+ supporting `insert(word, weight)`, exact `contains(word)`, `delete(word)` (pruning orphaned nodes), and top-`k` weighted prefix autocomplete.",
        r"""1. Design & Edge Cases:
- Use `__slots__` on `_TrieNode` to cut per-node RAM overhead significantly.
- For `delete(word)`: must NOT delete nodes shared by longer words or prefixes; walk path onto stack and prune only nodes with `not node.children and node.weight is None`!
- For `autocomplete(prefix, limit)`: traverse to prefix node (`O(len(prefix))`), DFS subtree collecting `(word, weight)`, return top `k` via `heapq.nlargest` (deterministic tie-break on word ascending!).""",
        r'''from __future__ import annotations

import heapq


class _TrieNode:
    __slots__ = ("children", "weight")

    def __init__(self) -> None:
        self.children: dict[str, _TrieNode] = {}
        self.weight: int | None = None


class WeightedTrie:
    def __init__(self) -> None:
        self._root = _TrieNode()

    def insert(self, word: str, weight: int = 1) -> None:
        node = self._root
        for ch in word:
            nxt = node.children.get(ch)
            if nxt is None:
                nxt = _TrieNode()
                node.children[ch] = nxt
            node = nxt
        node.weight = weight

    def contains(self, word: str) -> bool:
        node = self._traverse(word)
        return node is not None and node.weight is not None

    def delete(self, word: str) -> bool:
        path: list[tuple[_TrieNode, str]] = []
        node = self._root
        for ch in word:
            nxt = node.children.get(ch)
            if nxt is None:
                return False
            path.append((node, ch))
            node = nxt
        if node.weight is None:
            return False
        node.weight = None
        for parent, ch in reversed(path):
            child = parent.children[ch]
            if child.weight is None and not child.children:
                del parent.children[ch]
            else:
                break
        return True

    def autocomplete(self, prefix: str, limit: int = 5) -> list[tuple[str, int]]:
        if limit <= 0:
            return []
        start = self._traverse(prefix)
        if start is None:
            return []
        matches: list[tuple[str, int]] = []
        stack: list[tuple[_TrieNode, str]] = [(start, prefix)]
        while stack:
            cur, text = stack.pop()
            if cur.weight is not None:
                matches.append((text, cur.weight))
            for ch, child in cur.children.items():
                stack.append((child, text + ch))
        return heapq.nsmallest(limit, matches, key=lambda item: (-item[1], item[0]))

    def _traverse(self, prefix: str) -> _TrieNode | None:
        node = self._root
        for ch in prefix:
            node = node.children.get(ch)
            if node is None:
                return None
        return node
''',
        "Iterative DFS prevents stack overflow on long strings, `delete()` prunes orphaned branches cleanly, and `autocomplete()` ranks deterministically by descending weight then lexicographical order.",
    ),
    (
        "py-alg-005",
        "algorithms",
        ["Python", "Fenwick-Tree", "BIT", "range-sum"],
        False,
        "Implement a Fenwick Tree (Binary Indexed Tree) in Python 3.11+ with O(N) linear construction, O(log N) point update/set, O(log N) inclusive range sum `[left, right]`, and bounds validation.",
        r"""1. Key Engineering Invariants:
- Naive construction calls `add()` N times (`O(N log N)`); linear construction adds `tree[i]` directly into `tree[i + (i & -i)]` in exact `O(N)`!
- Keep a parallel `_values` array so `set(index, new_val)` computes `delta = new_val - _values[index]` cleanly in O(1) before updating the BIT.
- Validate `0 <= left <= right < n` to catch silent negative-index bugs in Python!""",
        r'''from __future__ import annotations

from collections.abc import Sequence


class FenwickTree:
    __slots__ = ("_n", "_values", "_tree")

    def __init__(self, values: Sequence[int]) -> None:
        self._n = len(values)
        self._values = list(values)
        self._tree = [0] * (self._n + 1)
        for i, val in enumerate(values, start=1):
            self._tree[i] += val
            parent = i + (i & -i)
            if parent <= self._n:
                self._tree[parent] += self._tree[i]

    def add(self, index: int, delta: int) -> None:
        if not (0 <= index < self._n):
            raise IndexError(f"Index {index} out of range [0, {self._n})")
        self._values[index] += delta
        i = index + 1
        while i <= self._n:
            self._tree[i] += delta
            i += i & -i

    def set(self, index: int, value: int) -> None:
        if not (0 <= index < self._n):
            raise IndexError(f"Index {index} out of range [0, {self._n})")
        self.add(index, value - self._values[index])

    def prefix_sum(self, right_inclusive: int) -> int:
        if right_inclusive < 0:
            return 0
        i = min(right_inclusive + 1, self._n)
        total = 0
        while i > 0:
            total += self._tree[i]
            i -= i & -i
        return total

    def range_sum(self, left: int, right: int) -> int:
        if not (0 <= left <= right < self._n):
            raise IndexError(f"Invalid range [{left}, {right}] for size {self._n}")
        return self.prefix_sum(right) - self.prefix_sum(left - 1)
''',
        "Builds in `O(N)` time, guards against Python's negative-index wrap-around, and answers point updates and inclusive range sums in `O(log N)`.",
    ),
    (
        "py-alg-006",
        "algorithms",
        ["Python", "A-star", "pathfinding", "grid", "game-dev"],
        False,
        "Write an A* 4-directional grid pathfinder in Python 3.11+ using Manhattan heuristic, avoiding obstacles (`1`), handling invalid/blocked start or goal cells, and returning the shortest coordinate path.",
        r"""1. Correctness & Edge Cases:
- Admissible heuristic for 4-directional unit-cost grids: Manhattan distance `abs(r1 - r2) + abs(c1 - c2)`. Never overestimates -> guarantees optimal shortest path!
- Validate non-empty rectangular grid, bounds of `start` and `goal`, and check that neither `start` nor `goal` is blocked (`grid[r][c] != 0`).
- Tie-break heap `(f_score, h_score, counter, pos)` so closer-to-goal nodes expand first cleanly!""",
        r'''from __future__ import annotations

import heapq
from collections.abc import Sequence

Point = tuple[int, int]


def astar_grid(
    grid: Sequence[Sequence[int]],
    start: Point,
    goal: Point,
) -> list[Point] | None:
    if not grid or not grid[0]:
        return None
    rows, cols = len(grid), len(grid[0])

    def passable(p: Point) -> bool:
        r, c = p
        return 0 <= r < rows and 0 <= c < cols and grid[r][c] == 0

    if not passable(start) or not passable(goal):
        return None
    if start == goal:
        return [start]

    def h(p: Point) -> int:
        return abs(p[0] - goal[0]) + abs(p[1] - goal[1])

    g_score: dict[Point, int] = {start: 0}
    came_from: dict[Point, Point] = {}
    open_heap: list[tuple[int, int, Point]] = [(h(start), 0, start)]

    while open_heap:
        _, cur_g, cur = heapq.heappop(open_heap)
        if cur_g > g_score.get(cur, 10**18):
            continue
        if cur == goal:
            path = [goal]
            while cur in came_from:
                cur = came_from[cur]
                path.append(cur)
            path.reverse()
            return path

        r, c = cur
        for nr, nc in ((r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1)):
            nxt = (nr, nc)
            if not passable(nxt):
                continue
            tentative_g = cur_g + 1
            if tentative_g < g_score.get(nxt, 10**18):
                g_score[nxt] = tentative_g
                came_from[nxt] = cur
                heapq.heappush(open_heap, (tentative_g + h(nxt), tentative_g, nxt))

    return None
''',
        "Guarantees optimal shortest paths on 4-directional grids with an admissible Manhattan heuristic and lazy heap deduplication.",
    ),
    (
        "py-alg-007",
        "algorithms",
        ["Python", "consistent-hashing", "distributed-systems", "bisect"],
        False,
        "Implement a Consistent Hashing Ring in Python 3.11+ with configurable virtual nodes (`vnodes`), deterministic SHA-256 ring placement, O(log(N*V)) key lookup via `bisect`, and replication factor lookup returning distinct physical nodes.",
        r"""1. Distributed Systems Pitfalls:
- NEVER use Python's built-in `hash()` for consistent hashing — `PYTHONHASHSEED` randomizes it per process, breaking cross-process routing! Use deterministic `hashlib.sha256`!
- Virtual nodes (`replicas`, e.g., 150) prevent hot-spot skew when physical nodes are small (e.g., 3–10 servers).
- `get_nodes(key, count)` for replication MUST return **distinct physical nodes** (skipping consecutive vnodes belonging to the same server) and cap at `len(physical_nodes)`!""",
        r'''from __future__ import annotations

import bisect
import hashlib


class ConsistentHashRing:
    def __init__(self, replicas: int = 100) -> None:
        if replicas < 1:
            raise ValueError("replicas must be >= 1")
        self._replicas = replicas
        self._ring_keys: list[int] = []
        self._ring_map: dict[int, str] = {}
        self._nodes: set[str] = set()

    @staticmethod
    def _hash(key: str) -> int:
        digest = hashlib.sha256(key.encode("utf-8")).digest()
        return int.from_bytes(digest[:8], "big")

    def add_node(self, node: str) -> None:
        if node in self._nodes:
            return
        self._nodes.add(node)
        for i in range(self._replicas):
            h = self._hash(f"{node}#{i}")
            while h in self._ring_map:
                h = (h + 1) & 0xFFFFFFFFFFFFFFFF
            self._ring_map[h] = node
            bisect.insort(self._ring_keys, h)

    def remove_node(self, node: str) -> None:
        if node not in self._nodes:
            return
        self._nodes.remove(node)
        self._ring_map = {h: n for h, n in self._ring_map.items() if n != node}
        self._ring_keys = sorted(self._ring_map.keys())

    def get_nodes(self, key: str, count: int = 1) -> list[str]:
        if not self._ring_keys or count <= 0:
            return []
        target = min(count, len(self._nodes))
        idx = bisect.bisect_left(self._ring_keys, self._hash(key))
        n_ring = len(self._ring_keys)
        result: list[str] = []
        seen: set[str] = set()
        for step in range(n_ring):
            node = self._ring_map[self._ring_keys[(idx + step) % n_ring]]
            if node not in seen:
                seen.add(node)
                result.append(node)
                if len(result) == target:
                    break
        return result
''',
        "Uses deterministic SHA-256 hashing (immune to `PYTHONHASHSEED`), handles hash collisions cleanly, and returns distinct physical replicas via `bisect`.",
    ),
    (
        "py-alg-008",
        "algorithms",
        ["Python", "parser", "shunting-yard", "math-evaluator", "safe-eval"],
        False,
        "Build a safe arithmetic expression evaluator in Python 3.11+ (NO `eval()`!) using the Shunting-Yard algorithm supporting `+`, `-`, `*`, `/`, `^` (right-associative), unary minus, decimals, and parentheses, rejecting malformed expressions cleanly.",
        r"""1. Security & Parsing Edge Cases:
- Never use `eval()` (arbitrary code execution!).
- **Unary minus** (`-3 + 5`, `2 * -4`, `-(1 + 2)`): distinguishable from binary minus because unary minus occurs at expression start, immediately after `(`, or immediately after another operator! Represent it as distinct unary operator `u-` with higher precedence than `*`/`/` (or equal to unary binding: careful with `-2^2` -> standard math binds `^` tighter than unary `-` so `-2^2 = -4`, while `(-2)^2 = 4`!).
- **Right-associativity of `^`**: `2^3^2 == 2^(3^2) == 512`, NOT `(2^3)^2 == 64`!
- Detect mismatched parentheses, empty input, division by zero, and leftover operands cleanly!""",
        r'''from __future__ import annotations

import re

_TOKEN_RE = re.compile(r"\s*(?:(\d+(?:\.\d+)?)|([+\-*/^()]))")


def evaluate_expression(expr: str) -> float:
    tokens: list[str] = []
    pos = 0
    while pos < len(expr):
        if expr[pos].isspace():
            pos += 1
            continue
        m = _TOKEN_RE.match(expr, pos)
        if not m:
            raise ValueError(f"Unexpected character at index {pos}: {expr[pos]!r}")
        tok = m.group(1) or m.group(2)
        tokens.append(tok)
        pos = m.end()

    if not tokens:
        raise ValueError("Empty expression")

    prec = {"+": 1, "-": 1, "*": 2, "/": 2, "u-": 3, "^": 4}
    right_assoc = {"^", "u-"}

    output: list[str | float] = []
    ops: list[str] = []
    expect_value = True

    for tok in tokens:
        if tok[0].isdigit():
            if not expect_value:
                raise ValueError(f"Unexpected number {tok!r}")
            output.append(float(tok))
            expect_value = False
        elif tok == "(":
            if not expect_value:
                raise ValueError("Missing operator before '('")
            ops.append(tok)
            expect_value = True
        elif tok == ")":
            if expect_value:
                raise ValueError("Unexpected ')'")
            while ops and ops[-1] != "(":
                output.append(ops.pop())
            if not ops:
                raise ValueError("Mismatched ')'")
            ops.pop()
            expect_value = False
        else:
            op = "u-" if (tok == "-" and expect_value) else tok
            if op != "u-" and expect_value:
                raise ValueError(f"Unexpected operator {tok!r}")
            while ops and ops[-1] != "(":
                top = ops[-1]
                if (op not in right_assoc and prec[top] >= prec[op]) or (
                    op in right_assoc and prec[top] > prec[op]
                ):
                    output.append(ops.pop())
                else:
                    break
            ops.append(op)
            expect_value = True

    if expect_value:
        raise ValueError("Expression ends with incomplete operand")
    while ops:
        top = ops.pop()
        if top == "(":
            raise ValueError("Unclosed '('")
        output.append(top)

    stack: list[float] = []
    for item in output:
        if isinstance(item, float):
            stack.append(item)
        elif item == "u-":
            stack.append(-stack.pop())
        else:
            b, a = stack.pop(), stack.pop()
            if item == "+":
                stack.append(a + b)
            elif item == "-":
                stack.append(a - b)
            elif item == "*":
                stack.append(a * b)
            elif item == "/":
                if b == 0.0:
                    raise ZeroDivisionError("Division by zero")
                stack.append(a / b)
            elif item == "^":
                stack.append(a**b)

    if len(stack) != 1:
        raise ValueError("Malformed expression")
    return stack[0]
''',
        "Zero-`eval` Shunting-Yard evaluator properly handling unary minus, right-associative exponentiation (`2^3^2 == 512`), parentheses validation, and division by zero.",
    ),
    (
        "py-alg-009",
        "algorithms",
        ["Python", "intervals", "sweep-line", "scheduling"],
        False,
        "Write two production interval helpers in Python 3.11+: `merge_intervals(intervals)` (merging overlapping/adjacent half-open `[start, end)`) and `min_meeting_rooms(intervals)` using an exact sweep-line algorithm.",
        r"""1. Half-Open Interval Invariants `[start, end)`:
- Validate `start <= end` (reject invalid inverted intervals; skip zero-length `[t, t)` in room counting!).
- For `[start, end)` sweep-line: if Meeting A ends at `10` and Meeting B starts at `10`, they do NOT overlap and can share 1 room! Therefore, at identical timestamp `t`, process **END (`-1`) events BEFORE START (`+1`) events** (`sort()` naturally puts `(10, -1)` before `(10, +1)`!).
- Both run in `O(N log N)` time.""",
        r'''from __future__ import annotations

from collections.abc import Sequence

Interval = tuple[int, int]


def merge_intervals(intervals: Sequence[Interval]) -> list[Interval]:
    if not intervals:
        return []
    for s, e in intervals:
        if s > e:
            raise ValueError(f"Invalid interval: ({s}, {e})")
    ordered = sorted(intervals)
    merged: list[Interval] = [ordered[0]]
    for s, e in ordered[1:]:
        prev_s, prev_e = merged[-1]
        if s <= prev_e:
            merged[-1] = (prev_s, max(prev_e, e))
        else:
            merged.append((s, e))
    return merged


def min_meeting_rooms(intervals: Sequence[Interval]) -> int:
    events: list[tuple[int, int]] = []
    for s, e in intervals:
        if s > e:
            raise ValueError(f"Invalid interval: ({s}, {e})")
        if s == e:
            continue
        events.append((s, 1))
        events.append((e, -1))  # -1 sorts before +1 at the same timestamp

    events.sort()
    active = 0
    peak = 0
    for _, delta in events:
        active += delta
        if active > peak:
            peak = active
    return peak
''',
        "Sorting `(time, delta)` places `-1` end events ahead of `+1` start events at boundary timestamps so back-to-back `[9, 10)` and `[10, 11)` meetings reuse the same room.",
    ),
    (
        "py-alg-010",
        "algorithms",
        ["Python", "dynamic-programming", "Levenshtein", "edit-distance"],
        False,
        "Implement space-optimized Levenshtein edit distance in Python 3.11+ using `O(min(m, n))` memory rather than an `O(m*n)` matrix.",
        r"""1. Complexity & Edge Cases:
- Swap strings if `len(a) < len(b)` so the inner DP row always has length `min(len(a), len(b)) + 1`!
- Handle empty strings in `O(1)`.
- Use two rolling rows (`prev`, `curr`) to compute `insert`, `delete`, `substitute` cleanly without overwriting needed diagonal values.
2. Edge Cases & Trace:
- Identical strings short-circuit in O(N) equality check (`0`).
- Verify `kitten -> sitting`: `k->s` (1), `e->i` (2), insert `g` (3) -> exact distance `3`.
- Works seamlessly on multi-byte Unicode strings because Python iterates Unicode codepoints.""",
        r'''from __future__ import annotations


def levenshtein_distance(a: str, b: str) -> int:
    if a == b:
        return 0
    if len(a) < len(b):
        a, b = b, a
    if not b:
        return len(a)

    prev = list(range(len(b) + 1))
    for i, ch_a in enumerate(a, start=1):
        curr = [i] + [0] * len(b)
        for j, ch_b in enumerate(b, start=1):
            cost = 0 if ch_a == ch_b else 1
            curr[j] = min(
                prev[j] + 1,      # delete
                curr[j - 1] + 1,  # insert
                prev[j - 1] + cost,  # substitute
            )
        prev = curr
    return prev[-1]
''',
        "Guarantees `O(min(len(a), len(b)))` memory by always iterating the shorter string across the rolling DP row.",
    ),
    (
        "py-alg-011",
        "algorithms",
        ["Python", "KMP", "string-search", "linear-time"],
        False,
        "Implement the Knuth-Morris-Pratt (KMP) substring search algorithm in Python 3.11+ returning all (including overlapping) starting indices of `pattern` in `text` in strict `O(N + M)` worst-case time.",
        r"""1. Why KMP & Edge Cases:
- Naive search degrades to `O(N * M)` on adversarial inputs (`"aaaa...ab"`). KMP builds the LPS (Longest Prefix-Suffix) table in `O(M)` and scans `text` in `O(N)` with zero backtracking!
- Handle empty `pattern` (`ValueError` or defined contract -> raise `ValueError` so callers never hit infinite empty matches!).
- Upon a full match (`j == len(pattern)`), record `i - j + 1` AND fall back via `j = lps[j - 1]` so overlapping matches (e.g., `"aba"` in `"ababa"` -> `[0, 2]`) are found cleanly!""",
        r'''from __future__ import annotations


def kmp_find_all(text: str, pattern: str) -> list[int]:
    if not pattern:
        raise ValueError("pattern must be non-empty")
    m = len(pattern)
    if m > len(text):
        return []

    lps = [0] * m
    length = 0
    i = 1
    while i < m:
        if pattern[i] == pattern[length]:
            length += 1
            lps[i] = length
            i += 1
        elif length != 0:
            length = lps[length - 1]
        else:
            lps[i] = 0
            i += 1

    matches: list[int] = []
    j = 0
    for idx, ch in enumerate(text):
        while j > 0 and ch != pattern[j]:
            j = lps[j - 1]
        if ch == pattern[j]:
            j += 1
            if j == m:
                matches.append(idx - m + 1)
                j = lps[j - 1]
    return matches
''',
        "Runs in guaranteed `O(N + M)` time even on repetitive inputs and captures overlapping occurrences via `j = lps[j - 1]`.",
    ),
    (
        "py-alg-012",
        "algorithms",
        ["Python", "Tarjan", "SCC", "graphs", "iterative"],
        False,
        "Implement Tarjan's Strongly Connected Components (SCC) algorithm in Python 3.11+ to decompose any directed graph into SCCs in `O(V + E)` time without hitting Python's recursion limit.",
        r"""1. Why Iterative Tarjan Matters in Python:
- Standard recursive Tarjan crashes with `RecursionError` on dependency graphs with >1,000 nodes!
- Maintain an explicit call stack storing `(node, neighbor_iter)` alongside `index_map`, `lowlink`, `on_stack`, and `scc_stack`.
- Ensure nodes appearing only as edge targets are also included in the vertex set!""",
        r'''from __future__ import annotations

from collections.abc import Iterable, Mapping


def tarjan_scc(graph: Mapping[str, Iterable[str]]) -> list[list[str]]:
    nodes: dict[str, list[str]] = {}
    for u, nbrs in graph.items():
        nodes.setdefault(u, [])
        for v in nbrs:
            nodes[u].append(v)
            nodes.setdefault(v, [])

    index_counter = 0
    indices: dict[str, int] = {}
    lowlink: dict[str, int] = {}
    on_stack: set[str] = set()
    scc_stack: list[str] = []
    components: list[list[str]] = []

    for root in nodes:
        if root in indices:
            continue
        call_stack: list[tuple[str, int]] = [(root, 0)]
        indices[root] = lowlink[root] = index_counter
        index_counter += 1
        scc_stack.append(root)
        on_stack.add(root)

        while call_stack:
            u, pos = call_stack[-1]
            nbrs = nodes[u]
            if pos < len(nbrs):
                call_stack[-1] = (u, pos + 1)
                v = nbrs[pos]
                if v not in indices:
                    indices[v] = lowlink[v] = index_counter
                    index_counter += 1
                    scc_stack.append(v)
                    on_stack.add(v)
                    call_stack.append((v, 0))
                elif v in on_stack:
                    lowlink[u] = min(lowlink[u], indices[v])
            else:
                call_stack.pop()
                if call_stack:
                    parent = call_stack[-1][0]
                    lowlink[parent] = min(lowlink[parent], lowlink[u])
                if lowlink[u] == indices[u]:
                    comp: list[str] = []
                    while True:
                        w = scc_stack.pop()
                        on_stack.remove(w)
                        comp.append(w)
                        if w == u:
                            break
                    components.append(comp)

    return components
''',
        "Iterative Tarjan avoids Python's 1,000-frame recursion limit while computing all strongly connected components in `O(V + E)` time.",
    ),
    (
        "py-alg-013",
        "algorithms",
        ["Python", "circuit-breaker", "resilience", "state-machine"],
        False,
        "Implement a thread-safe Circuit Breaker (`CLOSED -> OPEN -> HALF_OPEN`) in Python 3.11+ using `time.monotonic()`, bounding half-open probe concurrency so a recovering service isn't flooded.",
        r"""1. Production Resilience Traps:
- Never use `time.time()` (NTP clock jumps break cooldown!). Use injectable `clock = time.monotonic`.
- **Half-Open Thundering Herd**: When cooldown expires and 50 threads arrive simultaneously, only ONE (or `half_open_max_calls`) probe should pass through; all other concurrent callers fail fast with `CircuitOpenError` until the probe succeeds or fails!
- Lock only around state transitions (NEVER hold the lock while executing `fn()`!).""",
        r'''from __future__ import annotations

import threading
import time
from collections.abc import Callable
from enum import Enum
from typing import TypeVar

T = TypeVar("T")


class CircuitState(str, Enum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


class CircuitOpenError(RuntimeError):
    pass


class CircuitBreaker:
    def __init__(
        self,
        *,
        failure_threshold: int = 5,
        recovery_timeout_sec: float = 30.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._failure_threshold = max(1, failure_threshold)
        self._recovery_timeout = max(0.1, recovery_timeout_sec)
        self._clock = clock
        self._lock = threading.Lock()
        self._state = CircuitState.CLOSED
        self._failures = 0
        self._opened_at = 0.0
        self._probe_in_flight = False

    @property
    def state(self) -> CircuitState:
        with self._lock:
            if (
                self._state == CircuitState.OPEN
                and (self._clock() - self._opened_at) >= self._recovery_timeout
            ):
                return CircuitState.HALF_OPEN
            return self._state

    def call(self, fn: Callable[[], T]) -> T:
        with self._lock:
            now = self._clock()
            if self._state == CircuitState.OPEN:
                if (now - self._opened_at) < self._recovery_timeout:
                    raise CircuitOpenError("Circuit breaker is OPEN")
                self._state = CircuitState.HALF_OPEN
                self._probe_in_flight = False

            if self._state == CircuitState.HALF_OPEN:
                if self._probe_in_flight:
                    raise CircuitOpenError("Circuit breaker probe already in flight")
                self._probe_in_flight = True

        try:
            result = fn()
        except Exception:
            with self._lock:
                self._probe_in_flight = False
                self._failures += 1
                if self._state == CircuitState.HALF_OPEN or self._failures >= self._failure_threshold:
                    self._state = CircuitState.OPEN
                    self._opened_at = self._clock()
            raise
        else:
            with self._lock:
                self._probe_in_flight = False
                self._failures = 0
                self._state = CircuitState.CLOSED
            return result
''',
        "Locks only around state checks/transitions (never around I/O), uses `time.monotonic()`, and permits only a single in-flight probe during `HALF_OPEN` recovery.",
    ),
    (
        "py-alg-014",
        "algorithms",
        ["Python", "LFU-cache", "O1-data-structure"],
        False,
        "Implement an exact O(1) LFU (Least Frequently Used) Cache with LRU tie-breaking in Python 3.11+ supporting `get(key)` and `put(key, value)` with `capacity >= 0`.",
        r"""1. Exact O(1) LFU Architecture:
- Map `key -> (value, freq)` in `_items`.
- Map `freq -> OrderedDict[key, None]` in `_freq_buckets` (preserves LRU order within the exact same frequency in O(1) via `popitem(last=False)` and `del bucket[key]`!).
- Track `_min_freq`: on `get`/`update`, move `key` from `freq` to `freq + 1`; if `_freq_buckets[freq]` becomes empty and `freq == _min_freq`, increment `_min_freq`! On new `put`, evict `_freq_buckets[_min_freq].popitem(last=False)` if full and reset `_min_freq = 1`!
- Handle `capacity == 0` gracefully (all `put` calls are no-ops, `get` returns `None`).""",
        r'''from __future__ import annotations

from collections import OrderedDict
from typing import Generic, TypeVar

K = TypeVar("K")
V = TypeVar("V")


class LFUCache(Generic[K, V]):
    def __init__(self, capacity: int) -> None:
        if capacity < 0:
            raise ValueError("capacity must be >= 0")
        self._cap = capacity
        self._items: dict[K, tuple[V, int]] = {}
        self._buckets: dict[int, OrderedDict[K, None]] = {}
        self._min_freq = 0

    def _bump(self, key: K, new_value: V | None = None) -> V:
        val, freq = self._items[key]
        if new_value is not None:
            val = new_value
        bucket = self._buckets[freq]
        del bucket[key]
        if not bucket:
            del self._buckets[freq]
            if self._min_freq == freq:
                self._min_freq += 1

        next_freq = freq + 1
        self._items[key] = (val, next_freq)
        self._buckets.setdefault(next_freq, OrderedDict())[key] = None
        return val

    def get(self, key: K) -> V | None:
        if key not in self._items:
            return None
        return self._bump(key)

    def put(self, key: K, value: V) -> None:
        if self._cap == 0:
            return
        if key in self._items:
            self._bump(key, value)
            return

        if len(self._items) >= self._cap:
            evict_bucket = self._buckets[self._min_freq]
            evicted_key, _ = evict_bucket.popitem(last=False)
            if not evict_bucket:
                del self._buckets[self._min_freq]
            del self._items[evicted_key]

        self._items[key] = (value, 1)
        self._buckets.setdefault(1, OrderedDict())[key] = None
        self._min_freq = 1
''',
        "Maintains frequency buckets with `OrderedDict` so `get`, `put`, frequency promotion, and LFU+LRU tie-break eviction all execute in strict `O(1)` time.",
    ),
    (
        "py-alg-015",
        "algorithms",
        ["Python", "sliding-window", "rate-limiter", "monotonic"],
        False,
        "Implement an exact per-client Sliding-Window Log Rate Limiter in Python 3.11+ that automatically evicts stale clients so memory cannot grow unbounded under DDoS or high-cardinality IPs.",
        r"""1. Production Rate-Limiter Hazards:
- Using `time.time()` breaks on wall-clock adjustments -> use `time.monotonic()`.
- Storing a `deque` per IP without pruning idle keys leaks gigabytes of RAM under bot traffic -> keep an `OrderedDict` of active clients, evicting expired deques & capping `max_clients` via LRU!
- Return `(allowed: bool, retry_after_sec: float)` so HTTP APIs can emit an accurate `Retry-After` header!""",
        r'''from __future__ import annotations

import time
from collections import OrderedDict, deque
from collections.abc import Callable


class SlidingWindowRateLimiter:
    def __init__(
        self,
        max_requests: int,
        window_sec: float,
        *,
        max_clients: int = 50_000,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if max_requests < 1 or window_sec <= 0:
            raise ValueError("max_requests >= 1 and window_sec > 0 required")
        self._limit = max_requests
        self._window = window_sec
        self._max_clients = max(1, max_clients)
        self._clock = clock
        self._logs: OrderedDict[str, deque[float]] = OrderedDict()

    def allow(self, client_id: str) -> tuple[bool, float]:
        now = self._clock()
        cutoff = now - self._window

        log = self._logs.get(client_id)
        if log is None:
            if len(self._logs) >= self._max_clients:
                self._logs.popitem(last=False)
            log = deque()
            self._logs[client_id] = log
        else:
            self._logs.move_to_end(client_id)

        while log and log[0] <= cutoff:
            log.popleft()

        if len(log) >= self._limit:
            retry_after = max(0.0, (log[0] + self._window) - now)
            return (False, retry_after)

        log.append(now)
        return (True, 0.0)
''',
        "Bounds memory under high-cardinality traffic via an LRU-capped `OrderedDict`, avoids wall-clock drift with `time.monotonic()`, and computes exact `Retry-After` durations.",
    ),
    (
        "py-alg-016",
        "algorithms",
        ["Python", "semver", "version-sorting", "parsing"],
        False,
        "Implement a SemVer 2.0.0 parser and total-ordering comparator in Python 3.11+ handling `major.minor.patch`, pre-release identifiers (`1.0.0-alpha.1 < 1.0.0-alpha.beta < 1.0.0`), and ignoring build metadata (`+build.123`) during precedence checks.",
        r"""1. SemVer 2.0.0 Specification Rules (Commonly Messed Up!):
- Leading zeros in numeric identifiers (`01.2.3` or `1.0.0-01`) are **INVALID** in SemVer 2.0.0!
- Build metadata (`+...`) MUST be ignored when determining version precedence (`1.0.0+1 == 1.0.0+2` for precedence!).
- A version WITHOUT pre-release has **HIGHER** precedence than one WITH pre-release (`1.0.0-rc.1 < 1.0.0`)!
- Within pre-release dot-separated tokens: numeric-only identifiers compare numerically (`2 < 10`), alphanumeric compare ASCII lexicographically, and **numeric identifiers ALWAYS have lower precedence than non-numeric identifiers** (`1.0.0-1 < 1.0.0-alpha`)!""",
        r'''from __future__ import annotations

import re
from dataclasses import dataclass
from functools import total_ordering

_SEMVER_RE = re.compile(
    r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)"
    r"(?:-((?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*)"
    r"(?:\.(?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*))*))?"
    r"(?:\+([0-9a-zA-Z-]+(?:\.[0-9a-zA-Z-]+)*))?$"
)


@total_ordering
@dataclass(frozen=True, slots=True)
class SemVer:
    major: int
    minor: int
    patch: int
    prerelease: tuple[int | str, ...] = ()
    build: str = ""

    @classmethod
    def parse(cls, text: str) -> SemVer:
        m = _SEMVER_RE.match(text.strip())
        if not m:
            raise ValueError(f"Invalid SemVer 2.0.0 string: {text!r}")
        pre_raw = m.group(4)
        pre: tuple[int | str, ...] = ()
        if pre_raw:
            parts: list[int | str] = []
            for p in pre_raw.split("."):
                parts.append(int(p) if p.isdigit() else p)
            pre = tuple(parts)
        return cls(int(m.group(1)), int(m.group(2)), int(m.group(3)), pre, m.group(5) or "")

    def _precedence_key(self) -> tuple[int, int, int, int, tuple[tuple[int, int | str], ...]]:
        # (1,) sorts AFTER (0, ...) so release > any prerelease; numeric (0, n) < alpha (1, s)
        if not self.prerelease:
            return (self.major, self.minor, self.patch, 1, ())
        pre_key = tuple((0, x) if isinstance(x, int) else (1, x) for x in self.prerelease)
        return (self.major, self.minor, self.patch, 0, pre_key)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, SemVer):
            return NotImplemented
        return self._precedence_key() == other._precedence_key()

    def __lt__(self, other: object) -> bool:
        if not isinstance(other, SemVer):
            return NotImplemented
        return self._precedence_key() < other._precedence_key()
''',
        "Enforces strict SemVer 2.0.0 rules: forbids leading zeros, ignores `+build` metadata in precedence, ranks release above pre-release, and ranks numeric pre-release tokens below alphanumeric ones.",
    ),
    (
        "py-alg-017",
        "algorithms",
        ["Python", "segment-tree", "range-query", "RMQ"],
        False,
        "Implement an iterative Segment Tree in Python 3.11+ supporting `O(log N)` point updates and `O(log N)` range minimum queries (`query_min(left, right)` inclusive).",
        r"""1. Why Iterative Segment Tree:
- Iterative 2*N bottom-up segment tree has zero recursion overhead, exact `2 * n` flat list storage, and fast constant factor in Python!
- Handle `left`..`right` inclusive cleanly by querying half-open `[l, r)` where `l = left + n`, `r = right + 1 + n`.
- Guard empty input and invalid bounds `[left, right]` cleanly!
2. Trace & Verification:
- Leaves occupy `[n, 2n)`, internal parents live at `[1, n)` with children `2i` and `2i+1`.
- On `[5, 2, 8, 1, 9]`, querying `[0, 2]` returns `2`; after `update(3, 10)`, querying `[2, 4]` returns `8` in exact O(log N).""",
        r'''from __future__ import annotations

from collections.abc import Sequence


class MinSegmentTree:
    __slots__ = ("_n", "_tree")

    def __init__(self, values: Sequence[int]) -> None:
        self._n = len(values)
        self._tree = [0] * (2 * self._n)
        for i, v in enumerate(values):
            self._tree[self._n + i] = v
        for i in range(self._n - 1, 0, -1):
            self._tree[i] = min(self._tree[i << 1], self._tree[(i << 1) | 1])

    def update(self, index: int, value: int) -> None:
        if not (0 <= index < self._n):
            raise IndexError(f"Index {index} out of bounds")
        pos = index + self._n
        self._tree[pos] = value
        while pos > 1:
            pos >>= 1
            self._tree[pos] = min(self._tree[pos << 1], self._tree[(pos << 1) | 1])

    def query_min(self, left: int, right: int) -> int:
        if not (0 <= left <= right < self._n):
            raise IndexError(f"Invalid range [{left}, {right}]")
        l = left + self._n
        r = right + 1 + self._n
        res = self._tree[l]
        while l < r:
            if l & 1:
                if self._tree[l] < res:
                    res = self._tree[l]
                l += 1
            if r & 1:
                r -= 1
                if self._tree[r] < res:
                    res = self._tree[r]
            l >>= 1
            r >>= 1
        return res
''',
        "Flat `2*N` iterative bottom-up segment tree avoiding recursion limits and answering point updates and inclusive RMQ in `O(log N)`.",
    ),
    (
        "py-alg-018",
        "algorithms",
        ["Python", "monotonic-stack", "histogram", "linear-time"],
        False,
        "Solve Largest Rectangle in Histogram in Python 3.11+ in strict `O(N)` time using a monotonic increasing stack, handling empty lists, zeros, and non-negative integer heights.",
        r"""1. Monotonic Stack Invariant:
- Maintain stack of bar indices with strictly increasing heights.
- Append a sentinel `0` height at the end (via loop up to `n` using `h = heights[i] if i < n else 0`) so EVERY remaining bar on the stack is flushed cleanly without duplicating cleanup code!
- When `h < heights[stack[-1]]`, pop `height = heights[stack.pop()]`; width spans from `stack[-1] + 1` (or `0` if stack empty) to `i - 1`, i.e., `width = i if not stack else i - stack[-1] - 1`!""",
        r'''from __future__ import annotations

from collections.abc import Sequence


def largest_rectangle_area(heights: Sequence[int]) -> int:
    stack: list[int] = []
    best = 0
    n = len(heights)

    for i in range(n + 1):
        cur = heights[i] if i < n else 0
        if cur < 0:
            raise ValueError("Histogram heights must be non-negative")
        while stack and heights[stack[-1]] > cur:
            h = heights[stack.pop()]
            w = i if not stack else (i - stack[-1] - 1)
            area = h * w
            if area > best:
                best = area
        stack.append(i)

    return best
''',
        "Pushes and pops each index at most once (`O(N)` time, `O(N)` space) with a virtual trailing zero bar to flush remaining entries cleanly.",
    ),
    (
        "py-alg-019",
        "algorithms",
        ["Python", "bloom-filter", "probabilistic", "bitarray"],
        False,
        "Implement a compact, deterministic Bloom Filter in Python 3.11+ using Kirsh-Mitzenmacher double hashing (`h1 + i*h2`) over a `bytearray`, automatically sizing bits `m` and hash count `k` from target capacity `n` and false-positive rate `p`.",
        r"""1. Exact Bloom Filter Math & Engineering:
- Optimal bit count: `m = ceil(-(n * ln(p)) / (ln(2)^2))`.
- Optimal hash count: `k = max(1, round((m / n) * ln(2)))`.
- Use deterministic `blake2b(digest_size=16)` split into two 64-bit integers `h1, h2` (guaranteeing odd `h2 | 1` to avoid trivial cycles on power-of-two sizes) so `pos = (h1 + i * h2) % m` is cross-process deterministic and fast!
- Store bits in `bytearray((m + 7) // 8)` (~8x smaller than a list of bools!).""",
        r'''from __future__ import annotations

import hashlib
import math


class BloomFilter:
    __slots__ = ("_m", "_k", "_bits")

    def __init__(self, expected_items: int, false_positive_rate: float = 0.01) -> None:
        if expected_items < 1 or not (0.0 < false_positive_rate < 1.0):
            raise ValueError("expected_items >= 1 and 0 < false_positive_rate < 1 required")
        ln2 = math.log(2.0)
        self._m = max(8, math.ceil(-(expected_items * math.log(false_positive_rate)) / (ln2 * ln2)))
        self._k = max(1, round((self._m / expected_items) * ln2))
        self._bits = bytearray((self._m + 7) // 8)

    def _positions(self, item: bytes | str) -> list[int]:
        raw = item.encode("utf-8") if isinstance(item, str) else item
        digest = hashlib.blake2b(raw, digest_size=16).digest()
        h1 = int.from_bytes(digest[:8], "little")
        h2 = int.from_bytes(digest[8:], "little") | 1
        return [(h1 + i * h2) % self._m for i in range(self._k)]

    def add(self, item: bytes | str) -> None:
        for pos in self._positions(item):
            self._bits[pos >> 3] |= 1 << (pos & 7)

    def __contains__(self, item: bytes | str) -> bool:
        return all((self._bits[pos >> 3] & (1 << (pos & 7))) != 0 for pos in self._positions(item))
''',
        "Computes optimal `(m, k)` automatically, stores 8 bits per byte in a `bytearray`, and uses deterministic BLAKE2b double hashing.",
    ),
    (
        "py-alg-020",
        "algorithms",
        ["Python", "reservoir-sampling", "streaming", "probability"],
        False,
        "Implement Algorithm R Reservoir Sampling in Python 3.11+ to draw a uniform random sample of size `k` from an unbounded stream in `O(N)` time and `O(k)` memory with an injectable `random.Random` for deterministic testing.",
        r"""1. Algorithm R Proof & Edge Cases:
- Fill reservoir with first `k` items.
- For the `i`-th item (`0`-indexed, `i >= k`), pick `j = rng.randrange(i + 1)`; if `j < k`, set `reservoir[j] = item`.
- By induction, every element seen so far has exact probability `k / (i + 1)` of being in the reservoir!
- Handle `k == 0` -> `[]`, negative `k` -> `ValueError`, stream shorter than `k` -> returns all items.""",
        r'''from __future__ import annotations

import random
from collections.abc import Iterable
from typing import TypeVar

T = TypeVar("T")


def reservoir_sample(
    stream: Iterable[T],
    k: int,
    *,
    rng: random.Random | None = None,
) -> list[T]:
    if k < 0:
        raise ValueError("k must be non-negative")
    if k == 0:
        return []

    gen = rng if rng is not None else random.Random()
    reservoir: list[T] = []
    for idx, item in enumerate(stream):
        if idx < k:
            reservoir.append(item)
        else:
            slot = gen.randrange(idx + 1)
            if slot < k:
                reservoir[slot] = item
    return reservoir
''',
        "Streams any iterable in `O(k)` memory with exact uniform probability `k / N` and supports a seeded `random.Random` for reproducible tests.",
    ),
    (
        "py-alg-021",
        "algorithms",
        ["Python", "binary-search", "median", "divide-and-conquer"],
        False,
        "Find the exact median of two already-sorted numeric lists in Python 3.11+ in `O(log(min(m, n)))` time without merging them.",
        r"""1. Partition Binary Search Invariants:
- Always binary-search over the SHORTER array `a` (`len(a) <= len(b)`) so `j = half - i` is ALWAYS inside `[0, len(b)]`!
- Partition invariants: `a_left <= b_right` AND `b_left <= a_right` using `-inf`/`+inf` sentinels at boundaries `0` and `len`.
- Odd total length `(m + n) % 2 == 1`: median is `float(max(a_left, b_left))` (when `half = (m + n + 1) // 2`).
- Even total length: `(max(a_left, b_left) + min(a_right, b_right)) / 2.0`.
- Reject both empty (`ValueError`).""",
        r'''from __future__ import annotations

from collections.abc import Sequence


def median_two_sorted(a: Sequence[float], b: Sequence[float]) -> float:
    if len(a) > len(b):
        a, b = b, a
    m, n = len(a), len(b)
    if m + n == 0:
        raise ValueError("At least one array must be non-empty")

    half = (m + n + 1) // 2
    lo, hi = 0, m

    while lo <= hi:
        i = (lo + hi) // 2
        j = half - i

        a_left = float("-inf") if i == 0 else float(a[i - 1])
        a_right = float("inf") if i == m else float(a[i])
        b_left = float("-inf") if j == 0 else float(b[j - 1])
        b_right = float("inf") if j == n else float(b[j])

        if a_left <= b_right and b_left <= a_right:
            if (m + n) % 2 == 1:
                return max(a_left, b_left)
            return (max(a_left, b_left) + min(a_right, b_right)) / 2.0
        if a_left > b_right:
            hi = i - 1
        else:
            lo = i + 1

    raise RuntimeError("Input sequences must be sorted ascending")
''',
        "Binary-searches strictly on the shorter sequence with `±inf` boundary sentinels for `O(log(min(m, n)))` time and `O(1)` space.",
    ),
    (
        "py-alg-022",
        "algorithms",
        ["Python", "glob", "wildcard", "dynamic-programming"],
        False,
        "Implement a linear-time/O(1)-extra-space wildcard matcher in Python 3.11+ supporting `?` (single char) and `*` (zero or more chars) without catastrophic regex backtracking (ReDoS).",
        r"""1. Why Two-Pointer Backtracking Beats Regex / Naive Recursion:
- Naive recursion on `"a*a*a*a*b"` takes exponential `O(2^N)` time (ReDoS)!
- Standard greedy two-pointer matcher tracks only the MOST RECENT `*` position (`star_p`) and corresponding text match index (`star_t`): because a later `*` can absorb anything an earlier `*` could have absorbed, we NEVER need to backtrack past the latest `*`!
- Complexity: `O(N)` average, `O(N * M)` worst-case, `O(1)` space, zero recursion!""",
        r'''from __future__ import annotations


def wildcard_match(text: str, pattern: str) -> bool:
    ti = pi = 0
    star_pi = -1
    star_ti = 0
    n, m = len(text), len(pattern)

    while ti < n:
        if pi < m and (pattern[pi] == "?" or pattern[pi] == text[ti]):
            ti += 1
            pi += 1
        elif pi < m and pattern[pi] == "*":
            star_pi = pi
            star_ti = ti
            pi += 1
        elif star_pi != -1:
            pi = star_pi + 1
            star_ti += 1
            ti = star_ti
        else:
            return False

    while pi < m and pattern[pi] == "*":
        pi += 1
    return pi == m
''',
        "Eliminates catastrophic regex backtracking using `O(1)` memory by only backtracking to the most recent `*` wildcard.",
    ),
    (
        "py-alg-023",
        "algorithms",
        ["Python", "LCS", "diff", "sequence-alignment"],
        False,
        "Implement a clean line-level diff generator in Python 3.11+ using Longest Common Subsequence (LCS) returning tagged `('=', line)`, `('-', line)`, and `('+', line)` hunks cleanly.",
        r"""1. LCS Diff Reconstruction:
- Build DP table bottom-up from `(m, n)` to `(0, 0)` so backtracking walks forward naturally from `(0, 0)` without reversing!
- Equal lines emit `('=', old[i])`; when choosing between delete vs insert ties (`dp[i+1][j] >= dp[i][j+1]`), prefer deletions (`-`) before insertions (`+`) for familiar unified-diff readability!
2. Complexity & Edge Cases:
- Empty `old` emits all `('+', line)`; empty `new` emits all `('-', line)`.
- Time & space: `O(m * n)` — suitable for config/source diffs up to several thousand lines without external dependencies.""",
        r'''from __future__ import annotations

from collections.abc import Sequence


def line_diff(old: Sequence[str], new: Sequence[str]) -> list[tuple[str, str]]:
    m, n = len(old), len(new)
    dp = [[0] * (n + 1) for _ in range(m + 1)]

    for i in range(m - 1, -1, -1):
        for j in range(n - 1, -1, -1):
            if old[i] == new[j]:
                dp[i][j] = 1 + dp[i + 1][j + 1]
            else:
                dp[i][j] = max(dp[i + 1][j], dp[i][j + 1])

    out: list[tuple[str, str]] = []
    i = j = 0
    while i < m and j < n:
        if old[i] == new[j]:
            out.append(("=", old[i]))
            i += 1
            j += 1
        elif dp[i + 1][j] >= dp[i][j + 1]:
            out.append(("-", old[i]))
            i += 1
        else:
            out.append(("+", new[j]))
            j += 1

    while i < m:
        out.append(("-", old[i]))
        i += 1
    while j < n:
        out.append(("+", new[j]))
        j += 1
    return out
''',
        "Computes the suffix LCS table so forward reconstruction emits deletions cleanly ahead of insertions.",
    ),
    (
        "py-alg-024",
        "algorithms",
        ["Python", "matrix-exponentiation", "Fibonacci", "O-log-N"],
        False,
        "Compute the `n`-th Fibonacci number modulo `mod` in `O(log n)` time in Python 3.11+ using fast doubling (handling `n = 0`, huge `n = 10**18`, and rejecting negative `n`).",
        r"""1. Fast Doubling Identities:
- `F(2k)   = F(k) * (2*F(k+1) - F(k))`
- `F(2k+1) = F(k+1)^2 + F(k)^2`
- Iterative MSB-to-LSB bit scan uses `O(log n)` multiplications and `O(1)` stack space (faster and simpler than 2x2 matrix multiplication!).
- Validate `n >= 0` and `mod >= 1` (`mod == 1` returns `0`).
2. Edge Cases & Trace:
- `n = 0 -> 0`, `n = 1 -> 1`, `n = 10 -> 55`.
- Modulo applied inside every intermediate subtraction `(2*b - a) % mod` so intermediate integers stay bounded by `O(mod^2)` even for `n = 10**18`!""",
        r'''from __future__ import annotations


def fibonacci_mod(n: int, mod: int = 1_000_000_007) -> int:
    if n < 0:
        raise ValueError("n must be non-negative")
    if mod < 1:
        raise ValueError("mod must be >= 1")
    if mod == 1:
        return 0

    a, b = 0, 1  # (F(k), F(k+1))
    for bit in bin(n)[2:]:
        c = (a * ((2 * b - a) % mod)) % mod  # F(2k)
        d = (a * a + b * b) % mod            # F(2k+1)
        if bit == "0":
            a, b = c, d
        else:
            a, b = d, (c + d) % mod
    return a
''',
        "Iterative fast doubling computes `F(10^18) mod m` in ~60 modular multiplications with `O(1)` memory.",
    ),
    (
        "py-alg-025",
        "algorithms",
        ["Python", "DAG", "parallel-batches", "topological"],
        False,
        "Group a task dependency DAG into minimal parallel execution waves (`list[list[str]]`) in Python 3.11+ so every task in wave `k` can execute concurrently once waves `0..k-1` finish, raising `ValueError` on cycles.",
        r"""1. Wave-Level Topological Grouping:
- Useful directly in multi-agent orchestrators and build systems!
- Standard Kahn's BFS processing one full frontier (`ready`) per iteration yields the exact minimum number of sequential synchronization barriers (longest path length in the DAG).
- Sort each wave for deterministic test output!
2. Edge Cases & Trace:
- Handles isolated prerequisite tasks that do not appear as top-level keys in `deps`, deduplicates repeated prerequisite edges, and detects cycles whenever `scheduled != len(in_degree)`.""",
        r'''from __future__ import annotations

from collections.abc import Iterable, Mapping


def schedule_parallel_waves(deps: Mapping[str, Iterable[str]]) -> list[list[str]]:
    """deps[task] = iterable of prerequisite tasks that must finish before task."""
    in_degree: dict[str, int] = {}
    dependents: dict[str, set[str]] = {}

    for task, prereqs in deps.items():
        in_degree.setdefault(task, 0)
        dependents.setdefault(task, set())
        for pre in prereqs:
            in_degree.setdefault(pre, 0)
            dependents.setdefault(pre, set())
            if task not in dependents[pre]:
                dependents[pre].add(task)
                in_degree[task] += 1

    ready = sorted(t for t, deg in in_degree.items() if deg == 0)
    waves: list[list[str]] = []
    scheduled = 0

    while ready:
        waves.append(ready)
        scheduled += len(ready)
        next_ready: list[str] = []
        for task in ready:
            for dep in dependents[task]:
                in_degree[dep] -= 1
                if in_degree[dep] == 0:
                    next_ready.append(dep)
        ready = sorted(next_ready)

    if scheduled != len(in_degree):
        raise ValueError("Cycle detected in task dependency graph")
    return waves
''',
        "Minimizes synchronization barriers by emitting every zero-in-degree frontier as one sorted parallel wave, failing fast on cycles.",
    ),
    (
        "py-alg-026",
        "algorithms",
        ["Python", "priority-queue", "indexed-heap", "decrease-key"],
        False,
        "Implement an Indexed Min-Priority Queue in Python 3.11+ supporting `O(log N)` `push_or_update(key, priority)`, `pop_min()`, `remove(key)`, and `O(1)` membership/priority lookup without leaving stale tombstones in memory.",
        r"""1. Why True Indexed Heap Beats Tombstone Heaps:
- Standard `heapq` lazy-deletion heaps accumulate unbounded tombstones if keys are updated millions of times (e.g., long-running job schedulers or game AI priority queues!).
- Maintain `_heap: list[tuple[float, str]]` plus `_pos: dict[str, int]` updated atomically on every swap in `_sift_up` and `_sift_down`!
- Deleting or updating any arbitrary key stays strictly `O(log N)` with exact `O(N)` memory!""",
        r'''from __future__ import annotations


class IndexedMinHeap:
    def __init__(self) -> None:
        self._heap: list[tuple[float, str]] = []
        self._pos: dict[str, int] = {}

    def __len__(self) -> int:
        return len(self._heap)

    def __contains__(self, key: str) -> bool:
        return key in self._pos

    def _swap(self, i: int, j: int) -> None:
        self._heap[i], self._heap[j] = self._heap[j], self._heap[i]
        self._pos[self._heap[i][1]] = i
        self._pos[self._heap[j][1]] = j

    def _sift_up(self, idx: int) -> None:
        while idx > 0:
            parent = (idx - 1) >> 1
            if self._heap[idx] < self._heap[parent]:
                self._swap(idx, parent)
                idx = parent
            else:
                break

    def _sift_down(self, idx: int) -> None:
        n = len(self._heap)
        while True:
            left = (idx << 1) + 1
            right = left + 1
            smallest = idx
            if left < n and self._heap[left] < self._heap[smallest]:
                smallest = left
            if right < n and self._heap[right] < self._heap[smallest]:
                smallest = right
            if smallest == idx:
                break
            self._swap(idx, smallest)
            idx = smallest

    def push_or_update(self, key: str, priority: float) -> None:
        if key in self._pos:
            idx = self._pos[key]
            old_prio = self._heap[idx][0]
            self._heap[idx] = (priority, key)
            if priority < old_prio:
                self._sift_up(idx)
            elif priority > old_prio:
                self._sift_down(idx)
        else:
            idx = len(self._heap)
            self._heap.append((priority, key))
            self._pos[key] = idx
            self._sift_up(idx)

    def remove(self, key: str) -> bool:
        idx = self._pos.pop(key, None)
        if idx is None:
            return False
        last = self._heap.pop()
        if idx < len(self._heap):
            self._heap[idx] = last
            self._pos[last[1]] = idx
            self._sift_up(idx)
            self._sift_down(idx)
        return True

    def pop_min(self) -> tuple[str, float]:
        if not self._heap:
            raise KeyError("pop from empty IndexedMinHeap")
        prio, key = self._heap[0]
        self.remove(key)
        return (key, prio)
''',
        "Tracks every key's exact heap index in `_pos`, giving true `O(log N)` priority updates and deletions with zero tombstone memory bloat.",
    ),
    (
        "py-alg-027",
        "algorithms",
        ["Python", "cron", "scheduler", "datetime"],
        False,
        "Implement a standard 5-field Cron expression parser (`minute hour dom month dow`) in Python 3.11+ supporting `*`, lists (`1,15`), ranges (`9-17`), and steps (`*/5`, `10-30/5`), with `matches(dt)` validation.",
        r"""1. Cron Parsing Edge Cases:
- Strictly validate field ranges: `minute (0-59)`, `hour (0-23)`, `dom (1-31)`, `month (1-12)`, `dow (0-7 where both 0 and 7 mean Sunday!)`.
- Python `datetime.weekday()` uses Monday=0..Sunday=6, whereas Cron uses Sunday=0 (or 7), Monday=1..Saturday=6 -> convert via `(dt.weekday() + 1) % 7`!
- Validate step > 0, `start <= end`, and reject invalid tokens cleanly!""",
        r'''from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


def _parse_field(spec: str, lo: int, hi: int, *, normalize_sunday: bool = False) -> frozenset[int]:
    values: set[int] = set()
    for part in spec.split(","):
        if "/" in part:
            base, step_str = part.split("/", 1)
            step = int(step_str)
            if step <= 0:
                raise ValueError(f"Step must be > 0 in {spec!r}")
        else:
            base, step = part, 1

        if base == "*":
            start, end = lo, hi
        elif "-" in base:
            s_str, e_str = base.split("-", 1)
            start, end = int(s_str), int(e_str)
        else:
            val = int(base)
            start, end = val, (hi if "/" in part else val)

        if start < lo or end > hi or start > end:
            raise ValueError(f"Range {start}-{end} out of bounds [{lo}, {hi}]")

        for v in range(start, end + 1, step):
            values.add(0 if (normalize_sunday and v == 7) else v)

    return frozenset(values)


@dataclass(frozen=True, slots=True)
class CronSchedule:
    minutes: frozenset[int]
    hours: frozenset[int]
    days_of_month: frozenset[int]
    months: frozenset[int]
    days_of_week: frozenset[int]

    @classmethod
    def parse(cls, expression: str) -> CronSchedule:
        parts = expression.strip().split()
        if len(parts) != 5:
            raise ValueError("Cron expression must have exactly 5 fields")
        return cls(
            minutes=_parse_field(parts[0], 0, 59),
            hours=_parse_field(parts[1], 0, 23),
            days_of_month=_parse_field(parts[2], 1, 31),
            months=_parse_field(parts[3], 1, 12),
            days_of_week=_parse_field(parts[4], 0, 7, normalize_sunday=True),
        )

    def matches(self, dt: datetime) -> bool:
        cron_dow = (dt.weekday() + 1) % 7  # Sunday=0 .. Saturday=6
        return (
            dt.minute in self.minutes
            and dt.hour in self.hours
            and dt.day in self.days_of_month
            and dt.month in self.months
            and cron_dow in self.days_of_week
        )
''',
        "Correctly converts Python's Monday=0 weekday to Cron's Sunday=0/7 convention and validates all range, list, and step boundaries.",
    ),
    (
        "py-alg-028",
        "algorithms",
        ["Python", "graph", "cycle-detection", "DFS"],
        False,
        "Write an iterative 3-color DFS cycle finder for directed graphs in Python 3.11+ that returns the exact cycle path `[v0, v1, ..., v0]` if a cycle exists, or `None` if acyclic.",
        r"""1. Exact Cycle Extraction Without RecursionError:
- Colors: `0 = UNVISITED`, `1 = VISITING (on current DFS path)`, `2 = DONE`.
- Track `parent: dict[str, str]` along the active path: when `u -> v` hits a node `v` with `color[v] == 1`, walk backwards from `u` via `parent` until `v`, reverse, and append `v` to get the exact directed cycle!
- Iterative DFS avoids Python recursion limits on deep graphs!""",
        r'''from __future__ import annotations

from collections.abc import Iterable, Mapping


def find_directed_cycle(graph: Mapping[str, Iterable[str]]) -> list[str] | None:
    adj: dict[str, list[str]] = {}
    for u, nbrs in graph.items():
        adj.setdefault(u, [])
        for v in nbrs:
            adj[u].append(v)
            adj.setdefault(v, [])

    color: dict[str, int] = {n: 0 for n in adj}
    parent: dict[str, str] = {}

    for start in adj:
        if color[start] != 0:
            continue
        stack: list[tuple[str, int]] = [(start, 0)]
        color[start] = 1

        while stack:
            u, idx = stack[-1]
            nbrs = adj[u]
            if idx < len(nbrs):
                stack[-1] = (u, idx + 1)
                v = nbrs[idx]
                if color[v] == 1:
                    cycle = [v, u]
                    cur = u
                    while cur != v:
                        cur = parent[cur]
                        cycle.append(cur)
                    cycle.reverse()
                    return cycle
                if color[v] == 0:
                    color[v] = 1
                    parent[v] = u
                    stack.append((v, 0))
            else:
                color[u] = 2
                stack.pop()

    return None
''',
        "Finds and returns the exact directed cycle path in `O(V + E)` time without risking Python `RecursionError`.",
    ),
    (
        "py-alg-029",
        "algorithms",
        ["Python", "JSON-path", "data-query", "safe-traversal"],
        False,
        "Implement a safe dot-and-bracket JSON query evaluator in Python 3.11+ (e.g., `orders[0].items[*].price`) supporting field lookup, integer indexing, and `[*]` list wildcard expansion without `eval()`.",
        r"""1. Parsing & Edge Cases:
- Parse path segments cleanly into `("key", name)`, `("index", int)`, or `("wildcard", None)`.
- Propagate a list of candidate values cleanly through each step (`[*]` flattens list elements, missing keys or out-of-range indices simply yield empty results instead of raising `KeyError`/`IndexError`).
- Guard against invalid negative/syntax paths with `ValueError`.""",
        r'''from __future__ import annotations

import re
from typing import Any

_SEG_RE = re.compile(r"(?:^|\.)([A-Za-z_][A-Za-z0-9_]*)|\[(\*|-?\d+)\]")


def query_json(doc: Any, path: str) -> list[Any]:
    steps: list[tuple[str, str | int | None]] = []
    pos = 0
    while pos < len(path):
        m = _SEG_RE.match(path, pos)
        if not m:
            raise ValueError(f"Invalid query syntax near {path[pos:]!r}")
        if m.group(1) is not None:
            steps.append(("key", m.group(1)))
        elif m.group(2) == "*":
            steps.append(("wildcard", None))
        else:
            steps.append(("index", int(m.group(2))))
        pos = m.end()

    current: list[Any] = [doc]
    for kind, arg in steps:
        nxt: list[Any] = []
        for val in current:
            if kind == "key" and isinstance(val, dict) and arg in val:
                nxt.append(val[arg])
            elif kind == "index" and isinstance(val, list) and isinstance(arg, int):
                if -len(val) <= arg < len(val):
                    nxt.append(val[arg])
            elif kind == "wildcard" and isinstance(val, list):
                nxt.extend(val)
        current = nxt
        if not current:
            break
    return current
''',
        "Tokenizes dot keys, integer indices, and `[*]` wildcards safely without `eval()` and gracefully handles missing fields or out-of-range indices.",
    ),
    (
        "py-alg-030",
        "algorithms",
        ["Python", "CSV", "RFC-4180", "parser", "state-machine"],
        True,
        "Write an RFC-4180 compliant streaming CSV line-record parser from scratch in Python 3.11+ handling quoted fields with embedded commas, escaped double quotes (`\"\"`), and multi-line quoted values.",
        r"""1. Why Naive `line.split(',')` Fails Completely:
- Quoted fields can contain commas (`"Smith, Jane"`), escaped double quotes (`"He said ""hi""!"`), AND embedded `\n`/`\r\n` newlines!
- State machine (`in_quotes: bool`) walking character-by-character handles CRLF normalization (`\r\n` -> `\n` inside quotes or row terminator outside quotes), escaped `""` inside quotes, and raises `ValueError` on unclosed quotes at EOF!""",
        r'''from __future__ import annotations


def parse_csv_rfc4180(text: str) -> list[list[str]]:
    if not text:
        return []

    rows: list[list[str]] = []
    row: list[str] = []
    field_chars: list[str] = []
    in_quotes = False
    i = 0
    n = len(text)

    while i < n:
        ch = text[i]
        if in_quotes:
            if ch == '"':
                if i + 1 < n and text[i + 1] == '"':
                    field_chars.append('"')
                    i += 2
                    continue
                in_quotes = False
                i += 1
            else:
                field_chars.append(ch)
                i += 1
        else:
            if ch == '"' and not field_chars:
                in_quotes = True
                i += 1
            elif ch == ",":
                row.append("".join(field_chars))
                field_chars = []
                i += 1
            elif ch in ("\r", "\n"):
                row.append("".join(field_chars))
                field_chars = []
                rows.append(row)
                row = []
                if ch == "\r" and i + 1 < n and text[i + 1] == "\n":
                    i += 2
                else:
                    i += 1
            else:
                field_chars.append(ch)
                i += 1

    if in_quotes:
        raise ValueError("Unclosed quoted field in CSV input")
    if field_chars or row:
        row.append("".join(field_chars))
        rows.append(row)
    return rows
''',
        "Handles embedded commas, `\"\"` escaped quotes, multi-line quoted cells, and CRLF/LF line endings strictly per RFC 4180.",
    ),
]

EXAMPLES: list[CodingExample] = [
    CodingExample(
        id=eid,
        domain="Python",
        task_type=ttype,
        difficulty="master",
        thinking_style="medium",
        subtopics=subtopics,
        eval_split=is_eval,
        user_prompt=prompt,
        thinking=thinking,
        answer=f"```python\n{code.strip()}\n```\n\n{expl}",
    )
    for eid, ttype, subtopics, is_eval, prompt, thinking, code, expl in _SPECS
]
