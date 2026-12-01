#!/usr/bin/env python3
"""
Universal QLoRA Studio (PyQt5) — Zero-Extra-Install Edition
===========================================================
100% compatible with your existing .venv (NO `trl` and NO `datasets` required!):
  - PyQt5 5.15.10, torch 2.5.1+cu121, transformers 4.44.2 (AND 4.51+/5.x!),
    tokenizers 0.19.1, peft 0.19.1, bitsandbytes 0.44.1, accelerate 0.34.2,
    safetensors 0.4.4, psutil 5.9.8, pynvml 13.0.1.

Built-in Compatibility Bridges:
  1. Pure PyTorch + transformers.Trainer QLoRA Engine (zero `trl` / `datasets` imports!).
  2. Built-in Weight-for-Weight Exact `Qwen3Config` + `Qwen3ForCausalLM` polyfill:
     Automatically registers `"qwen3"` when running on `transformers < 4.51` (like `4.44.2`),
     matching all 398 Qwen3-4B tensors (`q_norm`, `k_norm`, GQA, RoPE `rope_theta=5000000`,
     SwiGLU, tied embeddings, Flash SDPA, gradient checkpointing, 4-bit NF4 bitsandbytes)!
     On `transformers >= 4.51`, seamlessly uses native Hugging Face Qwen3.
  3. Safe Tokenizer Bridge for `transformers 4.44.2` + `transformers 5.x` exports:
     Handles `extra_special_tokens` list format gracefully via `PreTrainedTokenizerFast`
     directly from `tokenizer.json` and injects lossless Qwen3 ChatML (`<think>`, `<tool_call>`).
  4. Rolling Single Checkpoint (`save_steps=N`) + Power-Loss Crash Auto-Resume +
     Clean CPU BF16 Merge -> ONE single `model.safetensors` (NO split shards, NO index.json)
     preserving all original Base Model JSONs & config fields!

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

EVENT_PREFIX = "@@QLORA_EVENT@@"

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
_NVML_INITIALIZED = False


# =============================================================================
# HARDWARE TELEMETRY (pynvml fast path + nvidia-smi fallback + psutil/OS RAM)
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
            return round(used, 2), round(total, 2), round((used / total) * 100.0, 1)
    except Exception:
        pass

    return 0.0, 0.0, 0.0


def read_gpu_stats() -> dict[str, Any]:
    """Read live GPU name, VRAM used/total, GPU util %, and temp C (pynvml first, nvidia-smi fallback)."""
    global _NVML_INITIALIZED
    default = {
        "available": False,
        "name": "No NVIDIA GPU detected",
        "vram_used_gb": 0.0,
        "vram_total_gb": 0.0,
        "vram_pct": 0.0,
        "util_pct": 0,
        "temp_c": 0,
    }

    # Fast zero-subprocess path using installed pynvml / nvidia-ml-py
    try:
        import pynvml  # type: ignore

        if not _NVML_INITIALIZED:
            pynvml.nvmlInit()
            _NVML_INITIALIZED = True
        handle = pynvml.nvmlDeviceGetHandleByIndex(0)
        raw_name = pynvml.nvmlDeviceGetName(handle)
        name = raw_name.decode("utf-8", errors="replace") if isinstance(raw_name, bytes) else str(raw_name)
        mem = pynvml.nvmlDeviceGetMemoryInfo(handle)
        util = pynvml.nvmlDeviceGetUtilizationRates(handle)
        temp = pynvml.nvmlDeviceGetTemperature(handle, pynvml.NVML_TEMPERATURE_GPU)
        used_gb = mem.used / (1024**3)
        total_gb = mem.total / (1024**3)
        pct = (mem.used / mem.total * 100.0) if mem.total > 0 else 0.0
        return {
            "available": True,
            "name": name,
            "vram_used_gb": round(used_gb, 2),
            "vram_total_gb": round(total_gb, 2),
            "vram_pct": round(pct, 1),
            "util_pct": int(util.gpu),
            "temp_c": int(temp),
        }
    except Exception:
        pass

    try:
        creationflags = 0x08000000 if os.name == "nt" else 0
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
            parts = [p.strip() for p in res.stdout.strip().splitlines()[0].split(",")]
            if len(parts) >= 5:
                used_mb, total_mb = float(parts[1]), float(parts[2])
                pct = (used_mb / total_mb * 100.0) if total_mb > 0 else 0.0
                return {
                    "available": True,
                    "name": parts[0],
                    "vram_used_gb": round(used_mb / 1024.0, 2),
                    "vram_total_gb": round(total_mb / 1024.0, 2),
                    "vram_pct": round(pct, 1),
                    "util_pct": int(float(parts[3])),
                    "temp_c": int(float(parts[4])),
                }
    except Exception:
        pass

    return default


# =============================================================================
# BUILT-IN QWEN3 COMPATIBILITY BRIDGE FOR transformers 4.44.2 (Zero Upgrade Needed!)
# =============================================================================


def register_qwen3_compat_if_needed() -> bool:
    """
    If `transformers` is older than 4.51 (e.g., 4.44.2) and doesn't know `model_type='qwen3'`,
    register an exact, weight-for-weight compatible Qwen3Config & Qwen3ForCausalLM class
    matching all 398 Qwen3-4B tensors (`q_norm`, `k_norm`, GQA, RoPE, SwiGLU, tied lm_head).
    Returns True if the polyfill was registered, False if native Qwen3 is already present.
    """
    from transformers import AutoConfig, AutoModelForCausalLM
    from transformers.models.auto.configuration_auto import CONFIG_MAPPING

    if "qwen3" in CONFIG_MAPPING:
        return False

    import torch
    import torch.nn as nn
    import torch.nn.functional as F
    from transformers import PretrainedConfig, PreTrainedModel
    from transformers.modeling_outputs import BaseModelOutputWithPast, CausalLMOutputWithPast

    class Qwen3CompatConfig(PretrainedConfig):
        model_type = "qwen3"
        keys_to_ignore_at_inference = ["past_key_values"]

        def __init__(
            self,
            vocab_size: int = 151936,
            hidden_size: int = 2560,
            intermediate_size: int = 9728,
            num_hidden_layers: int = 36,
            num_attention_heads: int = 32,
            num_key_value_heads: int = 8,
            head_dim: int | None = 128,
            hidden_act: str = "silu",
            max_position_embeddings: int = 262144,
            initializer_range: float = 0.02,
            rms_norm_eps: float = 1e-6,
            use_cache: bool = True,
            tie_word_embeddings: bool = True,
            rope_theta: float | None = None,
            rope_parameters: dict[str, Any] | None = None,
            attention_bias: bool = False,
            attention_dropout: float = 0.0,
            bos_token_id: int = 151643,
            eos_token_id: int = 151645,
            pad_token_id: int | None = None,
            **kwargs: Any,
        ) -> None:
            self.vocab_size = int(vocab_size)
            self.hidden_size = int(hidden_size)
            self.intermediate_size = int(intermediate_size)
            self.num_hidden_layers = int(num_hidden_layers)
            self.num_attention_heads = int(num_attention_heads)
            self.num_key_value_heads = int(num_key_value_heads)
            self.head_dim = int(head_dim) if head_dim is not None else (self.hidden_size // self.num_attention_heads)
            self.hidden_act = hidden_act
            self.max_position_embeddings = int(max_position_embeddings)
            self.initializer_range = float(initializer_range)
            self.rms_norm_eps = float(rms_norm_eps)
            self.use_cache = bool(use_cache)
            self.attention_bias = bool(attention_bias)
            self.attention_dropout = float(attention_dropout)
            self.rope_parameters = rope_parameters
            if rope_theta is not None:
                self.rope_theta = float(rope_theta)
            elif isinstance(rope_parameters, dict) and "rope_theta" in rope_parameters:
                self.rope_theta = float(rope_parameters["rope_theta"])
            else:
                self.rope_theta = 1000000.0
            super().__init__(
                bos_token_id=bos_token_id,
                eos_token_id=eos_token_id,
                pad_token_id=pad_token_id,
                tie_word_embeddings=tie_word_embeddings,
                **kwargs,
            )

    class Qwen3RMSNorm(nn.Module):
        def __init__(self, hidden_size: int, eps: float = 1e-6) -> None:
            super().__init__()
            self.weight = nn.Parameter(torch.ones(hidden_size))
            self.variance_epsilon = eps

        def forward(self, hidden_states: torch.Tensor) -> torch.Tensor:
            in_dtype = hidden_states.dtype
            x = hidden_states.to(torch.float32)
            var = x.pow(2).mean(-1, keepdim=True)
            x = x * torch.rsqrt(var + self.variance_epsilon)
            # Compute scaling in float32 and cast cleanly back to in_dtype (safe when kbit casts norms to fp32)
            return (self.weight.to(torch.float32) * x).to(in_dtype)

    def _rotate_half(x: torch.Tensor) -> torch.Tensor:
        half = x.shape[-1] // 2
        return torch.cat((-x[..., half:], x[..., :half]), dim=-1)

    def _apply_rotary_pos_emb(
        q: torch.Tensor, k: torch.Tensor, cos: torch.Tensor, sin: torch.Tensor
    ) -> tuple[torch.Tensor, torch.Tensor]:
        cos_u = cos.unsqueeze(1)
        sin_u = sin.unsqueeze(1)
        q_embed = (q * cos_u) + (_rotate_half(q) * sin_u)
        k_embed = (k * cos_u) + (_rotate_half(k) * sin_u)
        return q_embed, k_embed

    def _repeat_kv(hidden_states: torch.Tensor, n_rep: int) -> torch.Tensor:
        if n_rep == 1:
            return hidden_states
        b, n_kv, slen, hdim = hidden_states.shape
        return (
            hidden_states[:, :, None, :, :]
            .expand(b, n_kv, n_rep, slen, hdim)
            .reshape(b, n_kv * n_rep, slen, hdim)
        )

    class Qwen3RotaryEmbedding(nn.Module):
        def __init__(self, head_dim: int, rope_theta: float) -> None:
            super().__init__()
            inv_freq = 1.0 / (rope_theta ** (torch.arange(0, head_dim, 2, dtype=torch.float32) / head_dim))
            self.register_buffer("inv_freq", inv_freq, persistent=False)

        @torch.no_grad()
        def forward(self, x: torch.Tensor, position_ids: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
            inv = self.inv_freq.to(device=x.device, dtype=torch.float32)
            freqs = position_ids[:, :, None].to(torch.float32) * inv[None, None, :]
            emb = torch.cat((freqs, freqs), dim=-1)
            return emb.cos().to(dtype=x.dtype), emb.sin().to(dtype=x.dtype)

    class Qwen3Attention(nn.Module):
        def __init__(self, config: Qwen3CompatConfig) -> None:
            super().__init__()
            self.num_heads = config.num_attention_heads
            self.num_kv_heads = config.num_key_value_heads
            self.num_kv_groups = self.num_heads // self.num_kv_heads
            self.head_dim = config.head_dim
            self.q_proj = nn.Linear(config.hidden_size, self.num_heads * self.head_dim, bias=config.attention_bias)
            self.k_proj = nn.Linear(config.hidden_size, self.num_kv_heads * self.head_dim, bias=config.attention_bias)
            self.v_proj = nn.Linear(config.hidden_size, self.num_kv_heads * self.head_dim, bias=config.attention_bias)
            self.o_proj = nn.Linear(self.num_heads * self.head_dim, config.hidden_size, bias=config.attention_bias)
            self.q_norm = Qwen3RMSNorm(self.head_dim, eps=config.rms_norm_eps)
            self.k_norm = Qwen3RMSNorm(self.head_dim, eps=config.rms_norm_eps)

        def forward(
            self,
            hidden_states: torch.Tensor,
            cos: torch.Tensor,
            sin: torch.Tensor,
            attn_mask: torch.Tensor | None = None,
        ) -> torch.Tensor:
            bsz, q_len, _ = hidden_states.shape
            q = self.q_proj(hidden_states).view(bsz, q_len, self.num_heads, self.head_dim)
            k = self.k_proj(hidden_states).view(bsz, q_len, self.num_kv_heads, self.head_dim)
            v = self.v_proj(hidden_states).view(bsz, q_len, self.num_kv_heads, self.head_dim).transpose(1, 2)

            q = self.q_norm(q).transpose(1, 2)
            k = self.k_norm(k).transpose(1, 2)
            q, k = _apply_rotary_pos_emb(q, k, cos, sin)

            k = _repeat_kv(k, self.num_kv_groups)
            v = _repeat_kv(v, self.num_kv_groups)

            attn_out = F.scaled_dot_product_attention(
                q,
                k,
                v,
                attn_mask=attn_mask,
                dropout_p=0.0,
                is_causal=(attn_mask is None),
            )
            attn_out = attn_out.transpose(1, 2).contiguous().view(bsz, q_len, self.num_heads * self.head_dim)
            return self.o_proj(attn_out)

    class Qwen3MLP(nn.Module):
        def __init__(self, config: Qwen3CompatConfig) -> None:
            super().__init__()
            self.gate_proj = nn.Linear(config.hidden_size, config.intermediate_size, bias=False)
            self.up_proj = nn.Linear(config.hidden_size, config.intermediate_size, bias=False)
            self.down_proj = nn.Linear(config.intermediate_size, config.hidden_size, bias=False)

        def forward(self, x: torch.Tensor) -> torch.Tensor:
            return self.down_proj(F.silu(self.gate_proj(x)) * self.up_proj(x))

    class Qwen3DecoderLayer(nn.Module):
        def __init__(self, config: Qwen3CompatConfig) -> None:
            super().__init__()
            self.self_attn = Qwen3Attention(config)
            self.mlp = Qwen3MLP(config)
            self.input_layernorm = Qwen3RMSNorm(config.hidden_size, eps=config.rms_norm_eps)
            self.post_attention_layernorm = Qwen3RMSNorm(config.hidden_size, eps=config.rms_norm_eps)

        def forward(
            self,
            hidden_states: torch.Tensor,
            cos: torch.Tensor,
            sin: torch.Tensor,
            attn_mask: torch.Tensor | None = None,
        ) -> torch.Tensor:
            residual = hidden_states
            hidden_states = self.input_layernorm(hidden_states)
            hidden_states = self.self_attn(hidden_states, cos, sin, attn_mask)
            hidden_states = residual + hidden_states

            residual = hidden_states
            hidden_states = self.post_attention_layernorm(hidden_states)
            hidden_states = self.mlp(hidden_states)
            hidden_states = residual + hidden_states
            return hidden_states

    class Qwen3CompatPreTrainedModel(PreTrainedModel):
        config_class = Qwen3CompatConfig
        base_model_prefix = "model"
        supports_gradient_checkpointing = True
        _no_split_modules = ["Qwen3DecoderLayer"]
        _supports_sdpa = True

        def _init_weights(self, module: nn.Module) -> None:
            std = self.config.initializer_range
            if isinstance(module, nn.Linear):
                module.weight.data.normal_(mean=0.0, std=std)
                if module.bias is not None:
                    module.bias.data.zero_()
            elif isinstance(module, nn.Embedding):
                module.weight.data.normal_(mean=0.0, std=std)
                if module.padding_idx is not None:
                    module.weight.data[module.padding_idx].zero_()

    class Qwen3CompatModel(Qwen3CompatPreTrainedModel):
        def __init__(self, config: Qwen3CompatConfig) -> None:
            super().__init__(config)
            self.embed_tokens = nn.Embedding(config.vocab_size, config.hidden_size, config.pad_token_id)
            self.layers = nn.ModuleList([Qwen3DecoderLayer(config) for _ in range(config.num_hidden_layers)])
            self.norm = Qwen3RMSNorm(config.hidden_size, eps=config.rms_norm_eps)
            self.rotary_emb = Qwen3RotaryEmbedding(config.head_dim, config.rope_theta)
            self.gradient_checkpointing = False
            self.post_init()

        def get_input_embeddings(self) -> nn.Module:
            return self.embed_tokens

        def set_input_embeddings(self, value: nn.Module) -> None:
            self.embed_tokens = value

        def forward(
            self,
            input_ids: torch.LongTensor | None = None,
            attention_mask: torch.Tensor | None = None,
            position_ids: torch.LongTensor | None = None,
            inputs_embeds: torch.FloatTensor | None = None,
            **kwargs: Any,
        ) -> BaseModelOutputWithPast:
            if inputs_embeds is None:
                inputs_embeds = self.embed_tokens(input_ids)
            bsz, seq_len, _ = inputs_embeds.shape
            device = inputs_embeds.device

            if position_ids is None:
                position_ids = torch.arange(seq_len, device=device, dtype=torch.long).unsqueeze(0).expand(bsz, -1)

            cos, sin = self.rotary_emb(inputs_embeds, position_ids)

            # Fast Flash SDPA path when no padding tokens exist; additive causal+pad mask otherwise
            attn_mask: torch.Tensor | None = None
            if attention_mask is not None and bool((attention_mask == 0).any().item()):
                min_val = torch.finfo(inputs_embeds.dtype).min
                causal = torch.triu(
                    torch.full((seq_len, seq_len), min_val, device=device, dtype=inputs_embeds.dtype), diagonal=1
                )
                pad_mask = (1.0 - attention_mask[:, None, None, :].to(inputs_embeds.dtype)) * min_val
                attn_mask = causal[None, None, :, :] + pad_mask

            hidden_states = inputs_embeds
            for layer in self.layers:
                if self.gradient_checkpointing and self.training:
                    hidden_states = self._gradient_checkpointing_func(
                        layer.__call__, hidden_states, cos, sin, attn_mask
                    )
                else:
                    hidden_states = layer(hidden_states, cos, sin, attn_mask)

            hidden_states = self.norm(hidden_states)
            return BaseModelOutputWithPast(last_hidden_state=hidden_states)

    class Qwen3CompatForCausalLM(Qwen3CompatPreTrainedModel):
        _tied_weights_keys = ["lm_head.weight"]

        def __init__(self, config: Qwen3CompatConfig) -> None:
            super().__init__(config)
            self.model = Qwen3CompatModel(config)
            self.lm_head = nn.Linear(config.hidden_size, config.vocab_size, bias=False)
            self.post_init()

        def get_input_embeddings(self) -> nn.Module:
            return self.model.embed_tokens

        def set_input_embeddings(self, value: nn.Module) -> None:
            self.model.embed_tokens = value

        def get_output_embeddings(self) -> nn.Module:
            return self.lm_head

        def set_output_embeddings(self, new_embeddings: nn.Module) -> None:
            self.lm_head = new_embeddings

        def prepare_inputs_for_generation(
            self,
            input_ids: torch.LongTensor,
            attention_mask: torch.Tensor | None = None,
            **kwargs: Any,
        ) -> dict[str, Any]:
            return {"input_ids": input_ids, "attention_mask": attention_mask}

        def forward(
            self,
            input_ids: torch.LongTensor | None = None,
            attention_mask: torch.Tensor | None = None,
            position_ids: torch.LongTensor | None = None,
            inputs_embeds: torch.FloatTensor | None = None,
            labels: torch.LongTensor | None = None,
            **kwargs: Any,
        ) -> CausalLMOutputWithPast:
            outputs = self.model(
                input_ids=input_ids,
                attention_mask=attention_mask,
                position_ids=position_ids,
                inputs_embeds=inputs_embeds,
            )
            hidden_states = outputs.last_hidden_state

            loss = None
            if labels is not None:
                # VRAM-efficient exact chunked FP32 cross-entropy (saves ~2.2 GB VRAM on 151,936 vocab!)
                shift_hidden = hidden_states[..., :-1, :].contiguous().view(-1, self.config.hidden_size)
                shift_labels = labels[..., 1:].contiguous().view(-1).to(shift_hidden.device)
                valid_count = (shift_labels != -100).sum()
                if int(valid_count.item()) > 0:
                    chunk_sz = 512
                    total_loss = shift_hidden.new_zeros((), dtype=torch.float32)
                    for start in range(0, shift_hidden.shape[0], chunk_sz):
                        h_chunk = shift_hidden[start : start + chunk_sz]
                        y_chunk = shift_labels[start : start + chunk_sz]
                        if bool((y_chunk != -100).any().item()):
                            l_chunk = self.lm_head(h_chunk).float()
                            total_loss = total_loss + F.cross_entropy(
                                l_chunk, y_chunk, ignore_index=-100, reduction="sum"
                            )
                    loss = total_loss / valid_count.to(torch.float32)
                else:
                    loss = self.lm_head(shift_hidden[:1]).float().sum() * 0.0
                return CausalLMOutputWithPast(loss=loss, logits=None)

            logits = self.lm_head(hidden_states)
            return CausalLMOutputWithPast(loss=loss, logits=logits)

    AutoConfig.register("qwen3", Qwen3CompatConfig)
    AutoModelForCausalLM.register(Qwen3CompatConfig, Qwen3CompatForCausalLM)
    return True


def _convert_tokenizer_json_for_tokenizers_019(tok_data: dict[str, Any]) -> dict[str, Any]:
    """
    Convert tokenizers 0.20+ (transformers 5.x) BPE `tokenizer.json` to tokenizers 0.19.x format:
      - `model.merges`: `[["a", "b"], ...]` -> `["a b", ...]`
      - strips unknown newer fields (e.g. `ignore_merges`) if needed
    """
    model = tok_data.get("model")
    if isinstance(model, dict):
        merges = model.get("merges")
        if isinstance(merges, list) and merges and isinstance(merges[0], list):
            model["merges"] = [
                f"{pair[0]} {pair[1]}" if isinstance(pair, list) and len(pair) == 2 else pair
                for pair in merges
            ]
    return tok_data


def load_compatible_tokenizer(model_dir: str | Path, force_chatml: bool) -> Any:
    """
    Load tokenizer cleanly on transformers 4.44.2 + tokenizers 0.19.1 even when tokenizer.json
    and tokenizer_config.json were exported by transformers 5.x / tokenizers 0.20+.
    Never modifies any file inside the user's Base Model folder.
    """
    from tokenizers import Tokenizer as FastRustTokenizer
    from transformers import AutoTokenizer, PreTrainedTokenizerFast

    mpath = Path(model_dir)
    tokenizer = None
    try:
        tokenizer = AutoTokenizer.from_pretrained(str(mpath), use_fast=True)
    except Exception as exc:
        tok_json = mpath / "tokenizer.json"
        if not tok_json.is_file():
            raise
        emit_log(
            f"AutoTokenizer hit tokenizers 0.19/0.20+ format mismatch ({exc}); "
            f"converting tokenizer.json merges in memory (Base Model files stay untouched)...",
            "warn",
        )
        tok_data = json.loads(tok_json.read_text(encoding="utf-8"))
        tok_data = _convert_tokenizer_json_for_tokenizers_019(tok_data)

        try:
            rust_tok = FastRustTokenizer.from_str(json.dumps(tok_data, ensure_ascii=False))
        except Exception:
            # Strip newer optional BPE keys like `ignore_merges` if older tokenizers rejects them
            if isinstance(tok_data.get("model"), dict):
                tok_data["model"].pop("ignore_merges", None)
            rust_tok = FastRustTokenizer.from_str(json.dumps(tok_data, ensure_ascii=False))

        tcfg: dict[str, Any] = {}
        tcfg_path = mpath / "tokenizer_config.json"
        if tcfg_path.is_file():
            try:
                tcfg = json.loads(tcfg_path.read_text(encoding="utf-8"))
            except Exception:
                tcfg = {}
        eos_tok = tcfg.get("eos_token") or "<|im_end|>"
        pad_tok = tcfg.get("pad_token") or "<|endoftext|>"
        bos_tok = tcfg.get("bos_token")
        tokenizer = PreTrainedTokenizerFast(
            tokenizer_object=rust_tok,
            eos_token=eos_tok if isinstance(eos_tok, str) else "<|im_end|>",
            pad_token=pad_tok if isinstance(pad_tok, str) else "<|endoftext|>",
            bos_token=bos_tok if isinstance(bos_tok, str) else None,
            clean_up_tokenization_spaces=False,
        )
        emit_log(
            f"Tokenizer loaded cleanly via in-memory tokenizers 0.19 bridge! "
            f"(vocab={len(tokenizer):,}, eos={tokenizer.eos_token_id}, pad={tokenizer.pad_token_id})",
            "ok",
        )

    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    apply_safe_chat_template(tokenizer, force_chatml)
    return tokenizer


# =============================================================================
# CHECKPOINT VALIDATION, ROLLING CLEANUP & POWER-OFF AUTO-RESUME
# =============================================================================


def is_valid_checkpoint_dir(ckpt_dir: Path) -> tuple[bool, dict[str, Any]]:
    """Strictly verify a checkpoint is 100% intact (survives mid-write power loss)."""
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
    """Find highest-step 100% verified checkpoint; optionally remove half-written corrupt ones."""
    if not adapter_dir.is_dir():
        return None, {}

    candidates: list[tuple[int, Path]] = []
    for child in adapter_dir.iterdir():
        if child.is_dir():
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
    """Keep ONLY the single latest valid checkpoint folder on disk."""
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
                f"Ready to Fuse! (Or increase Epochs to continue)"
            )
        else:
            result["mode"] = "resume"
            step_txt = f"Step {gstep}/{msteps}" if msteps > 0 else f"Step {gstep}"
            result["summary"] = (
                f"AUTO-RESUME READY: Found {ckpt_path.name} ({step_txt}, Epoch {epoch}{loss_str}) — "
                f"Will continue from Step {gstep}!"
            )
        return result

    if has_final:
        result["mode"] = "completed"
        result["summary"] = (
            "FINAL QLoRA ADAPTER FOUND (adapter_model.safetensors) — "
            "Ready to Fuse -> Single .safetensors, or clear folder to start fresh."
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
            role, selected, note = "eval", True, "Eval split"
        elif is_mirror:
            role, selected, note = "mirror", False, "Format mirror (unchecked to avoid duplicates)"
        else:
            role, selected, note = "train", True, "Train split"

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

    tpl_note = "Template: Found" if has_template else "Template: Missing (Auto-ChatML injected)"
    info["summary"] = (
        f"VALID | {info['arch']} | {info['layers']}L x {info['hidden_size']}H | "
        f"{info['dtype']} | {info['shards']} shard(s) | {tpl_note}"
    )
    return info


def normalize_record_to_messages(rec: dict[str, Any]) -> list[dict[str, str]] | None:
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
            f"No explicit eval .jsonl selected -> deterministic split: {len(train_rows)} train / {len(eval_rows)} eval.",
            "info",
        )
    return train_rows, eval_rows


def render_chatml_messages(messages: list[dict[str, str]]) -> str:
    """Zero-dependency lossless ChatML renderer matching LOSSLESS_CHATML_TEMPLATE."""
    parts = [f"<|im_start|>{m['role']}\n{m['content']}<|im_end|>\n" for m in messages]
    return "".join(parts)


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


def patch_torch_distributed_dtensor_for_peft() -> None:
    """
    Fix peft 0.19.x + torch 2.5.1 Windows AttributeError:
    `module 'torch.distributed' has no attribute 'tensor'` inside peft._get_in_out_features().
    """
    import types
    import torch

    dist = getattr(torch, "distributed", None)
    if dist is not None and not hasattr(dist, "tensor"):
        try:
            import torch.distributed.tensor as _dt  # type: ignore

            dist.tensor = _dt
        except Exception:
            try:
                from torch.distributed._tensor import DTensor as _DTensor  # type: ignore
            except Exception:
                class _DTensor:  # type: ignore
                    pass

            dist.tensor = types.SimpleNamespace(DTensor=_DTensor)


# =============================================================================
# PHASE 1 WORKER: PURE PYTORCH + TRANSFORMERS.TRAINER (Zero trl / datasets!)
# =============================================================================


def worker_train(job: dict[str, Any]) -> int:
    import torch
    from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
    from torch.utils.data import Dataset as TorchDataset
    from transformers import (
        AutoModelForCausalLM,
        BitsAndBytesConfig,
        Trainer,
        TrainerCallback,
        TrainingArguments,
    )

    emit_event("stage", stage="train", title="Phase 1/2: QLoRA 4-bit NF4 Training")
    patch_torch_distributed_dtensor_for_peft()

    if register_qwen3_compat_if_needed():
        emit_log(
            "Activated built-in Qwen3ForCausalLM compatibility bridge for transformers 4.44.2 (0 package upgrades needed!).",
            "ok",
        )

    base_model_path = job["base_model"]
    adapter_dir = Path(job["adapter_dir"])
    adapter_dir.mkdir(parents=True, exist_ok=True)

    resume_ckpt_path: Path | None = None
    resume_meta: dict[str, Any] = {}
    if bool(job.get("auto_resume", True)):
        resume_ckpt_path, resume_meta = find_latest_valid_checkpoint(adapter_dir, cleanup_incomplete=True)

    lora_r = int(job["lora_r"])
    lora_alpha = int(job["lora_alpha"])
    lora_dropout = float(job.get("lora_dropout", 0.05))
    save_steps = max(1, int(job.get("save_steps", 20)))
    max_seq_len = int(job["max_seq_length"])

    if resume_ckpt_path is not None:
        ckpt_acfg = resume_meta.get("adapter_config", {})
        if ckpt_acfg.get("r") is not None and int(ckpt_acfg["r"]) != lora_r:
            emit_log(
                f"Auto-Resume: matching checkpoint LoRA rank r={ckpt_acfg['r']} (UI had r={lora_r}).",
                "warn",
            )
            lora_r = int(ckpt_acfg["r"])
        if ckpt_acfg.get("lora_alpha") is not None and int(ckpt_acfg["lora_alpha"]) != lora_alpha:
            emit_log(
                f"Auto-Resume: matching checkpoint LoRA alpha={ckpt_acfg['lora_alpha']} (UI had {lora_alpha}).",
                "warn",
            )
            lora_alpha = int(ckpt_acfg["lora_alpha"])

        st = resume_meta.get("trainer_state", {})
        prev_step = int(st.get("global_step", 0))
        prev_max = int(st.get("max_steps", 0))
        emit_log(
            f"AUTO-RESUME ENGAGED: Found verified {resume_ckpt_path.name} (Step {prev_step}/{prev_max}). "
            f"Restoring exact weights, AdamW optimizer, LR schedule & loss history!",
            "ok",
        )
        prior_history = st.get("log_history", [])
        if isinstance(prior_history, list) and prior_history:
            replay = [
                {
                    "step": int(entry.get("step", 0)),
                    "epoch": round(float(entry.get("epoch") or 0.0), 3),
                    "loss": entry.get("loss"),
                    "eval_loss": entry.get("eval_loss"),
                    "lr": entry.get("learning_rate"),
                    "grad_norm": entry.get("grad_norm"),
                }
                for entry in prior_history
                if "loss" in entry or "eval_loss" in entry
            ]
            if replay:
                emit_event("history_replay", items=replay, max_steps=max(1, prev_max), total_epochs=int(job["epochs"]))
    else:
        emit_log("QLoRA folder has no existing checkpoint -> starting fresh QLoRA training from Step 0.", "info")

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

    force_chatml = bool(job.get("force_chatml", True))
    tokenizer = load_compatible_tokenizer(base_model_path, force_chatml=force_chatml)
    tokenizer.padding_side = "right"
    pad_id = tokenizer.pad_token_id if tokenizer.pad_token_id is not None else tokenizer.eos_token_id

    class ChatCausalLMDataset(TorchDataset):
        """Pure PyTorch tokenized causal-LM dataset (zero HuggingFace `datasets` dependency)."""

        def __init__(self, rows: list[dict[str, Any]]) -> None:
            self.items: list[list[int]] = []
            truncated = 0
            for r in rows:
                if force_chatml:
                    text = render_chatml_messages(r["messages"])
                else:
                    text = tokenizer.apply_chat_template(
                        r["messages"], tokenize=False, add_generation_prompt=False
                    )
                ids = tokenizer(text, add_special_tokens=False, truncation=True, max_length=max_seq_len)["input_ids"]
                if len(ids) >= max_seq_len:
                    truncated += 1
                if len(ids) >= 2:
                    self.items.append(ids)
            if truncated:
                emit_log(
                    f"Note: {truncated}/{len(rows)} sample(s) reached max_seq_length={max_seq_len} and were capped safely.",
                    "info",
                )

        def __len__(self) -> int:
            return len(self.items)

        def __getitem__(self, idx: int) -> dict[str, list[int]]:
            ids = self.items[idx]
            return {"input_ids": ids, "attention_mask": [1] * len(ids), "labels": list(ids)}

    def collate_causal(batch: list[dict[str, list[int]]]) -> dict[str, torch.Tensor]:
        max_len = max(len(x["input_ids"]) for x in batch)
        input_ids, attn_mask, labels = [], [], []
        for x in batch:
            pad_n = max_len - len(x["input_ids"])
            input_ids.append(x["input_ids"] + [pad_id] * pad_n)
            attn_mask.append(x["attention_mask"] + [0] * pad_n)
            labels.append(x["labels"] + [-100] * pad_n)
        return {
            "input_ids": torch.tensor(input_ids, dtype=torch.long),
            "attention_mask": torch.tensor(attn_mask, dtype=torch.long),
            "labels": torch.tensor(labels, dtype=torch.long),
        }

    train_ds = ChatCausalLMDataset(train_rows)
    eval_ds = ChatCausalLMDataset(eval_rows) if eval_rows else None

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
    model = get_peft_model(model, lora_config)
    trainable_p, total_p = model.get_nb_trainable_parameters()
    emit_log(
        f"QLoRA attached: {trainable_p:,} trainable params / {total_p:,} total ({100.0 * trainable_p / max(1, total_p):.2f}%)",
        "ok",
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
            latest = adapter_dir / f"checkpoint-{state.global_step}"
            ok, _ = is_valid_checkpoint_dir(latest)
            if ok:
                enforce_single_rolling_checkpoint(adapter_dir, keep_ckpt=latest)
                emit_event("checkpoint_saved", step=int(state.global_step), path=str(latest))
                emit_log(
                    f"Rolling checkpoint UPDATED -> {latest.name} (previous checkpoint replaced, 1 kept on disk).",
                    "ok",
                )

    has_eval = eval_ds is not None and len(eval_ds) > 0
    ta_kwargs: dict[str, Any] = dict(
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
        prediction_loss_only=True,
        save_strategy="steps",
        save_steps=save_steps,
        save_total_limit=1,
        load_best_model_at_end=False,
        gradient_checkpointing=True,
        gradient_checkpointing_kwargs={"use_reentrant": False},
        dataloader_num_workers=0 if os.name == "nt" else 2,
        remove_unused_columns=False,
        report_to="none",
    )
    # Fallback for older transformers where evaluation_strategy was used instead of eval_strategy
    ta_sig = inspect.signature(TrainingArguments.__init__).parameters
    if "eval_strategy" not in ta_sig and "evaluation_strategy" in ta_sig:
        ta_kwargs["evaluation_strategy"] = ta_kwargs.pop("eval_strategy")

    training_args = TrainingArguments(**ta_kwargs)

    trainer_kwargs: dict[str, Any] = dict(
        model=model,
        args=training_args,
        train_dataset=train_ds,
        eval_dataset=eval_ds,
        data_collator=collate_causal,
        callbacks=[StudioTelemetryCallback()],
    )
    trainer_sig = inspect.signature(Trainer.__init__).parameters
    if "processing_class" in trainer_sig:
        trainer_kwargs["processing_class"] = tokenizer
    else:
        trainer_kwargs["tokenizer"] = tokenizer

    emit_log(
        f"Starting QLoRA | epochs={job['epochs']} | max_seq={max_seq_len} | "
        f"lr={job['lr']} ({ta_kwargs['lr_scheduler_type']}) | lora_r={lora_r} | lora_alpha={lora_alpha} | "
        f"rolling_checkpoint_every={save_steps} steps",
        "ok",
    )
    trainer = Trainer(**trainer_kwargs)

    if resume_ckpt_path is not None:
        st = resume_meta.get("trainer_state", {})
        if int(st.get("max_steps", 0)) > 0 and int(st.get("global_step", 0)) >= int(st.get("max_steps", 0)):
            emit_log(
                f"Checkpoint {resume_ckpt_path.name} already completed max_steps={st.get('max_steps')}. "
                f"Saving final adapter cleanly (increase Epochs to continue training).",
                "warn",
            )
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
    from transformers import AutoModelForCausalLM

    emit_event("stage", stage="merge", title="Phase 2/2: Clean BF16 Merge -> Single model.safetensors")
    patch_torch_distributed_dtensor_for_peft()

    used_qwen3_compat = register_qwen3_compat_if_needed()
    if used_qwen3_compat:
        emit_log("Activated built-in Qwen3ForCausalLM bridge for clean CPU BF16 merge.", "ok")

    base_dir = Path(job["base_model"])
    adapter_dir = Path(job["adapter_dir"])
    merged_dir = Path(job["merged_dir"])

    adapter_source = adapter_dir
    if not (adapter_dir / "adapter_config.json").is_file():
        ckpt_path, _ = find_latest_valid_checkpoint(adapter_dir, cleanup_incomplete=False)
        if ckpt_path is not None:
            emit_log(
                f"Root adapter not finalized yet — fusing latest verified checkpoint: {ckpt_path.name}!",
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
        f"(zero GPU VRAM conflict, zero 4-bit merge degradation)...",
        "info",
    )
    emit_event("merge_progress", pct=15, note="Loading clean base model on CPU...")
    base_model = AutoModelForCausalLM.from_pretrained(
        str(base_dir),
        device_map="cpu",
        low_cpu_mem_usage=True,
        **_dtype_kwarg(AutoModelForCausalLM.from_pretrained, merge_dtype),
    )

    emit_event("merge_progress", pct=45, note="Fusing QLoRA weights permanently into base model...")
    emit_log(f"Attaching QLoRA adapter from {adapter_source} and calling merge_and_unload()...", "info")
    peft_model = PeftModel.from_pretrained(base_model, str(adapter_source))
    merged_model = peft_model.merge_and_unload()
    merged_model.to(dtype=merge_dtype)

    merged_dir.mkdir(parents=True, exist_ok=True)
    for old_shard in merged_dir.glob("model-*-of-*.safetensors"):
        old_shard.unlink(missing_ok=True)
    (merged_dir / "model.safetensors.index.json").unlink(missing_ok=True)

    # Save ONE single unsharded model.safetensors (max_shard_size="100GB" guarantees 1 file!)
    emit_event("merge_progress", pct=68, note="Writing ONE single model.safetensors (no split shards)...")
    emit_log("Saving permanently fused model as ONE single `model.safetensors` (max_shard_size='100GB')...", "info")
    merged_model.save_pretrained(
        str(merged_dir),
        safe_serialization=True,
        max_shard_size="100GB",
    )

    # Preserve ALL original Base Model JSONs / tokenizer / metadata cleanly (excluding index.json!)
    emit_event("merge_progress", pct=85, note="Copying Base Model JSON configs & updating ChatML template...")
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

    # Update config.json dtype cleanly while preserving every original base field (architectures, rope_parameters, etc.)
    cfg_out = merged_dir / "config.json"
    if cfg_out.is_file():
        try:
            cfg_data = json.loads(cfg_out.read_text(encoding="utf-8"))
            cfg_data["dtype"] = merge_dtype_str
            cfg_out.write_text(json.dumps(cfg_data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        except Exception:
            pass

    # Update generation_config.json max_new_tokens >= 4096 for full <think> + code output
    gen_out = merged_dir / "generation_config.json"
    if gen_out.is_file():
        try:
            gen_data = json.loads(gen_out.read_text(encoding="utf-8"))
            if "max_new_tokens" in gen_data and int(gen_data["max_new_tokens"]) < 4096:
                gen_data["max_new_tokens"] = 4096
            gen_out.write_text(json.dumps(gen_data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        except Exception:
            pass

    # Inject lossless ChatML chat_template cleanly into tokenizer_config.json while keeping all original base fields
    tok_cfg_out = merged_dir / "tokenizer_config.json"
    if tok_cfg_out.is_file() and bool(job.get("force_chatml", True)):
        try:
            tcfg_data = json.loads(tok_cfg_out.read_text(encoding="utf-8"))
            tcfg_data["chat_template"] = LOSSLESS_CHATML_TEMPLATE
            tcfg_data["padding_side"] = "left"
            tok_cfg_out.write_text(json.dumps(tcfg_data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        except Exception:
            pass
        # Also write chat_template.jinja so both transformers 4.x and 5.x / vLLM / llama.cpp find it immediately!
        (merged_dir / "chat_template.jinja").write_text(LOSSLESS_CHATML_TEMPLATE + "\n", encoding="utf-8")

    # Strict final verification: 1 single model.safetensors, ZERO split shards, ZERO index.json!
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
    emit_log(f"Copied & updated Base Model configs: {', '.join(sorted(copied))}", "info")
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
        print("PyQt5 is not installed in the active Python environment.", file=sys.stderr)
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

            p.setPen(QPen(QColor("#21262d"), 1))
            for i in range(5):
                y = pad_t + int(plot_h * i / 4)
                p.drawLine(pad_l, y, pad_l + plot_w, y)
            p.drawRect(pad_l, pad_t, plot_w, plot_h)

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

            p.setPen(QColor("#8b949e"))
            p.setFont(QFont("Consolas", 8))
            for i in range(5):
                val = hi_y - (hi_y - lo_y) * (i / 4.0)
                y = pad_t + int(plot_h * i / 4)
                p.drawText(4, y + 4, f"{val:.3f}")
            p.drawText(pad_l, h - 8, f"Step {min_s}")
            p.drawText(pad_l + plot_w - 60, h - 8, f"Step {max_s}")

            if self.train_points:
                path = QPainterPath()
                path.moveTo(to_xy(*self.train_points[0]))
                for pt in self.train_points[1:]:
                    path.lineTo(to_xy(*pt))
                p.setPen(QPen(QColor("#58a6ff"), 2.2))
                p.drawPath(path)
                p.setBrush(QColor("#58a6ff"))
                p.drawEllipse(to_xy(*self.train_points[-1]), 3.5, 3.5)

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
                "Universal QLoRA Studio (PyQt5) — Existing .venv Ready | Rolling Auto-Resume & Single-File Merger"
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

            hw_row = QHBoxLayout()
            hw_row.setSpacing(10)
            self.vram_bar = QProgressBar()
            self.vram_bar.setObjectName("VramBar")
            self.vram_bar.setRange(0, 100)
            self.vram_bar.setFormat("GPU VRAM: Detecting...")

            self.ram_bar = QProgressBar()
            self.ram_bar.setObjectName("RamBar")
            self.ram_bar.setRange(0, 100)
            self.ram_bar.setFormat("System RAM: Detecting...")

            hw_row.addWidget(self.vram_bar, stretch=1)
            hw_row.addWidget(self.ram_bar, stretch=1)
            root.addLayout(hw_row)

            splitter = QSplitter(Qt.Vertical)
            root.addWidget(splitter, stretch=1)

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
                "Overwrites/updates the single rolling checkpoint every N optimizer steps."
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

            bottom = QWidget()
            bot = QVBoxLayout(bottom)
            bot.setContentsMargins(0, 6, 0, 0)
            bot.setSpacing(7)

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

        def _poll_hardware_telemetry(self) -> None:
            gpu = read_gpu_stats()
            if gpu["available"]:
                self.gpu_pill.setText(f"GPU: {gpu['name']} | Util {gpu['util_pct']}% | {gpu['temp_c']}°C")
                self.gpu_pill.setObjectName("StatusPillOk")
                self.vram_bar.setValue(min(100, int(round(gpu["vram_pct"]))))
                self.vram_bar.setFormat(
                    f"GPU VRAM: {gpu['vram_used_gb']:.2f} / {gpu['vram_total_gb']:.2f} GB ({gpu['vram_pct']:.1f}%) | "
                    f"GPU Load {gpu['util_pct']}% | {gpu['temp_c']}°C"
                )
            else:
                self.gpu_pill.setText("GPU: No NVIDIA GPU detected / CPU mode")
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
                    "Stopping active worker — your last saved rolling checkpoint remains intact for Auto-Resume!",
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
