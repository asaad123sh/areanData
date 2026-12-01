#!/usr/bin/env python3
"""Builds the Master-Class Deep-Thinking Coding JSONL datasets and stats."""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from builder.corpus import (
    algorithms_js,
    algorithms_python,
    capstone_games_websites_agents,
    csharp_and_unity6,
    curriculum_c_cpp,
    curriculum_js_node,
    curriculum_python,
    curriculum_web_unity_factcheck,
    multiturn_expanded,
    systems_c17,
    systems_cpp20,
    web_html_css,
    web_php_mysql,
)
from builder.domains import (
    agentic_multiagent,
    c_lang,
    concise_and_factcheck,
    cpp,
    csharp,
    css,
    full_games,
    full_websites,
    fullstack,
    html,
    js,
    multiturn_agents,
    mysql,
    nodejs,
    php,
    python_lang,
    unity6,
)
from builder.schema import DatasetExample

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
    multiturn_agents,
    concise_and_factcheck,
    algorithms_python,
    algorithms_js,
    systems_c17,
    systems_cpp20,
    web_html_css,
    web_php_mysql,
    csharp_and_unity6,
    multiturn_expanded,
    curriculum_python,
    curriculum_js_node,
    curriculum_c_cpp,
    curriculum_web_unity_factcheck,
    capstone_games_websites_agents,
]


def load_all_examples() -> list[DatasetExample]:
    examples: list[DatasetExample] = []
    for mod in DOMAIN_MODULES:
        examples.extend(mod.EXAMPLES)
    return examples


def write_jsonl(path: Path, records: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        for rec in records:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")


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
        [e.to_sharegpt_record() for e in examples],
    )
    write_jsonl(
        dataset_dir / "master_coding_think_reasoning_split.jsonl",
        [e.to_reasoning_split_record() for e in examples],
    )

    domain_counts = Counter(e.domain for e in examples)
    task_counts = Counter(e.task_type for e in examples)
    difficulty_counts = Counter(e.difficulty for e in examples)
    style_counts = Counter(e.thinking_style for e in examples)

    think_chars = [e.total_thinking_chars() for e in examples]
    answer_chars = [e.total_answer_chars() for e in examples]
    total_chars = [e.total_chars() for e in examples]

    max_est_tokens = max(total_chars) // 4
    recommended_seq_len = 4096 if max_est_tokens <= 3800 else (6144 if max_est_tokens <= 5600 else 8192)

    stats = {
        "total_examples": len(examples),
        "train_examples": len(train_examples),
        "eval_examples": len(eval_examples),
        "domains": dict(domain_counts),
        "task_types": dict(task_counts),
        "thinking_styles": dict(style_counts),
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
