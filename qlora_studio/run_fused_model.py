#!/usr/bin/env python3
"""
Standalone Runner & PyQt5 Chat Studio for Your Fused Single-File Qwen3-4B Model
===============================================================================
100% compatible with your existing .venv (zero extra installs required!):
  - PyQt5 5.15.10, torch 2.5.1+cu121, transformers 4.44.2 (AND 4.51+/5.x),
    tokenizers 0.19.1, bitsandbytes 0.44.1, safetensors 0.4.4.

Features:
  - Loads your permanently fused single-file `model.safetensors` in full BF16 (~8.1 GB VRAM,
    zero quantization loss on RTX 3060 12GB) OR 4-bit NF4 (~3.2 GB VRAM).
  - Fast GQA KV-Cached inference with Flash SDPA (live streaming tokens/sec).
  - Built-in Qwen3ForCausalLM + tokenizers 0.19.1 compatibility bridges (never modifies files).
  - Two modes in one file:
      1) Dark-mode PyQt5 Chat Studio UI (default): separates <think> reasoning from final answer,
         preset system prompts (Master Coder / Agentic MCP+Skills), temperature/top-p/max-tokens,
         multi-turn chat history, Stop button & live tok/s meter.
      2) Terminal CLI Streaming Mode: `python run_fused_model.py --cli --model "D:\\...\\FinalOutput"`
"""

from __future__ import annotations

import argparse
import gc
import json
import sys
import threading
import time
from pathlib import Path
from typing import Any, Iterator

DEFAULT_MODEL_PATH = r"D:\.Projs\UIIMG\.Qwe3SQLoRATraining\FinalOutput"

SYSTEM_PRESETS: dict[str, str] = {
    "Master Coder (<think>)": (
        "You are a principal software engineer and systems architect. For every task, think "
        "step-by-step inside <think>...</think> (identifying edge cases, invariants, security, "
        "and API accuracy for the target version) before producing clean, production-grade code "
        "and concise, accurate explanations. Never fabricate APIs, libraries, or test results."
    ),
    "Autonomous Agent (MCP + Skills + Sub-Agents)": (
        "You are a principal autonomous coding agent. Think clearly inside <think>...</think> "
        "before every action. Discover MCP servers/tools and workspace skills before calling them, "
        "plan complex multi-file goals, spawn parallel sub-agents only when files are cleanly "
        "disjoint, emit valid JSON inside <tool_call>...</tool_call>, and pause for confirmation "
        "before destructive production or git commands."
    ),
    "Direct / Concise": (
        "You are a helpful, accurate coding assistant. Think briefly inside <think>...</think> "
        "and give a concise, verified answer."
    ),
}


# =============================================================================
# BUILT-IN KV-CACHED QWEN3 BRIDGE (transformers 4.44.2 -> 5.x compatible)
# =============================================================================


def register_qwen3_inference_compat_if_needed() -> bool:
    """Register exact KV-cached Qwen3ForCausalLM when running on transformers < 4.51."""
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
            rms_norm_eps: float = 1e-6,
            use_cache: bool = True,
            tie_word_embeddings: bool = True,
            rope_theta: float | None = None,
            rope_parameters: dict[str, Any] | None = None,
            attention_bias: bool = False,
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
            self.rms_norm_eps = float(rms_norm_eps)
            self.use_cache = bool(use_cache)
            self.attention_bias = bool(attention_bias)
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
            return (self.weight.to(torch.float32) * x).to(in_dtype)

    def _rotate_half(x: torch.Tensor) -> torch.Tensor:
        half = x.shape[-1] // 2
        return torch.cat((-x[..., half:], x[..., :half]), dim=-1)

    def _apply_rotary(
        q: torch.Tensor, k: torch.Tensor, cos: torch.Tensor, sin: torch.Tensor
    ) -> tuple[torch.Tensor, torch.Tensor]:
        c = cos.unsqueeze(1)
        s = sin.unsqueeze(1)
        return (q * c) + (_rotate_half(q) * s), (k * c) + (_rotate_half(k) * s)

    def _repeat_kv(x: torch.Tensor, n_rep: int) -> torch.Tensor:
        if n_rep == 1:
            return x
        b, n_kv, slen, hdim = x.shape
        return x[:, :, None, :, :].expand(b, n_kv, n_rep, slen, hdim).reshape(b, n_kv * n_rep, slen, hdim)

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
            past_kv: tuple[torch.Tensor, torch.Tensor] | None = None,
            use_cache: bool = False,
        ) -> tuple[torch.Tensor, tuple[torch.Tensor, torch.Tensor] | None]:
            bsz, q_len, _ = hidden_states.shape
            q = self.q_proj(hidden_states).view(bsz, q_len, self.num_heads, self.head_dim)
            k = self.k_proj(hidden_states).view(bsz, q_len, self.num_kv_heads, self.head_dim)
            v = self.v_proj(hidden_states).view(bsz, q_len, self.num_kv_heads, self.head_dim).transpose(1, 2)

            q = self.q_norm(q).transpose(1, 2)
            k = self.k_norm(k).transpose(1, 2)
            q, k = _apply_rotary(q, k, cos, sin)

            if past_kv is not None:
                k = torch.cat([past_kv[0], k], dim=2)
                v = torch.cat([past_kv[1], v], dim=2)
            present_kv = (k, v) if use_cache else None

            k_rep = _repeat_kv(k, self.num_kv_groups)
            v_rep = _repeat_kv(v, self.num_kv_groups)

            # During prefill (q_len > 1, no past_kv): causal=True. During single-token decode (q_len == 1): causal=False.
            is_causal = (q_len > 1) and (past_kv is None)
            attn_out = F.scaled_dot_product_attention(q, k_rep, v_rep, dropout_p=0.0, is_causal=is_causal)
            attn_out = attn_out.transpose(1, 2).contiguous().view(bsz, q_len, self.num_heads * self.head_dim)
            return self.o_proj(attn_out), present_kv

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
            past_kv: tuple[torch.Tensor, torch.Tensor] | None = None,
            use_cache: bool = False,
        ) -> tuple[torch.Tensor, tuple[torch.Tensor, torch.Tensor] | None]:
            residual = hidden_states
            hidden_states, present_kv = self.self_attn(
                self.input_layernorm(hidden_states), cos, sin, past_kv=past_kv, use_cache=use_cache
            )
            hidden_states = residual + hidden_states
            hidden_states = hidden_states + self.mlp(self.post_attention_layernorm(hidden_states))
            return hidden_states, present_kv

    class Qwen3CompatModel(PreTrainedModel):
        config_class = Qwen3CompatConfig
        base_model_prefix = "model"

        def __init__(self, config: Qwen3CompatConfig) -> None:
            super().__init__(config)
            self.embed_tokens = nn.Embedding(config.vocab_size, config.hidden_size, config.pad_token_id)
            self.layers = nn.ModuleList([Qwen3DecoderLayer(config) for _ in range(config.num_hidden_layers)])
            self.norm = Qwen3RMSNorm(config.hidden_size, eps=config.rms_norm_eps)
            self.rotary_emb = Qwen3RotaryEmbedding(config.head_dim, config.rope_theta)
            self.post_init()

        def _init_weights(self, module: nn.Module) -> None:
            pass

        def get_input_embeddings(self) -> nn.Module:
            return self.embed_tokens

        def set_input_embeddings(self, value: nn.Module) -> None:
            self.embed_tokens = value

        def forward(
            self,
            input_ids: torch.LongTensor,
            past_key_values: tuple[tuple[torch.Tensor, torch.Tensor], ...] | None = None,
            use_cache: bool = True,
            **kwargs: Any,
        ) -> BaseModelOutputWithPast:
            hidden_states = self.embed_tokens(input_ids)
            bsz, seq_len, _ = hidden_states.shape
            past_len = past_key_values[0][0].shape[2] if past_key_values is not None else 0
            pos_ids = torch.arange(past_len, past_len + seq_len, device=hidden_states.device, dtype=torch.long)
            pos_ids = pos_ids.unsqueeze(0).expand(bsz, -1)
            cos, sin = self.rotary_emb(hidden_states, pos_ids)

            next_cache: list[tuple[torch.Tensor, torch.Tensor]] = []
            for idx, layer in enumerate(self.layers):
                pkv = past_key_values[idx] if past_key_values is not None else None
                hidden_states, present_kv = layer(hidden_states, cos, sin, past_kv=pkv, use_cache=use_cache)
                if use_cache and present_kv is not None:
                    next_cache.append(present_kv)

            hidden_states = self.norm(hidden_states)
            return BaseModelOutputWithPast(
                last_hidden_state=hidden_states,
                past_key_values=tuple(next_cache) if use_cache else None,
            )

    class Qwen3CompatForCausalLM(PreTrainedModel):
        config_class = Qwen3CompatConfig
        base_model_prefix = "model"
        _tied_weights_keys = ["lm_head.weight"]

        def __init__(self, config: Qwen3CompatConfig) -> None:
            super().__init__(config)
            self.model = Qwen3CompatModel(config)
            self.lm_head = nn.Linear(config.hidden_size, config.vocab_size, bias=False)
            self.post_init()

        def _init_weights(self, module: nn.Module) -> None:
            pass

        def get_input_embeddings(self) -> nn.Module:
            return self.model.embed_tokens

        def set_input_embeddings(self, value: nn.Module) -> None:
            self.model.embed_tokens = value

        def get_output_embeddings(self) -> nn.Module:
            return self.lm_head

        def set_output_embeddings(self, new_embeddings: nn.Module) -> None:
            self.lm_head = new_embeddings

        def forward(
            self,
            input_ids: torch.LongTensor,
            past_key_values: tuple[tuple[torch.Tensor, torch.Tensor], ...] | None = None,
            use_cache: bool = True,
            **kwargs: Any,
        ) -> CausalLMOutputWithPast:
            out = self.model(input_ids=input_ids, past_key_values=past_key_values, use_cache=use_cache)
            # Only project the last token during cached generation for speed & VRAM savings
            logits = self.lm_head(out.last_hidden_state[:, -1:, :])
            return CausalLMOutputWithPast(logits=logits, past_key_values=out.past_key_values)

    AutoConfig.register("qwen3", Qwen3CompatConfig)
    AutoModelForCausalLM.register(Qwen3CompatConfig, Qwen3CompatForCausalLM)
    return True


def load_compatible_tokenizer(model_dir: Path) -> Any:
    """Load tokenizer safely on tokenizers 0.19.1 + transformers 4.44.2 (in-memory merges bridge)."""
    from tokenizers import Tokenizer as FastRustTokenizer
    from transformers import AutoTokenizer, PreTrainedTokenizerFast

    try:
        tok = AutoTokenizer.from_pretrained(str(model_dir), use_fast=True)
        return tok
    except Exception:
        tok_json = model_dir / "tokenizer.json"
        if not tok_json.is_file():
            raise
        tok_data = json.loads(tok_json.read_text(encoding="utf-8"))
        model_cfg = tok_data.get("model")
        if isinstance(model_cfg, dict) and isinstance(model_cfg.get("merges"), list):
            if model_cfg["merges"] and isinstance(model_cfg["merges"][0], list):
                model_cfg["merges"] = [
                    f"{a} {b}" if isinstance(pair, list) and len(pair) == 2 else pair
                    for pair in model_cfg["merges"]
                    for a, b in ([pair] if isinstance(pair, list) and len(pair) == 2 else [(pair, "")])
                ]
        try:
            rust_tok = FastRustTokenizer.from_str(json.dumps(tok_data, ensure_ascii=False))
        except Exception:
            if isinstance(model_cfg, dict):
                model_cfg.pop("ignore_merges", None)
            rust_tok = FastRustTokenizer.from_str(json.dumps(tok_data, ensure_ascii=False))

        return PreTrainedTokenizerFast(
            tokenizer_object=rust_tok,
            eos_token="<|im_end|>",
            pad_token="<|endoftext|>",
            clean_up_tokenization_spaces=False,
        )


def render_chatml_prompt(messages: list[dict[str, str]]) -> str:
    parts = [f"<|im_start|>{m['role']}\n{m['content']}<|im_end|>\n" for m in messages]
    parts.append("<|im_start|>assistant\n")
    return "".join(parts)


class LocalFusedRunner:
    """Fast KV-cached local inference engine for your single-file fused Qwen3-4B model."""

    def __init__(self) -> None:
        self.model: Any = None
        self.tokenizer: Any = None
        self.model_dir: Path | None = None
        self.device: str = "cpu"
        self.stop_ids: set[int] = {151645, 151643}

    def unload(self) -> None:
        import torch

        if self.model is not None:
            del self.model
            self.model = None
        self.tokenizer = None
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()

    def load(self, model_dir: str | Path, load_in_4bit: bool = False) -> str:
        import inspect
        import torch
        from transformers import AutoModelForCausalLM, BitsAndBytesConfig

        self.unload()
        register_qwen3_inference_compat_if_needed()

        mpath = Path(model_dir)
        if not (mpath / "config.json").is_file():
            raise FileNotFoundError(f"config.json not found in: {mpath}")

        self.tokenizer = load_compatible_tokenizer(mpath)
        self.stop_ids = {151645, 151643}
        if self.tokenizer.eos_token_id is not None:
            self.stop_ids.add(int(self.tokenizer.eos_token_id))
        im_end_id = self.tokenizer.convert_tokens_to_ids("<|im_end|>")
        if isinstance(im_end_id, int) and im_end_id >= 0:
            self.stop_ids.add(im_end_id)

        use_cuda = torch.cuda.is_available()
        use_bf16 = use_cuda and torch.cuda.is_bf16_supported()
        dtype = torch.bfloat16 if use_bf16 else (torch.float16 if use_cuda else torch.float32)

        sig = inspect.signature(AutoModelForCausalLM.from_pretrained)
        dtype_kw = {"dtype": dtype} if "dtype" in sig.parameters else {"torch_dtype": dtype}

        t0 = time.time()
        if load_in_4bit and use_cuda:
            bnb_cfg = BitsAndBytesConfig(
                load_in_4bit=True,
                bnb_4bit_quant_type="nf4",
                bnb_4bit_use_double_quant=True,
                bnb_4bit_compute_dtype=dtype,
            )
            self.model = AutoModelForCausalLM.from_pretrained(
                str(mpath),
                quantization_config=bnb_cfg,
                device_map="auto",
                **dtype_kw,
            )
            mode_label = "4-bit NF4 (~3.2 GB VRAM)"
        else:
            self.model = AutoModelForCausalLM.from_pretrained(
                str(mpath),
                device_map="cuda:0" if use_cuda else "cpu",
                low_cpu_mem_usage=True,
                **dtype_kw,
            )
            mode_label = f"{str(dtype).replace('torch.', '').upper()} Full Precision"

        self.model.eval()
        self.model_dir = mpath
        self.device = "cuda:0" if use_cuda else "cpu"
        elapsed = time.time() - t0
        vram = (torch.cuda.memory_allocated(0) / (1024**3)) if use_cuda else 0.0
        return f"Loaded {mpath.name} ({mode_label}) in {elapsed:.1f}s | VRAM: {vram:.2f} GB"

    def stream_chat(
        self,
        messages: list[dict[str, str]],
        max_new_tokens: int = 2048,
        temperature: float = 0.6,
        top_p: float = 0.9,
        repetition_penalty: float = 1.06,
        stop_event: threading.Event | None = None,
    ) -> Iterator[tuple[str, int, float]]:
        """Yield (delta_text, generated_token_count, tokens_per_sec) live token by token."""
        import torch

        if self.model is None or self.tokenizer is None:
            raise RuntimeError("Model is not loaded yet.")

        prompt = render_chatml_prompt(messages)
        input_ids = self.tokenizer(prompt, add_special_tokens=False, return_tensors="pt")["input_ids"].to(self.device)

        generated_ids: list[int] = []
        printed_len = 0
        past_kv = None
        t0 = time.time()

        with torch.inference_mode():
            cur_input = input_ids
            for step in range(max_new_tokens):
                if stop_event is not None and stop_event.is_set():
                    break

                out = self.model(input_ids=cur_input, past_key_values=past_kv, use_cache=True)
                past_kv = out.past_key_values
                next_logits = out.logits[:, -1, :].float().squeeze(0)

                # Repetition penalty on recently generated tokens
                if repetition_penalty > 1.0 and generated_ids:
                    recent = torch.tensor(list(set(generated_ids[-256:])), device=next_logits.device, dtype=torch.long)
                    vals = next_logits.index_select(0, recent)
                    vals = torch.where(vals < 0, vals * repetition_penalty, vals / repetition_penalty)
                    next_logits.index_copy_(0, recent, vals)

                if temperature <= 1e-4:
                    next_tok = int(torch.argmax(next_logits).item())
                else:
                    probs = torch.softmax(next_logits / temperature, dim=-1)
                    if 0.0 < top_p < 1.0:
                        sorted_p, sorted_idx = torch.sort(probs, descending=True)
                        cum_p = torch.cumsum(sorted_p, dim=-1)
                        mask = (cum_p - sorted_p) > top_p
                        sorted_p[mask] = 0.0
                        sorted_p = sorted_p / sorted_p.sum()
                        choice = int(torch.multinomial(sorted_p, num_samples=1).item())
                        next_tok = int(sorted_idx[choice].item())
                    else:
                        next_tok = int(torch.multinomial(probs, num_samples=1).item())

                if next_tok in self.stop_ids:
                    break

                generated_ids.append(next_tok)
                full_text = self.tokenizer.decode(generated_ids, skip_special_tokens=False)
                delta = full_text[printed_len:]
                if delta and not delta.endswith("\ufffd"):
                    printed_len = len(full_text)
                    dt = max(1e-3, time.time() - t0)
                    yield delta, len(generated_ids), len(generated_ids) / dt

                cur_input = torch.tensor([[next_tok]], device=self.device, dtype=torch.long)

            # Flush any trailing multibyte UTF-8 characters
            if generated_ids:
                full_text = self.tokenizer.decode(generated_ids, skip_special_tokens=False)
                if len(full_text) > printed_len:
                    dt = max(1e-3, time.time() - t0)
                    yield full_text[printed_len:], len(generated_ids), len(generated_ids) / dt


def split_think_and_answer(raw: str) -> tuple[str, str]:
    """Separate <think>...</think> reasoning from the final response cleanly during streaming."""
    if "<think>" in raw:
        after = raw.split("<think>", 1)[1]
        if "</think>" in after:
            think, ans = after.split("</think>", 1)
            return think.strip(), ans.lstrip("\n")
        return after.strip(), ""
    return "", raw


# =============================================================================
# CLI TERMINAL STREAMING MODE
# =============================================================================


def run_cli(model_path: str, load_in_4bit: bool, max_tokens: int, temp: float) -> int:
    runner = LocalFusedRunner()
    print(f"Loading model from: {model_path} ...")
    status = runner.load(model_path, load_in_4bit=load_in_4bit)
    print(f"[OK] {status}")
    print("Type your coding prompt (type 'clear' to reset chat, 'exit' to quit).\n")

    history: list[dict[str, str]] = [{"role": "system", "content": SYSTEM_PRESETS["Master Coder (<think>)"]}]
    while True:
        try:
            user_text = input("\nYou > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nBye!")
            break
        if not user_text:
            continue
        if user_text.lower() in ("exit", "quit"):
            break
        if user_text.lower() == "clear":
            history = history[:1]
            print("[Chat cleared]")
            continue

        history.append({"role": "user", "content": user_text})
        print("\nAssistant > ", end="", flush=True)
        full_reply = ""
        last_tps = 0.0
        tok_count = 0
        try:
            for delta, tok_count, last_tps in runner.stream_chat(
                history, max_new_tokens=max_tokens, temperature=temp
            ):
                print(delta, end="", flush=True)
                full_reply += delta
        except KeyboardInterrupt:
            print("\n[Generation interrupted]")
        print(f"\n[{tok_count} tokens | {last_tps:.1f} tok/s]")
        history.append({"role": "assistant", "content": full_reply})
    return 0


# =============================================================================
# PYQT5 DESKTOP CHAT STUDIO UI
# =============================================================================

DARK_CSS = """
QMainWindow, QWidget { background-color: #0d1117; color: #e6edf3; font-family: "Segoe UI", sans-serif; font-size: 13px; }
QGroupBox { background-color: #161b22; border: 1px solid #30363d; border-radius: 9px; margin-top: 10px; padding: 12px 10px 8px 10px; font-weight: 600; color: #79c0ff; }
QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 6px; }
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox { background-color: #0d1117; border: 1px solid #30363d; border-radius: 6px; padding: 5px 9px; color: #e6edf3; }
QPlainTextEdit { background-color: #090c10; border: 1px solid #30363d; border-radius: 8px; padding: 8px; font-family: "Cascadia Code", "Consolas", monospace; font-size: 13px; color: #e6edf3; }
QPlainTextEdit#ThinkBox { background-color: #0c131d; border: 1px solid #1f6feb; color: #9ecbff; font-size: 12px; }
QPushButton { background-color: #21262d; border: 1px solid #30363d; border-radius: 6px; padding: 7px 14px; font-weight: 600; color: #e6edf3; }
QPushButton:hover { background-color: #30363d; }
QPushButton#SendBtn { background-color: #238636; border: 1px solid #2ea043; color: #fff; padding: 9px 18px; }
QPushButton#SendBtn:hover { background-color: #2ea043; }
QPushButton#LoadBtn { background-color: #1f6feb; border: 1px solid #388bfd; color: #fff; }
QPushButton#StopBtn { background-color: #da3633; border: 1px solid #f85149; color: #fff; }
"""


def launch_gui(initial_model_path: str) -> int:
    from PyQt5.QtCore import Qt, QThread, pyqtSignal
    from PyQt5.QtGui import QFont
    from PyQt5.QtWidgets import (
        QApplication,
        QCheckBox,
        QComboBox,
        QDoubleSpinBox,
        QFileDialog,
        QGroupBox,
        QHBoxLayout,
        QLabel,
        QLineEdit,
        QMainWindow,
        QMessageBox,
        QPlainTextEdit,
        QPushButton,
        QSpinBox,
        QSplitter,
        QVBoxLayout,
        QWidget,
    )

    class LoadThread(QThread):
        finished_ok = pyqtSignal(str)
        failed = pyqtSignal(str)

        def __init__(self, runner: LocalFusedRunner, path: str, use_4bit: bool) -> None:
            super().__init__()
            self.runner, self.path, self.use_4bit = runner, path, use_4bit

        def run(self) -> None:
            try:
                msg = self.runner.load(self.path, load_in_4bit=self.use_4bit)
                self.finished_ok.emit(msg)
            except Exception as exc:
                self.failed.emit(str(exc))

    class GenThread(QThread):
        token_ready = pyqtSignal(str, int, float)
        done = pyqtSignal(str)
        failed = pyqtSignal(str)

        def __init__(
            self,
            runner: LocalFusedRunner,
            messages: list[dict[str, str]],
            max_tok: int,
            temp: float,
            top_p: float,
            stop_evt: threading.Event,
        ) -> None:
            super().__init__()
            self.runner = runner
            self.messages = messages
            self.max_tok = max_tok
            self.temp = temp
            self.top_p = top_p
            self.stop_evt = stop_evt

        def run(self) -> None:
            buf = ""
            try:
                for delta, n_tok, tps in self.runner.stream_chat(
                    self.messages,
                    max_new_tokens=self.max_tok,
                    temperature=self.temp,
                    top_p=self.top_p,
                    stop_event=self.stop_evt,
                ):
                    buf += delta
                    self.token_ready.emit(buf, n_tok, tps)
                self.done.emit(buf)
            except Exception as exc:
                self.failed.emit(str(exc))

    class ChatWindow(QMainWindow):
        def __init__(self) -> None:
            super().__init__()
            self.setWindowTitle("Qwen3S Fused Model Chat Studio — Local Single-File Runner")
            self.resize(1220, 840)
            self.runner = LocalFusedRunner()
            self.history: list[dict[str, str]] = []
            self.stop_evt = threading.Event()
            self.load_thread: LoadThread | None = None
            self.gen_thread: GenThread | None = None
            self._build_ui()

        def _build_ui(self) -> None:
            central = QWidget()
            self.setCentralWidget(central)
            root = QVBoxLayout(central)
            root.setContentsMargins(12, 10, 12, 10)
            root.setSpacing(8)

            # Top Model Loader Bar
            top_box = QGroupBox("1. Fused Single-File Model & Generation Settings")
            top_v = QVBoxLayout(top_box)

            r1 = QHBoxLayout()
            self.model_edit = QLineEdit(initial_model_path)
            btn_browse = QPushButton("Browse...")
            btn_browse.clicked.connect(self._browse)
            self.cb_4bit = QCheckBox("Load in 4-bit (~3.2 GB VRAM)")
            self.cb_4bit.setToolTip("Unchecked = Full BF16 (~8.1 GB VRAM, highest accuracy on RTX 3060 12GB)")
            self.btn_load = QPushButton("Load Model")
            self.btn_load.setObjectName("LoadBtn")
            self.btn_load.clicked.connect(self._load_model)
            r1.addWidget(QLabel("Model Folder:"))
            r1.addWidget(self.model_edit, stretch=1)
            r1.addWidget(btn_browse)
            r1.addWidget(self.cb_4bit)
            r1.addWidget(self.btn_load)
            top_v.addLayout(r1)

            r2 = QHBoxLayout()
            self.preset_combo = QComboBox()
            self.preset_combo.addItems(list(SYSTEM_PRESETS.keys()))
            self.temp_spin = QDoubleSpinBox()
            self.temp_spin.setRange(0.0, 2.0)
            self.temp_spin.setSingleStep(0.1)
            self.temp_spin.setValue(0.60)
            self.topp_spin = QDoubleSpinBox()
            self.topp_spin.setRange(0.1, 1.0)
            self.topp_spin.setSingleStep(0.05)
            self.topp_spin.setValue(0.90)
            self.maxtok_spin = QSpinBox()
            self.maxtok_spin.setRange(128, 8192)
            self.maxtok_spin.setSingleStep(256)
            self.maxtok_spin.setValue(2048)
            self.status_lbl = QLabel("Status: Click 'Load Model' to load your fused Qwen3-4B")
            self.status_lbl.setStyleSheet("color: #e3b341; font-weight: 600;")

            r2.addWidget(QLabel("Mode:"))
            r2.addWidget(self.preset_combo)
            r2.addWidget(QLabel("Temp:"))
            r2.addWidget(self.temp_spin)
            r2.addWidget(QLabel("Top-P:"))
            r2.addWidget(self.topp_spin)
            r2.addWidget(QLabel("Max Tokens:"))
            r2.addWidget(self.maxtok_spin)
            r2.addStretch()
            r2.addWidget(self.status_lbl)
            top_v.addLayout(r2)
            root.addWidget(top_box)

            # Main Chat + Live <think> Split
            split = QSplitter(Qt.Horizontal)

            left_w = QWidget()
            left_l = QVBoxLayout(left_w)
            left_l.setContentsMargins(0, 0, 0, 0)
            lbl_chat = QLabel("Conversation & Final Code Output")
            lbl_chat.setFont(QFont("Segoe UI", 10, QFont.Bold))
            self.chat_view = QPlainTextEdit()
            self.chat_view.setReadOnly(True)
            left_l.addWidget(lbl_chat)
            left_l.addWidget(self.chat_view)

            right_w = QWidget()
            right_l = QVBoxLayout(right_w)
            right_l.setContentsMargins(0, 0, 0, 0)
            lbl_think = QLabel("Live <think> Deep Reasoning Trace")
            lbl_think.setFont(QFont("Segoe UI", 10, QFont.Bold))
            lbl_think.setStyleSheet("color: #79c0ff;")
            self.think_view = QPlainTextEdit()
            self.think_view.setObjectName("ThinkBox")
            self.think_view.setReadOnly(True)
            right_l.addWidget(lbl_think)
            right_l.addWidget(self.think_view)

            split.addWidget(left_w)
            split.addWidget(right_w)
            split.setSizes([760, 440])
            root.addWidget(split, stretch=1)

            # Prompt Input Bar
            inp_row = QHBoxLayout()
            self.prompt_box = QPlainTextEdit()
            self.prompt_box.setMaximumHeight(95)
            self.prompt_box.setPlaceholderText("Ask your fine-tuned Qwen3-4B Master Coder anything (Unity 6, C++20, Python, Web, MCP/Agents)...")

            btn_col = QVBoxLayout()
            self.btn_send = QPushButton("Send")
            self.btn_send.setObjectName("SendBtn")
            self.btn_send.setEnabled(False)
            self.btn_send.clicked.connect(self._send)

            self.btn_stop = QPushButton("Stop")
            self.btn_stop.setObjectName("StopBtn")
            self.btn_stop.setEnabled(False)
            self.btn_stop.clicked.connect(self._stop)

            btn_clear = QPushButton("Clear Chat")
            btn_clear.clicked.connect(self._clear)

            btn_col.addWidget(self.btn_send)
            btn_col.addWidget(self.btn_stop)
            btn_col.addWidget(btn_clear)

            inp_row.addWidget(self.prompt_box, stretch=1)
            inp_row.addLayout(btn_col)
            root.addLayout(inp_row)

        def _browse(self) -> None:
            chosen = QFileDialog.getExistingDirectory(self, "Select Fused Model Folder", self.model_edit.text().strip())
            if chosen:
                self.model_edit.setText(chosen)

        def _load_model(self) -> None:
            path = self.model_edit.text().strip()
            if not path or not Path(path).is_dir():
                QMessageBox.critical(self, "Invalid Path", "Please select your FinalOutput fused model folder.")
                return
            self.btn_load.setEnabled(False)
            self.btn_send.setEnabled(False)
            self.status_lbl.setText("Loading fused model onto GPU...")
            self.status_lbl.setStyleSheet("color: #79c0ff; font-weight: 600;")

            self.load_thread = LoadThread(self.runner, path, self.cb_4bit.isChecked())
            self.load_thread.finished_ok.connect(self._on_loaded)
            self.load_thread.failed.connect(self._on_load_err)
            self.load_thread.start()

        def _on_loaded(self, msg: str) -> None:
            self.btn_load.setEnabled(True)
            self.btn_send.setEnabled(True)
            self.status_lbl.setText(msg)
            self.status_lbl.setStyleSheet("color: #3fb950; font-weight: 600;")

        def _on_load_err(self, err: str) -> None:
            self.btn_load.setEnabled(True)
            self.status_lbl.setText("Load failed")
            self.status_lbl.setStyleSheet("color: #f85149; font-weight: 600;")
            QMessageBox.critical(self, "Model Load Error", err)

        def _clear(self) -> None:
            self.history.clear()
            self.chat_view.clear()
            self.think_view.clear()

        def _stop(self) -> None:
            self.stop_evt.set()

        def _send(self) -> None:
            text = self.prompt_box.toPlainText().strip()
            if not text or self.runner.model is None:
                return
            self.prompt_box.clear()
            if not self.history:
                self.history.append({"role": "system", "content": SYSTEM_PRESETS[self.preset_combo.currentText()]})
            self.history.append({"role": "user", "content": text})

            self._base_chat_snapshot = self.chat_view.toPlainText()
            if self._base_chat_snapshot:
                self._base_chat_snapshot += "\n\n"
            self._base_chat_snapshot += f"USER:\n{text}\n\nASSISTANT:\n"
            self.chat_view.setPlainText(self._base_chat_snapshot + "(thinking...)")
            self.think_view.clear()

            self.stop_evt.clear()
            self.btn_send.setEnabled(False)
            self.btn_stop.setEnabled(True)

            self.gen_thread = GenThread(
                self.runner,
                list(self.history),
                self.maxtok_spin.value(),
                self.temp_spin.value(),
                self.topp_spin.value(),
                self.stop_evt,
            )
            self.gen_thread.token_ready.connect(self._on_stream)
            self.gen_thread.done.connect(self._on_done)
            self.gen_thread.failed.connect(self._on_gen_err)
            self.gen_thread.start()

        def _on_stream(self, raw_full: str, n_tok: int, tps: float) -> None:
            think, ans = split_think_and_answer(raw_full)
            self.think_view.setPlainText(think)
            self.think_view.verticalScrollBar().setValue(self.think_view.verticalScrollBar().maximum())
            display_ans = ans if ans else "(reasoning in <think> panel...)"
            self.chat_view.setPlainText(self._base_chat_snapshot + display_ans)
            self.chat_view.verticalScrollBar().setValue(self.chat_view.verticalScrollBar().maximum())
            self.status_lbl.setText(f"Generating... {n_tok} tokens | {tps:.1f} tok/s")

        def _on_done(self, raw_full: str) -> None:
            self.history.append({"role": "assistant", "content": raw_full})
            think, ans = split_think_and_answer(raw_full)
            if think:
                self.think_view.setPlainText(think)
            self.chat_view.setPlainText(self._base_chat_snapshot + (ans or raw_full))
            self.btn_send.setEnabled(True)
            self.btn_stop.setEnabled(False)

        def _on_gen_err(self, err: str) -> None:
            self.btn_send.setEnabled(True)
            self.btn_stop.setEnabled(False)
            QMessageBox.critical(self, "Generation Error", err)

    app = QApplication(sys.argv)
    app.setStyleSheet(DARK_CSS)
    win = ChatWindow()
    win.show()
    return app.exec_()


def main() -> int:
    parser = argparse.ArgumentParser(description="Run your fused single-file Qwen3-4B model locally.")
    parser.add_argument("--model", type=str, default=DEFAULT_MODEL_PATH, help="Path to FinalOutput fused model folder.")
    parser.add_argument("--cli", action="store_true", help="Run in terminal CLI mode instead of PyQt5 UI.")
    parser.add_argument("--4bit", dest="load_4bit", action="store_true", help="Load in 4-bit NF4 (~3.2 GB VRAM).")
    parser.add_argument("--max-tokens", type=int, default=2048)
    parser.add_argument("--temp", type=float, default=0.6)
    args = parser.parse_args()

    if args.cli:
        return run_cli(args.model, args.load_4bit, args.max_tokens, args.temp)
    return launch_gui(args.model)


if __name__ == "__main__":
    raise SystemExit(main())
