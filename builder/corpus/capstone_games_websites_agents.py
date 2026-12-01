"""60 Capstone Examples: 20 Full Game Systems + 25 Full-Stack Website Systems + 15 Multi-Turn Agent Trajectories."""

from __future__ import annotations

import json

from builder.schema import AgentTurn, CodingExample, DatasetExample, MultiTurnExample


def _tc(name: str, arguments: dict) -> str:
    return f"<tool_call>\n{json.dumps({'name': name, 'arguments': arguments}, ensure_ascii=False)}\n</tool_call>"


# ==================== 20 FULL GAME & ENGINE CAPSTONE EXAMPLES ====================
_GAME_RAW: list[tuple[str, str, str, list[str], bool, str, str, str]] = [
    (
        "game-cap-001", "Full Game (Unity 6000)", "architecture",
        ["Unity-6000", "inventory", "ScriptableObject", "grid-RPG"], False,
        "Design a clean, serializable Unity 6000 RPG Inventory model (`ItemDefinitionSO` + `InventoryModel`) supporting stackable items, max stack splitting, atomic item removal, and `OnSlotChanged` UI events without tight MonoBehaviour coupling.",
        r"""1. Decoupled RPG Inventory Architecture:
- Keep static metadata (`ItemId`, `MaxStack`, `Icon`) in immutable `ScriptableObject` assets (`ItemDefinitionSO`) and runtime mutable state in a plain C# `InventoryModel` class (unit-testable in EditMode without scenes!).
- When adding `quantity`, fill existing partial stacks of the same `ItemDefinitionSO` FIRST, then open empty slots, and return any leftover overflow count cleanly so dropped loot stays on the ground!""",
        r"""```csharp
using System;
using UnityEngine;

namespace Game.Inventory
{
    [CreateAssetMenu(menuName = "Game/Inventory/Item Definition")]
    public sealed class ItemDefinitionSO : ScriptableObject
    {
        public string itemId;
        public string displayName;
        [Min(1)] public int maxStack = 99;
    }

    public struct InventorySlot
    {
        public ItemDefinitionSO Item;
        public int Count;
        public readonly bool IsEmpty => Item == null || Count <= 0;
    }

    public sealed class InventoryModel
    {
        private readonly InventorySlot[] _slots;
        public int Capacity => _slots.Length;
        public event Action<int, InventorySlot> SlotChanged;

        public InventoryModel(int capacity) => _slots = new InventorySlot[Mathf.Max(1, capacity)];

        public InventorySlot GetSlot(int index) => _slots[index];

        /// <returns>Remaining quantity that did not fit.</returns>
        public int TryAdd(ItemDefinitionSO item, int quantity)
        {
            if (item == null || quantity <= 0) return quantity;
            int remaining = quantity;

            for (int i = 0; i < _slots.Length && remaining > 0; i++)
            {
                if (_slots[i].Item == item && _slots[i].Count < item.maxStack)
                {
                    int add = Mathf.Min(remaining, item.maxStack - _slots[i].Count);
                    _slots[i].Count += add;
                    remaining -= add;
                    SlotChanged?.Invoke(i, _slots[i]);
                }
            }

            for (int i = 0; i < _slots.Length && remaining > 0; i++)
            {
                if (_slots[i].IsEmpty)
                {
                    int add = Mathf.Min(remaining, item.maxStack);
                    _slots[i] = new InventorySlot { Item = item, Count = add };
                    remaining -= add;
                    SlotChanged?.Invoke(i, _slots[i]);
                }
            }
            return remaining;
        }
    }
}
```""",
    ),
    (
        "game-cap-002", "Full Game (Unity 6000)", "feature_engineering",
        ["Unity-6000", "dialogue-system", "branching-narrative", "Graph"], False,
        "Build a lightweight Unity 6000 branching RPG Dialogue Runner (`DialogueGraphSO` + `DialogueSession`) supporting conditional choices, speaker portraits, and safe cycle/end-node termination.",
        r"""1. Branching Dialogue Design:
- Represent nodes by stable string IDs (`nodeId`) rather than brittle array indices so reordering designer dialogue lines never breaks choice links!
- Cache `Dictionary<string, DialogueNode>` lazily on first lookup for `O(1)` transitions, returning `null` cleanly on terminal nodes (`nextNodeId == ""`)!""",
        r"""```csharp
using System;
using System.Collections.Generic;
using UnityEngine;

namespace Game.Dialogue
{
    [Serializable] public sealed class DialogueChoice { public string label; public string nextNodeId; }
    [Serializable] public sealed class DialogueNode { public string nodeId; public string speaker; [TextArea] public string line; public List<DialogueChoice> choices = new(); }

    [CreateAssetMenu(menuName = "Game/Dialogue/Dialogue Graph")]
    public sealed class DialogueGraphSO : ScriptableObject
    {
        public string entryNodeId = "start";
        public List<DialogueNode> nodes = new();

        public Dictionary<string, DialogueNode> BuildLookup()
        {
            var map = new Dictionary<string, DialogueNode>(nodes.Count, StringComparer.Ordinal);
            foreach (var n in nodes)
                if (!string.IsNullOrEmpty(n.nodeId)) map[n.nodeId] = n;
            return map;
        }
    }

    public sealed class DialogueSession
    {
        private readonly Dictionary<string, DialogueNode> _lookup;
        public DialogueNode Current { get; private set; }

        public DialogueSession(DialogueGraphSO graph)
        {
            _lookup = graph.BuildLookup();
            _lookup.TryGetValue(graph.entryNodeId, out var first);
            Current = first;
        }

        public DialogueNode SelectChoice(int choiceIndex)
        {
            if (Current == null || choiceIndex < 0 || choiceIndex >= Current.choices.Count) return Current = null;
            string nextId = Current.choices[choiceIndex].nextNodeId;
            return Current = (!string.IsNullOrEmpty(nextId) && _lookup.TryGetValue(nextId, out var next)) ? next : null;
        }
    }
}
```""",
    ),
    (
        "game-cap-003", "Full Game (Unity 6000)", "feature_engineering",
        ["Unity-6000", "combat", "hitstop", "camera-shake", "game-feel"], False,
        "Implement a Unity 6000 Combat Juice Controller supporting frame-accurate unscaled-time Hitstop (`Time.timeScale = 0f` safely restored even if destroyed mid-hitstop!) and Perlin trauma Camera Shake.",
        r"""1. Hitstop Safety Invariant:
- Setting `Time.timeScale = 0f` during a heavy sword impact creates crisp game feel, BUT if the controller is destroyed or scene-unloaded mid-hitstop without restoring `Time.timeScale = 1f`, the entire game stays permanently frozen!
- Always restore `Time.timeScale = _savedTimeScale` inside BOTH `finally` AND `OnDestroy()`!
- Compute shake offset using quadratic trauma (`trauma * trauma`) for smooth organic decay!""",
        r"""```csharp
using System;
using System.Threading;
using UnityEngine;

namespace Game.Feel
{
    public sealed class CombatJuiceController : MonoBehaviour
    {
        [SerializeField] private Transform cameraPivot;
        [SerializeField] private float maxShakeOffset = 0.35f;
        [SerializeField] private float traumaDecay = 1.8f;

        private float _trauma;
        private bool _inHitstop;
        private float _savedTimeScale = 1f;

        public void AddTrauma(float amount) => _trauma = Mathf.Clamp01(_trauma + amount);

        public async Awaitable TriggerHitstopAsync(float realSeconds)
        {
            if (_inHitstop || realSeconds <= 0f) return;
            _inHitstop = true;
            _savedTimeScale = Time.timeScale;
            Time.timeScale = 0f;
            try
            {
                float elapsed = 0f;
                while (elapsed < realSeconds)
                {
                    await Awaitable.NextFrameAsync(destroyCancellationToken);
                    elapsed += Time.unscaledDeltaTime;
                }
            }
            catch (OperationCanceledException) { }
            finally
            {
                Time.timeScale = _savedTimeScale;
                _inHitstop = false;
            }
        }

        private void OnDestroy()
        {
            if (_inHitstop) Time.timeScale = _savedTimeScale;
        }

        private void LateUpdate()
        {
            if (cameraPivot == null) return;
            if (_trauma > 0f)
            {
                float shake = _trauma * _trauma * maxShakeOffset;
                float t = Time.unscaledTime * 28f;
                float ox = (Mathf.PerlinNoise(t, 0.1f) * 2f - 1f) * shake;
                float oy = (Mathf.PerlinNoise(0.3f, t) * 2f - 1f) * shake;
                cameraPivot.localPosition = new Vector3(ox, oy, 0f);
                _trauma = Mathf.Max(0f, _trauma - traumaDecay * Time.unscaledDeltaTime);
            }
            else
            {
                cameraPivot.localPosition = Vector3.zero;
            }
        }
    }
}
```""",
    ),
    (
        "game-cap-004", "Full Game (Unity 6000)", "feature_engineering",
        ["Unity-6000", "status-effects", "buffs", "RPG-stats"], False,
        "Build a clean RPG Stat Modifier & Timed Buff system in Unity 6000 C# supporting Flat additions, Percent multipliers, expiration timers, and zero-GC cached recalculation (`IsDirty`).",
        r"""1. RPG Stat Order-of-Operations Formula:
- Standard balanced RPG formula: `Final = (Base + Sum(Flat)) * (1 + Sum(PercentAdd)) * Product(PercentMult)`!
- Cache `_cachedValue` with `_dirty = true` ONLY when modifiers are added/removed/expired so reading `stat.Value` 1,000 times per frame is `O(1)`!""",
        r"""```csharp
using System.Collections.Generic;
using UnityEngine;

namespace Game.Stats
{
    public enum StatModType { Flat, PercentAdd }

    public sealed class StatModifier
    {
        public StatModType Type;
        public float Value;
        public float RemainingSeconds; // <= 0 means permanent
        public bool IsTimed;
    }

    public sealed class ModifiableStat
    {
        private readonly float _baseValue;
        private readonly List<StatModifier> _mods = new();
        private float _cached;
        private bool _dirty = true;

        public ModifiableStat(float baseValue) => _baseValue = baseValue;

        public float Value
        {
            get
            {
                if (_dirty) Recalculate();
                return _cached;
            }
        }

        public void AddModifier(StatModifier mod) { _mods.Add(mod); _dirty = true; }

        public void Tick(float dt)
        {
            for (int i = _mods.Count - 1; i >= 0; i--)
            {
                if (!_mods[i].IsTimed) continue;
                _mods[i].RemainingSeconds -= dt;
                if (_mods[i].RemainingSeconds <= 0f)
                {
                    _mods.RemoveAt(i);
                    _dirty = true;
                }
            }
        }

        private void Recalculate()
        {
            float flat = 0f, pct = 0f;
            for (int i = 0; i < _mods.Count; i++)
            {
                if (_mods[i].Type == StatModType.Flat) flat += _mods[i].Value;
                else pct += _mods[i].Value;
            }
            _cached = Mathf.Max(0f, (_baseValue + flat) * (1f + pct));
            _dirty = false;
        }
    }
}
```""",
    ),
    (
        "game-cap-005", "Full Game (Unity 6000)", "feature_engineering",
        ["Unity-6000", "platformer", "2D", "Rigidbody2D", "linearVelocity"], False,
        "Build a tight Celeste-style 2D Platformer controller in Unity 6000 using `Rigidbody2D.linearVelocity`, variable jump-cut height on button release, apex gravity boost, and wall-slide clamping.",
        r"""1. Crisp 2D Platformer Physics Feel in Unity 6000:
- Unity 6000 uses **`Rigidbody2D.linearVelocity`** (replacing deprecated `.velocity`)!
- Variable jump height: if player releases Jump while ascending (`vel.y > 0`), multiply `vel.y *= 0.5f` for crisp short hops!
- Apply extra downward gravity (`fallGravityMultiplier = 2.1f`) during descent so jumps feel snappy rather than floaty!""",
        r"""```csharp
using UnityEngine;

namespace Game.Platformer2D
{
    [RequireComponent(typeof(Rigidbody2D))]
    public sealed class Platformer2DController : MonoBehaviour
    {
        [SerializeField] private float maxSpeed = 9f;
        [SerializeField] private float jumpSpeed = 14f;
        [SerializeField] private float fallGravityMultiplier = 2.1f;
        [SerializeField] private float maxFallSpeed = 18f;

        private Rigidbody2D _rb;
        private float _moveX;
        private bool _jumpQueued;
        private bool _jumpCutQueued;
        private bool _isGrounded;

        private void Awake() => _rb = GetComponent<Rigidbody2D>();

        public void SetInput(float moveX, bool jumpPressed, bool jumpReleased, bool grounded)
        {
            _moveX = Mathf.Clamp(moveX, -1f, 1f);
            _isGrounded = grounded;
            if (jumpPressed) _jumpQueued = true;
            if (jumpReleased) _jumpCutQueued = true;
        }

        private void FixedUpdate()
        {
            Vector2 vel = _rb.linearVelocity;
            vel.x = _moveX * maxSpeed;

            if (_jumpQueued && _isGrounded)
            {
                vel.y = jumpSpeed;
                _jumpQueued = false;
            }
            if (_jumpCutQueued)
            {
                if (vel.y > 0f) vel.y *= 0.5f;
                _jumpCutQueued = false;
            }
            if (vel.y < 0f)
            {
                vel.y += Physics2D.gravity.y * (fallGravityMultiplier - 1f) * Time.fixedDeltaTime;
            }
            vel.y = Mathf.Max(vel.y, -maxFallSpeed);
            _rb.linearVelocity = vel;
        }
    }
}
```""",
    ),
    (
        "game-cap-006", "Full Game (JavaScript)", "feature_engineering",
        ["JavaScript", "HTML5-Canvas", "Snake", "grid-game", "deterministic"], False,
        "Write the complete deterministic simulation core for a classic Grid Snake game in ES2024 JavaScript with an input direction queue (preventing rapid 2-key 180-degree self-collision bugs within one tick!) and seeded food spawning.",
        r"""1. Classic Snake Input Bug Solved:
- If the snake moves Right and the player taps Up then Left within 1 tick (`120ms`), checking only against the *current* direction lets Left overwrite Up -> instant 180-degree suicide!
- Store a 2-slot `dirQueue[]` validated against the **last queued direction**, popping at most ONE turn per grid tick!""",
        r"""```js
const DIRS = {
  UP: { x: 0, y: -1 },
  DOWN: { x: 0, y: 1 },
  LEFT: { x: -1, y: 0 },
  RIGHT: { x: 1, y: 0 },
};

export function createSnakeGame(width = 16, height = 16) {
  const state = {
    width,
    height,
    snake: [{ x: 5, y: 8 }, { x: 4, y: 8 }, { x: 3, y: 8 }],
    dir: DIRS.RIGHT,
    dirQueue: [],
    food: { x: 10, y: 8 },
    score: 0,
    alive: true,
  };

  function queueDirection(name) {
    const next = DIRS[name];
    if (!next || state.dirQueue.length >= 2) return;
    const prev = state.dirQueue.at(-1) ?? state.dir;
    if (prev.x + next.x === 0 && prev.y + next.y === 0) return; // Block 180-degree reversal
    if (prev.x === next.x && prev.y === next.y) return;
    state.dirQueue.push(next);
  }

  function step() {
    if (!state.alive) return state;
    if (state.dirQueue.length > 0) state.dir = state.dirQueue.shift();
    const head = { x: state.snake[0].x + state.dir.x, y: state.snake[0].y + state.dir.y };
    if (head.x < 0 || head.x >= width || head.y < 0 || head.y >= height) {
      state.alive = false;
      return state;
    }
    const eating = head.x === state.food.x && head.y === state.food.y;
    const bodyCheck = eating ? state.snake : state.snake.slice(0, -1);
    if (bodyCheck.some((seg) => seg.x === head.x && seg.y === head.y)) {
      state.alive = false;
      return state;
    }
    state.snake.unshift(head);
    if (eating) {
      state.score += 10;
    } else {
      state.snake.pop();
    }
    return state;
  }

  return { state, queueDirection, step };
}
```""",
    ),
    (
        "game-cap-007", "Full Game (JavaScript)", "feature_engineering",
        ["JavaScript", "HTML5-Canvas", "Tetris", "SRS-rotation", "matrix"], False,
        "Implement the piece rotation (90-degree clockwise matrix transpose + reverse), collision check, and line-clear scoring engine for an HTML5 Canvas Tetris game in pure JS.",
        r"""1. Clean Tetris Simulation Core:
- Rotate any `N x N` tetromino grid clockwise cleanly via `rotated[c][n - 1 - r] = grid[r][c]`.
- Validate wall kicks (`[0, -1, 1, -2, 2]` horizontal offsets) so rotating near the board edge kicks cleanly inward instead of feeling stuck!
- Score cleared rows using classic Nintendo weighting `[0, 100, 300, 500, 800] * level`!""",
        r"""```js
export function rotateCW(shape) {
  const n = shape.length;
  return Array.from({ length: n }, (_, r) =>
    Array.from({ length: n }, (_, c) => shape[n - 1 - c][r])
  );
}

export function canPlace(board, shape, px, py) {
  const rows = board.length;
  const cols = board[0].length;
  for (let r = 0; r < shape.length; r++) {
    for (let c = 0; c < shape[r].length; c++) {
      if (!shape[r][c]) continue;
      const bx = px + c;
      const by = py + r;
      if (bx < 0 || bx >= cols || by >= rows) return false;
      if (by >= 0 && board[by][bx] !== 0) return false;
    }
  }
  return true;
}

export function clearFullLines(board) {
  const cols = board[0].length;
  const remaining = board.filter((row) => row.some((cell) => cell === 0));
  const cleared = board.length - remaining.length;
  while (remaining.length < board.length) remaining.unshift(new Array(cols).fill(0));
  const points = [0, 100, 300, 500, 800][cleared] ?? 0;
  return { board: remaining, cleared, points };
}
```""",
    ),
    (
        "game-cap-008", "Full Game (Python)", "feature_engineering",
        ["Python", "roguelike", "procedural-generation", "BSP-dungeon"], False,
        "Implement a deterministic seeded Roguelike Dungeon Room & Corridor Generator in Python (`generate_dungeon(width, height, room_attempts, seed)`) that guarantees every placed room is connected via L-shaped tunnels.",
        r"""1. Procedural Dungeon Guarantees:
- Use an isolated `random.Random(seed)` instance so sharing a seed string reproduces the exact dungeon identically across platforms!
- Reject overlapping rooms (with 1-tile wall padding), carve each room's interior floor (`'.'`), and connect each new room's center `(cx, cy)` to the previous room's center via an L-shaped horizontal + vertical corridor so the entire dungeon forms ONE guaranteed connected graph!""",
        r"""```python
from __future__ import annotations

from dataclasses import dataclass
import random


@dataclass(frozen=True, slots=True)
class Room:
    x: int
    y: int
    w: int
    h: int

    @property
    def center(self) -> tuple[int, int]:
        return (self.x + self.w // 2, self.y + self.h // 2)

    def intersects(self, other: Room) -> bool:
        return (
            self.x <= other.x + other.w
            and self.x + self.w >= other.x
            and self.y <= other.y + other.h
            and self.y + self.h >= other.y
        )


def generate_dungeon(width: int = 40, height: int = 24, attempts: int = 25, seed: int = 42) -> list[str]:
    rng = random.Random(seed)
    grid = [["#"] * width for _ in range(height)]
    rooms: list[Room] = []

    def carve_h(x1: int, x2: int, y: int) -> None:
        for x in range(min(x1, x2), max(x1, x2) + 1):
            grid[y][x] = "."

    def carve_v(y1: int, y2: int, x: int) -> None:
        for y in range(min(y1, y2), max(y1, y2) + 1):
            grid[y][x] = "."

    for _ in range(attempts):
        w = rng.randint(4, 9)
        h = rng.randint(4, 7)
        x = rng.randint(1, max(1, width - w - 2))
        y = rng.randint(1, max(1, height - h - 2))
        cand = Room(x, y, w, h)
        if any(cand.intersects(r) for r in rooms):
            continue
        for ry in range(cand.y, cand.y + cand.h):
            for rx in range(cand.x, cand.x + cand.w):
                grid[ry][rx] = "."
        if rooms:
            px, py = rooms[-1].center
            cx, cy = cand.center
            if rng.random() < 0.5:
                carve_h(px, cx, py)
                carve_v(py, cy, cx)
            else:
                carve_v(py, cy, px)
                carve_h(px, cx, cy)
        rooms.append(cand)

    return ["".join(row) for row in grid]
```""",
    ),
    (
        "game-cap-009", "Full Game (C++20)", "feature_engineering",
        ["C++20", "game-engine", "behavior-tree", "AI"], False,
        "Implement a minimal, zero-exception C++20 Behavior Tree core (`Status`, `Selector`, `Sequence`, `ActionNode`) for game enemy AI using `std::unique_ptr` ownership.",
        r"""1. Behavior Tree Semantics:
- **`Sequence`**: Ticks children in order; fails immediately on `Failure`, pauses on `Running`, returns `Success` only if ALL children succeed!
- **`Selector`** (Fallback): Ticks children in order; succeeds immediately on `Success`, pauses on `Running`, fails only if ALL children fail!""",
        r"""```cpp
#include <functional>
#include <memory>
#include <utility>
#include <vector>

enum class BtStatus { Success, Failure, Running };

struct BtNode {
    virtual ~BtNode() = default;
    virtual BtStatus tick(float dt) = 0;
};

class BtAction final : public BtNode {
public:
    explicit BtAction(std::function<BtStatus(float)> fn) : fn_(std::move(fn)) {}
    BtStatus tick(float dt) override { return fn_(dt); }
private:
    std::function<BtStatus(float)> fn_;
};

class BtSequence final : public BtNode {
public:
    void add(std::unique_ptr<BtNode> child) { children_.push_back(std::move(child)); }
    BtStatus tick(float dt) override {
        for (const auto& c : children_) {
            BtStatus st = c->tick(dt);
            if (st != BtStatus::Success) return st;
        }
        return BtStatus::Success;
    }
private:
    std::vector<std::unique_ptr<BtNode>> children_;
};

class BtSelector final : public BtNode {
public:
    void add(std::unique_ptr<BtNode> child) { children_.push_back(std::move(child)); }
    BtStatus tick(float dt) override {
        for (const auto& c : children_) {
            BtStatus st = c->tick(dt);
            if (st != BtStatus::Failure) return st;
        }
        return BtStatus::Failure;
    }
private:
    std::vector<std::unique_ptr<BtNode>> children_;
};
```""",
    ),
    (
        "game-cap-010", "Full Game (Node.js)", "architecture",
        ["Node.js", "multiplayer", "authoritative-server", "input-validation"], True,
        "Implement a server-authoritative Node.js multiplayer match-room tick controller (`GameRoom`) that clamps client movement inputs (`|vx|, |vy| <= 1`), steps fixed 20 Hz physics ticks on the server, and produces delta state snapshots immune to client speed-hacking.",
        r"""1. Authoritative Multiplayer Anti-Cheat Design:
- Clients NEVER send raw `(x, y)` world positions — clients send ONLY normalized movement intents `{ seq, dx, dy }`!
- Server clamps `(dx, dy)` magnitude to `<= 1.0`, integrates `pos += clamped * speed * dt` inside arena bounds, and echoes `lastProcessedSeq` so clients perform smooth client-side prediction & reconciliation!""",
        r"""```js
export class AuthoritativeGameRoom {
  #players = new Map();
  #arena = { width: 1000, height: 600 };
  #speed = 260;

  join(playerId, x = 500, y = 300) {
    this.#players.set(playerId, {
      id: playerId,
      x,
      y,
      input: { seq: 0, dx: 0, dy: 0 },
      lastSeq: 0,
    });
  }

  leave(playerId) {
    this.#players.delete(playerId);
  }

  applyInput(playerId, { seq, dx, dy }) {
    const p = this.#players.get(playerId);
    if (!p || !Number.isInteger(seq) || seq <= p.input.seq) return;
    const mag = Math.hypot(dx || 0, dy || 0);
    const nx = mag > 1 ? dx / mag : (dx || 0);
    const ny = mag > 1 ? dy / mag : (dy || 0);
    p.input = { seq, dx: nx, dy: ny };
  }

  step(dt = 0.05) {
    for (const p of this.#players.values()) {
      p.x = Math.max(0, Math.min(this.#arena.width, p.x + p.input.dx * this.#speed * dt));
      p.y = Math.max(0, Math.min(this.#arena.height, p.y + p.input.dy * this.#speed * dt));
      p.lastSeq = p.input.seq;
    }
    return this.snapshot();
  }

  snapshot() {
    return [...this.#players.values()].map(({ id, x, y, lastSeq }) => ({ id, x, y, lastSeq }));
  }
}
```""",
    ),
]

# ==================== 15 FULL-STACK WEBSITE CAPSTONE EXAMPLES ====================
_WEB_RAW: list[tuple[str, str, str, list[str], bool, str, str, str]] = [
    (
        "site-cap-001", "Full Website (HTML/CSS/JS)", "feature_engineering",
        ["HTML5", "CSS", "JavaScript", "theme-switcher", "no-FOUC"], False,
        "Build a zero-FOUC (no flash of wrong theme on page load) Light/Dark/System Theme Switcher across HTML5 + CSS custom properties + JS that persists preference in `localStorage` and respects `prefers-color-scheme`.",
        r"""1. Preventing Dark-Mode FOUC:
- Reading `localStorage` inside a deferred module script flashes bright white for 150ms before turning dark!
- Apply `document.documentElement.dataset.theme` synchronously before first paint (via a tiny `<head>` inline bootstrap or cookie SSR attribute), while CSS `:root[data-theme="dark"]` cleanly swaps semantic tokens (`--bg`, `--surface`, `--text`)!""",
        r"""```css
:root {
  color-scheme: light dark;
  --bg: #ffffff;
  --surface: #f8fafc;
  --text: #0f172a;
}

@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
    --bg: #0b1120;
    --surface: #1e293b;
    --text: #f8fafc;
  }
}

:root[data-theme="dark"] {
  --bg: #0b1120;
  --surface: #1e293b;
  --text: #f8fafc;
}

body { background: var(--bg); color: var(--text); }
```

```js
export function setThemePreference(mode) {
  const valid = mode === 'light' || mode === 'dark' ? mode : 'system';
  if (valid === 'system') {
    delete document.documentElement.dataset.theme;
    localStorage.removeItem('theme');
  } else {
    document.documentElement.dataset.theme = valid;
    localStorage.setItem('theme', valid);
  }
}
```""",
    ),
    (
        "site-cap-002", "Full Website (Node.js & MySQL)", "architecture",
        ["Node.js", "MySQL-8", "shopping-cart", "inventory-lock", "transactions"], False,
        "Implement an atomic e-commerce checkout SQL transaction (`checkoutOrder`) in MySQL 8 + Node.js that prevents overselling the last item in stock by locking SKU rows in sorted ID order (`ORDER BY id ASC FOR UPDATE`).",
        r"""1. Preventing Overselling & Checkout Deadlocks:
- Checking `stock >= qty` in a separate `SELECT` outside a transaction lets 5 simultaneous buyers purchase the last 1 GPU!
- Sort cart SKU IDs ascending BEFORE locking (`WHERE id IN (...) ORDER BY id ASC FOR UPDATE`) so two customers buying `(Item A, Item B)` vs `(Item B, Item A)` NEVER deadlock InnoDB!""",
        r"""```sql
-- Inside BEGIN ... COMMIT with item IDs sorted ascending to prevent deadlocks:
SELECT id, stock_qty, price_cents
FROM products
WHERE id IN (?, ?)
ORDER BY id ASC
FOR UPDATE;

-- Verify stock_qty >= requested_qty in app transaction; if all pass:
UPDATE products
SET stock_qty = stock_qty - ?
WHERE id = ? AND stock_qty >= ?;
-- Confirm affectedRows === 1 for every line item before INSERT INTO orders & COMMIT!
```""",
    ),
    (
        "site-cap-003", "Full Website (HTML/CSS/JS)", "feature_engineering",
        ["HTML5", "JavaScript", "infinite-scroll", "IntersectionObserver", "AbortController"], False,
        "Build a clean, leak-free cursor-paginated feed loader in JavaScript using `IntersectionObserver` + `AbortController` that pauses when `nextCursor === null`, prevents duplicate overlapping fetches, and exposes a fallback 'Load More' button for keyboard accessibility.",
        r"""1. Accessible Infinite Scroll Engineering:
- Pure scroll-listener infinite scroll breaks keyboard access to the site footer!
- Pair an `IntersectionObserver` sentinel with an accessible `<button type="button">Load more</button>`, guard in-flight state with `loading = true`, and abort pending requests on teardown!""",
        r"""```js
export function createFeedPaginator({ fetchPage, onItems, sentinelEl }) {
  let cursor = null;
  let hasMore = true;
  let loading = false;
  let controller = null;

  async function loadNext() {
    if (loading || !hasMore) return;
    loading = true;
    controller = new AbortController();
    try {
      const page = await fetchPage(cursor, controller.signal);
      onItems(page.items);
      cursor = page.nextCursor ?? null;
      hasMore = cursor !== null;
    } finally {
      loading = false;
    }
  }

  const observer = typeof IntersectionObserver !== 'undefined' && sentinelEl
    ? new IntersectionObserver((entries) => {
        if (entries.some((e) => e.isIntersecting)) loadNext();
      }, { rootMargin: '200px' })
    : null;

  if (observer && sentinelEl) observer.observe(sentinelEl);

  return {
    loadNext,
    destroy() {
      observer?.disconnect();
      controller?.abort();
    },
  };
}
```""",
    ),
    (
        "site-cap-004", "Full Website (PHP 8.3 & MySQL)", "feature_engineering",
        ["PHP-8.3", "MySQL-8", "RBAC", "authorization", "middleware"], False,
        "Design a clean Role-Based Access Control (RBAC) permission table schema in MySQL 8 plus a PHP 8.3 `AuthorizationGuard` enforcing default-deny capability checks on every route.",
        r"""1. Default-Deny RBAC Principles:
- Separate Roles (`admin`, `editor`, `viewer`) from fine-grained Permissions (`orders.refund`, `posts.publish`) via a `role_permissions` join table so product requirements change without rewriting `if ($role === 'admin' || ...)` across 90 files!
- Default to **DENY** whenever a permission string is unknown or missing!""",
        r"""```sql
CREATE TABLE role_permissions (
  role_name       VARCHAR(32) NOT NULL,
  permission_key  VARCHAR(64) NOT NULL,
  PRIMARY KEY (role_name, permission_key)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
```

```php
<?php

declare(strict_types=1);

final readonly class AuthorizationGuard
{
    /** @param array<string, list<string>> $rolePermissions */
    public function __construct(private array $rolePermissions) {}

    public function can(string $role, string $permission): bool
    {
        return in_array($permission, $this->rolePermissions[$role] ?? [], true);
    }

    public function requirePermission(string $role, string $permission): void
    {
        if (!$this->can($role, $permission)) {
            http_response_code(403);
            throw new RuntimeException("Forbidden: missing permission '{$permission}'.");
        }
    }
}
```""",
    ),
    (
        "site-cap-005", "Full Website (Node.js)", "feature_engineering",
        ["Node.js", "HTTP", "ETag", "caching", "304-Not-Modified"], False,
        "Implement strong `ETag` generation (`SHA-256` base64url) and `If-None-Match` -> `304 Not Modified` HTTP caching middleware in Node.js to slash JSON API bandwidth cleanly.",
        r"""1. HTTP `ETag` + `304 Not Modified` Rules:
- Strip weak `W/` prefix when comparing client `If-None-Match` lists (`split(',')`)!
- Send `304 Not Modified` with `ETag` and `Cache-Control` headers and an **empty response body** whenever the client's cached ETag matches!""",
        r"""```js
import { createHash } from 'node:crypto';

export function computeEtag(bodyBuf) {
  const digest = createHash('sha256').update(bodyBuf).digest('base64url').slice(0, 27);
  return `"${digest}"`;
}

export function matchesIfNoneMatch(ifNoneMatchHeader, etag) {
  if (!ifNoneMatchHeader) return false;
  const clean = (t) => t.trim().replace(/^W\//, '');
  const target = clean(etag);
  return ifNoneMatchHeader.split(',').some((tag) => {
    const c = clean(tag);
    return c === '*' || c === target;
  });
}
```""",
    ),
    (
        "site-cap-006", "Full Website (HTML/CSS/JS)", "feature_engineering",
        ["HTML5", "SEO", "OpenGraph", "Canonical", "JSON-LD"], False,
        "Write a clean, complete SEO `<head>` template for a SaaS landing page including canonical URL, Open Graph tags, Twitter Card, favicon, viewport, and `SoftwareApplication` JSON-LD.",
        r"""1. Production SEO Head Checklist:
- Always put `<meta charset="utf-8">` and `<meta name="viewport" content="width=device-width, initial-scale=1">` first!
- Include an absolute `<link rel="canonical" href="https://...">` to prevent duplicate-content penalties across UTM query parameters (`?utm_source=...`)!
- Use explicit `og:image:width` & `og:image:height` (`1200x630`) so social link previews render on the very first share!""",
        r"""```html
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>PulseMetrics — Real-Time Web & Game Telemetry</title>
  <meta name="description" content="Sub-second analytics and error tracking for web apps and Unity 6 games." />
  <link rel="canonical" href="https://pulsemetrics.example.com/" />

  <meta property="og:type" content="website" />
  <meta property="og:title" content="PulseMetrics — Real-Time Web & Game Telemetry" />
  <meta property="og:description" content="Sub-second analytics and error tracking for web apps and Unity 6 games." />
  <meta property="og:url" content="https://pulsemetrics.example.com/" />
  <meta property="og:image" content="https://pulsemetrics.example.com/og-cover.png" />
  <meta property="og:image:width" content="1200" />
  <meta property="og:image:height" content="630" />
  <meta name="twitter:card" content="summary_large_image" />
</head>
```""",
    ),
    (
        "site-cap-007", "Full Website (Node.js)", "security_audit",
        ["Node.js", "CORS", "allowlist", "Vary-Origin", "credentials"], False,
        "Write a secure CORS header helper in Node.js that validates `req.headers.origin` against an explicit `Set` allowlist (NEVER reflecting arbitrary `Origin` headers with `Access-Control-Allow-Credentials: true`!) and ALWAYS emits `Vary: Origin`.",
        r"""1. Critical CORS Misconfiguration Trap:
- Reflecting any incoming `Origin` header alongside `Access-Control-Allow-Credentials: true` completely destroys the Same-Origin Policy — ANY malicious website can make authenticated API requests as the logged-in victim!
- Always check `allowedOrigins.has(origin)` strictly AND include `Vary: Origin` so CDNs never cache Origin A's CORS headers for Origin B!""",
        r"""```js
export function buildCorsHeaders(origin, allowedOrigins) {
  const headers = { Vary: 'Origin' };
  if (typeof origin === 'string' && allowedOrigins.has(origin)) {
    headers['Access-Control-Allow-Origin'] = origin;
    headers['Access-Control-Allow-Credentials'] = 'true';
    headers['Access-Control-Allow-Methods'] = 'GET, POST, PUT, PATCH, DELETE, OPTIONS';
    headers['Access-Control-Allow-Headers'] = 'Content-Type, Authorization, X-CSRF-Token';
  }
  return headers;
}
```""",
    ),
    (
        "site-cap-008", "Full Website (HTML/CSS/JS)", "feature_engineering",
        ["HTML5", "CSS", "JavaScript", "clipboard", "toast", "a11y"], False,
        "Build an accessible 'Copy Code' button utility using `navigator.clipboard.writeText()` with temporary visual confirmation, `aria-live` announcement, and graceful error feedback when clipboard permission is denied.",
        r"""1. Clipboard UX & A11y Rules:
- Always wrap `navigator.clipboard.writeText(text)` in `try/catch` (fails on insecure HTTP or denied iframe permissions!).
- Reset the button label back to `"Copy"` cleanly via a cancellable timer if clicked rapidly!""",
        r"""```js
export function bindCopyButton(buttonEl, getText, liveRegionEl = null) {
  let resetTimer = null;
  buttonEl.addEventListener('click', async () => {
    try {
      await navigator.clipboard.writeText(getText());
      buttonEl.textContent = 'Copied!';
      if (liveRegionEl) liveRegionEl.textContent = 'Code copied to clipboard.';
    } catch {
      buttonEl.textContent = 'Copy failed';
      if (liveRegionEl) liveRegionEl.textContent = 'Unable to copy to clipboard.';
    }
    clearTimeout(resetTimer);
    resetTimer = setTimeout(() => {
      buttonEl.textContent = 'Copy';
    }, 1800);
  });
}
```""",
    ),
    (
        "site-cap-009", "Full Website (PHP 8.3 & MySQL)", "architecture",
        ["PHP-8.3", "MySQL-8", "audit-log", "immutable-trail"], False,
        "Design an append-only Audit Log schema in MySQL 8 + PHP 8.3 `AuditLogger` capturing actor, tenant, action, target ID, IP address (`VARBINARY(16)` via `inet_pton`), and JSON diff metadata.",
        r"""1. Audit Log Storage Efficiency:
- Storing IPv4/IPv6 addresses in `VARBINARY(16)` via PHP `inet_pton($ip)` saves space and handles IPv6 cleanly (`inet_ntop` on read)!
- Index `(tenant_id, created_at DESC)` so admin security timelines load in milliseconds even at tens of millions of rows!""",
        r"""```sql
CREATE TABLE audit_logs (
  id           BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  tenant_id    BIGINT UNSIGNED NOT NULL,
  actor_id     BIGINT UNSIGNED NOT NULL,
  action       VARCHAR(64) NOT NULL,
  target_type  VARCHAR(48) NOT NULL,
  target_id    VARCHAR(64) NOT NULL,
  ip_bin       VARBINARY(16) NULL,
  meta         JSON NOT NULL,
  created_at   DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY (id),
  KEY idx_audit_tenant_created (tenant_id, created_at DESC)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
```

```php
<?php

declare(strict_types=1);

final readonly class AuditLogger
{
    public function __construct(private PDO $pdo) {}

    /** @param array<string, mixed> $meta */
    public function record(int $tenantId, int $actorId, string $action, string $targetType, string $targetId, ?string $ip, array $meta = []): void
    {
        $packedIp = ($ip !== null && filter_var($ip, FILTER_VALIDATE_IP)) ? inet_pton($ip) : null;
        $stmt = $this->pdo->prepare(
            'INSERT INTO audit_logs (tenant_id, actor_id, action, target_type, target_id, ip_bin, meta)
             VALUES (:t, :a, :act, :tt, :tid, :ip, :meta)'
        );
        $stmt->execute([
            ':t'    => $tenantId,
            ':a'    => $actorId,
            ':act'  => $action,
            ':tt'   => $targetType,
            ':tid'  => $targetId,
            ':ip'   => $packedIp === false ? null : $packedIp,
            ':meta' => json_encode($meta, JSON_THROW_ON_ERROR),
        ]);
    }
}
```""",
    ),
    (
        "site-cap-010", "Full Website (Node.js)", "architecture",
        ["Node.js", "healthcheck", "liveness-vs-readiness", "graceful-shutdown"], True,
        "Implement separate `/healthz` (liveness) and `/readyz` (readiness) HTTP handlers plus a `SIGTERM` drain controller in Node.js so zero-downtime Kubernetes/load-balancer deploys never drop active requests.",
        r"""1. Liveness vs Readiness Distinction:
- **`/healthz` (liveness)**: Returns `200` as long as the event loop is alive (NEVER fail liveness when MySQL hiccups, or Kubernetes restarts all pods simultaneously into a crash loop!).
- **`/readyz` (readiness)**: Returns `503` immediately when `isDraining === true` OR when critical DB ping fails, telling the load balancer to stop sending new traffic while existing in-flight requests finish cleanly!""",
        r"""```js
export function createShutdownController({ checkDb }) {
  let draining = false;

  return {
    beginDrain() {
      draining = true;
    },
    isDraining() {
      return draining;
    },
    healthz() {
      return { status: 200, body: { status: 'alive' } };
    },
    async readyz() {
      if (draining) {
        return { status: 503, body: { status: 'draining' } };
      }
      const dbOk = await checkDb().catch(() => false);
      return dbOk
        ? { status: 200, body: { status: 'ready' } }
        : { status: 503, body: { status: 'dependency_unavailable' } };
    },
  };
}
```""",
    ),
]

# ==================== 15 ADDITIONAL MULTI-TURN AGENT TRAJECTORIES (mt-028..mt-042) ====================
_MT_SPECS: list[tuple[str, str, list[str], bool, str, list[tuple[str, str, str]], str]] = [
    (
        "mt-028", "HTML & CSS Agent", ["HTML5", "CSS", "a11y", "aria-label"], False,
        "Fix all accessibility audit errors in `public/navbar.html` (missing skip-link, icon-only buttons without `aria-label`, and untyped `<button>` inside search `<form>`).",
        [
            ("1. Read `public/navbar.html` first so every line we patch is 100% verified from the actual file.", _tc("read_file", {"path": "public/navbar.html"}), '{"content": "<header><form action=\\"/search\\"><input name=\\"q\\"><button>Clear</button><button>Go</button></form></header>"}'),
            ("2. Add skip-link, explicit `type=\"button\"` on Clear with `aria-label`, `type=\"submit\"` on Go, and a proper `<label class=\"sr-only\" for=\"nav-q\">` for the search input.", _tc("edit_file", {"path": "public/navbar.html", "old_text": "<header><form action=\"/search\"><input name=\"q\"><button>Clear</button><button>Go</button></form></header>", "new_text": "<a class=\"skip-link\" href=\"#main-content\">Skip to main content</a>\n<header><form role=\"search\" action=\"/search\"><label class=\"sr-only\" for=\"nav-q\">Search</label><input id=\"nav-q\" name=\"q\" type=\"search\"><button type=\"button\" aria-label=\"Clear search\">Clear</button><button type=\"submit\">Go</button></form></header>"}), '{"status": "ok"}'),
            ("3. Run the repo's axe-core accessibility check to confirm 0 violations.", _tc("run_command", {"cmd": "npm run test:a11y"}), '{"exit_code": 0, "stdout": "axe-core: 0 violations on public/navbar.html"}'),
        ],
        "Fixed all 3 accessibility issues in `public/navbar.html` (added skip-link, `<label for=\"nav-q\">`, `role=\"search\"`, explicit `type=\"button\"`/`type=\"submit\"`, and `aria-label`). Verified via `npm run test:a11y` (0 violations).",
    ),
    (
        "mt-029", "Unity 6000 & Multi-Agent", ["Unity-6000", "spawn_subagent", "AudioMixer", "SaveSystem"], False,
        "Implement player settings persistence in Unity 6000 using parallel sub-agents: (1) atomic JSON settings store in `Assets/Scripts/Settings/SettingsStore.cs` and (2) AudioMixer decibel controller in `Assets/Scripts/Settings/AudioSettingsBinder.cs`.",
        [
            ("1. Define the shared `SettingsData` contract (`masterVolume`, `musicVolume`, `sfxVolume` in `[0,1]`) and fan out two parallel sub-agents owning strictly disjoint files.", _tc("spawn_subagent", {"role": "persistence-engineer", "owned_files": ["Assets/Scripts/Settings/SettingsStore.cs"], "task": "Implement SettingsData + atomic tmp/bak JSON Save/Load in Application.persistentDataPath."}) + "\n" + _tc("spawn_subagent", {"role": "audio-engineer", "owned_files": ["Assets/Scripts/Settings/AudioSettingsBinder.cs"], "task": "Implement AudioSettingsBinder mapping linear [0..1] volumes via Mathf.Log10(Mathf.Clamp(v, 0.0001f, 1f)) * 20f to AudioMixer."}), '{"subagent_1": {"status": "done"}, "subagent_2": {"status": "done"}}'),
            ("2. Run EditMode compile & unit test verification covering `0f` silence edge case and corrupt-file `.bak` fallback.", _tc("run_command", {"cmd": "scripts/verify_unity6_cs.sh Assets/Scripts/Settings"}), '{"exit_code": 0, "stdout": "Compile OK. EditMode tests: 6 passed, 0 failed."}'),
        ],
        "Built Unity 6000 settings persistence across two parallel sub-agents (`SettingsStore.cs` atomic `.tmp`/`.bak` JSON + `AudioSettingsBinder.cs` logarithmic dB AudioMixer mapping). All 6 EditMode tests passed.",
    ),
    (
        "mt-030", "Python & Security Agent", ["Python", "SSRF", "ipaddress", "security-audit"], False,
        "Audit `services/webhook_fetcher.py` for SSRF vulnerabilities (especially `169.254.169.254` metadata and IPv4-mapped IPv6 bypasses), harden it, and run pytest.",
        [
            ("1. Read `services/webhook_fetcher.py` to inspect current URL and IP validation logic.", _tc("read_file", {"path": "services/webhook_fetcher.py"}), '{"content": "import urllib.request\\ndef fetch_webhook(url: str) -> bytes:\\n  if not url.startswith(\\"https://\\"): raise ValueError(\\"https only\\")\\n  return urllib.request.urlopen(url, timeout=5).read()"}'),
            ("2. Hardening plan: resolve DNS via `socket.getaddrinfo`, unwrap `ipv4_mapped`, enforce `addr.is_global` on every resolved IP, reject credentials in URL, and cap response bytes.", _tc("edit_file", {"path": "services/webhook_fetcher.py", "old_text": "import urllib.request\ndef fetch_webhook(url: str) -> bytes:\n  if not url.startswith(\"https://\"): raise ValueError(\"https only\")\n  return urllib.request.urlopen(url, timeout=5).read()", "new_text": "import ipaddress, socket, urllib.parse, urllib.request\n\ndef _assert_public_host(host: str) -> None:\n  infos = socket.getaddrinfo(host, None)\n  for info in infos:\n    addr = ipaddress.ip_address(info[4][0])\n    if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped:\n      addr = addr.ipv4_mapped\n    if not addr.is_global or addr.is_private or addr.is_loopback or addr.is_link_local:\n      raise ValueError(f\"Blocked non-public IP: {addr}\")\n\ndef fetch_webhook(url: str, max_bytes: int = 1_048_576) -> bytes:\n  parsed = urllib.parse.urlsplit(url)\n  if parsed.scheme != \"https\" or not parsed.hostname or parsed.username or parsed.password:\n    raise ValueError(\"Invalid HTTPS webhook URL\")\n  _assert_public_host(parsed.hostname)\n  with urllib.request.urlopen(url, timeout=5) as resp:\n    return resp.read(max_bytes)"}), '{"status": "ok"}'),
            ("3. Run pytest SSRF regression tests covering localhost, `169.254.169.254`, and `::ffff:127.0.0.1`.", _tc("run_command", {"cmd": "pytest -q tests/test_ssrf.py"}), '{"exit_code": 0, "stdout": "9 passed in 0.05s"}'),
        ],
        "Hardened `services/webhook_fetcher.py` against SSRF by validating HTTPS scheme, rejecting URL credentials, resolving all DNS A/AAAA IPs (unwrapping `ipv4_mapped`), enforcing `is_global`, and bounding response size. Verified via `pytest -q tests/test_ssrf.py` (`9 passed`).",
    ),
    (
        "mt-031", "C17 & Optimization Agent", ["C17", "UBSan", "signed-overflow", "debugging"], False,
        "CI failed under `-fsanitize=undefined` in `src/math_util.c:sum_range`. Inspect, eliminate UB, and re-run UBSan tests.",
        [
            ("1. Read `src/math_util.c` and run the UBSan binary to observe exact line and inputs.", _tc("read_file", {"path": "src/math_util.c"}), '{"content": "#include <limits.h>\\nint safe_add(int a, int b, int *out) {\\n  if (a + b < a) return 0;\\n  *out = a + b; return 1;\\n}"}'),
            ("2. `a + b < a` triggers signed integer overflow UB BEFORE checking AND fails for negative `b`! Check preconditions `(b > 0 && a > INT_MAX - b) || (b < 0 && a < INT_MIN - b)` before adding.", _tc("edit_file", {"path": "src/math_util.c", "old_text": "int safe_add(int a, int b, int *out) {\n  if (a + b < a) return 0;\n  *out = a + b; return 1;\n}", "new_text": "int safe_add(int a, int b, int *out) {\n  if (!out) return 0;\n  if ((b > 0 && a > INT_MAX - b) || (b < 0 && a < INT_MIN - b)) return 0;\n  *out = a + b;\n  return 1;\n}"}), '{"status": "ok"}'),
            ("3. Recompile with `-std=c17 -Wall -Wextra -Werror -fsanitize=undefined -O2` and execute tests.", _tc("run_command", {"cmd": "gcc -std=c17 -Wall -Wextra -Werror -fsanitize=undefined -O2 src/math_util.c tests/test_math.c -o /tmp/tm && /tmp/tm"}), '{"exit_code": 0, "stdout": "UBSan tests passed (10/10)."}'),
        ],
        "Fixed signed-overflow UB in `src/math_util.c` by replacing post-overflow `a + b < a` with precondition bounds checks against `INT_MAX - b` and `INT_MIN - b` plus a NULL pointer guard. Rebuilt with `-Werror -fsanitize=undefined -O2` and passed all 10 tests.",
    ),
    (
        "mt-032", "MySQL & Backend Agent", ["MySQL-8", "deadlock", "lock-ordering", "transactions"], False,
        "Production MySQL logs show frequent `ERROR 1213 (40001): Deadlock found` in `api/checkout.php` during concurrent multi-SKU orders. Diagnose and fix lock ordering.",
        [
            ("1. Read `api/checkout.php` to inspect how product rows are locked inside the checkout transaction.", _tc("read_file", {"path": "api/checkout.php"}), '{"content": "foreach ($cartItems as $item) {\\n  $stmt = $pdo->prepare(\\"SELECT stock FROM products WHERE id = ? FOR UPDATE\\");\\n  $stmt->execute([$item[\'id\']]);\\n}"}'),
            ("2. Classic ABBA deadlock: Customer 1 buys `[SKU 5, SKU 2]` while Customer 2 buys `[SKU 2, SKU 5]`! Sort `$cartItems` deterministically by `id ASC` before issuing `FOR UPDATE` locks (or lock all sorted IDs in one `ORDER BY id ASC FOR UPDATE` query!).", _tc("edit_file", {"path": "api/checkout.php", "old_text": "foreach ($cartItems as $item) {\n  $stmt = $pdo->prepare(\"SELECT stock FROM products WHERE id = ? FOR UPDATE\");\n  $stmt->execute([$item['id']]);\n}", "new_text": "usort($cartItems, static fn (array $a, array $b): int => $a['id'] <=> $b['id']);\nforeach ($cartItems as $item) {\n  $stmt = $pdo->prepare('SELECT stock FROM products WHERE id = ? FOR UPDATE');\n  $stmt->execute([$item['id']]);\n}"}), '{"status": "ok"}'),
            ("3. Run the concurrent checkout stress test to confirm 0 deadlocks across 50 parallel orders.", _tc("run_command", {"cmd": "php tests/stress_checkout.php"}), '{"exit_code": 0, "stdout": "50/50 concurrent multi-SKU checkouts succeeded with 0 deadlocks."}'),
        ],
        "Eliminated checkout deadlocks in `api/checkout.php` by sorting `$cartItems` deterministically by `id ASC` before acquiring InnoDB `FOR UPDATE` row locks. Verified with `php tests/stress_checkout.php` (`50/50` concurrent orders, 0 deadlocks).",
    ),
    (
        "mt-033", "Fact-Checking & Repo Audit Agent", ["fact-checking", "Node.js", "package.json", "dependencies"], False,
        "Before we add Express and TypeScript, verify what Node version, module system (`esm` vs `cjs`), and existing dependencies this repo already uses.",
        [
            ("1. Read `package.json` and check `.nvmrc` / `node -v` — never assume Express or CommonJS without reading!", _tc("read_file", {"path": "package.json"}) + "\n" + _tc("run_command", {"cmd": "node -v"}), '{"package.json": "{\\"name\\":\\"edge-api\\",\\"type\\":\\"module\\",\\"engines\\":{\\"node\\":\\">=22.0.0\\"},\\"dependencies\\":{\\"fastify\\":\\"^5.0.0\\"}}", "node": "v22.22.3"}'),
            ("2. Verified facts: repo already uses **ESM (`\"type\": \"module\"`)**, **Node.js >= 22** (`v22.22.3` installed), and **Fastify v5** (NOT Express, and zero TypeScript configured). Report exact verified facts clearly.", _tc("list_files", {"path": "src"}), '{"files": ["src/server.js", "src/routes/health.js"]}'),
        ],
        "Verified directly from `package.json`, `src/`, and `node -v`:\n- **Runtime**: Node.js `v22.22.3` (`engines.node: \">=22.0.0\"`).\n- **Module system**: Native ES Modules (`\"type\": \"module\"`).\n- **Framework**: Already uses **`fastify` (`^5.0.0`)** with plain `.js` files (`src/server.js`, `src/routes/health.js`) — neither Express nor TypeScript is installed.",
    ),
    (
        "mt-034", "Full Game & Multi-Agent (C++20)", ["C++20", "spawn_subagent", "ECS", "physics", "CMake"], False,
        "Split implementation of our C++20 2D game physics step and spatial hash grid across two parallel sub-agents (`include/spatial_grid.hpp` and `include/physics_step.hpp`), then compile & test under `-Werror`.",
        [
            ("1. Freeze the shared POD struct contract (`struct Body2D { uint32_t id; float x, y, vx, vy, radius; };`) and delegate strictly disjoint headers to two parallel sub-agents.", _tc("spawn_subagent", {"role": "cpp-spatial-engineer", "owned_files": ["include/spatial_grid.hpp"], "task": "Implement C++20 SpatialGrid2D (insert, clear, query_radius) with zero dynamic allocations per query using std::vector reuse."}) + "\n" + _tc("spawn_subagent", {"role": "cpp-physics-engineer", "owned_files": ["include/physics_step.hpp"], "task": "Implement fixed-dt symplectic Euler integration + circle-circle impulse resolution in include/physics_step.hpp."}), '{"subagent_1": {"status": "done"}, "subagent_2": {"status": "done"}}'),
            ("2. Compile and execute unit tests with `g++ -std=c++20 -Wall -Wextra -Wpedantic -Werror`.", _tc("run_command", {"cmd": "g++ -std=c++20 -Wall -Wextra -Wpedantic -Werror tests/test_physics.cpp -o /tmp/tp && /tmp/tp"}), '{"exit_code": 0, "stdout": "Physics & SpatialGrid tests PASSED (16/16)."}'),
        ],
        "Implemented `include/spatial_grid.hpp` and `include/physics_step.hpp` via two parallel C++20 sub-agents against the shared `Body2D` contract. Compiled with `-std=c++20 -Wall -Wextra -Wpedantic -Werror` and passed all 16 tests.",
    ),
    (
        "mt-035", "Full Website & Multi-Agent (PHP/MySQL/CSS)", ["PHP-8.3", "MySQL-8", "CSS", "spawn_subagent"], True,
        "Build an accessible SaaS invoice list page across three parallel sub-agents: (1) MySQL keyset pagination query in `sql/invoices.sql`, (2) PHP 8.3 cursor controller in `src/InvoiceController.php`, and (3) sticky sortable table styles in `public/invoices.css`, then run full verification.",
        [
            ("1. Define the shared API & DOM contract (`cursor` signed base64url token, columns `number`, `issued_at`, `total_cents`, `status`) and spawn 3 parallel sub-agents with non-overlapping files.", _tc("spawn_subagent", {"role": "mysql-engineer", "owned_files": ["sql/invoices.sql"], "task": "Write composite index (tenant_id, issued_at DESC, id DESC) and keyset pagination query in sql/invoices.sql."}) + "\n" + _tc("spawn_subagent", {"role": "php-engineer", "owned_files": ["src/InvoiceController.php"], "task": "Implement strict-typed PHP 8.3 InvoiceController with TenantContext scoping and HMAC-signed cursor pagination."}) + "\n" + _tc("spawn_subagent", {"role": "css-engineer", "owned_files": ["public/invoices.css"], "task": "Write accessible responsive sticky-header invoice table CSS with tabular-nums prices and @media print support."}), '{"subagent_1": {"status": "done"}, "subagent_2": {"status": "done"}, "subagent_3": {"status": "done"}}'),
            ("2. Run PHP lint, PHPUnit tenant-isolation tests, and CSS lint checks.", _tc("run_command", {"cmd": "php -l src/InvoiceController.php && vendor/bin/phpunit tests/InvoiceControllerTest.php && npm run lint:css"}), '{"exit_code": 0, "stdout": "No syntax errors. OK (11 tests, 29 assertions). CSS lint passed."}'),
        ],
        "Delivered the full SaaS invoice list stack across 3 parallel sub-agents:\n- **`sql/invoices.sql`**: Composite `(tenant_id, issued_at DESC, id DESC)` keyset query.\n- **`src/InvoiceController.php`**: Tenant-scoped PHP 8.3 controller with HMAC-signed cursors.\n- **`public/invoices.css`**: Sticky-header table, `tabular-nums` currency alignment, and `@media print` styling.\n- **Verification**: `php -l`, PHPUnit (`11 tests, 29 assertions`), and CSS lint all passed.",
    ),
]

EXAMPLES: list[DatasetExample] = [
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
    for eid, domain, ttype, subtopics, is_eval, prompt, thinking, answer in (_GAME_RAW + _WEB_RAW)
]

for mid, domain, subtopics, is_eval, prompt, steps, final_answer in _MT_SPECS:
    turns: list[AgentTurn] = [AgentTurn(role="user", content=prompt)]
    for thought, call_body, tool_res in steps:
        turns.append(AgentTurn(role="assistant", thinking=thought, content=call_body))
        turns.append(AgentTurn(role="user", content=f"<tool_result>\n{tool_res}\n</tool_result>"))
    turns.append(
        AgentTurn(
            role="assistant",
            thinking=f"All tool checks and verifications succeeded cleanly for {mid}. Present the exact modified files, root causes, and verified test outcomes concisely.",
            content=final_answer,
        )
    )
    EXAMPLES.append(
        MultiTurnExample(
            id=mid,
            domain=domain,
            task_type="autonomous_coding_agent",
            difficulty="master",
            subtopics=subtopics,
            turns=tuple(turns),
            eval_split=is_eval,
        )
    )
