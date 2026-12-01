#!/usr/bin/env python3
"""
Convert the Master-Class Deep-Thinking Coding JSONL dataset between common fine-tuning schemas:
  - messages         : OpenAI/ChatML {"messages": [...], "metadata": {...}}
  - openai_pure      : Strict OpenAI {"messages": [...]} (no extra top-level keys)
  - sharegpt         : {"conversations": [{"from": "system|human|gpt", "value": "..."}]}
  - reasoning_split  : Separate assistant "reasoning_content" and "content" fields
  - alpaca           : {"instruction": "...", "input": "", "output": "<think>...</think>..."}
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def parse_think_and_answer(assistant_text: str) -> tuple[str, str]:
    if assistant_text.startswith("<think>\n") and "</think>" in assistant_text:
        think_part, ans_part = assistant_text[len("<think>\n") :].split("</think>", maxsplit=1)
        return think_part.strip(), ans_part.strip()
    return "", assistant_text.strip()


def convert_record(rec: dict, target_format: str) -> dict:
    msgs = rec["messages"]
    system_text = msgs[0]["content"]
    user_text = msgs[1]["content"]
    assistant_text = msgs[2]["content"]
    meta = rec.get("metadata", {})

    if target_format == "messages":
        return rec

    if target_format == "openai_pure":
        return {"messages": msgs}

    if target_format == "sharegpt":
        return {
            "conversations": [
                {"from": "system", "value": system_text},
                {"from": "human", "value": user_text},
                {"from": "gpt", "value": assistant_text},
            ],
            **({"id": meta["id"], "domain": meta["domain"]} if meta else {}),
        }

    if target_format == "reasoning_split":
        think_text, answer_text = parse_think_and_answer(assistant_text)
        out = {
            "messages": [
                {"role": "system", "content": system_text},
                {"role": "user", "content": user_text},
                {
                    "role": "assistant",
                    "reasoning_content": think_text,
                    "content": answer_text,
                },
            ]
        }
        if meta:
            out["metadata"] = meta
        return out

    if target_format == "alpaca":
        return {
            "system": system_text,
            "instruction": user_text,
            "input": "",
            "output": assistant_text,
        }

    raise ValueError(f"Unsupported format: {target_format}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Convert coding thinking JSONL dataset formats.")
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("dataset/master_coding_think_full.jsonl"),
        help="Input JSONL file in messages format.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        required=True,
        help="Output JSONL path.",
    )
    parser.add_argument(
        "--format",
        choices=["messages", "openai_pure", "sharegpt", "reasoning_split", "alpaca"],
        required=True,
        help="Target dataset format.",
    )
    args = parser.parse_args()

    count = 0
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with (
        args.input.open("r", encoding="utf-8") as fin,
        args.output.open("w", encoding="utf-8", newline="\n") as fout,
    ):
        for line in fin:
            if not line.strip():
                continue
            rec = json.loads(line)
            converted = convert_record(rec, args.format)
            fout.write(json.dumps(converted, ensure_ascii=False) + "\n")
            count += 1

    print(f"Converted {count} records -> {args.output} ({args.format})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
