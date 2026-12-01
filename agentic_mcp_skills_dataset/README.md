# Standalone Agentic MCP, Skills, Goals & Auto-Subagents Dataset

> **100% Separate Folder** — completely isolated from the main `dataset/` (`568` coding examples) so you can train or mix this agentic dataset whenever you choose later.

This standalone multi-turn `.jsonl` dataset trains a **4B coding model** (Qwen3-4B, Llama-3.2, Gemma-3-4B, etc.) to operate reliably as a full autonomous agent inside an agent runtime harness:

- **MCP (Model Context Protocol)**: `mcp_list_servers` → `mcp_list_tools` (schema inspection first) → `mcp_call_tool` across MySQL, GitHub, Sentry, Playwright, Unity 6000 Editor, Linear, Redis, Docs, Logs, and Slack MCP servers — including **disconnected server honesty**, **401 auth-expired handling**, **rate-limit retry**, and **destructive production SQL confirmation guards**.
- **Dynamic Skills (`SKILL.md` Playbooks)**: `list_skills` → `load_skill` → obeying studio playbooks (`unity6-urp-rendergraph`, `mysql-online-ddl`, `php83-security-audit`, `c17-asan-ubsan-gate`, `wcag22-frontend-audit`, `docker-hardening`, `node-k8s-shutdown`, `unity6-jobs-burst`) plus graceful fallback when no skill matches.
- **Goal & Task-Board Planning + Auto-Subagents**: `create_goal_plan` + `update_task_status` + autonomous decision-making on when to work directly vs spawning **2–4 parallel specialist `spawn_subagent` workers** with frozen contracts and disjoint `owned_files` — including **catching a failed sub-agent**, re-spawning ONLY the failed worker, and handling mid-execution schema blockers.
- **CLI / Shell Command Execution & Safety**: `run_command` exit-code recovery (`-lm` linker fix, `ERR_MODULE_NOT_FOUND` ESM `.js`, `EADDRINUSE` port conflict, `clang++` → `g++` fallback, test-suite timeout narrowing, and pausing for explicit confirmation before `git reset --hard && git push --force`).

---

## Standalone Deliverables (`agentic_mcp_skills_dataset/data/`)

| File | Description |
| :--- | :--- |
| `data/agentic_mcp_skills_train.jsonl` | Primary QLoRA train split (`messages` + `metadata`) |
| `data/agentic_mcp_skills_eval.jsonl` | Stratified held-out eval split across MCP, Skills, Goals/Sub-Agents & CLI |
| `data/agentic_mcp_skills_full.jsonl` | Full combined dataset (`train + eval`) |
| `data/agentic_mcp_skills_openai_pure.jsonl` | Pure `{"messages": [...]}` (OpenAI / TRL / Unsloth / Axolotl) |
| `data/agentic_mcp_skills_sharegpt.jsonl` | ShareGPT `conversations` format (LLaMA-Factory / Axolotl) |
| `data/agentic_mcp_skills_reasoning_split.jsonl` | Split `reasoning_content` + `content` format |
| `data/DATASET_STATS.json` | Exact trajectory, turn, category, and token statistics |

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
