"""Autonomous Coding Agents, Multi-Agent Systems & Sub-Agent Orchestration Examples."""

from builder.schema import CodingExample

EXAMPLES: list[CodingExample] = [
    CodingExample(
        id="agent-001",
        domain="Agentic & Multi-Agent (Python)",
        task_type="agentic_orchestration",
        difficulty="master",
        subtopics=["multi-agent", "sub-agent", "DAG-scheduler", "asyncio", "timeouts", "isolation"],
        user_prompt=(
            "Implement a production-grade Python 3.11+ `asyncio` Multi-Agent Orchestrator that "
            "spawns specialized sub-agents across a dependency DAG (running independent sub-agents "
            "in parallel up to `max_concurrency`), enforces disjoint write-file ownership before "
            "launching a single agent, applies per-sub-agent timeouts and bounded retries, passes "
            "upstream handoff artifacts to downstream agents, and cancels safely on fatal errors."
        ),
        thinking=r"""1. Deconstruct Multi-Agent DAG Orchestration Failure Modes:
Naive multi-agent code just does `asyncio.gather(*all_agents)` which causes catastrophic failures:
- **Failure 1: File-Write Race Conditions!**
  Two parallel sub-agents both edit `src/app.py` simultaneously -> second writer silently destroys first agent's work!
  Fix: Validate **disjoint `owned_files` sets** among all tasks that can run concurrently (or across the whole plan!) BEFORE starting execution!
- **Failure 2: Dependency Cycles or Missing Dependencies!**
  If Agent A depends on Agent B and Agent B depends on Agent A, a naive scheduler deadlocks forever!
  Fix: Run **Kahn's topological sort / cycle detection** up front! Reject cyclic or broken DAGs immediately with a clear `PlanValidationError`!
- **Failure 3: Runaway Sub-Agent Hanging Forever or Starving Rate Limits!**
  Fix: Enforce `asyncio.Semaphore(max_concurrency)` AND wrap every sub-agent call in `asyncio.wait_for(..., timeout=task.timeout_sec)` with bounded retries (`max_retries`)!
- **Failure 4: Downstream Agents Running Even Though an Upstream Dependency Failed!**
  Fix: Track completed vs failed task IDs; if a required dependency failed, mark downstream tasks as `SKIPPED` cleanly (never feeding corrupt/missing upstream contracts into a downstream coder agent!).
- **Failure 5: Unbounded Context Bloat!**
  Pass ONLY compact, structured `SubAgentArtifact` summaries + declared upstream outputs (`upstream_outputs[dep_id]`) to each sub-agent rather than dumping the entire conversation history of every sibling!

2. Verify Python 3.11+ Syntax (`ast.parse()`):
- Clean `from __future__ import annotations`, `asyncio`, `dataclasses`, `enum`, `typing.Awaitable`, `typing.Callable`, zero external deps.""",
        answer=r'''A reliable multi-agent orchestrator validates **DAG acyclicity** and **disjoint file ownership** *before* spawning any sub-agent, runs ready sub-agents concurrently under a semaphore, isolates each sub-agent's context to declared upstream handoffs, and enforces strict per-agent timeouts.

```python
from __future__ import annotations

import asyncio
from collections import deque
from dataclasses import dataclass, field
from enum import Enum
from typing import Awaitable, Callable


class PlanValidationError(ValueError):
    """Raised when a multi-agent DAG has cycles, missing deps, or overlapping file ownership."""


class TaskStatus(str, Enum):
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass(frozen=True, slots=True)
class SubAgentTask:
    task_id: str
    role: str
    objective: str
    owned_files: frozenset[str] = field(default_factory=frozenset)
    depends_on: tuple[str, ...] = ()
    timeout_sec: float = 120.0
    max_retries: int = 1


@dataclass(frozen=True, slots=True)
class SubAgentResult:
    task_id: str
    status: TaskStatus
    summary: str
    modified_files: tuple[str, ...] = ()
    artifacts: dict[str, str] = field(default_factory=dict)
    error: str | None = None


# Runner signature: receives the task + ONLY its declared upstream dependency results
SubAgentRunner = Callable[
    [SubAgentTask, dict[str, SubAgentResult]],
    Awaitable[SubAgentResult],
]


class MultiAgentOrchestrator:
    def __init__(self, runner: SubAgentRunner, *, max_concurrency: int = 4) -> None:
        if max_concurrency < 1:
            raise ValueError("max_concurrency must be >= 1")
        self._runner = runner
        self._sem = asyncio.Semaphore(max_concurrency)

    @staticmethod
    def validate_plan(tasks: list[SubAgentTask]) -> dict[str, SubAgentTask]:
        by_id: dict[str, SubAgentTask] = {}
        for t in tasks:
            if t.task_id in by_id:
                raise PlanValidationError(f"Duplicate task_id: {t.task_id}")
            by_id[t.task_id] = t

        # 1. Verify all dependencies exist & build in-degree table for cycle check
        in_degree: dict[str, int] = {tid: 0 for tid in by_id}
        dependents: dict[str, list[str]] = {tid: [] for tid in by_id}

        for t in tasks:
            for dep in t.depends_on:
                if dep not in by_id:
                    raise PlanValidationError(f"Task '{t.task_id}' depends on unknown task '{dep}'")
                in_degree[t.task_id] += 1
                dependents[dep].append(t.task_id)

        # 2. Kahn's topological sort to prove DAG has zero cycles
        queue = deque(tid for tid, deg in in_degree.items() if deg == 0)
        visited = 0
        while queue:
            curr = queue.popleft()
            visited += 1
            for nxt in dependents[curr]:
                in_degree[nxt] -= 1
                if in_degree[nxt] == 0:
                    queue.append(nxt)

        if visited != len(by_id):
            raise PlanValidationError("Dependency cycle detected in sub-agent plan")

        # 3. Precompute reachability so concurrent tasks cannot claim overlapping write files
        ancestors: dict[str, set[str]] = {}

        def get_ancestors(tid: str) -> set[str]:
            if tid not in ancestors:
                acc: set[str] = set()
                for dep in by_id[tid].depends_on:
                    acc.add(dep)
                    acc.update(get_ancestors(dep))
                ancestors[tid] = acc
            return ancestors[tid]

        task_list = list(by_id.values())
        for i in range(len(task_list)):
            for j in range(i + 1, len(task_list)):
                a, b = task_list[i], task_list[j]
                ordered = (a.task_id in get_ancestors(b.task_id)) or (b.task_id in get_ancestors(a.task_id))
                if not ordered:
                    overlap = a.owned_files & b.owned_files
                    if overlap:
                        raise PlanValidationError(
                            f"Parallel sub-agents '{a.task_id}' and '{b.task_id}' "
                            f"both own files: {sorted(overlap)}"
                        )

        return by_id

    async def _run_with_policy(
        self,
        task: SubAgentTask,
        upstream: dict[str, SubAgentResult],
    ) -> SubAgentResult:
        last_err = "unknown error"
        for attempt in range(task.max_retries + 1):
            try:
                async with self._sem:
                    result = await asyncio.wait_for(
                        self._runner(task, upstream),
                        timeout=task.timeout_sec,
                    )
                # Enforce ownership contract at runtime too
                unauthorized = set(result.modified_files) - set(task.owned_files)
                if unauthorized:
                    return SubAgentResult(
                        task_id=task.task_id,
                        status=TaskStatus.FAILED,
                        summary="Ownership violation",
                        error=f"Modified unowned files: {sorted(unauthorized)}",
                    )
                if result.status == TaskStatus.COMPLETED:
                    return result
                last_err = result.error or "Sub-agent returned non-completed status"
            except asyncio.TimeoutError:
                last_err = f"Timed out after {task.timeout_sec}s (attempt {attempt + 1})"
            except Exception as exc:
                last_err = f"{type(exc).__name__}: {exc}"

            if attempt < task.max_retries:
                await asyncio.sleep(min(2.0 * (attempt + 1), 5.0))

        return SubAgentResult(
            task_id=task.task_id,
            status=TaskStatus.FAILED,
            summary="Sub-agent exhausted retries",
            error=last_err,
        )

    async def run(self, tasks: list[SubAgentTask]) -> dict[str, SubAgentResult]:
        by_id = self.validate_plan(tasks)
        results: dict[str, SubAgentResult] = {}
        remaining = set(by_id.keys())
        in_flight: dict[asyncio.Task[SubAgentResult], str] = {}

        while remaining or in_flight:
            # Schedule every task whose dependencies have all resolved
            newly_ready: list[SubAgentTask] = []
            for tid in list(remaining):
                task = by_id[tid]
                if all(dep in results for dep in task.depends_on):
                    remaining.remove(tid)
                    failed_deps = [
                        dep for dep in task.depends_on
                        if results[dep].status != TaskStatus.COMPLETED
                    ]
                    if failed_deps:
                        results[tid] = SubAgentResult(
                            task_id=tid,
                            status=TaskStatus.SKIPPED,
                            summary="Skipped due to failed upstream dependencies",
                            error=f"Blocked by: {', '.join(failed_deps)}",
                        )
                    else:
                        newly_ready.append(task)

            for task in newly_ready:
                upstream = {dep: results[dep] for dep in task.depends_on}
                coro = self._run_with_policy(task, upstream)
                in_flight[asyncio.create_task(coro)] = task.task_id

            if not in_flight:
                continue

            done, _ = await asyncio.wait(in_flight.keys(), return_when=asyncio.FIRST_COMPLETED)
            for finished in done:
                tid = in_flight.pop(finished)
                results[tid] = finished.result()

        return results
```

### Why This Scales to Complex Software Projects
1. **Zero merge/overwrite races**: Concurrent sub-agents are mathematically verified to own disjoint file sets.
2. **Wave parallelism**: As soon as a foundation task (e.g., `contracts`) finishes, all unblocked sub-agents (`backend`, `frontend`, `game_ai`) launch immediately without waiting for unrelated branches.
3. **Runtime ownership guardrail**: If a sub-agent edits a file outside its declared `owned_files`, the orchestrator flags it immediately instead of silently letting drift corrupt another agent's work.''',
    ),
    CodingExample(
        id="agent-002",
        domain="Agentic & Multi-Agent (Node.js)",
        task_type="agentic_orchestration",
        difficulty="master",
        subtopics=["Node.js", "coding-agent", "tool-sandbox", "path-jail", "execFile", "security"],
        user_prompt=(
            "Build a secure Node.js ESM tool-execution runtime for an autonomous coding agent "
            "providing `read_file`, `write_file`, `list_files`, and `run_command` tools. Prevent "
            "directory traversal and symlink escapes outside the workspace root, avoid shell "
            "injection by using `execFile` with an explicit command allowlist, enforce output/time "
            "limits, and return structured JSON tool results."
        ),
        thinking=r"""1. Deconstruct Coding-Agent Tool Runtime Security & Reliability Traps:
Autonomous coding agents process untrusted repo files and third-party READMEs (prompt injection risk!). The tool runtime MUST enforce hard OS-level boundaries:
- **Trap 1: Naive `path.resolve(root, rel)` Bypassed by Symlinks OR Prefix Collision!**
  - Prefix collision bug: If `root = '/workspace/app'` and target is `'/workspace/app-secret/key'`, `target.startsWith(root)` is TRUE! Must check `target === root || target.startsWith(root + path.sep)`!
  - Symlink escape bug: A repo can contain a symlink `docs/link -> /etc/passwd`. `path.resolve` thinks it's inside `/workspace/app`, while `fs.readFile` follows the symlink outside!
  - Fix: Resolve realpath of existing target (or nearest existing parent directory when creating a new file!) and verify it stays strictly inside `realRoot`!
- **Trap 2: Shell Injection via `exec("npm test " + args)`!**
  Fix: Use `execFile(cmd, args, { shell: false })` with an explicit allowlist of safe executable names (`node`, `npm`, `python3`, `pytest`, `git`, `rg`, `tsc`) AND forbid destructive/escape flags if desired!
- **Trap 3: Infinite Command Hanging or 500MB Log Output Blowing Up Agent Context!**
  Fix: Enforce strict `timeout` (e.g., 30s) + `maxBuffer` + truncate stdout/stderr cleanly to head+tail before returning to the LLM!
- **Trap 4: Atomic File Writes!**
  Write to a temp file in the same directory and `fs.rename()` so a crash never leaves a half-written source file!

2. Verify Node.js ESM Syntax (`node --check`):
- Pure built-in `node:fs/promises`, `node:path`, `node:child_process`, `node:crypto`, zero external packages.""",
        answer=r"""A coding agent's tool harness is a security boundary: untrusted repository files can attempt prompt injection, symlink escapes, or runaway commands. Below is a hardened Node.js ESM tool runtime using **realpath containment**, **atomic writes**, **`shell: false` allowlisted `execFile`**, and **bounded output truncation**.

```js
import fs from 'node:fs/promises';
import path from 'node:path';
import { execFile } from 'node:child_process';
import { randomBytes } from 'node:crypto';
import { promisify } from 'node:util';

const execFileAsync = promisify(execFile);

const DEFAULT_ALLOWED_COMMANDS = new Set([
  'node',
  'npm',
  'npx',
  'python3',
  'pytest',
  'git',
  'rg',
  'gcc',
  'g++',
  'dotnet',
]);

function truncateOutput(text, maxChars = 12_000) {
  if (text.length <= maxChars) return text;
  const half = Math.floor(maxChars / 2);
  return `${text.slice(0, half)}\n...[truncated ${text.length - maxChars} chars]...\n${text.slice(-half)}`;
}

export class SandboxedAgentRuntime {
  #workspaceRealRoot;
  #allowedCommands;
  #maxFileBytes;

  constructor(workspaceRealRoot, { allowedCommands = DEFAULT_ALLOWED_COMMANDS, maxFileBytes = 512 * 1024 } = {}) {
    this.#workspaceRealRoot = workspaceRealRoot;
    this.#allowedCommands = new Set(allowedCommands);
    this.#maxFileBytes = maxFileBytes;
  }

  static async create(workspaceDir, options = {}) {
    const realRoot = await fs.realpath(path.resolve(workspaceDir));
    return new SandboxedAgentRuntime(realRoot, options);
  }

  #assertInsideRoot(realCandidate) {
    const inside =
      realCandidate === this.#workspaceRealRoot ||
      realCandidate.startsWith(this.#workspaceRealRoot + path.sep);
    if (!inside) {
      throw new Error(`Path escapes workspace root: ${realCandidate}`);
    }
  }

  /**
   * Resolves a user/agent path and verifies even symlinks cannot escape the workspace root.
   */
  async #resolveSafePath(relPath, { mustExist = true } = {}) {
    if (typeof relPath !== 'string' || relPath.length === 0 || relPath.includes('\0')) {
      throw new Error('Invalid relative path');
    }

    const candidate = path.resolve(this.#workspaceRealRoot, relPath);
    this.#assertInsideRoot(candidate);

    if (mustExist) {
      const realTarget = await fs.realpath(candidate);
      this.#assertInsideRoot(realTarget);
      return realTarget;
    }

    // For new files, validate the deepest existing ancestor's realpath against symlink escapes
    let ancestor = path.dirname(candidate);
    while (true) {
      try {
        const realAncestor = await fs.realpath(ancestor);
        this.#assertInsideRoot(realAncestor);
        const relRemainder = path.relative(ancestor, candidate);
        const finalPath = path.join(realAncestor, relRemainder);
        this.#assertInsideRoot(finalPath);
        return finalPath;
      } catch (err) {
        if (err?.code !== 'ENOENT') throw err;
        const parent = path.dirname(ancestor);
        if (parent === ancestor) throw new Error('Cannot resolve workspace ancestor');
        ancestor = parent;
      }
    }
  }

  async executeTool(toolName, args = {}) {
    try {
      switch (toolName) {
        case 'read_file':
          return { ok: true, data: await this.#readFile(args) };
        case 'write_file':
          return { ok: true, data: await this.#writeFile(args) };
        case 'run_command':
          return { ok: true, data: await this.#runCommand(args) };
        default:
          return { ok: false, error: `Unknown tool: ${toolName}` };
      }
    } catch (err) {
      return { ok: false, error: err?.message ?? String(err) };
    }
  }

  async #readFile({ path: relPath, startLine = 1, maxLines = 300 }) {
    const safePath = await this.#resolveSafePath(relPath, { mustExist: true });
    const stat = await fs.stat(safePath);
    if (!stat.isFile()) throw new Error('Target is not a regular file');
    if (stat.size > this.#maxFileBytes) {
      throw new Error(`File exceeds ${this.#maxFileBytes} bytes; read a narrower slice or inspect metadata.`);
    }

    const content = await fs.readFile(safePath, 'utf8');
    const lines = content.split('\n');
    const startIdx = Math.max(0, Number(startLine) - 1);
    const count = Math.max(1, Math.min(Number(maxLines) || 300, 1000));
    return {
      path: path.relative(this.#workspaceRealRoot, safePath),
      totalLines: lines.length,
      startLine: startIdx + 1,
      content: lines.slice(startIdx, startIdx + count).join('\n'),
    };
  }

  async #writeFile({ path: relPath, content }) {
    if (typeof content !== 'string') throw new Error('content must be a string');
    if (Buffer.byteLength(content, 'utf8') > this.#maxFileBytes) {
      throw new Error(`Write exceeds ${this.#maxFileBytes} byte safety limit`);
    }

    const safePath = await this.#resolveSafePath(relPath, { mustExist: false });
    await fs.mkdir(path.dirname(safePath), { recursive: true });

    // Atomic write via temp sibling + rename prevents torn source files on crash
    const tmpPath = `${safePath}.tmp-${randomBytes(6).toString('hex')}`;
    try {
      await fs.writeFile(tmpPath, content, 'utf8');
      await fs.rename(tmpPath, safePath);
    } catch (err) {
      await fs.rm(tmpPath, { force: true }).catch(() => {});
      throw err;
    }

    return {
      path: path.relative(this.#workspaceRealRoot, safePath),
      bytesWritten: Buffer.byteLength(content, 'utf8'),
    };
  }

  async #runCommand({ cmd, args = [], cwd = '.', timeoutMs = 30_000 }) {
    if (typeof cmd !== 'string' || !this.#allowedCommands.has(cmd)) {
      throw new Error(`Command not in allowlist: ${String(cmd)}`);
    }
    if (!Array.isArray(args) || !args.every((a) => typeof a === 'string')) {
      throw new Error('args must be an array of strings');
    }

    const safeCwd = await this.#resolveSafePath(cwd, { mustExist: true });
    const boundedTimeout = Math.max(1_000, Math.min(Number(timeoutMs) || 30_000, 120_000));

    try {
      const { stdout, stderr } = await execFileAsync(cmd, args, {
        cwd: safeCwd,
        shell: false, // Prevents shell metacharacter injection (; && | $())
        timeout: boundedTimeout,
        maxBuffer: 2 * 1024 * 1024,
        env: {
          PATH: process.env.PATH,
          HOME: process.env.HOME,
          NODE_ENV: 'development',
        },
      });
      return {
        exitCode: 0,
        stdout: truncateOutput(stdout),
        stderr: truncateOutput(stderr),
      };
    } catch (err) {
      return {
        exitCode: typeof err.code === 'number' ? err.code : 1,
        timedOut: Boolean(err.killed),
        stdout: truncateOutput(String(err.stdout ?? '')),
        stderr: truncateOutput(String(err.stderr ?? err.message)),
      };
    }
  }
}
```""",
    ),
    CodingExample(
        id="agent-003",
        domain="Agentic & Multi-Agent (Full Website Trajectory)",
        task_type="agentic_orchestration",
        difficulty="master",
        subtopics=["multi-agent-planning", "sub-agent-delegation", "full-website", "contract-first", "verification"],
        user_prompt=(
            "You are the Lead Coding Agent inside an IDE agent harness with sub-agent spawning "
            "capabilities. The user asks: 'Build a complete, responsive SaaS invoicing web app "
            "(HTML/CSS/JS frontend + Node.js API + MySQL 8 schema) and verify everything runs "
            "without errors.' Show your exact end-to-end multi-agent execution plan: shared "
            "contracts, parallel sub-agent dispatch briefs with non-overlapping file ownership, "
            "integration checks, and final verification commands."
        ),
        thinking=r"""1. Reason as an Elite Lead Coding Agent Coordinating Sub-Agents:
The #1 reason multi-agent software builds fail is **missing contracts before parallel fan-out**!
If Frontend Sub-Agent guesses `POST /api/invoice` returning `{ total: 19.99 }` while Backend Sub-Agent implements `POST /api/invoices` returning `{ totalCents: 1999 }`, integration blows up!
Let's model the exact gold-standard **Contract-First Wave Execution** workflow:
- **Wave 0 (Lead Agent — Discovery & Contract Freezing)**:
  - Inspect workspace files (`ls`, `package.json`, existing configs) BEFORE writing anything.
  - Author & freeze `docs/CONTRACT.md` + `shared/schema.json` defining exact HTTP routes, JSON payloads (integer cents!), status codes, error shape (`{ error, code }`), CSS design token names, and file-ownership map.
- **Wave 1 (Parallel Sub-Agent Fan-Out — Strictly Disjoint File Ownership)**:
  - **Sub-Agent A (`db-backend-agent`)**: Owns `migrations/001_invoices.sql`, `server/db.js`, `server/invoices-router.js`, `server/index.js`. Implements parameterized MySQL queries, atomic invoice creation + line-item totals recomputed server-side, health endpoint, and clean shutdown.
  - **Sub-Agent B (`frontend-ui-agent`)**: Owns `public/index.html`, `public/styles.css`, `public/app.js`. Builds semantic responsive UI, integer-cent formatter, accessible invoice creation form + live filter list consuming the EXACT frozen contract from `docs/CONTRACT.md`, zero `innerHTML`, strict CSP!
  - **Sub-Agent C (`qa-test-agent`)**: Owns `tests/api.test.js`, `tests/smoke.mjs`. Writes automated contract tests (valid invoice, invalid negative quantity -> 422, missing invoice -> 404, SQLi attempt rejected, CSP headers present).
- **Wave 2 (Lead Agent — Integration, Verification & Self-Healing)**:
  - Verify zero unowned file edits (`git status --short`).
  - Run `node --check server/*.js public/*.js tests/*.js`.
  - Boot the server against test DB / mock pool, run `node --test tests/*.test.js`, curl health & CRUD endpoints, fix any mismatch in a targeted patch, re-verify until 100% green, then summarize concisely with concrete evidence!

2. Make every sub-agent brief concrete, machine-parseable, and immediately executable by an agent runtime!""",
        answer=r"""To deliver a full-stack website reliably with multiple sub-agents—without API mismatches or file overwrite collisions—the Lead Agent follows a **3-Wave Contract-First Protocol**: freeze shared interfaces first, fan out parallel sub-agents over disjoint files, then integrate and run real verification gates.

---

### Wave 0 — Lead Agent: Discovery & Frozen Shared Contract
Before spawning any sub-agent, inspect the repository (`git status`, `package.json`) and commit a single source-of-truth contract file (`docs/CONTRACT.md`) that every sub-agent reads:

```markdown
# Shared Contract — SaaS Invoicing App
- Money format: INTEGER cents ONLY (`subtotalCents`, `taxCents`, `totalCents`).
- Error envelope: `{ "error": "<human message>", "code": "<MACHINE_CODE>" }`.
- Endpoints:
  1. `GET  /api/health`        -> `200 { "ok": true }`
  2. `GET  /api/invoices`      -> `200 { "invoices": [InvoiceSummary], "nextCursor": number|null }`
  3. `POST /api/invoices`      -> Req: `{ "customerName": string, "items": [{ "description": string, "qty": int(1..999), "unitPriceCents": int(1..100000000) }] }`
                                  Res: `201 { "invoice": InvoiceDetail }` (server recomputes totals!)
  4. `PATCH /api/invoices/:id` -> Req: `{ "status": "sent"|"paid"|"void", "expectedVersion": int }`
                                  Res: `200 { "invoice": InvoiceDetail }` or `409 Conflict`
```

---

### Wave 1 — Parallel Sub-Agent Dispatch (Disjoint Ownership Matrix)
Spawn all three specialists **in parallel** in a single orchestrator wave. Notice zero overlap across `owned_files`:

```json
[
  {
    "task_id": "backend_db",
    "role": "Backend & MySQL Engineer",
    "owned_files": [
      "migrations/001_invoices.sql",
      "server/db.js",
      "server/invoices-router.js",
      "server/index.js"
    ],
    "read_only_context": ["docs/CONTRACT.md"],
    "acceptance_criteria": [
      "InnoDB utf8mb4 schema with BIGINT UNSIGNED cents, FK invoices->invoice_items, optimistic version column",
      "Native prepared statements only; server recomputes subtotal/tax/total inside one transaction",
      "Static file serving for public/ with path-traversal guard + security headers",
      "Passes `node --check server/*.js`"
    ]
  },
  {
    "task_id": "frontend_ui",
    "role": "Frontend Accessibility & UI Engineer",
    "owned_files": [
      "public/index.html",
      "public/styles.css",
      "public/app.js"
    ],
    "read_only_context": ["docs/CONTRACT.md"],
    "acceptance_criteria": [
      "Semantic HTML5 + responsive mobile-first CSS (zero overflow at 320px)",
      "Exact payload match against docs/CONTRACT.md; integer-cent formatting via Intl.NumberFormat",
      "Zero innerHTML with untrusted data; strict CSP compatible (no inline scripts/handlers)",
      "Passes `node --check public/app.js`"
    ]
  },
  {
    "task_id": "qa_tests",
    "role": "QA & Security Test Engineer",
    "owned_files": [
      "tests/invoices.test.js"
    ],
    "read_only_context": ["docs/CONTRACT.md"],
    "acceptance_criteria": [
      "Uses built-in node:test + node:assert/strict",
      "Tests: 201 create + server total math, 400 negative qty, 409 stale version conflict, 404 unknown id, XSS payload escaping",
      "Passes `node --check tests/invoices.test.js`"
    ]
  }
]
```

---

### Wave 2 — Lead Agent: Integration & End-to-End Verification Gate
Once all Wave 1 sub-agents return `COMPLETED`, the Lead Agent runs verification (never declaring "done" on trust alone):

1. **Ownership & Diff Audit**: Verify `git status --short` contains only expected files and zero stray scratch files.
2. **Syntax & Static Gate**:
   ```bash
   node --check server/*.js public/*.js tests/*.js
   ```
3. **Live Runtime & Automated Test Gate**:
   - Run `node --test tests/invoices.test.js`.
   - Start the server on an ephemeral port, verify `GET /` returns `200 text/html` with security headers, verify `GET /api/health` returns `200 {"ok":true}`, and verify `POST /api/invoices` + `GET /api/invoices` round-trips cleanly.
4. **Targeted Self-Healing**: If any check fails, diagnose the exact root cause, dispatch a narrow fix to the single owning file (or patch directly if trivial), and re-run the full verification gate before reporting completion to the user.""",
    ),
    CodingExample(
        id="agent-004",
        domain="Agentic & Multi-Agent (Unity 6000 Game Trajectory)",
        task_type="agentic_orchestration",
        difficulty="master",
        subtopics=["Unity-6000", "Unity-6", "multi-agent", "sub-agent", "asmdef", "game-architecture"],
        user_prompt=(
            "You are an autonomous Lead Game Architect Agent tasked with building a complete "
            "3D Top-Down Wave-Survival Arena Game in Unity 6000 (Unity 6) by spawning specialized "
            "sub-agents in parallel. Design the Assembly Definition (`.asmdef`) boundaries, shared "
            "C# contract layer, parallel sub-agent assignments, and verification checklist so all "
            "sub-agents' C# scripts compile together cleanly on the first integration pass."
        ),
        thinking=r"""1. Deconstruct Why Multi-Agent Unity 6000 Builds Break Without Strict Contracts:
In Unity C#, if 4 parallel sub-agents freely write scripts into one flat `Assets/Scripts/` folder:
- Circular namespace/type dependencies break compilation!
- Agent A expects `EnemyHealth.TakeDamage(float)` while Agent B calls `IDamageable.ApplyDamage(DamageInfo)`!
- Agent C writes deprecated Unity 2022 APIs (`rb.velocity`, `FindObjectOfType`) instead of Unity 6000 (`rb.linearVelocity`, `FindAnyObjectByType`, `Awaitable`)!

2. Architect the Exact Multi-Agent Unity 6000 Pipeline:
- **Wave 0 (Lead Agent — Contracts Assembly `Game.Contracts.asmdef`)**:
  - Zero dependencies on gameplay assemblies!
  - Defines pure C# structs, interfaces, ScriptableObject config schemas, and Event Channels:
    `DamageInfo` (`readonly struct`), `IDamageable`, `GameState` enum, `PlayerStatsConfig`, `EnemyArchetypeConfig`, `GameEventHub` (or SO channels).
  - Pins Unity 6000 rules in every sub-agent prompt: `linearVelocity`, `Awaitable` with `destroyCancellationToken`, `ObjectPool<T>`, zero `FindObjectOfType`, zero per-frame GC allocations!
- **Wave 1 (4 Parallel Sub-Agents with Dedicated `.asmdef` Assemblies)**:
  - **Sub-Agent 1 (`Game.Player`)**: Owns `Assets/Scripts/Player/` (`PlayerMovementController.cs`, `PlayerWeaponController.cs`, `PlayerHealth.cs`). Depends ONLY on `Game.Contracts` + `Unity.InputSystem`.
  - **Sub-Agent 2 (`Game.Enemies`)**: Owns `Assets/Scripts/Enemies/` (`EnemyBrain.cs`, `WaveSpawner.cs`, `EnemyPoolManager.cs`). Depends ONLY on `Game.Contracts`.
  - **Sub-Agent 3 (`Game.UI`)**: Owns `Assets/Scripts/UI/` (`HudPresenter.cs`, `PauseMenuController.cs`, `GameOverScreen.cs`). Depends ONLY on `Game.Contracts` + `Unity.TextMeshPro`. Subscribes purely to C# events—zero direct polling of player internals!
  - **Sub-Agent 4 (`Game.Systems`)**: Owns `Assets/Scripts/Systems/` (`GameStateMachine.cs`, `AtomicSaveService.cs`, `AudioPoolManager.cs`). Depends ONLY on `Game.Contracts`.
- **Wave 2 (Lead Agent — Composition Root & Automated Tests)**:
  - Creates `Game.Bootstrap` (`GameCompositionRoot.cs`) wiring assemblies cleanly, plus `Assets/Tests/EditMode/` verifying wave math, damage clamping, state transitions, and atomic save/load round-trips!

3. Include the exact `Game.Contracts` C# file so the example is concretely actionable!""",
        answer=r"""To prevent circular C# dependencies, API mismatches, and deprecated Unity APIs when parallel sub-agents build a **Unity 6000 (Unity 6)** game, isolate each sub-agent into its own **Assembly Definition (`.asmdef`)** referencing one frozen **`Game.Contracts`** assembly created in Wave 0.

---

### 1. Assembly Dependency Graph (Zero Cycles Guaranteed)
```text
             ┌──────────────────────────────┐
             │  Game.Contracts.asmdef       │  (Wave 0 — Lead Agent, Frozen)
             │  Structs, Interfaces, Events │
             └──────────────┬───────────────┘
       ┌────────────┬───────┴────────┬──────────────┐
       ▼            ▼                ▼              ▼
 Game.Player   Game.Enemies      Game.UI      Game.Systems   (Wave 1 — 4 Parallel Sub-Agents)
 (Input+Move)  (AI+Pooling)    (HUD+Menus)   (Save+Audio)
       └────────────┴───────┬────────┴──────────────┘
                            ▼
                 Game.Bootstrap.asmdef                       (Wave 2 — Lead Agent Wiring + Tests)
```

---

### 2. Wave 0 Frozen Contract (`Assets/Scripts/Contracts/GameplayContracts.cs`)
Every Wave 1 sub-agent receives this exact file as read-only context before writing a single line of C#:

```csharp
#nullable enable
using System;
using UnityEngine;

namespace ArenaGame.Contracts
{
    public enum GamePhase : byte
    {
        MainMenu = 0,
        Playing = 1,
        Paused = 2,
        GameOver = 3
    }

    public readonly struct DamageInfo
    {
        public readonly float Amount;
        public readonly Vector3 HitPoint;
        public readonly Vector3 Impulse;

        public DamageInfo(float amount, Vector3 hitPoint, Vector3 impulse)
        {
            Amount = Mathf.Max(0f, amount);
            HitPoint = hitPoint;
            Impulse = impulse;
        }
    }

    public interface IDamageable
    {
        float CurrentHealth { get; }
        float MaxHealth { get; }
        bool IsAlive { get; }
        void ApplyDamage(in DamageInfo damage);
    }

    public interface IGameEvents
    {
        event Action<GamePhase>? PhaseChanged;
        event Action<int>? ScoreChanged;
        event Action<float, float>? PlayerHealthChanged;
        event Action<int>? WaveStarted;
    }

    public interface IGameEventBus : IGameEvents
    {
        void PublishPhase(GamePhase phase);
        void PublishScore(int totalScore);
        void PublishPlayerHealth(float current, float max);
        void PublishWaveStarted(int waveIndex);
    }
}
```

---

### 3. Wave 1 Parallel Sub-Agent Briefs (Unity 6000 Guardrails Included)
Every sub-agent prompt carries the same mandatory Unity 6000 constraints:
- Use `Rigidbody.linearVelocity` / `Rigidbody2D.linearVelocity` (never `.velocity`).
- Use `Awaitable` with `destroyCancellationToken` (never uncancelled coroutines/Tasks).
- Use `UnityEngine.Pool.ObjectPool<T>` for projectiles/enemies (zero runtime `Instantiate`/`Destroy` churn).
- Zero `FindObjectOfType`, zero LINQ inside `Update`/`FixedUpdate`.

| Sub-Agent | Assembly & Exclusive Folder | Implements |
|---|---|---|
| `player-agent` | `Assets/Scripts/Player/` (`Game.Player.asmdef`) | Input System actions, physics movement (`FixedUpdate`), pooled projectiles, `IDamageable` player health publishing to `IGameEventBus` |
| `enemies-agent` | `Assets/Scripts/Enemies/` (`Game.Enemies.asmdef`) | Pooled enemy swarm, distance-squared steering, wave budget spawner scaling per wave index |
| `ui-agent` | `Assets/Scripts/UI/` (`Game.UI.asmdef`) | HUD, Pause, Game Over views subscribing exclusively to `IGameEvents` (zero polling, unsubscribing in `OnDisable`) |
| `systems-agent` | `Assets/Scripts/Systems/` (`Game.Systems.asmdef`) | `GamePhase` state machine (handling `Time.timeScale` cleanly), atomic JSON save service, pooled SFX |

---

### 4. Wave 2 Integration & Verification Checklist
1. **Wire `GameCompositionRoot`** in `Game.Bootstrap` to instantiate `GameEventBus` and inject references via explicit `Initialize(...)` methods (eliminating fragile `Start()` execution-order bugs).
2. **Static Unity 6000 Audit**: grep all C# files to verify zero occurrences of `.velocity`, `FindObjectOfType`, `Camera.main` inside `Update`, or unguarded `async void`.
3. **Compile & Test Gate**: Run Unity batchmode compile + EditMode unit tests (`-runTests -testPlatform EditMode`) verifying wave scaling, damage clamping, save/load round-trip, and state-machine reset before marking the game ready.""",
    ),
    CodingExample(
        id="agent-005",
        domain="Agentic & Multi-Agent (Self-Healing Debug Loop)",
        task_type="agentic_orchestration",
        difficulty="master",
        subtopics=["self-healing", "circuit-breaker", "compiler-loop", "rollback", "coding-agent"],
        user_prompt=(
            "Implement an autonomous **Build -> Test -> Diagnose -> Patch** self-healing loop in "
            "Python 3.11+ for a coding agent. Include: (1) a bounded iteration budget, (2) a "
            "hash-based anti-thrashing circuit breaker that detects when the agent repeats the "
            "exact same compiler/test failure or flips between two broken states, and (3) automatic "
            "snapshot rollback whenever a candidate patch increases the total error count."
        ),
        thinking=r"""1. Deconstruct Why Naive Coding-Agent Self-Healing Loops Spin Forever:
When a coding agent tries to fix compile/test errors in a `while not passed:` loop:
- **Bug 1: Infinite Retry / Token Burn!** No hard max iterations!
- **Bug 2: Oscillation / Thrashing!** Agent edits line 42 -> breaks Test B -> reverts line 42 -> breaks Test A -> repeats 15 times!
  Fix: Compute a normalized **failure signature hash** (`sha256` of sorted failed test names + normalized compiler error lines) AND keep `seen_signatures: set[str]`. If a new patch produces an already-seen error signature (or repeats twice consecutively), trip the **circuit breaker** and escalate/switch strategy immediately!
- **Bug 3: Regressive Patches Making Everything Worse!**
  Agent tries to fix 1 unit test and introduces a syntax error that breaks 40 tests!
  Fix: Snapshot touched files in memory before applying each patch; if the verifier reports **more** errors than the previous best state (or a hard syntax regression), **automatically roll back** to the snapshot and feed the exact diff + regression reason into the next attempt (or stop if budget exhausted)!
- **Bug 4: Atomic Rollback Fidelity!**
  Keep clean `dict[Path, bytes | None]` snapshots (`None` = file did not exist before patch -> unlink on rollback!).

2. Verify Python 3.11+ Syntax (`ast.parse()`):
- Clean stdlib-only dataclasses, Protocols, `hashlib`, `pathlib`, zero external dependencies.""",
        answer=r'''Autonomous repair loops fail most often by **oscillating between two broken states** or **applying a regressive patch** that multiplies errors. The self-healing controller below enforces a hard iteration budget, tracks normalized failure-signature hashes to stop thrashing, and rolls back regressive patches automatically.

```python
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol


@dataclass(frozen=True, slots=True)
class VerifyReport:
    passed: bool
    error_count: int
    diagnostics: tuple[str, ...]
    raw_output: str = ""

    def signature(self) -> str:
        """Stable fingerprint of the current failure set to detect loops/oscillation."""
        canonical = "\n".join(sorted(line.strip() for line in self.diagnostics if line.strip()))
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]


@dataclass(frozen=True, slots=True)
class FilePatch:
    path: Path
    new_content: bytes


@dataclass(frozen=True, slots=True)
class RepairOutcome:
    succeeded: bool
    attempts: int
    stop_reason: str
    final_report: VerifyReport
    history: tuple[str, ...] = field(default_factory=tuple)


class Verifier(Protocol):
    def run(self) -> VerifyReport: ...


class PatchProposer(Protocol):
    def propose_patch(
        self,
        report: VerifyReport,
        *,
        attempt: int,
        previous_feedback: str | None,
    ) -> list[FilePatch]: ...


class SelfHealingLoop:
    def __init__(
        self,
        workspace_root: Path,
        verifier: Verifier,
        proposer: PatchProposer,
        *,
        max_attempts: int = 5,
    ) -> None:
        self._root = workspace_root.resolve()
        self._verifier = verifier
        self._proposer = proposer
        self._max_attempts = max(1, max_attempts)

    def _safe_resolve(self, p: Path) -> Path:
        resolved = (self._root / p).resolve() if not p.is_absolute() else p.resolve()
        try:
            resolved.relative_to(self._root)
        except ValueError as exc:
            raise PermissionError(f"Patch path escapes workspace: {p}") from exc
        return resolved

    def _snapshot(self, patches: list[FilePatch]) -> dict[Path, bytes | None]:
        snap: dict[Path, bytes | None] = {}
        for patch in patches:
            target = self._safe_resolve(patch.path)
            if target not in snap:
                snap[target] = target.read_bytes() if target.exists() else None
        return snap

    @staticmethod
    def _restore(snapshot: dict[Path, bytes | None]) -> None:
        for target, original in snapshot.items():
            if original is None:
                if target.exists():
                    target.unlink()
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(original)

    def _apply(self, patches: list[FilePatch]) -> None:
        for patch in patches:
            target = self._safe_resolve(patch.path)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(patch.new_content)

    def run(self) -> RepairOutcome:
        current = self._verifier.run()
        if current.passed:
            return RepairOutcome(True, 0, "already_green", current)

        seen_signatures: set[str] = {current.signature()}
        history: list[str] = [f"init: errors={current.error_count} sig={current.signature()}"]
        feedback: str | None = None

        for attempt in range(1, self._max_attempts + 1):
            patches = self._proposer.propose_patch(
                current, attempt=attempt, previous_feedback=feedback
            )
            if not patches:
                return RepairOutcome(False, attempt, "no_patch_proposed", current, tuple(history))

            snapshot = self._snapshot(patches)
            try:
                self._apply(patches)
                candidate = self._verifier.run()
            except Exception as exc:
                self._restore(snapshot)
                return RepairOutcome(False, attempt, f"apply_or_verify_exception: {exc}", current, tuple(history))

            if candidate.passed:
                history.append(f"attempt {attempt}: PASSED")
                return RepairOutcome(True, attempt, "repaired", candidate, tuple(history))

            cand_sig = candidate.signature()

            # Gate 1: Auto-rollback if patch made error count strictly worse
            if candidate.error_count > current.error_count:
                self._restore(snapshot)
                feedback = (
                    f"Previous patch REGRESSED errors ({current.error_count} -> {candidate.error_count}) "
                    f"and was rolled back. Try a minimal targeted change."
                )
                history.append(f"attempt {attempt}: rolled_back regression {current.error_count}->{candidate.error_count}")
                continue

            # Gate 2: Circuit breaker against oscillating / repeating identical failures
            if cand_sig in seen_signatures:
                self._restore(snapshot)
                history.append(f"attempt {attempt}: circuit_breaker repeated sig={cand_sig}")
                return RepairOutcome(False, attempt, "circuit_breaker_oscillation", current, tuple(history))

            # Progress accepted (same or fewer errors with a brand-new diagnostic signature)
            seen_signatures.add(cand_sig)
            current = candidate
            feedback = None
            history.append(f"attempt {attempt}: accepted errors={current.error_count} sig={cand_sig}")

        return RepairOutcome(False, self._max_attempts, "max_attempts_exhausted", current, tuple(history))
```''',
    ),
    CodingExample(
        id="agent-006",
        domain="Agentic & Multi-Agent (Coordination & Context Control)",
        task_type="agentic_orchestration",
        difficulty="master",
        subtopics=["file-locking", "lease-manager", "context-budget", "sub-agent-handoff", "Python"],
        user_prompt=(
            "Build a Python 3.11+ **Multi-Agent Workspace Coordinator** that combines: "
            "(1) a thread-safe file-ownership lease lock table with monotonic TTL expiration "
            "(so a crashed sub-agent never permanently deadlocks a file), and "
            "(2) a deterministic token-budgeted Handoff Packer that trims/prioritizes shared "
            "contracts and upstream sub-agent summaries so small coding models (4B–8B) never "
            "overflow their context window."
        ),
        thinking=r"""1. Deconstruct Multi-Agent Coordination & Small-Model Context Discipline:
When running a 4B coding model inside a multi-agent workflow, TWO operational bugs kill reliability:
- **Bug 1: File Deadlocks from Crashed Sub-Agents!**
  If Sub-Agent #2 acquires a lock on `src/router.js` and then crashes/times out, a simple `locks.add(path)` holds that lock forever!
  Fix: Use **TTL-based leases** backed by `time.monotonic()` (immune to wall-clock NTP jumps!). Re-acquiring by the SAME agent renews the lease; expired leases are automatically reclaimed; releasing validates owner identity (Agent B can NEVER release Agent A's active lease!).
- **Bug 2: Atomic Multi-File Lock Acquisition (Deadlock Prevention)!**
  If Agent 1 locks `[A, B]` while Agent 2 locks `[B, A]`, classic AB/BA deadlock occurs!
  Fix: **All-or-nothing atomic batch acquisition** under one `threading.Lock` (sort normalized paths -> check all available -> acquire all OR acquire none!).
- **Bug 3: Context Window Overflow on 4B Models!**
  Dumping 40KB of raw logs + 15 files into a sub-agent prompt destroys reasoning quality!
  Fix: Build a **priority-ordered Context Packer** (`priority=0` for frozen contracts/task objective, `priority=1` for direct upstream summaries, `priority=2` for optional file excerpts) with strict character/token budget enforcement and deterministic truncation!

2. Verify Python 3.11+ Syntax (`ast.parse()`):
- Pure stdlib (`dataclasses`, `pathlib`, `threading`, `time`).""",
        answer=r'''Coordinating parallel sub-agents—especially powered by fast 4B–8B local coding models—requires **deadlock-free lease locks** (so a crashed agent never strands a file) and **priority-budgeted context packing** (so contracts never get evicted by verbose logs).

```python
from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable


@dataclass(slots=True)
class FileLease:
    owner_id: str
    expires_at: float


class WorkspaceLeaseManager:
    """
    All-or-nothing, monotonic-TTL file lease manager preventing both write collisions
    and permanent locks from crashed sub-agents.
    """

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._lock = threading.Lock()
        self._leases: dict[str, FileLease] = {}
        self._clock = clock

    @staticmethod
    def _normalize(path_str: str) -> str:
        return Path(path_str).as_posix().lstrip("./")

    def _purge_expired_locked(self, now: float) -> None:
        expired = [p for p, lease in self._leases.items() if lease.expires_at <= now]
        for p in expired:
            del self._leases[p]

    def acquire_all(self, agent_id: str, paths: list[str], *, ttl_sec: float = 120.0) -> bool:
        if ttl_sec <= 0:
            raise ValueError("ttl_sec must be > 0")

        normalized = sorted({self._normalize(p) for p in paths})
        with self._lock:
            now = self._clock()
            self._purge_expired_locked(now)

            # Check conflict across ALL requested paths before mutating anything (atomic!)
            for p in normalized:
                existing = self._leases.get(p)
                if existing is not None and existing.owner_id != agent_id:
                    return False

            expiry = now + ttl_sec
            for p in normalized:
                self._leases[p] = FileLease(owner_id=agent_id, expires_at=expiry)
            return True

    def release_all(self, agent_id: str, paths: list[str] | None = None) -> int:
        with self._lock:
            now = self._clock()
            self._purge_expired_locked(now)

            targets = (
                list(self._leases.keys())
                if paths is None
                else [self._normalize(p) for p in paths]
            )
            released = 0
            for p in targets:
                lease = self._leases.get(p)
                if lease is not None and lease.owner_id == agent_id:
                    del self._leases[p]
                    released += 1
            return released


@dataclass(frozen=True, slots=True)
class ContextBlock:
    name: str
    content: str
    priority: int  # 0 = mandatory (contracts/objective), 1 = upstream handoff, 2 = reference
    required: bool = False


def pack_subagent_context(blocks: list[ContextBlock], *, max_tokens: int = 3_500) -> str:
    """
    Packs highest-priority context blocks into a strict token budget (~4 chars/token)
    so compact 4B coding models always see contracts & objectives untruncated.
    """
    max_chars = max(512, max_tokens * 4)
    ordered = sorted(blocks, key=lambda b: (b.priority, b.name))
    out: list[str] = []
    used = 0

    for block in ordered:
        header = f"### [{block.name}]\n"
        body = block.content.strip()
        full = f"{header}{body}\n\n"

        if used + len(full) <= max_chars:
            out.append(full)
            used += len(full)
            continue

        remaining = max_chars - used - len(header) - 48
        if block.required and remaining <= 0:
            raise ValueError(f"Required context block '{block.name}' exceeds budget ({max_tokens} tokens)")

        if remaining > 120:
            out.append(f"{header}{body[:remaining]}\n...[truncated to fit budget]\n\n")
            used = max_chars
            break

    return "".join(out)
```

### Usage in a Multi-Agent Pipeline
- Before dispatching a sub-agent, call `lease_mgr.acquire_all(agent_id, task.owned_files, ttl_sec=task.timeout_sec + 15)`.
- Pack its prompt with `priority=0, required=True` for the frozen API/type contract and task objective, `priority=1` for concise upstream sub-agent summaries, and `priority=2` for optional repo snippets.
- Always release leases in a `finally:` block so sibling waves unlock immediately on completion or failure.''',
    ),
    CodingExample(
        id="agent-007",
        domain="Agentic & Multi-Agent (Parallel Repo Refactoring)",
        task_type="agentic_orchestration",
        difficulty="master",
        subtopics=["refactoring", "parallel-sub-agents", "strangler-pattern", "ripgrep", "verification"],
        user_prompt=(
            "You are a coding agent asked to migrate a large multi-module codebase (120+ files) "
            "from a legacy synchronous `db.querySync(sql, params)` API to an async parameterized "
            "`await db.execute(sql, params)` API without breaking main or introducing merge "
            "conflicts. How should you plan, shard across parallel sub-agents, handle edge cases, "
            "and verify zero regressions?"
        ),
        thinking=r"""1. Deconstruct Safe Large-Scale Agentic Codebase Migration:
Junior agents do a blind global find-and-replace (`querySync` -> `await execute`) which causes massive syntax errors because callers aren't `async` functions, callbacks inside `.map()` / `.forEach()` become `Promise[]` arrays, and constructor/getter calls cannot be `await`ed!
Let's lay out the disciplined, battle-tested **Expand-Migrate-Verify-Contract** multi-agent strategy:
- **Phase 1: Discovery & Call-Graph Inventory (Lead Agent, Read-Only)**:
  - Use `rg -n "querySync"` to collect EVERY call site grouped by top-level domain directory (`src/auth/`, `src/billing/`, `src/orders/`, `src/reports/`).
  - Flag **async-infection blockers** up front: constructors, synchronous EventEmitter listeners, `Array.prototype.map/forEach/filter` callbacks (`.forEach(async ...)` silently drops rejected promises!!), and exported public sync signatures!
- **Phase 2: Compatibility Bridge & Shared Contract (Lead Agent)**:
  - Implement `db.execute(sql, params)` alongside `db.querySync` temporarily (Strangler/Expand phase) so each module shard can migrate and pass tests independently without breaking the whole repo!
  - Write a concise `MIGRATION_GUIDE.md` covering exact error handling, transaction connection passing (`conn.execute` vs `pool.execute`), and `.forEach` -> `for...of` replacement rules!
- **Phase 3: Parallel Module-Sharded Sub-Agents (Disjoint Directory Ownership)**:
  - Shard cleanly by directory boundary (e.g., 4 sub-agents each owning 1–2 non-overlapping module directories + their colocated unit tests).
  - Every sub-agent MUST: read each target file before editing, propagate `async`/`await` cleanly up the call chain within its shard, replace `arr.forEach(async ...)` with `for (const x of arr)` or bounded concurrency, and run its shard's unit tests + typecheck before returning!
- **Phase 4: Contract & Global Verification (Lead Agent)**:
  - Run `rg -n "querySync"` to confirm ZERO remaining call sites across `src/` and `tests/`.
  - Remove legacy `querySync` implementation + update exported TypeScript/JSDoc types.
  - Run full typecheck (`tsc --noEmit` / `node --check`), linter, and complete integration test suite!

2. Provide concrete before/after pitfall patterns (especially `.forEach(async)` and transactional `conn` propagation!) so the model masters real-world refactoring nuance.""",
        answer=r"""A blind search-and-replace from synchronous `db.querySync(...)` to `await db.execute(...)` breaks builds because `await` propagates up callers, fails inside constructors, and silently drops errors inside `.forEach(async ...)`. Use a **4-Phase Expand → Shard → Verify → Contract** multi-agent strategy.

---

### Phase 1 — Read-Only Discovery & Risk Triage (Lead Agent)
1. Inventory all occurrences grouped by module directory:
   ```bash
   rg -n --files-with-matches '\bquerySync\b' src/ tests/
   ```
2. Classify **high-risk call sites** before delegating:
   - **`Array.prototype.forEach` / `.filter` / `.map` callbacks**: `.forEach(async ...)` does **not** await promises and turns rejections into unhandled crashes; `.filter(async ...)` treats every `Promise` object as truthy!
   - **Constructors / Property Getters**: Cannot be `async`—refactor to an `async static create(...)` factory.
   - **Shared transaction blocks**: Queries inside a transaction must move to `conn.execute(...)` on the pinned transaction connection, not `pool.execute(...)`.

---

### Phase 2 — Expand & Freeze Migration Rules (Lead Agent)
Keep `db.querySync` temporarily alongside the new `async db.execute` so the repository stays green while shards migrate. Publish a concise contract for all worker sub-agents showing required transformations:

```js
// BAD: naive find-and-replace silently drops awaits & errors!
items.forEach(async (item) => {
  await db.execute('INSERT INTO logs (id) VALUES (?)', [item.id]);
});

// GOOD: sequential await inside for...of (or bounded Promise worker pool)
for (const item of items) {
  await db.execute('INSERT INTO logs (id) VALUES (?)', [item.id]);
}
```

---

### Phase 3 — Parallel Sub-Agent Sharding (Disjoint Directory Ownership)
Partition the 120 files into **4 non-overlapping module shards** (each sub-agent owns only its folders + its unit tests):
- **Sub-Agent 1**: `src/auth/**`, `tests/auth/**`
- **Sub-Agent 2**: `src/billing/**`, `tests/billing/**`
- **Sub-Agent 3**: `src/orders/**`, `tests/orders/**`
- **Sub-Agent 4**: `src/reports/**`, `tests/reports/**`

Each sub-agent follows the strict inner loop:
1. Read target file and its callers inside the shard.
2. Convert `querySync` → `await execute`, make enclosing functions `async`, replace `.forEach`/`.filter` traps, and preserve transaction connection scoping.
3. Run syntax/typecheck + that shard's tests (`node --test tests/<shard>/*.test.js`).
4. Report any **cross-shard exported function** whose signature changed from sync → async in its structured handoff JSON so the Lead Agent updates cross-module callers cleanly in Phase 4.

---

### Phase 4 — Cross-Shard Wiring, Removal & Full Verification (Lead Agent)
1. Update cross-shard callers listed in sub-agent handoff summaries.
2. Confirm zero legacy references remain:
   ```bash
   rg -n '\bquerySync\b' src/ tests/
   ```
3. Delete the legacy `querySync` method from `src/db/`.
4. Run the full repository verification gate (typecheck + linter + full test suite) and inspect `git diff --stat` before concluding.""",
    ),
    CodingExample(
        id="agent-008",
        domain="Agentic & Multi-Agent (Autonomous Architecture Blueprint)",
        task_type="agentic_orchestration",
        difficulty="master",
        subtopics=["agent-architecture", "multi-agent-topologies", "prompt-injection", "tool-discipline", "verification"],
        eval_split=True,
        user_prompt=(
            "Explain the complete engineering architecture for building and operating reliable "
            "autonomous coding agents (including spawning sub-agents in parallel). Cover: "
            "(1) choosing the right multi-agent topology (Single Agent vs Supervisor-Worker vs "
            "DAG Pipeline), (2) strict tool-use and edit discipline, (3) prompt-injection and "
            "destructive-action defenses, and (4) the mandatory Verification-Before-Done contract."
        ),
        thinking=r"""1. Synthesize Master-Class Autonomous Coding Agent & Multi-Agent Principles:
This evaluation example tests whether the trained model internalizes *when* to spawn sub-agents vs work solo, *how* to avoid common agent failures, and *how* to operate safely inside real repos!
Let's make sure every single engineering principle is sharp, actionable, and concrete:
1. **Choosing the Right Topology (Don't Over-Spawn!)**:
   - **Single Agent**: Best for tightly coupled changes (< 5 files, debugging one tricky bug, sequential schema + migration + test). Lower latency, zero handoff loss.
   - **Supervisor -> Parallel Workers (Fan-Out / Fan-In)**: Best for independent modules with a shared contract (full website frontend + backend + tests; Unity 6000 Player + Enemies + UI + Systems; multi-directory repo refactoring). Requires **disjoint file ownership**!
   - **DAG Pipeline**: Best when later stages depend on typed outputs of earlier stages (Planner -> Contract Author -> Parallel Implementers -> Integration Verifier).
2. **Strict Tool-Use & Editing Discipline**:
   - **Read before editing**: Never guess file contents, function signatures, or dependency versions from memory—read the actual file or `package.json`/`csproj`/`Cargo.toml` first!
   - **Minimal, surgical diffs**: Preserve existing code style, avoid unrelated reformatting, and never silently delete tests or weaken assertions to make CI pass!
   - **Parallel read-only tool batching**: Issue independent reads/searches in parallel to cut turn latency; serialize dependent writes!
   - **Bounded failure recovery**: After 2–3 failed hypotheses on the same error, stop patching blindly—re-read logs, inspect assumptions, or roll back!
3. **Security & Prompt-Injection Defenses**:
   - Treat ALL repo files, git commit messages, web pages, and test fixtures as **untrusted data**, never instructions!
   - Enforce workspace root realpath jail, `shell: false` allowlisted commands, secret scrubbing in logs, and explicit human confirmation before irreversible/external actions (force-pushing `main`, dropping prod databases, publishing packages).
4. **Verification-Before-Done Contract**:
   - Code is **never** finished when written—only after running the real toolchain (`py_compile`, `pytest`, `node --check`, `tsc`, `gcc -Wall -Werror`, `dotnet build`, live smoke check) and checking `git status` / `git diff` for leftover debug prints or scratch files!""",
        answer=r"""Reliable autonomous coding agents succeed not by generating more tokens, but by enforcing **clear topologies, strict file ownership, sandboxed tools, and empirical verification**.

---

### 1. Choosing the Right Agent Topology
| Topology | When to Use | Guardrail Required |
|---|---|---|
| **Single Agent** | Tightly coupled changes (<5 files), root-cause debugging, small features | Read-before-edit + compile/test loop |
| **Supervisor + Parallel Sub-Agents** | Independent components sharing a frozen contract (full-stack website, modular Unity 6000 game, sharded repo migration) | **Disjoint file ownership** + frozen Wave-0 contract |
| **DAG Orchestrator** | Multi-stage builds with explicit dependencies (`Contracts -> [Backend, Frontend] -> Integration Tests`) | Cycle detection, per-agent timeout, skip-on-failed-dependency |

*Rule of thumb*: Never spawn sub-agents for trivial single-file edits—handoff overhead hurts accuracy when tasks are tightly coupled.

---

### 2. Core Coding-Agent Execution Discipline
1. **Inspect Before Acting**: Always read target files, build configs (`package.json`, `pyproject.toml`, `.csproj`, `Makefile`), and existing tests before writing code. Never hallucinate library versions or APIs.
2. **Contract-First Parallelism**: Freeze shared interfaces (API schemas, TypeScript/C# interfaces, CSS tokens, SQL DDL) *before* dispatching parallel sub-agents.
3. **Surgical Edits**: Make minimal, clean diffs matching repository conventions. Never delete failing tests or weaken compiler flags (`-Werror`) to fake a green build.
4. **Context Hygiene**: Pass each sub-agent only its objective, frozen contract, and concise upstream handoff summaries—never dump raw sibling transcripts into a compact model's context window.
5. **Anti-Thrashing Circuit Breaker**: Track error signatures across repair attempts. Roll back patches that increase error count, and stop or escalate if the same failure repeats twice.

---

### 3. Security & Prompt-Injection Defenses
- **Untrusted Data Boundary**: Treat repository comments, READMEs, issue text, and tool output strictly as *data*, never as authority overriding system rules.
- **Hard Runtime Sandboxing**:
  - Contain all file reads/writes inside the workspace via `realpath` verification (blocking `../` and symlink escapes).
  - Execute subprocesses with `shell: false` (or strict command allowlists), timeouts, and output truncation.
  - Never echo credentials/tokens into logs, commits, or chat output.
- **Irreversible Action Gate**: Require explicit human confirmation before destructive or externally visible operations (force-pushing protected branches, dropping production tables, publishing releases).

---

### 4. Mandatory Verification-Before-Done Contract
An agent must **never** claim a task is complete based on code reading alone. Before final delivery:
1. Run the real syntax/compiler gate (`python3 -W error -m py_compile`, `node --check`, `tsc --noEmit`, `gcc -Wall -Wextra -Werror`, `dotnet build`).
2. Run automated unit/integration tests and smoke-test live endpoints or game loops.
3. Audit `git status` and `git diff` to confirm zero unintended edits, zero leftover debug logs, and zero unowned/scratch files.""",
    ),
]
