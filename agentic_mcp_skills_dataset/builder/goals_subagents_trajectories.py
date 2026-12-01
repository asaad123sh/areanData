"""12 Multi-Turn Goal/Task-Board Planning & Autonomous Parallel Sub-Agent Orchestration Trajectories."""

from __future__ import annotations

from agentic_mcp_skills_dataset.builder.schema import AgenticTrajectory, Turn, tc, tr


def _build(
    tid: str,
    domain: str,
    subtopics: list[str],
    eval_split: bool,
    user_prompt: str,
    steps: list[tuple[str, str, object]],
    final_thinking: str,
    final_answer: str,
) -> AgenticTrajectory:
    turns: list[Turn] = [Turn(role="user", content=user_prompt)]
    for thought, call_str, res in steps:
        turns.append(Turn(role="assistant", thinking=thought, content=call_str))
        turns.append(Turn(role="user", content=tr(res)))
    turns.append(Turn(role="assistant", thinking=final_thinking, content=final_answer))
    return AgenticTrajectory(
        id=tid,
        category="goals_subagents",
        domain=domain,
        subtopics=subtopics,
        turns=tuple(turns),
        eval_split=eval_split,
    )


EXAMPLES: list[AgenticTrajectory] = [
    # goal-001: Full Unity 6000 Game Feature -> Goal Plan -> 3 Parallel Sub-Agents -> Failed Sub-Agent Retry -> Integration!
    _build(
        "goal-001", "Goals & Sub-Agents (Unity 6000 Game + Failure Recovery)",
        ["goals", "spawn_subagent", "subagent-retry", "Unity-6000"], False,
        "Goal: Build the complete Boss Fight Phase System in our Unity 6000 project (`Assets/Scripts/Boss/`) covering (1) shared event channel, (2) boss phase state machine, (3) UI Toolkit boss HP bar binder, and (4) EditMode tests. Auto-manage the plan and spawn sub-agents where helpful.",
        [
            (
                "1. Large multi-file goal with clear parallel boundaries! First create a tracked Goal Plan via `create_goal_plan`, and write the shared `BossEventChannelSO.cs` contract so all parallel sub-agents compile against identical signatures.",
                tc("create_goal_plan", {
                    "goal": "Implement Unity 6000 Boss Fight Phase System with UI Toolkit HUD & EditMode tests",
                    "tasks": [
                        {"id": "T1", "title": "Create shared BossEventChannelSO contract", "depends_on": []},
                        {"id": "T2", "title": "Implement BossPhaseController (Unity 6 Awaitable)", "depends_on": ["T1"]},
                        {"id": "T3", "title": "Implement UI Toolkit BossHealthBarBinder", "depends_on": ["T1"]},
                        {"id": "T4", "title": "Write EditMode phase-transition tests", "depends_on": ["T1"]},
                        {"id": "T5", "title": "Run full Unity 6 compile & EditMode verification", "depends_on": ["T2", "T3", "T4"]},
                    ],
                })
                + "\n"
                + tc("write_file", {
                    "path": "Assets/Scripts/Boss/BossEventChannelSO.cs",
                    "content": "using System;\nusing UnityEngine;\n\nnamespace Game.Boss\n{\n    [CreateAssetMenu(menuName = \"Game/Boss/Event Channel\")]\n    public sealed class BossEventChannelSO : ScriptableObject\n    {\n        public event Action<int, int, int> OnBossUpdated; // (hp, maxHp, phaseIndex)\n        public void Raise(int hp, int maxHp, int phase) => OnBossUpdated?.Invoke(hp, maxHp, phase);\n    }\n}\n",
                }),
                {"plan": {"status": "created"}, "file": {"status": "ok"}},
            ),
            (
                "2. Mark T1 completed and fan out T2, T3, T4 to 3 parallel specialist sub-agents with strictly disjoint `owned_files`!",
                tc("update_task_status", {"task_id": "T1", "status": "completed"})
                + "\n"
                + tc("spawn_subagent", {
                    "role": "unity6-boss-gameplay",
                    "owned_files": ["Assets/Scripts/Boss/BossPhaseController.cs"],
                    "task": "Implement BossPhaseController (3 phases at 100%/60%/25% HP) using Unity 6 Awaitable + destroyCancellationToken, calling bossChannel.Raise(hp, maxHp, phase).",
                })
                + "\n"
                + tc("spawn_subagent", {
                    "role": "unity6-uitoolkit-hud",
                    "owned_files": ["Assets/Scripts/Boss/BossHealthBarBinder.cs"],
                    "task": "Implement UI Toolkit BossHealthBarBinder subscribing to bossChannel.OnBossUpdated in OnEnable/OnDisable and updating ProgressBar 'boss-hp'.",
                })
                + "\n"
                + tc("spawn_subagent", {
                    "role": "unity6-test-engineer",
                    "owned_files": ["Assets/Tests/EditMode/BossPhaseTests.cs"],
                    "task": "Write NUnit EditMode tests verifying HP clamping, 60%->Phase2 and 25%->Phase3 transitions, and event emission.",
                }),
                {
                    "update": {"status": "ok"},
                    "subagent_1": {"status": "done", "files": ["Assets/Scripts/Boss/BossPhaseController.cs"]},
                    "subagent_2": {"status": "failed", "error": "Used deprecated UI.Slider instead of UnityEngine.UIElements.ProgressBar"},
                    "subagent_3": {"status": "done", "files": ["Assets/Tests/EditMode/BossPhaseTests.cs"]},
                },
            ),
            (
                "3. Sub-agent 2 (`BossHealthBarBinder.cs`) FAILED! Mark T2 and T4 completed, mark T3 `in_progress`, and re-spawn ONLY the UI Toolkit sub-agent with explicit Unity 6 `UnityEngine.UIElements.ProgressBar` requirement (do not re-run T2 or T4!).",
                tc("update_task_status", {"task_id": "T2", "status": "completed"})
                + "\n"
                + tc("update_task_status", {"task_id": "T4", "status": "completed"})
                + "\n"
                + tc("spawn_subagent", {
                    "role": "unity6-uitoolkit-hud-retry",
                    "owned_files": ["Assets/Scripts/Boss/BossHealthBarBinder.cs"],
                    "task": "Rewrite BossHealthBarBinder strictly using UnityEngine.UIElements (UIDocument, ProgressBar 'boss-hp', Label 'boss-phase') with OnEnable/OnDisable unsubscription. Do NOT import UnityEngine.UI.",
                }),
                {"t2": "ok", "t4": "ok", "retry_subagent": {"status": "done", "files": ["Assets/Scripts/Boss/BossHealthBarBinder.cs"]}},
            ),
            (
                "4. Retry succeeded! Mark T3 completed and run full Unity 6 compile + EditMode verification (T5).",
                tc("update_task_status", {"task_id": "T3", "status": "completed"})
                + "\n"
                + tc("run_command", {"cmd": "scripts/verify_unity6_cs.sh Assets/Scripts/Boss Assets/Tests/EditMode/BossPhaseTests.cs"}),
                {"t3": "ok", "cmd": {"exit_code": 0, "stdout": "Compile OK (0 warnings, 0 deprecated APIs). EditMode tests: 9 passed, 0 failed."}},
            ),
            (
                "5. Verification passed 100%! Mark final task T5 completed.",
                tc("update_task_status", {"task_id": "T5", "status": "completed"}),
                {"status": "ok"},
            ),
        ],
        "6. All 5 goal tasks completed and verified after recovering cleanly from sub-agent 2's failure.",
        "Completed the Unity 6000 Boss Fight Phase System (all 5 goal tasks verified):\n- **`BossEventChannelSO.cs`**: Shared `OnBossUpdated(hp, maxHp, phase)` ScriptableObject contract.\n- **`BossPhaseController.cs` & `BossPhaseTests.cs`**: Completed in parallel on the first pass.\n- **`BossHealthBarBinder.cs`**: Caught the initial sub-agent's legacy `UnityEngine.UI` mistake and re-spawned a focused UI Toolkit sub-agent (`ProgressBar` + `UIDocument`).\n- **Verification**: `scripts/verify_unity6_cs.sh` passed (`0` errors, `9/9` EditMode tests).",
    ),
    # goal-002: Smart Decision — Do NOT Over-Spawn Sub-Agents for a Small 1-File Task!
    _build(
        "goal-002", "Goals & Sub-Agents (No Over-Spawning Discipline)",
        ["subagent-judgment", "concise-execution", "JavaScript"], False,
        "Fix the off-by-one bug in `src/clamp.js` so `clamp(15, 0, 10)` returns `10` instead of `11`, and run `node --test`.",
        [
            (
                "1. Judgment check: this is a tiny single-file 1-line fix! Spawning sub-agents or creating a heavy multi-task board here would waste latency and tokens. Read `src/clamp.js` directly.",
                tc("read_file", {"path": "src/clamp.js"}),
                {"content": "export function clamp(x, min, max) {\n  if (x < min) return min;\n  if (x > max) return max + 1;\n  return x;\n}\n"},
            ),
            (
                "2. Fix `max + 1` -> `max` directly and run `node --test`.",
                tc("edit_file", {
                    "path": "src/clamp.js",
                    "old_text": "  if (x > max) return max + 1;",
                    "new_text": "  if (x > max) return max;",
                }),
                {"status": "ok"},
            ),
            (
                "3. Run the focused unit test suite to verify clamp returns exact bounds cleanly.",
                tc("run_command", {"cmd": "node --test tests/clamp.test.js"}),
                {"exit_code": 0, "stdout": "ok 1 - clamps bounds accurately"},
            ),
        ],
        "4. Handled directly without unnecessary sub-agent overhead and verified with `node --test`.",
        "Fixed the off-by-one upper bound in `src/clamp.js` (`return max + 1` -> `return max`) and verified with `node --test tests/clamp.test.js` (passed).",
    ),
    # goal-003: Full-Stack Website Goal + 4 Parallel Sub-Agents (HTML + CSS + Node.js + MySQL)
    _build(
        "goal-003", "Goals & Sub-Agents (Full-Stack Website 4-Way Parallel)",
        ["goals", "spawn_subagent", "HTML5", "CSS", "Node.js", "MySQL"], False,
        "Goal: Ship a complete SaaS Waitlist signup page & backend API in this repo: MySQL schema (`sql/waitlist.sql`), Node.js rate-limited `POST /api/waitlist` handler (`src/waitlist.js`), semantic HTML5 form (`public/index.html`), and responsive accessible CSS (`public/waitlist.css`). Plan and parallelize cleanly.",
        [
            (
                "1. Create a 5-task Goal Plan with frozen contract (`POST /api/waitlist` `{email}` -> `201 {status:'joined'}` / `200 {status:'already_joined'}` / `422 {error}` / `429 {error}`) so all 4 layers can execute concurrently!",
                tc("create_goal_plan", {
                    "goal": "Ship production full-stack SaaS waitlist feature",
                    "tasks": [
                        {"id": "W1", "title": "MySQL 8 waitlist table schema", "depends_on": []},
                        {"id": "W2", "title": "Node.js validated & rate-limited POST /api/waitlist", "depends_on": []},
                        {"id": "W3", "title": "Accessible HTML5 waitlist page", "depends_on": []},
                        {"id": "W4", "title": "Responsive CSS3 styles with focus-visible & dark mode", "depends_on": []},
                        {"id": "W5", "title": "Integration syntax & end-to-end test pass", "depends_on": ["W1", "W2", "W3", "W4"]},
                    ],
                }),
                {"status": "created"},
            ),
            (
                "2. Launch 4 parallel specialist sub-agents with zero file overlap and exact shared API contract.",
                tc("spawn_subagent", {"role": "mysql-schema-dev", "owned_files": ["sql/waitlist.sql"], "task": "Create InnoDB utf8mb4 waitlist(id, email UNIQUE, created_at) schema in sql/waitlist.sql."})
                + "\n"
                + tc("spawn_subagent", {"role": "node-api-dev", "owned_files": ["src/waitlist.js"], "task": "Implement parameterized INSERT IGNORE POST /api/waitlist handler with email validation and token-bucket rate limit returning 201/200/422/429."})
                + "\n"
                + tc("spawn_subagent", {"role": "html-a11y-dev", "owned_files": ["public/index.html"], "task": "Build accessible HTML5 waitlist form with label, aria-live='polite' status region, and safe fetch submit script."})
                + "\n"
                + tc("spawn_subagent", {"role": "css-design-dev", "owned_files": ["public/waitlist.css"], "task": "Write responsive mobile-first CSS with logical properties, :focus-visible rings, and prefers-color-scheme dark tokens."}),
                {"sub_1": "done", "sub_2": "done", "sub_3": "done", "sub_4": "done"},
            ),
            (
                "3. Mark W1–W4 completed and run the full integration check (W5).",
                tc("update_task_status", {"task_id": "W1", "status": "completed"})
                + "\n"
                + tc("update_task_status", {"task_id": "W2", "status": "completed"})
                + "\n"
                + tc("update_task_status", {"task_id": "W3", "status": "completed"})
                + "\n"
                + tc("update_task_status", {"task_id": "W4", "status": "completed"})
                + "\n"
                + tc("run_command", {"cmd": "node --check src/waitlist.js && npm test"}),
                {"cmd": {"exit_code": 0, "stdout": "PASS tests/waitlist.e2e.test.js (10 passed, 0 failed)"}},
            ),
            (
                "4. All 10 end-to-end tests passed! Close W5.",
                tc("update_task_status", {"task_id": "W5", "status": "completed"}),
                {"status": "ok"},
            ),
        ],
        "5. Full 4-layer SaaS waitlist shipped across 4 parallel sub-agents and verified with 10/10 end-to-end tests.",
        "Shipped the complete full-stack waitlist across 4 parallel sub-agents (W1–W5 all completed):\n- **`sql/waitlist.sql`**: InnoDB `utf8mb4` schema with unique email constraint.\n- **`src/waitlist.js`**: Parameterized `INSERT IGNORE` + validation + rate limiter (`201`/`200`/`422`/`429`).\n- **`public/index.html` & `public/waitlist.css`**: Accessible form with `aria-live=\"polite\"`, `:focus-visible`, and dark mode.\n- **Verification**: `node --check src/waitlist.js && npm test` passed (`10/10`).",
    ),
    # goal-004: Flagship Combined Workflow — Skills + MCP + Goal Plan + Auto-Subagents!
    _build(
        "goal-004", "Goals & Sub-Agents (Skills + MCP + Parallel Sub-Agents)",
        ["goals", "skills", "MCP", "spawn_subagent", "PHP-8.3", "MySQL-8"], False,
        "Goal: Investigate why `/api/invoices` times out in staging (check our MySQL MCP server and workspace skills first), then plan and execute the SQL index + PHP 8.3 cursor-pagination upgrade in parallel.",
        [
            (
                "1. Before planning edits, gather ground truth in parallel: list available skills (`list_skills`) AND inspect connected MCP servers (`mcp_list_servers`)!",
                tc("list_skills", {}) + "\n" + tc("mcp_list_servers", {}),
                {
                    "skills": [{"name": "mysql-online-ddl", "description": "Zero-downtime MySQL 8 migration rules"}],
                    "servers": [{"name": "mysql-staging", "status": "connected"}],
                },
            ),
            (
                "2. Load `mysql-online-ddl` skill AND list tools on `mysql-staging` MCP in parallel.",
                tc("load_skill", {"name": "mysql-online-ddl"}) + "\n" + tc("mcp_list_tools", {"server": "mysql-staging"}),
                {
                    "skill": {"instructions": "Use ALGORITHM=INPLACE, LOCK=NONE for secondary indexes; lint via tools/lint_sql_migration.py."},
                    "mcp_tools": [{"name": "explain_query", "input_schema": {"required": ["sql"]}}],
                },
            ),
            (
                "3. Run `explain_query` via `mysql-staging` MCP to verify the exact bottleneck.",
                tc("mcp_call_tool", {"server": "mysql-staging", "tool": "explain_query", "arguments": {"sql": "SELECT id, number, total_cents FROM invoices WHERE tenant_id = 7 ORDER BY created_at DESC, id DESC LIMIT 25 OFFSET 100000"}}),
                {"type": "ALL", "rows_examined": 2100000, "extra": "Using where; Using filesort"},
            ),
            (
                "4. Bottleneck verified (full table scan + OFFSET 100000 + filesort)! Create Goal Plan and fan out SQL migration + PHP 8.3 keyset pagination controller in parallel.",
                tc("create_goal_plan", {
                    "goal": "Eliminate /api/invoices timeout with online composite index + PHP 8.3 keyset pagination",
                    "tasks": [
                        {"id": "G1", "title": "Add online covering index migration per mysql-online-ddl skill", "depends_on": []},
                        {"id": "G2", "title": "Upgrade src/InvoiceController.php to signed keyset cursor pagination", "depends_on": []},
                        {"id": "G3", "title": "Run SQL linter, php -l, and PHPUnit suite", "depends_on": ["G1", "G2"]},
                    ],
                })
                + "\n"
                + tc("spawn_subagent", {"role": "mysql-ddl-specialist", "owned_files": ["db/migrations/20261201_02_invoices_idx.sql"], "task": "Add INDEX idx_inv_tenant_created_id (tenant_id, created_at DESC, id DESC, number, total_cents) with ALGORITHM=INPLACE, LOCK=NONE."})
                + "\n"
                + tc("spawn_subagent", {"role": "php83-api-specialist", "owned_files": ["src/InvoiceController.php"], "task": "Replace OFFSET with HMAC-signed (created_at, id) keyset cursor pagination using strict PDO prepared statements."}),
                {"plan": "created", "sub_1": "done", "sub_2": "done"},
            ),
            (
                "5. Mark G1 & G2 done and execute all verification commands (SQL skill linter + `php -l` + PHPUnit).",
                tc("update_task_status", {"task_id": "G1", "status": "completed"})
                + "\n"
                + tc("update_task_status", {"task_id": "G2", "status": "completed"})
                + "\n"
                + tc("run_command", {"cmd": "python3 tools/lint_sql_migration.py db/migrations/20261201_02_invoices_idx.sql && php -l src/InvoiceController.php && vendor/bin/phpunit tests/InvoiceTest.php"}),
                {"cmd": {"exit_code": 0, "stdout": "SQL lint OK. No syntax errors. PHPUnit OK (12 tests, 28 assertions)."}},
            ),
            (
                "6. SQL linter, php -l, and all 12 PHPUnit tests passed cleanly — mark final goal task G3 completed.",
                tc("update_task_status", {"task_id": "G3", "status": "completed"}),
                {"status": "ok"},
            ),
        ],
        "7. Seamlessly combined Skills + MCP EXPLAIN + Goal Tracking + Parallel Sub-Agents with 100% verified pass.",
        "Resolved the `/api/invoices` timeout end-to-end:\n- **MCP Diagnosis (`mysql-staging`)**: Confirmed full table scan (`2.1M` rows, `Using filesort`) caused by `OFFSET 100000` and missing composite index.\n- **Skill Compliance (`mysql-online-ddl`)**: Added online covering index `(tenant_id, created_at DESC, id DESC, number, total_cents)` using `ALGORITHM=INPLACE, LOCK=NONE`.\n- **Parallel Sub-Agents**: Shipped `db/migrations/20261201_02_invoices_idx.sql` and HMAC-signed keyset pagination in `src/InvoiceController.php` concurrently.\n- **Verification**: SQL linter, `php -l`, and PHPUnit (`12 tests, 28 assertions`) all passed.",
    ),
    # goal-005: C++20 Engine + Python Bindings Goal with Sub-Agent Contract Alignment
    _build(
        "goal-005", "Goals & Sub-Agents (C++20 + C17 ABI + Python)",
        ["goals", "spawn_subagent", "C++20", "C17", "Python", "FFI"], False,
        "Goal: Build a C17-ABI shared library wrapping our C++20 pathfinder (`native/nav_api.h`, `native/nav_api.cpp`) plus a Python `ctypes` wrapper (`py/nav_client.py`), compile with `-Werror`, and run cross-language smoke tests.",
        [
            (
                "1. Create Goal Plan and write the frozen C ABI header `native/nav_api.h` FIRST so both C++ implementation and Python `ctypes` caller match exact function names and POD structs!",
                tc("create_goal_plan", {
                    "goal": "Ship C++20 A* pathfinder over C17 ABI with Python ctypes client",
                    "tasks": [
                        {"id": "F1", "title": "Write frozen extern \"C\" header native/nav_api.h", "depends_on": []},
                        {"id": "F2", "title": "Implement C++20 A* library in native/nav_api.cpp", "depends_on": ["F1"]},
                        {"id": "F3", "title": "Implement Python ctypes wrapper in py/nav_client.py", "depends_on": ["F1"]},
                        {"id": "F4", "title": "Compile shared .so with -Werror and run Python FFI test", "depends_on": ["F2", "F3"]},
                    ],
                })
                + "\n"
                + tc("write_file", {
                    "path": "native/nav_api.h",
                    "content": "#pragma once\n#include <stddef.h>\n#include <stdint.h>\n#ifdef __cplusplus\nextern \"C\" {\n#endif\nint32_t nav_grid_distance(const uint8_t *grid, int32_t w, int32_t h, int32_t sx, int32_t sy, int32_t gx, int32_t gy);\n#ifdef __cplusplus\n}\n#endif\n",
                }),
                {"plan": "created", "hdr": "ok"},
            ),
            (
                "2. Header frozen! Mark F1 completed and fan out C++20 engine + Python ctypes client in parallel.",
                tc("update_task_status", {"task_id": "F1", "status": "completed"})
                + "\n"
                + tc("spawn_subagent", {"role": "cpp20-engine-dev", "owned_files": ["native/nav_api.cpp"], "task": "Implement noexcept extern \"C\" nav_grid_distance (BFS/A* shortest path on 0=walkable/1=wall grid, returning -1 if unreachable or invalid args) in native/nav_api.cpp."})
                + "\n"
                + tc("spawn_subagent", {"role": "python-ffi-dev", "owned_files": ["py/nav_client.py"], "task": "Implement typed ctypes loader binding nav_grid_distance argtypes/restype in py/nav_client.py."}),
                {"f1": "ok", "sub_1": "done", "sub_2": "done"},
            ),
            (
                "3. Mark F2 & F3 done, compile `-fPIC -shared -std=c++20 -Wall -Wextra -Werror`, and run the Python FFI test!",
                tc("update_task_status", {"task_id": "F2", "status": "completed"})
                + "\n"
                + tc("update_task_status", {"task_id": "F3", "status": "completed"})
                + "\n"
                + tc("run_command", {"cmd": "g++ -std=c++20 -O2 -fPIC -shared -Wall -Wextra -Werror native/nav_api.cpp -o native/libnav.so && pytest -q tests/test_nav_ffi.py"}),
                {"cmd": {"exit_code": 0, "stdout": "6 passed in 0.04s"}},
            ),
            (
                "4. Native C++20 shared library compiled under -Werror and all 6 Python FFI tests passed — mark F4 completed.",
                tc("update_task_status", {"task_id": "F4", "status": "completed"}),
                {"status": "ok"},
            ),
        ],
        "5. Cross-language C++20/C-ABI/Python ctypes module compiled cleanly under `-Werror` and passed all 6 FFI tests.",
        "Built and verified the C++20 -> C17 ABI -> Python `ctypes` pathfinder:\n- Froze `native/nav_api.h` (`nav_grid_distance`) first, then implemented `native/nav_api.cpp` and `py/nav_client.py` in parallel.\n- Compiled `native/libnav.so` with `-std=c++20 -Wall -Wextra -Werror` and passed `pytest -q tests/test_nav_ffi.py` (`6 passed`).",
    ),
    # goal-006: Eval — Goal Plan + Parallel Sub-Agents + Sub-Agent Conflict Prevention (Eval #3)
    _build(
        "goal-006", "Goals & Sub-Agents (C# .NET 8 Service Refactor)",
        ["goals", "spawn_subagent", "C#-12", "TimeProvider", "Channel"], True,
        "Goal: Refactor our .NET 8 notification service to replace `DateTime.UtcNow` with `TimeProvider` (`Services/RateLimiter.cs`) and replace `BlockingCollection` with bounded `Channel<T>` (`Services/DispatchWorker.cs`), then verify with `dotnet test`.",
        [
            (
                "1. Two cleanly disjoint C# files — create a 3-task Goal Plan and launch two parallel C# .NET 8 sub-agents.",
                tc("create_goal_plan", {
                    "goal": "Modernize .NET 8 Notification Service (TimeProvider + bounded Channel<T>)",
                    "tasks": [
                        {"id": "N1", "title": "Inject TimeProvider into Services/RateLimiter.cs", "depends_on": []},
                        {"id": "N2", "title": "Migrate Services/DispatchWorker.cs to Channel.CreateBounded<T>", "depends_on": []},
                        {"id": "N3", "title": "Run full dotnet test suite", "depends_on": ["N1", "N2"]},
                    ],
                })
                + "\n"
                + tc("spawn_subagent", {"role": "dotnet-time-dev", "owned_files": ["Services/RateLimiter.cs"], "task": "Refactor Services/RateLimiter.cs to accept TimeProvider (defaulting to TimeProvider.System) using GetTimestamp()/GetElapsedTime()."})
                + "\n"
                + tc("spawn_subagent", {"role": "dotnet-channel-dev", "owned_files": ["Services/DispatchWorker.cs"], "task": "Replace BlockingCollection with bounded Channel.CreateBounded<Notification>(BoundedChannelFullMode.Wait) and await foreach ReadAllAsync(ct)."}),
                {"plan": "created", "sub_1": "done", "sub_2": "done"},
            ),
            (
                "2. Mark N1 & N2 completed and run `dotnet test` (N3).",
                tc("update_task_status", {"task_id": "N1", "status": "completed"})
                + "\n"
                + tc("update_task_status", {"task_id": "N2", "status": "completed"})
                + "\n"
                + tc("run_command", {"cmd": "dotnet test --nologo"}),
                {"cmd": {"exit_code": 0, "stdout": "Passed! - Failed: 0, Passed: 24, Skipped: 0"}},
            ),
            (
                "3. All 24 .NET 8 tests passed with 0 failures — mark final task N3 completed before summarizing.",
                tc("update_task_status", {"task_id": "N3", "status": "completed"}),
                {"status": "ok"},
            ),
        ],
        "4. All 3 goal tasks completed and 24/24 .NET 8 tests passed.",
        "Completed both .NET 8 modernizations in parallel:\n- **`Services/RateLimiter.cs`**: Migrated to injectable `TimeProvider` (`GetTimestamp`/`GetElapsedTime`).\n- **`Services/DispatchWorker.cs`**: Migrated from `BlockingCollection` to bounded async `Channel<T>` (`BoundedChannelFullMode.Wait`).\n- **Verification**: `dotnet test --nologo` passed (`24 passed, 0 failed`).",
    ),
]
