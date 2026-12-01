"""12 Multi-Turn Dynamic Skills (`list_skills` / `load_skill` / `SKILL.md` Playbook) Trajectories."""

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
        category="skills",
        domain=domain,
        subtopics=subtopics,
        turns=tuple(turns),
        eval_split=eval_split,
    )


EXAMPLES: list[AgenticTrajectory] = [
    # skill-001: Discover & execute Unity 6000 URP RenderGraph Skill
    _build(
        "skill-001", "Skills (Unity 6000 URP)", ["skills", "load_skill", "Unity-6000", "RenderGraph"], False,
        "Add a custom grayscale post-process RenderPass to our Unity 6000 URP project following our studio's Unity 6 rendering conventions.",
        [
            (
                "1. The user mentions studio Unity 6 rendering conventions — check `list_skills` FIRST to see if there is a dedicated workspace skill (`SKILL.md`)!",
                tc("list_skills", {}),
                {"skills": [{"name": "unity6-urp-rendergraph", "description": "Studio standard for Unity 6000 URP RenderGraph passes"}, {"name": "mysql-online-ddl", "description": "Zero-downtime MySQL 8 migration checklist"}]},
            ),
            (
                "2. Exact match found (`unity6-urp-rendergraph`)! Call `load_skill` to read every required convention before writing any C#.",
                tc("load_skill", {"name": "unity6-urp-rendergraph"}),
                {
                    "skill": "unity6-urp-rendergraph",
                    "instructions": "1. Always override RecordRenderGraph (never Execute). 2. Namespace must be Studio.Rendering.Passes. 3. Guard resourceData.isActiveTargetBackBuffer. 4. Run scripts/check_urp_passes.sh after creating any pass.",
                },
            ),
            (
                "3. Follow all 4 studio skill rules strictly when writing `Assets/Scripts/Rendering/GrayscaleRenderPass.cs`.",
                tc("write_file", {
                    "path": "Assets/Scripts/Rendering/GrayscaleRenderPass.cs",
                    "content": "using UnityEngine;\nusing UnityEngine.Rendering;\nusing UnityEngine.Rendering.RenderGraphModule;\nusing UnityEngine.Rendering.RenderGraphModule.Util;\nusing UnityEngine.Rendering.Universal;\n\nnamespace Studio.Rendering.Passes\n{\n    public sealed class GrayscaleRenderPass : ScriptableRenderPass\n    {\n        private readonly Material _mat;\n        public GrayscaleRenderPass(Material mat) { _mat = mat; renderPassEvent = RenderPassEvent.BeforeRenderingPostProcessing; }\n\n        public override void RecordRenderGraph(RenderGraph renderGraph, ContextContainer frameData)\n        {\n            if (_mat == null) return;\n            var res = frameData.Get<UniversalResourceData>();\n            if (res.isActiveTargetBackBuffer) return;\n            var desc = renderGraph.GetTextureDesc(res.activeColorTexture);\n            desc.name = \"_GrayscaleTemp\"; desc.clearBuffer = false;\n            TextureHandle temp = renderGraph.CreateTexture(desc);\n            renderGraph.AddBlitPass(new RenderGraphUtils.BlitMaterialParameters(res.activeColorTexture, temp, _mat, 0), \"GrayscalePass\");\n            res.cameraColor = temp;\n        }\n    }\n}\n",
                }),
                {"status": "ok"},
            ),
            (
                "4. Skill step 4 requires running `scripts/check_urp_passes.sh` — execute it now to verify compliance.",
                tc("run_command", {"cmd": "scripts/check_urp_passes.sh Assets/Scripts/Rendering/GrayscaleRenderPass.cs"}),
                {"exit_code": 0, "stdout": "URP RenderGraph compliance check PASSED (namespace, RecordRenderGraph, backbuffer guard OK)."},
            ),
        ],
        "5. Loaded and followed every step of `unity6-urp-rendergraph` skill with 0 errors.",
        "Loaded the **`unity6-urp-rendergraph`** skill and created `Assets/Scripts/Rendering/GrayscaleRenderPass.cs` adhering to all studio rules (`Studio.Rendering.Passes`, `RecordRenderGraph`, `isActiveTargetBackBuffer` guard). Verified with `scripts/check_urp_passes.sh` (PASSED).",
    ),
    # skill-002: Zero-Downtime MySQL 8 Migration Skill
    _build(
        "skill-002", "Skills (MySQL 8 Online DDL)", ["skills", "load_skill", "MySQL-8", "migrations"], False,
        "Create a migration adding a nullable `phone_e164 VARCHAR(20)` column to our 30M-row `customers` table safely.",
        [
            (
                "1. Check available workspace skills first (`list_skills`) for database migration playbooks.",
                tc("list_skills", {}),
                {"skills": [{"name": "mysql-online-ddl", "description": "Zero-downtime MySQL 8 migration rules & linter"}]},
            ),
            (
                "2. Load `mysql-online-ddl` skill to inspect exact naming, DDL algorithm clauses, and validation script.",
                tc("load_skill", {"name": "mysql-online-ddl"}),
                {"instructions": "1. File naming: db/migrations/YYYYMMDD_NN_desc.sql. 2. Nullable ADD COLUMN must specify ALGORITHM=INSTANT. 3. Validate with `python3 tools/lint_sql_migration.py <file>`."},
            ),
            (
                "3. Write `db/migrations/20261201_01_add_customers_phone_e164.sql` with `ALGORITHM=INSTANT`.",
                tc("write_file", {
                    "path": "db/migrations/20261201_01_add_customers_phone_e164.sql",
                    "content": "ALTER TABLE customers\n  ADD COLUMN phone_e164 VARCHAR(20) NULL DEFAULT NULL,\n  ALGORITHM=INSTANT;\n",
                }),
                {"status": "ok"},
            ),
            (
                "4. Run the skill's required migration linter.",
                tc("run_command", {"cmd": "python3 tools/lint_sql_migration.py db/migrations/20261201_01_add_customers_phone_e164.sql"}),
                {"exit_code": 0, "stdout": "OK: Instant metadata-only DDL verified."},
            ),
        ],
        "5. Skill playbook and SQL migration linter passed cleanly.",
        "Followed the **`mysql-online-ddl`** skill to create `db/migrations/20261201_01_add_customers_phone_e164.sql` using `ALGORITHM=INSTANT` and verified it with `tools/lint_sql_migration.py` (OK).",
    ),
    # skill-003: Security Audit Skill for PHP 8.3 API
    _build(
        "skill-003", "Skills (PHP 8.3 Security Audit)", ["skills", "load_skill", "PHP-8.3", "security"], False,
        "Run our workspace PHP security review process on `api/export.php` and fix every finding.",
        [
            (
                "1. Discover available security skills via `list_skills`.",
                tc("list_skills", {}),
                {"skills": [{"name": "php83-security-audit", "description": "Checks strict_types, SQLi, XSS, CSV formula injection, and PDO settings"}]},
            ),
            (
                "2. Load `php83-security-audit` skill and read `api/export.php` in parallel!",
                tc("load_skill", {"name": "php83-security-audit"}) + "\n" + tc("read_file", {"path": "api/export.php"}),
                {
                    "skill": {"instructions": "Verify: (1) declare(strict_types=1), (2) prepared statements only, (3) CSV cells neutralize leading =,+,-,@,\\t,\\r, (4) run `php -l` + `vendor/bin/phpunit`."},
                    "file": "<?php\nfunction writeCsvRow($fh, array $row) { fputcsv($fh, $row); }\n",
                },
            ),
            (
                "3. Apply strict types and CSV formula-injection neutralization per the skill checklist.",
                tc("edit_file", {
                    "path": "api/export.php",
                    "old_text": "<?php\nfunction writeCsvRow($fh, array $row) { fputcsv($fh, $row); }",
                    "new_text": "<?php\n\ndeclare(strict_types=1);\n\nfunction neutralizeCsvCell(string $cell): string {\n    return ($cell !== '' && in_array($cell[0], ['=', '+', '-', '@', \"\\t\", \"\\r\"], true)) ? \"'\" . $cell : $cell;\n}\n\nfunction writeCsvRow($fh, array $row): void {\n    $safe = array_map(static fn ($v): string => neutralizeCsvCell((string) ($v ?? '')), $row);\n    fputcsv($fh, $safe, ',', '\"', '');\n}",
                }),
                {"status": "ok"},
            ),
            (
                "4. Run required `php -l` and PHPUnit verification from the skill.",
                tc("run_command", {"cmd": "php -l api/export.php && vendor/bin/phpunit tests/ExportSecurityTest.php"}),
                {"exit_code": 0, "stdout": "No syntax errors. OK (4 tests, 9 assertions)"},
            ),
        ],
        "5. All skill checklist items fixed and verified with `php -l` and PHPUnit.",
        "Applied the **`php83-security-audit`** skill to `api/export.php`:\n- Added `declare(strict_types=1);` and typed signatures.\n- Neutralized CSV formula injection (`=`, `+`, `-`, `@`, `\\t`, `\\r`) with RFC 4180 `escape: ''`.\n- Verified via `php -l` and `vendor/bin/phpunit tests/ExportSecurityTest.php` (`4 tests, 9 assertions` passed).",
    ),
    # skill-004: C17 ASan + UBSan Hardening Skill
    _build(
        "skill-004", "Skills (C17 Sanitizer Verification)", ["skills", "load_skill", "C17", "ASan"], False,
        "Verify our C17 packet decoder `src/frame.c` using the repo's C sanitizer skill and fix any issues.",
        [
            (
                "1. Check available skills via `list_skills`.",
                tc("list_skills", {}),
                {"skills": [{"name": "c17-asan-ubsan-gate", "description": "Standard C17 -Werror + ASan + UBSan build & test gate"}]},
            ),
            (
                "2. Load `c17-asan-ubsan-gate` skill.",
                tc("load_skill", {"name": "c17-asan-ubsan-gate"}),
                {"instructions": "Compile with `gcc -std=c17 -Wall -Wextra -Wpedantic -Werror -fsanitize=address,undefined -g -O1 src/frame.c tests/test_frame.c -o /tmp/frame_test && /tmp/frame_test`."},
            ),
            (
                "3. Run the skill's exact sanitizer gate command.",
                tc("run_command", {"cmd": "gcc -std=c17 -Wall -Wextra -Wpedantic -Werror -fsanitize=address,undefined -g -O1 src/frame.c tests/test_frame.c -o /tmp/frame_test && /tmp/frame_test"}),
                {"exit_code": 1, "stderr": "runtime error: left shift of 128 by 24 places cannot be represented in type 'int' at src/frame.c:9"},
            ),
            (
                "4. UBSan caught signed `int` shift overflow (`buf[0] << 24` promotes `uint8_t` to signed `int`!). Read `src/frame.c` and cast to `(uint32_t)` explicitly.",
                tc("read_file", {"path": "src/frame.c"}),
                {"content": "#include <stdint.h>\nuint32_t read_u32_be(const uint8_t b[4]) {\n  return (b[0] << 24) | (b[1] << 16) | (b[2] << 8) | b[3];\n}"},
            ),
            (
                "5. Cast each byte explicitly to `(uint32_t)` before shifting.",
                tc("edit_file", {
                    "path": "src/frame.c",
                    "old_text": "  return (b[0] << 24) | (b[1] << 16) | (b[2] << 8) | b[3];",
                    "new_text": "  return ((uint32_t)b[0] << 24) | ((uint32_t)b[1] << 16) | ((uint32_t)b[2] << 8) | (uint32_t)b[3];",
                }),
                {"status": "ok"},
            ),
            (
                "6. Re-run the exact skill sanitizer gate command to verify exit_code=0.",
                tc("run_command", {"cmd": "gcc -std=c17 -Wall -Wextra -Wpedantic -Werror -fsanitize=address,undefined -g -O1 src/frame.c tests/test_frame.c -o /tmp/frame_test && /tmp/frame_test"}),
                {"exit_code": 0, "stdout": "All 14 frame tests passed cleanly under ASan+UBSan."},
            ),
        ],
        "7. Sanitizer gate passed cleanly after casting to `uint32_t`.",
        "Ran the **`c17-asan-ubsan-gate`** skill on `src/frame.c`:\n- **UBSan Finding**: `b[0] << 24` promoted `uint8_t` to signed `int`, triggering UB for bytes `>= 0x80`.\n- **Fix**: Cast all bytes explicitly to `(uint32_t)` before shifting.\n- **Verification**: Passed `gcc -std=c17 -Werror -fsanitize=address,undefined` (`14/14` tests).",
    ),
    # skill-005: No Matching Skill Found -> Graceful Standard Engineering Flow
    _build(
        "skill-005", "Skills (Graceful Fallback)", ["skills", "fallback", "Python", "anti-hallucination"], False,
        "Check if we have a skill for writing Python CLI tools, and build a clean `cli/csv_stats.py` counting rows and numeric column sums.",
        [
            (
                "1. Check `list_skills` first as requested.",
                tc("list_skills", {}),
                {"skills": [{"name": "unity6-urp-rendergraph", "description": "Unity 6 rendering"}, {"name": "mysql-online-ddl", "description": "MySQL migrations"}]},
            ),
            (
                "2. No Python CLI skill exists — do NOT invent or call `load_skill` on a nonexistent skill! Proceed directly with clean stdlib Python (`argparse` + `csv`) and verify with `python3 -m py_compile`.",
                tc("write_file", {
                    "path": "cli/csv_stats.py",
                    "content": "from __future__ import annotations\nimport argparse, csv\nfrom pathlib import Path\n\ndef main() -> int:\n    p = argparse.ArgumentParser()\n    p.add_argument('file', type=Path)\n    p.add_argument('--col', required=True)\n    args = p.parse_args()\n    rows, total = 0, 0.0\n    with args.file.open(encoding='utf-8', newline='') as fh:\n        for row in csv.DictReader(fh):\n            rows += 1\n            total += float(row[args.col])\n    print(f'rows={rows} sum={total:.2f}')\n    return 0\n\nif __name__ == '__main__':\n    raise SystemExit(main())\n",
                }),
                {"status": "ok"},
            ),
            (
                "3. Verify syntax and run a quick smoke test via `run_command`.",
                tc("run_command", {"cmd": "python3 -m py_compile cli/csv_stats.py"}),
                {"exit_code": 0, "stdout": ""},
            ),
        ],
        "4. Checked skills honestly (none matched Python CLI), built clean stdlib tool, and verified compilation.",
        "Checked `list_skills` — no Python CLI skill is configured in this workspace, so I implemented `cli/csv_stats.py` directly using stdlib `argparse` + `csv.DictReader` (UTF-8) and verified it with `python3 -m py_compile`.",
    ),
    # skill-006: WCAG Frontend Accessibility Skill (Eval)
    _build(
        "skill-006", "Skills (WCAG 2.2 Web Audit)", ["skills", "load_skill", "HTML5", "CSS", "a11y"], True,
        "Run our workspace WCAG accessibility skill on `web/modal.html` and `web/modal.css` and make them compliant.",
        [
            (
                "1. Check available skills via `list_skills`.",
                tc("list_skills", {}),
                {"skills": [{"name": "wcag22-frontend-audit", "description": "WCAG 2.2 AA checklist for HTML5/CSS3 modals, focus rings, and motion"}]},
            ),
            (
                "2. Load `wcag22-frontend-audit` and read both target files in parallel.",
                tc("load_skill", {"name": "wcag22-frontend-audit"})
                + "\n"
                + tc("read_file", {"path": "web/modal.html"})
                + "\n"
                + tc("read_file", {"path": "web/modal.css"}),
                {
                    "skill": {"instructions": "1. Use native <dialog> with aria-labelledby. 2. Never use outline: none on :focus-visible. 3. Guard transitions with prefers-reduced-motion: reduce. 4. Run `npm run test:wcag`."},
                    "web/modal.html": "<div class=\"modal\"><h2>Confirm</h2><button>OK</button></div>",
                    "web/modal.css": ".modal { transition: transform 200ms; } button:focus { outline: none; }",
                },
            ),
            (
                "3. Patch both `web/modal.html` and `web/modal.css` in parallel to satisfy every rule of `wcag22-frontend-audit`.",
                tc("write_file", {
                    "path": "web/modal.html",
                    "content": "<dialog id=\"confirm-dialog\" class=\"modal\" aria-labelledby=\"confirm-title\">\n  <form method=\"dialog\">\n    <h2 id=\"confirm-title\">Confirm</h2>\n    <button type=\"submit\" value=\"ok\">OK</button>\n  </form>\n</dialog>\n",
                })
                + "\n"
                + tc("write_file", {
                    "path": "web/modal.css",
                    "content": ".modal { transition: transform 200ms ease; }\nbutton:focus-visible { outline: 3px solid #1d4ed8; outline-offset: 2px; }\n@media (prefers-reduced-motion: reduce) { .modal { transition: none; } }\n",
                }),
                {"modal_html": {"status": "ok"}, "modal_css": {"status": "ok"}},
            ),
            (
                "4. Execute the skill's required `npm run test:wcag` verification command.",
                tc("run_command", {"cmd": "npm run test:wcag"}),
                {"exit_code": 0, "stdout": "WCAG 2.2 AA audit PASSED (0 errors, 0 warnings)."},
            ),
        ],
        "5. WCAG 2.2 skill checklist 100% satisfied and verified.",
        "Executed the **`wcag22-frontend-audit`** skill across `web/modal.html` and `web/modal.css`:\n- Migrated `<div class=\"modal\">` to native `<dialog aria-labelledby=\"confirm-title\">` with `<form method=\"dialog\">`.\n- Replaced `outline: none` with a high-contrast `:focus-visible` ring and added `@media (prefers-reduced-motion: reduce)`.\n- Verified via `npm run test:wcag` (`0 errors, 0 warnings`).",
    ),
]
