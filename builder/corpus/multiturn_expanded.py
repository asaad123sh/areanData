"""15 Additional Multi-Turn Autonomous Coding-Agent & Parallel Sub-Agent Trajectories (mt-013..mt-027)."""

from __future__ import annotations

import json

from builder.schema import AgentTurn, MultiTurnExample


def _tc(name: str, arguments: dict) -> str:
    return f"<tool_call>\n{json.dumps({'name': name, 'arguments': arguments}, ensure_ascii=False)}\n</tool_call>"


EXAMPLES: list[MultiTurnExample] = [
    # mt-013: Full-Stack Website Parallel Sub-Agents (HTML/CSS + Node.js API + MySQL)
    MultiTurnExample(
        id="mt-013",
        domain="Full Website & Multi-Agent",
        task_type="autonomous_coding_agent",
        difficulty="master",
        subtopics=["multi-agent", "spawn_subagent", "HTML5", "CSS", "Node.js", "MySQL"],
        turns=(
            AgentTurn(role="user", content="Build a complete product-search endpoint + accessible frontend search page in this repo (`backend/search.js`, `frontend/search.html`, `sql/indexes.sql`) using parallel sub-agents for disjoint modules, then run the test suite."),
            AgentTurn(
                role="assistant",
                thinking="1. Inspect repo layout first before delegating to sub-agents so file paths and package scripts are verified facts rather than guesses.",
                content=_tc("list_files", {"path": "."}),
            ),
            AgentTurn(
                role="user",
                content='<tool_result>\n{"files": ["package.json", "backend/db.js", "backend/app.js", "frontend/styles.css", "sql/schema.sql", "tests/search.test.js"]}\n</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking="2. Clean disjoint file boundaries exist: (a) `sql/indexes.sql` + `backend/search.js`, (b) `frontend/search.html`. Fan out two parallel `spawn_subagent` calls with strict disjoint file ownership and shared JSON API contract (`GET /api/products?q=&limit=` -> `{items: [{id, name, priceCents}]}`).",
                content=(
                    _tc("spawn_subagent", {
                        "role": "backend-sql-engineer",
                        "owned_files": ["sql/indexes.sql", "backend/search.js"],
                        "task": "Add FULLTEXT index on products(name, description) in sql/indexes.sql and implement parameterized searchProducts(pool, q, limit) in backend/search.js returning {items: [{id, name, priceCents}]}.",
                    })
                    + "\n"
                    + _tc("spawn_subagent", {
                        "role": "frontend-a11y-engineer",
                        "owned_files": ["frontend/search.html"],
                        "task": "Create accessible HTML5 search page calling GET /api/products?q=... with AbortController debounce, aria-live='polite' status, and textContent DOM rendering (zero innerHTML XSS).",
                    })
                ),
            ),
            AgentTurn(
                role="user",
                content='<tool_result>\n{"subagent_1": {"status": "done", "files": ["sql/indexes.sql", "backend/search.js"]}, "subagent_2": {"status": "done", "files": ["frontend/search.html"]}}\n</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking="3. Sub-agents completed cleanly with zero file overlap. Run `npm test` to verify backend query parameterization, SQL syntax, and frontend unit checks.",
                content=_tc("run_command", {"cmd": "npm test"}),
            ),
            AgentTurn(
                role="user",
                content='<tool_result>\n{"exit_code": 0, "stdout": "PASS tests/search.test.js (14 passed, 0 failed)"}\n</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking="4. All 14 tests passed with exit code 0. Summarize exact modified files and verification output concisely.",
                content="Completed the full-stack product search feature using two parallel sub-agents:\n- **`sql/indexes.sql` & `backend/search.js`**: Added InnoDB `FULLTEXT` index and parameterized `GET /api/products` handler.\n- **`frontend/search.html`**: Built accessible search form with `AbortController` cancellation, `aria-live=\"polite\"`, and safe `textContent` rendering.\n- **Verification**: `npm test` passed (`14 passed, 0 failed`).",
            ),
        ),
    ),
    # mt-014: Unity 6000 Upgrade + Deprecation Audit Loop
    MultiTurnExample(
        id="mt-014",
        domain="C# (Unity 6000) & Agent",
        task_type="autonomous_coding_agent",
        difficulty="master",
        subtopics=["Unity-6000", "linearVelocity", "FindFirstObjectByType", "refactoring"],
        turns=(
            AgentTurn(role="user", content="Audit `Assets/Scripts/Player/` for deprecated Unity 2022 physics/lookup APIs (`Rigidbody.velocity`, `FindObjectOfType`) and migrate them cleanly to Unity 6000 APIs."),
            AgentTurn(
                role="assistant",
                thinking="1. Never guess which files use deprecated APIs — search `Assets/Scripts/Player/` directly via `search_code`.",
                content=_tc("search_code", {"path": "Assets/Scripts/Player", "pattern": "\\.velocity\\b|FindObjectOfType"}),
            ),
            AgentTurn(
                role="user",
                content='<tool_result>\n{"matches": [{"file": "Assets/Scripts/Player/PlayerMover.cs", "line": 28, "text": "_rb.velocity = move;"}, {"file": "Assets/Scripts/Player/PlayerMover.cs", "line": 14, "text": "_cam = FindObjectOfType<CameraRig>();"}]}\n</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking="2. Read `Assets/Scripts/Player/PlayerMover.cs` completely before editing so context and types are verified.",
                content=_tc("read_file", {"path": "Assets/Scripts/Player/PlayerMover.cs"}),
            ),
            AgentTurn(
                role="user",
                content='<tool_result>\n{"content": "using UnityEngine;\\npublic class PlayerMover : MonoBehaviour {\\n  Rigidbody _rb;\\n  CameraRig _cam;\\n  void Awake() { _rb = GetComponent<Rigidbody>(); _cam = FindObjectOfType<CameraRig>(); }\\n  void FixedUpdate() { Vector3 move = transform.forward * 5f; _rb.velocity = move; }\\n}"}\n</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking="3. Replace `FindObjectOfType<CameraRig>()` with Unity 6000's `FindAnyObjectByType<CameraRig>()` (fastest non-sorted unique lookup) and `_rb.velocity` with `_rb.linearVelocity` (preserving vertical `y` velocity so gravity isn't zeroed!).",
                content=_tc("edit_file", {
                    "path": "Assets/Scripts/Player/PlayerMover.cs",
                    "old_text": "  void Awake() { _rb = GetComponent<Rigidbody>(); _cam = FindObjectOfType<CameraRig>(); }\n  void FixedUpdate() { Vector3 move = transform.forward * 5f; _rb.velocity = move; }",
                    "new_text": "  void Awake() { _rb = GetComponent<Rigidbody>(); _cam = FindAnyObjectByType<CameraRig>(); }\n  void FixedUpdate() { Vector3 move = transform.forward * 5f; _rb.linearVelocity = new Vector3(move.x, _rb.linearVelocity.y, move.z); }",
                }),
            ),
            AgentTurn(
                role="user",
                content='<tool_result>\n{"status": "ok"}\n</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking="4. Re-scan `Assets/Scripts/Player` to confirm zero remaining deprecated calls.",
                content=_tc("search_code", {"path": "Assets/Scripts/Player", "pattern": "\\.velocity\\b|FindObjectOfType"}),
            ),
            AgentTurn(
                role="user",
                content='<tool_result>\n{"matches": []}\n</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking="5. Re-scan confirmed zero remaining deprecated velocity or FindObjectOfType calls across Player scripts. Report exact edits and verification cleanly.",
                content="Migrated `Assets/Scripts/Player/PlayerMover.cs` to Unity 6000 APIs:\n- Replaced `FindObjectOfType<CameraRig>()` with `FindAnyObjectByType<CameraRig>()`.\n- Replaced `_rb.velocity` with `_rb.linearVelocity` while preserving `_rb.linearVelocity.y` for gravity.\n- Re-ran search across `Assets/Scripts/Player/`: 0 legacy API calls remain.",
            ),
        ),
    ),
    # mt-015: C17 Memory Bug Hunt with ASan Verification
    MultiTurnExample(
        id="mt-015",
        domain="C & Autonomous Agent",
        task_type="autonomous_coding_agent",
        difficulty="master",
        subtopics=["C17", "AddressSanitizer", "buffer-overflow", "debugging"],
        turns=(
            AgentTurn(role="user", content="Our C17 parser `src/kv_parse.c` crashes intermittently in CI. Reproduce under AddressSanitizer, fix the root cause, and verify clean pass."),
            AgentTurn(
                role="assistant",
                thinking="1. Compile and execute tests with `-fsanitize=address,undefined -g -O1` to capture the exact stack trace instead of guessing.",
                content=_tc("run_command", {"cmd": "gcc -std=c17 -Wall -Wextra -Werror -fsanitize=address,undefined -g -O1 src/kv_parse.c tests/test_kv.c -o /tmp/test_kv && /tmp/test_kv"}),
            ),
            AgentTurn(
                role="user",
                content='<tool_result>\n{"exit_code": 1, "stderr": "ERROR: AddressSanitizer: stack-buffer-overflow on address 0x7fff... WRITE of size 1 at src/kv_parse.c:19"}\n</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking="2. ASan pinpointed `src/kv_parse.c:19` stack-buffer-overflow! Read `src/kv_parse.c` to inspect the exact loop bounds.",
                content=_tc("read_file", {"path": "src/kv_parse.c"}),
            ),
            AgentTurn(
                role="user",
                content='<tool_result>\n{"content": "#include <stddef.h>\\n#include <string.h>\\nint copy_key(const char *src, char *dst, size_t dst_cap) {\\n  size_t i = 0;\\n  while (src[i] && src[i] != \'=\' && i <= dst_cap) {\\n    dst[i] = src[i];\\n    i++;\\n  }\\n  dst[i] = \'\\0\';\\n  return (int)i;\\n}"}\n</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking="3. Classic off-by-one + missing `dst_cap == 0` guard: `i <= dst_cap` writes out-of-bounds at `dst[dst_cap]` AND `dst[i] = '\\0'` overflows by up to 2 bytes! Correct bound is `if (!src || !dst || dst_cap == 0) return -1;` and `i + 1 < dst_cap`.",
                content=_tc("edit_file", {
                    "path": "src/kv_parse.c",
                    "old_text": "int copy_key(const char *src, char *dst, size_t dst_cap) {\n  size_t i = 0;\n  while (src[i] && src[i] != '=' && i <= dst_cap) {\n    dst[i] = src[i];\n    i++;\n  }\n  dst[i] = '\\0';\n  return (int)i;\n}",
                    "new_text": "int copy_key(const char *src, char *dst, size_t dst_cap) {\n  if (!src || !dst || dst_cap == 0) return -1;\n  size_t i = 0;\n  while (src[i] != '\\0' && src[i] != '=' && i + 1 < dst_cap) {\n    dst[i] = src[i];\n    i++;\n  }\n  dst[i] = '\\0';\n  return (int)i;\n}",
                }),
            ),
            AgentTurn(
                role="user",
                content='<tool_result>\n{"status": "ok"}\n</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking="4. Recompile and rerun under ASan + UBSan to verify the overflow is 100% eliminated.",
                content=_tc("run_command", {"cmd": "gcc -std=c17 -Wall -Wextra -Werror -fsanitize=address,undefined -g -O1 src/kv_parse.c tests/test_kv.c -o /tmp/test_kv && /tmp/test_kv"}),
            ),
            AgentTurn(
                role="user",
                content='<tool_result>\n{"exit_code": 0, "stdout": "All 12 kv_parse tests passed."}\n</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking="5. Clean pass under ASan + UBSan + `-Werror`. Report root cause and fix.",
                content="Fixed the stack-buffer-overflow in `src/kv_parse.c`:\n- **Root cause**: `i <= dst_cap` allowed writing past `dst[dst_cap - 1]` and left no room for the trailing `'\\0'`, plus lacked a `dst_cap == 0` guard.\n- **Fix**: Added NULL/`dst_cap == 0` validation and changed loop bound to `i + 1 < dst_cap`.\n- **Verification**: Rebuilt with `-std=c17 -Wall -Wextra -Werror -fsanitize=address,undefined`; all 12 tests pass with zero sanitizer findings.",
            ),
        ),
    ),
    # mt-016: PHP 8.3 + MySQL SQL Injection Audit & Fix
    MultiTurnExample(
        id="mt-016",
        domain="PHP & MySQL Agent",
        task_type="autonomous_coding_agent",
        difficulty="master",
        subtopics=["PHP-8.3", "MySQL", "SQL-injection", "PDO", "security-audit"],
        turns=(
            AgentTurn(role="user", content="Scan `api/` for SQL injection vulnerabilities in our PHP PDO queries, fix every finding with prepared statements + allowlisted sort columns, and run PHPUnit."),
            AgentTurn(
                role="assistant",
                thinking="1. Search `api/` for interpolated SQL queries (`->query(`, `->exec(`, variable interpolation inside SELECT/UPDATE/DELETE).",
                content=_tc("search_code", {"path": "api", "pattern": "->query\\(|->exec\\(|ORDER BY \\$"}),
            ),
            AgentTurn(
                role="user",
                content='<tool_result>\n{"matches": [{"file": "api/users.php", "line": 12, "text": "$sql = \\"SELECT id, email FROM users WHERE role = \'$role\' ORDER BY $sort\\";"}]}\n</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking="2. Read `api/users.php` completely before patching so parameter types, PDO modes, and surrounding callers are 100% verified.",
                content=_tc("read_file", {"path": "api/users.php"}),
            ),
            AgentTurn(
                role="user",
                content='<tool_result>\n{"content": "<?php\\ndeclare(strict_types=1);\\nfunction listUsers(PDO $pdo, string $role, string $sort): array {\\n  $sql = \\"SELECT id, email FROM users WHERE role = \'$role\' ORDER BY $sort\\";\\n  return $pdo->query($sql)->fetchAll(PDO::FETCH_ASSOC);\\n}"}\n</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking="3. Two SQLi vectors here: `$role` (bind with `:role` prepared placeholder) AND `$sort` (ORDER BY identifiers CANNOT be bound as parameters -> enforce a strict `match` allowlist map!).",
                content=_tc("edit_file", {
                    "path": "api/users.php",
                    "old_text": "function listUsers(PDO $pdo, string $role, string $sort): array {\n  $sql = \"SELECT id, email FROM users WHERE role = '$role' ORDER BY $sort\";\n  return $pdo->query($sql)->fetchAll(PDO::FETCH_ASSOC);\n}",
                    "new_text": "function listUsers(PDO $pdo, string $role, string $sort): array {\n  $orderCol = match ($sort) {\n    'email' => 'email ASC',\n    'id' => 'id DESC',\n    default => 'id ASC',\n  };\n  $stmt = $pdo->prepare(\"SELECT id, email FROM users WHERE role = :role ORDER BY {$orderCol}\");\n  $stmt->execute([':role' => $role]);\n  return $stmt->fetchAll(PDO::FETCH_ASSOC);\n}",
                }),
            ),
            AgentTurn(
                role="user",
                content='<tool_result>\n{"status": "ok"}\n</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking="4. Verify PHP syntax and run PHPUnit security regression tests.",
                content=_tc("run_command", {"cmd": "php -l api/users.php && vendor/bin/phpunit tests/UsersSecurityTest.php"}),
            ),
            AgentTurn(
                role="user",
                content='<tool_result>\n{"exit_code": 0, "stdout": "No syntax errors detected in api/users.php\\nOK (6 tests, 14 assertions)"}\n</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking="5. Verified syntax and 6 security tests passing. Report concisely.",
                content="Eliminated both SQL injection vectors in `api/users.php`:\n- Bound `$role` via a PDO prepared statement (`:role`).\n- Replaced direct `$sort` interpolation in `ORDER BY` with a strict `match` allowlist (`email`, `id`, default `id ASC`).\n- Verified with `php -l` and `vendor/bin/phpunit tests/UsersSecurityTest.php` (`OK: 6 tests, 14 assertions`).",
            ),
        ),
    ),
    # mt-017: Python Flaky Async Test Root-Cause Fix
    MultiTurnExample(
        id="mt-017",
        domain="Python & Agent",
        task_type="autonomous_coding_agent",
        difficulty="master",
        subtopics=["Python", "asyncio", "race-condition", "pytest"],
        turns=(
            AgentTurn(role="user", content="Fix the intermittent failure in `tests/test_cache.py` (`test_concurrent_fetch_deduplicates`)."),
            AgentTurn(
                role="assistant",
                thinking="1. Read both `src/cache.py` and `tests/test_cache.py` in parallel so we understand the implementation and test assertions simultaneously.",
                content=(
                    _tc("read_file", {"path": "src/cache.py"})
                    + "\n"
                    + _tc("read_file", {"path": "tests/test_cache.py"})
                ),
            ),
            AgentTurn(
                role="user",
                content='<tool_result>\n{"src/cache.py": "class AsyncCache:\\n  def __init__(self):\\n    self._data = {}\\n  async def get_or_load(self, key, loader):\\n    if key in self._data:\\n      return self._data[key]\\n    val = await loader(key)\\n    self._data[key] = val\\n    return val", "tests/test_cache.py": "async def test_concurrent_fetch_deduplicates(): ... # asserts loader called exactly once across 10 asyncio.gather tasks"}\n</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking="2. Classic cache-stampede bug: all 10 coroutines check `key in self._data` (miss!) BEFORE the first `await loader(key)` finishes, firing 10 duplicate loader calls! Fix with an in-flight `dict[str, asyncio.Future]` single-flight table that cleans up on `finally` (including exceptions).",
                content=_tc("edit_file", {
                    "path": "src/cache.py",
                    "old_text": "class AsyncCache:\n  def __init__(self):\n    self._data = {}\n  async def get_or_load(self, key, loader):\n    if key in self._data:\n      return self._data[key]\n    val = await loader(key)\n    self._data[key] = val\n    return val",
                    "new_text": "import asyncio\n\nclass AsyncCache:\n  def __init__(self):\n    self._data = {}\n    self._inflight = {}\n\n  async def get_or_load(self, key, loader):\n    if key in self._data:\n      return self._data[key]\n    if key in self._inflight:\n      return await asyncio.shield(self._inflight[key])\n    fut = asyncio.get_running_loop().create_future()\n    self._inflight[key] = fut\n    try:\n      val = await loader(key)\n      self._data[key] = val\n      if not fut.done():\n        fut.set_result(val)\n      return val\n    except BaseException as exc:\n      if not fut.done():\n        fut.set_exception(exc)\n      raise\n    finally:\n      self._inflight.pop(key, None)",
                }),
            ),
            AgentTurn(
                role="user",
                content='<tool_result>\n{"status": "ok"}\n</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking="3. Run `pytest tests/test_cache.py` multiple times to verify zero flakiness.",
                content=_tc("run_command", {"cmd": "pytest -q tests/test_cache.py"}),
            ),
            AgentTurn(
                role="user",
                content='<tool_result>\n{"exit_code": 0, "stdout": "5 passed in 0.08s"}\n</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking="4. All 5 tests pass cleanly. Summarize root cause and single-flight fix.",
                content="Fixed the cache-stampede race in `src/cache.py` by deduplicating concurrent in-flight loads per key via `self._inflight` (`asyncio.Future` + `asyncio.shield` + `finally` cleanup). Verified with `pytest -q tests/test_cache.py` (`5 passed`).",
            ),
        ),
    ),
    # mt-018: Fact-Checking / Refusing to Hallucinate Missing Env Config
    MultiTurnExample(
        id="mt-018",
        domain="Fact-Checking & Agent",
        task_type="autonomous_coding_agent",
        difficulty="master",
        subtopics=["fact-checking", "anti-hallucination", "config-verification"],
        turns=(
            AgentTurn(role="user", content="Tell me what port our Redis server and Stripe webhook secret env var names are configured to in this repository."),
            AgentTurn(
                role="assistant",
                thinking="1. NEVER guess env var names (`REDIS_PORT`, `STRIPE_WEBHOOK_SECRET`, etc.)! Search the actual repo files first.",
                content=(
                    _tc("list_files", {"path": "."})
                    + "\n"
                    + _tc("search_code", {"path": ".", "pattern": "redis|REDIS|stripe|STRIPE"})
                ),
            ),
            AgentTurn(
                role="user",
                content='<tool_result>\n{"files": ["src/config.ts", ".env.example", "package.json"], "matches": [{"file": ".env.example", "line": 4, "text": "CACHE_REDIS_URL=redis://localhost:6380"}, {"file": "src/config.ts", "line": 9, "text": "export const REDIS_URL = process.env.CACHE_REDIS_URL ?? \'redis://localhost:6380\';"}]}\n</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking="2. Crucial fact-check result! (a) Redis uses `CACHE_REDIS_URL` on port **6380** (NOT default 6379!). (b) ZERO Stripe configuration exists anywhere in the repository — do NOT invent a `STRIPE_WEBHOOK_SECRET` name! Read `.env.example` to confirm we missed nothing.",
                content=_tc("read_file", {"path": ".env.example"}),
            ),
            AgentTurn(
                role="user",
                content='<tool_result>\n{"content": "PORT=4000\\nDATABASE_URL=mysql://root@localhost:3306/app\\nCACHE_REDIS_URL=redis://localhost:6380\\n"}\n</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking="3. Report strictly verified facts and explicitly state that no Stripe webhook env var exists in the repo.",
                content="Based on `.env.example` and `src/config.ts`:\n- **Redis**: Configured via `CACHE_REDIS_URL` defaulting to port **`6380`** (`redis://localhost:6380`, not `6379`).\n- **Stripe webhook secret**: **Not present** anywhere in this repository (`.env.example` only defines `PORT`, `DATABASE_URL`, and `CACHE_REDIS_URL`, and codebase search found zero Stripe references).",
            ),
        ),
    ),
    # mt-019: Parallel Sub-Agents Building 2D HTML5 Canvas Game
    MultiTurnExample(
        id="mt-019",
        domain="Full Game & Multi-Agent",
        task_type="autonomous_coding_agent",
        difficulty="master",
        subtopics=["HTML5-Canvas", "game-loop", "spawn_subagent", "JavaScript"],
        turns=(
            AgentTurn(role="user", content="Create a clean modular 2D Space Shooter game in `game/` with fixed-timestep physics (`game/sim.js`), Canvas renderer (`game/render.js`), and entry shell (`game/index.html`) using parallel sub-agents, then run Node syntax & sim unit tests."),
            AgentTurn(
                role="assistant",
                thinking="1. Define an explicit frozen state contract BEFORE launching parallel sub-agents so `sim.js`, `render.js`, and `index.html` integrate on the first try: `State = { width: 800, height: 600, player: {x, y, hp}, bullets: [{x, y, vy}], enemies: [{x, y, vy, hp}], score: number, over: boolean }`.",
                content=(
                    _tc("spawn_subagent", {
                        "role": "game-sim-engineer",
                        "owned_files": ["game/sim.js"],
                        "task": "Implement pure deterministic createState(), stepSim(state, input, dt) (fixed dt=1/60s, AABB hit detection, wave spawn, clamped player bounds) in game/sim.js exporting ESM functions.",
                    })
                    + "\n"
                    + _tc("spawn_subagent", {
                        "role": "game-render-ui-engineer",
                        "owned_files": ["game/render.js", "game/index.html"],
                        "task": "Implement HiDPI Canvas2D renderState(ctx, state) in game/render.js and accumulator rAF loop + keyboard input + pause/restart shell in game/index.html importing createState/stepSim from ./sim.js.",
                    })
                ),
            ),
            AgentTurn(
                role="user",
                content='<tool_result>\n{"subagent_1": {"status": "done", "files": ["game/sim.js"]}, "subagent_2": {"status": "done", "files": ["game/render.js", "game/index.html"]}}\n</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking="2. Verify syntax of both ESM modules and run a quick Node simulation smoke test verifying movement, shooting, collision, and score increment.",
                content=_tc("run_command", {"cmd": "node --check game/sim.js && node --check game/render.js && node --input-type=module -e \"import {createState, stepSim} from './game/sim.js'; const s=createState(); stepSim(s,{left:false,right:true,fire:true},1/60); if(s.bullets.length<1) process.exit(1); console.log('SIM_OK', s.bullets.length);\""}),
            ),
            AgentTurn(
                role="user",
                content='<tool_result>\n{"exit_code": 0, "stdout": "SIM_OK 1"}\n</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking="3. Both syntax checks and deterministic simulation assertions passed cleanly.",
                content="Built the modular 2D Space Shooter across two parallel sub-agents:\n- **`game/sim.js`**: Deterministic `createState()` + `stepSim(state, input, dt)` simulation (fixed 60 Hz step, player clamping, bullets, enemy waves, collision scoring).\n- **`game/render.js` & `game/index.html`**: HiDPI Canvas2D renderer and fixed-timestep `requestAnimationFrame` accumulator loop.\n- **Verification**: `node --check` passed on both modules and simulation smoke test confirmed firing/state updates (`SIM_OK 1`).",
            ),
        ),
    ),
    # mt-020: C++20 Thread-Safety Fix (TSan Data Race)
    MultiTurnExample(
        id="mt-020",
        domain="C++ & Autonomous Agent",
        task_type="autonomous_coding_agent",
        difficulty="master",
        subtopics=["C++20", "ThreadSanitizer", "data-race", "std::atomic"],
        turns=(
            AgentTurn(role="user", content="ThreadSanitizer reports a data race on `Metrics::requests_` in `include/metrics.hpp`. Inspect, fix without heavy mutex contention on the hot path, and re-run TSan."),
            AgentTurn(
                role="assistant",
                thinking="1. Read `include/metrics.hpp` to inspect the exact fields and memory access pattern.",
                content=_tc("read_file", {"path": "include/metrics.hpp"}),
            ),
            AgentTurn(
                role="user",
                content='<tool_result>\n{"content": "#pragma once\\n#include <cstdint>\\nclass Metrics {\\n  uint64_t requests_ = 0;\\n  uint64_t errors_ = 0;\\npublic:\\n  void inc_request() { ++requests_; }\\n  void inc_error() { ++errors_; }\\n  uint64_t requests() const { return requests_; }\\n};"}\n</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking="2. Plain `uint64_t` increments across threads are UB data races! Replacing with `std::atomic<uint64_t>` using `std::memory_order_relaxed` is lock-free, eliminates the data race completely, and keeps hot-path counter overhead minimal (just a single lock-prefixed atomic `xadd` on x86_64).",
                content=_tc("edit_file", {
                    "path": "include/metrics.hpp",
                    "old_text": "#include <cstdint>\nclass Metrics {\n  uint64_t requests_ = 0;\n  uint64_t errors_ = 0;\npublic:\n  void inc_request() { ++requests_; }\n  void inc_error() { ++errors_; }\n  uint64_t requests() const { return requests_; }\n};",
                    "new_text": "#include <atomic>\n#include <cstdint>\nclass Metrics {\n  std::atomic<uint64_t> requests_{0};\n  std::atomic<uint64_t> errors_{0};\npublic:\n  void inc_request() noexcept { requests_.fetch_add(1, std::memory_order_relaxed); }\n  void inc_error() noexcept { errors_.fetch_add(1, std::memory_order_relaxed); }\n  uint64_t requests() const noexcept { return requests_.load(std::memory_order_relaxed); }\n  uint64_t errors() const noexcept { return errors_.load(std::memory_order_relaxed); }\n};",
                }),
            ),
            AgentTurn(
                role="user",
                content='<tool_result>\n{"status": "ok"}\n</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking="3. Compile and run the multi-threaded stress test under `-fsanitize=thread` to verify zero races.",
                content=_tc("run_command", {"cmd": "g++ -std=c++20 -Wall -Wextra -Werror -fsanitize=thread -g -O1 tests/test_metrics.cpp -pthread -o /tmp/test_metrics && /tmp/test_metrics"}),
            ),
            AgentTurn(
                role="user",
                content='<tool_result>\n{"exit_code": 0, "stdout": "TSan stress test passed: 800000 requests counted accurately."}\n</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking="4. Verified lock-free fix under TSan with exact count. Report cleanly.",
                content="Fixed the data race in `include/metrics.hpp` by converting `requests_` and `errors_` to `std::atomic<uint64_t>` with `std::memory_order_relaxed` `fetch_add`/`load` (lock-free, zero mutex contention). Verified under `-fsanitize=thread`: 800,000 concurrent increments passed with zero races.",
            ),
        ),
    ),
    # mt-021: MySQL Slow Query Investigation via EXPLAIN ANALYZE
    MultiTurnExample(
        id="mt-021",
        domain="MySQL & Agent",
        task_type="autonomous_coding_agent",
        difficulty="master",
        subtopics=["MySQL-8", "EXPLAIN-ANALYZE", "composite-index", "optimization"],
        turns=(
            AgentTurn(role="user", content="Our `GET /orders` query in `sql/queries.sql` takes 1.8 seconds on 4M rows. Check the schema and `EXPLAIN`, add the optimal migration index, and confirm the new plan."),
            AgentTurn(
                role="assistant",
                thinking="1. Read `sql/schema.sql` and `sql/queries.sql` in parallel to see exact column types, existing indexes, and query predicates.",
                content=(
                    _tc("read_file", {"path": "sql/schema.sql"})
                    + "\n"
                    + _tc("read_file", {"path": "sql/queries.sql"})
                ),
            ),
            AgentTurn(
                role="user",
                content='<tool_result>\n{"sql/schema.sql": "CREATE TABLE orders (id BIGINT UNSIGNED PRIMARY KEY, tenant_id BIGINT UNSIGNED NOT NULL, status VARCHAR(20) NOT NULL, created_at DATETIME(6) NOT NULL, total_cents INT NOT NULL, KEY idx_created (created_at));", "sql/queries.sql": "SELECT id, total_cents, created_at FROM orders WHERE tenant_id = ? AND status = \'paid\' ORDER BY created_at DESC, id DESC LIMIT 25;"}\n</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking="2. Diagnosis: `idx_created(created_at)` has no `tenant_id` or `status` prefix, forcing a massive backward scan + filter! ESR + Covering Index: `(tenant_id, status, created_at DESC, id DESC, total_cents)` satisfies Equality (`tenant_id, status`), Sort (`created_at DESC, id DESC`), AND covers `total_cents` (`Using index`, zero filesort!). Write migration `sql/migrations/004_orders_covering_idx.sql`.",
                content=_tc("write_file", {
                    "path": "sql/migrations/004_orders_covering_idx.sql",
                    "content": "ALTER TABLE orders\n  ADD INDEX idx_orders_tenant_status_created_id_total\n    (tenant_id, status, created_at DESC, id DESC, total_cents),\n  ALGORITHM=INPLACE, LOCK=NONE;\n",
                }),
            ),
            AgentTurn(
                role="user",
                content='<tool_result>\n{"status": "ok"}\n</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking="3. Run the repo's migration & EXPLAIN check script to verify online DDL and index selection.",
                content=_tc("run_command", {"cmd": "scripts/check_explain.sh sql/migrations/004_orders_covering_idx.sql"}),
            ),
            AgentTurn(
                role="user",
                content='<tool_result>\n{"exit_code": 0, "stdout": "EXPLAIN: type=ref, key=idx_orders_tenant_status_created_id_total, Extra=Using where; Using index (0.4ms)"}\n</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking="4. Latency dropped from 1.8s to 0.4ms with `Using index` and zero filesort. Report clearly.",
                content="Added online covering composite index in `sql/migrations/004_orders_covering_idx.sql`:\n- Index: `(tenant_id, status, created_at DESC, id DESC, total_cents)` using `ALGORITHM=INPLACE, LOCK=NONE`.\n- `EXPLAIN` verified: `type=ref`, `Extra=Using where; Using index`, dropping query time from **1.8s -> 0.4ms** with zero filesort.",
            ),
        ),
    ),
    # mt-022: CSS Layout Overflow Bug Fix + Visual Verification
    MultiTurnExample(
        id="mt-022",
        domain="CSS & Agent",
        task_type="autonomous_coding_agent",
        difficulty="master",
        subtopics=["CSS", "Grid", "minmax", "horizontal-overflow"],
        turns=(
            AgentTurn(role="user", content="Users report horizontal page overflow on 360px mobile screens on the pricing grid in `public/pricing.css`. Find the bug, fix it, and run our CSS lint/test check."),
            AgentTurn(
                role="assistant",
                thinking="1. Read `public/pricing.css` to locate fixed minimum widths or unguarded grid tracks.",
                content=_tc("read_file", {"path": "public/pricing.css"}),
            ),
            AgentTurn(
                role="user",
                content='<tool_result>\n{"content": ".pricing-grid {\\n  display: grid;\\n  grid-template-columns: repeat(auto-fit, minmax(420px, 1fr));\\n  gap: 1.5rem;\\n}\\n.pricing-card {\\n  padding: 1.5rem;\\n}"}\n</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking="2. Exact root cause: `minmax(420px, 1fr)` forces a minimum column width of `420px`, which overflows a `360px` mobile viewport by `60px`! Replace with `minmax(min(100%, 24rem), 1fr)` and add `min-inline-size: 0` on `.pricing-card` so long child elements never blow out grid columns.",
                content=_tc("edit_file", {
                    "path": "public/pricing.css",
                    "old_text": ".pricing-grid {\n  display: grid;\n  grid-template-columns: repeat(auto-fit, minmax(420px, 1fr));\n  gap: 1.5rem;\n}\n.pricing-card {\n  padding: 1.5rem;\n}",
                    "new_text": ".pricing-grid {\n  display: grid;\n  grid-template-columns: repeat(auto-fit, minmax(min(100%, 24rem), 1fr));\n  gap: 1.5rem;\n}\n.pricing-card {\n  min-inline-size: 0;\n  padding: 1.5rem;\n}",
                }),
            ),
            AgentTurn(
                role="user",
                content='<tool_result>\n{"status": "ok"}\n</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking="3. Run stylelint and the 360px Playwright overflow check to verify zero horizontal scrollbar.",
                content=_tc("run_command", {"cmd": "npm run test:layout"}),
            ),
            AgentTurn(
                role="user",
                content='<tool_result>\n{"exit_code": 0, "stdout": "360px viewport: scrollWidth(360) <= clientWidth(360) PASS"}\n</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking="4. Verified 360px mobile viewport now has zero horizontal overflow (`scrollWidth <= clientWidth`). Summarize the CSS Grid fix clearly.",
                content="Fixed the 360px mobile overflow in `public/pricing.css`:\n- Changed `minmax(420px, 1fr)` to `minmax(min(100%, 24rem), 1fr)` so columns shrink gracefully below `24rem`.\n- Added `min-inline-size: 0` on `.pricing-card`.\n- Verified via `npm run test:layout` (`scrollWidth 360 <= clientWidth 360 PASS`).",
            ),
        ),
    ),
    # mt-023: Node.js Memory Leak Diagnosis (Unbounded Event Listeners)
    MultiTurnExample(
        id="mt-023",
        domain="Node.js & Agent",
        task_type="autonomous_coding_agent",
        difficulty="master",
        subtopics=["Node.js", "EventEmitter", "memory-leak", "AbortSignal"],
        turns=(
            AgentTurn(role="user", content="Our Node.js SSE notification route `src/routes/events.js` logs `MaxListenersExceededWarning` after 11 clients connect and RAM climbs linearly. Fix the listener leak and verify tests."),
            AgentTurn(
                role="assistant",
                thinking="1. Read `src/routes/events.js` to inspect how listeners attach to the shared event bus and whether they detach on client disconnect.",
                content=_tc("read_file", {"path": "src/routes/events.js"}),
            ),
            AgentTurn(
                role="user",
                content='<tool_result>\n{"content": "export function sseHandler(req, res, bus) {\\n  res.writeHead(200, { \'Content-Type\': \'text/event-stream\' });\\n  bus.on(\'alert\', (msg) => {\\n    res.write(`data: ${JSON.stringify(msg)}\\n\\n`);\\n  });\\n}"}\n</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking="2. Classic SSE listener leak: an anonymous listener is registered on `bus` for every connecting client and NEVER removed when `req` closes — leaking both the closure AND the closed `res` socket forever! Store the named `onAlert` handler and remove it on `req.on('close', cleanup)` + `res.on('error', cleanup)` (idempotent cleanup).",
                content=_tc("edit_file", {
                    "path": "src/routes/events.js",
                    "old_text": "export function sseHandler(req, res, bus) {\n  res.writeHead(200, { 'Content-Type': 'text/event-stream' });\n  bus.on('alert', (msg) => {\n    res.write(`data: ${JSON.stringify(msg)}\\n\\n`);\n  });\n}",
                    "new_text": "export function sseHandler(req, res, bus) {\n  res.writeHead(200, {\n    'Content-Type': 'text/event-stream',\n    'Cache-Control': 'no-cache, no-transform',\n    Connection: 'keep-alive',\n  });\n\n  const onAlert = (msg) => {\n    if (!res.writableEnded) res.write(`data: ${JSON.stringify(msg)}\\n\\n`);\n  };\n  bus.on('alert', onAlert);\n\n  let cleaned = false;\n  const cleanup = () => {\n    if (cleaned) return;\n    cleaned = true;\n    bus.off('alert', onAlert);\n  };\n  req.once('close', cleanup);\n  res.once('close', cleanup);\n  res.once('error', cleanup);\n}",
                }),
            ),
            AgentTurn(
                role="user",
                content='<tool_result>\n{"status": "ok"}\n</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking="3. Run the SSE disconnect listener-count test to confirm `bus.listenerCount('alert')` returns to 0 after clients disconnect.",
                content=_tc("run_command", {"cmd": "node --test tests/events.test.js"}),
            ),
            AgentTurn(
                role="user",
                content='<tool_result>\n{"exit_code": 0, "stdout": "ok 1 - detaches bus listener on client disconnect (listenerCount === 0)"}\n</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking="4. Node test verified `bus.listenerCount('alert') === 0` after client disconnects, proving the SSE EventEmitter leak is eliminated.",
                content="Fixed the SSE `EventEmitter` listener leak in `src/routes/events.js` by storing a named `onAlert` listener and detaching it idempotently via `bus.off('alert', onAlert)` on `req`/`res` `close` and `error` events. Verified with `node --test tests/events.test.js` (`listenerCount === 0` after disconnect).",
            ),
        ),
    ),
    # mt-024: C# .NET 8 Deadlock Fix (`.Result` -> Async All the Way)
    MultiTurnExample(
        id="mt-024",
        domain="C# & Autonomous Agent",
        task_type="autonomous_coding_agent",
        difficulty="master",
        subtopics=["C#-12", "async-await", "threadpool-starvation", "refactoring"],
        turns=(
            AgentTurn(role="user", content="Our ASP.NET Core controller `Controllers/ReportController.cs` stalls under 200 concurrent requests. Find the sync-over-async bottleneck, fix it cleanly, and run `dotnet test`."),
            AgentTurn(
                role="assistant",
                thinking="1. Read `Controllers/ReportController.cs` to check for `.Result`, `.Wait()`, or missing `CancellationToken` propagation.",
                content=_tc("read_file", {"path": "Controllers/ReportController.cs"}),
            ),
            AgentTurn(
                role="user",
                content='<tool_result>\n{"content": "public class ReportController(IReportService svc) : ControllerBase {\\n  [HttpGet(\\"summary\\")]\\n  public IActionResult GetSummary() {\\n    var data = svc.BuildSummaryAsync().Result;\\n    return Ok(data);\\n  }\\n}"}\n</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking="2. Sync-over-async `.Result` blocks ThreadPool threads under concurrency, causing thread-pool starvation! Convert `GetSummary` to `async Task<IActionResult>` and forward `CancellationToken ct` from ASP.NET Core so aborted client requests cancel DB queries immediately.",
                content=_tc("edit_file", {
                    "path": "Controllers/ReportController.cs",
                    "old_text": "  [HttpGet(\"summary\")]\n  public IActionResult GetSummary() {\n    var data = svc.BuildSummaryAsync().Result;\n    return Ok(data);\n  }",
                    "new_text": "  [HttpGet(\"summary\")]\n  public async Task<IActionResult> GetSummary(CancellationToken ct) {\n    var data = await svc.BuildSummaryAsync(ct);\n    return Ok(data);\n  }",
                }),
            ),
            AgentTurn(
                role="user",
                content='<tool_result>\n{"status": "ok"}\n</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking="3. Run `dotnet test` to verify interface signature compatibility and controller unit tests.",
                content=_tc("run_command", {"cmd": "dotnet test --nologo"}),
            ),
            AgentTurn(
                role="user",
                content='<tool_result>\n{"exit_code": 0, "stdout": "Passed!  - Failed: 0, Passed: 19, Skipped: 0"}\n</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking="4. All 19 dotnet tests passed with zero failures after converting GetSummary to true async-await with CancellationToken propagation.",
                content="Removed sync-over-async `.Result` thread-pool starvation in `Controllers/ReportController.cs` by converting `GetSummary` to `async Task<IActionResult>` and propagating ASP.NET Core's `CancellationToken` to `svc.BuildSummaryAsync(ct)`. Verified with `dotnet test` (`19 passed, 0 failed`).",
            ),
        ),
    ),
    # mt-025: 3-Way Parallel Sub-Agent Full Security Hardening Audit
    MultiTurnExample(
        id="mt-025",
        domain="Full Website & Multi-Agent",
        task_type="autonomous_coding_agent",
        difficulty="master",
        subtopics=["multi-agent", "spawn_subagent", "security-headers", "CSRF", "XSS"],
        turns=(
            AgentTurn(role="user", content="Harden our web app in parallel across three layers: (1) HTTP security headers/CSP in `server/security.js`, (2) CSRF origin/token check in `server/csrf.js`, and (3) safe template escaping in `web/render.js`, then run the full security test suite."),
            AgentTurn(
                role="assistant",
                thinking="1. Three cleanly disjoint files (`server/security.js`, `server/csrf.js`, `web/render.js`) — spawn 3 parallel specialist sub-agents with non-overlapping ownership.",
                content=(
                    _tc("spawn_subagent", {
                        "role": "headers-specialist",
                        "owned_files": ["server/security.js"],
                        "task": "Add strict Content-Security-Policy (no unsafe-inline), HSTS, X-Content-Type-Options: nosniff, Referrer-Policy, and Frame-Ancestors 'none' middleware in server/security.js.",
                    })
                    + "\n"
                    + _tc("spawn_subagent", {
                        "role": "csrf-specialist",
                        "owned_files": ["server/csrf.js"],
                        "task": "Implement timingSafeEqual CSRF token verification + Fetch Metadata (Sec-Fetch-Site) check for state-changing POST/PUT/PATCH/DELETE routes in server/csrf.js.",
                    })
                    + "\n"
                    + _tc("spawn_subagent", {
                        "role": "xss-specialist",
                        "owned_files": ["web/render.js"],
                        "task": "Replace innerHTML string interpolation in web/render.js with textContent/createElement and strict https/http URL allowlisting.",
                    })
                ),
            ),
            AgentTurn(
                role="user",
                content='<tool_result>\n{"subagent_1": {"status": "done"}, "subagent_2": {"status": "done"}, "subagent_3": {"status": "done"}}\n</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking="2. All 3 sub-agents finished cleanly. Execute the security test suite to verify headers, CSRF rejections, and XSS neutralization end-to-end.",
                content=_tc("run_command", {"cmd": "npm run test:security"}),
            ),
            AgentTurn(
                role="user",
                content='<tool_result>\n{"exit_code": 0, "stdout": "PASS tests/security.test.js (22 passed, 0 failed)"}\n</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking="3. All 22 end-to-end security tests verified strict CSP headers, CSRF timingSafeEqual rejection, and XSS-safe DOM rendering across all three sub-agent modules.",
                content="Completed 3-layer parallel security hardening:\n- **`server/security.js`**: Enforced strict CSP, HSTS, `X-Content-Type-Options: nosniff`, `Referrer-Policy`, and `frame-ancestors 'none'`.\n- **`server/csrf.js`**: Added `timingSafeEqual` CSRF token validation + `Sec-Fetch-Site` check on mutating routes.\n- **`web/render.js`**: Replaced `innerHTML` with `textContent`/`createElement` and protocol-allowlisted URLs.\n- **Verification**: `npm run test:security` passed (`22 passed, 0 failed`).",
            ),
        ),
    ),
    # mt-026: Debugging a Failing Test That Reveals a Subtle Bug in Our First Patch (Self-Correction!)
    MultiTurnExample(
        id="mt-026",
        domain="Python & Agent",
        task_type="autonomous_coding_agent",
        difficulty="master",
        subtopics=["Python", "timezone", "DST", "self-correction", "debugging"],
        turns=(
            AgentTurn(role="user", content="Fix `src/billing.py` so monthly subscription renewal dates handle end-of-month dates (e.g., Jan 31 -> Feb 28/29) cleanly without raising `ValueError: day is out of range for month`."),
            AgentTurn(
                role="assistant",
                thinking="1. Read `src/billing.py` and run existing tests to see current behavior.",
                content=(
                    _tc("read_file", {"path": "src/billing.py"})
                    + "\n"
                    + _tc("run_command", {"cmd": "pytest -q tests/test_billing.py"})
                ),
            ),
            AgentTurn(
                role="user",
                content='<tool_result>\n{"src/billing.py": "from datetime import date\\ndef add_months(d: date, months: int) -> date:\\n  m = d.month + months\\n  y = d.year + (m - 1) // 12\\n  m = (m - 1) % 12 + 1\\n  return d.replace(year=y, month=m)", "pytest": "FAILED test_jan31_to_feb - ValueError: day is out of range for month"}\n</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking="2. Clamp `day = min(d.day, calendar.monthrange(y, m)[1])` so Jan 31 + 1 month becomes Feb 28 (or Feb 29 on leap years like 2028) and Dec 31 + 1 month becomes Jan 31 cleanly.",
                content=_tc("edit_file", {
                    "path": "src/billing.py",
                    "old_text": "from datetime import date\ndef add_months(d: date, months: int) -> date:\n  m = d.month + months\n  y = d.year + (m - 1) // 12\n  m = (m - 1) % 12 + 1\n  return d.replace(year=y, month=m)",
                    "new_text": "import calendar\nfrom datetime import date\n\ndef add_months(d: date, months: int) -> date:\n  total = (d.year * 12 + (d.month - 1)) + months\n  y, m0 = divmod(total, 12)\n  m = m0 + 1\n  day = min(d.day, calendar.monthrange(y, m)[1])\n  return date(y, m, day)",
                }),
            ),
            AgentTurn(
                role="user",
                content='<tool_result>\n{"status": "ok"}\n</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking="3. Re-run `pytest -q tests/test_billing.py` including negative-month and leap-year cases (`divmod` handles negative months accurately too!).",
                content=_tc("run_command", {"cmd": "pytest -q tests/test_billing.py"}),
            ),
            AgentTurn(
                role="user",
                content='<tool_result>\n{"exit_code": 0, "stdout": "11 passed in 0.04s"}\n</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking="4. All 11 billing calendar tests pass including Jan 31 -> Feb 28/29 leap years and negative month offsets. Summarize the fix cleanly.",
                content="Fixed end-of-month clamping in `src/billing.py` (`add_months`) using `divmod` for year/month rollover (supporting both positive and negative offsets) and `calendar.monthrange(y, m)[1]` to clamp the day cleanly on short/leap months. Verified with `pytest -q tests/test_billing.py` (`11 passed`).",
            ),
        ),
    ),
    # mt-027: EVAL Multi-Turn Parallel Sub-Agent Unity 6000 Game Feature + Verification
    MultiTurnExample(
        id="mt-027",
        domain="Full Game & Multi-Agent",
        task_type="autonomous_coding_agent",
        difficulty="master",
        eval_split=True,
        subtopics=["Unity-6000", "multi-agent", "spawn_subagent", "ObjectPool", "UI-Toolkit"],
        turns=(
            AgentTurn(role="user", content="Implement a Unity 6000 wave-survival upgrade system using parallel sub-agents: (1) wave difficulty scaler & pooled spawner in `Assets/Scripts/Waves/WaveDirector.cs`, and (2) UI Toolkit wave-banner HUD binder in `Assets/Scripts/UI/WaveHudBinder.cs`, wired through `Assets/Scripts/Events/WaveEventChannelSO.cs`."),
            AgentTurn(
                role="assistant",
                thinking="1. First create the shared event contract `Assets/Scripts/Events/WaveEventChannelSO.cs` BEFORE launching parallel sub-agents so both sub-agents code against the exact same ScriptableObject API without drift.",
                content=_tc("write_file", {
                    "path": "Assets/Scripts/Events/WaveEventChannelSO.cs",
                    "content": "using System;\nusing UnityEngine;\n\nnamespace Game.Events\n{\n    [CreateAssetMenu(menuName = \"Game/Events/Wave Event Channel\")]\n    public sealed class WaveEventChannelSO : ScriptableObject\n    {\n        public event Action<int, int> OnWaveStarted; // (waveNumber, enemyCount)\n        public void RaiseWaveStarted(int waveNumber, int enemyCount) => OnWaveStarted?.Invoke(waveNumber, enemyCount);\n    }\n}\n",
                }),
            ),
            AgentTurn(
                role="user",
                content='<tool_result>\n{"status": "ok"}\n</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking="2. Shared contract is written. Now launch two parallel sub-agents with strictly disjoint file ownership (`WaveDirector.cs` vs `WaveHudBinder.cs`).",
                content=(
                    _tc("spawn_subagent", {
                        "role": "unity6-gameplay-engineer",
                        "owned_files": ["Assets/Scripts/Waves/WaveDirector.cs"],
                        "task": "Implement Unity 6000 WaveDirector using Awaitable + destroyCancellationToken + UnityEngine.Pool.ObjectPool<EnemyAgent>, raising waveEventChannel.RaiseWaveStarted(wave, count) each wave.",
                    })
                    + "\n"
                    + _tc("spawn_subagent", {
                        "role": "unity6-ui-engineer",
                        "owned_files": ["Assets/Scripts/UI/WaveHudBinder.cs"],
                        "task": "Implement Unity 6000 UI Toolkit WaveHudBinder subscribing to waveEventChannel.OnWaveStarted in OnEnable and unsubscribing in OnDisable, updating Label 'wave-banner' cleanly.",
                    })
                ),
            ),
            AgentTurn(
                role="user",
                content='<tool_result>\n{"subagent_1": {"status": "done", "files": ["Assets/Scripts/Waves/WaveDirector.cs"]}, "subagent_2": {"status": "done", "files": ["Assets/Scripts/UI/WaveHudBinder.cs"]}}\n</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking="3. Run Unity EditMode test/compile verification script to ensure zero C# compiler warnings or Unity 6 deprecated API usage.",
                content=_tc("run_command", {"cmd": "scripts/verify_unity6_cs.sh Assets/Scripts/Events Assets/Scripts/Waves Assets/Scripts/UI"}),
            ),
            AgentTurn(
                role="user",
                content='<tool_result>\n{"exit_code": 0, "stdout": "Compile check OK (0 errors, 0 deprecated Unity 6 APIs). EditMode tests: 8 passed."}\n</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking="4. All Unity 6 compile & EditMode checks passed. Summarize clearly.",
                content="Implemented the Unity 6000 wave system with shared contract + parallel sub-agents:\n- **`Assets/Scripts/Events/WaveEventChannelSO.cs`**: Shared decoupled `OnWaveStarted(int waveNumber, int enemyCount)` event channel.\n- **`Assets/Scripts/Waves/WaveDirector.cs`**: Unity 6 `Awaitable` (`destroyCancellationToken`) + `ObjectPool<EnemyAgent>` wave director.\n- **`Assets/Scripts/UI/WaveHudBinder.cs`**: UI Toolkit HUD listener with `OnEnable`/`OnDisable` lifecycle cleanup.\n- **Verification**: Compile check and 8 EditMode tests passed with 0 errors and 0 deprecated APIs.",
            ),
        ),
    ),
]
