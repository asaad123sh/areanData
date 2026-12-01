#!/usr/bin/env python3
"""
Strict validator & compiler-verification suite for the Master-Class Coding JSONL dataset.

Checks:
1. Valid UTF-8 JSONL syntax on every dataset file.
2. Required roles, non-empty prompts, exact single <think>...</think> block structure.
3. Deep-thinking depth threshold & balanced markdown code fences.
4. Zero duplicate IDs or duplicate prompts.
5. Real syntax/compiler checks on answer code blocks:
   - Python: ast.parse()
   - JS / Node.js: node --input-type=module --check
   - C: gcc -std=c17 -Wall -Wextra -Wpedantic -pthread -fsyntax-only
   - C++: g++ -std=c++20 -Wall -Wextra -Wpedantic -fsyntax-only
"""

from __future__ import annotations

import ast
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DATASET_DIR = REPO_ROOT / "dataset"

FENCE_RE = re.compile(r"```([a-zA-Z0-9_+-]*)\n(.*?)```", re.DOTALL)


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


def validate_all() -> int:
    errors: list[str] = []
    full_path = DATASET_DIR / "master_coding_think_full.jsonl"
    if not full_path.exists():
        print(f"ERROR: {full_path} does not exist. Run scripts/build_dataset.py first.")
        return 1

    # 1. Validate JSONL integrity of all generated files
    jsonl_files = sorted(DATASET_DIR.glob("*.jsonl"))
    for jf in jsonl_files:
        with jf.open("r", encoding="utf-8") as fh:
            for line_no, raw in enumerate(fh, start=1):
                if not raw.strip():
                    errors.append(f"[{jf.name}:{line_no}] Empty line in JSONL")
                    continue
                try:
                    json.loads(raw)
                except json.JSONDecodeError as exc:
                    errors.append(f"[{jf.name}:{line_no}] Invalid JSON: {exc}")

    # 2. Deep semantic + compiler validation on full dataset
    seen_ids: set[str] = set()
    seen_prompts: set[str] = set()
    compiled_counts = {"python": 0, "js": 0, "c": 0, "cpp": 0}
    total_records = 0

    with full_path.open("r", encoding="utf-8") as fh:
        for line_no, raw in enumerate(fh, start=1):
            total_records += 1
            rec = json.loads(raw)
            meta = rec.get("metadata", {})
            ex_id = meta.get("id", f"line-{line_no}")

            if ex_id in seen_ids:
                errors.append(f"[{ex_id}] Duplicate example ID")
            seen_ids.add(ex_id)

            msgs = rec.get("messages")
            if not isinstance(msgs, list) or len(msgs) != 3:
                errors.append(f"[{ex_id}] Expected exactly 3 messages (system, user, assistant)")
                continue

            roles = [m.get("role") for m in msgs]
            if roles != ["system", "user", "assistant"]:
                errors.append(f"[{ex_id}] Unexpected role sequence: {roles}")
                continue

            user_text = msgs[1]["content"]
            asst_text = msgs[2]["content"]

            if user_text in seen_prompts:
                errors.append(f"[{ex_id}] Duplicate user prompt")
            seen_prompts.add(user_text)

            if not check_balanced_fences(user_text):
                errors.append(f"[{ex_id}] Unbalanced markdown code fences in user prompt")
            if not check_balanced_fences(asst_text):
                errors.append(f"[{ex_id}] Unbalanced markdown code fences in assistant response")

            if not asst_text.startswith("<think>\n"):
                errors.append(f"[{ex_id}] Assistant response must start with '<think>\\n'")
                continue

            open_count = asst_text.count("<think>")
            close_count = asst_text.count("</think>")
            if open_count != 1 or close_count != 1:
                errors.append(
                    f"[{ex_id}] Expected exactly 1 <think> and 1 </think>, got {open_count}/{close_count}"
                )
                continue

            think_body, answer_body = asst_text[len("<think>\n") :].split("</think>", maxsplit=1)
            think_body = think_body.strip()
            answer_body = answer_body.strip()

            if len(think_body) < 800:
                errors.append(f"[{ex_id}] Thinking trace too shallow ({len(think_body)} chars < 800)")
            if len(answer_body) < 500:
                errors.append(f"[{ex_id}] Final answer too short ({len(answer_body)} chars < 500)")

            # Run real syntax/compiler verification on code fences inside the final answer
            for block_idx, match in enumerate(FENCE_RE.finditer(answer_body), start=1):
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
        for err in errors:
            print("  -", err)
        return 1

    print("ALL VALIDATION & COMPILER CHECKS PASSED 100%!")
    print(f"  JSONL files verified : {len(jsonl_files)}")
    print(f"  Total examples       : {total_records} ({len(train_ids)} train / {len(eval_ids)} eval)")
    print(
        f"  Code blocks verified : Python={compiled_counts['python']}, "
        f"JS/Node={compiled_counts['js']}, C17={compiled_counts['c']}, C++20={compiled_counts['cpp']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(validate_all())
