#!/usr/bin/env python3
"""Builds the Master-Class Deep-Thinking Coding JSONL datasets and stats."""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from builder.domains import (
    agentic_multiagent,
    c_lang,
    cpp,
    csharp,
    css,
    full_games,
    full_websites,
    fullstack,
    html,
    js,
    mysql,
    nodejs,
    php,
    python_lang,
    unity6,
)
from builder.schema import CodingExample

DOMAIN_MODULES = [
    html,
    css,
    js,
    nodejs,
    php,
    mysql,
    python_lang,
    cpp,
    c_lang,
    csharp,
    unity6,
    fullstack,
    full_games,
    full_websites,
    agentic_multiagent,
]


def load_all_examples() -> list[CodingExample]:
    examples: list[CodingExample] = []
    for mod in DOMAIN_MODULES:
        examples.extend(mod.EXAMPLES)
    return examples


def write_jsonl(path: Path, records: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        for rec in records:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")


def to_sharegpt_record(ex: CodingExample) -> dict:
    assistant_content = f"<think>\n{ex.thinking.strip()}\n</think>\n\n{ex.answer.strip()}"
    return {
        "conversations": [
            {"from": "system", "value": ex.system_prompt},
            {"from": "human", "value": ex.user_prompt.strip()},
            {"from": "gpt", "value": assistant_content},
        ],
        "id": ex.id,
        "domain": ex.domain,
    }


def to_reasoning_split_record(ex: CodingExample) -> dict:
    return {
        "messages": [
            {"role": "system", "content": ex.system_prompt},
            {"role": "user", "content": ex.user_prompt.strip()},
            {
                "role": "assistant",
                "reasoning_content": ex.thinking.strip(),
                "content": ex.answer.strip(),
            },
        ],
        "metadata": {
            "id": ex.id,
            "domain": ex.domain,
            "task_type": ex.task_type,
            "difficulty": ex.difficulty,
            "subtopics": ex.subtopics,
        },
    }


def build() -> None:
    dataset_dir = REPO_ROOT / "dataset"
    examples = load_all_examples()

    train_examples = [e for e in examples if not e.eval_split]
    eval_examples = [e for e in examples if e.eval_split]

    write_jsonl(
        dataset_dir / "master_coding_think_full.jsonl",
        [e.to_jsonl_record(include_metadata=True) for e in examples],
    )
    write_jsonl(
        dataset_dir / "master_coding_think_train.jsonl",
        [e.to_jsonl_record(include_metadata=True) for e in train_examples],
    )
    write_jsonl(
        dataset_dir / "master_coding_think_eval.jsonl",
        [e.to_jsonl_record(include_metadata=True) for e in eval_examples],
    )
    write_jsonl(
        dataset_dir / "master_coding_think_openai_pure.jsonl",
        [e.to_jsonl_record(include_metadata=False) for e in examples],
    )
    write_jsonl(
        dataset_dir / "master_coding_think_sharegpt.jsonl",
        [to_sharegpt_record(e) for e in examples],
    )
    write_jsonl(
        dataset_dir / "master_coding_think_reasoning_split.jsonl",
        [to_reasoning_split_record(e) for e in examples],
    )

    # Compute rich analytics for QLoRA sequence-length planning
    domain_counts = Counter(e.domain for e in examples)
    task_counts = Counter(e.task_type for e in examples)
    difficulty_counts = Counter(e.difficulty for e in examples)

    think_chars = [len(e.thinking.strip()) for e in examples]
    answer_chars = [len(e.answer.strip()) for e in examples]
    total_chars = [
        len(e.system_prompt) + len(e.user_prompt.strip()) + len(e.thinking.strip()) + len(e.answer.strip()) + 20
        for e in examples
    ]

    max_est_tokens = max(total_chars) // 4
    recommended_seq_len = 4096 if max_est_tokens <= 3800 else (6144 if max_est_tokens <= 5600 else 8192)

    stats = {
        "total_examples": len(examples),
        "train_examples": len(train_examples),
        "eval_examples": len(eval_examples),
        "domains": dict(domain_counts),
        "task_types": dict(task_counts),
        "difficulties": dict(difficulty_counts),
        "thinking_chars": {
            "min": min(think_chars),
            "avg": round(sum(think_chars) / len(think_chars), 1),
            "max": max(think_chars),
        },
        "answer_chars": {
            "min": min(answer_chars),
            "avg": round(sum(answer_chars) / len(answer_chars), 1),
            "max": max(answer_chars),
        },
        "estimated_tokens_per_example": {
            "min": min(total_chars) // 4,
            "avg": (sum(total_chars) // len(total_chars)) // 4,
            "max": max_est_tokens,
            "recommended_max_seq_length": recommended_seq_len,
        },
        "total_estimated_tokens": sum(total_chars) // 4,
    }

    with (dataset_dir / "DATASET_STATS.json").open("w", encoding="utf-8", newline="\n") as fh:
        json.dump(stats, fh, indent=2, ensure_ascii=False)
        fh.write("\n")

    print(
        f"Built {len(examples)} examples ({len(train_examples)} train / {len(eval_examples)} eval) "
        f"across {len(domain_counts)} domains (~{stats['total_estimated_tokens']:,} est. tokens)."
    )


if __name__ == "__main__":
    build()
