#!/usr/bin/env python3
"""Build all 6 synchronized JSONL deliverables for the standalone Agentic MCP/Skills/Goals/Subagents dataset."""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
PKG_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from agentic_mcp_skills_dataset.builder import (
    advanced_orchestration,
    cli_command_recovery,
    goals_subagents_expanded,
    goals_subagents_trajectories,
    mcp_expanded,
    mcp_trajectories,
    skills_and_cli_expanded,
    skills_trajectories,
)
from agentic_mcp_skills_dataset.builder.schema import AgenticTrajectory

MODULES = [
    mcp_trajectories,
    mcp_expanded,
    skills_trajectories,
    goals_subagents_trajectories,
    goals_subagents_expanded,
    cli_command_recovery,
    skills_and_cli_expanded,
    advanced_orchestration,
]


def _write_jsonl(path: Path, records: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        for rec in records:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")


def main() -> int:
    examples: list[AgenticTrajectory] = []
    seen_ids: set[str] = set()
    for mod in MODULES:
        for ex in mod.EXAMPLES:
            if ex.id in seen_ids:
                raise ValueError(f"Duplicate trajectory ID: {ex.id}")
            seen_ids.add(ex.id)
            examples.append(ex)

    train = [e for e in examples if not e.eval_split]
    eval_ = [e for e in examples if e.eval_split]
    out_dir = PKG_ROOT / "data"

    _write_jsonl(out_dir / "agentic_mcp_skills_train.jsonl", [e.to_jsonl_record(True) for e in train])
    _write_jsonl(out_dir / "agentic_mcp_skills_eval.jsonl", [e.to_jsonl_record(True) for e in eval_])
    _write_jsonl(out_dir / "agentic_mcp_skills_full.jsonl", [e.to_jsonl_record(True) for e in examples])
    _write_jsonl(out_dir / "agentic_mcp_skills_openai_pure.jsonl", [e.to_jsonl_record(False) for e in examples])
    _write_jsonl(out_dir / "agentic_mcp_skills_sharegpt.jsonl", [e.to_sharegpt_record() for e in examples])
    _write_jsonl(out_dir / "agentic_mcp_skills_reasoning_split.jsonl", [e.to_reasoning_split_record() for e in examples])

    est_tokens = [max(1, e.total_chars() // 4) for e in examples]
    max_tok = max(est_tokens)
    rec_seq = 4096 if max_tok <= 3600 else 6144

    stats = {
        "total_trajectories": len(examples),
        "train_trajectories": len(train),
        "eval_trajectories": len(eval_),
        "categories": dict(Counter(e.category for e in examples)),
        "domains": dict(Counter(e.domain for e in examples)),
        "total_turns": sum(len(e.turns) for e in examples),
        "estimated_tokens": {
            "min": min(est_tokens),
            "avg": round(sum(est_tokens) / len(est_tokens)),
            "max": max_tok,
            "total": sum(est_tokens),
            "recommended_max_seq_length": rec_seq,
        },
    }
    (out_dir / "DATASET_STATS.json").write_text(json.dumps(stats, indent=2) + "\n", encoding="utf-8")
    print(
        f"Built {len(examples)} standalone agentic trajectories "
        f"({len(train)} train / {len(eval_)} eval, {stats['total_turns']} turns, ~{stats['estimated_tokens']['total']:,} est. tokens)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
