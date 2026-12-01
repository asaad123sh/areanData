#!/usr/bin/env python3
"""
Production QLoRA (4-bit NF4) Fine-Tuning + Permanent Clean BF16 Weight Merge Script
tuned for 4B Parameter Coding Models (e.g., Qwen3-4B / Qwen3S on RTX 3060 12GB, Windows & Linux).

KEY FEATURES:
  1. Safe Qwen3 ChatML Template Injection: Automatically supplies a lossless Qwen3 ChatML
     template (<|im_start|>role\\ncontent<|im_end|>\\n) when the local checkpoint has no
     chat_template.jinja or chat_template entry, preserving <think>...</think> and
     <tool_call>...</tool_call> blocks verbatim without stripping or double-wrapping.
  2. Multi-File Support (Windows & Linux friendly): Pass one file or comma-separated files
     to --train-file / --eval-file (no `cat` required on Windows).
  3. Clean Full-Precision Merge: Never calls merge_and_unload() on a 4-bit quantized model.
     Frees GPU VRAM, reloads the clean BF16 base model on CPU, merges permanently, restores
     inference tokenizer settings, and saves a standalone model ready for vLLM / Ollama / GGUF.

Requirements:
  pip install "torch>=2.3" "transformers>=4.51" "peft>=0.13" "trl>=0.12" "bitsandbytes>=0.44" "datasets>=3.0" "accelerate>=1.0"
"""

from __future__ import annotations

import argparse
import gc
import inspect
import os
from pathlib import Path

# Lossless ChatML template matching Qwen3 native special tokens (<|im_start|>=151644, <|im_end|>=151645)
# Preserves pre-tagged <think>...</think> and <tool_call>...</tool_call> content verbatim.
QWEN3_LOSSLESS_CHATML_TEMPLATE = (
    "{%- for message in messages -%}"
    "<|im_start|>{{ message['role'] }}\n{{ message['content'] }}<|im_end|>\n"
    "{%- endfor -%}"
    "{%- if add_generation_prompt -%}"
    "<|im_start|>assistant\n"
    "{%- endif -%}"
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="QLoRA fine-tune a 4B model (RTX 3060 12GB ready) and permanently merge weights."
    )
    parser.add_argument(
        "--base-model",
        type=str,
        required=True,
        help="HuggingFace model ID or local folder path (e.g., D:\\.Projs\\UIIMG\\LLMModles\\Qwen3S\\model).",
    )
    parser.add_argument(
        "--train-file",
        type=str,
        default="dataset/master_coding_think_train.jsonl",
        help="Path (or comma-separated paths) to training JSONL file(s).",
    )
    parser.add_argument(
        "--eval-file",
        type=str,
        default="dataset/master_coding_think_eval.jsonl",
        help="Path (or comma-separated paths) to eval JSONL file(s).",
    )
    parser.add_argument(
        "--adapter-dir",
        type=Path,
        default=Path("outputs/qlora-adapter"),
        help="Directory to save QLoRA adapter checkpoints.",
    )
    parser.add_argument(
        "--merged-dir",
        type=Path,
        default=Path("outputs/merged-standalone-4b"),
        help="Directory to save the final permanently merged standalone model.",
    )
    parser.add_argument(
        "--max-seq-length",
        type=int,
        default=4096,
        help="Max sequence length (4096 fits safely on RTX 3060 12GB; 6144 for 16GB+ or Unsloth).",
    )
    parser.add_argument("--epochs", type=int, default=3)
    parser.add_argument("--lr", type=float, default=1.5e-4)
    parser.add_argument("--lora-r", type=int, default=32)
    parser.add_argument("--lora-alpha", type=int, default=64)
    parser.add_argument("--lora-dropout", type=float, default=0.05)
    parser.add_argument("--batch-size", type=int, default=1)
    parser.add_argument("--grad-accum", type=int, default=8)
    parser.add_argument(
        "--keep-existing-template",
        action="store_true",
        help="Use the tokenizer's existing chat_template if present instead of the lossless ChatML template.",
    )
    parser.add_argument(
        "--merge-only",
        action="store_true",
        help="Skip training and only merge an already-trained adapter from --adapter-dir.",
    )
    return parser.parse_args()


def _split_paths(raw: str) -> list[str]:
    paths = [p.strip() for p in raw.split(",") if p.strip()]
    for p in paths:
        if not Path(p).exists():
            raise FileNotFoundError(f"Dataset file not found: {p}")
    return paths


def _dtype_kwarg(fn, dtype_val) -> dict:
    """Support both transformers v5 (`dtype=`) and v4 (`torch_dtype=`) cleanly."""
    sig = inspect.signature(fn)
    if "dtype" in sig.parameters:
        return {"dtype": dtype_val}
    return {"torch_dtype": dtype_val}


def _ensure_chat_template(tokenizer, keep_existing: bool) -> None:
    if not keep_existing or not getattr(tokenizer, "chat_template", None):
        tokenizer.chat_template = QWEN3_LOSSLESS_CHATML_TEMPLATE
        print("[Tokenizer] Applied lossless Qwen3 ChatML chat_template (preserves <think> & <tool_call>).")


def train_qlora(args: argparse.Namespace) -> None:
    import torch
    from datasets import load_dataset
    from peft import LoraConfig, prepare_model_for_kbit_training
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
    from trl import SFTConfig, SFTTrainer

    use_bf16 = torch.cuda.is_available() and torch.cuda.is_bf16_supported()
    compute_dtype = torch.bfloat16 if use_bf16 else torch.float16

    bnb_config = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_use_double_quant=True,
        bnb_4bit_compute_dtype=compute_dtype,
    )

    tokenizer = AutoTokenizer.from_pretrained(args.base_model, use_fast=True)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    tokenizer.padding_side = "right"  # Mandatory for causal LM SFT training
    _ensure_chat_template(tokenizer, args.keep_existing_template)

    model = AutoModelForCausalLM.from_pretrained(
        args.base_model,
        quantization_config=bnb_config,
        device_map="auto",
        **_dtype_kwarg(AutoModelForCausalLM.from_pretrained, compute_dtype),
    )
    model.config.use_cache = False
    model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=True)

    # Targets all 7 attention + MLP linear projections on Qwen3 / Llama / Gemma 4B architectures
    lora_config = LoraConfig(
        r=args.lora_r,
        lora_alpha=args.lora_alpha,
        lora_dropout=args.lora_dropout,
        bias="none",
        task_type="CAUSAL_LM",
        target_modules=[
            "q_proj",
            "k_proj",
            "v_proj",
            "o_proj",
            "gate_proj",
            "up_proj",
            "down_proj",
        ],
    )

    train_files = _split_paths(args.train_file)
    eval_files = _split_paths(args.eval_file)
    dataset = load_dataset("json", data_files={"train": train_files, "validation": eval_files})

    def format_chat(example: dict) -> dict:
        text = tokenizer.apply_chat_template(
            example["messages"],
            tokenize=False,
            add_generation_prompt=False,
        )
        return {"text": text}

    formatted_train = dataset["train"].map(format_chat, remove_columns=dataset["train"].column_names)
    formatted_eval = dataset["validation"].map(
        format_chat, remove_columns=dataset["validation"].column_names
    )

    sft_kwargs = dict(
        output_dir=str(args.adapter_dir),
        num_train_epochs=args.epochs,
        per_device_train_batch_size=args.batch_size,
        per_device_eval_batch_size=1,
        gradient_accumulation_steps=args.grad_accum,
        learning_rate=args.lr,
        lr_scheduler_type="cosine",
        warmup_ratio=0.1,
        weight_decay=0.01,
        max_grad_norm=0.3,
        optim="paged_adamw_8bit",
        bf16=use_bf16,
        fp16=not use_bf16,
        logging_steps=5,
        eval_strategy="epoch",
        save_strategy="epoch",
        save_total_limit=2,
        load_best_model_at_end=True,
        metric_for_best_model="eval_loss",
        gradient_checkpointing=True,
        gradient_checkpointing_kwargs={"use_reentrant": False},
        max_length=args.max_seq_length,
        dataset_text_field="text",
        packing=False,  # Keeps every <think>...</think> example cleanly bounded
        dataloader_num_workers=0 if os.name == "nt" else 2,  # Avoids Windows spawn issues
        report_to="none",
    )
    # Compatibility for TRL versions that use max_seq_length vs max_length
    sft_sig = inspect.signature(SFTConfig.__init__).parameters
    if "max_length" not in sft_sig and "max_seq_length" in sft_sig:
        sft_kwargs["max_seq_length"] = sft_kwargs.pop("max_length")

    training_args = SFTConfig(**sft_kwargs)

    trainer_kwargs = dict(
        model=model,
        args=training_args,
        train_dataset=formatted_train,
        eval_dataset=formatted_eval,
        peft_config=lora_config,
    )
    trainer_sig = inspect.signature(SFTTrainer.__init__).parameters
    if "processing_class" in trainer_sig:
        trainer_kwargs["processing_class"] = tokenizer
    else:
        trainer_kwargs["tokenizer"] = tokenizer

    trainer = SFTTrainer(**trainer_kwargs)
    trainer.train()

    args.adapter_dir.mkdir(parents=True, exist_ok=True)
    trainer.model.save_pretrained(str(args.adapter_dir))
    tokenizer.save_pretrained(str(args.adapter_dir))
    print(f"[1/2] Saved QLoRA adapter + ChatML tokenizer to {args.adapter_dir}")

    # Release 4-bit GPU model completely before reloading full-precision base on CPU for clean merge
    del trainer, model
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()


def merge_permanently(args: argparse.Namespace) -> None:
    import torch
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer

    use_bf16 = torch.cuda.is_available() and torch.cuda.is_bf16_supported()
    merge_dtype = torch.bfloat16 if use_bf16 else torch.float16

    print(f"[2/2] Reloading clean {merge_dtype} base model '{args.base_model}' on CPU for permanent merge...")
    base_model = AutoModelForCausalLM.from_pretrained(
        args.base_model,
        device_map="cpu",
        low_cpu_mem_usage=True,
        **_dtype_kwarg(AutoModelForCausalLM.from_pretrained, merge_dtype),
    )
    tokenizer = AutoTokenizer.from_pretrained(str(args.adapter_dir), use_fast=True)
    _ensure_chat_template(tokenizer, args.keep_existing_template)
    tokenizer.padding_side = "left"  # Restore left padding for clean batched inference

    peft_model = PeftModel.from_pretrained(base_model, str(args.adapter_dir))
    merged_model = peft_model.merge_and_unload()

    # Ensure merged generation_config allows full <think> + multi-file code output
    if getattr(merged_model, "generation_config", None) is not None:
        if getattr(merged_model.generation_config, "max_new_tokens", None) is not None:
            merged_model.generation_config.max_new_tokens = max(
                4096, int(merged_model.generation_config.max_new_tokens)
            )
        if tokenizer.pad_token_id is not None:
            merged_model.generation_config.pad_token_id = tokenizer.pad_token_id

    args.merged_dir.mkdir(parents=True, exist_ok=True)
    merged_model.save_pretrained(str(args.merged_dir), safe_serialization=True, max_shard_size="4GB")
    tokenizer.save_pretrained(str(args.merged_dir))
    print(f"SUCCESS: Standalone permanently merged 4B model saved to {args.merged_dir}")


def main() -> int:
    args = parse_args()
    if not args.merge_only:
        train_qlora(args)
    merge_permanently(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
