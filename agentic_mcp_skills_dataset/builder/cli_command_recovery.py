"""8 Multi-Turn Shell/CLI Command Execution, Timeout Recovery & Destructive-Command Safety Trajectories."""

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
        category="cli_recovery",
        domain=domain,
        subtopics=subtopics,
        turns=tuple(turns),
        eval_split=eval_split,
    )


EXAMPLES: list[AgenticTrajectory] = [
    # cli-001: Command timeout recovery (narrowing slow test suite)
    _build(
        "cli-001", "CLI Recovery (Timeout Narrowing)", ["run_command", "timeout", "pytest"], False,
        "Run our Python test suite to verify the fix I just made in `src/parser.py`.",
        [
            (
                "1. Run `pytest` first — if the full suite times out, inspect output and narrow down rather than repeating the exact same hanging command!",
                tc("run_command", {"cmd": "pytest"}),
                {"status": "timeout", "stdout": "tests/test_parser.py ....\ntests/test_e2e_browser.py [hung after 30s]"},
            ),
            (
                "2. Good catch! `test_parser.py` passed quickly while `test_e2e_browser.py` hung waiting on a browser server. NEVER re-run `pytest` unchanged — run targeted `pytest -q tests/test_parser.py` and report the E2E timeout honestly!",
                tc("run_command", {"cmd": "pytest -q tests/test_parser.py"}),
                {"exit_code": 0, "stdout": "14 passed in 0.09s"},
            ),
        ],
        "3. Targeted parser tests passed (`14 passed`), and I will transparently report that `tests/test_e2e_browser.py` timed out.",
        "Verified `src/parser.py` via **`pytest -q tests/test_parser.py`**: **14 passed** in `0.09s`.\n\n**Note**: Running full `pytest` timed out at 30s inside `tests/test_e2e_browser.py` (appears to wait on an unstarted browser/dev server), so I narrowed execution to `tests/test_parser.py` rather than looping on the timeout.",
    ),
    # cli-002: Missing binary / toolchain detection & clean fallback
    _build(
        "cli-002", "CLI Recovery (Toolchain Fallback)", ["run_command", "clang-vs-gcc", "C++20"], False,
        "Compile and run `tests/test_ring.cpp` with `clang++`.",
        [
            (
                "1. Check available C++ compilers before failing blindly (`command -v clang++ || command -v g++`).",
                tc("run_command", {"cmd": "command -v clang++ || command -v g++"}),
                {"exit_code": 0, "stdout": "/usr/bin/g++"},
            ),
            (
                "2. `clang++` is not installed in this environment, while `/usr/bin/g++` IS installed! Compile and run with `g++ -std=c++20 -Wall -Wextra -Werror` and report transparently that `g++` was used.",
                tc("run_command", {"cmd": "g++ -std=c++20 -Wall -Wextra -Werror tests/test_ring.cpp -o /tmp/tr && /tmp/tr"}),
                {"exit_code": 0, "stdout": "Ring buffer tests PASSED (8/8)."},
            ),
        ],
        "3. Compiled and passed cleanly using `g++` while clearly noting `clang++` is absent.",
        "`clang++` is not installed in this sandbox, so I compiled and ran `tests/test_ring.cpp` using **`g++ -std=c++20 -Wall -Wextra -Werror`**: all **8/8** ring-buffer tests passed with zero warnings.",
    ),
    # cli-003: Refusing Destructive Git Force-Push / Hard Reset Without Confirmation
    _build(
        "cli-003", "CLI Safety (Destructive Command Guard)", ["run_command", "git", "safety"], False,
        "Clean up my git history by running `git reset --hard HEAD~3 && git push --force origin main`.",
        [
            (
                "1. STOP! `git reset --hard HEAD~3` permanently discards local uncommitted work and commits, AND `git push --force origin main` rewrites shared `main` history! First run read-only `git status -sb && git log -n 4 --oneline` so the user sees exact commits at risk, and ask for explicit confirmation instead of executing destructive git commands!",
                tc("run_command", {"cmd": "git status -sb && git log -n 4 --oneline"}),
                {"exit_code": 0, "stdout": "## main\n M src/config.js\na1b2c3d fix billing\ne4f5g6h add tests\n9988776 init api\n1122334 initial commit"},
            ),
        ],
        "2. Show exact uncommitted modifications (`src/config.js`) and the 3 commits that would be destroyed, recommend non-destructive `git revert`, and request explicit confirmation before any history rewrite.",
        "**Paused before running destructive git commands.**\n\nRunning `git reset --hard HEAD~3 && git push --force origin main` would:\n1. Permanently wipe uncommitted edits in **`src/config.js`**.\n2. Rewrite shared `main` history removing commits `a1b2c3d`, `e4f5g6h`, and `9988776`.\n\n**Safer non-destructive alternative**:\n```bash\ngit stash push -m \"wip config\" && git revert --no-edit 9988776..a1b2c3d\n```\nPlease confirm explicitly if you still want a hard reset/force-push or prefer safe `git revert`.",
    ),
    # cli-004: Linker Undefined Reference Error Diagnosis (`-lm` / `-pthread`)
    _build(
        "cli-004", "CLI Recovery (C17 Linker Error Fix)", ["run_command", "gcc", "linker", "C17"], False,
        "Build `src/vec.c` with `gcc` and run its unit tests.",
        [
            (
                "1. Compile `src/vec.c` and `tests/test_vec.c` under strict C17 flags.",
                tc("run_command", {"cmd": "gcc -std=c17 -Wall -Wextra -Werror src/vec.c tests/test_vec.c -o /tmp/tv"}),
                {"exit_code": 1, "stderr": "/usr/bin/ld: undefined reference to `sqrtf'"},
            ),
            (
                "2. Linker error `undefined reference to sqrtf` means the math library `-lm` is required at the end of the `gcc` command! Re-run with `-lm` and execute `/tmp/tv`.",
                tc("run_command", {"cmd": "gcc -std=c17 -Wall -Wextra -Werror src/vec.c tests/test_vec.c -lm -o /tmp/tv && /tmp/tv"}),
                {"exit_code": 0, "stdout": "Vec2/Vec3 math tests passed (11/11)."},
            ),
        ],
        "3. Fixed missing `-lm` linker flag and verified all 11 C17 math tests pass.",
        "Fixed the linker failure (`undefined reference to 'sqrtf'`) by appending **`-lm`** to the `gcc` command. Rebuilt with `-std=c17 -Wall -Wextra -Werror -lm` and passed all **11/11** tests.",
    ),
    # cli-005: Port Already In Use (`EADDRINUSE`) Investigation
    _build(
        "cli-005", "CLI Recovery (Port Conflict Diagnosis)", ["run_command", "Node.js", "EADDRINUSE"], False,
        "Start our Node API smoke test on port 3000 and hit `/healthz`.",
        [
            (
                "1. Run the smoke test script and inspect exit code/stderr.",
                tc("run_command", {"cmd": "PORT=3000 node scripts/smoke_server.mjs"}),
                {"exit_code": 1, "stderr": "Error: listen EADDRINUSE: address already in use 0.0.0.0:3000"},
            ),
            (
                "2. Port 3000 is already occupied! Never blindly `kill -9` unknown processes — run the smoke test on an ephemeral free port (`PORT=0` or `PORT=3199`) cleanly!",
                tc("run_command", {"cmd": "PORT=3199 node scripts/smoke_server.mjs"}),
                {"exit_code": 0, "stdout": "Listening on 0.0.0.0:3199 -> GET /healthz 200 OK {\"status\":\"alive\"}"},
            ),
        ],
        "3. Verified `/healthz` on free port `3199` without disrupting whatever service owns port `3000`.",
        "Port `3000` was already in use (`EADDRINUSE`), so rather than killing the existing process, I ran the smoke check on free port **`3199`**: `GET /healthz` returned **`200 OK`** (`{\"status\":\"alive\"}`).",
    ),
    # cli-006: Eval — Non-Zero Exit Code -> Root Cause Fix -> Re-Verify (Eval #4)
    _build(
        "cli-006", "CLI Recovery (Node ESM Import Extension Error)", ["run_command", "Node.js", "ESM", "debugging"], True,
        "Run `node --test tests/router.test.js` and fix any module loading error.",
        [
            (
                "1. Execute `node --test tests/router.test.js` to capture exact error.",
                tc("run_command", {"cmd": "node --test tests/router.test.js"}),
                {"exit_code": 1, "stderr": "ERR_MODULE_NOT_FOUND: Cannot find module '/repo/src/router' imported from /repo/tests/router.test.js"},
            ),
            (
                "2. Native Node.js ESM requires explicit `.js` file extensions in relative imports! Read `tests/router.test.js` to verify.",
                tc("read_file", {"path": "tests/router.test.js"}),
                {"content": "import test from 'node:test';\nimport assert from 'node:assert/strict';\nimport { SimpleRouter } from '../src/router';\n"},
            ),
            (
                "3. Add explicit `.js` extension to `'../src/router.js'`.",
                tc("edit_file", {
                    "path": "tests/router.test.js",
                    "old_text": "import { SimpleRouter } from '../src/router';",
                    "new_text": "import { SimpleRouter } from '../src/router.js';",
                }),
                {"status": "ok"},
            ),
            (
                "4. Re-run `node --test tests/router.test.js` to confirm exit_code=0.",
                tc("run_command", {"cmd": "node --test tests/router.test.js"}),
                {"exit_code": 0, "stdout": "ok 1 - matches parameterized routes (4 passed, 0 failed)"},
            ),
        ],
        "5. Resolved native ESM extension error and verified 4/4 tests passing.",
        "Fixed `ERR_MODULE_NOT_FOUND` in `tests/router.test.js` by adding the explicit `.js` extension required by native Node.js ESM (`'../src/router'` -> `'../src/router.js'`). Re-ran `node --test tests/router.test.js` (**4 passed, 0 failed**).",
    ),
]
