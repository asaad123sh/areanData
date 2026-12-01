#!/usr/bin/env python3
"""
Universal QLoRA Studio (PyQt5) — Live Telemetry, Loss Curve, Rolling Checkpoint,
Power-Loss Auto-Resume & Single-File .safetensors Merger
================================================================================
Engineered for local Windows / Linux training (RTX 3060 12GB + Qwen3-4B / Qwen3S,
Qwen2.5, Llama-3, Gemma-3, Phi-4, Mistral, DeepSeek, or any HuggingFace CausalLM).

Key Capabilities:
  1. 4 Folder Pickers:
       (1) Datasets Folder (.jsonl)       — Scans all .jsonl files (ChatML/OpenAI, ShareGPT,
                                            Reasoning-Split, Alpaca), smart duplicate-mirror guard
       (2) Base Model Folder              — Instant config/weights/template validation
       (3) QLoRA Adapter Folder           — Rolling single checkpoint every N steps + auto-resume!
       (4) Final Single-File Fused Folder — Clean CPU BF16/FP16 merge -> ONE `model.safetensors`
                                            (NO split shards, NO index.json) + all Base JSONs copied
  2. Full Live Telemetry & All Losses:
       - Real-time GPU VRAM, GPU Utilization %, GPU Temp, and System RAM meters (1s refresh)
       - Live PyQt5 Loss Curve Chart (Train Loss + Eval Loss, zero matplotlib dependency)
       - Full Step-by-Step Loss History Table (Step, Epoch, Train Loss, Eval Loss, LR, Grad Norm, VRAM)
  3. Rolling Single Checkpoint & Crash/Power-Off Auto-Resume:
       - User configures "Checkpoint Every N Steps" (`save_steps`).
       - Every N steps, saves a verified checkpoint and automatically replaces the previous checkpoint
         so only ONE rolling checkpoint exists on disk (no SSD bloat).
       - If the PC shuts off or training stops mid-run, re-selecting the same QLoRA folder detects
         the latest complete checkpoint (automatically skipping any half-written corrupt checkpoint)
         and resumes from the exact step, optimizer state, LR schedule, and loss history!

Usage:
  GUI Mode   : python qlora_studio/qlora_studio_pyqt5.py
  Worker Mode: python qlora_studio/qlora_studio_pyqt5.py --worker train --job-json <path>
               python qlora_studio/qlora_studio_pyqt5.py --worker merge --job-json <path>
"""

from __future__ import annotations

import argparse
import ctypes
import gc
import hashlib
import inspect
import json
import os
import random
import re
import shutil
import subprocess
import sys
import time
import traceback
from pathlib import Path
from typing import Any

# Structured IPC prefix emitted by worker subprocesses and parsed live by the PyQt5 UI
EVENT_PREFIX = "@@QLORA_EVENT@@"

# Lossless ChatML Jinja template matching Qwen3 / Qwen2.5 native special tokens
# (<|im_start|>=151644, <|im_end|>=151645) while preserving pre-tagged <think> and <tool_call> verbatim.
LOSSLESS_CHATML_TEMPLATE = (
    "{%- for message in messages -%}"
    "<|im_start|>{{ message['role'] }}\n{{ message['content'] }}<|im_end|>\n"
    "{%- endfor -%}"
    "{%- if add_generation_prompt -%}"
    "<|im_start|>assistant\n"
    "{%- endif -%}"
)

MIRROR_SUFFIXES = (
    "_full.jsonl",
    "_openai_pure.jsonl",
    "_sharegpt.jsonl",
    "_reasoning_split.jsonl",
    "_alpaca.jsonl",
)

# All Base Model sidecar files to copy (explicitly EXCLUDES model.safetensors.index.json!)
BASE_METADATA_FILES = (
    "config.json",
    "generation_config.json",
    "tokenizer.json",
    "tokenizer_config.json",
    "special_tokens_map.json",
    "added_tokens.json",
    "vocab.json",
    "merges.txt",
    "tokenizer.model",
    "spiece.model",
    "chat_template.jinja",
    "preprocessor_config.json",
    "quantization_config.json",
    "LICENSE",
    "README.md",
)

CANDIDATE_LORA_PROJECTIONS = (
    "q_proj",
    "k_proj",
    "v_proj",
    "o_proj",
    "gate_proj",
    "up_proj",
    "down_proj",
    "qkv_proj",
    "gate_up_proj",
    "W_pack",
    "c_attn",
    "c_proj",
    "c_fc",
)

CKPT_DIR_RE = re.compile(r"^checkpoint-(\d+)$")
SETTINGS_PATH = Path.home() / ".qlora_studio_pyqt5_settings.json"


# =============================================================================
# HARDWARE TELEMETRY HELPERS (Windows + Linux, Zero Required Extra Deps!)
# =============================================================================


def read_system_ram_gb() -> tuple[float, float, float]:
    """Return (used_gb, total_gb, percent) reliably on Windows & Linux."""
    try:
        import psutil  # type: ignore

        vm = psutil.virtual_memory()
        used = (vm.total - vm.available) / (1024**3)
        total = vm.total / (1024**3)
        return round(used, 2), round(total, 2), round(float(vm.percent), 1)
    except Exception:
        pass

    # Windows native fallback (zero dependencies)
    if os.name == "nt":
        try:
            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            stat = MEMORYSTATUSEX()
            stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):  # type: ignore[attr-defined]
                total = stat.ullTotalPhys / (1024**3)
                used = (stat.ullTotalPhys - stat.ullAvailPhys) / (1024**3)
                pct = (used / total * 100.0) if total > 0 else 0.0
                return round(used, 2), round(total, 2), round(pct, 1)
        except Exception:
            pass

    # Linux /proc/meminfo fallback
    try:
        info: dict[str, int] = {}
        with open("/proc/meminfo", "r", encoding="utf-8") as fh:
            for line in fh:
                parts = line.split()
                if len(parts) >= 2:
                    info[parts[0].rstrip(":")] = int(parts[1])
        total_kb = info.get("MemTotal", 0)
        avail_kb = info.get("MemAvailable", info.get("MemFree", 0))
        if total_kb > 0:
            total = total_kb / (1024**2)
            used = (total_kb - avail_kb) / (1024**2)
            pct = (used / total) * 100.0
            return round(used, 2), round(total, 2), round(pct, 1)
    except Exception:
        pass

    return 0.0, 0.0, 0.0


def read_gpu_stats() -> dict[str, Any]:
    """Read live GPU name, VRAM used/total (GB), utilization %, and temp C via nvidia-smi."""
    default = {
        "available": False,
        "name": "No NVIDIA GPU detected",
        "vram_used_gb": 0.0,
        "vram_total_gb": 0.0,
        "vram_pct": 0.0,
        "util_pct": 0,
        "temp_c": 0,
    }
    try:
        creationflags = 0x08000000 if os.name == "nt" else 0  # CREATE_NO_WINDOW on Windows
        res = subprocess.run(
            [
                "nvidia-smi",
                "--query-gpu=name,memory.used,memory.total,utilization.gpu,temperature.gpu",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            timeout=1.5,
            creationflags=creationflags,
        )
        if res.returncode == 0 and res.stdout.strip():
            first_line = res.stdout.strip().splitlines()[0]
            parts = [p.strip() for p in first_line.split(",")]
            if len(parts) >= 5:
                name = parts[0]
                used_mb = float(parts[1])
                total_mb = float(parts[2])
                util = int(float(parts[3]))
                temp = int(float(parts[4]))
                pct = (used_mb / total_mb * 100.0) if total_mb > 0 else 0.0
                return {
                    "available": True,
                    "name": name,
                    "vram_used_gb": round(used_mb / 1024.0, 2),
                    "vram_total_gb": round(total_mb / 1024.0, 2),
                    "vram_pct": round(pct, 1),
                    "util_pct": util,
                    "temp_c": temp,
                }
    except Exception:
        pass

    return default


# =============================================================================
# CHECKPOINT VALIDATION, ROLLING CLEANUP & POWER-OFF AUTO-RESUME
# =============================================================================


def is_valid_checkpoint_dir(ckpt_dir: Path) -> tuple[bool, dict[str, Any]]:
    """
    Strictly verify a checkpoint directory is 100% complete (survives mid-write power loss).
    Requires valid JSON trainer_state.json, adapter_config.json, adapter weights, and optimizer state.
    """
    if not ckpt_dir.is_dir():
        return False, {}
    state_file = ckpt_dir / "trainer_state.json"
    cfg_file = ckpt_dir / "adapter_config.json"
    has_weights = (
        (ckpt_dir / "adapter_model.safetensors").is_file()
        or (ckpt_dir / "adapter_model.bin").is_file()
    )
    has_optim = (ckpt_dir / "optimizer.pt").is_file() or (ckpt_dir / "optimizer.bin").is_file()

    if not (state_file.is_file() and cfg_file.is_file() and has_weights and has_optim):
        return False, {}

    try:
        state = json.loads(state_file.read_text(encoding="utf-8"))
        acfg = json.loads(cfg_file.read_text(encoding="utf-8"))
        if not isinstance(state, dict) or not isinstance(acfg, dict):
            return False, {}
        return True, {"trainer_state": state, "adapter_config": acfg}
    except Exception:
        return False, {}


def find_latest_valid_checkpoint(
    adapter_dir: Path, cleanup_incomplete: bool = False
) -> tuple[Path | None, dict[str, Any]]:
    """
    Find the highest-step 100% verified checkpoint inside adapter_dir.
    If power failed mid-save and left a half-written newer checkpoint, cleanly ignores
    (and optionally deletes) it and returns the last complete checkpoint!
    """
    if not adapter_dir.is_dir():
        return None, {}

    candidates: list[tuple[int, Path]] = []
    for child in adapter_dir.iterdir():
        if not child.is_dir():
            continue
        m = CKPT_DIR_RE.match(child.name)
        if m:
            candidates.append((int(m.group(1)), child))

    candidates.sort(key=lambda x: x[0], reverse=True)
    valid_path: Path | None = None
    valid_meta: dict[str, Any] = {}

    for step_num, cdir in candidates:
        ok, meta = is_valid_checkpoint_dir(cdir)
        if ok and valid_path is None:
            valid_path = cdir
            valid_meta = meta
            valid_meta["step_dir_num"] = step_num
        elif not ok and cleanup_incomplete:
            shutil.rmtree(cdir, ignore_errors=True)

    return valid_path, valid_meta


def enforce_single_rolling_checkpoint(adapter_dir: Path, keep_ckpt: Path | None = None) -> None:
    """Keep ONLY the single latest valid checkpoint folder on disk (updates in-place rolling style)."""
    if not adapter_dir.is_dir():
        return
    if keep_ckpt is None:
        keep_ckpt, _ = find_latest_valid_checkpoint(adapter_dir, cleanup_incomplete=True)
    if keep_ckpt is None:
        return
    keep_resolved = keep_ckpt.resolve()
    for child in adapter_dir.iterdir():
        if child.is_dir() and CKPT_DIR_RE.match(child.name):
            if child.resolve() != keep_resolved:
                shutil.rmtree(child, ignore_errors=True)


def inspect_adapter_folder(adapter_dir: Path) -> dict[str, Any]:
    """Summarize whether the QLoRA folder is empty (new run), resumable, or completed."""
    result: dict[str, Any] = {
        "mode": "new",
        "checkpoint_path": None,
        "global_step": 0,
        "max_steps": 0,
        "epoch": 0.0,
        "last_loss": None,
        "lora_r": None,
        "lora_alpha": None,
        "has_final_adapter": False,
        "summary": "New QLoRA Run (Folder is empty — training will start from Step 0)",
    }
    if not adapter_dir.is_dir():
        return result

    ckpt_path, meta = find_latest_valid_checkpoint(adapter_dir, cleanup_incomplete=False)
    has_final = (adapter_dir / "adapter_config.json").is_file() and (
        (adapter_dir / "adapter_model.safetensors").is_file()
        or (adapter_dir / "adapter_model.bin").is_file()
    )
    result["has_final_adapter"] = has_final

    if ckpt_path is not None:
        st = meta.get("trainer_state", {})
        acfg = meta.get("adapter_config", {})
        gstep = int(st.get("global_step", meta.get("step_dir_num", 0)))
        msteps = int(st.get("max_steps", 0))
        epoch = round(float(st.get("epoch") or 0.0), 2)
        last_loss = None
        for entry in reversed(st.get("log_history", [])):
            if "loss" in entry:
                last_loss = float(entry["loss"])
                break

        result["checkpoint_path"] = str(ckpt_path)
        result["global_step"] = gstep
        result["max_steps"] = msteps
        result["epoch"] = epoch
        result["last_loss"] = last_loss
        result["lora_r"] = acfg.get("r")
        result["lora_alpha"] = acfg.get("lora_alpha")

        loss_str = f" | Last Loss {last_loss:.4f}" if last_loss is not None else ""
        if msteps > 0 and gstep >= msteps and has_final:
            result["mode"] = "completed"
            result["summary"] = (
                f"COMPLETED QLoRA ({ckpt_path.name}: Step {gstep}/{msteps}{loss_str}) — "
                f"Ready to Fuse! (Or increase Epochs to continue training)"
            )
        else:
            result["mode"] = "resume"
            step_txt = f"Step {gstep}/{msteps}" if msteps > 0 else f"Step {gstep}"
            result["summary"] = (
                f"AUTO-RESUME READY: Found {ckpt_path.name} ({step_txt}, Epoch {epoch}{loss_str}) — "
                f"Will continue seamlessly from Step {gstep}!"
            )
        return result

    if has_final:
        result["mode"] = "completed"
        result["summary"] = (
            "FINAL QLoRA ADAPTER FOUND (adapter_model.safetensors) — "
            "Ready to Fuse -> Single .safetensors, or clear folder to train fresh."
        )
    return result


# =============================================================================
# SHARED DATA & WORKER UTILITIES
# =============================================================================


def emit_event(kind: str, **payload: Any) -> None:
    msg = {"event": kind, **payload}
    print(f"{EVENT_PREFIX}{json.dumps(msg, ensure_ascii=False)}", flush=True)


def emit_log(text: str, level: str = "info") -> None:
    emit_event("log", level=level, text=text)


def scan_jsonl_files(folder: Path, recursive: bool = True) -> list[dict[str, Any]]:
    """Scan a folder for .jsonl files and classify train/eval/mirror candidates."""
    if not folder.is_dir():
        return []
    pattern = "**/*.jsonl" if recursive else "*.jsonl"
    found = sorted(p for p in folder.glob(pattern) if p.is_file())
    names_lower = {p.name.lower() for p in found}
    has_explicit_train = any(n.endswith("_train.jsonl") or n == "train.jsonl" for n in names_lower)

    entries: list[dict[str, Any]] = []
    for p in found:
        lname = p.name.lower()
        size_kb = round(p.stat().st_size / 1024.0, 1)
        try:
            with p.open("r", encoding="utf-8", errors="replace") as fh:
                line_count = sum(1 for line in fh if line.strip())
        except OSError:
            line_count = 0

        is_mirror = has_explicit_train and any(lname.endswith(suf) for suf in MIRROR_SUFFIXES)
        if lname.endswith("_eval.jsonl") or lname == "eval.jsonl" or "valid" in lname:
            role = "eval"
            selected = True
            note = "Eval split"
        elif is_mirror:
            role = "mirror"
            selected = False
            note = "Format mirror (unchecked to avoid duplicates)"
        else:
            role = "train"
            selected = True
            note = "Train split"

        entries.append(
            {
                "path": str(p),
                "rel": str(p.relative_to(folder)),
                "lines": line_count,
                "size_kb": size_kb,
                "role": role,
                "selected": selected,
                "note": note,
            }
        )
    return entries


def inspect_base_model_folder(folder: Path) -> dict[str, Any]:
    """Validate and summarize a local HuggingFace model directory."""
    info: dict[str, Any] = {
        "valid": False,
        "summary": "Select a valid HuggingFace model folder containing config.json and weights.",
        "arch": "-",
        "model_type": "-",
        "layers": "-",
        "hidden_size": "-",
        "dtype": "-",
        "has_chat_template": False,
        "shards": 0,
        "errors": [],
    }
    if not folder.is_dir():
        info["errors"].append("Folder does not exist.")
        return info

    cfg_path = folder / "config.json"
    if not cfg_path.is_file():
        info["errors"].append("Missing config.json")
        return info

    try:
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    except Exception as exc:
        info["errors"].append(f"Invalid config.json: {exc}")
        return info

    shards = list(folder.glob("*.safetensors"))
    bin_shards = list(folder.glob("*.bin"))
    if not shards and not bin_shards:
        info["errors"].append("No .safetensors or .bin weight files found.")
        return info

    tok_cfg_path = folder / "tokenizer_config.json"
    has_template = (folder / "chat_template.jinja").is_file()
    if tok_cfg_path.is_file():
        try:
            tcfg = json.loads(tok_cfg_path.read_text(encoding="utf-8"))
            if tcfg.get("chat_template"):
                has_template = True
        except Exception:
            pass

    archs = cfg.get("architectures") or []
    info["arch"] = archs[0] if archs else cfg.get("model_type", "CausalLM")
    info["model_type"] = str(cfg.get("model_type", "unknown"))
    info["layers"] = str(cfg.get("num_hidden_layers", "?"))
    info["hidden_size"] = str(cfg.get("hidden_size", "?"))
    info["dtype"] = str(cfg.get("dtype") or cfg.get("torch_dtype") or "bfloat16")
    info["has_chat_template"] = has_template
    info["shards"] = len(shards) if shards else len(bin_shards)
    info["valid"] = True

    tpl_note = "Template: Found" if has_template else "Template: Missing (Auto-ChatML will be injected)"
    info["summary"] = (
        f"VALID | {info['arch']} | {info['layers']}L x {info['hidden_size']}H | "
        f"{info['dtype']} | {info['shards']} shard(s) | {tpl_note}"
    )
    return info


def normalize_record_to_messages(rec: dict[str, Any]) -> list[dict[str, str]] | None:
    """Universally normalize OpenAI messages, Reasoning-Split, ShareGPT, or Alpaca records."""
    if isinstance(rec.get("messages"), list) and rec["messages"]:
        out: list[dict[str, str]] = []
        for m in rec["messages"]:
            if not isinstance(m, dict):
                continue
            role = str(m.get("role", "")).strip().lower()
            if role not in ("system", "user", "assistant", "tool"):
                continue
            content = str(m.get("content") or "")
            reasoning = str(m.get("reasoning_content") or "").strip()
            if role == "assistant" and reasoning and "<think>" not in content:
                content = f"<think>\n{reasoning}\n</think>\n\n{content}"
            out.append({"role": role, "content": content})
        return out if len(out) >= 2 else None

    if isinstance(rec.get("conversations"), list) and rec["conversations"]:
        role_map = {"system": "system", "human": "user", "user": "user", "gpt": "assistant", "assistant": "assistant"}
        out = []
        for turn in rec["conversations"]:
            if not isinstance(turn, dict):
                continue
            role = role_map.get(str(turn.get("from", "")).strip().lower())
            if role:
                out.append({"role": role, "content": str(turn.get("value") or "")})
        return out if len(out) >= 2 else None

    if "instruction" in rec and "output" in rec:
        user_txt = str(rec["instruction"]).strip()
        inp = str(rec.get("input") or "").strip()
        if inp:
            user_txt = f"{user_txt}\n\n{inp}"
        msgs = []
        if rec.get("system"):
            msgs.append({"role": "system", "content": str(rec["system"])})
        msgs.append({"role": "user", "content": user_txt})
        msgs.append({"role": "assistant", "content": str(rec["output"])})
        return msgs

    return None


def load_and_prepare_records(
    train_files: list[str],
    eval_files: list[str],
    deduplicate: bool = True,
    auto_eval_ratio: float = 0.08,
    seed: int = 42,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Load, normalize, optionally deduplicate, and ensure deterministic train/eval splits."""
    seen_hashes: set[str] = set()

    def _read_list(paths: list[str]) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        for fpath in paths:
            p = Path(fpath)
            if not p.is_file():
                emit_log(f"Skipping missing dataset file: {p}", "warn")
                continue
            with p.open("r", encoding="utf-8") as fh:
                for line_no, raw in enumerate(fh, start=1):
                    raw = raw.strip()
                    if not raw:
                        continue
                    try:
                        obj = json.loads(raw)
                    except json.JSONDecodeError as exc:
                        emit_log(f"Skipping invalid JSON at {p.name}:{line_no}: {exc}", "warn")
                        continue
                    msgs = normalize_record_to_messages(obj)
                    if not msgs:
                        continue
                    if deduplicate:
                        sig = hashlib.sha256(
                            json.dumps(msgs, ensure_ascii=False, sort_keys=True).encode("utf-8")
                        ).hexdigest()
                        if sig in seen_hashes:
                            continue
                        seen_hashes.add(sig)
                    rows.append({"messages": msgs})
        return rows

    eval_rows = _read_list(eval_files)
    train_rows = _read_list(train_files)
    if not train_rows:
        raise RuntimeError("No valid training records found across the selected .jsonl files!")

    if not eval_rows and len(train_rows) >= 12 and auto_eval_ratio > 0:
        rng = random.Random(seed)
        indices = list(range(len(train_rows)))
        rng.shuffle(indices)
        n_eval = max(2, int(round(len(train_rows) * auto_eval_ratio)))
        eval_idx = set(indices[:n_eval])
        eval_rows = [r for i, r in enumerate(train_rows) if i in eval_idx]
        train_rows = [r for i, r in enumerate(train_rows) if i not in eval_idx]
        emit_log(
            f"No explicit eval .jsonl selected -> deterministic split: "
            f"{len(train_rows)} train / {len(eval_rows)} eval.",
            "info",
        )
    return train_rows, eval_rows


def _dtype_kwarg(fn: Any, dtype_val: Any) -> dict[str, Any]:
    sig = inspect.signature(fn)
    if "dtype" in sig.parameters:
        return {"dtype": dtype_val}
    return {"torch_dtype": dtype_val}


def detect_target_modules(model: Any) -> list[str]:
    found: set[str] = set()
    for name, mod in model.named_modules():
        cls_name = mod.__class__.__name__.lower()
        if "linear" in cls_name or "conv1d" in cls_name:
            leaf = name.split(".")[-1]
            if leaf in CANDIDATE_LORA_PROJECTIONS:
                found.add(leaf)
    ordered = [m for m in CANDIDATE_LORA_PROJECTIONS if m in found]
    return ordered or ["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]


def apply_safe_chat_template(tokenizer: Any, force_lossless_chatml: bool) -> None:
    if force_lossless_chatml or not getattr(tokenizer, "chat_template", None):
        tokenizer.chat_template = LOSSLESS_CHATML_TEMPLATE
        emit_log(
            "Applied lossless ChatML chat_template (<|im_start|>/<|im_end|>, preserves <think> & <tool_call>).",
            "info",
        )


# =============================================================================
# PHASE 1 WORKER: 4-BIT NF4 QLORA TRAINING WITH ROLLING CHECKPOINT & AUTO-RESUME
# =============================================================================


def worker_train(job: dict[str, Any]) -> int:
    import torch
    from datasets import Dataset
    from peft import LoraConfig, prepare_model_for_kbit_training
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig, TrainerCallback
    from trl import SFTConfig, SFTTrainer

    emit_event("stage", stage="train", title="Phase 1/2: QLoRA 4-bit NF4 Training")
    base_model_path = job["base_model"]
    adapter_dir = Path(job["adapter_dir"])
    adapter_dir.mkdir(parents=True, exist_ok=True)

    # Check for existing verified checkpoint for seamless crash / power-off auto-resume!
    resume_ckpt_path: Path | None = None
    resume_meta: dict[str, Any] = {}
    if bool(job.get("auto_resume", True)):
        resume_ckpt_path, resume_meta = find_latest_valid_checkpoint(adapter_dir, cleanup_incomplete=True)

    lora_r = int(job["lora_r"])
    lora_alpha = int(job["lora_alpha"])
    lora_dropout = float(job.get("lora_dropout", 0.05))
    save_steps = max(1, int(job.get("save_steps", 25)))

    if resume_ckpt_path is not None:
        ckpt_acfg = resume_meta.get("adapter_config", {})
        ckpt_r = ckpt_acfg.get("r")
        ckpt_alpha = ckpt_acfg.get("lora_alpha")
        if ckpt_r is not None and int(ckpt_r) != lora_r:
            emit_log(
                f"Auto-Resume: matching checkpoint LoRA rank r={ckpt_r} (UI had r={lora_r}) to prevent weight mismatch.",
                "warn",
            )
            lora_r = int(ckpt_r)
        if ckpt_alpha is not None and int(ckpt_alpha) != lora_alpha:
            emit_log(
                f"Auto-Resume: matching checkpoint LoRA alpha={ckpt_alpha} (UI had {lora_alpha}).",
                "warn",
            )
            lora_alpha = int(ckpt_alpha)

        st = resume_meta.get("trainer_state", {})
        prev_step = int(st.get("global_step", 0))
        prev_max = int(st.get("max_steps", 0))
        emit_log(
            f"AUTO-RESUME ENGAGED: Found verified {resume_ckpt_path.name} (Step {prev_step}/{prev_max}). "
            f"Restoring exact weights, optimizer, LR schedule & loss history!",
            "ok",
        )
        # Replay previous loss points to the UI so the Live Loss Curve & Table continue seamlessly
        prior_history = st.get("log_history", [])
        if isinstance(prior_history, list) and prior_history:
            replay: list[dict[str, Any]] = []
            for entry in prior_history:
                if "loss" in entry or "eval_loss" in entry:
                    replay.append(
                        {
                            "step": int(entry.get("step", 0)),
                            "epoch": round(float(entry.get("epoch") or 0.0), 3),
                            "loss": entry.get("loss"),
                            "eval_loss": entry.get("eval_loss"),
                            "lr": entry.get("learning_rate"),
                            "grad_norm": entry.get("grad_norm"),
                        }
                    )
            if replay:
                emit_event("history_replay", items=replay, max_steps=max(1, prev_max), total_epochs=int(job["epochs"]))
    else:
        emit_log("No existing checkpoint in QLoRA folder -> starting fresh QLoRA training from Step 0.", "info")

    if torch.cuda.is_available():
        gpu_name = torch.cuda.get_device_name(0)
        total_gb = torch.cuda.get_device_properties(0).total_memory / (1024**3)
        use_bf16 = torch.cuda.is_bf16_supported()
        emit_log(f"GPU detected: {gpu_name} ({total_gb:.2f} GB VRAM) | BF16={use_bf16}", "ok")
    else:
        use_bf16 = False
        emit_log("WARNING: CUDA GPU not detected! Training on CPU will be extremely slow.", "warn")

    compute_dtype = torch.bfloat16 if use_bf16 else torch.float16

    emit_log("Loading and normalizing selected .jsonl dataset files...", "info")
    train_rows, eval_rows = load_and_prepare_records(
        train_files=job["train_files"],
        eval_files=job["eval_files"],
        deduplicate=bool(job.get("deduplicate", True)),
    )
    emit_log(f"Dataset ready: {len(train_rows)} train records | {len(eval_rows)} eval records.", "ok")

    tokenizer = AutoTokenizer.from_pretrained(base_model_path, use_fast=True)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    tokenizer.padding_side = "right"
    apply_safe_chat_template(tokenizer, bool(job.get("force_chatml", True)))

    def _format_rows(rows: list[dict[str, Any]]) -> Dataset:
        texts = [
            tokenizer.apply_chat_template(r["messages"], tokenize=False, add_generation_prompt=False)
            for r in rows
        ]
        return Dataset.from_dict({"text": texts})

    train_ds = _format_rows(train_rows)
    eval_ds = _format_rows(eval_rows) if eval_rows else None

    emit_log("Loading base model in 4-bit NF4 double-quantized QLoRA mode...", "info")
    bnb_config = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_use_double_quant=True,
        bnb_4bit_compute_dtype=compute_dtype,
    )
    model = AutoModelForCausalLM.from_pretrained(
        base_model_path,
        quantization_config=bnb_config,
        device_map="auto",
        **_dtype_kwarg(AutoModelForCausalLM.from_pretrained, compute_dtype),
    )
    model.config.use_cache = False
    model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=True)

    target_modules = detect_target_modules(model)
    if resume_ckpt_path is not None:
        ckpt_targets = resume_meta.get("adapter_config", {}).get("target_modules")
        if isinstance(ckpt_targets, list) and ckpt_targets:
            target_modules = ckpt_targets
    emit_log(f"LoRA target_modules: {target_modules}", "ok")

    lora_config = LoraConfig(
        r=lora_r,
        lora_alpha=lora_alpha,
        lora_dropout=lora_dropout,
        bias="none",
        task_type="CAUSAL_LM",
        target_modules=target_modules,
    )

    t_start = time.time()

    class StudioTelemetryCallback(TrainerCallback):
        def on_log(self, args, state, control, logs=None, **kwargs):
            if not logs:
                return
            vram_gb = (
                round(torch.cuda.memory_allocated(0) / (1024**3), 2)
                if torch.cuda.is_available()
                else 0.0
            )
            peak_gb = (
                round(torch.cuda.max_memory_allocated(0) / (1024**3), 2)
                if torch.cuda.is_available()
                else 0.0
            )
            ram_used, ram_total, _ = read_system_ram_gb()
            emit_event(
                "progress",
                step=int(state.global_step),
                max_steps=max(1, int(state.max_steps)),
                epoch=round(float(state.epoch or 0.0), 3),
                total_epochs=int(job["epochs"]),
                loss=logs.get("loss"),
                eval_loss=logs.get("eval_loss"),
                lr=logs.get("learning_rate"),
                grad_norm=logs.get("grad_norm"),
                vram_gb=vram_gb,
                peak_vram_gb=peak_gb,
                ram_used_gb=ram_used,
                ram_total_gb=ram_total,
                elapsed_sec=round(time.time() - t_start, 1),
            )

        def on_save(self, args, state, control, **kwargs):
            # Immediately prune any previous checkpoint so ONLY 1 rolling checkpoint stays on disk!
            latest = adapter_dir / f"checkpoint-{state.global_step}"
            ok, _ = is_valid_checkpoint_dir(latest)
            if ok:
                enforce_single_rolling_checkpoint(adapter_dir, keep_ckpt=latest)
                emit_event("checkpoint_saved", step=int(state.global_step), path=str(latest))
                emit_log(
                    f"Rolling checkpoint UPDATED in-place -> {latest.name} (previous checkpoint replaced, 1 kept on disk).",
                    "ok",
                )

    has_eval = eval_ds is not None and len(eval_ds) > 0
    sft_kwargs: dict[str, Any] = dict(
        output_dir=str(adapter_dir),
        num_train_epochs=int(job["epochs"]),
        per_device_train_batch_size=int(job["batch_size"]),
        per_device_eval_batch_size=1,
        gradient_accumulation_steps=int(job["grad_accum"]),
        learning_rate=float(job["lr"]),
        lr_scheduler_type=str(job.get("lr_scheduler", "cosine")),
        warmup_ratio=float(job.get("warmup_ratio", 0.1)),
        weight_decay=float(job.get("weight_decay", 0.01)),
        max_grad_norm=float(job.get("max_grad_norm", 0.3)),
        optim="paged_adamw_8bit",
        bf16=use_bf16,
        fp16=not use_bf16,
        logging_steps=1,
        eval_strategy="epoch" if has_eval else "no",
        save_strategy="steps",
        save_steps=save_steps,
        save_total_limit=1,  # Always replace old checkpoint instead of accumulating duplicates!
        load_best_model_at_end=False,  # Prevents Trainer mismatch error with step-saving & keeps exactly 1 ckpt
        gradient_checkpointing=True,
        gradient_checkpointing_kwargs={"use_reentrant": False},
        max_length=int(job["max_seq_length"]),
        dataset_text_field="text",
        packing=False,
        dataloader_num_workers=0 if os.name == "nt" else 2,
        report_to="none",
    )
    sft_sig = inspect.signature(SFTConfig.__init__).parameters
    if "max_length" not in sft_sig and "max_seq_length" in sft_sig:
        sft_kwargs["max_seq_length"] = sft_kwargs.pop("max_length")

    training_args = SFTConfig(**sft_kwargs)

    trainer_kwargs: dict[str, Any] = dict(
        model=model,
        args=training_args,
        train_dataset=train_ds,
        eval_dataset=eval_ds,
        peft_config=lora_config,
        callbacks=[StudioTelemetryCallback()],
    )
    trainer_sig = inspect.signature(SFTTrainer.__init__).parameters
    if "processing_class" in trainer_sig:
        trainer_kwargs["processing_class"] = tokenizer
    else:
        trainer_kwargs["tokenizer"] = tokenizer

    emit_log(
        f"Training config | epochs={job['epochs']} | max_seq={job['max_seq_length']} | "
        f"lr={job['lr']} ({sft_kwargs['lr_scheduler_type']}) | lora_r={lora_r} | lora_alpha={lora_alpha} | "
        f"rolling_checkpoint_every={save_steps} steps",
        "ok",
    )
    trainer = SFTTrainer(**trainer_kwargs)

    if resume_ckpt_path is not None:
        # Check if already at/past max_steps for current epochs
        st = resume_meta.get("trainer_state", {})
        if int(st.get("max_steps", 0)) > 0 and int(st.get("global_step", 0)) >= int(st.get("max_steps", 0)):
            emit_log(
                f"Checkpoint {resume_ckpt_path.name} already reached max_steps={st.get('max_steps')} "
                f"for {job['epochs']} epoch(s). Saving final adapter cleanly (raise Epochs to train further).",
                "warn",
            )
            # Load adapter weights directly from checkpoint so final adapter is saved cleanly
            from peft import set_peft_model_state_dict
            from safetensors.torch import load_file

            sf_path = resume_ckpt_path / "adapter_model.safetensors"
            if sf_path.is_file():
                set_peft_model_state_dict(trainer.model, load_file(str(sf_path)))
        else:
            trainer.train(resume_from_checkpoint=str(resume_ckpt_path))
    else:
        trainer.train()

    emit_log(f"Saving final QLoRA adapter + tokenizer to {adapter_dir} ...", "info")
    trainer.model.save_pretrained(str(adapter_dir))
    tokenizer.save_pretrained(str(adapter_dir))
    enforce_single_rolling_checkpoint(adapter_dir)

    elapsed = round((time.time() - t_start) / 60.0, 2)
    emit_log(f"Phase 1 COMPLETE in {elapsed} min! Final QLoRA adapter saved to {adapter_dir}", "ok")

    del trainer, model
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    return 0


# =============================================================================
# PHASE 2 WORKER: CLEAN CPU MERGE -> ONE SINGLE `model.safetensors`
# =============================================================================


def worker_merge(job: dict[str, Any]) -> int:
    import torch
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer

    emit_event("stage", stage="merge", title="Phase 2/2: Clean BF16 Merge -> Single model.safetensors")

    base_dir = Path(job["base_model"])
    adapter_dir = Path(job["adapter_dir"])
    merged_dir = Path(job["merged_dir"])

    # Support fusing either the root final adapter OR the latest rolling checkpoint if training stopped early!
    adapter_source = adapter_dir
    if not (adapter_dir / "adapter_config.json").is_file():
        ckpt_path, _ = find_latest_valid_checkpoint(adapter_dir, cleanup_incomplete=False)
        if ckpt_path is not None:
            emit_log(
                f"Root adapter not finalized yet — automatically fusing latest verified checkpoint: {ckpt_path.name}!",
                "warn",
            )
            adapter_source = ckpt_path
        else:
            raise FileNotFoundError(
                f"No adapter_config.json or valid checkpoint found in QLoRA folder: {adapter_dir}."
            )

    merge_dtype_str = str(job.get("merge_dtype", "bfloat16")).lower()
    merge_dtype = torch.bfloat16 if merge_dtype_str == "bfloat16" else torch.float16

    emit_log(
        f"Reloading clean {merge_dtype_str.upper()} base model on CPU from {base_dir} "
        f"(zero GPU VRAM required, zero 4-bit quantization loss)...",
        "info",
    )
    emit_event("merge_progress", pct=15, note="Loading clean base model on CPU...")
    base_model = AutoModelForCausalLM.from_pretrained(
        str(base_dir),
        device_map="cpu",
        low_cpu_mem_usage=True,
        **_dtype_kwarg(AutoModelForCausalLM.from_pretrained, merge_dtype),
    )

    emit_event("merge_progress", pct=45, note="Fusing QLoRA weights into base model...")
    emit_log(f"Attaching QLoRA adapter from {adapter_source} and running merge_and_unload()...", "info")
    peft_model = PeftModel.from_pretrained(base_model, str(adapter_source))
    merged_model = peft_model.merge_and_unload()
    merged_model.to(dtype=merge_dtype)

    merged_dir.mkdir(parents=True, exist_ok=True)
    for old_shard in merged_dir.glob("model-*-of-*.safetensors"):
        old_shard.unlink(missing_ok=True)
    (merged_dir / "model.safetensors.index.json").unlink(missing_ok=True)

    emit_event("merge_progress", pct=60, note="Copying all Base Model JSON/config/tokenizer files...")
    copied: list[str] = []
    for fname in BASE_METADATA_FILES:
        src = base_dir / fname
        if src.is_file():
            shutil.copy2(src, merged_dir / fname)
            copied.append(fname)
    for src in base_dir.iterdir():
        if not src.is_file():
            continue
        if src.name == "model.safetensors.index.json" or src.suffix in (".safetensors", ".bin", ".pt"):
            continue
        if src.suffix in (".json", ".jinja", ".txt", ".model") and src.name not in copied:
            shutil.copy2(src, merged_dir / src.name)
            copied.append(src.name)
    emit_log(f"Copied base metadata files: {', '.join(sorted(copied))}", "info")

    emit_event("merge_progress", pct=72, note="Writing ONE single model.safetensors (max_shard_size=100GB)...")
    if getattr(merged_model, "generation_config", None) is not None:
        cur_max = getattr(merged_model.generation_config, "max_new_tokens", None)
        if cur_max is not None and int(cur_max) < 4096:
            merged_model.generation_config.max_new_tokens = 4096

    merged_model.save_pretrained(
        str(merged_dir),
        safe_serialization=True,
        max_shard_size="100GB",
    )

    emit_event("merge_progress", pct=90, note="Saving updated tokenizer & verifying single-file output...")
    tok_src = adapter_dir if (adapter_dir / "tokenizer_config.json").is_file() else base_dir
    tokenizer = AutoTokenizer.from_pretrained(str(tok_src), use_fast=True)
    apply_safe_chat_template(tokenizer, bool(job.get("force_chatml", True)))
    tokenizer.padding_side = "left"
    tokenizer.save_pretrained(str(merged_dir))

    (merged_dir / "model.safetensors.index.json").unlink(missing_ok=True)
    split_shards = list(merged_dir.glob("model-*-of-*.safetensors"))
    single_file = merged_dir / "model.safetensors"

    if split_shards:
        raise RuntimeError(f"Unexpected split shards generated: {[p.name for p in split_shards]}")
    if not single_file.is_file():
        raise RuntimeError("Expected single file `model.safetensors` was not found after save_pretrained()!")

    size_gb = single_file.stat().st_size / (1024**3)
    final_files = sorted(p.name for p in merged_dir.iterdir() if p.is_file())
    emit_event("merge_progress", pct=100, note="Single-file fused model verified 100%!")
    emit_log(
        f"VERIFIED SINGLE FILE: {single_file.name} ({size_gb:.2f} GB) — ZERO split shards, ZERO index.json!",
        "ok",
    )
    emit_log(f"Final fused folder ({len(final_files)} files): {', '.join(final_files)}", "ok")

    del merged_model, peft_model, base_model
    gc.collect()
    return 0


def run_worker_cli(mode: str, job_json_path: str) -> int:
    try:
        job = json.loads(Path(job_json_path).read_text(encoding="utf-8"))
        if mode == "train":
            return worker_train(job)
        if mode == "merge":
            return worker_merge(job)
        raise ValueError(f"Unknown worker mode: {mode}")
    except Exception as exc:
        emit_log(f"WORKER ERROR ({mode}): {exc}\n{traceback.format_exc()}", "error")
        return 1


# =============================================================================
# PYQT5 MASTER-CLASS STUDIO UI (Live GPU/RAM, Live Loss Chart, Rolling Resume)
# =============================================================================

DARK_STYLESHEET = """
QMainWindow, QWidget {
    background-color: #0d1117;
    color: #e6edf3;
    font-family: "Segoe UI", "Inter", sans-serif;
    font-size: 13px;
}
QGroupBox {
    background-color: #161b22;
    border: 1px solid #30363d;
    border-radius: 10px;
    margin-top: 12px;
    padding: 13px 12px 10px 12px;
    font-weight: 600;
    color: #79c0ff;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 14px;
    padding: 0 6px;
}
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {
    background-color: #0d1117;
    border: 1px solid #30363d;
    border-radius: 6px;
    padding: 5px 9px;
    color: #e6edf3;
    selection-background-color: #1f6feb;
}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {
    border: 1px solid #58a6ff;
}
QPushButton {
    background-color: #21262d;
    border: 1px solid #30363d;
    border-radius: 6px;
    padding: 6px 13px;
    color: #e6edf3;
    font-weight: 600;
}
QPushButton:hover {
    background-color: #30363d;
    border-color: #8b949e;
}
QPushButton:disabled {
    background-color: #161b22;
    color: #484f58;
    border-color: #21262d;
}
QPushButton#PrimaryBtn {
    background-color: #238636;
    border: 1px solid #2ea043;
    color: #ffffff;
    font-size: 13.5px;
    padding: 9px 16px;
}
QPushButton#PrimaryBtn:hover { background-color: #2ea043; }
QPushButton#MergeBtn {
    background-color: #1f6feb;
    border: 1px solid #388bfd;
    color: #ffffff;
    padding: 9px 14px;
}
QPushButton#MergeBtn:hover { background-color: #388bfd; }
QPushButton#DangerBtn {
    background-color: #da3633;
    border: 1px solid #f85149;
    color: #ffffff;
    padding: 9px 14px;
}
QPushButton#DangerBtn:hover { background-color: #f85149; }
QTableWidget {
    background-color: #0d1117;
    border: 1px solid #30363d;
    border-radius: 6px;
    gridline-color: #21262d;
}
QHeaderView::section {
    background-color: #161b22;
    color: #8b949e;
    padding: 5px;
    border: none;
    border-bottom: 1px solid #30363d;
    font-weight: 600;
}
QPlainTextEdit {
    background-color: #090c10;
    border: 1px solid #30363d;
    border-radius: 8px;
    font-family: "Cascadia Code", "Consolas", "Courier New", monospace;
    font-size: 12px;
    color: #c9d1d9;
    padding: 6px;
}
QTabWidget::pane {
    border: 1px solid #30363d;
    border-radius: 8px;
    background-color: #0d1117;
}
QTabBar::tab {
    background-color: #161b22;
    border: 1px solid #30363d;
    padding: 6px 14px;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    color: #8b949e;
    font-weight: 600;
}
QTabBar::tab:selected {
    background-color: #21262d;
    color: #f0f6fc;
    border-bottom-color: #21262d;
}
QProgressBar {
    background-color: #0d1117;
    border: 1px solid #30363d;
    border-radius: 6px;
    text-align: center;
    height: 20px;
    color: #ffffff;
    font-weight: 600;
}
QProgressBar::chunk { background-color: #238636; border-radius: 5px; }
QProgressBar#VramBar::chunk { background-color: #1f6feb; border-radius: 5px; }
QProgressBar#RamBar::chunk { background-color: #8957e5; border-radius: 5px; }
QLabel#StatusPillOk {
    background-color: #12261e;
    border: 1px solid #2ea043;
    border-radius: 6px;
    color: #3fb950;
    padding: 5px 10px;
    font-weight: 600;
}
QLabel#StatusPillResume {
    background-color: #112238;
    border: 1px solid #388bfd;
    border-radius: 6px;
    color: #79c0ff;
    padding: 5px 10px;
    font-weight: 600;
}
QLabel#StatusPillWarn {
    background-color: #2b2111;
    border: 1px solid #d29922;
    border-radius: 6px;
    color: #e3b341;
    padding: 5px 10px;
    font-weight: 600;
}
QLabel#MetricCard {
    background-color: #161b22;
    border: 1px solid #30363d;
    border-radius: 7px;
    padding: 6px 10px;
    font-weight: 600;
    color: #e6edf3;
}
"""


def launch_gui() -> int:
    try:
        from PyQt5.QtCore import QPointF, QProcess, Qt, QTimer
        from PyQt5.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
        from PyQt5.QtWidgets import (
            QApplication,
            QCheckBox,
            QComboBox,
            QDoubleSpinBox,
            QFileDialog,
            QGridLayout,
            QGroupBox,
            QHBoxLayout,
            QHeaderView,
            QLabel,
            QLineEdit,
            QMainWindow,
            QMessageBox,
            QPlainTextEdit,
            QProgressBar,
            QPushButton,
            QScrollArea,
            QSpinBox,
            QSplitter,
            QTableWidget,
            QTableWidgetItem,
            QTabWidget,
            QVBoxLayout,
            QWidget,
        )
    except ImportError:
        print(
            "PyQt5 is not installed. Install it first with:\n"
            "  pip install -r qlora_studio/requirements.txt",
            file=sys.stderr,
        )
        return 1

    class LiveLossChartWidget(QWidget):
        """Pure PyQt5 real-time Train Loss & Eval Loss chart (zero matplotlib dependency)."""

        def __init__(self) -> None:
            super().__init__()
            self.setMinimumHeight(175)
            self.train_points: list[tuple[int, float]] = []
            self.eval_points: list[tuple[int, float]] = []

        def clear_data(self) -> None:
            self.train_points.clear()
            self.eval_points.clear()
            self.update()

        def add_point(self, step: int, train_loss: float | None, eval_loss: float | None) -> None:
            if train_loss is not None:
                self.train_points.append((step, float(train_loss)))
            if eval_loss is not None:
                self.eval_points.append((step, float(eval_loss)))
            self.update()

        def paintEvent(self, _event: Any) -> None:  # noqa: N802
            p = QPainter(self)
            p.setRenderHint(QPainter.Antialiasing)
            w, h = self.width(), self.height()
            p.fillRect(0, 0, w, h, QColor("#090c10"))

            pad_l, pad_r, pad_t, pad_b = 54, 18, 24, 28
            plot_w = max(10, w - pad_l - pad_r)
            plot_h = max(10, h - pad_t - pad_b)

            # Plot frame + grid
            p.setPen(QPen(QColor("#21262d"), 1))
            for i in range(5):
                y = pad_t + int(plot_h * i / 4)
                p.drawLine(pad_l, y, pad_l + plot_w, y)
            p.drawRect(pad_l, pad_t, plot_w, plot_h)

            # Legend
            p.setFont(QFont("Segoe UI", 9, QFont.Bold))
            p.setPen(QColor("#58a6ff"))
            p.drawText(pad_l + 6, 15, "● Train Loss")
            p.setPen(QColor("#f78166"))
            p.drawText(pad_l + 95, 15, "◆ Eval Loss")

            all_pts = self.train_points + self.eval_points
            if not all_pts:
                p.setPen(QColor("#6e7681"))
                p.setFont(QFont("Segoe UI", 10))
                p.drawText(pad_l, pad_t, plot_w, plot_h, Qt.AlignCenter, "Live Train & Eval Loss Curve will draw here as steps run...")
                return

            steps = [pt[0] for pt in all_pts]
            losses = [pt[1] for pt in all_pts]
            min_s, max_s = min(steps), max(steps)
            if max_s == min_s:
                max_s = min_s + 1
            min_l, max_l = min(losses), max(losses)
            if abs(max_l - min_l) < 1e-6:
                min_l = max(0.0, min_l - 0.1)
                max_l = max_l + 0.1
            margin = (max_l - min_l) * 0.08
            lo_y, hi_y = max(0.0, min_l - margin), max_l + margin

            def to_xy(step_v: int, loss_v: float) -> QPointF:
                x = pad_l + ((step_v - min_s) / (max_s - min_s)) * plot_w
                y = pad_t + (1.0 - (loss_v - lo_y) / (hi_y - lo_y)) * plot_h
                return QPointF(x, y)

            # Y-axis labels
            p.setPen(QColor("#8b949e"))
            p.setFont(QFont("Consolas", 8))
            for i in range(5):
                val = hi_y - (hi_y - lo_y) * (i / 4.0)
                y = pad_t + int(plot_h * i / 4)
                p.drawText(4, y + 4, f"{val:.3f}")
            p.drawText(pad_l, h - 8, f"Step {min_s}")
            p.drawText(pad_l + plot_w - 60, h - 8, f"Step {max_s}")

            # Train loss polyline
            if self.train_points:
                path = QPainterPath()
                first = to_xy(*self.train_points[0])
                path.moveTo(first)
                for pt in self.train_points[1:]:
                    path.lineTo(to_xy(*pt))
                p.setPen(QPen(QColor("#58a6ff"), 2.2))
                p.drawPath(path)
                # Latest train dot
                last_pt = to_xy(*self.train_points[-1])
                p.setBrush(QColor("#58a6ff"))
                p.drawEllipse(last_pt, 3.5, 3.5)

            # Eval loss markers + line
            if self.eval_points:
                if len(self.eval_points) > 1:
                    epath = QPainterPath()
                    epath.moveTo(to_xy(*self.eval_points[0]))
                    for pt in self.eval_points[1:]:
                        epath.lineTo(to_xy(*pt))
                    p.setPen(QPen(QColor("#f78166"), 2.0, Qt.DashLine))
                    p.drawPath(epath)
                p.setPen(QPen(QColor("#ffffff"), 1))
                p.setBrush(QColor("#f78166"))
                for pt in self.eval_points:
                    c = to_xy(*pt)
                    p.drawRect(int(c.x() - 4), int(c.y() - 4), 8, 8)

    class QLoRAStudioWindow(QMainWindow):
        def __init__(self) -> None:
            super().__init__()
            self.setWindowTitle(
                "Universal QLoRA Studio (PyQt5) — Live GPU/RAM, Loss Curve, Rolling Checkpoint & Single-File Merger"
            )
            self.resize(1320, 920)

            self.process: QProcess | None = None
            self.pipeline_queue: list[str] = []
            self.current_job_file: Path | None = None
            self.stdout_buf = ""
            self.jsonl_entries: list[dict[str, Any]] = []
            self.best_train_loss: float | None = None
            self.best_eval_loss: float | None = None

            self._build_ui()
            self._load_settings()

            # Continuous 1-second hardware telemetry timer (GPU VRAM, GPU Util, Temp & System RAM)
            self.hw_timer = QTimer(self)
            self.hw_timer.timeout.connect(self._poll_hardware_telemetry)
            self.hw_timer.start(1000)
            self._poll_hardware_telemetry()

        def _build_ui(self) -> None:
            central = QWidget()
            self.setCentralWidget(central)
            root = QVBoxLayout(central)
            root.setContentsMargins(12, 10, 12, 10)
            root.setSpacing(8)

            # Top Header + Live GPU/RAM Telemetry Strip
            header = QHBoxLayout()
            title = QLabel("Universal QLoRA Studio — Rolling Auto-Resume & Single-File .safetensors")
            title.setFont(QFont("Segoe UI", 15, QFont.Bold))
            title.setStyleSheet("color: #f0f6fc;")
            header.addWidget(title)
            header.addStretch()
            self.gpu_pill = QLabel("Detecting GPU...")
            self.gpu_pill.setObjectName("StatusPillWarn")
            header.addWidget(self.gpu_pill)
            root.addLayout(header)

            # Dedicated Live Hardware Consumption Bar (GPU VRAM + GPU Util/Temp + System RAM)
            hw_row = QHBoxLayout()
            hw_row.setSpacing(10)

            self.vram_bar = QProgressBar()
            self.vram_bar.setObjectName("VramBar")
            self.vram_bar.setRange(0, 100)
            self.vram_bar.setValue(0)
            self.vram_bar.setFormat("GPU VRAM: Detecting...")

            self.ram_bar = QProgressBar()
            self.ram_bar.setObjectName("RamBar")
            self.ram_bar.setRange(0, 100)
            self.ram_bar.setValue(0)
            self.ram_bar.setFormat("System RAM: Detecting...")

            hw_row.addWidget(self.vram_bar, stretch=1)
            hw_row.addWidget(self.ram_bar, stretch=1)
            root.addLayout(hw_row)

            # Main vertical splitter
            splitter = QSplitter(Qt.Vertical)
            root.addWidget(splitter, stretch=1)

            # --- TOP SCROLLABLE CONFIG AREA ---
            top_scroll = QScrollArea()
            top_scroll.setWidgetResizable(True)
            top_scroll.setFrameShape(QScrollArea.NoFrame)
            top_container = QWidget()
            top_layout = QVBoxLayout(top_container)
            top_layout.setContentsMargins(0, 0, 4, 0)
            top_layout.setSpacing(8)

            # 1. FOUR REQUIRED FOLDER PICKERS
            folders_box = QGroupBox("1. Pipeline Folders (4 Required Paths + Instant Auto-Resume Detection)")
            fgrid = QGridLayout(folders_box)
            fgrid.setVerticalSpacing(6)
            fgrid.setHorizontalSpacing(8)

            self.dataset_dir_edit = QLineEdit()
            self.dataset_dir_edit.setPlaceholderText("Folder containing all your .jsonl dataset files...")
            self.dataset_dir_edit.textChanged.connect(self._on_dataset_dir_changed)
            btn_ds = QPushButton("Browse Datasets...")
            btn_ds.clicked.connect(lambda: self._browse_folder(self.dataset_dir_edit, "Select Datasets Folder (.jsonl)"))

            self.base_model_edit = QLineEdit()
            self.base_model_edit.setPlaceholderText(r"Base Model folder (e.g. D:\.Projs\UIIMG\LLMModles\Qwen3S\model)")
            self.base_model_edit.textChanged.connect(self._on_base_model_changed)
            btn_base = QPushButton("Browse Base Model...")
            btn_base.clicked.connect(lambda: self._browse_folder(self.base_model_edit, "Select Base Model Folder"))

            self.adapter_dir_edit = QLineEdit()
            self.adapter_dir_edit.setPlaceholderText(
                r"QLoRA Folder (empty = new run | existing checkpoint = auto-resumes from last step!)"
            )
            self.adapter_dir_edit.textChanged.connect(self._on_adapter_dir_changed)
            btn_ad = QPushButton("Browse QLoRA Folder...")
            btn_ad.clicked.connect(lambda: self._browse_folder(self.adapter_dir_edit, "Select QLoRA Adapter Folder"))

            self.merged_dir_edit = QLineEdit()
            self.merged_dir_edit.setPlaceholderText(
                r"Final Fused Folder (writes 1 single model.safetensors + copies all Base Model JSONs)"
            )
            btn_mg = QPushButton("Browse Final Fused Folder...")
            btn_mg.clicked.connect(lambda: self._browse_folder(self.merged_dir_edit, "Select Final Fused Model Folder"))

            for r_idx, (lbl, edit, btn) in enumerate(
                [
                    ("1) Datasets Folder (.jsonl):", self.dataset_dir_edit, btn_ds),
                    ("2) Base Model Folder:", self.base_model_edit, btn_base),
                    ("3) QLoRA Adapter Folder:", self.adapter_dir_edit, btn_ad),
                    ("4) Final Single-File Fused Folder:", self.merged_dir_edit, btn_mg),
                ]
            ):
                label = QLabel(lbl)
                label.setStyleSheet("font-weight: 600; color: #c9d1d9;")
                fgrid.addWidget(label, r_idx, 0)
                fgrid.addWidget(edit, r_idx, 1)
                fgrid.addWidget(btn, r_idx, 2)

            # Status pills for Base Model + QLoRA Resume State
            status_row = QHBoxLayout()
            self.base_model_badge = QLabel("Base Model: Not selected")
            self.base_model_badge.setObjectName("StatusPillWarn")
            self.adapter_badge = QLabel("QLoRA Folder: Not selected")
            self.adapter_badge.setObjectName("StatusPillWarn")
            self.btn_clear_ckpt = QPushButton("Clear Checkpoints (Start Fresh)")
            self.btn_clear_ckpt.clicked.connect(self._clear_adapter_checkpoints)
            status_row.addWidget(self.base_model_badge, stretch=1)
            status_row.addWidget(self.adapter_badge, stretch=1)
            status_row.addWidget(self.btn_clear_ckpt)
            fgrid.addLayout(status_row, 4, 0, 1, 3)

            top_layout.addWidget(folders_box)

            # 2. MIDDLE ROW: Discovered .jsonl Table + Full Tunable Training & Checkpoint Settings
            mid_row = QHBoxLayout()
            mid_row.setSpacing(10)

            ds_box = QGroupBox("2. Discovered .jsonl Files")
            ds_vbox = QVBoxLayout(ds_box)

            ds_tools = QHBoxLayout()
            self.recursive_cb = QCheckBox("Subfolders")
            self.recursive_cb.setChecked(True)
            self.recursive_cb.stateChanged.connect(self._on_dataset_dir_changed)
            self.dedup_cb = QCheckBox("Deduplicate")
            self.dedup_cb.setChecked(True)
            btn_smart = QPushButton("Smart Select")
            btn_smart.clicked.connect(self._smart_select_jsonl)
            btn_all = QPushButton("Select All")
            btn_all.clicked.connect(lambda: self._set_all_jsonl(True))
            btn_rescan = QPushButton("Rescan")
            btn_rescan.clicked.connect(self._on_dataset_dir_changed)
            ds_tools.addWidget(self.recursive_cb)
            ds_tools.addWidget(self.dedup_cb)
            ds_tools.addStretch()
            ds_tools.addWidget(btn_smart)
            ds_tools.addWidget(btn_all)
            ds_tools.addWidget(btn_rescan)
            ds_vbox.addLayout(ds_tools)

            self.jsonl_table = QTableWidget(0, 5)
            self.jsonl_table.setHorizontalHeaderLabels(["Use", "File", "Role", "Rows", "Note"])
            self.jsonl_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
            self.jsonl_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
            self.jsonl_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
            self.jsonl_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
            self.jsonl_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeToContents)
            self.jsonl_table.verticalHeader().setVisible(False)
            self.jsonl_table.setMinimumHeight(135)
            ds_vbox.addWidget(self.jsonl_table)

            self.ds_summary_lbl = QLabel("0 files selected")
            self.ds_summary_lbl.setStyleSheet("color: #8b949e;")
            ds_vbox.addWidget(self.ds_summary_lbl)
            mid_row.addWidget(ds_box, stretch=5)

            # Full Hyperparameters + Rolling Checkpoint Settings
            hp_box = QGroupBox("3. Training, LR, Rolling Checkpoint & Single-File Merge Settings")
            hp_grid = QGridLayout(hp_box)
            hp_grid.setVerticalSpacing(6)
            hp_grid.setHorizontalSpacing(8)

            self.lr_spin = QDoubleSpinBox()
            self.lr_spin.setDecimals(6)
            self.lr_spin.setRange(0.000001, 0.010000)
            self.lr_spin.setSingleStep(0.000020)
            self.lr_spin.setValue(0.000150)

            self.sched_combo = QComboBox()
            self.sched_combo.addItems(["cosine", "linear", "constant_with_warmup"])

            self.save_steps_spin = QSpinBox()
            self.save_steps_spin.setRange(1, 5000)
            self.save_steps_spin.setSingleStep(5)
            self.save_steps_spin.setValue(20)
            self.save_steps_spin.setToolTip(
                "Overwrites/updates the single rolling checkpoint every N optimizer steps so crash recovery never wastes disk."
            )

            self.epochs_spin = QSpinBox()
            self.epochs_spin.setRange(1, 30)
            self.epochs_spin.setValue(3)

            self.seq_spin = QSpinBox()
            self.seq_spin.setRange(512, 32768)
            self.seq_spin.setSingleStep(512)
            self.seq_spin.setValue(4096)

            self.lora_r_spin = QSpinBox()
            self.lora_r_spin.setRange(4, 256)
            self.lora_r_spin.setSingleStep(8)
            self.lora_r_spin.setValue(32)

            self.lora_alpha_spin = QSpinBox()
            self.lora_alpha_spin.setRange(8, 512)
            self.lora_alpha_spin.setSingleStep(8)
            self.lora_alpha_spin.setValue(64)

            self.lora_dropout_spin = QDoubleSpinBox()
            self.lora_dropout_spin.setDecimals(3)
            self.lora_dropout_spin.setRange(0.0, 0.5)
            self.lora_dropout_spin.setSingleStep(0.01)
            self.lora_dropout_spin.setValue(0.05)

            self.batch_spin = QSpinBox()
            self.batch_spin.setRange(1, 16)
            self.batch_spin.setValue(1)

            self.grad_accum_spin = QSpinBox()
            self.grad_accum_spin.setRange(1, 64)
            self.grad_accum_spin.setValue(8)

            self.warmup_spin = QDoubleSpinBox()
            self.warmup_spin.setDecimals(2)
            self.warmup_spin.setRange(0.0, 0.5)
            self.warmup_spin.setSingleStep(0.02)
            self.warmup_spin.setValue(0.10)

            self.wd_spin = QDoubleSpinBox()
            self.wd_spin.setDecimals(3)
            self.wd_spin.setRange(0.0, 0.5)
            self.wd_spin.setSingleStep(0.005)
            self.wd_spin.setValue(0.010)

            self.merge_dtype_combo = QComboBox()
            self.merge_dtype_combo.addItems(["bfloat16", "float16"])

            self.auto_resume_cb = QCheckBox("Auto-Resume from QLoRA folder if checkpoint exists")
            self.auto_resume_cb.setChecked(True)
            self.force_chatml_cb = QCheckBox("Inject lossless ChatML (<think> + <tool_call>)")
            self.force_chatml_cb.setChecked(True)

            hp_rows = [
                ("Learning Rate:", self.lr_spin, "LR Scheduler:", self.sched_combo),
                ("Checkpoint Every N Steps:", self.save_steps_spin, "Epochs:", self.epochs_spin),
                ("Max Seq Length:", self.seq_spin, "Merge Precision:", self.merge_dtype_combo),
                ("LoRA Rank (r):", self.lora_r_spin, "LoRA Alpha:", self.lora_alpha_spin),
                ("LoRA Dropout:", self.lora_dropout_spin, "Warmup Ratio:", self.warmup_spin),
                ("Micro Batch:", self.batch_spin, "Grad Accum:", self.grad_accum_spin),
                ("Weight Decay:", self.wd_spin, "", QLabel("")),
            ]
            for r_i, (l1, w1, l2, w2) in enumerate(hp_rows):
                hp_grid.addWidget(QLabel(l1), r_i, 0)
                hp_grid.addWidget(w1, r_i, 1)
                if l2:
                    hp_grid.addWidget(QLabel(l2), r_i, 2)
                    hp_grid.addWidget(w2, r_i, 3)

            hp_grid.addWidget(self.auto_resume_cb, 7, 0, 1, 2)
            hp_grid.addWidget(self.force_chatml_cb, 7, 2, 1, 2)

            mid_row.addWidget(hp_box, stretch=5)
            top_layout.addLayout(mid_row)
            top_scroll.setWidget(top_container)
            splitter.addWidget(top_scroll)

            # --- BOTTOM: CONTROLS + METRICS + LIVE LOSS CHART / TABLE / CONSOLE ---
            bottom = QWidget()
            bot = QVBoxLayout(bottom)
            bot.setContentsMargins(0, 6, 0, 0)
            bot.setSpacing(7)

            # Buttons
            btn_row = QHBoxLayout()
            self.btn_run_all = QPushButton("Start / Resume Full Pipeline (Train QLoRA -> Fuse Single model.safetensors)")
            self.btn_run_all.setObjectName("PrimaryBtn")
            self.btn_run_all.clicked.connect(lambda: self._start_pipeline(["train", "merge"]))

            self.btn_train_only = QPushButton("Train / Resume QLoRA Only")
            self.btn_train_only.clicked.connect(lambda: self._start_pipeline(["train"]))

            self.btn_merge_only = QPushButton("Fuse Existing QLoRA -> Single .safetensors")
            self.btn_merge_only.setObjectName("MergeBtn")
            self.btn_merge_only.clicked.connect(lambda: self._start_pipeline(["merge"]))

            self.btn_stop = QPushButton("Stop Safely")
            self.btn_stop.setObjectName("DangerBtn")
            self.btn_stop.setEnabled(False)
            self.btn_stop.clicked.connect(self._stop_pipeline)

            btn_row.addWidget(self.btn_run_all, stretch=3)
            btn_row.addWidget(self.btn_train_only, stretch=2)
            btn_row.addWidget(self.btn_merge_only, stretch=2)
            btn_row.addWidget(self.btn_stop, stretch=1)
            bot.addLayout(btn_row)

            # Live Metric Cards Row (All Losses + LR + Checkpoint Status)
            m_row = QHBoxLayout()
            self.stage_card = QLabel("Stage: Idle")
            self.loss_card = QLabel("Train Loss: —")
            self.best_loss_card = QLabel("Best Train: —")
            self.eval_card = QLabel("Eval Loss: —")
            self.lr_card = QLabel("Current LR: —")
            self.ckpt_card = QLabel("Last Checkpoint: —")
            for card in (
                self.stage_card,
                self.loss_card,
                self.best_loss_card,
                self.eval_card,
                self.lr_card,
                self.ckpt_card,
            ):
                card.setObjectName("MetricCard")
                m_row.addWidget(card)
            bot.addLayout(m_row)

            self.progress_bar = QProgressBar()
            self.progress_bar.setRange(0, 100)
            self.progress_bar.setValue(0)
            self.progress_bar.setFormat("Ready")
            bot.addWidget(self.progress_bar)

            # Tabbed Live Dashboard: (1) Live Loss Curve + Logs side-by-side, (2) Full Loss History Table
            tabs = QTabWidget()

            tab_live = QWidget()
            live_split = QSplitter(Qt.Horizontal)
            self.loss_chart = LiveLossChartWidget()
            self.log_box = QPlainTextEdit()
            self.log_box.setReadOnly(True)
            self.log_box.setPlaceholderText("Live training, rolling checkpoint, and single-file merge logs...")
            live_split.addWidget(self.loss_chart)
            live_split.addWidget(self.log_box)
            live_split.setSizes([520, 740])
            tl_lay = QVBoxLayout(tab_live)
            tl_lay.setContentsMargins(6, 6, 6, 6)
            tl_lay.addWidget(live_split)

            tab_table = QWidget()
            tt_lay = QVBoxLayout(tab_table)
            tt_lay.setContentsMargins(6, 6, 6, 6)
            self.loss_table = QTableWidget(0, 7)
            self.loss_table.setHorizontalHeaderLabels(
                ["Step", "Epoch", "Train Loss", "Eval Loss", "Learning Rate", "Grad Norm", "PyTorch VRAM"]
            )
            self.loss_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
            self.loss_table.verticalHeader().setVisible(False)
            tt_lay.addWidget(self.loss_table)

            tabs.addTab(tab_live, "Live Loss Curve & Console")
            tabs.addTab(tab_table, "All Losses History Table (Every Step)")
            bot.addWidget(tabs, stretch=1)

            splitter.addWidget(bottom)
            splitter.setSizes([455, 415])

        # ---- LIVE 1-SECOND HARDWARE TELEMETRY ----
        def _poll_hardware_telemetry(self) -> None:
            gpu = read_gpu_stats()
            if gpu["available"]:
                self.gpu_pill.setText(
                    f"GPU: {gpu['name']} | Util {gpu['util_pct']}% | {gpu['temp_c']}°C"
                )
                self.gpu_pill.setObjectName("StatusPillOk")
                self.vram_bar.setValue(min(100, int(round(gpu["vram_pct"]))))
                self.vram_bar.setFormat(
                    f"GPU VRAM: {gpu['vram_used_gb']:.2f} / {gpu['vram_total_gb']:.2f} GB ({gpu['vram_pct']:.1f}%) | "
                    f"GPU Load {gpu['util_pct']}% | {gpu['temp_c']}°C"
                )
            else:
                self.gpu_pill.setText("GPU: nvidia-smi not found / CPU mode")
                self.gpu_pill.setObjectName("StatusPillWarn")
                self.vram_bar.setValue(0)
                self.vram_bar.setFormat("GPU VRAM: Unavailable")
            self.gpu_pill.style().unpolish(self.gpu_pill)
            self.gpu_pill.style().polish(self.gpu_pill)

            ram_used, ram_total, ram_pct = read_system_ram_gb()
            if ram_total > 0:
                self.ram_bar.setValue(min(100, int(round(ram_pct))))
                self.ram_bar.setFormat(f"System RAM: {ram_used:.2f} / {ram_total:.2f} GB ({ram_pct:.1f}%)")
            else:
                self.ram_bar.setValue(0)
                self.ram_bar.setFormat("System RAM: Unavailable")

        # ---- FOLDER HANDLERS ----
        def _browse_folder(self, target_edit: QLineEdit, title: str) -> None:
            start = target_edit.text().strip() or str(Path.cwd())
            chosen = QFileDialog.getExistingDirectory(self, title, start)
            if chosen:
                target_edit.setText(chosen)
                self._save_settings()

        def _on_base_model_changed(self) -> None:
            raw = self.base_model_edit.text().strip()
            if not raw:
                self.base_model_badge.setText("Base Model: Not selected")
                self.base_model_badge.setObjectName("StatusPillWarn")
            else:
                info = inspect_base_model_folder(Path(raw))
                if info["valid"]:
                    self.base_model_badge.setText(info["summary"])
                    self.base_model_badge.setObjectName("StatusPillOk")
                else:
                    self.base_model_badge.setText("INVALID BASE MODEL: " + " | ".join(info["errors"]))
                    self.base_model_badge.setObjectName("StatusPillWarn")
            self.base_model_badge.style().unpolish(self.base_model_badge)
            self.base_model_badge.style().polish(self.base_model_badge)

        def _on_adapter_dir_changed(self) -> None:
            raw = self.adapter_dir_edit.text().strip()
            if not raw:
                self.adapter_badge.setText("QLoRA Folder: Not selected")
                self.adapter_badge.setObjectName("StatusPillWarn")
            else:
                info = inspect_adapter_folder(Path(raw))
                self.adapter_badge.setText(info["summary"])
                if info["mode"] == "resume":
                    self.adapter_badge.setObjectName("StatusPillResume")
                    self.ckpt_card.setText(f"Last Checkpoint: Step {info['global_step']}")
                elif info["mode"] == "completed":
                    self.adapter_badge.setObjectName("StatusPillOk")
                    self.ckpt_card.setText(f"Last Checkpoint: Done (Step {info['global_step']})")
                else:
                    self.adapter_badge.setObjectName("StatusPillWarn")
                    self.ckpt_card.setText("Last Checkpoint: New Run")
            self.adapter_badge.style().unpolish(self.adapter_badge)
            self.adapter_badge.style().polish(self.adapter_badge)

        def _clear_adapter_checkpoints(self) -> None:
            raw = self.adapter_dir_edit.text().strip()
            if not raw or not Path(raw).is_dir():
                return
            ans = QMessageBox.question(
                self,
                "Clear QLoRA Checkpoints?",
                f"Delete all checkpoints and saved adapter files inside:\n{raw}\n\n"
                "This lets you start a brand-new QLoRA run from Step 0.",
                QMessageBox.Yes | QMessageBox.No,
            )
            if ans != QMessageBox.Yes:
                return
            ad = Path(raw)
            for child in ad.iterdir():
                if child.is_dir() and CKPT_DIR_RE.match(child.name):
                    shutil.rmtree(child, ignore_errors=True)
                elif child.is_file() and child.name.startswith(("adapter_", "tokenizer", "special_tokens", "README")):
                    child.unlink(missing_ok=True)
            self._on_adapter_dir_changed()
            self._append_log(f"Cleared QLoRA checkpoints in {ad} — ready for a fresh Step 0 run.", "warn")

        def _on_dataset_dir_changed(self) -> None:
            raw = self.dataset_dir_edit.text().strip()
            self.jsonl_entries = scan_jsonl_files(Path(raw), recursive=self.recursive_cb.isChecked()) if raw else []
            self.jsonl_table.blockSignals(True)
            self.jsonl_table.setRowCount(len(self.jsonl_entries))
            for r, entry in enumerate(self.jsonl_entries):
                chk_item = QTableWidgetItem()
                chk_item.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled)
                chk_item.setCheckState(Qt.Checked if entry["selected"] else Qt.Unchecked)
                self.jsonl_table.setItem(r, 0, chk_item)

                f_item = QTableWidgetItem(entry["rel"])
                f_item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
                self.jsonl_table.setItem(r, 1, f_item)

                role_combo = QComboBox()
                role_combo.addItems(["train", "eval"])
                role_combo.setCurrentText("eval" if entry["role"] == "eval" else "train")
                role_combo.currentTextChanged.connect(self._update_ds_summary)
                self.jsonl_table.setCellWidget(r, 2, role_combo)

                cnt_item = QTableWidgetItem(f"{entry['lines']:,} ({entry['size_kb']} KB)")
                cnt_item.setFlags(Qt.ItemIsEnabled)
                self.jsonl_table.setItem(r, 3, cnt_item)

                note_item = QTableWidgetItem(entry["note"])
                note_item.setFlags(Qt.ItemIsEnabled)
                self.jsonl_table.setItem(r, 4, note_item)

            self.jsonl_table.blockSignals(False)
            try:
                self.jsonl_table.itemChanged.disconnect(self._update_ds_summary)
            except TypeError:
                pass
            self.jsonl_table.itemChanged.connect(self._update_ds_summary)
            self._update_ds_summary()

        def _set_all_jsonl(self, checked: bool) -> None:
            self.jsonl_table.blockSignals(True)
            for r in range(self.jsonl_table.rowCount()):
                item = self.jsonl_table.item(r, 0)
                if item:
                    item.setCheckState(Qt.Checked if checked else Qt.Unchecked)
            self.jsonl_table.blockSignals(False)
            self._update_ds_summary()

        def _smart_select_jsonl(self) -> None:
            self.jsonl_table.blockSignals(True)
            for r, entry in enumerate(self.jsonl_entries):
                item = self.jsonl_table.item(r, 0)
                if item:
                    item.setCheckState(Qt.Checked if entry["selected"] else Qt.Unchecked)
            self.jsonl_table.blockSignals(False)
            self._update_ds_summary()

        def _collect_selected_files(self) -> tuple[list[str], list[str], int, int]:
            train_files: list[str] = []
            eval_files: list[str] = []
            train_rows = 0
            eval_rows = 0
            for r, entry in enumerate(self.jsonl_entries):
                item = self.jsonl_table.item(r, 0)
                if item and item.checkState() == Qt.Checked:
                    combo = self.jsonl_table.cellWidget(r, 2)
                    role = combo.currentText() if isinstance(combo, QComboBox) else "train"
                    if role == "eval":
                        eval_files.append(entry["path"])
                        eval_rows += entry["lines"]
                    else:
                        train_files.append(entry["path"])
                        train_rows += entry["lines"]
            return train_files, eval_files, train_rows, eval_rows

        def _update_ds_summary(self, *args: Any) -> None:
            tf, ef, tr_n, ev_n = self._collect_selected_files()
            self.ds_summary_lbl.setText(
                f"Selected: {len(tf) + len(ef)} file(s) — "
                f"{len(tf)} train ({tr_n:,} rows) | {len(ef)} eval ({ev_n:,} rows)"
            )

        def _append_log(self, text: str, level: str = "info") -> None:
            prefix = {"info": "[INFO]", "ok": "[OK]  ", "warn": "[WARN]", "error": "[ERR] "}.get(level, "[LOG] ")
            self.log_box.appendPlainText(f"{prefix} {text}")

        def _record_loss_row(
            self,
            step: int,
            epoch: float,
            train_loss: float | None,
            eval_loss: float | None,
            lr: float | None,
            grad_norm: float | None,
            vram_gb: float | None,
        ) -> None:
            if train_loss is None and eval_loss is None:
                return
            self.loss_chart.add_point(step, train_loss, eval_loss)
            if train_loss is not None:
                self.loss_card.setText(f"Train Loss: {train_loss:.4f}")
                if self.best_train_loss is None or train_loss < self.best_train_loss:
                    self.best_train_loss = train_loss
                    self.best_loss_card.setText(f"Best Train: {train_loss:.4f}")
            if eval_loss is not None:
                self.eval_card.setText(f"Eval Loss: {eval_loss:.4f}")
                if self.best_eval_loss is None or eval_loss < self.best_eval_loss:
                    self.best_eval_loss = eval_loss
            if lr is not None:
                self.lr_card.setText(f"Current LR: {lr:.2e}")

            r = self.loss_table.rowCount()
            self.loss_table.insertRow(r)
            vals = [
                str(step),
                f"{epoch:.3f}",
                f"{train_loss:.4f}" if train_loss is not None else "—",
                f"{eval_loss:.4f}" if eval_loss is not None else "—",
                f"{lr:.2e}" if lr is not None else "—",
                f"{grad_norm:.3f}" if grad_norm is not None else "—",
                f"{vram_gb:.2f} GB" if vram_gb is not None else "—",
            ]
            for c, val in enumerate(vals):
                it = QTableWidgetItem(val)
                it.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
                self.loss_table.setItem(r, c, it)
            self.loss_table.scrollToBottom()

        def _set_running_ui(self, running: bool) -> None:
            self.btn_run_all.setEnabled(not running)
            self.btn_train_only.setEnabled(not running)
            self.btn_merge_only.setEnabled(not running)
            self.btn_clear_ckpt.setEnabled(not running)
            self.btn_stop.setEnabled(running)

        def _start_pipeline(self, phases: list[str]) -> None:
            base_dir = self.base_model_edit.text().strip()
            adapter_dir = self.adapter_dir_edit.text().strip()
            merged_dir = self.merged_dir_edit.text().strip()

            base_info = inspect_base_model_folder(Path(base_dir))
            if not base_info["valid"]:
                QMessageBox.critical(self, "Invalid Base Model", "Please select a valid Base Model folder first.")
                return
            if not adapter_dir:
                QMessageBox.critical(self, "Missing QLoRA Folder", "Please choose the QLoRA Adapter folder.")
                return
            if "merge" in phases and not merged_dir:
                QMessageBox.critical(
                    self, "Missing Final Fused Folder", "Please choose the Final Single-File Fused Model folder."
                )
                return

            train_files, eval_files, _, _ = self._collect_selected_files()
            if "train" in phases and not train_files:
                QMessageBox.critical(
                    self,
                    "No Training .jsonl Files Selected",
                    "Please pick a Datasets Folder and check at least one training .jsonl file.",
                )
                return

            self._save_settings()
            job = {
                "base_model": base_dir,
                "adapter_dir": adapter_dir,
                "merged_dir": merged_dir,
                "train_files": train_files,
                "eval_files": eval_files,
                "deduplicate": self.dedup_cb.isChecked(),
                "max_seq_length": self.seq_spin.value(),
                "epochs": self.epochs_spin.value(),
                "lr": self.lr_spin.value(),
                "lr_scheduler": self.sched_combo.currentText(),
                "warmup_ratio": self.warmup_spin.value(),
                "weight_decay": self.wd_spin.value(),
                "max_grad_norm": 0.3,
                "save_steps": self.save_steps_spin.value(),
                "lora_r": self.lora_r_spin.value(),
                "lora_alpha": self.lora_alpha_spin.value(),
                "lora_dropout": self.lora_dropout_spin.value(),
                "batch_size": self.batch_spin.value(),
                "grad_accum": self.grad_accum_spin.value(),
                "merge_dtype": self.merge_dtype_combo.currentText(),
                "auto_resume": self.auto_resume_cb.isChecked(),
                "force_chatml": self.force_chatml_cb.isChecked(),
            }

            Path(adapter_dir).mkdir(parents=True, exist_ok=True)
            self.current_job_file = Path(adapter_dir) / "_studio_job.json"
            self.current_job_file.write_text(json.dumps(job, indent=2), encoding="utf-8")

            self.log_box.clear()
            self.loss_chart.clear_data()
            self.loss_table.setRowCount(0)
            self.best_train_loss = None
            self.best_eval_loss = None
            self.loss_card.setText("Train Loss: —")
            self.best_loss_card.setText("Best Train: —")
            self.eval_card.setText("Eval Loss: —")
            self.lr_card.setText("Current LR: —")
            self.progress_bar.setValue(0)

            self.pipeline_queue = list(phases)
            self._set_running_ui(True)
            self._launch_next_phase()

        def _launch_next_phase(self) -> None:
            if not self.pipeline_queue:
                self._set_running_ui(False)
                self._on_adapter_dir_changed()
                self.stage_card.setText("Stage: Completed 100%")
                self.progress_bar.setValue(100)
                self.progress_bar.setFormat("Pipeline Complete!")
                self._append_log("ALL REQUESTED PHASES FINISHED SUCCESSFULLY!", "ok")
                QMessageBox.information(
                    self,
                    "QLoRA Studio Complete",
                    "Pipeline finished successfully!\n\n"
                    f"QLoRA Folder: {self.adapter_dir_edit.text().strip()}\n"
                    f"Final Single-File Model: {self.merged_dir_edit.text().strip()}",
                )
                return

            phase = self.pipeline_queue.pop(0)
            self.stdout_buf = ""
            self.process = QProcess(self)
            self.process.setProcessChannelMode(QProcess.MergedChannels)
            self.process.readyReadStandardOutput.connect(self._on_process_output)
            self.process.finished.connect(lambda code, _st, p=phase: self._on_phase_finished(p, code))

            script_path = str(Path(__file__).resolve())
            args = [script_path, "--worker", phase, "--job-json", str(self.current_job_file)]
            self._append_log(f"Launching isolated subprocess for phase '{phase}'...", "info")
            self.process.start(sys.executable, args)

        def _on_process_output(self) -> None:
            if not self.process:
                return
            chunk = bytes(self.process.readAllStandardOutput()).decode("utf-8", errors="replace")
            self.stdout_buf += chunk
            while "\n" in self.stdout_buf:
                line, self.stdout_buf = self.stdout_buf.split("\n", 1)
                line = line.rstrip("\r")
                if not line:
                    continue
                if line.startswith(EVENT_PREFIX):
                    try:
                        ev = json.loads(line[len(EVENT_PREFIX) :])
                        self._handle_event(ev)
                    except Exception:
                        self._append_log(line, "info")
                else:
                    self.log_box.appendPlainText(line)

        def _handle_event(self, ev: dict[str, Any]) -> None:
            kind = ev.get("event")
            if kind == "log":
                self._append_log(str(ev.get("text", "")), str(ev.get("level", "info")))
            elif kind == "stage":
                title = str(ev.get("title", "Working..."))
                self.stage_card.setText(f"Stage: {title}")
                self.progress_bar.setValue(0)
                self.progress_bar.setFormat(title)
            elif kind == "history_replay":
                items = ev.get("items", [])
                max_steps = max(1, int(ev.get("max_steps", 1)))
                last_step = 0
                for it in items:
                    last_step = int(it.get("step", 0))
                    self._record_loss_row(
                        step=last_step,
                        epoch=float(it.get("epoch", 0.0)),
                        train_loss=it.get("loss"),
                        eval_loss=it.get("eval_loss"),
                        lr=it.get("lr"),
                        grad_norm=it.get("grad_norm"),
                        vram_gb=None,
                    )
                pct = min(100, int(round((last_step / max_steps) * 100)))
                self.progress_bar.setValue(pct)
                self.progress_bar.setFormat(f"Resuming from Step {last_step}/{max_steps} ({pct}%)...")
                self.ckpt_card.setText(f"Resumed: Step {last_step}")
            elif kind == "checkpoint_saved":
                step = int(ev.get("step", 0))
                self.ckpt_card.setText(f"Last Checkpoint: Step {step}")
                self._on_adapter_dir_changed()
            elif kind == "progress":
                step = int(ev.get("step", 0))
                max_steps = max(1, int(ev.get("max_steps", 1)))
                pct = min(100, int(round((step / max_steps) * 100)))
                self.progress_bar.setValue(pct)
                self.progress_bar.setFormat(
                    f"Step {step}/{max_steps} (Epoch {ev.get('epoch', 0)}/{ev.get('total_epochs', 0)}) — {pct}%"
                )
                self._record_loss_row(
                    step=step,
                    epoch=float(ev.get("epoch", 0.0)),
                    train_loss=ev.get("loss"),
                    eval_loss=ev.get("eval_loss"),
                    lr=ev.get("lr"),
                    grad_norm=ev.get("grad_norm"),
                    vram_gb=ev.get("vram_gb"),
                )
            elif kind == "merge_progress":
                pct = int(ev.get("pct", 0))
                note = str(ev.get("note", "Merging..."))
                self.progress_bar.setValue(pct)
                self.progress_bar.setFormat(f"{note} ({pct}%)")

        def _on_phase_finished(self, phase: str, exit_code: int) -> None:
            self.process = None
            self._on_adapter_dir_changed()
            if exit_code != 0:
                self.pipeline_queue.clear()
                self._set_running_ui(False)
                self.stage_card.setText(f"Stage: Stopped/Failed ({phase})")
                self.progress_bar.setFormat(f"Phase '{phase}' exited ({exit_code})")
                self._append_log(f"Phase '{phase}' exited with code {exit_code}.", "error")
                return
            self._append_log(f"Phase '{phase}' finished cleanly (VRAM released by OS).", "ok")
            QTimer.singleShot(300, self._launch_next_phase)

        def _stop_pipeline(self) -> None:
            self.pipeline_queue.clear()
            if self.process and self.process.state() != QProcess.NotRunning:
                self._append_log(
                    "Stopping active worker — your last saved rolling checkpoint in the QLoRA folder remains intact for Auto-Resume!",
                    "warn",
                )
                self.process.kill()
            self._set_running_ui(False)
            self._on_adapter_dir_changed()
            self.stage_card.setText("Stage: Stopped (Auto-Resume Ready)")
            self.progress_bar.setFormat("Stopped — Click Start to Resume from Last Checkpoint")

        def _save_settings(self) -> None:
            data = {
                "dataset_dir": self.dataset_dir_edit.text().strip(),
                "base_model": self.base_model_edit.text().strip(),
                "adapter_dir": self.adapter_dir_edit.text().strip(),
                "merged_dir": self.merged_dir_edit.text().strip(),
                "max_seq": self.seq_spin.value(),
                "epochs": self.epochs_spin.value(),
                "lr": self.lr_spin.value(),
                "lr_scheduler": self.sched_combo.currentText(),
                "save_steps": self.save_steps_spin.value(),
                "warmup_ratio": self.warmup_spin.value(),
                "weight_decay": self.wd_spin.value(),
                "lora_r": self.lora_r_spin.value(),
                "lora_alpha": self.lora_alpha_spin.value(),
                "lora_dropout": self.lora_dropout_spin.value(),
                "batch_size": self.batch_spin.value(),
                "grad_accum": self.grad_accum_spin.value(),
                "merge_dtype": self.merge_dtype_combo.currentText(),
                "auto_resume": self.auto_resume_cb.isChecked(),
                "force_chatml": self.force_chatml_cb.isChecked(),
            }
            try:
                SETTINGS_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")
            except OSError:
                pass

        def _load_settings(self) -> None:
            if not SETTINGS_PATH.is_file():
                return
            try:
                data = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
                self.dataset_dir_edit.setText(str(data.get("dataset_dir", "")))
                self.base_model_edit.setText(str(data.get("base_model", "")))
                self.adapter_dir_edit.setText(str(data.get("adapter_dir", "")))
                self.merged_dir_edit.setText(str(data.get("merged_dir", "")))
                self.seq_spin.setValue(int(data.get("max_seq", 4096)))
                self.epochs_spin.setValue(int(data.get("epochs", 3)))
                self.lr_spin.setValue(float(data.get("lr", 0.00015)))
                self.sched_combo.setCurrentText(str(data.get("lr_scheduler", "cosine")))
                self.save_steps_spin.setValue(int(data.get("save_steps", 20)))
                self.warmup_spin.setValue(float(data.get("warmup_ratio", 0.10)))
                self.wd_spin.setValue(float(data.get("weight_decay", 0.01)))
                self.lora_r_spin.setValue(int(data.get("lora_r", 32)))
                self.lora_alpha_spin.setValue(int(data.get("lora_alpha", 64)))
                self.lora_dropout_spin.setValue(float(data.get("lora_dropout", 0.05)))
                self.batch_spin.setValue(int(data.get("batch_size", 1)))
                self.grad_accum_spin.setValue(int(data.get("grad_accum", 8)))
                self.merge_dtype_combo.setCurrentText(str(data.get("merge_dtype", "bfloat16")))
                self.auto_resume_cb.setChecked(bool(data.get("auto_resume", True)))
                self.force_chatml_cb.setChecked(bool(data.get("force_chatml", True)))
            except Exception:
                pass

    app = QApplication(sys.argv)
    app.setStyleSheet(DARK_STYLESHEET)
    win = QLoRAStudioWindow()
    win.show()
    return app.exec_()


def main() -> int:
    parser = argparse.ArgumentParser(description="Universal QLoRA Studio (PyQt5)")
    parser.add_argument("--worker", choices=["train", "merge"], default=None)
    parser.add_argument("--job-json", type=str, default=None)
    args = parser.parse_args()

    if args.worker:
        if not args.job_json:
            print("--job-json is required in --worker mode.", file=sys.stderr)
            return 2
        return run_worker_cli(args.worker, args.job_json)

    return launch_gui()


if __name__ == "__main__":
    raise SystemExit(main())
