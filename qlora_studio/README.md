# Universal QLoRA Studio (PyQt5) — Single-File `.safetensors` Pipeline

A standalone dark-mode **PyQt5 desktop studio** engineered for **local Windows / Linux fine-tuning on RTX 3060 12GB** (Qwen3-4B / Qwen3S, Qwen2.5, Llama-3, Gemma-3, Phi-4, Mistral, DeepSeek, or any HuggingFace CausalLM).

## 4 Folder Pickers Right at the Top
1. **Datasets Folder (`.jsonl`)** — Recursively scans every `.jsonl` file in the folder (auto-supports OpenAI/ChatML `messages`, ShareGPT `conversations`, `reasoning_content` split format, and Alpaca). Automatically pre-selects `*_train.jsonl` and `*_eval.jsonl` while unchecking duplicate format mirrors (`*_full.jsonl`, `*_sharegpt.jsonl`, `*_openai_pure.jsonl`, `*_reasoning_split.jsonl`) — or click **Select All** anytime.
2. **Base Model Folder** — Pick your local model directory (e.g. `D:\.Projs\UIIMG\LLMModles\Qwen3S\model`). Validates `config.json`, weights, layer dimensions, and `chat_template` status live.
3. **QLoRA Adapter Folder** — Stores the trained 4-bit NF4 LoRA adapter checkpoints (`adapter_model.safetensors`, `adapter_config.json`, tokenizer).
4. **Final Single-File Fused Folder** — Reloads the clean BF16/FP16 base model on **CPU** (zero GPU VRAM conflict, zero 4-bit merge degradation), permanently fuses the LoRA weights, writes **EXACTLY ONE single `model.safetensors`** (`max_shard_size="100GB"` — **NO split shards**, **NO `model.safetensors.index.json`**), and copies/updates all required base JSON configs (`config.json`, `generation_config.json`, `tokenizer.json`, `tokenizer_config.json`, etc.) with a lossless ChatML `chat_template` baked in!

## Quick Start (Windows)
```powershell
pip install -r qlora_studio\requirements.txt
python qlora_studio\qlora_studio_pyqt5.py
```
Or double-click **`qlora_studio\run_studio.bat`**.
