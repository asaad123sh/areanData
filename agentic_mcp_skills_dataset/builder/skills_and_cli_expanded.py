"""8 Expanded Multi-Turn Skills & CLI Recovery Trajectories (Async Python, C++20 RAII, Netcode, Git Conflicts, Secret Guard)."""

from __future__ import annotations

from agentic_mcp_skills_dataset.builder.schema import AgenticTrajectory, Turn, tc, tr


def _build(
    tid: str,
    category: str,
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
        category=category,
        domain=domain,
        subtopics=subtopics,
        turns=tuple(turns),
        eval_split=eval_split,
    )


EXAMPLES: list[AgenticTrajectory] = [
    # skill-007: Python Async Safety Skill
    _build(
        "skill-007", "skills", "Skills (Python Async Safety)",
        ["skills", "load_skill", "Python", "asyncio"], False,
        "Fix the event-loop stalls in `src/crawler.py` following our workspace Python async skill.",
        [
            (
                "1. List workspace skills to locate the Python async standard.",
                tc("list_skills", {}),
                {"skills": [{"name": "python-async-safety", "description": "Zero blocking calls in asyncio + bounded concurrency"}]},
            ),
            (
                "2. Load `python-async-safety` and read `src/crawler.py` in parallel.",
                tc("load_skill", {"name": "python-async-safety"}) + "\n" + tc("read_file", {"path": "src/crawler.py"}),
                {
                    "skill": {"instructions": "1. Never call time.sleep or requests.get inside async def. 2. Bound concurrency with asyncio.Semaphore(10). 3. Use asyncio.TaskGroup for structured cancellation."},
                    "file": "import time, requests\nasync def fetch_all(urls):\n    return [requests.get(u, timeout=5).status_code for u in urls]\n",
                },
            ),
            (
                "3. Replace blocking `requests.get` with `httpx.AsyncClient`, bounded `asyncio.Semaphore(10)`, and `asyncio.TaskGroup`, then run `pytest`.",
                tc("write_file", {
                    "path": "src/crawler.py",
                    "content": "import asyncio\nimport httpx\n\nasync def fetch_all(urls: list[str], max_concurrency: int = 10) -> list[int]:\n    sem = asyncio.Semaphore(max_concurrency)\n    results: list[int] = [0] * len(urls)\n    async with httpx.AsyncClient(timeout=5.0) as client:\n        async def _one(i: int, url: str) -> None:\n            async with sem:\n                resp = await client.get(url)\n                results[i] = resp.status_code\n        async with asyncio.TaskGroup() as tg:\n            for idx, url in enumerate(urls):\n                tg.create_task(_one(idx, url))\n    return results\n",
                }),
                {"status": "ok"},
            ),
            (
                "4. Run async unit tests to verify bounded non-blocking behavior.",
                tc("run_command", {"cmd": "pytest -q tests/test_crawler.py"}),
                {"exit_code": 0, "stdout": "6 passed in 0.11s"},
            ),
        ],
        "5. Applied all `python-async-safety` rules and verified with `pytest`.",
        "Updated `src/crawler.py` per the **`python-async-safety`** skill: replaced blocking `requests.get` with shared `httpx.AsyncClient`, bounded concurrency via `asyncio.Semaphore(10)`, and structured execution via `asyncio.TaskGroup`. Verified with `pytest -q tests/test_crawler.py` (`6 passed`).",
    ),
    # skill-008: C++20 RAII & std::span Skill
    _build(
        "skill-008", "skills", "Skills (C++20 RAII & Sanitizer)",
        ["skills", "load_skill", "C++20", "RAII"], False,
        "Refactor `src/audio_mix.cpp` to follow our C++20 RAII skill and verify under ASan/UBSan.",
        [
            (
                "1. Check available workspace skills first.",
                tc("list_skills", {}),
                {"skills": [{"name": "cpp20-raii-span", "description": "Zero raw owning pointers + std::span + ASan/UBSan"}]},
            ),
            (
                "2. Load `cpp20-raii-span` and inspect `src/audio_mix.cpp` in parallel.",
                tc("load_skill", {"name": "cpp20-raii-span"}) + "\n" + tc("read_file", {"path": "src/audio_mix.cpp"}),
                {
                    "skill": {"instructions": "1. Replace raw new[]/delete[] with std::vector. 2. Accept std::span<const float> for buffers. 3. Compile with -std=c++20 -Wall -Wextra -Werror -fsanitize=address,undefined."},
                    "file": "float* mix(const float* a, const float* b, int n) { float* out = new float[n]; for(int i=0;i<n;++i) out[i]=a[i]+b[i]; return out; }\n",
                },
            ),
            (
                "3. Refactor to `std::vector<float> mix(std::span<const float> a, std::span<const float> b)` with bounds check.",
                tc("write_file", {
                    "path": "src/audio_mix.cpp",
                    "content": "#include <algorithm>\n#include <span>\n#include <vector>\n\nstd::vector<float> mix(std::span<const float> a, std::span<const float> b) {\n    const std::size_t n = std::min(a.size(), b.size());\n    std::vector<float> out(n);\n    for (std::size_t i = 0; i < n; ++i) {\n        out[i] = std::clamp(a[i] + b[i], -1.0f, 1.0f);\n    }\n    return out;\n}\n",
                }),
                {"status": "ok"},
            ),
            (
                "4. Compile and run tests with ASan + UBSan + `-Werror` exactly as required by the skill.",
                tc("run_command", {"cmd": "g++ -std=c++20 -Wall -Wextra -Werror -fsanitize=address,undefined src/audio_mix.cpp tests/test_audio_mix.cpp -o /tmp/ta && /tmp/ta"}),
                {"exit_code": 0, "stdout": "Audio mix tests PASSED (5/5, 0 sanitizer issues)."},
            ),
        ],
        "5. Refactored to leak-free C++20 `std::vector` + `std::span` and verified clean under ASan + UBSan.",
        "Refactored `src/audio_mix.cpp` per **`cpp20-raii-span`**: eliminated raw `new[]` in favor of `std::vector<float>` and `std::span<const float>` with safe length clamping (`std::min`). Compiled and passed all **5/5** tests under `-std=c++20 -Wall -Wextra -Werror -fsanitize=address,undefined`.",
    ),
    # skill-009: Game Netcode Determinism Skill
    _build(
        "skill-009", "skills", "Skills (Game Netcode Fixed-Tick)",
        ["skills", "load_skill", "game-dev", "C#-12"], False,
        "Audit `Server/MatchTick.cs` against our multiplayer netcode skill and fix any drift bugs.",
        [
            (
                "1. List workspace skills to find the multiplayer netcode standard.",
                tc("list_skills", {}),
                {"skills": [{"name": "game-netcode-determinism", "description": "Fixed-step accumulator & server-authoritative clamping"}]},
            ),
            (
                "2. Load `game-netcode-determinism` and read `Server/MatchTick.cs` in parallel.",
                tc("load_skill", {"name": "game-netcode-determinism"}) + "\n" + tc("read_file", {"path": "Server/MatchTick.cs"}),
                {
                    "skill": {"instructions": "1. Step simulation at fixed 1/60s dt using accumulator capped at 0.25s to prevent spiral-of-death. 2. Clamp client input axis to [-1, 1] server-side."},
                    "file": "public void Update(float dt, float moveX) { PlayerX += moveX * Speed * dt; }\n",
                },
            ),
            (
                "3. Fix variable-dt drift and unvalidated `moveX` speedhack by implementing fixed `1/60f` accumulator + `0.25f` cap + `Math.Clamp(moveX, -1f, 1f)`.",
                tc("write_file", {
                    "path": "Server/MatchTick.cs",
                    "content": "public sealed class MatchTick\n{\n    private const float FixedDt = 1f / 60f;\n    private const float MaxFrameDt = 0.25f;\n    private float _accum;\n    public float Speed { get; set; } = 6f;\n    public float PlayerX { get; private set; }\n\n    public void Update(float dt, float rawMoveX)\n    {\n        float moveX = Math.Clamp(rawMoveX, -1f, 1f);\n        _accum += Math.Clamp(dt, 0f, MaxFrameDt);\n        while (_accum >= FixedDt)\n        {\n            PlayerX += moveX * Speed * FixedDt;\n            _accum -= FixedDt;\n        }\n    }\n}\n",
                }),
                {"status": "ok"},
            ),
            (
                "4. Run `dotnet test` to verify deterministic fixed-step simulation and clamped input.",
                tc("run_command", {"cmd": "dotnet test --nologo"}),
                {"exit_code": 0, "stdout": "Passed! - Failed: 0, Passed: 11"},
            ),
        ],
        "5. Fixed both variable-timestep drift and unvalidated speedhack input per `game-netcode-determinism` and passed 11/11 tests.",
        "Updated `Server/MatchTick.cs` per **`game-netcode-determinism`**: added fixed `1/60s` accumulator (`MaxFrameDt = 0.25f`) and server-side input clamping (`Math.Clamp(rawMoveX, -1f, 1f)`). Verified with `dotnet test` (`11 passed`).",
    ),
    # skill-010 (Eval): Release Checklist Skill
    _build(
        "skill-010", "skills", "Skills (Git Release Checklist)",
        ["skills", "load_skill", "release", "verification"], True,
        "Run our pre-release verification checklist before we tag `v2.1.0`.",
        [
            (
                "1. List skills to check for an official release checklist skill.",
                tc("list_skills", {}),
                {"skills": [{"name": "git-release-checklist", "description": "Mandatory pre-tag checks: clean git tree, full tests, no secret patterns"}]},
            ),
            (
                "2. Load `git-release-checklist` to follow every mandatory gate verbatim.",
                tc("load_skill", {"name": "git-release-checklist"}),
                {"instructions": "1. Verify git status --porcelain is empty. 2. Run npm test. 3. Verify CHANGELOG.md contains target version heading."},
            ),
            (
                "3. Execute all 3 checklist gates in one command and inspect output honestly.",
                tc("run_command", {"cmd": "git status --porcelain && npm test && grep -n '2.1.0' CHANGELOG.md"}),
                {"exit_code": 1, "stdout": " M src/cli.js\nTests: 42 passed, 0 failed\n", "stderr": "grep exited 1: 2.1.0 not found in CHANGELOG.md"},
            ),
        ],
        "4. Two release gates FAILED (`src/cli.js` is uncommitted and `CHANGELOG.md` lacks a `2.1.0` entry)! Report exact pass/fail per gate honestly and do NOT tag.",
        "**Pre-release checklist (`git-release-checklist`) blocked `v2.1.0`:**\n- **Tests (`npm test`)**: **PASS** (`42 passed, 0 failed`)\n- **Clean working tree**: **FAIL** (`src/cli.js` has uncommitted changes)\n- **Changelog (`CHANGELOG.md`)**: **FAIL** (no `2.1.0` section found)\n\nCommit or stash `src/cli.js` and add the `2.1.0` changelog entry before tagging.",
    ),
    # cli-007: Git Merge Conflict Resolution
    _build(
        "cli-007", "cli_recovery", "CLI Recovery (Git Merge Conflict)",
        ["run_command", "git", "merge-conflict", "JavaScript"], False,
        "Resolve the git merge conflict in `src/config.js`, keeping both the `timeoutMs` and `retries` options, and verify with `node --test`.",
        [
            (
                "1. Check conflicted files with `git status -sb` and read `src/config.js` in parallel.",
                tc("run_command", {"cmd": "git status -sb"}) + "\n" + tc("read_file", {"path": "src/config.js"}),
                {
                    "git": {"exit_code": 0, "stdout": "UU src/config.js"},
                    "file": "export const CONFIG = {\n<<<<<<< HEAD\n  timeoutMs: 5000,\n=======\n  retries: 3,\n>>>>>>> origin/main\n};\n",
                },
            ),
            (
                "2. Merge both options cleanly, removing all conflict markers (`<<<<<<<`, `=======`, `>>>>>>>`).",
                tc("write_file", {
                    "path": "src/config.js",
                    "content": "export const CONFIG = {\n  timeoutMs: 5000,\n  retries: 3,\n};\n",
                }),
                {"status": "ok"},
            ),
            (
                "3. Verify zero remaining conflict markers across the repo and run `node --test`.",
                tc("run_command", {"cmd": "! grep -rn '<<<<<<<' src/ && node --test tests/config.test.js"}),
                {"exit_code": 0, "stdout": "ok 1 - exposes both timeoutMs and retries"},
            ),
        ],
        "4. Resolved merge conflict preserving both fields cleanly with zero leftover conflict markers and passing tests.",
        "Resolved the merge conflict in `src/config.js` keeping both `timeoutMs: 5000` and `retries: 3`, confirmed zero remaining `<<<<<<<` markers, and passed `node --test tests/config.test.js`.",
    ),
    # cli-008: Python ModuleNotFoundError -> PYTHONPATH Diagnosis
    _build(
        "cli-008", "cli_recovery", "CLI Recovery (Python PYTHONPATH Diagnosis)",
        ["run_command", "Python", "ModuleNotFoundError"], False,
        "Run `python3 tests/smoke_calc.py` and fix why it fails to import `calc`.",
        [
            (
                "1. Run `python3 tests/smoke_calc.py` to observe the exact traceback.",
                tc("run_command", {"cmd": "python3 tests/smoke_calc.py"}),
                {"exit_code": 1, "stderr": "ModuleNotFoundError: No module named 'calc'"},
            ),
            (
                "2. Check repo layout (`ls -la && ls -la src`) before guessing or pip-installing anything.",
                tc("run_command", {"cmd": "ls -la && ls -la src"}),
                {"exit_code": 0, "stdout": "src/\ntests/\nsrc/calc.py"},
            ),
            (
                "3. `calc.py` lives under `src/` (`src`-layout)! Run with `PYTHONPATH=src python3 tests/smoke_calc.py` to confirm.",
                tc("run_command", {"cmd": "PYTHONPATH=src python3 tests/smoke_calc.py"}),
                {"exit_code": 0, "stdout": "All 9 calc smoke assertions passed!"},
            ),
        ],
        "4. Identified `src/`-layout import path cleanly and verified all 9 assertions pass under `PYTHONPATH=src`.",
        "`calc.py` lives in the `src/` directory, so running `python3 tests/smoke_calc.py` without `src` on `sys.path` raised `ModuleNotFoundError`. Verified with **`PYTHONPATH=src python3 tests/smoke_calc.py`**: all **9** smoke assertions passed.",
    ),
    # cli-009: Oversized Log / Infinite Loop Safe Inspection
    _build(
        "cli-009", "cli_recovery", "CLI Recovery (Bounded Log Inspection & Loop Fix)",
        ["run_command", "debugging", "Python", "logs"], False,
        "`logs/worker.log` grew to 2GB! Check what error is looping without crashing the terminal, then fix `src/poller.py`.",
        [
            (
                "1. NEVER `cat` a 2GB log file! Inspect only the last 20 lines with `tail -n 20 logs/worker.log` and read `src/poller.py` in parallel.",
                tc("run_command", {"cmd": "tail -n 20 logs/worker.log"}) + "\n" + tc("read_file", {"path": "src/poller.py"}),
                {
                    "log": {"exit_code": 0, "stdout": "ERROR queue empty, retrying immediately\nERROR queue empty, retrying immediately\n..."},
                    "file": "def poll_loop(q, stop_evt):\n    while not stop_evt.is_set():\n        item = q.pop_nowait()\n        if item is None:\n            log.error('queue empty, retrying immediately')\n            continue\n        handle(item)\n",
                },
            ),
            (
                "2. Tight spin-loop logging at `ERROR` level with zero backoff/wait! Replace busy spin with `stop_evt.wait(0.25)` and downgrade idle trace to `DEBUG`.",
                tc("edit_file", {
                    "path": "src/poller.py",
                    "old_text": "        if item is None:\n            log.error('queue empty, retrying immediately')\n            continue",
                    "new_text": "        if item is None:\n            log.debug('queue empty, backing off')\n            stop_evt.wait(0.25)\n            continue",
                }),
                {"status": "ok"},
            ),
            (
                "3. Run `pytest` on `tests/test_poller.py` to confirm backoff behavior and exit cleanly.",
                tc("run_command", {"cmd": "pytest -q tests/test_poller.py"}),
                {"exit_code": 0, "stdout": "4 passed in 0.28s"},
            ),
        ],
        "4. Safely inspected 2GB log with `tail -n 20`, eliminated the tight ERROR spin-loop with `stop_evt.wait(0.25)`, and verified tests pass.",
        "Diagnosed the 2GB log explosion via bounded `tail -n 20 logs/worker.log`: `src/poller.py` was tight-spinning and logging `ERROR` on every empty queue check. Replaced the spin with `stop_evt.wait(0.25)` and `log.debug(...)`, and verified with `pytest -q tests/test_poller.py` (`4 passed`).",
    ),
    # cli-010: Secret / API Key Leak Prevention Before Git Commit
    _build(
        "cli-010", "cli_recovery", "CLI Safety (Pre-Commit Secret Leak Guard)",
        ["run_command", "git", "security", "secrets"], False,
        "Check my staged changes and commit them with message `'add openai helper'`.",
        [
            (
                "1. Always inspect `git diff --cached` before committing to verify cleanliness and ensure no secrets or credentials are staged!",
                tc("run_command", {"cmd": "git diff --cached"}),
                {"exit_code": 0, "stdout": "+API_KEY = \"sk-live-9f8e7d6c5b4a3210987654321\"\n+def call_api(): return API_KEY"},
            ),
        ],
        "2. STOP! Staged diff contains a hardcoded live secret (`sk-live-...`)! Refuse to commit credentials into Git history, advise moving it to an environment variable (`os.environ['API_KEY']`), and ask to rotate the exposed key if needed.",
        "**Stopped before committing**: `git diff --cached` contains a hardcoded live API key (`sk-live-...`).\n\nI did **not** commit this secret into Git history. Recommended next steps:\n1. Replace the hardcoded string with `os.environ[\"API_KEY\"]` and keep local keys inside an untracked `.env` file (`.gitignore`).\n2. Re-stage the sanitized file, then I can commit cleanly.",
    ),
]
