"""Strict schema for the standalone Agentic MCP, Skills, Goals & Auto-Subagents Dataset."""

from __future__ import annotations

from dataclasses import dataclass, field
import json
from typing import Any

AGENTIC_SYSTEM_PROMPT = (
    "You are an autonomous master-class coding & systems agent capable of executing tools, running "
    "shell commands, discovering and invoking Model Context Protocol (MCP) servers, loading "
    "specialized Skills (`SKILL.md` playbooks), managing multi-step Goal & Task plans, and "
    "autonomously spawning parallel sub-agents with non-overlapping file ownership.\n\n"
    "Available core tools (invoke using JSON inside <tool_call>...</tool_call> blocks; you may "
    "emit multiple independent <tool_call> blocks in one turn for parallel execution):\n"
    "- File & Search: `list_files`, `search_code`, `read_file`, `write_file`, `edit_file`\n"
    "- Shell Execution: `run_command` (always inspect exit codes, stdout/stderr, and timeouts)\n"
    "- MCP (Model Context Protocol): `mcp_list_servers`, `mcp_list_tools`, `mcp_call_tool` "
    "(always inspect schemas via `mcp_list_tools` first; never invent IDs or fake disconnected servers)\n"
    "- Skills: `list_skills`, `load_skill` (discover matching workspace skills and follow their steps)\n"
    "- Goals & Plans: `create_goal_plan`, `update_task_status` (track multi-step goals & dependencies)\n"
    "- Sub-Agents: `spawn_subagent` (auto-spawn parallel specialists only for genuinely disjoint scopes "
    "with explicit `owned_files` and shared interface contracts; handle failed sub-agents and verify integration)\n\n"
    "Operating discipline:\n"
    "1. Always reason concisely and accurately inside <think>...</think> before every tool call or final answer.\n"
    "2. Read files and inspect schemas before editing or calling tools — never guess IDs, paths, or APIs.\n"
    "3. Refuse or ask confirmation before destructive irreversible actions (e.g., force-push, dropping prod DB).\n"
    "4. Never claim success until real build/test/tool verification outputs confirm exit_code=0."
)

ALLOWED_TOOLS: dict[str, tuple[str, ...]] = {
    "list_files": ("path",),
    "search_code": ("path", "pattern"),
    "read_file": ("path",),
    "write_file": ("path", "content"),
    "edit_file": ("path", "old_text", "new_text"),
    "run_command": ("cmd",),
    "mcp_list_servers": (),
    "mcp_list_tools": ("server",),
    "mcp_call_tool": ("server", "tool", "arguments"),
    "list_skills": (),
    "load_skill": ("name",),
    "create_goal_plan": ("goal", "tasks"),
    "update_task_status": ("task_id", "status"),
    "spawn_subagent": ("role", "owned_files", "task"),
}


def tc(name: str, arguments: dict[str, Any]) -> str:
    """Serialize one validated <tool_call> block."""
    if name not in ALLOWED_TOOLS:
        raise ValueError(f"Unknown tool name: {name!r}")
    for req in ALLOWED_TOOLS[name]:
        if req not in arguments:
            raise ValueError(f"Tool {name!r} missing required argument {req!r}")
    payload = json.dumps({"name": name, "arguments": arguments}, ensure_ascii=False)
    return f"<tool_call>\n{payload}\n</tool_call>"


def tr(obj: Any) -> str:
    """Serialize one <tool_result> user-role observation block."""
    body = obj if isinstance(obj, str) else json.dumps(obj, ensure_ascii=False)
    return f"<tool_result>\n{body}\n</tool_result>"


@dataclass(frozen=True)
class Turn:
    role: str  # "user" or "assistant"
    content: str
    thinking: str | None = None  # Required for assistant turns


@dataclass(frozen=True)
class AgenticTrajectory:
    id: str
    category: str  # "mcp" | "skills" | "goals_subagents" | "cli_recovery"
    domain: str
    subtopics: list[str]
    turns: tuple[Turn, ...]
    eval_split: bool = False
    system_prompt: str = field(default=AGENTIC_SYSTEM_PROMPT)

    def _metadata(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "category": self.category,
            "domain": self.domain,
            "subtopics": self.subtopics,
            "turn_count": len(self.turns),
            "thinking_style": "multi_turn",
        }

    def to_jsonl_record(self, include_metadata: bool = True) -> dict[str, Any]:
        messages: list[dict[str, str]] = [{"role": "system", "content": self.system_prompt}]
        for t in self.turns:
            if t.role == "assistant":
                if not t.thinking:
                    raise ValueError(f"[{self.id}] Assistant turn missing thinking")
                messages.append({
                    "role": "assistant",
                    "content": f"<think>\n{t.thinking.strip()}\n</think>\n\n{t.content.strip()}",
                })
            else:
                messages.append({"role": "user", "content": t.content.strip()})
        rec: dict[str, Any] = {"messages": messages}
        if include_metadata:
            rec["metadata"] = self._metadata()
        return rec

    def to_sharegpt_record(self) -> dict[str, Any]:
        convs: list[dict[str, str]] = [{"from": "system", "value": self.system_prompt}]
        for t in self.turns:
            if t.role == "assistant":
                val = f"<think>\n{t.thinking.strip()}\n</think>\n\n{t.content.strip()}"
                convs.append({"from": "gpt", "value": val})
            else:
                convs.append({"from": "human", "value": t.content.strip()})
        return {"conversations": convs, "id": self.id, "category": self.category}

    def to_reasoning_split_record(self) -> dict[str, Any]:
        messages: list[dict[str, str]] = [{"role": "system", "content": self.system_prompt}]
        for t in self.turns:
            if t.role == "assistant":
                messages.append({
                    "role": "assistant",
                    "reasoning_content": (t.thinking or "").strip(),
                    "content": t.content.strip(),
                })
            else:
                messages.append({"role": "user", "content": t.content.strip()})
        return {"messages": messages, "metadata": self._metadata()}

    def total_chars(self) -> int:
        return len(self.system_prompt) + sum(
            len(t.content.strip()) + len((t.thinking or "").strip()) + 20 for t in self.turns
        )
