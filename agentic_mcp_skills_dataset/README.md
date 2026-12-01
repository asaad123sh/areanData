# Standalone Agentic MCP, Skills, Goals & Auto-Subagents Dataset

> **100% Separate Folder** — completely isolated from the main `dataset/` (`568` coding examples) so you can train or mix this agentic dataset whenever you choose later.

This standalone multi-turn `.jsonl` dataset (**60 verified trajectories · 50 train / 10 stratified eval · 568 turns · 335 schema-validated JSON `<tool_call>` invocations · ~65,291 est. tokens**) trains a **4B coding model** (Qwen3-4B, Llama-3.2, Gemma-3-4B, etc.) to operate reliably as a full autonomous agent inside an agent runtime harness:

- **MCP — Model Context Protocol (`23` trajectories)**: `mcp_list_servers` → `mcp_list_tools` (schema inspection first) → `mcp_call_tool` across MySQL, PostgreSQL, GitHub, Sentry, Playwright, Unity 6000 Editor, Linear, Redis, Docs, Logs, Slack, Kubernetes, Notion, Billing/Stripe, and Figma — including **disconnected-server honesty**, **401 auth-expired handling**, **rate-limit retry**, **cursor pagination loops**, **partial outage resilience**, **prompt-injection defense inside untrusted `<tool_result>` payloads**, and **destructive production SQL confirmation guards**.
- **Dynamic Skills / `SKILL.md` Playbooks (`11` trajectories)**: `list_skills` → `load_skill` across Unity 6000 URP RenderGraph, Unity 6000 Burst/Jobs, Unity 6000 Atomic Save, MySQL 8 online DDL, PHP 8.3 security audit, C17 ASan/UBSan gate, C++20 RAII/span, Python async safety, WCAG 2.2 accessibility, game netcode fixed-tick determinism, multi-skill chaining (`docker-hardening` + `node-k8s-shutdown`), release checklists, and graceful fallback when no skill matches.
- **Goals & Autonomous Parallel Sub-Agents (`16` trajectories)**: `create_goal_plan` + `update_task_status` + autonomous judgment on **direct execution** (tiny 1-file fix / fast read-only lookup without wasteful sub-agents) vs **2–4 parallel specialist `spawn_subagent` workers** with frozen contracts and disjoint `owned_files` — including **failed sub-agent recovery** (Unity UI Toolkit & C++/C# P/Invoke ABI mismatch), **sub-agent file-ownership scope audits**, **multi-wave dependency orchestration**, **mid-execution re-planning**, and **full-game / full-stack capstones**.
- **CLI / Shell Command Execution & Safety (`10` trajectories)**: `run_command` timeout narrowing (`pytest`), toolchain fallback (`clang++` → `g++`), C17 `-lm` linker recovery, Node ESM `.js` import fix, `EADDRINUSE` port avoidance, git merge conflict resolution, Python `PYTHONPATH` diagnosis, bounded 2GB log inspection (`tail -n 20`), pre-commit hardcoded API-key leak prevention, and pausing for explicit confirmation before `git reset --hard && git push --force`.

---

## Standalone Deliverables (`agentic_mcp_skills_dataset/data/`)

| File | Records | Description |
| :--- | :---: | :--- |
| `data/agentic_mcp_skills_train.jsonl` | 50 | Primary QLoRA train split (`messages` + `metadata`) |
| `data/agentic_mcp_skills_eval.jsonl` | 10 | Stratified held-out eval split across MCP, Skills, Goals/Sub-Agents & CLI |
| `data/agentic_mcp_skills_full.jsonl` | 60 | Full combined dataset (`train + eval`) |
| `data/agentic_mcp_skills_openai_pure.jsonl` | 60 | Pure `{"messages": [...]}` (OpenAI / TRL / Unsloth / Axolotl) |
| `data/agentic_mcp_skills_sharegpt.jsonl` | 60 | ShareGPT `conversations` format (LLaMA-Factory / Axolotl) |
| `data/agentic_mcp_skills_reasoning_split.jsonl` | 60 | Split `reasoning_content` + `content` format |
| `data/DATASET_STATS.json` | — | Exact trajectory, turn, category, and token statistics |

---

## Build, Validate & Fine-Tune Independently

```bash
# 1. Build & strictly validate every <think> and JSON <tool_call> schema
python3 agentic_mcp_skills_dataset/scripts/build_agentic_dataset.py
python3 agentic_mcp_skills_dataset/scripts/validate_agentic_dataset.py

# 2. Fine-tune standalone (or concatenate with ../dataset/master_coding_think_train.jsonl later!)
python3 scripts/train_qlora_and_merge.py \
  --base-model Qwen/Qwen3-4B \
  --train-file agentic_mcp_skills_dataset/data/agentic_mcp_skills_train.jsonl \
  --eval-file agentic_mcp_skills_dataset/data/agentic_mcp_skills_eval.jsonl \
  --output-dir ./outputs/qwen3-4b-agentic-mcp \
  --max-seq-length 4096 \
  --epochs 4 \
  --merge-dtype bfloat16
```
