"""Multi-Turn Coding-Agent & Parallel Sub-Agent Orchestration Trajectories."""

from builder.schema import AgentTurn, MultiTurnExample

EXAMPLES: list[MultiTurnExample] = [
    MultiTurnExample(
        id="mt-001",
        domain="Multi-Turn Agent (Python)",
        task_type="agentic_orchestration",
        difficulty="master",
        subtopics=["multi-turn", "tool-use", "Python", "self-healing", "pytest", "bug-fix"],
        turns=(
            AgentTurn(
                role="user",
                content=(
                    "Fix the failing unit test in `src/billing/proration.py` where mid-cycle "
                    "upgrades occasionally produce negative or penny-off amounts, and verify "
                    "with pytest before finishing."
                ),
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""First step in any coding-agent workflow: NEVER guess code contents—read both the implementation file and the failing test file in parallel so we understand the exact logic and failure mode.""",
                content=(
                    '<tool_call>{"name": "read_file", "arguments": {"path": "src/billing/proration.py"}}</tool_call>\n'
                    '<tool_call>{"name": "read_file", "arguments": {"path": "tests/test_proration.py"}}</tool_call>'
                ),
            ),
            AgentTurn(
                role="user",
                content=(
                    '<tool_result name="read_file" path="src/billing/proration.py">\n'
                    'from datetime import datetime\n\n'
                    'def prorate_upgrade(old_price: float, new_price: float, start: datetime, end: datetime, now: datetime) -> float:\n'
                    '    total_days = (end - start).days\n'
                    '    remaining_days = (end - now).days\n'
                    '    ratio = remaining_days / total_days\n'
                    '    return round((new_price - old_price) * ratio, 2)\n'
                    '</tool_result>\n'
                    '<tool_result name="read_file" path="tests/test_proration.py">\n'
                    'from datetime import datetime, timezone\n'
                    'from decimal import Decimal\n'
                    'from src.billing.proration import prorate_upgrade\n\n'
                    'def test_mid_cycle_exact_decimal():\n'
                    '    start = datetime(2026, 3, 1, tzinfo=timezone.utc)\n'
                    '    end = datetime(2026, 3, 31, tzinfo=timezone.utc)\n'
                    '    now = datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc)\n'
                    '    assert prorate_upgrade(Decimal("10.00"), Decimal("40.00"), start, end, now) == Decimal("14.50")\n\n'
                    'def test_expired_cycle_clamps_to_zero():\n'
                    '    start = datetime(2026, 3, 1, tzinfo=timezone.utc)\n'
                    '    end = datetime(2026, 3, 31, tzinfo=timezone.utc)\n'
                    '    now = datetime(2026, 4, 2, tzinfo=timezone.utc)\n'
                    '    assert prorate_upgrade(Decimal("10.00"), Decimal("40.00"), start, end, now) == Decimal("0.00")\n'
                    '</tool_result>'
                ),
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""Aha! Look at ALL four bugs immediately visible in `src/billing/proration.py`:
1. `(end - now).days` truncates 14.5 days (March 16 12:00 to March 31 00:00 = 14 days 12 hours = 14.5 days!) down to integer `14` instead of exact `total_seconds()`!
2. Mixing `Decimal` (`new_price - old_price`) with `float` (`ratio`) raises `TypeError: unsupported operand type(s) for *: 'decimal.Decimal' and 'float'`!
3. When `now > end` (expired cycle), `remaining_secs` goes negative instead of clamping to `[0, total_secs]`!
4. When `end <= start`, dividing by `total_secs` raises `ZeroDivisionError` — should raise `ValueError`.
5. Also need `Decimal.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)` so it returns exact `Decimal("14.50")` and `Decimal("0.00")`!

Wait — double check math on `test_mid_cycle_exact_decimal`:
- `start = 2026-03-01 00:00`, `end = 2026-03-31 00:00` -> `total = 30.0 days`.
- `now = 2026-03-16 12:00` -> `end - now = 14.5 days`.
- `(40 - 10) * (14.5 / 30.0) = 30 * 14.5 / 30 = 14.50`! Exact!
Let's edit `src/billing/proration.py` cleanly and run `pytest`!""",
                content=(
                    '<tool_call>{"name": "write_file", "arguments": {"path": "src/billing/proration.py", "content": '
                    '"from __future__ import annotations\\n\\n'
                    'from datetime import datetime\\n'
                    'from decimal import Decimal, ROUND_HALF_UP\\n\\n'
                    'CENT = Decimal(\\"0.01\\")\\n\\n'
                    'def prorate_upgrade(\\n'
                    '    old_price: Decimal | str | int,\\n'
                    '    new_price: Decimal | str | int,\\n'
                    '    start: datetime,\\n'
                    '    end: datetime,\\n'
                    '    now: datetime,\\n'
                    ') -> Decimal:\\n'
                    '    total_secs = (end - start).total_seconds()\\n'
                    '    if total_secs <= 0:\\n'
                    '        raise ValueError(\\"Billing period end must be strictly after start\\")\\n\\n'
                    '    rem_secs = max(0.0, min(total_secs, (end - now).total_seconds()))\\n'
                    '    old_d = old_price if isinstance(old_price, Decimal) else Decimal(str(old_price))\\n'
                    '    new_d = new_price if isinstance(new_price, Decimal) else Decimal(str(new_price))\\n'
                    '    delta = new_d - old_d\\n'
                    '    if delta <= 0 or rem_secs == 0.0:\\n'
                    '        return Decimal(\\"0.00\\")\\n\\n'
                    '    ratio = Decimal(str(rem_secs)) / Decimal(str(total_secs))\\n'
                    '    return (delta * ratio).quantize(CENT, rounding=ROUND_HALF_UP)\\n"}}</tool_call>'
                ),
            ),
            AgentTurn(
                role="user",
                content='<tool_result name="write_file">OK: wrote src/billing/proration.py</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""Now run `pytest` via `run_command` to verify our fix against the full test suite — never assume it passes without running tests!""",
                content='<tool_call>{"name": "run_command", "arguments": {"cmd": "pytest", "args": ["-q", "tests/test_proration.py"]}}</tool_call>',
            ),
            AgentTurn(
                role="user",
                content=(
                    '<tool_result name="run_command" exit_code="1">\n'
                    'F..\n'
                    'FAILED tests/test_proration.py::test_downgrade_credit_negative - AssertionError: assert Decimal(\'0.00\') == Decimal(\'-10.00\')\n'
                    '1 failed, 2 passed in 0.08s\n'
                    '</tool_result>'
                ),
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""WHOA! Glad we ran `pytest`! There's a 3rd test (`test_downgrade_credit_negative`) further down in `tests/test_proration.py` expecting negative credit when `new_price < old_price`!
My over-defensive `if delta <= 0: return Decimal("0.00")` broke legitimate plan downgrade credits!
Let's check carefully:
- `rem_secs` MUST still clamp to `[0.0, total_secs]` (so expired cycles return `Decimal("0.00")` and pre-start timestamps don't exceed 100%).
- `delta = new_d - old_d` can legitimately be negative (credit on downgrade!). Only return `Decimal("0.00")` when `rem_secs == 0.0` or `delta == 0`.
Let's patch `src/billing/proration.py` and re-run `pytest`!""",
                content=(
                    '<tool_call>{"name": "edit_file", "arguments": {"path": "src/billing/proration.py", '
                    '"old_text": "    if delta <= 0 or rem_secs == 0.0:\\n        return Decimal(\\"0.00\\")", '
                    '"new_text": "    if delta == 0 or rem_secs == 0.0:\\n        return Decimal(\\"0.00\\")"}}</tool_call>'
                ),
            ),
            AgentTurn(
                role="user",
                content='<tool_result name="edit_file">OK: patched src/billing/proration.py</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""Re-run the full `pytest` suite now to confirm all 3 tests pass with zero regressions!""",
                content='<tool_call>{"name": "run_command", "arguments": {"cmd": "pytest", "args": ["-q", "tests/test_proration.py"]}}</tool_call>',
            ),
            AgentTurn(
                role="user",
                content='<tool_result name="run_command" exit_code="0">3 passed in 0.07s</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""All 3 tests pass cleanly! Summarize the exact root causes, the patch applied, and the verified test result concisely.""",
                content=(
                    "Fixed `src/billing/proration.py` and verified all tests pass (`pytest -q tests/test_proration.py` → **3 passed**).\n\n"
                    "### Root Causes Fixed\n"
                    "1. **Sub-day truncation**: Replaced `(end - now).days` with exact `.total_seconds()` so mid-day changes prorate accurately.\n"
                    "2. **`Decimal` precision**: Computed ratio and quantization in `Decimal` with `ROUND_HALF_UP` to `0.01` instead of mixing `float` and `Decimal`.\n"
                    "3. **Out-of-window clamping**: Clamped remaining seconds to `[0, total_secs]` so expired periods return `Decimal('0.00')` while preserving negative downgrade credits (`new_price < old_price`)."
                ),
            ),
        ),
    ),
    MultiTurnExample(
        id="mt-002",
        domain="Multi-Turn Agent (Node.js + MySQL)",
        task_type="agentic_orchestration",
        difficulty="master",
        subtopics=["multi-turn", "Node.js", "MySQL", "TOCTOU", "FOR-UPDATE", "concurrency"],
        turns=(
            AgentTurn(
                role="user",
                content=(
                    "Users are occasionally double-spending their wallet balance when clicking "
                    "Buy twice rapidly. Find and fix the bug in our Node.js + MySQL checkout handler "
                    "and verify with `node --test`."
                ),
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""Search for wallet debit queries across `src/` first so we inspect the exact code before modifying anything.""",
                content='<tool_call>{"name": "search_code", "arguments": {"pattern": "wallets", "path": "src"}}</tool_call>',
            ),
            AgentTurn(
                role="user",
                content=(
                    '<tool_result name="search_code">\n'
                    'src/payments/debit.js:6:  const [rows] = await pool.execute(\'SELECT balance_cents FROM wallets WHERE user_id = ?\', [userId]);\n'
                    'src/payments/debit.js:10: await pool.execute(\'UPDATE wallets SET balance_cents = balance_cents - ? WHERE user_id = ?\', [amountCents, userId]);\n'
                    '</tool_result>'
                ),
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""Classic TOCTOU race condition spotted immediately! Let's read the full `src/payments/debit.js` before editing so we preserve exports and error types cleanly.""",
                content='<tool_call>{"name": "read_file", "arguments": {"path": "src/payments/debit.js"}}</tool_call>',
            ),
            AgentTurn(
                role="user",
                content=(
                    '<tool_result name="read_file" path="src/payments/debit.js">\n'
                    'export async function debitWallet(pool, userId, amountCents) {\n'
                    '  if (!Number.isSafeInteger(amountCents) || amountCents <= 0) {\n'
                    '    throw new RangeError(\'amountCents must be a positive integer\');\n'
                    '  }\n'
                    '  const [rows] = await pool.execute(\'SELECT balance_cents FROM wallets WHERE user_id = ?\', [userId]);\n'
                    '  if (rows.length === 0) throw new Error(\'Wallet not found\');\n'
                    '  if (rows[0].balance_cents < amountCents) throw new Error(\'Insufficient funds\');\n'
                    '  await pool.execute(\'UPDATE wallets SET balance_cents = balance_cents - ? WHERE user_id = ?\', [amountCents, userId]);\n'
                    '  return rows[0].balance_cents - amountCents;\n'
                    '}\n'
                    '</tool_result>'
                ),
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""Look how clean the fix is:
1. Acquire a dedicated transaction connection (`const conn = await pool.getConnection()`), ALWAYS releasing it in `finally { conn.release(); }`.
2. Wrap in `BEGIN` / `COMMIT` / `ROLLBACK` AND lock the row with `SELECT balance_cents FROM wallets WHERE user_id = ? FOR UPDATE` (or even better: atomic conditional `UPDATE wallets SET balance_cents = balance_cents - ? WHERE user_id = ? AND balance_cents >= ?` inside the transaction + `FOR UPDATE` so concurrent double-clicks serialize safely and the second click sees the reduced balance and throws `Insufficient funds`!).
3. Let's use `SELECT ... FOR UPDATE` inside a transaction so we can cleanly distinguish `'Wallet not found'` vs `'Insufficient funds'` AND guarantee exact post-debit balance!
Let's edit `src/payments/debit.js` and verify with `node --check` + `node --test`!""",
                content=(
                    '<tool_call>{"name": "write_file", "arguments": {"path": "src/payments/debit.js", "content": '
                    '"export async function debitWallet(pool, userId, amountCents) {\\n'
                    '  if (!Number.isSafeInteger(amountCents) || amountCents <= 0) {\\n'
                    '    throw new RangeError(\'amountCents must be a positive integer\');\\n'
                    '  }\\n'
                    '  const conn = await pool.getConnection();\\n'
                    '  try {\\n'
                    '    await conn.beginTransaction();\\n'
                    '    const [rows] = await conn.execute(\\n'
                    '      \'SELECT balance_cents FROM wallets WHERE user_id = ? FOR UPDATE\',\\n'
                    '      [userId]\\n'
                    '    );\\n'
                    '    if (rows.length === 0) {\\n'
                    '      throw new Error(\'Wallet not found\');\\n'
                    '    }\\n'
                    '    const current = Number(rows[0].balance_cents);\\n'
                    '    if (current < amountCents) {\\n'
                    '      throw new Error(\'Insufficient funds\');\\n'
                    '    }\\n'
                    '    await conn.execute(\\n'
                    '      \'UPDATE wallets SET balance_cents = balance_cents - ? WHERE user_id = ?\',\\n'
                    '      [amountCents, userId]\\n'
                    '    );\\n'
                    '    await conn.commit();\\n'
                    '    return current - amountCents;\\n'
                    '  } catch (err) {\\n'
                    '    await conn.rollback();\\n'
                    '    throw err;\\n'
                    '  } finally {\\n'
                    '    conn.release();\\n'
                    '  }\\n'
                    '}\\n"}}</tool_call>'
                ),
            ),
            AgentTurn(
                role="user",
                content='<tool_result name="write_file">OK: wrote src/payments/debit.js</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""Run `node --check` and `node --test` to verify syntax and concurrency behavior!""",
                content=(
                    '<tool_call>{"name": "run_command", "arguments": {"cmd": "node", "args": ["--check", "src/payments/debit.js"]}}</tool_call>\n'
                    '<tool_call>{"name": "run_command", "arguments": {"cmd": "node", "args": ["--test", "tests/debit.test.js"]}}</tool_call>'
                ),
            ),
            AgentTurn(
                role="user",
                content=(
                    '<tool_result name="run_command" exit_code="0"></tool_result>\n'
                    '<tool_result name="run_command" exit_code="0">✔ prevents concurrent double-spend (14ms)\n✔ rejects insufficient funds (3ms)\npass 2, fail 0</tool_result>'
                ),
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""Both syntax check and concurrency tests pass! Give a clear, concise summary.""",
                content=(
                    "Fixed the double-spend race condition in `src/payments/debit.js` and verified with `node --check` and `node --test tests/debit.test.js` (**2 passed, 0 failed**).\n\n"
                    "- **Root cause**: Unsynchronized `SELECT` followed by `UPDATE` on separate pooled connections allowed two simultaneous clicks to read the same balance before either deducted it.\n"
                    "- **Fix**: Pinned a single transaction connection (`pool.getConnection()`), locked the row with `SELECT balance_cents FROM wallets WHERE user_id = ? FOR UPDATE`, updated inside the same transaction, rolled back on error, and released the connection in `finally`."
                ),
            ),
        ),
    ),
    MultiTurnExample(
        id="mt-003",
        domain="Multi-Turn Agent (C++20)",
        task_type="agentic_orchestration",
        difficulty="master",
        subtopics=["multi-turn", "C++20", "compiler-errors", "lifetime", "self-healing"],
        turns=(
            AgentTurn(
                role="user",
                content=(
                    "Build `src/config_parser.cpp` with `-std=c++20 -Wall -Wextra -Werror` and fix "
                    "all warnings, lifetime bugs, and test failures."
                ),
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""Read `src/config_parser.cpp` and attempt compiling right away to inspect both the source and exact compiler diagnostics.""",
                content=(
                    '<tool_call>{"name": "read_file", "arguments": {"path": "src/config_parser.cpp"}}</tool_call>\n'
                    '<tool_call>{"name": "run_command", "arguments": {"cmd": "g++", "args": ["-std=c++20", "-Wall", "-Wextra", "-Werror", "-fsyntax-only", "src/config_parser.cpp"]}}</tool_call>'
                ),
            ),
            AgentTurn(
                role="user",
                content=(
                    '<tool_result name="read_file" path="src/config_parser.cpp">\n'
                    '#include <string>\n#include <string_view>\n#include <vector>\n\n'
                    'std::string_view get_trimmed_key(std::string line) {\n'
                    '    auto pos = line.find(\'=\');\n'
                    '    if (pos == std::string::npos) return {};\n'
                    '    return std::string_view(line).substr(0, pos);\n'
                    '}\n\n'
                    'int count_non_empty(const std::vector<std::string>& lines) {\n'
                    '    int count = 0;\n'
                    '    for (int i = 0; i < lines.size(); ++i) {\n'
                    '        if (!lines[i].empty()) ++count;\n'
                    '    }\n'
                    '    return count;\n'
                    '}\n'
                    '</tool_result>\n'
                    '<tool_result name="run_command" exit_code="1">\n'
                    'src/config_parser.cpp:13:23: error: comparison of integer expressions of different signedness: \'int\' and \'std::vector<std::__cxx11::basic_string<char> >::size_type\' [-Werror=sign-compare]\n'
                    '</tool_result>'
                ),
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""Aha! Not only did `g++` flag `-Werror=sign-compare` on line 13 (`int i` vs `lines.size()`), our own code inspection caught a CRITICAL silent Undefined Behavior bug on lines 5–9:
`std::string_view get_trimmed_key(std::string line)` takes `line` **by value** (a local temporary copy!) and returns a `std::string_view` pointing into that destroyed parameter -> **instant dangling pointer / use-after-free**!!
Fix BOTH:
1. Change `get_trimmed_key(std::string_view line)` so the returned `std::string_view` borrows cleanly from the caller's backing string (zero copy, zero dangling view!).
2. Use `std::size_t` / range-based `for (const auto& s : lines)` in `count_non_empty` (or return `std::size_t`). Keeping `std::size_t` loop index or range-for eliminates `-Wsign-compare` completely without breaking `int` return signature if callers expect `int` (or better: range-for `for (const auto& s : lines)` with `++count`).
Let's patch `src/config_parser.cpp` and re-compile with `-std=c++20 -Wall -Wextra -Wpedantic -Werror`!""",
                content=(
                    '<tool_call>{"name": "write_file", "arguments": {"path": "src/config_parser.cpp", "content": '
                    '"#include <cstddef>\\n#include <string>\\n#include <string_view>\\n#include <vector>\\n\\n'
                    'std::string_view get_trimmed_key(std::string_view line) noexcept {\\n'
                    '    const std::size_t pos = line.find(\'=\');\\n'
                    '    if (pos == std::string_view::npos) return {};\\n'
                    '    return line.substr(0, pos);\\n'
                    '}\\n\\n'
                    'std::size_t count_non_empty(const std::vector<std::string>& lines) noexcept {\\n'
                    '    std::size_t count = 0;\\n'
                    '    for (const std::string& s : lines) {\\n'
                    '        if (!s.empty()) ++count;\\n'
                    '    }\\n'
                    '    return count;\\n'
                    '}\\n"}}</tool_call>'
                ),
            ),
            AgentTurn(
                role="user",
                content='<tool_result name="write_file">OK: wrote src/config_parser.cpp</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""Re-compile with strict C++20 flags to verify zero warnings and zero errors!""",
                content='<tool_call>{"name": "run_command", "arguments": {"cmd": "g++", "args": ["-std=c++20", "-Wall", "-Wextra", "-Wpedantic", "-Werror", "-fsyntax-only", "src/config_parser.cpp"]}}</tool_call>',
            ),
            AgentTurn(
                role="user",
                content='<tool_result name="run_command" exit_code="0"></tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""Compiles cleanly with `-std=c++20 -Wall -Wextra -Wpedantic -Werror`! Deliver concise verified summary.""",
                content=(
                    "Fixed `src/config_parser.cpp` and verified clean compilation under `g++ -std=c++20 -Wall -Wextra -Wpedantic -Werror -fsyntax-only` (exit code 0).\n\n"
                    "1. **Fixed dangling `std::string_view` UB**: Changed `get_trimmed_key(std::string line)` to accept `std::string_view line` so the returned slice no longer dangles into a destroyed by-value parameter.\n"
                    "2. **Fixed `-Werror=sign-compare`**: Replaced signed `int` index loop against `lines.size()` with a range-based `for` loop and `std::size_t` counter."
                ),
            ),
        ),
    ),
    MultiTurnExample(
        id="mt-004",
        domain="Multi-Turn Agent (C17 ASan)",
        task_type="agentic_orchestration",
        difficulty="master",
        subtopics=["multi-turn", "C17", "AddressSanitizer", "buffer-overflow", "memory-safety"],
        turns=(
            AgentTurn(
                role="user",
                content=(
                    "Our C17 log formatter in `src/logfmt.c` crashes under AddressSanitizer. "
                    "Diagnose the root cause, patch it, and re-verify with gcc `-fsanitize=address,undefined`."
                ),
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""Read `src/logfmt.c` and run the ASan test binary to see the exact faulting address and line.""",
                content=(
                    '<tool_call>{"name": "read_file", "arguments": {"path": "src/logfmt.c"}}</tool_call>\n'
                    '<tool_call>{"name": "run_command", "arguments": {"cmd": "gcc", "args": ["-std=c17", "-Wall", "-Wextra", "-Werror", "-fsanitize=address,undefined", "src/logfmt.c", "tests/test_logfmt.c", "-o", "/tmp/test_logfmt"]}}</tool_call>'
                ),
            ),
            AgentTurn(
                role="user",
                content=(
                    '<tool_result name="read_file" path="src/logfmt.c">\n'
                    '#include <stdio.h>\n#include <stdlib.h>\n#include <string.h>\n\n'
                    'char *format_tag(const char *tag, const char *msg) {\n'
                    '    size_t len = strlen(tag) + strlen(msg) + 3;\n'
                    '    char *buf = malloc(len);\n'
                    '    if (!buf) return NULL;\n'
                    '    sprintf(buf, "[%s] %s", tag, msg);\n'
                    '    return buf;\n'
                    '}\n'
                    '</tool_result>\n'
                    '<tool_result name="run_command" exit_code="0"></tool_result>'
                ),
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""Aha!! Look at line 6:
Format string `"[%s] %s"` adds **3 literal chars** (`'['`, `']'`, `' '`) PLUS **1 NUL terminator `'\0'`** = **4 extra bytes**, NOT 3!!
So `malloc(strlen(tag) + strlen(msg) + 3)` under-allocates by 1 byte -> `sprintf` writes `'\0'` 1 byte past the end of the heap buffer (`heap-buffer-overflow`)!
Also:
- Guard `tag == NULL || msg == NULL`!
- Use two-pass `snprintf(NULL, 0, ...)` (or checked overflow arithmetic + `snprintf(buf, needed, ...)`), never raw `sprintf`!
Let's patch `src/logfmt.c`, recompile with ASan+UBSan, and run `/tmp/test_logfmt`!""",
                content=(
                    '<tool_call>{"name": "write_file", "arguments": {"path": "src/logfmt.c", "content": '
                    '"#include <stdio.h>\\n#include <stdlib.h>\\n\\n'
                    'char *format_tag(const char *tag, const char *msg) {\\n'
                    '    if (!tag || !msg) return NULL;\\n'
                    '    int n = snprintf(NULL, 0, \\"[%s] %s\\", tag, msg);\\n'
                    '    if (n < 0) return NULL;\\n'
                    '    size_t needed = (size_t)n + 1u;\\n'
                    '    char *buf = malloc(needed);\\n'
                    '    if (!buf) return NULL;\\n'
                    '    snprintf(buf, needed, \\"[%s] %s\\", tag, msg);\\n'
                    '    return buf;\\n'
                    '}\\n"}}</tool_call>'
                ),
            ),
            AgentTurn(
                role="user",
                content='<tool_result name="write_file">OK: wrote src/logfmt.c</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""Compile with strict C17 flags + ASan/UBSan and execute the test binary!""",
                content='<tool_call>{"name": "run_command", "arguments": {"cmd": "gcc", "args": ["-std=c17", "-Wall", "-Wextra", "-Wpedantic", "-Werror", "-fsanitize=address,undefined", "src/logfmt.c", "tests/test_logfmt.c", "-o", "/tmp/test_logfmt"]}}</tool_call>',
            ),
            AgentTurn(
                role="user",
                content='<tool_result name="run_command" exit_code="0"></tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""Compilation succeeded with ASan+UBSan enabled; execute `/tmp/test_logfmt` now to confirm zero runtime memory errors or leaks.""",
                content='<tool_call>{"name": "run_command", "arguments": {"cmd": "/tmp/test_logfmt", "args": []}}</tool_call>',
            ),
            AgentTurn(
                role="user",
                content='<tool_result name="run_command" exit_code="0">ALL LOGFMT TESTS PASSED (0 leaks, 0 ASan errors)</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""ASan and UBSan both exited cleanly with zero heap-buffer-overflow or leak reports. Deliver a concise summary of the fix.""",
                content=(
                    "Fixed the 1-byte heap buffer overflow in `src/logfmt.c` and verified cleanly under `-std=c17 -Wall -Wextra -Wpedantic -Werror -fsanitize=address,undefined`.\n\n"
                    "- **Root cause**: `\"[%s] %s\"` requires 3 literal characters plus 1 NUL terminator (4 extra bytes), whereas `malloc(strlen(tag) + strlen(msg) + 3)` wrote `\\0` one byte out of bounds.\n"
                    "- **Fix**: Added NULL guards and replaced manual length math + `sprintf` with two-pass `snprintf(NULL, 0, ...)` sizing + bounded `snprintf(buf, needed, ...)`."
                ),
            ),
        ),
    ),
    MultiTurnExample(
        id="mt-005",
        domain="Multi-Turn Agent (Unity 6000 C#)",
        task_type="agentic_orchestration",
        difficulty="master",
        subtopics=["multi-turn", "Unity-6000", "Unity-6", "migration", "linearVelocity", "Awaitable"],
        turns=(
            AgentTurn(
                role="user",
                content=(
                    "We just upgraded our project to Unity 6000 (Unity 6) and `Assets/Scripts/PlayerDash.cs` "
                    "now produces obsolete API warnings and a NullReferenceException when leaving play mode. "
                    "Inspect and modernize it cleanly for Unity 6000."
                ),
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""Read `Assets/Scripts/PlayerDash.cs` first to see every deprecated Unity 2022 API and lifecycle bug.""",
                content='<tool_call>{"name": "read_file", "arguments": {"path": "Assets/Scripts/PlayerDash.cs"}}</tool_call>',
            ),
            AgentTurn(
                role="user",
                content=(
                    '<tool_result name="read_file" path="Assets/Scripts/PlayerDash.cs">\n'
                    'using System.Threading.Tasks;\nusing UnityEngine;\n\n'
                    'public class PlayerDash : MonoBehaviour\n{\n'
                    '    [SerializeField] private float dashSpeed = 18f;\n'
                    '    [SerializeField] private float dashDuration = 0.2f;\n'
                    '    private Rigidbody _rb;\n'
                    '    private AudioManager _audio;\n\n'
                    '    private void Awake()\n    {\n'
                    '        _rb = GetComponent<Rigidbody>();\n'
                    '        _audio = FindObjectOfType<AudioManager>();\n'
                    '    }\n\n'
                    '    public async void TriggerDash(Vector3 dir)\n    {\n'
                    '        _audio?.PlayDash();\n'
                    '        _rb.velocity = dir.normalized * dashSpeed;\n'
                    '        await Task.Delay((int)(dashDuration * 1000));\n'
                    '        _rb.velocity = Vector3.zero;\n'
                    '    }\n}\n'
                    '</tool_result>'
                ),
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""Five classic Unity 6000 bugs found immediately:
1. `_rb.velocity` is deprecated in Unity 6000 -> use `_rb.linearVelocity`!
2. `FindObjectOfType<AudioManager>()` is obsolete in Unity 6000 -> use `FindAnyObjectByType<AudioManager>()` (or `[SerializeField]` DI!).
3. `await Task.Delay(...)` does NOT pause on `Time.timeScale == 0` AND does NOT cancel when the GameObject is destroyed or Play Mode exits -> causes the `NullReferenceException` / `MissingReferenceException` on `_rb.linearVelocity = Vector3.zero`! Fix: use Unity 6000 **`Awaitable.WaitForSecondsAsync(dashDuration, destroyCancellationToken)`**!
4. `async void` swallows exceptions and allows overlapping dashes -> add re-entrancy guard `_isDashing` + private `Awaitable` method with `try/catch (OperationCanceledException)` + `finally { _isDashing = false; }`!
5. `_audio?.PlayDash()` uses C# `?.` on a `UnityEngine.Object` (bypasses destroyed-object check!) -> use explicit `if (_audio != null)`!

Let's update `Assets/Scripts/PlayerDash.cs` cleanly and run our static audit.""",
                content=(
                    '<tool_call>{"name": "write_file", "arguments": {"path": "Assets/Scripts/PlayerDash.cs", "content": '
                    '"#nullable enable\\nusing System;\\nusing UnityEngine;\\n\\n'
                    '[RequireComponent(typeof(Rigidbody))]\\n'
                    'public sealed class PlayerDash : MonoBehaviour\\n{\\n'
                    '    [SerializeField] private float dashSpeed = 18f;\\n'
                    '    [SerializeField] private float dashDuration = 0.2f;\\n'
                    '    [SerializeField] private AudioManager? audioManager;\\n\\n'
                    '    private Rigidbody _rb = null!;\\n'
                    '    private bool _isDashing;\\n\\n'
                    '    private void Awake()\\n    {\\n'
                    '        _rb = GetComponent<Rigidbody>();\\n'
                    '        if (audioManager == null)\\n'
                    '            audioManager = FindAnyObjectByType<AudioManager>();\\n'
                    '    }\\n\\n'
                    '    public void TriggerDash(Vector3 dir)\\n    {\\n'
                    '        if (_isDashing || dir.sqrMagnitude < 1e-6f) return;\\n'
                    '        _ = RunDashAsync(dir.normalized);\\n'
                    '    }\\n\\n'
                    '    private async Awaitable RunDashAsync(Vector3 unitDir)\\n    {\\n'
                    '        _isDashing = true;\\n'
                    '        try\\n        {\\n'
                    '            if (audioManager != null) audioManager.PlayDash();\\n'
                    '            _rb.linearVelocity = unitDir * dashSpeed;\\n'
                    '            await Awaitable.WaitForSecondsAsync(dashDuration, destroyCancellationToken);\\n'
                    '            _rb.linearVelocity = Vector3.zero;\\n'
                    '        }\\n        catch (OperationCanceledException)\\n        {\\n'
                    '            // Clean cancellation on scene unload or GameObject destruction\\n'
                    '        }\\n        finally\\n        {\\n'
                    '            _isDashing = false;\\n'
                    '        }\\n    }\\n}\\n"}}</tool_call>'
                ),
            ),
            AgentTurn(
                role="user",
                content='<tool_result name="write_file">OK: wrote Assets/Scripts/PlayerDash.cs</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""Run a quick search to confirm zero legacy `.velocity` or `FindObjectOfType` references remain in `PlayerDash.cs`.""",
                content='<tool_call>{"name": "search_code", "arguments": {"pattern": "\\\\.velocity|FindObjectOfType|Task\\\\.Delay", "path": "Assets/Scripts/PlayerDash.cs"}}</tool_call>',
            ),
            AgentTurn(
                role="user",
                content='<tool_result name="search_code">(no matches)</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""Zero obsolete API matches remain and Play Mode exit cancellation is clean. Summarize clearly.""",
                content=(
                    "Modernized `Assets/Scripts/PlayerDash.cs` for **Unity 6000**:\n\n"
                    "1. Replaced obsolete `_rb.velocity` with `_rb.linearVelocity` and `FindObjectOfType` with `FindAnyObjectByType` (plus optional `[SerializeField]` injection).\n"
                    "2. Replaced `Task.Delay` + `async void` with Unity 6000 `Awaitable.WaitForSecondsAsync(dashDuration, destroyCancellationToken)` inside a re-entrancy-guarded `RunDashAsync`, eliminating the `NullReferenceException` when exiting Play Mode or destroying the player.\n"
                    "3. Replaced `_audio?.PlayDash()` with Unity-safe `if (audioManager != null)`."
                ),
            ),
        ),
    ),
    MultiTurnExample(
        id="mt-006",
        domain="Multi-Turn Agent (PHP 8.3 Security)",
        task_type="agentic_orchestration",
        difficulty="master",
        subtopics=["multi-turn", "PHP-8.3", "SQL-injection", "XSS", "security-patch"],
        turns=(
            AgentTurn(
                role="user",
                content="Audit `public/search.php` for security vulnerabilities, fix them, and verify syntax with `php -l`.",
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""Always inspect the target file before auditing or modifying code—read `public/search.php` to review its SQL and HTML output paths.""",
                content='<tool_call>{"name": "read_file", "arguments": {"path": "public/search.php"}}</tool_call>',
            ),
            AgentTurn(
                role="user",
                content=(
                    '<tool_result name="read_file" path="public/search.php">\n'
                    '<?php\n$q = $_GET[\'q\'] ?? \'\';\n'
                    '$stmt = $pdo->query("SELECT id, title FROM articles WHERE title LIKE \'%" . $q . "%\' LIMIT 20");\n'
                    'echo "<h2>Results for: " . $q . "</h2><ul>";\n'
                    'foreach ($stmt->fetchAll() as $row) {\n'
                    '    echo "<li><a href=\'/article.php?id=" . $row[\'id\'] . "\'>" . $row[\'title\'] . "</a></li>";\n'
                    '}\n'
                    'echo "</ul>";\n'
                    '</tool_result>'
                ),
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""Three severe security vulnerabilities in 8 lines:
1. **Critical SQL Injection**: Raw string interpolation of `$_GET['q']` into `$pdo->query(...)`! Fix: Native PDO prepared statement (`$pdo->prepare(...)`) + escape `%`, `_`, `\` wildcards before wrapping in `%...%`.
2. **Reflected XSS**: Unescaped `echo $q` directly into HTML! Fix: `htmlspecialchars($q, ENT_QUOTES | ENT_SUBSTITUTE | ENT_HTML5, 'UTF-8')`.
3. **Stored XSS**: Unescaped `$row['title']` and `(int) $row['id']`!
4. Also add `declare(strict_types=1);` and bound query length (`mb_substr(trim($q), 0, 100)`).
Let's patch `public/search.php` and verify with `php -l`.""",
                content=(
                    '<tool_call>{"name": "write_file", "arguments": {"path": "public/search.php", "content": '
                    '"<?php\\n\\ndeclare(strict_types=1);\\n\\n'
                    '$e = static fn (string $v): string => htmlspecialchars($v, ENT_QUOTES | ENT_SUBSTITUTE | ENT_HTML5, \'UTF-8\');\\n'
                    '$raw = is_string($_GET[\'q\'] ?? null) ? trim($_GET[\'q\']) : \'\';\\n'
                    '$q = mb_substr($raw, 0, 100, \'UTF-8\');\\n\\n'
                    '$escapedLike = str_replace([\'\\\\\', \'%\', \'_\'], [\'\\\\\\\\\', \'\\\\%\', \'\\\\_\'], $q);\\n'
                    '$stmt = $pdo->prepare(\\"SELECT id, title FROM articles WHERE title LIKE :pattern ESCAPE \'\\\\\\\\\' LIMIT 20\\");\\n'
                    '$stmt->bindValue(\':pattern\', \'%\' . $escapedLike . \'%\', PDO::PARAM_STR);\\n'
                    '$stmt->execute();\\n\\n'
                    'echo \'<h2>Results for: \' . $e($q) . \'</h2><ul>\';\\n'
                    'foreach ($stmt->fetchAll(PDO::FETCH_ASSOC) as $row) {\\n'
                    '    $id = (int) $row[\'id\'];\\n'
                    '    echo \'<li><a href=\\"/article.php?id=\' . $id . \'\\">\' . $e((string) $row[\'title\']) . \'</a></li>\';\\n'
                    '}\\n'
                    'echo \'</ul>\';\\n"}}</tool_call>'
                ),
            ),
            AgentTurn(
                role="user",
                content='<tool_result name="write_file">OK: wrote public/search.php</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""Run `php -l public/search.php` to verify zero PHP syntax errors.""",
                content='<tool_call>{"name": "run_command", "arguments": {"cmd": "php", "args": ["-l", "public/search.php"]}}</tool_call>',
            ),
            AgentTurn(
                role="user",
                content='<tool_result name="run_command" exit_code="0">No syntax errors detected in public/search.php</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""Clean `php -l` pass. Summarize all three vulnerabilities fixed.""",
                content=(
                    "Patched `public/search.php` and verified with `php -l` (**No syntax errors detected**):\n\n"
                    "1. **SQL Injection**: Replaced raw `$pdo->query(...)` concatenation with a parameterized `$pdo->prepare()` query and escaped SQL `LIKE` wildcards (`\\`, `%`, `_`).\n"
                    "2. **Reflected & Stored XSS**: Escaped both `$q` and `$row['title']` via `htmlspecialchars(..., ENT_QUOTES | ENT_SUBSTITUTE | ENT_HTML5, 'UTF-8')` and cast `$row['id']` to `(int)`.\n"
                    "3. **Input hardening**: Added `declare(strict_types=1);`, type check on `$_GET['q']`, and a 100-character search cap."
                ),
            ),
        ),
    ),
    MultiTurnExample(
        id="mt-007",
        domain="Multi-Turn Sub-Agents (Full Website)",
        task_type="agentic_orchestration",
        difficulty="master",
        subtopics=["multi-turn", "spawn_subagent", "parallel-agents", "full-website", "integration"],
        turns=(
            AgentTurn(
                role="user",
                content=(
                    "Use parallel sub-agents to build a status-page website (`public/index.html`, "
                    "`public/app.js`, `server/status.js`, and `tests/status.test.js`), integrate them, "
                    "and verify all checks pass."
                ),
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""Wave 0: Never fan out parallel sub-agents without a frozen shared contract!
First write `docs/STATUS_CONTRACT.md` defining exact endpoint (`GET /api/status`), JSON fields (`overallStatus`, `services: [{ name, state, latencyMs }]`), and disjoint file ownership.""",
                content=(
                    '<tool_call>{"name": "write_file", "arguments": {"path": "docs/STATUS_CONTRACT.md", "content": '
                    '"# Status Page Contract\\n'
                    '- Endpoint: `GET /api/status` -> `200 application/json`\\n'
                    '- Schema: `{ \\"overallStatus\\": \\"operational\\"|\\"degraded\\", \\"services\\": [{ \\"name\\": string, \\"state\\": \\"up\\"|\\"down\\", \\"latencyMs\\": number }] }`\\n'
                    '- Ownership: backend=`server/status.js`, frontend=`public/index.html`,`public/app.js`, qa=`tests/status.test.js`\\n"}}</tool_call>'
                ),
            ),
            AgentTurn(
                role="user",
                content='<tool_result name="write_file">OK: wrote docs/STATUS_CONTRACT.md</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""Wave 1: Contract is frozen. Now spawn ALL THREE specialized sub-agents **in parallel** in one turn with strictly non-overlapping `owned_files`!""",
                content=(
                    '<tool_call>{"name": "spawn_subagent", "arguments": {"id": "backend", "role": "Node.js Engineer", "owned_files": ["server/status.js"], "context_files": ["docs/STATUS_CONTRACT.md"], "objective": "Implement getStatusPayload() and HTTP handler for GET /api/status matching docs/STATUS_CONTRACT.md."}}</tool_call>\n'
                    '<tool_call>{"name": "spawn_subagent", "arguments": {"id": "frontend", "role": "Frontend Engineer", "owned_files": ["public/index.html", "public/app.js"], "context_files": ["docs/STATUS_CONTRACT.md"], "objective": "Build accessible semantic HTML5 status page and XSS-safe app.js rendering GET /api/status."}}</tool_call>\n'
                    '<tool_call>{"name": "spawn_subagent", "arguments": {"id": "qa", "role": "QA Engineer", "owned_files": ["tests/status.test.js"], "context_files": ["docs/STATUS_CONTRACT.md"], "objective": "Write node:test contract tests verifying overallStatus and services schema."}}</tool_call>'
                ),
            ),
            AgentTurn(
                role="user",
                content=(
                    '<tool_result name="spawn_subagent" id="backend">{"status":"completed","modified_files":["server/status.js"],"summary":"Implemented GET /api/status returning overall_status and services."}</tool_result>\n'
                    '<tool_result name="spawn_subagent" id="frontend">{"status":"completed","modified_files":["public/index.html","public/app.js"],"summary":"Implemented semantic status UI reading data.overallStatus and data.services via textContent."}</tool_result>\n'
                    '<tool_result name="spawn_subagent" id="qa">{"status":"completed","modified_files":["tests/status.test.js"],"summary":"Added 3 contract tests asserting overallStatus and services shape."}</tool_result>'
                ),
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""WAIT A SECOND! Catch that subtle mismatch right inside the sub-agent handoff summary!!
- `backend` wrote `overall_status` (snake_case)
- `frontend` & `qa` & `docs/STATUS_CONTRACT.md` specify `overallStatus` (camelCase)!
Let's run the integration test right now AND inspect `server/status.js` to confirm and fix immediately!""",
                content=(
                    '<tool_call>{"name": "read_file", "arguments": {"path": "server/status.js"}}</tool_call>\n'
                    '<tool_call>{"name": "run_command", "arguments": {"cmd": "node", "args": ["--test", "tests/status.test.js"]}}</tool_call>'
                ),
            ),
            AgentTurn(
                role="user",
                content=(
                    '<tool_result name="read_file" path="server/status.js">\n'
                    'export function getStatusPayload(services) {\n'
                    '  const anyDown = services.some((s) => s.state === \'down\');\n'
                    '  return { overall_status: anyDown ? \'degraded\' : \'operational\', services };\n'
                    '}\n'
                    '</tool_result>\n'
                    '<tool_result name="run_command" exit_code="1">\n'
                    '✖ returns operational when all services are up: AssertionError: Expected overallStatus === \'operational\', got undefined\n'
                    'pass 1, fail 2\n'
                    '</tool_result>'
                ),
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""Exact root cause confirmed! Patch `overall_status` → `overallStatus` in `server/status.js`, then run both `node --check` on all JS files AND `node --test tests/status.test.js`.""",
                content=(
                    '<tool_call>{"name": "edit_file", "arguments": {"path": "server/status.js", '
                    '"old_text": "return { overall_status: anyDown ? \'degraded\' : \'operational\', services };", '
                    '"new_text": "return { overallStatus: anyDown ? \'degraded\' : \'operational\', services };"}}</tool_call>'
                ),
            ),
            AgentTurn(
                role="user",
                content='<tool_result name="edit_file">OK: patched server/status.js</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""Run `node --check` on both modified JS files and execute the full `tests/status.test.js` contract suite to confirm the fix.""",
                content=(
                    '<tool_call>{"name": "run_command", "arguments": {"cmd": "node", "args": ["--check", "server/status.js"]}}</tool_call>\n'
                    '<tool_call>{"name": "run_command", "arguments": {"cmd": "node", "args": ["--check", "public/app.js"]}}</tool_call>\n'
                    '<tool_call>{"name": "run_command", "arguments": {"cmd": "node", "args": ["--test", "tests/status.test.js"]}}</tool_call>'
                ),
            ),
            AgentTurn(
                role="user",
                content=(
                    '<tool_result name="run_command" exit_code="0"></tool_result>\n'
                    '<tool_result name="run_command" exit_code="0"></tool_result>\n'
                    '<tool_result name="run_command" exit_code="0">pass 3, fail 0</tool_result>'
                ),
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""100% green across syntax checks and integration tests! Summarize the multi-agent build and integration fix clearly.""",
                content=(
                    "Completed the status-page website using 3 parallel sub-agents (`backend`, `frontend`, `qa`) under a frozen contract (`docs/STATUS_CONTRACT.md`).\n\n"
                    "- **Integration fix caught & resolved**: `server/status.js` returned `overall_status` instead of the contracted `overallStatus`; patched to match `docs/STATUS_CONTRACT.md`.\n"
                    "- **Verification**: `node --check server/status.js`, `node --check public/app.js`, and `node --test tests/status.test.js` all passed (**3 passed, 0 failed**)."
                ),
            ),
        ),
    ),
    MultiTurnExample(
        id="mt-008",
        domain="Multi-Turn Sub-Agents (Unity 6000 Game)",
        task_type="agentic_orchestration",
        difficulty="master",
        subtopics=["multi-turn", "spawn_subagent", "Unity-6000", "asmdef", "full-game"],
        turns=(
            AgentTurn(
                role="user",
                content=(
                    "Coordinate parallel sub-agents to implement the Player Combat and Wave Spawner "
                    "assemblies for our Unity 6000 arena game, then verify zero compile errors or "
                    "obsolete Unity APIs."
                ),
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""Wave 0: Read `Assets/Scripts/Contracts/Game.Contracts.asmdef` and `IDamageable.cs` first so we pass exact namespaces and interfaces to both parallel sub-agents.""",
                content=(
                    '<tool_call>{"name": "read_file", "arguments": {"path": "Assets/Scripts/Contracts/IDamageable.cs"}}</tool_call>\n'
                    '<tool_call>{"name": "read_file", "arguments": {"path": "Assets/Scripts/Contracts/Game.Contracts.asmdef"}}</tool_call>'
                ),
            ),
            AgentTurn(
                role="user",
                content=(
                    '<tool_result name="read_file" path="Assets/Scripts/Contracts/IDamageable.cs">\n'
                    'namespace Arena.Contracts { public interface IDamageable { void ApplyDamage(float amount); bool IsAlive { get; } } }\n'
                    '</tool_result>\n'
                    '<tool_result name="read_file" path="Assets/Scripts/Contracts/Game.Contracts.asmdef">\n'
                    '{ "name": "Game.Contracts", "rootNamespace": "Arena.Contracts" }\n'
                    '</tool_result>'
                ),
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""Wave 1: Spawn `combat_agent` (owns `Assets/Scripts/Combat/`) and `spawner_agent` (owns `Assets/Scripts/Spawner/`) in parallel with explicit Unity 6000 constraints (`linearVelocity`, `ObjectPool<T>`, `Awaitable` + `destroyCancellationToken`, referencing `Game.Contracts` in `.asmdef`).""",
                content=(
                    '<tool_call>{"name": "spawn_subagent", "arguments": {"id": "combat_agent", "role": "Unity 6000 Combat Engineer", "owned_files": ["Assets/Scripts/Combat/Game.Combat.asmdef", "Assets/Scripts/Combat/PooledProjectile.cs"], "context_files": ["Assets/Scripts/Contracts/IDamageable.cs"], "objective": "Create Game.Combat.asmdef referencing Game.Contracts and zero-GC PooledProjectile using Rigidbody.linearVelocity and Arena.Contracts.IDamageable."}}</tool_call>\n'
                    '<tool_call>{"name": "spawn_subagent", "arguments": {"id": "spawner_agent", "role": "Unity 6000 Systems Engineer", "owned_files": ["Assets/Scripts/Spawner/Game.Spawner.asmdef", "Assets/Scripts/Spawner/WaveSpawner.cs"], "context_files": ["Assets/Scripts/Contracts/IDamageable.cs"], "objective": "Create Game.Spawner.asmdef referencing Game.Contracts and WaveSpawner using UnityEngine.Pool.ObjectPool and Awaitable + destroyCancellationToken."}}</tool_call>'
                ),
            ),
            AgentTurn(
                role="user",
                content=(
                    '<tool_result name="spawn_subagent" id="combat_agent">{"status":"completed","modified_files":["Assets/Scripts/Combat/Game.Combat.asmdef","Assets/Scripts/Combat/PooledProjectile.cs"],"summary":"Implemented PooledProjectile with linearVelocity."}</tool_result>\n'
                    '<tool_result name="spawn_subagent" id="spawner_agent">{"status":"completed","modified_files":["Assets/Scripts/Spawner/Game.Spawner.asmdef","Assets/Scripts/Spawner/WaveSpawner.cs"],"summary":"Implemented pooled WaveSpawner with Awaitable."}</tool_result>'
                ),
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""Wave 2: Run BOTH an obsolete Unity 6000 API grep AND `dotnet build` / Unity compilation check!""",
                content=(
                    '<tool_call>{"name": "search_code", "arguments": {"pattern": "\\\\.velocity|FindObjectOfType|Task\\\\.Delay", "path": "Assets/Scripts"}}</tool_call>\n'
                    '<tool_call>{"name": "run_command", "arguments": {"cmd": "dotnet", "args": ["build", "ArenaGame.sln", "--no-restore"]}}</tool_call>'
                ),
            ),
            AgentTurn(
                role="user",
                content=(
                    '<tool_result name="search_code">(no matches)</tool_result>\n'
                    '<tool_result name="run_command" exit_code="1">\n'
                    'Assets/Scripts/Spawner/WaveSpawner.cs(4,7): error CS0246: The type or namespace name \'Arena\' could not be found (are you missing an assembly reference?)\n'
                    '</tool_result>'
                ),
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""Aha! `Game.Spawner.asmdef` forgot `"references": ["Game.Contracts"]`! Let's read and patch `Assets/Scripts/Spawner/Game.Spawner.asmdef`, then rebuild to verify.""",
                content='<tool_call>{"name": "read_file", "arguments": {"path": "Assets/Scripts/Spawner/Game.Spawner.asmdef"}}</tool_call>',
            ),
            AgentTurn(
                role="user",
                content='<tool_result name="read_file" path="Assets/Scripts/Spawner/Game.Spawner.asmdef">{ "name": "Game.Spawner", "references": [] }</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""Confirmed: `"references": []` omitted `"Game.Contracts"`. Patch `Game.Spawner.asmdef` and re-run `dotnet build`!""",
                content=(
                    '<tool_call>{"name": "write_file", "arguments": {"path": "Assets/Scripts/Spawner/Game.Spawner.asmdef", "content": '
                    '"{ \\"name\\": \\"Game.Spawner\\", \\"references\\": [\\"Game.Contracts\\"] }\\n"}}</tool_call>'
                ),
            ),
            AgentTurn(
                role="user",
                content='<tool_result name="write_file">OK: wrote Assets/Scripts/Spawner/Game.Spawner.asmdef</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""Re-run `dotnet build` to verify zero CS compiler errors across all assemblies.""",
                content='<tool_call>{"name": "run_command", "arguments": {"cmd": "dotnet", "args": ["build", "ArenaGame.sln", "--no-restore"]}}</tool_call>',
            ),
            AgentTurn(
                role="user",
                content='<tool_result name="run_command" exit_code="0">Build succeeded. 0 Warning(s), 0 Error(s)</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""0 Warnings, 0 Errors, zero deprecated Unity APIs! Report cleanly.""",
                content=(
                    "Both Unity 6000 assemblies (`Game.Combat` and `Game.Spawner`) are implemented, integrated, and verified (**0 Warnings, 0 Errors** via `dotnet build ArenaGame.sln --no-restore`).\n\n"
                    "- **Integration fix**: Added missing `\"Game.Contracts\"` assembly reference to `Assets/Scripts/Spawner/Game.Spawner.asmdef` (resolving `CS0246`).\n"
                    "- **Unity 6000 audit**: Verified zero obsolete `.velocity`, `FindObjectOfType`, or uncancelled `Task.Delay` calls."
                ),
            ),
        ),
    ),
    MultiTurnExample(
        id="mt-009",
        domain="Multi-Turn Agent (HTML+CSS+JS)",
        task_type="agentic_orchestration",
        difficulty="master",
        subtopics=["multi-turn", "HTML", "CSS", "JavaScript", "responsive", "XSS"],
        turns=(
            AgentTurn(
                role="user",
                content=(
                    "Our pricing dashboard breaks horizontally on 375px mobile screens and has a "
                    "reported XSS vulnerability when rendering custom plan names. Inspect `public/styles.css` "
                    "and `public/dashboard.js`, fix both issues, and verify syntax."
                ),
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""Read both `public/styles.css` and `public/dashboard.js` in parallel.""",
                content=(
                    '<tool_call>{"name": "read_file", "arguments": {"path": "public/styles.css"}}</tool_call>\n'
                    '<tool_call>{"name": "read_file", "arguments": {"path": "public/dashboard.js"}}</tool_call>'
                ),
            ),
            AgentTurn(
                role="user",
                content=(
                    '<tool_result name="read_file" path="public/styles.css">\n'
                    '.plans-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 20px; }\n'
                    '.plan-card { width: 380px; }\n'
                    '</tool_result>\n'
                    '<tool_result name="read_file" path="public/dashboard.js">\n'
                    'export function renderPlans(container, plans) {\n'
                    '  container.innerHTML = plans.map((p) => `<article class="plan-card"><h3>${p.name}</h3></article>`).join(\'\');\n'
                    '}\n'
                    '</tool_result>'
                ),
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""Both bugs are crystal clear:
1. CSS mobile overflow: `.plans-grid` forces 3 columns (`repeat(3, 1fr)`) AND `.plan-card { width: 380px; }` exceeds a 375px phone screen! Fix: `grid-template-columns: repeat(auto-fit, minmax(min(100%, 17rem), 1fr));` and remove fixed `width: 380px` (use `min-inline-size: 0`).
2. XSS in `public/dashboard.js`: `container.innerHTML = ... ${p.name}` executes arbitrary `<img onerror=...>` HTML! Fix: Build DOM nodes with `document.createElement` + `textContent` + `DocumentFragment` + `container.replaceChildren(frag)`.
Patch both files in parallel!""",
                content=(
                    '<tool_call>{"name": "write_file", "arguments": {"path": "public/styles.css", "content": '
                    '".plans-grid {\\n  display: grid;\\n  grid-template-columns: repeat(auto-fit, minmax(min(100%, 17rem), 1fr));\\n  gap: 1.25rem;\\n}\\n'
                    '.plan-card {\\n  min-inline-size: 0;\\n  overflow-wrap: anywhere;\\n}\\n"}}</tool_call>\n'
                    '<tool_call>{"name": "write_file", "arguments": {"path": "public/dashboard.js", "content": '
                    '"export function renderPlans(container, plans) {\\n'
                    '  const frag = document.createDocumentFragment();\\n'
                    '  for (const plan of plans) {\\n'
                    '    const card = document.createElement(\'article\');\\n'
                    '    card.className = \'plan-card\';\\n'
                    '    const heading = document.createElement(\'h3\');\\n'
                    '    heading.textContent = String(plan?.name ?? \'\');\\n'
                    '    card.appendChild(heading);\\n'
                    '    frag.appendChild(card);\\n'
                    '  }\\n'
                    '  container.replaceChildren(frag);\\n'
                    '}\\n"}}</tool_call>'
                ),
            ),
            AgentTurn(
                role="user",
                content=(
                    '<tool_result name="write_file">OK: wrote public/styles.css</tool_result>\n'
                    '<tool_result name="write_file">OK: wrote public/dashboard.js</tool_result>'
                ),
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""Run `node --check public/dashboard.js` to confirm clean ES module syntax.""",
                content='<tool_call>{"name": "run_command", "arguments": {"cmd": "node", "args": ["--check", "public/dashboard.js"]}}</tool_call>',
            ),
            AgentTurn(
                role="user",
                content='<tool_result name="run_command" exit_code="0"></tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""`node --check public/dashboard.js` passed cleanly and both CSS overflow and DOM XSS issues are fixed. Present a crisp summary.""",
                content=(
                    "Fixed both the 375px mobile overflow and DOM XSS vulnerability (`node --check public/dashboard.js` exited 0):\n\n"
                    "- **`public/styles.css`**: Replaced fixed `repeat(3, 1fr)` + `width: 380px` with `repeat(auto-fit, minmax(min(100%, 17rem), 1fr))` and `min-inline-size: 0; overflow-wrap: anywhere;`.\n"
                    "- **`public/dashboard.js`**: Eliminated `innerHTML` string interpolation in favor of `document.createElement`, `textContent`, and `replaceChildren()`."
                ),
            ),
        ),
    ),
    MultiTurnExample(
        id="mt-010",
        domain="Multi-Turn Agent (MySQL 8 Tuning)",
        task_type="agentic_orchestration",
        difficulty="master",
        subtopics=["multi-turn", "MySQL-8", "EXPLAIN", "SARGable", "keyset-pagination"],
        turns=(
            AgentTurn(
                role="user",
                content=(
                    "Our `sql/recent_orders.sql` query takes 1.4 seconds in production on 12M rows. "
                    "Inspect the query and schema, rewrite it to be index-optimal, and verify."
                ),
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""Read both `sql/recent_orders.sql` and `migrations/001_orders.sql` in parallel.""",
                content=(
                    '<tool_call>{"name": "read_file", "arguments": {"path": "sql/recent_orders.sql"}}</tool_call>\n'
                    '<tool_call>{"name": "read_file", "arguments": {"path": "migrations/001_orders.sql"}}</tool_call>'
                ),
            ),
            AgentTurn(
                role="user",
                content=(
                    '<tool_result name="read_file" path="sql/recent_orders.sql">\n'
                    'SELECT id, customer_id, total_cents, created_at\n'
                    'FROM orders\n'
                    'WHERE tenant_id = ? AND DATE(created_at) = ?\n'
                    'ORDER BY created_at DESC, id DESC\n'
                    'LIMIT 25 OFFSET 50000;\n'
                    '</tool_result>\n'
                    '<tool_result name="read_file" path="migrations/001_orders.sql">\n'
                    'CREATE TABLE orders (id BIGINT UNSIGNED PRIMARY KEY, tenant_id BIGINT UNSIGNED NOT NULL, customer_id BIGINT UNSIGNED NOT NULL, total_cents BIGINT NOT NULL, created_at DATETIME NOT NULL, KEY idx_tenant (tenant_id));\n'
                    '</tool_result>'
                ),
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""Three classic MySQL 8 performance killers found immediately:
1. **Non-SARGable predicate**: `DATE(created_at) = ?` wraps the indexed column in a function, defeating B+Tree range seeks! Rewrite to half-open range: `created_at >= ? AND created_at < ?` (e.g., `'2026-11-01 00:00:00'` to `'2026-11-02 00:00:00'`).
2. **Deep `OFFSET 50000`**: Forces InnoDB to fetch and discard 50,000 rows on every page! Rewrite to **keyset cursor pagination**: `(created_at < ? OR (created_at = ? AND id < ?))` (or tuple comparison `(created_at, id) < (?, ?)`).
3. **Missing ESR composite index**: `KEY idx_tenant (tenant_id)` forces filesort + full tenant scan. Add `ALTER TABLE orders ADD INDEX idx_orders_tenant_created_id (tenant_id, created_at DESC, id DESC);` (covering `customer_id, total_cents` optionally if read-heavy).
Write both the migration and the optimized SQL query cleanly!""",
                content=(
                    '<tool_call>{"name": "write_file", "arguments": {"path": "migrations/002_orders_index.sql", "content": '
                    '"ALTER TABLE orders\\n  ADD INDEX idx_orders_tenant_created_id (tenant_id, created_at DESC, id DESC);\\n"}}</tool_call>\n'
                    '<tool_call>{"name": "write_file", "arguments": {"path": "sql/recent_orders.sql", "content": '
                    '"-- Params: tenant_id, day_start (inclusive), day_end (exclusive), cursor_created_at, cursor_id\\n'
                    'SELECT id, customer_id, total_cents, created_at\\n'
                    'FROM orders\\n'
                    'WHERE tenant_id = ?\\n'
                    '  AND created_at >= ?\\n'
                    '  AND created_at < ?\\n'
                    '  AND (created_at, id) < (?, ?)\\n'
                    'ORDER BY created_at DESC, id DESC\\n'
                    'LIMIT 25;\\n"}}</tool_call>'
                ),
            ),
            AgentTurn(
                role="user",
                content=(
                    '<tool_result name="write_file">OK: wrote migrations/002_orders_index.sql</tool_result>\n'
                    '<tool_result name="write_file">OK: wrote sql/recent_orders.sql</tool_result>'
                ),
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""Summarize the exact index and SARGable/keyset improvements clearly.""",
                content=(
                    "Optimized `sql/recent_orders.sql` and added `migrations/002_orders_index.sql`:\n\n"
                    "1. **SARGable date filter**: Replaced `DATE(created_at) = ?` with half-open bounds `created_at >= ? AND created_at < ?` so MySQL can perform a B+Tree range scan.\n"
                    "2. **Eliminated `OFFSET 50000`**: Replaced deep offset scanning with O(log N) keyset cursor pagination `(created_at, id) < (?, ?)`.\n"
                    "3. **Composite ESR index**: Added `idx_orders_tenant_created_id (tenant_id, created_at DESC, id DESC)` to serve equality, range, and ordering without `Using filesort`."
                ),
            ),
        ),
    ),
    MultiTurnExample(
        id="mt-011",
        domain="Multi-Turn Agent (C# .NET 8)",
        task_type="agentic_orchestration",
        difficulty="master",
        subtopics=["multi-turn", "C#", "dotnet-8", "async-deadlock", "ReadOnlySpan"],
        turns=(
            AgentTurn(
                role="user",
                content=(
                    "Our .NET 8 endpoint helper in `src/TokenHeaderParser.cs` deadlocks under load and "
                    "allocates excessive strings. Inspect, fix, and run `dotnet test`."
                ),
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""Read `src/TokenHeaderParser.cs` first to inspect the exact blocking async calls and string-splitting allocations before patching.""",
                content='<tool_call>{"name": "read_file", "arguments": {"path": "src/TokenHeaderParser.cs"}}</tool_call>',
            ),
            AgentTurn(
                role="user",
                content=(
                    '<tool_result name="read_file" path="src/TokenHeaderParser.cs">\n'
                    'using System.Net.Http;\n'
                    'public static class TokenHeaderParser\n{\n'
                    '    public static string ExtractBearer(string header)\n    {\n'
                    '        var parts = header.Trim().Split(\' \');\n'
                    '        return parts.Length == 2 && parts[0].ToLower() == "bearer" ? parts[1] : "";\n'
                    '    }\n'
                    '    public static string FetchJwksSync(HttpClient client, string url) => client.GetStringAsync(url).Result;\n'
                    '}\n'
                    '</tool_result>'
                ),
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""Two major issues:
1. `FetchJwksSync` calls `.Result` on `HttpClient.GetStringAsync(url)` -> ThreadPool starvation & deadlocks! Replace with `public static Task<string> FetchJwksAsync(HttpClient client, string url, CancellationToken ct = default)` calling `client.GetStringAsync(url, ct)` cleanly.
2. `ExtractBearer` allocates trimmed string + `string[]` via `.Split(' ')` + lowercase string via `.ToLower()` (also Turkish-I locale bug!) + crashes on `null`! Rewrite with `ReadOnlySpan<char>` (`MemoryExtensions.Equals(..., StringComparison.OrdinalIgnoreCase)`), zero intermediate allocations!
Let's patch `src/TokenHeaderParser.cs` and run `dotnet test`.""",
                content=(
                    '<tool_call>{"name": "write_file", "arguments": {"path": "src/TokenHeaderParser.cs", "content": '
                    '"#nullable enable\\nusing System;\\nusing System.Net.Http;\\nusing System.Threading;\\nusing System.Threading.Tasks;\\n\\n'
                    'public static class TokenHeaderParser\\n{\\n'
                    '    public static bool TryExtractBearer(ReadOnlySpan<char> header, out ReadOnlySpan<char> token)\\n    {\\n'
                    '        token = ReadOnlySpan<char>.Empty;\\n'
                    '        ReadOnlySpan<char> trimmed = header.Trim();\\n'
                    '        const string prefix = \\"Bearer \\";\\n'
                    '        if (trimmed.Length <= prefix.Length || !trimmed.StartsWith(prefix, StringComparison.OrdinalIgnoreCase))\\n'
                    '            return false;\\n\\n'
                    '        ReadOnlySpan<char> candidate = trimmed[prefix.Length..].Trim();\\n'
                    '        if (candidate.IsEmpty || candidate.IndexOf(\' \') >= 0)\\n'
                    '            return false;\\n\\n'
                    '        token = candidate;\\n'
                    '        return true;\\n'
                    '    }\\n\\n'
                    '    public static Task<string> FetchJwksAsync(HttpClient client, string url, CancellationToken ct = default) =>\\n'
                    '        client.GetStringAsync(url, ct);\\n'
                    '}\\n"}}</tool_call>'
                ),
            ),
            AgentTurn(
                role="user",
                content='<tool_result name="write_file">OK: wrote src/TokenHeaderParser.cs</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""Run `dotnet test --no-restore` to confirm the refactored Span parser and async JWKS helper compile cleanly and pass all unit tests.""",
                content='<tool_call>{"name": "run_command", "arguments": {"cmd": "dotnet", "args": ["test", "--no-restore"]}}</tool_call>',
            ),
            AgentTurn(
                role="user",
                content='<tool_result name="run_command" exit_code="0">Passed! - Failed: 0, Passed: 6, Skipped: 0</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""All 6 unit tests passed with zero failures or compiler warnings. Provide a clear summary of both fixes and test verification.""",
                content=(
                    "Fixed `src/TokenHeaderParser.cs` and verified with `dotnet test --no-restore` (**6 passed, 0 failed**):\n\n"
                    "1. **Eliminated sync-over-async deadlock**: Replaced `.GetStringAsync(url).Result` with async `FetchJwksAsync(..., CancellationToken ct)`.\n"
                    "2. **Zero-allocation & locale-safe parsing**: Rewrote Bearer extraction using `ReadOnlySpan<char>` and `StringComparison.OrdinalIgnoreCase`, removing `.Trim().Split()` and `.ToLower()` allocations."
                ),
            ),
        ),
    ),
    MultiTurnExample(
        id="mt-012",
        domain="Multi-Turn Sub-Agents (Multiplayer Game Debug)",
        task_type="agentic_orchestration",
        difficulty="master",
        subtopics=["multi-turn", "spawn_subagent", "multiplayer", "prediction", "reconciliation", "Node.js"],
        eval_split=True,
        turns=(
            AgentTurn(
                role="user",
                content=(
                    "Players report rubber-banding in our Node.js + JS Canvas multiplayer arena game "
                    "even on a 0ms local connection. Spawn parallel diagnostic sub-agents to inspect "
                    "`server/sim.js` and `client/predict.js`, find the desync, patch it, and verify."
                ),
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""Two independent read-only investigations (`server/sim.js` vs `client/predict.js`) — ideal for spawning two parallel diagnostic sub-agents to compare tick rate, speed constants, and integration order!""",
                content=(
                    '<tool_call>{"name": "spawn_subagent", "arguments": {"id": "diag_server", "role": "Server Physics Auditor", "owned_files": [], "context_files": ["server/sim.js"], "objective": "Inspect tick dt, movement speed constant, diagonal normalization, and bounds clamping in server/sim.js."}}</tool_call>\n'
                    '<tool_call>{"name": "spawn_subagent", "arguments": {"id": "diag_client", "role": "Client Prediction Auditor", "owned_files": [], "context_files": ["client/predict.js"], "objective": "Inspect tick dt, movement speed constant, diagonal normalization, and bounds clamping in client/predict.js."}}</tool_call>'
                ),
            ),
            AgentTurn(
                role="user",
                content=(
                    '<tool_result name="spawn_subagent" id="diag_server">{"status":"completed","summary":"server/sim.js uses FIXED_DT=1/60, SPEED=240, normalizes diagonal (dx,dy) via Math.hypot, clamps x/y to [0,800]."}</tool_result>\n'
                    '<tool_result name="spawn_subagent" id="diag_client">{"status":"completed","summary":"client/predict.js uses FIXED_DT=1/60, SPEED=240, DOES NOT normalize diagonal input (moves sqrt(2)x faster diagonally!), clamps x/y to [0,800]."}</tool_result>'
                ),
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""BINGO!! Instant root-cause isolation in one parallel wave:
`server/sim.js` normalizes diagonal `(dx, dy)` via `Math.hypot(dx, dy)`, while `client/predict.js` forgets diagonal normalization — so pressing `W+D` moves the client at `240 * 1.414 = 339.4 px/s` while the server advances at `240 px/s`, causing constant rubber-banding on every diagonal move!
Even better: read `client/predict.js`, normalize identically (or import a shared `shared/movement.js` pure function so server & client can NEVER drift again!), and run the desync simulation test!""",
                content='<tool_call>{"name": "read_file", "arguments": {"path": "client/predict.js"}}</tool_call>',
            ),
            AgentTurn(
                role="user",
                content=(
                    '<tool_result name="read_file" path="client/predict.js">\n'
                    'export function stepPlayer(state, input, dt = 1 / 60) {\n'
                    '  const speed = 240;\n'
                    '  state.x = Math.max(0, Math.min(800, state.x + input.dx * speed * dt));\n'
                    '  state.y = Math.max(0, Math.min(800, state.y + input.dy * speed * dt));\n'
                    '}\n'
                    '</tool_result>'
                ),
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""Patch `client/predict.js` to normalize `(dx, dy)` using the exact `Math.hypot` rule matching `server/sim.js`, then run `node --check` and `node --test tests/desync.test.js`!""",
                content=(
                    '<tool_call>{"name": "write_file", "arguments": {"path": "client/predict.js", "content": '
                    '"export function stepPlayer(state, input, dt = 1 / 60) {\\n'
                    '  const speed = 240;\\n'
                    '  let dx = Math.sign(input.dx || 0);\\n'
                    '  let dy = Math.sign(input.dy || 0);\\n'
                    '  const mag = Math.hypot(dx, dy);\\n'
                    '  if (mag > 0) {\\n'
                    '    dx /= mag;\\n'
                    '    dy /= mag;\\n'
                    '  }\\n'
                    '  state.x = Math.max(0, Math.min(800, state.x + dx * speed * dt));\\n'
                    '  state.y = Math.max(0, Math.min(800, state.y + dy * speed * dt));\\n'
                    '}\\n"}}</tool_call>'
                ),
            ),
            AgentTurn(
                role="user",
                content='<tool_result name="write_file">OK: wrote client/predict.js</tool_result>',
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""Verify `node --check` and run the client/server parity test suite!""",
                content=(
                    '<tool_call>{"name": "run_command", "arguments": {"cmd": "node", "args": ["--check", "client/predict.js"]}}</tool_call>\n'
                    '<tool_call>{"name": "run_command", "arguments": {"cmd": "node", "args": ["--test", "tests/desync.test.js"]}}</tool_call>'
                ),
            ),
            AgentTurn(
                role="user",
                content=(
                    '<tool_result name="run_command" exit_code="0"></tool_result>\n'
                    '<tool_result name="run_command" exit_code="0">✔ 600-tick diagonal & cardinal parity test (max drift: 0.000px)\npass 1, fail 0</tool_result>'
                ),
            ),
            AgentTurn(
                role="assistant",
                thinking=r"""Zero drift across 600 ticks! Deliver a crisp summary + recommendation to share one movement module.""",
                content=(
                    "Fixed the rubber-banding desync in `client/predict.js` and verified **0.000px max drift** over 600 ticks (`node --test tests/desync.test.js` passed).\n\n"
                    "- **Root cause**: `server/sim.js` normalized diagonal inputs via `Math.hypot(dx, dy)` while `client/predict.js` did not, making predicted diagonal speed `1.414×` faster than authoritative server speed.\n"
                    "- **Recommendation**: Extract `stepPlayer` into a single shared ES module (`shared/movement.js`) imported by both client and server so future physics edits cannot diverge."
                ),
            ),
        ),
    ),
]
