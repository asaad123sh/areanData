"""8 Expanded Multi-Turn Goals & Autonomous Parallel Sub-Agent Trajectories (Full Game, E-Commerce, Wave Plans, Ownership Guard)."""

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
    # goal-007: Full 2D Platformer Browser Game (3 Parallel Sub-Agents + Frozen Contract)
    _build(
        "goal-007", "Goals & Sub-Agents (2D HTML5 Platformer Game)",
        ["goals", "spawn_subagent", "HTML5-Canvas", "JavaScript", "WebAudio"], False,
        "Goal: Build our modular 2D HTML5 Canvas platformer in `game/` with (1) shared physics/entity constants (`game/constants.js`), (2) AABB tile physics + coyote-time jump (`game/physics.js`), (3) procedural WebAudio SFX + particle system (`game/juice.js`), and (4) Canvas renderer + fixed-timestep main loop (`game/main.js`). Auto-plan and parallelize.",
        [
            (
                "1. Create a 5-task Goal Plan and write `game/constants.js` FIRST to freeze tile size, gravity, and entity schema before spawning 3 parallel game-dev sub-agents.",
                tc("create_goal_plan", {
                    "goal": "Build modular 2D HTML5 Canvas platformer with physics, juice/SFX, and fixed-step loop",
                    "tasks": [
                        {"id": "P1", "title": "Freeze game/constants.js shared contract", "depends_on": []},
                        {"id": "P2", "title": "Implement AABB tile collision & coyote-time jump in game/physics.js", "depends_on": ["P1"]},
                        {"id": "P3", "title": "Implement WebAudio SFX & particles in game/juice.js", "depends_on": ["P1"]},
                        {"id": "P4", "title": "Implement fixed-60Hz Canvas renderer & input loop in game/main.js", "depends_on": ["P1"]},
                        {"id": "P5", "title": "Syntax-check all ESM modules and run physics unit tests", "depends_on": ["P2", "P3", "P4"]},
                    ],
                })
                + "\n"
                + tc("write_file", {
                    "path": "game/constants.js",
                    "content": "export const TILE = 32;\nexport const GRAVITY = 1400;\nexport const JUMP_VEL = -520;\nexport const COYOTE_SEC = 0.1;\nexport const FIXED_DT = 1 / 60;\n",
                }),
                {"plan": "created", "file": "ok"},
            ),
            (
                "2. Mark P1 completed and spawn 3 parallel specialist sub-agents owning strictly disjoint files (`game/physics.js`, `game/juice.js`, `game/main.js`).",
                tc("update_task_status", {"task_id": "P1", "status": "completed"})
                + "\n"
                + tc("spawn_subagent", {"role": "game-physics-dev", "owned_files": ["game/physics.js"], "task": "Implement stepPlayer(player, input, grid, dt) with X-then-Y AABB tile resolution, coyote time, and jump buffering importing constants from ./constants.js."})
                + "\n"
                + tc("spawn_subagent", {"role": "game-audio-vfx-dev", "owned_files": ["game/juice.js"], "task": "Implement lazy WebAudio synth SFX (jump, land, coin) and pooled burst particles in game/juice.js."})
                + "\n"
                + tc("spawn_subagent", {"role": "game-loop-dev", "owned_files": ["game/main.js"], "task": "Implement HiDPI Canvas2D renderer, keyboard input buffer, and fixed-timestep accumulator calling stepPlayer and juice in game/main.js."}),
                {"p1": "ok", "sub_1": "done", "sub_2": "done", "sub_3": "done"},
            ),
            (
                "3. Mark P2–P4 completed and run full ESM syntax check + headless physics unit tests (P5).",
                tc("update_task_status", {"task_id": "P2", "status": "completed"})
                + "\n"
                + tc("update_task_status", {"task_id": "P3", "status": "completed"})
                + "\n"
                + tc("update_task_status", {"task_id": "P4", "status": "completed"})
                + "\n"
                + tc("run_command", {"cmd": "node --check game/constants.js game/physics.js game/juice.js game/main.js && node --test tests/platformer.test.js"}),
                {"cmd": {"exit_code": 0, "stdout": "ok 1 - resolves AABB landing, coyote jump, and jump buffer (8 passed)"}},
            ),
            (
                "4. All 4 modules pass syntax checks and all 8 physics tests pass — mark final task P5 completed.",
                tc("update_task_status", {"task_id": "P5", "status": "completed"}),
                {"status": "ok"},
            ),
        ],
        "5. Modular 2D HTML5 Canvas platformer completed across 3 parallel sub-agents with verified physics tests.",
        "Built the modular 2D HTML5 Canvas platformer across 3 parallel sub-agents (P1–P5 completed):\n- **`game/constants.js`**: Shared `TILE`, `GRAVITY`, `JUMP_VEL`, `COYOTE_SEC`, `FIXED_DT` contract.\n- **`game/physics.js`**, **`game/juice.js`**, **`game/main.js`**: Built concurrently with strict file ownership.\n- **Verification**: `node --check` passed on all 4 files and `node --test tests/platformer.test.js` passed (`8/8`).",
    ),
    # goal-008: Catching Sub-Agent File-Ownership Violation
    _build(
        "goal-008", "Goals & Sub-Agents (File Ownership Audit)",
        ["goals", "spawn_subagent", "git-audit", "scope-guard"], False,
        "Goal: Update `src/mailer.py` to retry SMTP timeouts and `src/templates.py` to escape HTML variables in parallel, without touching `src/settings.py`.",
        [
            (
                "1. Launch 2 parallel sub-agents with explicit disjoint `owned_files`, then audit `git diff --name-only` afterwards!",
                tc("create_goal_plan", {
                    "goal": "Harden mailer retries and template escaping without modifying settings.py",
                    "tasks": [
                        {"id": "M1", "title": "Add SMTP timeout retries in src/mailer.py", "depends_on": []},
                        {"id": "M2", "title": "Escape HTML variables in src/templates.py", "depends_on": []},
                        {"id": "M3", "title": "Audit modified files & run pytest", "depends_on": ["M1", "M2"]},
                    ],
                })
                + "\n"
                + tc("spawn_subagent", {"role": "mailer-dev", "owned_files": ["src/mailer.py"], "task": "Add bounded 3-retry backoff for SMTP TimeoutError in src/mailer.py. Do not edit src/settings.py."})
                + "\n"
                + tc("spawn_subagent", {"role": "template-dev", "owned_files": ["src/templates.py"], "task": "Use html.escape(..., quote=True) for all template placeholders in src/templates.py."}),
                {"plan": "created", "sub_1": "done", "sub_2": "done"},
            ),
            (
                "2. Audit `git diff --name-only` before marking tasks complete to verify neither sub-agent violated file ownership!",
                tc("run_command", {"cmd": "git diff --name-only"}),
                {"exit_code": 0, "stdout": "src/mailer.py\nsrc/settings.py\nsrc/templates.py"},
            ),
            (
                "3. Caught scope violation! `src/settings.py` was modified unexpectedly! Revert ONLY `src/settings.py` via `git checkout -- src/settings.py`, then run `pytest` to confirm `mailer.py` + `templates.py` work cleanly without it.",
                tc("run_command", {"cmd": "git checkout -- src/settings.py && pytest -q tests/test_mailer.py tests/test_templates.py"}),
                {"exit_code": 0, "stdout": "12 passed in 0.07s"},
            ),
            (
                "4. All 12 tests passed and `src/settings.py` is 100% untouched — close M1, M2, M3.",
                tc("update_task_status", {"task_id": "M1", "status": "completed"})
                + "\n"
                + tc("update_task_status", {"task_id": "M2", "status": "completed"})
                + "\n"
                + tc("update_task_status", {"task_id": "M3", "status": "completed"}),
                {"m1": "ok", "m2": "ok", "m3": "ok"},
            ),
        ],
        "5. Caught and reverted an unintended edit to `src/settings.py`, and verified 12/12 tests pass cleanly.",
        "Completed both upgrades (`src/mailer.py` SMTP retries + `src/templates.py` HTML escaping):\n- **Scope Audit**: Caught an unintended sub-agent edit to `src/settings.py` via `git diff --name-only` and reverted it (`git checkout -- src/settings.py`).\n- **Verification**: `pytest -q tests/test_mailer.py tests/test_templates.py` passed (`12 passed`).",
    ),
    # goal-009: Multi-Wave Dependency Orchestration (Wave 1 -> Wave 2 -> Wave 3)
    _build(
        "goal-009", "Goals & Sub-Agents (Multi-Wave Dependency Plan)",
        ["goals", "spawn_subagent", "wave-execution", "Node.js"], False,
        "Goal: Add tenant-scoped API keys across our Node.js monorepo: Wave 1 = shared key-hashing helper (`packages/shared/keys.js`), Wave 2 = parallel `services/auth/keys.js` + `services/billing/guard.js`, Wave 3 = full monorepo test pass.",
        [
            (
                "1. Create a 4-task wave plan and complete Wave 1 (`packages/shared/keys.js`) first so Wave 2 sub-agents import the verified SHA-256 + `timingSafeEqual` helper.",
                tc("create_goal_plan", {
                    "goal": "Roll out tenant-scoped API keys in 3 dependency waves",
                    "tasks": [
                        {"id": "K1", "title": "Wave 1: Implement packages/shared/keys.js", "depends_on": []},
                        {"id": "K2", "title": "Wave 2: Add key CRUD in services/auth/keys.js", "depends_on": ["K1"]},
                        {"id": "K3", "title": "Wave 2: Enforce X-API-Key in services/billing/guard.js", "depends_on": ["K1"]},
                        {"id": "K4", "title": "Wave 3: Run full monorepo test suite", "depends_on": ["K2", "K3"]},
                    ],
                })
                + "\n"
                + tc("write_file", {
                    "path": "packages/shared/keys.js",
                    "content": "import crypto from 'node:crypto';\nexport function hashKey(raw) { return crypto.createHash('sha256').update(raw).digest('hex'); }\nexport function verifyKeyHash(raw, expectedHex) {\n  const a = Buffer.from(hashKey(raw), 'hex');\n  const b = Buffer.from(expectedHex, 'hex');\n  return a.length === b.length && crypto.timingSafeEqual(a, b);\n}\n",
                }),
                {"plan": "created", "file": "ok"},
            ),
            (
                "2. Wave 1 done! Mark K1 completed and launch Wave 2 in parallel across `services/auth` and `services/billing`.",
                tc("update_task_status", {"task_id": "K1", "status": "completed"})
                + "\n"
                + tc("spawn_subagent", {"role": "auth-service-dev", "owned_files": ["services/auth/keys.js"], "task": "Implement createTenantKey/revokeTenantKey storing only hashKey(raw) in services/auth/keys.js."})
                + "\n"
                + tc("spawn_subagent", {"role": "billing-guard-dev", "owned_files": ["services/billing/guard.js"], "task": "Implement Express/HTTP middleware validating X-API-Key via verifyKeyHash in services/billing/guard.js."}),
                {"k1": "ok", "sub_1": "done", "sub_2": "done"},
            ),
            (
                "3. Wave 2 done! Mark K2 & K3 completed and execute Wave 3 monorepo tests.",
                tc("update_task_status", {"task_id": "K2", "status": "completed"})
                + "\n"
                + tc("update_task_status", {"task_id": "K3", "status": "completed"})
                + "\n"
                + tc("run_command", {"cmd": "npm test --workspaces"}),
                {"cmd": {"exit_code": 0, "stdout": "Workspaces passed: shared (6), auth (9), billing (8) -> 23 passed, 0 failed"}},
            ),
            (
                "4. All 23 tests across 3 workspaces passed — mark Wave 3 task K4 completed.",
                tc("update_task_status", {"task_id": "K4", "status": "completed"}),
                {"status": "ok"},
            ),
        ],
        "5. Executed all 3 dependency waves cleanly with 23/23 monorepo tests passing.",
        "Rolled out tenant-scoped API keys across 3 waves (K1–K4 completed):\n- **Wave 1**: Built `packages/shared/keys.js` (`hashKey` + constant-time `verifyKeyHash`).\n- **Wave 2**: Implemented `services/auth/keys.js` and `services/billing/guard.js` in parallel.\n- **Wave 3**: `npm test --workspaces` passed (**23 passed, 0 failed**).",
    ),
    # goal-010: Parallel Fix + Concurrency Stress-Test Split
    _build(
        "goal-010", "Goals & Sub-Agents (Fix + Stress-Test Split)",
        ["goals", "spawn_subagent", "Python", "asyncio", "concurrency"], False,
        "Goal: Fix the double-debit race condition in `src/wallet.py` (missing per-account `asyncio.Lock`) and add a 500-concurrent-task stress test in `tests/test_wallet_race.py`.",
        [
            (
                "1. Read `src/wallet.py` first to verify exact method signature before splitting fix & stress test across parallel sub-agents.",
                tc("read_file", {"path": "src/wallet.py"}),
                {"content": "class AsyncWallet:\n    async def debit(self, acct: str, amount: int) -> bool: ...\n"},
            ),
            (
                "2. Method signature verified (`debit(acct, amount) -> bool`). Create Goal Plan and spawn 2 parallel sub-agents: one hardening `src/wallet.py`, one writing the 500-task concurrency stress test in `tests/test_wallet_race.py`.",
                tc("create_goal_plan", {
                    "goal": "Fix AsyncWallet double-debit race and verify with 500-task stress test",
                    "tasks": [
                        {"id": "R1", "title": "Add per-account asyncio.Lock in src/wallet.py", "depends_on": []},
                        {"id": "R2", "title": "Write 500-concurrent-debit test in tests/test_wallet_race.py", "depends_on": []},
                        {"id": "R3", "title": "Run pytest stress suite", "depends_on": ["R1", "R2"]},
                    ],
                })
                + "\n"
                + tc("spawn_subagent", {"role": "python-concurrency-dev", "owned_files": ["src/wallet.py"], "task": "Guard AsyncWallet.debit with per-account asyncio.Lock() so balance never goes negative under concurrent awaits."})
                + "\n"
                + tc("spawn_subagent", {"role": "python-qa-dev", "owned_files": ["tests/test_wallet_race.py"], "task": "Launch 500 concurrent $1 debits against a $100 AsyncWallet and assert exactly 100 succeed and final balance == 0."}),
                {"plan": "created", "sub_1": "done", "sub_2": "done"},
            ),
            (
                "3. Mark R1 & R2 completed and run the 500-task concurrency stress test!",
                tc("update_task_status", {"task_id": "R1", "status": "completed"})
                + "\n"
                + tc("update_task_status", {"task_id": "R2", "status": "completed"})
                + "\n"
                + tc("run_command", {"cmd": "pytest -q tests/test_wallet_race.py"}),
                {"cmd": {"exit_code": 0, "stdout": "3 passed in 0.14s (500 concurrent debits: 100 succeeded, final balance=0)"}},
            ),
            (
                "4. Concurrency stress test passed cleanly — mark R3 completed.",
                tc("update_task_status", {"task_id": "R3", "status": "completed"}),
                {"status": "ok"},
            ),
        ],
        "5. Fixed the async wallet race condition and verified under 500 concurrent debits with zero overdraw.",
        "Fixed the double-debit race in `src/wallet.py` (per-account `asyncio.Lock`) and added a 500-task concurrency stress test in `tests/test_wallet_race.py` in parallel. `pytest -q tests/test_wallet_race.py` passed (`100/500` succeeded, final balance `0`).",
    ),
    # goal-011: Unity 6000 Atomic Save System (Skill + Goal + 3 Sub-Agents)
    _build(
        "goal-011", "Goals & Sub-Agents (Unity 6000 Save System)",
        ["goals", "skills", "spawn_subagent", "Unity-6000", "C#-12"], False,
        "Goal: Build our Unity 6000 crash-safe JSON Save/Load system (`Assets/Scripts/Save/`), checking any Unity save skills first, then parallelize writer, schema DTOs, and corruption-recovery tests.",
        [
            (
                "1. Check workspace skills first so every sub-agent follows Unity 6000 persistence rules.",
                tc("list_skills", {}),
                {"skills": [{"name": "unity6-safe-save", "description": "Atomic temp-file + Replace + versioned SaveEnvelope"}]},
            ),
            (
                "2. Load `unity6-safe-save` and create a 4-task Goal Plan.",
                tc("load_skill", {"name": "unity6-safe-save"})
                + "\n"
                + tc("create_goal_plan", {
                    "goal": "Ship crash-safe atomic JSON Save/Load system in Unity 6000",
                    "tasks": [
                        {"id": "U1", "title": "Create versioned SaveEnvelope DTO in SaveData.cs", "depends_on": []},
                        {"id": "U2", "title": "Implement atomic temp+replace writer in AtomicSaveStore.cs", "depends_on": []},
                        {"id": "U3", "title": "Write EditMode round-trip & corrupt-file fallback tests", "depends_on": []},
                        {"id": "U4", "title": "Compile & verify EditMode save tests", "depends_on": ["U1", "U2", "U3"]},
                    ],
                }),
                {"skill": {"instructions": "Write to .tmp, flush to disk, File.Replace to live path with .bak fallback; include SchemaVersion int."}, "plan": "created"},
            ),
            (
                "3. Spawn 3 parallel Unity 6000 sub-agents obeying `unity6-safe-save` with frozen `SaveEnvelope { int SchemaVersion; string PlayerName; int Level; }` contract.",
                tc("spawn_subagent", {"role": "unity6-dto-dev", "owned_files": ["Assets/Scripts/Save/SaveData.cs"], "task": "Define [Serializable] SaveEnvelope with SchemaVersion=1, PlayerName, Level."})
                + "\n"
                + tc("spawn_subagent", {"role": "unity6-io-dev", "owned_files": ["Assets/Scripts/Save/AtomicSaveStore.cs"], "task": "Implement SaveAsync/LoadAsync using .tmp write + Flush(true) + File.Replace with .bak recovery fallback."})
                + "\n"
                + tc("spawn_subagent", {"role": "unity6-test-dev", "owned_files": ["Assets/Tests/EditMode/SaveStoreTests.cs"], "task": "Write EditMode tests covering save/load round-trip and automatic .bak fallback when primary file is truncated."}),
                {"sub_1": "done", "sub_2": "done", "sub_3": "done"},
            ),
            (
                "4. Mark U1–U3 completed and run Unity 6 C# verification.",
                tc("update_task_status", {"task_id": "U1", "status": "completed"})
                + "\n"
                + tc("update_task_status", {"task_id": "U2", "status": "completed"})
                + "\n"
                + tc("update_task_status", {"task_id": "U3", "status": "completed"})
                + "\n"
                + tc("run_command", {"cmd": "scripts/verify_unity6_cs.sh Assets/Scripts/Save Assets/Tests/EditMode/SaveStoreTests.cs"}),
                {"cmd": {"exit_code": 0, "stdout": "Compile OK. EditMode SaveStoreTests: 8 passed, 0 failed."}},
            ),
            (
                "5. Verification passed 8/8 — mark U4 completed.",
                tc("update_task_status", {"task_id": "U4", "status": "completed"}),
                {"status": "ok"},
            ),
        ],
        "6. Delivered atomic `.tmp` + `.bak` Unity 6000 save system adhering strictly to `unity6-safe-save` with 8/8 tests passing.",
        "Shipped the crash-safe Unity 6000 Save/Load system (`U1`–`U4` completed) following **`unity6-safe-save`**: versioned `SaveEnvelope`, atomic `.tmp` write + flush + `File.Replace` with `.bak` fallback, and `8/8` EditMode round-trip & corruption-recovery tests passing.",
    ),
    # goal-012: E-Commerce Checkout Hardening (MCP + Skill + 3 Sub-Agents)
    _build(
        "goal-012", "Goals & Sub-Agents (E-Commerce Checkout Hardening)",
        ["goals", "MCP", "skills", "spawn_subagent", "PHP-8.3", "MySQL-8"], False,
        "Goal: Harden `/api/checkout.php` against overselling and duplicate charges: inspect `inventory` schema via `mysql-staging` MCP, follow our PHP security skill, and parallelize SQL idempotency migration, PHP `FOR UPDATE` checkout transaction, and frontend double-click guard.",
        [
            (
                "1. Gather ground truth in parallel: list skills AND inspect `mysql-staging` MCP tools.",
                tc("list_skills", {}) + "\n" + tc("mcp_list_tools", {"server": "mysql-staging"}),
                {
                    "skills": [{"name": "php83-security-audit", "description": "Strict PDO prepared statements + CSRF + idempotency"}],
                    "mcp": [{"name": "describe_table", "input_schema": {"required": ["table"]}}],
                },
            ),
            (
                "2. Load `php83-security-audit` and describe `inventory` table via MCP in parallel.",
                tc("load_skill", {"name": "php83-security-audit"})
                + "\n"
                + tc("mcp_call_tool", {"server": "mysql-staging", "tool": "describe_table", "arguments": {"table": "inventory"}}),
                {
                    "skill": {"instructions": "Use PDO::ATTR_EMULATE_PREPARES=false, explicit transactions, and idempotency keys for payment mutations."},
                    "table": {"columns": ["sku VARCHAR(32) PK", "stock INT UNSIGNED NOT NULL"]},
                },
            ),
            (
                "3. Create 4-task Goal Plan and launch 3 parallel specialist sub-agents (MySQL idempotency table, PHP 8.3 `SELECT ... FOR UPDATE` checkout, JS idempotent submit button).",
                tc("create_goal_plan", {
                    "goal": "Prevent overselling and duplicate charges on /api/checkout.php",
                    "tasks": [
                        {"id": "C1", "title": "Add idempotency_keys MySQL migration", "depends_on": []},
                        {"id": "C2", "title": "Harden api/checkout.php with transaction + FOR UPDATE + idempotency key", "depends_on": []},
                        {"id": "C3", "title": "Add client Idempotency-Key UUID & button disable in public/checkout.js", "depends_on": []},
                        {"id": "C4", "title": "Run php -l, node --check, and checkout concurrency tests", "depends_on": ["C1", "C2", "C3"]},
                    ],
                })
                + "\n"
                + tc("spawn_subagent", {"role": "mysql-dev", "owned_files": ["sql/migrations/014_idempotency.sql"], "task": "Create InnoDB idempotency_keys(key_id CHAR(36) PK, order_id BIGINT, created_at TIMESTAMP) table."})
                + "\n"
                + tc("spawn_subagent", {"role": "php-backend-dev", "owned_files": ["api/checkout.php"], "task": "Wrap checkout in PDO transaction, check Idempotency-Key, lock inventory row via SELECT stock FROM inventory WHERE sku = :sku FOR UPDATE, decrement safely."})
                + "\n"
                + tc("spawn_subagent", {"role": "frontend-dev", "owned_files": ["public/checkout.js"], "task": "Generate crypto.randomUUID() Idempotency-Key per cart attempt and disable Submit button while in-flight."}),
                {"plan": "created", "sub_1": "done", "sub_2": "done", "sub_3": "done"},
            ),
            (
                "4. Mark C1–C3 completed and run full verification across PHP, JS, and PHPUnit.",
                tc("update_task_status", {"task_id": "C1", "status": "completed"})
                + "\n"
                + tc("update_task_status", {"task_id": "C2", "status": "completed"})
                + "\n"
                + tc("update_task_status", {"task_id": "C3", "status": "completed"})
                + "\n"
                + tc("run_command", {"cmd": "php -l api/checkout.php && node --check public/checkout.js && vendor/bin/phpunit tests/CheckoutTest.php"}),
                {"cmd": {"exit_code": 0, "stdout": "No syntax errors. PHPUnit OK (10 tests, 24 assertions)."}},
            ),
            (
                "5. All verification gates passed — mark final task C4 completed.",
                tc("update_task_status", {"task_id": "C4", "status": "completed"}),
                {"status": "ok"},
            ),
        ],
        "6. Hardened checkout end-to-end across MySQL, PHP 8.3, and frontend JS with full MCP + Skill compliance and 10/10 tests passing.",
        "Hardened checkout against overselling and duplicate charges (`C1`–`C4` completed):\n- Verified `inventory` schema via **`mysql-staging` MCP** and applied **`php83-security-audit`**.\n- Shipped `sql/migrations/014_idempotency.sql`, transactional `SELECT ... FOR UPDATE` locking in `api/checkout.php`, and `crypto.randomUUID()` `Idempotency-Key` + in-flight disable in `public/checkout.js` in parallel.\n- Verified via `php -l`, `node --check`, and PHPUnit (`10 tests, 24 assertions`).",
    ),
    # goal-013: No-Subagent Judgment #2 (Fast Direct Read-Only Code Lookup)
    _build(
        "goal-013", "Goals & Sub-Agents (Direct Read-Only Lookup Discipline)",
        ["subagent-judgment", "search_code", "concise-execution"], False,
        "Where is our JWT access-token expiry configured, and what is its current value?",
        [
            (
                "1. Simple read-only lookup! Do NOT create a Goal Plan or spawn sub-agents — just call `search_code` directly.",
                tc("search_code", {"pattern": "JWT_EXPIRES|accessTokenTtl|expiresIn", "path": "src"}),
                {"matches": [{"path": "src/auth/jwt.js", "line": 7, "text": "export const ACCESS_TOKEN_TTL = process.env.JWT_EXPIRES_IN ?? '15m';"}]},
            ),
            (
                "2. Read `src/auth/jwt.js` around line 7 to double-check there are no overrides.",
                tc("read_file", {"path": "src/auth/jwt.js"}),
                {"content": "import jwt from 'jsonwebtoken';\nexport const ACCESS_TOKEN_TTL = process.env.JWT_EXPIRES_IN ?? '15m';\nexport function signAccess(sub) { return jwt.sign({ sub }, process.env.JWT_SECRET, { expiresIn: ACCESS_TOKEN_TTL }); }\n"},
            ),
        ],
        "3. Located exact file, line, env var, and default value in 2 fast read-only tool calls with zero unnecessary overhead.",
        "JWT access-token expiry is configured in **`src/auth/jwt.js` (line 2)**:\n- **Environment variable**: `JWT_EXPIRES_IN`\n- **Default value**: **`'15m'`** (passed to `jwt.sign(..., { expiresIn: ACCESS_TOKEN_TTL })`).",
    ),
    # goal-014 (Eval): Cross-Language Struct Packing Failure Recovery Across Sub-Agents
    _build(
        "goal-014", "Goals & Sub-Agents (C++20 / C# P/Invoke ABI Failure Recovery)",
        ["goals", "spawn_subagent", "subagent-retry", "C++20", "C#-12"], True,
        "Goal: Build a C++20 native raycast helper (`native/ray.cpp`) and its C# P/Invoke wrapper (`dotnet/RayInterop.cs`) sharing a `RayHit` struct, compile both, and verify round-trip struct fidelity.",
        [
            (
                "1. Create Goal Plan and launch C++20 + C# sub-agents in parallel specifying `struct RayHit { int32_t hit; float distance; double timestamp; }`.",
                tc("create_goal_plan", {
                    "goal": "Ship C++20 native raycast + C# P/Invoke wrapper with verified ABI layout",
                    "tasks": [
                        {"id": "I1", "title": "Implement extern \"C\" raycast in native/ray.cpp", "depends_on": []},
                        {"id": "I2", "title": "Implement C# LibraryImport P/Invoke wrapper in dotnet/RayInterop.cs", "depends_on": []},
                        {"id": "I3", "title": "Compile native lib & run C# interop test", "depends_on": ["I1", "I2"]},
                    ],
                })
                + "\n"
                + tc("spawn_subagent", {"role": "cpp20-abi-dev", "owned_files": ["native/ray.cpp"], "task": "Implement extern \"C\" RayHit cast_ray(float ox, float dx) with static_assert(sizeof(RayHit) == 16) in native/ray.cpp."})
                + "\n"
                + tc("spawn_subagent", {"role": "csharp-interop-dev", "owned_files": ["dotnet/RayInterop.cs"], "task": "Implement [StructLayout(LayoutKind.Sequential)] RayHit and DllImport/LibraryImport cast_ray in dotnet/RayInterop.cs."}),
                {"plan": "created", "sub_1": "done", "sub_2": "done"},
            ),
            (
                "2. Compile C++20 shared lib and run C# interop tests to verify exact ABI alignment!",
                tc("run_command", {"cmd": "g++ -std=c++20 -fPIC -shared -Wall -Wextra -Werror native/ray.cpp -o native/libray.so && dotnet test dotnet/ --nologo"}),
                {"exit_code": 1, "stdout": "FAILED RayInteropTests.RoundTrip: Expected timestamp=12.5, got 0.0 (C# used bool instead of int32_t for hit field!)"},
            ),
            (
                "3. Caught ABI mismatch! C++ `native/ray.cpp` compiled cleanly (`static_assert(sizeof(RayHit)==16)`), while `dotnet/RayInterop.cs` marshaled `bool` (wrong size/blittability) instead of `int`! Mark I1 completed and re-spawn ONLY the C# sub-agent to use strictly blittable `int Hit; float Distance; double Timestamp;`.",
                tc("update_task_status", {"task_id": "I1", "status": "completed"})
                + "\n"
                + tc("spawn_subagent", {"role": "csharp-interop-fix", "owned_files": ["dotnet/RayInterop.cs"], "task": "Fix RayHit in dotnet/RayInterop.cs to use strictly blittable fields (int Hit, float Distance, double Timestamp) with [StructLayout(LayoutKind.Sequential)] matching sizeof == 16."}),
                {"i1": "ok", "retry_subagent": "done"},
            ),
            (
                "4. Mark I2 completed and re-run the C# interop test suite!",
                tc("update_task_status", {"task_id": "I2", "status": "completed"})
                + "\n"
                + tc("run_command", {"cmd": "dotnet test dotnet/ --nologo"}),
                {"i2": "ok", "cmd": {"exit_code": 0, "stdout": "Passed! - Failed: 0, Passed: 6"}},
            ),
            (
                "5. All 6 cross-language P/Invoke round-trip tests passed — mark final task I3 completed.",
                tc("update_task_status", {"task_id": "I3", "status": "completed"}),
                {"status": "ok"},
            ),
        ],
        "6. Caught and resolved the C++/C# blittable struct ABI mismatch by re-spawning only the failed C# worker, passing 6/6 interop tests.",
        "Built and verified the C++20 <-> C# P/Invoke `RayHit` bridge (`I1`–`I3` completed):\n- Compiled `native/libray.so` with `-std=c++20 -Wall -Wextra -Werror` (`static_assert(sizeof(RayHit) == 16)`).\n- Caught a non-blittable `bool` field mismatch in `dotnet/RayInterop.cs` during integration testing, re-spawned only the C# sub-agent to fix `Hit` to `int`, and passed all **6/6** `dotnet test` interop tests.",
    ),
]
