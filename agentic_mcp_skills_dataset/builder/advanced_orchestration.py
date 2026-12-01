"""12 Advanced Multi-Turn Orchestration Trajectories (Multi-MCP, Multi-Skill, Goal Re-Planning & Full-System Sub-Agents)."""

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
    # adv-001: Multi-Skill Chaining (Docker Hardening + Node Graceful Shutdown)
    _build(
        "adv-001", "skills", "Skills (Multi-Skill Chaining)",
        ["skills", "load_skill", "Docker", "Node.js", "SIGTERM"], False,
        "Prepare our Node.js 22 API (`Dockerfile` and `src/index.js`) for Kubernetes production deployment following all relevant workspace skills.",
        [
            (
                "1. Check all available workspace skills first (`list_skills`) — multiple skills may apply to Kubernetes + Node.js!",
                tc("list_skills", {}),
                {"skills": [{"name": "docker-hardening", "description": "Multi-stage non-root distroless/alpine Dockerfile rules"}, {"name": "node-k8s-shutdown", "description": "SIGTERM draining + /healthz vs /readyz standards"}]},
            ),
            (
                "2. Both `docker-hardening` and `node-k8s-shutdown` match! Load both skills in parallel in one turn.",
                tc("load_skill", {"name": "docker-hardening"}) + "\n" + tc("load_skill", {"name": "node-k8s-shutdown"}),
                {
                    "docker": {"instructions": "1. Pin node:22-alpine. 2. Run as non-root USER node. 3. Use npm ci --omit=dev. 4. Exec-form CMD [\"node\", \"src/index.js\"] so PID 1 receives SIGTERM."},
                    "node": {"instructions": "1. Expose /healthz (always 200) and /readyz (503 when draining). 2. Catch SIGTERM, flip draining=true, server.close(), flush DB pool."},
                },
            ),
            (
                "3. Spawn two parallel sub-agents cleanly owning `Dockerfile` and `src/index.js` respectively, passing each sub-agent its exact loaded skill rules.",
                tc("spawn_subagent", {"role": "docker-engineer", "owned_files": ["Dockerfile"], "task": "Write non-root node:22-alpine Dockerfile with npm ci --omit=dev, USER node, and exec-form CMD [\"node\", \"src/index.js\"]."})
                + "\n"
                + tc("spawn_subagent", {"role": "node-sre-engineer", "owned_files": ["src/index.js"], "task": "Add /healthz, /readyz draining flag, and SIGTERM server.close() + pool.end() handler in src/index.js."}),
                {"sub_1": "done", "sub_2": "done"},
            ),
            (
                "4. Verify syntax and run readiness/SIGTERM unit tests.",
                tc("run_command", {"cmd": "node --check src/index.js && node --test tests/shutdown.test.js"}),
                {"exit_code": 0, "stdout": "ok 1 - flips /readyz to 503 on SIGTERM and drains active connections"},
            ),
        ],
        "5. Chained both workspace skills (`docker-hardening` + `node-k8s-shutdown`) and verified via `node --test`.",
        "Loaded both **`docker-hardening`** and **`node-k8s-shutdown`** skills and updated `Dockerfile` + `src/index.js` in parallel:\n- **`Dockerfile`**: Pinned `node:22-alpine`, `npm ci --omit=dev`, non-root `USER node`, exec-form `CMD [\"node\", \"src/index.js\"]`.\n- **`src/index.js`**: Added `/healthz`, `/readyz` (503 on drain), and graceful `SIGTERM` drain.\n- **Verification**: `node --check` and `tests/shutdown.test.js` passed.",
    ),
    # adv-002: Mid-Execution Goal Blocker & Clean Dynamic Re-Planning
    _build(
        "adv-002", "goals_subagents", "Goals (Dynamic Re-Planning on Blocker)",
        ["goals", "replanning", "MySQL-8", "PHP-8.3"], False,
        "Goal: Add `tags` JSON filtering to `api/articles.php` and index `$.primary_tag` in MySQL 8, then run PHPUnit.",
        [
            (
                "1. Create initial 3-task Goal Plan and read `sql/schema.sql` first to verify existing column types.",
                tc("create_goal_plan", {
                    "goal": "Add indexed JSON primary_tag filtering to articles API",
                    "tasks": [
                        {"id": "A1", "title": "Verify articles schema", "depends_on": []},
                        {"id": "A2", "title": "Add virtual generated column & index migration", "depends_on": ["A1"]},
                        {"id": "A3", "title": "Update api/articles.php filter & run PHPUnit", "depends_on": ["A2"]},
                    ],
                })
                + "\n"
                + tc("read_file", {"path": "sql/schema.sql"}),
                {"plan": "created", "schema": "CREATE TABLE articles (id BIGINT PRIMARY KEY, title VARCHAR(200), tags TEXT NOT NULL);"},
            ),
            (
                "2. Blocker discovered! `articles.tags` is `TEXT` (not `JSON`), so `JSON_EXTRACT` works only if valid JSON is guaranteed — and converting `TEXT` -> `JSON` in-place requires a safe migration or validating JSON! Mark A1 completed and update A2 cleanly to include JSON validation check + virtual `primary_tag` column.",
                tc("update_task_status", {"task_id": "A1", "status": "completed"})
                + "\n"
                + tc("write_file", {
                    "path": "sql/migrations/009_articles_primary_tag.sql",
                    "content": "ALTER TABLE articles\n  ADD COLUMN primary_tag VARCHAR(64)\n    GENERATED ALWAYS AS (IF(JSON_VALID(tags), JSON_UNQUOTE(JSON_EXTRACT(tags, '$.primary_tag')), NULL)) VIRTUAL,\n  ADD INDEX idx_articles_primary_tag (primary_tag),\n  ALGORITHM=INPLACE, LOCK=NONE;\n",
                }),
                {"a1": "ok", "mig": "ok"},
            ),
            (
                "3. Mark A2 completed, update `api/articles.php` to query `WHERE primary_tag = :tag` with a prepared statement, and run PHPUnit.",
                tc("update_task_status", {"task_id": "A2", "status": "completed"})
                + "\n"
                + tc("edit_file", {
                    "path": "api/articles.php",
                    "old_text": "$stmt = $pdo->prepare('SELECT id, title FROM articles LIMIT 20');\n$stmt->execute();",
                    "new_text": "$stmt = $pdo->prepare('SELECT id, title FROM articles WHERE primary_tag = :tag LIMIT 20');\n$stmt->execute([':tag' => $tag]);",
                }),
                {"a2": "ok", "edit": "ok"},
            ),
            (
                "4. Run PHP syntax and PHPUnit tests.",
                tc("run_command", {"cmd": "php -l api/articles.php && vendor/bin/phpunit tests/ArticlesTest.php"}),
                {"exit_code": 0, "stdout": "No syntax errors. OK (7 tests, 15 assertions)"},
            ),
            (
                "5. PHP syntax check and all 7 PHPUnit tests passed — mark final task A3 completed.",
                tc("update_task_status", {"task_id": "A3", "status": "completed"}),
                {"status": "ok"},
            ),
        ],
        "6. Caught the `TEXT` vs `JSON` schema surprise early, adapted migration safely with `JSON_VALID(tags)` guard, and passed all 7 PHPUnit tests.",
        "Completed indexed tag filtering for `api/articles.php`:\n- **Schema Adaptation**: Discovered `articles.tags` is `TEXT` (not `JSON`), so `sql/migrations/009_articles_primary_tag.sql` guards with `IF(JSON_VALID(tags), ...)` inside a `VIRTUAL` generated column indexed via `ALGORITHM=INPLACE, LOCK=NONE`.\n- **API & Verification**: Parameterized `WHERE primary_tag = :tag` in `api/articles.php`; `php -l` and `vendor/bin/phpunit tests/ArticlesTest.php` passed (`7 tests, 15 assertions`).",
    ),
    # adv-003: Multi-MCP Incident Triage (Logs MCP + GitHub MCP + Slack MCP)
    _build(
        "adv-003", "mcp", "MCP (Multi-Server Incident Triage)",
        ["MCP", "logs", "GitHub", "Slack", "incident-response"], False,
        "Check our `logs` MCP for HTTP 500 spikes in the last 15 minutes, find which recent commit on `github` MCP introduced it, and post a short incident update in `#eng-alerts` via `slack` MCP.",
        [
            (
                "1. Inspect connected MCP servers first.",
                tc("mcp_list_servers", {}),
                {"servers": [{"name": "logs", "status": "connected"}, {"name": "github", "status": "connected"}, {"name": "slack", "status": "connected"}]},
            ),
            (
                "2. Inspect tool schemas across `logs`, `github`, and `slack` in parallel!",
                tc("mcp_list_tools", {"server": "logs"})
                + "\n"
                + tc("mcp_list_tools", {"server": "github"})
                + "\n"
                + tc("mcp_list_tools", {"server": "slack"}),
                {
                    "logs": [{"name": "query_errors", "input_schema": {"required": ["minutes", "status_code"]}}],
                    "github": [{"name": "list_recent_commits", "input_schema": {"required": ["repo", "limit"]}}],
                    "slack": [{"name": "list_channels", "input_schema": {"required": []}}, {"name": "post_message", "input_schema": {"required": ["channel_id", "text"]}}],
                },
            ),
            (
                "3. Query 500 errors, recent commits, AND Slack channel IDs in parallel (never guess `#eng-alerts` channel ID!).",
                tc("mcp_call_tool", {"server": "logs", "tool": "query_errors", "arguments": {"minutes": 15, "status_code": 500}})
                + "\n"
                + tc("mcp_call_tool", {"server": "github", "tool": "list_recent_commits", "arguments": {"repo": "acme/api", "limit": 5}})
                + "\n"
                + tc("mcp_call_tool", {"server": "slack", "tool": "list_channels", "arguments": {}}),
                {
                    "logs": {"count": 412, "top_error": "KeyError: 'currency' at src/tax.py:31"},
                    "github": [{"sha": "9f8e7d6", "message": "Switch tax lookup to payload['currency']", "time": "18m ago"}],
                    "slack": [{"id": "C09ENGALT", "name": "eng-alerts"}],
                },
            ),
            (
                "4. Exact correlation found (`412` HTTP 500s on `KeyError: 'currency'` right after commit `9f8e7d6` 18m ago). Post concise factual alert to `C09ENGALT` via `slack` MCP.",
                tc("mcp_call_tool", {
                    "server": "slack",
                    "tool": "post_message",
                    "arguments": {
                        "channel_id": "C09ENGALT",
                        "text": "Incident update: 412 HTTP 500s in last 15m (`KeyError: 'currency'` at `src/tax.py:31`). Correlates with commit `9f8e7d6` (18m ago). Recommend immediate revert or `.get('currency', 'USD')` hotfix.",
                    },
                }),
                {"status": "posted", "ts": "1764589201.000100"},
            ),
        ],
        "5. Correlated 3 MCP servers cleanly and posted verified incident summary to `#eng-alerts`.",
        "Triaged the HTTP 500 spike across `logs`, `github`, and `slack` MCP servers:\n- **Logs (`15m`)**: **412** HTTP 500 errors — `KeyError: 'currency'` at `src/tax.py:31`.\n- **Suspect Commit (`acme/api`)**: `9f8e7d6` (*\"Switch tax lookup to payload['currency']\"*, 18m ago).\n- **Slack**: Posted summary to `#eng-alerts` (`C09ENGALT`).",
    ),
    # adv-004: Full Unity 6000 Game Milestone (Skill + Unity MCP + Goal Plan + 3 Parallel Sub-Agents!)
    _build(
        "adv-004", "goals_subagents", "Full Game Capstone (Skills + Unity MCP + Parallel Sub-Agents)",
        ["Unity-6000", "MCP", "skills", "goals", "spawn_subagent"], True,
        "Goal: Build our Unity 6000 10,000-unit Swarm Simulation using Burst/Jobs (`Assets/Scripts/Swarm/`), check workspace Burst skills first, plan and parallelize across sub-agents, and verify zero Unity Console errors via `unity-editor` MCP.",
        [
            (
                "1. Check available skills AND `unity-editor` MCP tools in parallel before designing the plan.",
                tc("list_skills", {}) + "\n" + tc("mcp_list_tools", {"server": "unity-editor"}),
                {
                    "skills": [{"name": "unity6-jobs-burst", "description": "Zero-leak NativeArray disposal & BurstCompile standards"}],
                    "mcp_tools": [{"name": "get_console_logs", "input_schema": {"required": ["severity"]}}, {"name": "run_editmode_tests", "input_schema": {"required": []}}],
                },
            ),
            (
                "2. Load `unity6-jobs-burst` skill and create a 4-task Goal Plan.",
                tc("load_skill", {"name": "unity6-jobs-burst"})
                + "\n"
                + tc("create_goal_plan", {
                    "goal": "Ship Burst-compiled 10k-unit Swarm Simulation in Unity 6000",
                    "tasks": [
                        {"id": "S1", "title": "Implement Burst IJobParallelFor in SwarmStepJob.cs", "depends_on": []},
                        {"id": "S2", "title": "Implement NativeArray lifecycle manager in SwarmManager.cs", "depends_on": []},
                        {"id": "S3", "title": "Write EditMode NativeArray leak & bounds tests", "depends_on": []},
                        {"id": "S4", "title": "Verify 0 console errors & EditMode tests via unity-editor MCP", "depends_on": ["S1", "S2", "S3"]},
                    ],
                }),
                {
                    "skill": {"instructions": "1. Annotate jobs with [BurstCompile]. 2. Mark input NativeArrays [ReadOnly]. 3. Always Complete() and Dispose() all Persistent NativeArrays in OnDestroy()."},
                    "plan": "created",
                },
            ),
            (
                "3. Freeze job struct signature (`SwarmStepJob { Positions, Velocities, DeltaTime, BoundsRadius }`) and spawn 3 parallel Unity 6000 sub-agents strictly obeying the loaded `unity6-jobs-burst` skill!",
                tc("spawn_subagent", {"role": "unity6-burst-dev", "owned_files": ["Assets/Scripts/Swarm/SwarmStepJob.cs"], "task": "Implement [BurstCompile] IJobParallelFor SwarmStepJob with [ReadOnly] Velocities and Positions bounds clamping."})
                + "\n"
                + tc("spawn_subagent", {"role": "unity6-lifecycle-dev", "owned_files": ["Assets/Scripts/Swarm/SwarmManager.cs"], "task": "Implement SwarmManager allocating Persistent NativeArrays in Awake, scheduling batch size 64, completing before readback, and calling Complete()+Dispose() in OnDestroy."})
                + "\n"
                + tc("spawn_subagent", {"role": "unity6-qa-dev", "owned_files": ["Assets/Tests/EditMode/SwarmTests.cs"], "task": "Write NUnit EditMode tests verifying 10,000 agent bounds clamping and zero NativeArray leak warnings."}),
                {"sub_1": "done", "sub_2": "done", "sub_3": "done"},
            ),
            (
                "4. Mark S1–S3 done and verify via `unity-editor` MCP (`run_editmode_tests` + `get_console_logs`).",
                tc("update_task_status", {"task_id": "S1", "status": "completed"})
                + "\n"
                + tc("update_task_status", {"task_id": "S2", "status": "completed"})
                + "\n"
                + tc("update_task_status", {"task_id": "S3", "status": "completed"})
                + "\n"
                + tc("mcp_call_tool", {"server": "unity-editor", "tool": "run_editmode_tests", "arguments": {}})
                + "\n"
                + tc("mcp_call_tool", {"server": "unity-editor", "tool": "get_console_logs", "arguments": {"severity": "error"}}),
                {"tests": {"passed": 7, "failed": 0}, "console": {"errors": []}},
            ),
            (
                "5. All 7 EditMode tests passed with 0 console errors! Mark S4 completed.",
                tc("update_task_status", {"task_id": "S4", "status": "completed"}),
                {"status": "ok"},
            ),
        ],
        "6. Full Unity 6000 Burst swarm milestone delivered and verified end-to-end using Skills + Goals + 3 Parallel Sub-Agents + Unity MCP.",
        "Delivered the Unity 6000 Burst Swarm Simulation (S1–S4 completed):\n- Followed the **`unity6-jobs-burst`** skill (`[BurstCompile]`, `[ReadOnly]`, `Complete()` + `Dispose()` in `OnDestroy`).\n- Built `SwarmStepJob.cs`, `SwarmManager.cs`, and `SwarmTests.cs` concurrently via 3 parallel sub-agents.\n- Verified via **`unity-editor` MCP**: `7/7` EditMode tests passed and `0` Console errors.",
    ),
]
