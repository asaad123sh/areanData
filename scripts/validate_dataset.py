#!/usr/bin/env python3
"""
Strict validator & compiler-verification suite for the Master-Class Coding JSONL dataset.

Checks:
1. Valid UTF-8 JSONL syntax & zero NUL/CR bytes on every dataset file.
2. Valid single-turn (3 messages) OR multi-turn (odd >= 5 messages: system, user, assistant, ...).
3. Exact single <think>...</think> block on EVERY assistant turn, calibrated by thinking_style.
4. Every <tool_call>...</tool_call> block parses as valid JSON with "name" and "arguments".
5. Balanced markdown code fences & zero duplicate IDs or duplicate opening prompts.
6. Real syntax/compiler checks on answer code blocks:
   - Python: ast.parse()
   - JS / Node.js: node --check
   - C: gcc -std=c17 -Wall -Wextra -Wpedantic -Werror -pthread -fsyntax-only
   - C++: g++ -std=c++20 -Wall -Wextra -Wpedantic -Werror -fsyntax-only
"""

from __future__ import annotations

import ast
import json
import re
import subprocess
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DATASET_DIR = REPO_ROOT / "dataset"

FENCE_RE = re.compile(r"```([a-zA-Z0-9_+-]*)\n(.*?)```", re.DOTALL)
TOOL_CALL_RE = re.compile(r"<tool_call>(.*?)</tool_call>", re.DOTALL)


def check_balanced_fences(text: str) -> bool:
    return text.count("```") % 2 == 0


def check_python_block(code: str, ctx: str, errors: list[str]) -> None:
    try:
        ast.parse(code)
    except SyntaxError as exc:
        errors.append(f"[{ctx}] Python syntax error: {exc}")


def check_js_block(code: str, ctx: str, errors: list[str]) -> None:
    with tempfile.NamedTemporaryFile("w", suffix=".mjs", delete=False, encoding="utf-8") as tmp:
        tmp.write(code)
        tmp_path = Path(tmp.name)
    try:
        res = subprocess.run(
            ["node", "--check", str(tmp_path)],
            capture_output=True,
            text=True,
            timeout=15,
        )
        if res.returncode != 0:
            errors.append(f"[{ctx}] JS/Node syntax error:\n{res.stderr.strip()}")
    finally:
        tmp_path.unlink(missing_ok=True)


def check_c_block(code: str, ctx: str, errors: list[str]) -> None:
    with tempfile.NamedTemporaryFile("w", suffix=".c", delete=False, encoding="utf-8") as tmp:
        tmp.write(code)
        tmp_path = Path(tmp.name)
    try:
        res = subprocess.run(
            [
                "gcc",
                "-std=c17",
                "-Wall",
                "-Wextra",
                "-Wpedantic",
                "-Werror",
                "-pthread",
                "-fsyntax-only",
                str(tmp_path),
            ],
            capture_output=True,
            text=True,
            timeout=15,
        )
        if res.returncode != 0:
            errors.append(f"[{ctx}] C17 compiler check failed:\n{res.stderr.strip()}")
    finally:
        tmp_path.unlink(missing_ok=True)


def check_cpp_block(code: str, ctx: str, errors: list[str]) -> None:
    with tempfile.NamedTemporaryFile("w", suffix=".cpp", delete=False, encoding="utf-8") as tmp:
        tmp.write(code)
        tmp_path = Path(tmp.name)
    try:
        res = subprocess.run(
            [
                "g++",
                "-std=c++20",
                "-Wall",
                "-Wextra",
                "-Wpedantic",
                "-Werror",
                "-fsyntax-only",
                str(tmp_path),
            ],
            capture_output=True,
            text=True,
            timeout=15,
        )
        if res.returncode != 0:
            errors.append(f"[{ctx}] C++20 compiler check failed:\n{res.stderr.strip()}")
    finally:
        tmp_path.unlink(missing_ok=True)


def validate_code_blocks(
    text: str, ex_id: str, errors: list[str], compiled_counts: dict[str, int]
) -> None:
    for block_idx, match in enumerate(FENCE_RE.finditer(text), start=1):
        lang = match.group(1).strip().lower()
        code = match.group(2)
        ctx = f"{ex_id}:block#{block_idx}:{lang}"

        if lang in {"python", "py"}:
            check_python_block(code, ctx, errors)
            compiled_counts["python"] += 1
        elif lang in {"js", "javascript", "mjs"}:
            check_js_block(code, ctx, errors)
            compiled_counts["js"] += 1
        elif lang == "c":
            check_c_block(code, ctx, errors)
            compiled_counts["c"] += 1
        elif lang in {"cpp", "c++"}:
            check_cpp_block(code, ctx, errors)
            compiled_counts["cpp"] += 1


def validate_all() -> int:
    errors: list[str] = []
    full_path = DATASET_DIR / "master_coding_think_full.jsonl"
    if not full_path.exists():
        print(f"ERROR: {full_path} does not exist. Run scripts/build_dataset.py first.")
        return 1

    # 1. Validate UTF-8 JSONL + zero NUL/CR byte integrity across all generated files
    jsonl_files = sorted(DATASET_DIR.glob("*.jsonl"))
    for jf in jsonl_files:
        raw_bytes = jf.read_bytes()
        if b"\x00" in raw_bytes:
            errors.append(f"[{jf.name}] Contains unexpected NUL byte")
        if b"\r" in raw_bytes:
            errors.append(f"[{jf.name}] Contains unexpected CR byte")
        for line_no, raw in enumerate(raw_bytes.decode("utf-8").splitlines(), start=1):
            if not raw.strip():
                errors.append(f"[{jf.name}:{line_no}] Empty line in JSONL")
                continue
            try:
                json.loads(raw)
            except json.JSONDecodeError as exc:
                errors.append(f"[{jf.name}:{line_no}] Invalid JSON: {exc}")

    # 2. Deep semantic + tool-call + compiler validation on full dataset
    seen_ids: set[str] = set()
    seen_prompts: set[str] = set()
    compiled_counts = {"python": 0, "js": 0, "c": 0, "cpp": 0}
    tool_call_count = 0
    multiturn_count = 0
    total_records = 0

    with full_path.open("r", encoding="utf-8") as fh:
        for line_no, raw in enumerate(fh, start=1):
            total_records += 1
            rec = json.loads(raw)
            meta = rec.get("metadata", {})
            ex_id = meta.get("id", f"line-{line_no}")
            thinking_style = meta.get("thinking_style", "deep")

            if ex_id in seen_ids:
                errors.append(f"[{ex_id}] Duplicate example ID")
            seen_ids.add(ex_id)

            msgs = rec.get("messages")
            if not isinstance(msgs, list) or len(msgs) < 3 or len(msgs) % 2 == 0:
                errors.append(f"[{ex_id}] Expected odd message count >= 3, got {len(msgs) if isinstance(msgs, list) else type(msgs)}")
                continue

            # Verify exact role alternation: system, user, assistant, user, assistant, ...
            expected_roles = ["system"] + [
                "user" if i % 2 == 0 else "assistant" for i in range(len(msgs) - 1)
            ]
            roles = [m.get("role") for m in msgs]
            if roles != expected_roles:
                errors.append(f"[{ex_id}] Unexpected role sequence: {roles}")
                continue

            opening_prompt = msgs[1]["content"]
            if opening_prompt in seen_prompts:
                errors.append(f"[{ex_id}] Duplicate opening user prompt")
            seen_prompts.add(opening_prompt)

            is_multiturn = len(msgs) > 3
            if is_multiturn:
                multiturn_count += 1

            total_think_len = 0
            for idx, msg in enumerate(msgs):
                content = msg["content"]
                if not check_balanced_fences(content):
                    errors.append(f"[{ex_id}:msg#{idx}] Unbalanced markdown code fences")

                if msg["role"] != "assistant":
                    continue

                if not content.startswith("<think>\n"):
                    errors.append(f"[{ex_id}:msg#{idx}] Assistant turn must start with '<think>\\n'")
                    continue

                open_count = content.count("<think>")
                close_count = content.count("</think>")
                if open_count != 1 or close_count != 1:
                    errors.append(
                        f"[{ex_id}:msg#{idx}] Expected 1 <think> and 1 </think>, got {open_count}/{close_count}"
                    )
                    continue

                think_body, answer_body = content[len("<think>\n") :].split("</think>", maxsplit=1)
                think_body = think_body.strip()
                answer_body = answer_body.strip()
                total_think_len += len(think_body)

                if not is_multiturn:
                    if thinking_style == "concise":
                        min_think, min_ans = 140, 120
                    elif thinking_style == "medium":
                        min_think, min_ans = 350, 320
                    else:
                        min_think, min_ans = 800, 500
                    if len(think_body) < min_think:
                        errors.append(
                            f"[{ex_id}] Thinking trace too shallow ({len(think_body)} < {min_think} for style={thinking_style})"
                        )
                    if len(answer_body) < min_ans:
                        errors.append(
                            f"[{ex_id}] Final answer too short ({len(answer_body)} < {min_ans} for style={thinking_style})"
                        )
                else:
                    if len(think_body) < 60:
                        errors.append(f"[{ex_id}:msg#{idx}] Multi-turn thinking too short ({len(think_body)} < 60)")
                    if len(answer_body) < 20:
                        errors.append(f"[{ex_id}:msg#{idx}] Multi-turn assistant body too short")

                # Validate every <tool_call> JSON block
                for tc_idx, tc_match in enumerate(TOOL_CALL_RE.finditer(answer_body), start=1):
                    try:
                        tc_obj = json.loads(tc_match.group(1).strip())
                        if not isinstance(tc_obj, dict) or not isinstance(tc_obj.get("name"), str) or not isinstance(tc_obj.get("arguments"), dict):
                            errors.append(f"[{ex_id}:msg#{idx}:tool#{tc_idx}] tool_call must have str 'name' and dict 'arguments'")
                        else:
                            tool_call_count += 1
                    except json.JSONDecodeError as exc:
                        errors.append(f"[{ex_id}:msg#{idx}:tool#{tc_idx}] Invalid tool_call JSON: {exc}")

                # Verify code blocks inside assistant answer body
                validate_code_blocks(answer_body, f"{ex_id}:t{idx}", errors, compiled_counts)

            if is_multiturn and total_think_len < 400:
                errors.append(f"[{ex_id}] Combined multi-turn thinking too shallow ({total_think_len} < 400)")

    # 3. Verify train + eval partition equals full dataset cleanly
    train_ids = set()
    eval_ids = set()
    for path, target in [
        (DATASET_DIR / "master_coding_think_train.jsonl", train_ids),
        (DATASET_DIR / "master_coding_think_eval.jsonl", eval_ids),
    ]:
        with path.open("r", encoding="utf-8") as fh:
            for raw in fh:
                target.add(json.loads(raw)["metadata"]["id"])

    if train_ids & eval_ids:
        errors.append(f"Train/eval overlap detected: {sorted(train_ids & eval_ids)}")
    if (train_ids | eval_ids) != seen_ids:
        errors.append("Train + eval IDs do not match full dataset IDs")

    if errors:
        print(f"VALIDATION FAILED with {len(errors)} error(s):")
        for err in errors[:40]:
            print("  -", err)
        if len(errors) > 40:
            print(f"  ... and {len(errors) - 40} more errors.")
        return 1

    print("ALL VALIDATION & COMPILER CHECKS PASSED 100%!")
    print(f"  JSONL files verified : {len(jsonl_files)}")
    print(f"  Total examples       : {total_records} ({len(train_ids)} train / {len(eval_ids)} eval)")
    print(f"  Multi-turn agents    : {multiturn_count} trajectories ({tool_call_count} JSON tool calls verified)")
    print(
        f"  Code blocks verified : Python={compiled_counts['python']}, "
        f"JS/Node={compiled_counts['js']}, C17={compiled_counts['c']}, C++20={compiled_counts['cpp']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(validate_all())
