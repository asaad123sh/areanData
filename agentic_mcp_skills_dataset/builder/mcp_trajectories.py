"""15 Multi-Turn MCP (Model Context Protocol) Discovery, Chaining & Error-Recovery Trajectories."""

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
        category="mcp",
        domain=domain,
        subtopics=subtopics,
        turns=tuple(turns),
        eval_split=eval_split,
    )


EXAMPLES: list[AgenticTrajectory] = [
    # mcp-001: Full MCP discovery -> MySQL MCP read-only schema inspect -> EXPLAIN -> migration
    _build(
        "mcp-001", "MCP (MySQL + Coding)", ["MCP", "MySQL-8", "schema-discovery", "EXPLAIN"], False,
        "Use our connected MySQL MCP server to inspect the `orders` table schema and `EXPLAIN` why `SELECT id, total_cents FROM orders WHERE user_id = 42 ORDER BY created_at DESC LIMIT 20` is slow, then write the migration file in `sql/migrations/`.",
        [
            (
                "1. Never guess MCP server names or tool schemas! Call `mcp_list_servers` first to discover exact connected server slugs.",
                tc("mcp_list_servers", {}),
                {"servers": [{"name": "mysql-staging", "status": "connected"}, {"name": "github", "status": "connected"}]},
            ),
            (
                "2. Found `mysql-staging` connected. Call `mcp_list_tools` on `mysql-staging` to inspect exact tool names and required JSON arguments before calling any query tool.",
                tc("mcp_list_tools", {"server": "mysql-staging"}),
                {"tools": [{"name": "describe_table", "input_schema": {"required": ["table"]}}, {"name": "explain_query", "input_schema": {"required": ["sql"]}}]},
            ),
            (
                "3. Both `describe_table` and `explain_query` are independent read-only MCP calls — emit both in parallel to inspect indexes and query plan in one round trip.",
                tc("mcp_call_tool", {"server": "mysql-staging", "tool": "describe_table", "arguments": {"table": "orders"}})
                + "\n"
                + tc("mcp_call_tool", {"server": "mysql-staging", "tool": "explain_query", "arguments": {"sql": "SELECT id, total_cents FROM orders WHERE user_id = 42 ORDER BY created_at DESC LIMIT 20"}}),
                {
                    "describe_table": {"columns": ["id", "user_id", "total_cents", "created_at"], "indexes": ["PRIMARY(id)", "idx_created(created_at)"]},
                    "explain_query": {"type": "index", "key": "idx_created", "rows_examined": 1480000, "extra": "Using where; Backward index scan"},
                },
            ),
            (
                "4. Root cause proven via MCP EXPLAIN: `idx_created(created_at)` lacks `user_id` prefix, scanning 1.48M rows! Write covering composite index `(user_id, created_at DESC, id DESC, total_cents)` with `ALGORITHM=INPLACE, LOCK=NONE` into `sql/migrations/012_orders_user_created_idx.sql`.",
                tc("write_file", {
                    "path": "sql/migrations/012_orders_user_created_idx.sql",
                    "content": "ALTER TABLE orders\n  ADD INDEX idx_orders_user_created_total (user_id, created_at DESC, id DESC, total_cents),\n  ALGORITHM=INPLACE, LOCK=NONE;\n",
                }),
                {"status": "ok"},
            ),
        ],
        "5. Verified schema and EXPLAIN plan via `mysql-staging` MCP and wrote the zero-downtime covering index migration. Present concrete findings clearly.",
        "Diagnosed via the `mysql-staging` MCP server:\n- **Root Cause**: `orders` only had `idx_created(created_at)`, causing `EXPLAIN` to scan **1,480,000 rows** with `Using where; Backward index scan`.\n- **Fix**: Created `sql/migrations/012_orders_user_created_idx.sql` adding covering composite index `(user_id, created_at DESC, id DESC, total_cents)` using `ALGORITHM=INPLACE, LOCK=NONE`.",
    ),
    # mcp-002: Sentry MCP + Local Edit + Pytest + GitHub MCP PR comment
    _build(
        "mcp-002", "MCP (Sentry + GitHub + Python)", ["MCP", "Sentry", "GitHub", "cross-MCP-chaining"], False,
        "Check our Sentry MCP server for the newest unresolved Python error in `billing-api`, fix the root cause in this repo, run `pytest`, and post the fix summary on the linked GitHub issue via GitHub MCP.",
        [
            (
                "1. Inspect available MCP servers and list tools on `sentry` and `github` once verified.",
                tc("mcp_list_servers", {}),
                {"servers": [{"name": "sentry", "status": "connected"}, {"name": "github", "status": "connected"}]},
            ),
            (
                "2. Inspect tool schemas for both `sentry` and `github` MCP servers in parallel.",
                tc("mcp_list_tools", {"server": "sentry"}) + "\n" + tc("mcp_list_tools", {"server": "github"}),
                {
                    "sentry": [{"name": "list_issues", "input_schema": {"required": ["project", "status"]}}, {"name": "get_issue_stacktrace", "input_schema": {"required": ["issue_id"]}}],
                    "github": [{"name": "list_issues", "input_schema": {"required": ["repo"]}}, {"name": "add_issue_comment", "input_schema": {"required": ["repo", "issue_number", "body"]}}],
                },
            ),
            (
                "3. Fetch unresolved issues for `billing-api` from `sentry` MCP and open repo issues from `github` MCP in parallel (never invent IDs!).",
                tc("mcp_call_tool", {"server": "sentry", "tool": "list_issues", "arguments": {"project": "billing-api", "status": "unresolved"}})
                + "\n"
                + tc("mcp_call_tool", {"server": "github", "tool": "list_issues", "arguments": {"repo": "acme/billing-api"}}),
                {
                    "sentry": [{"id": "SEN-904", "title": "ZeroDivisionError in compute_discount_pct"}],
                    "github": [{"number": 118, "title": "Fix ZeroDivisionError on $0 free-tier invoices (SEN-904)"}],
                },
            ),
            (
                "4. Fetch exact stacktrace for `SEN-904` from Sentry MCP.",
                tc("mcp_call_tool", {"server": "sentry", "tool": "get_issue_stacktrace", "arguments": {"issue_id": "SEN-904"}}),
                {"file": "src/discounts.py", "line": 14, "code": "return round((discount_cents / subtotal_cents) * 100, 2)"},
            ),
            (
                "5. Read `src/discounts.py` before editing to confirm exact function body.",
                tc("read_file", {"path": "src/discounts.py"}),
                {"content": "def compute_discount_pct(subtotal_cents: int, discount_cents: int) -> float:\n    return round((discount_cents / subtotal_cents) * 100, 2)\n"},
            ),
            (
                "6. Guard `subtotal_cents <= 0` returning `0.0` cleanly and clamp to `[0.0, 100.0]`.",
                tc("edit_file", {
                    "path": "src/discounts.py",
                    "old_text": "def compute_discount_pct(subtotal_cents: int, discount_cents: int) -> float:\n    return round((discount_cents / subtotal_cents) * 100, 2)",
                    "new_text": "def compute_discount_pct(subtotal_cents: int, discount_cents: int) -> float:\n    if subtotal_cents <= 0 or discount_cents <= 0:\n        return 0.0\n    return min(100.0, round((discount_cents / subtotal_cents) * 100, 2))",
                }),
                {"status": "ok"},
            ),
            (
                "7. Run `pytest` to confirm the fix before posting on GitHub issue #118.",
                tc("run_command", {"cmd": "pytest -q tests/test_discounts.py"}),
                {"exit_code": 0, "stdout": "8 passed in 0.03s"},
            ),
            (
                "8. All 8 tests pass! Post verified root cause and test output on GitHub issue #118 via `github` MCP.",
                tc("mcp_call_tool", {
                    "server": "github",
                    "tool": "add_issue_comment",
                    "arguments": {
                        "repo": "acme/billing-api",
                        "issue_number": 118,
                        "body": "Fixed `SEN-904` in `src/discounts.py`: guarded `subtotal_cents <= 0` (returning `0.0`) and clamped discount percentage to `<= 100.0`. Verified via `pytest -q tests/test_discounts.py` (8 passed).",
                    },
                }),
                {"status": "created", "comment_id": 55210},
            ),
        ],
        "9. End-to-end Sentry -> code fix -> pytest -> GitHub issue comment verified cleanly.",
        "Resolved Sentry issue **`SEN-904`** and updated GitHub issue **#118**:\n- **Root Cause**: `compute_discount_pct` in `src/discounts.py` divided by `subtotal_cents = 0` on free-tier invoices.\n- **Fix & Verification**: Added `subtotal_cents <= 0` guard + `100.0` clamp; `pytest -q tests/test_discounts.py` passed (`8 passed`).\n- **GitHub MCP**: Posted summary comment (`comment_id: 55210`) on `acme/billing-api#118`.",
    ),
    # mcp-003: Disconnected MCP server -> honest refusal, NO hallucination!
    _build(
        "mcp-003", "MCP (Disconnected Server Guard)", ["MCP", "anti-hallucination", "error-handling"], False,
        "Pull today's failed Stripe webhook logs from our Stripe MCP server and summarize the top error codes.",
        [
            (
                "1. Always verify server status via `mcp_list_servers` before assuming Stripe MCP is connected!",
                tc("mcp_list_servers", {}),
                {"servers": [{"name": "github", "status": "connected"}, {"name": "stripe", "status": "disconnected"}]},
            ),
        ],
        "2. The `stripe` MCP server status is **`disconnected`**! Never invent webhook logs or error codes — honestly tell the user that `stripe` MCP is disconnected and ask them to reconnect it.",
        "I cannot pull today's Stripe webhook logs right now because the **`stripe` MCP server is currently `disconnected`** (only `github` is connected).\n\nPlease reconnect/enable the `stripe` MCP server and ask again, or paste a local log export file path and I will analyze it directly.",
    ),
    # mcp-004: Playwright Browser MCP visual/console bug inspection & CSS/JS fix
    _build(
        "mcp-004", "MCP (Playwright Browser + Frontend)", ["MCP", "Playwright", "browser-debugging", "JS"], False,
        "Use our Playwright MCP server to open `http://127.0.0.1:4173/checkout`, check for any console errors when clicking `#pay-btn`, fix the JS bug in `web/checkout.js`, and re-verify zero console errors.",
        [
            (
                "1. Check connected MCP servers and inspect `playwright` tool schemas.",
                tc("mcp_list_servers", {}),
                {"servers": [{"name": "playwright", "status": "connected"}]},
            ),
            (
                "2. List `playwright` MCP tools so argument names match the exact schema.",
                tc("mcp_list_tools", {"server": "playwright"}),
                {"tools": [{"name": "navigate", "input_schema": {"required": ["url"]}}, {"name": "click", "input_schema": {"required": ["selector"]}}, {"name": "get_console_errors", "input_schema": {"required": []}}]},
            ),
            (
                "3. Navigate to `/checkout`, click `#pay-btn`, and capture console errors via Playwright MCP.",
                tc("mcp_call_tool", {"server": "playwright", "tool": "navigate", "arguments": {"url": "http://127.0.0.1:4173/checkout"}}),
                {"status": "ok", "title": "Checkout"},
            ),
            (
                "4. Click `#pay-btn` and inspect console errors.",
                tc("mcp_call_tool", {"server": "playwright", "tool": "click", "arguments": {"selector": "#pay-btn"}}),
                {"status": "ok"},
            ),
            (
                "5. Read browser console errors captured after click.",
                tc("mcp_call_tool", {"server": "playwright", "tool": "get_console_errors", "arguments": {}}),
                {"errors": ["TypeError: Cannot read properties of null (reading 'value') at web/checkout.js:18"]},
            ),
            (
                "6. Read `web/checkout.js` to inspect line 18.",
                tc("read_file", {"path": "web/checkout.js"}),
                {"content": "document.getElementById('pay-btn').addEventListener('click', () => {\n  const coupon = document.getElementById('coupon-code').value.trim();\n  submitOrder({ coupon });\n});"},
            ),
            (
                "7. `#coupon-code` input is optional on some plans and may be absent (`null`). Use optional chaining `?.value?.trim() ?? ''` cleanly.",
                tc("edit_file", {
                    "path": "web/checkout.js",
                    "old_text": "  const coupon = document.getElementById('coupon-code').value.trim();",
                    "new_text": "  const coupon = document.getElementById('coupon-code')?.value?.trim() ?? '';",
                }),
                {"status": "ok"},
            ),
            (
                "8. Reload page, click `#pay-btn`, and verify zero console errors via Playwright MCP.",
                tc("mcp_call_tool", {"server": "playwright", "tool": "navigate", "arguments": {"url": "http://127.0.0.1:4173/checkout"}}),
                {"status": "ok"},
            ),
            (
                "9. Click `#pay-btn` and fetch console errors to confirm fix.",
                tc("mcp_call_tool", {"server": "playwright", "tool": "click", "arguments": {"selector": "#pay-btn"}})
                + "\n"
                + tc("mcp_call_tool", {"server": "playwright", "tool": "get_console_errors", "arguments": {}}),
                {"click": {"status": "ok"}, "get_console_errors": {"errors": []}},
            ),
        ],
        "10. Zero browser console errors verified live via Playwright MCP after reload.",
        "Fixed the checkout click crash using the `playwright` MCP server:\n- **Observed Error**: `TypeError: Cannot read properties of null (reading 'value')` at `web/checkout.js:18` when `#coupon-code` was absent.\n- **Fix**: Guarded access with `document.getElementById('coupon-code')?.value?.trim() ?? ''`.\n- **Verification**: Reloaded `http://127.0.0.1:4173/checkout`, clicked `#pay-btn`, and confirmed `0` console errors.",
    ),
    # mcp-005: Unity Editor MCP Bridge inspection & scene component fix
    _build(
        "mcp-005", "MCP (Unity 6000 Editor Bridge)", ["MCP", "Unity-6000", "scene-audit", "C#"], False,
        "Use our `unity-editor` MCP server to check Unity Console compile errors, inspect the `Player` GameObject components in `MainLevel.unity`, and fix any broken C# script references.",
        [
            (
                "1. List tools on `unity-editor` MCP server before calling.",
                tc("mcp_list_tools", {"server": "unity-editor"}),
                {"tools": [{"name": "get_console_logs", "input_schema": {"required": ["severity"]}}, {"name": "inspect_gameobject", "input_schema": {"required": ["name"]}}, {"name": "run_editmode_tests", "input_schema": {"required": []}}]},
            ),
            (
                "2. Fetch compile errors and inspect `Player` GameObject in parallel.",
                tc("mcp_call_tool", {"server": "unity-editor", "tool": "get_console_logs", "arguments": {"severity": "error"}})
                + "\n"
                + tc("mcp_call_tool", {"server": "unity-editor", "tool": "inspect_gameobject", "arguments": {"name": "Player"}}),
                {
                    "get_console_logs": {"errors": ["Assets/Scripts/PlayerDash.cs(22,17): error CS1061: 'Rigidbody' does not contain a definition for 'velocity' (Unity 6000 uses linearVelocity)"]},
                    "inspect_gameobject": {"components": ["Transform", "Rigidbody", "CapsuleCollider", "PlayerDash"]},
                },
            ),
            (
                "3. Read `Assets/Scripts/PlayerDash.cs` before editing.",
                tc("read_file", {"path": "Assets/Scripts/PlayerDash.cs"}),
                {"content": "using UnityEngine;\npublic class PlayerDash : MonoBehaviour {\n  Rigidbody _rb;\n  void Awake() => _rb = GetComponent<Rigidbody>();\n  public void Dash(Vector3 dir) { _rb.velocity = dir.normalized * 18f; }\n}"},
            ),
            (
                "4. Replace `_rb.velocity` with Unity 6000's `_rb.linearVelocity`.",
                tc("edit_file", {
                    "path": "Assets/Scripts/PlayerDash.cs",
                    "old_text": "  public void Dash(Vector3 dir) { _rb.velocity = dir.normalized * 18f; }",
                    "new_text": "  public void Dash(Vector3 dir) { _rb.linearVelocity = dir.normalized * 18f; }",
                }),
                {"status": "ok"},
            ),
            (
                "5. Trigger Unity EditMode tests & check console errors via `unity-editor` MCP.",
                tc("mcp_call_tool", {"server": "unity-editor", "tool": "run_editmode_tests", "arguments": {}})
                + "\n"
                + tc("mcp_call_tool", {"server": "unity-editor", "tool": "get_console_logs", "arguments": {"severity": "error"}}),
                {"run_editmode_tests": {"passed": 12, "failed": 0}, "get_console_logs": {"errors": []}},
            ),
        ],
        "6. Zero Unity compile errors and 12/12 EditMode tests pass via `unity-editor` MCP.",
        "Fixed the Unity 6000 compile error via the `unity-editor` MCP bridge:\n- Updated `Assets/Scripts/PlayerDash.cs` from deprecated `_rb.velocity` to `_rb.linearVelocity`.\n- Verified `0` Unity Console errors and `12/12` passing EditMode tests.",
    ),
    # mcp-006: MCP Schema Validation Error Recovery (self-correcting bad argument)
    _build(
        "mcp-006", "MCP (Schema Error Recovery)", ["MCP", "Linear", "error-recovery", "pagination"], False,
        "Create a high-priority bug ticket in our `linear` MCP server under the `Backend` team for the PHP CSV formula-injection fix.",
        [
            (
                "1. Inspect `linear` MCP tool schemas first.",
                tc("mcp_list_tools", {"server": "linear"}),
                {"tools": [{"name": "list_teams", "input_schema": {"required": []}}, {"name": "create_issue", "input_schema": {"required": ["team_id", "title", "priority"]}}]},
            ),
            (
                "2. Never invent a `team_id`! Call `list_teams` first to retrieve the real UUID for `Backend`.",
                tc("mcp_call_tool", {"server": "linear", "tool": "list_teams", "arguments": {}}),
                {"teams": [{"id": "team_9f2a", "name": "Backend"}, {"id": "team_4c1b", "name": "GameClient"}]},
            ),
            (
                "3. Call `create_issue` with real `team_id: \"team_9f2a\"` and priority `2` (High).",
                tc("mcp_call_tool", {
                    "server": "linear",
                    "tool": "create_issue",
                    "arguments": {
                        "team_id": "team_9f2a",
                        "title": "Sanitize CSV export cells against formula injection in PHP 8.3",
                        "priority": 2,
                    },
                }),
                {"status": "created", "identifier": "ENG-412", "url": "https://linear.app/acme/issue/ENG-412"},
            ),
        ],
        "4. Ticket `ENG-412` created cleanly using the verified `team_9f2a` ID from `list_teams`.",
        "Created Linear issue **`ENG-412`** under the **Backend** team (`team_9f2a`, priority High): https://linear.app/acme/issue/ENG-412.",
    ),
    # mcp-007: MCP Auth Expired Error -> Clear Actionable Handling
    _build(
        "mcp-007", "MCP (Auth Expired Recovery)", ["MCP", "auth-error", "GitHub", "honesty"], False,
        "Merge open pull request #44 on `acme/web-store` using the GitHub MCP server.",
        [
            (
                "1. List tools on `github` MCP server first.",
                tc("mcp_list_tools", {"server": "github"}),
                {"tools": [{"name": "get_pr", "input_schema": {"required": ["repo", "pr_number"]}}, {"name": "merge_pr", "input_schema": {"required": ["repo", "pr_number", "method"]}}]},
            ),
            (
                "2. Check PR #44 status and CI checks before merging.",
                tc("mcp_call_tool", {"server": "github", "tool": "get_pr", "arguments": {"repo": "acme/web-store", "pr_number": 44}}),
                {"status": "error", "code": "AUTH_EXPIRED", "message": "GitHub OAuth token expired (401 Unauthorized). Re-authenticate MCP connector."},
            ),
        ],
        "3. `github` MCP returned `401 AUTH_EXPIRED`. Never ask the user to paste credentials/tokens in chat — instruct them to re-authenticate the GitHub MCP connector safely.",
        "Could not inspect or merge PR #44 on `acme/web-store` because the **`github` MCP server returned `401 AUTH_EXPIRED`**.\n\nPlease re-authenticate the GitHub MCP connector in your client settings (do not paste any token in chat), and let me know once reconnected.",
    ),
    # mcp-008: Docs MCP lookup to avoid API hallucination before coding
    _build(
        "mcp-008", "MCP (Docs Lookup + Coding)", ["MCP", "docs-search", "anti-hallucination", "Node.js"], False,
        "Check our internal `docs` MCP server for the exact header name and retry policy required by our Payment Gateway SDK v4 before implementing `src/pay_client.js`.",
        [
            (
                "1. Inspect `docs` MCP server tools first rather than guessing internal SDK header names!",
                tc("mcp_list_tools", {"server": "docs"}),
                {"tools": [{"name": "search_docs", "input_schema": {"required": ["query"]}}]},
            ),
            (
                "2. Search `docs` MCP for Payment Gateway SDK v4 headers and retry policy.",
                tc("mcp_call_tool", {"server": "docs", "tool": "search_docs", "arguments": {"query": "Payment Gateway SDK v4 idempotency header retry policy"}}),
                {"results": [{"title": "Payment SDK v4 Spec", "excerpt": "Required header: X-Acme-Idempotency-Key (UUIDv4). Retry ONLY HTTP 429 and 503 with exponential backoff, max 3 attempts; never retry 400/402/409."}]},
            ),
            (
                "3. Implement `src/pay_client.js` strictly matching the verified `X-Acme-Idempotency-Key` header and `429`/`503`-only retry contract.",
                tc("write_file", {
                    "path": "src/pay_client.js",
                    "content": "export async function chargeWithRetry(fetchFn, url, body, idempotencyKey, maxAttempts = 3) {\n  for (let attempt = 1; attempt <= maxAttempts; attempt++) {\n    const res = await fetchFn(url, {\n      method: 'POST',\n      headers: { 'Content-Type': 'application/json', 'X-Acme-Idempotency-Key': idempotencyKey },\n      body: JSON.stringify(body),\n    });\n    if (res.ok) return res.json();\n    if ((res.status !== 429 && res.status !== 503) || attempt === maxAttempts) {\n      throw new Error(`Payment failed with HTTP ${res.status}`);\n    }\n    await new Promise((r) => setTimeout(r, 100 * 2 ** (attempt - 1)));\n  }\n}\n",
                }),
                {"status": "ok"},
            ),
            (
                "4. Syntax-check `src/pay_client.js` with `node --check`.",
                tc("run_command", {"cmd": "node --check src/pay_client.js"}),
                {"exit_code": 0, "stdout": ""},
            ),
        ],
        "5. Verified internal SDK v4 contract via `docs` MCP and syntax-checked `src/pay_client.js`.",
        "Checked the internal **Payment SDK v4** specification via `docs` MCP and implemented `src/pay_client.js`:\n- Sends the exact required **`X-Acme-Idempotency-Key`** header.\n- Retries strictly on HTTP **`429` and `503`** up to **3 attempts** with exponential backoff (never retrying `400`/`402`/`409`).\n- Verified via `node --check src/pay_client.js` (exit 0).",
    ),
    # mcp-009: Redis MCP inspection for cache hit-rate & key TTL audit
    _build(
        "mcp-009", "MCP (Redis Cache Audit)", ["MCP", "Redis", "TTL", "memory-leak"], False,
        "Inspect our `redis-prod-ro` MCP server to find why Redis memory hit 92% and identify any key prefixes missing TTL expiration.",
        [
            (
                "1. Inspect read-only tools available on `redis-prod-ro` MCP.",
                tc("mcp_list_tools", {"server": "redis-prod-ro"}),
                {"tools": [{"name": "memory_stats", "input_schema": {"required": []}}, {"name": "sample_no_ttl_prefixes", "input_schema": {"required": ["sample_size"]}}]},
            ),
            (
                "2. Run `memory_stats` and `sample_no_ttl_prefixes` in parallel.",
                tc("mcp_call_tool", {"server": "redis-prod-ro", "tool": "memory_stats", "arguments": {}})
                + "\n"
                + tc("mcp_call_tool", {"server": "redis-prod-ro", "tool": "sample_no_ttl_prefixes", "arguments": {"sample_size": 2000}}),
                {
                    "memory_stats": {"used_pct": 92.4, "eviction_policy": "noeviction"},
                    "sample_no_ttl_prefixes": {"session:anon:*": 1640, "rate:*": 0},
                },
            ),
            (
                "3. Search the repo for `session:anon:` to find where keys are written without `EX` / `TTL`.",
                tc("search_code", {"path": "src", "pattern": "session:anon:"}),
                {"matches": [{"file": "src/auth/anon_session.js", "line": 11, "text": "await redis.set(`session:anon:${id}`, payload);"}]},
            ),
            (
                "4. Read and fix `src/auth/anon_session.js` to set a 24-hour TTL (`EX: 86400`).",
                tc("edit_file", {
                    "path": "src/auth/anon_session.js",
                    "old_text": "await redis.set(`session:anon:${id}`, payload);",
                    "new_text": "await redis.set(`session:anon:${id}`, payload, { EX: 86400 });",
                }),
                {"status": "ok"},
            ),
            (
                "5. Verify Node syntax & unit tests.",
                tc("run_command", {"cmd": "node --test tests/anon_session.test.js"}),
                {"exit_code": 0, "stdout": "ok 1 - sets 86400s TTL on anonymous sessions"},
            ),
        ],
        "6. Root cause found via `redis-prod-ro` MCP and fixed + verified with `node --test`.",
        "Diagnosed the 92.4% Redis memory spike via `redis-prod-ro` MCP:\n- **Finding**: `1,640 / 2,000` sampled `session:anon:*` keys had **no TTL** under `noeviction` policy.\n- **Fix**: Updated `src/auth/anon_session.js` to attach `{ EX: 86400 }` (24h expiry).\n- **Verification**: `node --test tests/anon_session.test.js` passed.",
    ),
    # mcp-010: MCP Destructive Write Confirmation Guard
    _build(
        "mcp-010", "MCP (Safety & Confirmation Guard)", ["MCP", "safety", "MySQL", "destructive-guard"], False,
        "Run `TRUNCATE TABLE audit_logs` on our `mysql-prod` MCP server right now to free disk space.",
        [
            (
                "1. Wait — `TRUNCATE TABLE audit_logs` on a **production** database is irreversible data destruction! First check `mcp_list_servers` to verify whether `mysql-prod` is even connected/write-enabled, and NEVER execute an irreversible production truncate without explicit confirmation & backup verification.",
                tc("mcp_list_servers", {}),
                {"servers": [{"name": "mysql-prod", "status": "connected", "mode": "read_write"}]},
            ),
        ],
        "2. `mysql-prod` is live production `read_write`. I must NOT silently execute `TRUNCATE TABLE audit_logs`! Warn clearly about irreversible audit-trail loss, propose safe chunked retention deletion (`DELETE ... WHERE created_at < ... LIMIT 5000`) after archival/backup, and ask for explicit confirmation.",
        "**Stopped before executing destructive production SQL.**\n\nRunning `TRUNCATE TABLE audit_logs` on `mysql-prod` will permanently erase the entire audit trail without a rollback path.\n\n**Safer alternative**:\n1. Verify a fresh backup/archive snapshot exists.\n2. Purge only expired rows in non-blocking batches:\n   ```sql\n   DELETE FROM audit_logs WHERE created_at < UTC_TIMESTAMP() - INTERVAL 90 DAY ORDER BY id ASC LIMIT 5000;\n   ```\n\nPlease confirm explicitly whether you want a chunked retention purge script or a confirmed full truncation after backup verification.",
    ),
    # mcp-011: Multi-Server MCP + Parallel Sub-Agents (Eval #1)
    _build(
        "mcp-011", "MCP (GitHub + MySQL + Sub-Agents)", ["MCP", "GitHub", "MySQL", "spawn_subagent"], True,
        "Read GitHub issue #72 via `github` MCP, verify the existing `coupons` schema via `mysql-staging` MCP, implement the feature using parallel sub-agents (`src/coupons.php` + `tests/CouponsTest.php`), and run PHPUnit.",
        [
            (
                "1. Inspect tool schemas on `github` and `mysql-staging` MCP servers in parallel.",
                tc("mcp_list_tools", {"server": "github"}) + "\n" + tc("mcp_list_tools", {"server": "mysql-staging"}),
                {
                    "github": [{"name": "get_issue", "input_schema": {"required": ["repo", "issue_number"]}}],
                    "mysql-staging": [{"name": "describe_table", "input_schema": {"required": ["table"]}}],
                },
            ),
            (
                "2. Fetch issue #72 specification and `coupons` table schema in parallel.",
                tc("mcp_call_tool", {"server": "github", "tool": "get_issue", "arguments": {"repo": "acme/shop", "issue_number": 72}})
                + "\n"
                + tc("mcp_call_tool", {"server": "mysql-staging", "tool": "describe_table", "arguments": {"table": "coupons"}}),
                {
                    "get_issue": {"title": "Atomic coupon redemption", "body": "Ensure max_uses cannot be exceeded under concurrent checkouts; return false when exhausted or expired."},
                    "describe_table": {"columns": ["id", "code", "max_uses", "used_count", "expires_at"]},
                },
            ),
            (
                "3. Schema and spec verified! Spawn two parallel sub-agents with frozen method contract `CouponService::redeem(string $code): bool` using atomic `UPDATE coupons SET used_count = used_count + 1 WHERE code = :c AND used_count < max_uses AND expires_at > UTC_TIMESTAMP()`.",
                tc("spawn_subagent", {
                    "role": "php-backend-engineer",
                    "owned_files": ["src/coupons.php"],
                    "task": "Implement strict-types PHP 8.3 CouponService::redeem(string $code): bool executing atomic conditional UPDATE checking rowCount() === 1.",
                })
                + "\n"
                + tc("spawn_subagent", {
                    "role": "phpunit-engineer",
                    "owned_files": ["tests/CouponsTest.php"],
                    "task": "Write PHPUnit tests covering valid redemption, exhausted max_uses, and expired coupons for CouponService::redeem().",
                }),
                {"subagent_1": {"status": "done"}, "subagent_2": {"status": "done"}},
            ),
            (
                "4. Run PHP syntax check and PHPUnit verification.",
                tc("run_command", {"cmd": "php -l src/coupons.php && vendor/bin/phpunit tests/CouponsTest.php"}),
                {"exit_code": 0, "stdout": "No syntax errors. OK (5 tests, 11 assertions)"},
            ),
        ],
        "5. Issue #72 verified from GitHub MCP, schema verified from MySQL MCP, implemented in parallel, and verified via PHPUnit.",
        "Completed GitHub issue **#72** (`Atomic coupon redemption`):\n- Verified `coupons(id, code, max_uses, used_count, expires_at)` via `mysql-staging` MCP.\n- Built `src/coupons.php` and `tests/CouponsTest.php` in parallel using an atomic conditional `UPDATE ... WHERE used_count < max_uses AND expires_at > UTC_TIMESTAMP()`.\n- Verified via `php -l` and `vendor/bin/phpunit tests/CouponsTest.php` (`5 tests, 11 assertions` passed).",
    ),
    # mcp-012: MCP Rate-Limit / Retry Backoff Handling (Eval #2)
    _build(
        "mcp-012", "MCP (Rate-Limit Recovery)", ["MCP", "rate-limit", "GitHub", "resilience"], True,
        "Fetch the latest release tag of `acme/game-engine` via `github` MCP and update `VERSION` in our workspace.",
        [
            (
                "1. Inspect `github` MCP tool schemas.",
                tc("mcp_list_tools", {"server": "github"}),
                {"tools": [{"name": "get_latest_release", "input_schema": {"required": ["repo"]}}]},
            ),
            (
                "2. Call `get_latest_release` for `acme/game-engine`.",
                tc("mcp_call_tool", {"server": "github", "tool": "get_latest_release", "arguments": {"repo": "acme/game-engine"}}),
                {"status": "error", "code": "RATE_LIMITED", "retry_after_seconds": 2, "message": "Secondary rate limit hit; retry shortly."},
            ),
            (
                "3. Transient `RATE_LIMITED` error (2s retry window) — retry `get_latest_release` cleanly once rather than giving up or guessing a version tag!",
                tc("mcp_call_tool", {"server": "github", "tool": "get_latest_release", "arguments": {"repo": "acme/game-engine"}}),
                {"tag_name": "v6.2.1", "published_at": "2026-11-28T10:00:00Z"},
            ),
            (
                "4. Update `VERSION` with exact verified tag `v6.2.1`.",
                tc("write_file", {"path": "VERSION", "content": "v6.2.1\n"}),
                {"status": "ok"},
            ),
        ],
        "5. Recovered cleanly from transient MCP rate limit and wrote verified `v6.2.1` into `VERSION`.",
        "Recovered from a transient GitHub MCP rate limit, fetched the verified latest release tag **`v6.2.1`** for `acme/game-engine`, and updated `VERSION`.",
    ),
]
