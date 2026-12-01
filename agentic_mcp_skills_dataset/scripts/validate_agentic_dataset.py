#!/usr/bin/env python3
"""Strict validator for the standalone Agentic MCP, Skills, Goals & Auto-Subagents Dataset."""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
PKG_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from agentic_mcp_skills_dataset.builder.schema import ALLOWED_TOOLS

THINK_RE = re.compile(r"^<think>\n(.*?)\n</think>\n\n(.*)$", re.DOTALL)
TOOL_CALL_RE = re.compile(r"<tool_call>\s*(.*?)\s*</tool_call>", re.DOTALL)


def main() -> int:
    data_dir = PKG_ROOT / "data"
    required_files = [
        "agentic_mcp_skills_train.jsonl",
        "agentic_mcp_skills_eval.jsonl",
        "agentic_mcp_skills_full.jsonl",
        "agentic_mcp_skills_openai_pure.jsonl",
        "agentic_mcp_skills_sharegpt.jsonl",
        "agentic_mcp_skills_reasoning_split.jsonl",
    ]

    errors: list[str] = []
    for fname in required_files:
        p = data_dir / fname
        if not p.exists():
            errors.append(f"Missing file: {fname}")
            continue
        raw = p.read_bytes()
        if b"\x00" in raw or b"\r" in raw:
            errors.append(f"{fname} contains NUL or CR bytes")
        for idx, line in enumerate(raw.decode("utf-8").splitlines(), start=1):
            try:
                json.loads(line)
            except json.JSONDecodeError as exc:
                errors.append(f"{fname}:{idx} invalid JSON: {exc}")

    train_ids = {json.loads(l)["metadata"]["id"] for l in (data_dir / "agentic_mcp_skills_train.jsonl").read_text(encoding="utf-8").splitlines()}
    eval_ids = {json.loads(l)["metadata"]["id"] for l in (data_dir / "agentic_mcp_skills_eval.jsonl").read_text(encoding="utf-8").splitlines()}
    overlap = train_ids & eval_ids
    if overlap:
        errors.append(f"Train/eval overlap: {sorted(overlap)}")

    tool_counts: Counter[str] = Counter()
    total_calls = 0
    total_recs = 0

    for line in (data_dir / "agentic_mcp_skills_full.jsonl").read_text(encoding="utf-8").splitlines():
        total_recs += 1
        rec = json.loads(line)
        rid = rec["metadata"]["id"]
        msgs = rec["messages"]
        if len(msgs) < 4 or msgs[0]["role"] != "system":
            errors.append(f"[{rid}] Too few messages or missing system prompt")
            continue

        asst_turns = 0
        for i, m in enumerate(msgs[1:], start=1):
            expected_role = "user" if i % 2 == 1 else "assistant"
            if m["role"] != expected_role:
                errors.append(f"[{rid}:msg#{i}] Expected role {expected_role}, got {m['role']}")
            if m["role"] == "assistant":
                asst_turns += 1
                match = THINK_RE.match(m["content"])
                if not match:
                    errors.append(f"[{rid}:msg#{i}] Missing <think>...</think> wrapper")
                    continue
                thought, body = match.group(1).strip(), match.group(2).strip()
                is_final_turn = (i == len(msgs) - 1)
                min_len = 50 if is_final_turn else 35
                if len(thought) < min_len:
                    errors.append(f"[{rid}:msg#{i}] Thinking too short ({len(thought)} < {min_len})")
                calls = TOOL_CALL_RE.findall(body)
                for raw_call in calls:
                    total_calls += 1
                    try:
                        obj = json.loads(raw_call)
                    except json.JSONDecodeError as exc:
                        errors.append(f"[{rid}:msg#{i}] Invalid <tool_call> JSON: {exc}")
                        continue
                    tname = obj.get("name")
                    targs = obj.get("arguments")
                    if tname not in ALLOWED_TOOLS:
                        errors.append(f"[{rid}:msg#{i}] Unknown tool {tname!r}")
                        continue
                    if not isinstance(targs, dict):
                        errors.append(f"[{rid}:msg#{i}] Tool {tname!r} arguments must be JSON object")
                        continue
                    for req in ALLOWED_TOOLS[tname]:
                        if req not in targs:
                            errors.append(f"[{rid}:msg#{i}] Tool {tname!r} missing required arg {req!r}")
                    tool_counts[tname] += 1

        if asst_turns < 2:
            errors.append(f"[{rid}] Expected multi-turn trajectory (>=2 assistant turns)")

    if errors:
        print(f"VALIDATION FAILED ({len(errors)} error(s)):")
        for e in errors[:30]:
            print("  -", e)
        return 1

    print("ALL STANDALONE AGENTIC DATASET CHECKS PASSED 100%!")
    print(f"  Trajectories verified : {total_recs} ({len(train_ids)} train / {len(eval_ids)} eval)")
    print(f"  JSON tool calls valid : {total_calls}")
    print(f"  Tool breakdown        : {dict(tool_counts.most_common())}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
