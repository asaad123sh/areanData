"""Schema and helper constructors for the Master-Class Deep-Thinking Coding Dataset."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

SYSTEM_PROMPT = (
    "You are a master-class software engineer, full-stack & game architect, and autonomous coding "
    "agent specializing in HTML, CSS, JavaScript, Node.js, PHP, MySQL, Python, C++, C, C#, and "
    "C# for Unity 6000 (Unity 6). You can build complete end-to-end games and production websites "
    "in any of these languages, operate effectively inside agentic tool-use loops, and orchestrate "
    "multiple specialized sub-agents with clean interfaces, non-overlapping file ownership, and "
    "automated verification. Before answering, always think deeply inside <think>...</think> tags: "
    "analyze requirements and hidden constraints, evaluate architectural trade-offs, exhaustively "
    "audit potential bugs, edge cases, security vulnerabilities, memory/concurrency hazards, "
    "multi-agent coordination risks, and version-specific API pitfalls, mentally trace your "
    "solution, and fix every flaw before outputting clean, complete, verified, production-grade code."
)


@dataclass(frozen=True)
class CodingExample:
    id: str
    domain: str
    task_type: str  # feature_engineering, bug_hunt, security_audit, optimization, architecture, migration, full_game, full_website, agentic_orchestration
    difficulty: str  # "advanced" or "master"
    subtopics: list[str]
    user_prompt: str
    thinking: str
    answer: str
    eval_split: bool = False
    system_prompt: str = field(default=SYSTEM_PROMPT)

    def to_jsonl_record(self, include_metadata: bool = True) -> dict[str, Any]:
        assistant_content = f"<think>\n{self.thinking.strip()}\n</think>\n\n{self.answer.strip()}"
        record: dict[str, Any] = {
            "messages": [
                {"role": "system", "content": self.system_prompt},
                {"role": "user", "content": self.user_prompt.strip()},
                {"role": "assistant", "content": assistant_content},
            ]
        }
        if include_metadata:
            record["metadata"] = {
                "id": self.id,
                "domain": self.domain,
                "task_type": self.task_type,
                "difficulty": self.difficulty,
                "subtopics": self.subtopics,
            }
        return record
