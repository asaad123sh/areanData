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
    "automated verification. Before answering or calling any tool, always reason clearly inside "
    "<think>...</think> tags: calibrate depth to the task, verify facts and API versions instead "
    "of guessing, catch false premises, audit edge cases, security, memory/concurrency hazards, "
    "and multi-agent coordination risks, and verify before delivering clean, production-grade code."
)

AGENT_TOOL_SYSTEM_PROMPT = (
    SYSTEM_PROMPT
    + "\n\nWhen operating inside a coding-agent harness, invoke tools using JSON inside "
    "<tool_call>{\"name\": \"...\", \"arguments\": {...}}</tool_call> blocks (you may emit "
    "multiple independent <tool_call> blocks in one turn for parallel reads or parallel "
    "spawn_subagent calls). Always read files before editing, run real build/test commands to "
    "verify every fix, recover cleanly from compiler or test failures, and never claim completion "
    "until verification passes."
)


@dataclass(frozen=True)
class CodingExample:
    id: str
    domain: str
    task_type: str  # feature_engineering, bug_hunt, security_audit, optimization, architecture, migration, full_game, full_website, agentic_orchestration, concise_fix, fact_check, algorithms
    difficulty: str  # "advanced" or "master"
    subtopics: list[str]
    user_prompt: str
    thinking: str
    answer: str
    eval_split: bool = False
    thinking_style: str = "deep"  # "concise" | "deep"
    system_prompt: str = field(default=SYSTEM_PROMPT)

    def _metadata(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "domain": self.domain,
            "task_type": self.task_type,
            "difficulty": self.difficulty,
            "thinking_style": self.thinking_style,
            "subtopics": self.subtopics,
        }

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
            record["metadata"] = self._metadata()
        return record

    def to_sharegpt_record(self) -> dict[str, Any]:
        assistant_content = f"<think>\n{self.thinking.strip()}\n</think>\n\n{self.answer.strip()}"
        return {
            "conversations": [
                {"from": "system", "value": self.system_prompt},
                {"from": "human", "value": self.user_prompt.strip()},
                {"from": "gpt", "value": assistant_content},
            ],
            "id": self.id,
            "domain": self.domain,
        }

    def to_reasoning_split_record(self) -> dict[str, Any]:
        return {
            "messages": [
                {"role": "system", "content": self.system_prompt},
                {"role": "user", "content": self.user_prompt.strip()},
                {
                    "role": "assistant",
                    "reasoning_content": self.thinking.strip(),
                    "content": self.answer.strip(),
                },
            ],
            "metadata": self._metadata(),
        }

    def total_thinking_chars(self) -> int:
        return len(self.thinking.strip())

    def total_answer_chars(self) -> int:
        return len(self.answer.strip())

    def total_chars(self) -> int:
        return (
            len(self.system_prompt)
            + len(self.user_prompt.strip())
            + len(self.thinking.strip())
            + len(self.answer.strip())
            + 20
        )


@dataclass(frozen=True)
class AgentTurn:
    """One turn in a multi-turn coding-agent or multi-agent trajectory."""

    role: str  # "user" or "assistant"
    content: str
    thinking: str | None = None  # Required for assistant turns; None for user/tool-result turns


@dataclass(frozen=True)
class MultiTurnExample:
    """Multi-turn coding-agent trajectory with <think>, <tool_call>, and <tool_result> steps."""

    id: str
    domain: str
    task_type: str
    difficulty: str
    subtopics: list[str]
    turns: tuple[AgentTurn, ...]
    eval_split: bool = False
    thinking_style: str = "multi_turn"
    system_prompt: str = field(default=AGENT_TOOL_SYSTEM_PROMPT)

    def _metadata(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "domain": self.domain,
            "task_type": self.task_type,
            "difficulty": self.difficulty,
            "thinking_style": self.thinking_style,
            "subtopics": self.subtopics,
            "turn_count": len(self.turns),
        }

    def to_jsonl_record(self, include_metadata: bool = True) -> dict[str, Any]:
        messages: list[dict[str, str]] = [{"role": "system", "content": self.system_prompt}]
        for turn in self.turns:
            if turn.role == "assistant":
                if not turn.thinking:
                    raise ValueError(f"[{self.id}] Assistant turn missing thinking trace")
                body = f"<think>\n{turn.thinking.strip()}\n</think>\n\n{turn.content.strip()}"
                messages.append({"role": "assistant", "content": body})
            else:
                messages.append({"role": "user", "content": turn.content.strip()})

        record: dict[str, Any] = {"messages": messages}
        if include_metadata:
            record["metadata"] = self._metadata()
        return record

    def to_sharegpt_record(self) -> dict[str, Any]:
        convs: list[dict[str, str]] = [{"from": "system", "value": self.system_prompt}]
        for turn in self.turns:
            if turn.role == "assistant":
                body = f"<think>\n{(turn.thinking or '').strip()}\n</think>\n\n{turn.content.strip()}"
                convs.append({"from": "gpt", "value": body})
            else:
                convs.append({"from": "human", "value": turn.content.strip()})
        return {
            "conversations": convs,
            "id": self.id,
            "domain": self.domain,
        }

    def to_reasoning_split_record(self) -> dict[str, Any]:
        messages: list[dict[str, str]] = [{"role": "system", "content": self.system_prompt}]
        for turn in self.turns:
            if turn.role == "assistant":
                messages.append(
                    {
                        "role": "assistant",
                        "reasoning_content": (turn.thinking or "").strip(),
                        "content": turn.content.strip(),
                    }
                )
            else:
                messages.append({"role": "user", "content": turn.content.strip()})
        return {
            "messages": messages,
            "metadata": self._metadata(),
        }

    def total_thinking_chars(self) -> int:
        return sum(len((t.thinking or "").strip()) for t in self.turns if t.role == "assistant")

    def total_answer_chars(self) -> int:
        return sum(len(t.content.strip()) for t in self.turns if t.role == "assistant")

    def total_chars(self) -> int:
        total = len(self.system_prompt)
        for t in self.turns:
            total += len(t.content.strip()) + len((t.thinking or "").strip()) + 20
        return total


DatasetExample = CodingExample | MultiTurnExample
