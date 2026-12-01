#!/usr/bin/env python3
"""
Production QLoRA (4-bit NF4) Fine-Tuning + Permanent Full-Precision Weight Merge Script
tuned for 4B Parameter Coding Models (e.g., Qwen3-4B, Gemma-3-4B, Phi-4-mini, Llama-3.2).

CRITICAL MERGE RULE:
Never call `merge_and_unload()` directly on a 4-bit quantized BitsAndBytes model — that
causes severe dequantization/requantization accuracy degradation. Instead, this script:
  1. Trains the QLoRA adapter in 4-bit NF4 (low VRAM: ~8–12 GB GPU).
  2. Saves the LoRA adapter weights and frees GPU memory.
  3. Reloads the CLEAN BF16/FP16 base model on CPU/GPU.
  4. Loads the trained LoRA adapter via `PeftModel.from_pretrained`.
  5. Calls `merge_and_unload()` to permanently bake LoRA weights into the standalone model.
  6. Saves the final standalone merged model + tokenizer ready for vLLM / Ollama / GGUF export.

Requirements:
  pip install "torch>=2.3" "transformers>=4.46" "peft>=0.13" "trl>=0.12" "bitsandbytes>=0.44" "datasets>=3.0" "accelerate>=1.0"
"""

from __future__ import annotations

import argparse
import gc
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="QLoRA fine-tune a 4B model and permanently merge weights.")
    parser.add_argument(
        "--base-model",
        type=str,
        required=True,
        help="HuggingFace model ID or local path (e.g., Qwen/Qwen3-4B).",
    )
    parser.add_argument(
        "--train-file",
        type=Path,
        default=Path("dataset/master_coding_think_train.jsonl"),
    )
    parser.add_argument(
        "--eval-file",
        type=Path,
        default=Path("dataset/master_coding_think_eval.jsonl"),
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
    parser.add_argument("--max-seq-length", type=int, default=6144)
    parser.add_argument("--epochs", type=int, default=3)
    parser.add_argument("--lr", type=float, default=1.5e-4)
    parser.add_argument("--lora-r", type=int, default=32)
    parser.add_argument("--lora-alpha", type=int, default=64)
    parser.add_argument("--lora-dropout", type=float, default=0.05)
    parser.add_argument("--batch-size", type=int, default=1)
    parser.add_argument("--grad-accum", type=int, default=8)
    parser.add_argument(
        "--merge-only",
        action="store_true",
        help="Skip training and only merge an already-trained adapter from --adapter-dir.",
    )
    return parser.parse_args()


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
    tokenizer.padding_side = "right"

    model = AutoModelForCausalLM.from_pretrained(
        args.base_model,
        quantization_config=bnb_config,
        device_map="auto",
        torch_dtype=compute_dtype,
    )
    model.config.use_cache = False
    model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=True)

    # Target all attention + MLP linear projections for maximum coding/reasoning capacity on 4B models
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

    dataset = load_dataset(
        "json",
        data_files={
            "train": str(args.train_file),
            "validation": str(args.eval_file),
        },
    )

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

    training_args = SFTConfig(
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
        logging_steps=1,
        eval_strategy="epoch",
        save_strategy="epoch",
        save_total_limit=2,
        load_best_model_at_end=True,
        metric_for_best_model="eval_loss",
        gradient_checkpointing=True,
        gradient_checkpointing_kwargs={"use_reentrant": False},
        max_length=args.max_seq_length,
        dataset_text_field="text",
        packing=False,  # Keep packing=False so every <think>...</think> example remains cleanly bounded
        report_to="none",
    )

    trainer = SFTTrainer(
        model=model,
        args=training_args,
        train_dataset=formatted_train,
        eval_dataset=formatted_eval,
        peft_config=lora_config,
        processing_class=tokenizer,
    )

    trainer.train()

    args.adapter_dir.mkdir(parents=True, exist_ok=True)
    trainer.model.save_pretrained(str(args.adapter_dir))
    tokenizer.save_pretrained(str(args.adapter_dir))
    print(f"[1/2] Saved QLoRA adapter to {args.adapter_dir}")

    # Release 4-bit model completely before reloading full-precision base for clean permanent merge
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

    print(f"[2/2] Reloading clean {merge_dtype} base model '{args.base_model}' for permanent merge...")
    # Load base model on CPU in clean BF16/FP16 so merging works reliably even on 12GB GPUs
    base_model = AutoModelForCausalLM.from_pretrained(
        args.base_model,
        torch_dtype=merge_dtype,
        device_map="cpu",
        low_cpu_mem_usage=True,
    )
    tokenizer = AutoTokenizer.from_pretrained(str(args.adapter_dir), use_fast=True)

    peft_model = PeftModel.from_pretrained(base_model, str(args.adapter_dir))
    merged_model = peft_model.merge_and_unload()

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
