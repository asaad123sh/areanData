# Universal QLoRA Studio (PyQt5) — Live Telemetry, Rolling Auto-Resume & Single-File `.safetensors`

A standalone dark-mode **PyQt5 desktop studio** built for **local Windows / Linux fine-tuning on RTX 3060 12GB** (Qwen3-4B / Qwen3S, Qwen2.5, Llama-3, Gemma-3, Phi-4, Mistral, DeepSeek, or any HuggingFace CausalLM).

## Highlights
1. **4 Folder Pickers** *(remembered automatically across restarts)*:
   - **Datasets Folder (`.jsonl`)** — Scans all `.jsonl` files (OpenAI/ChatML, ShareGPT, Reasoning-Split, Alpaca) with smart duplicate-mirror protection.
   - **Base Model Folder** — Live validation of `config.json`, weights, architecture, and `chat_template`.
   - **QLoRA Adapter Folder** — Live detection of **New Run** vs **Auto-Resume Ready (`checkpoint-<step>`)** vs **Completed**, plus a one-click **Clear Checkpoints** button.
   - **Final Single-File Fused Folder** — Clean CPU BF16/FP16 merge producing **EXACTLY ONE `model.safetensors`** (`max_shard_size="100GB"`, **zero split shards**, **zero `model.safetensors.index.json`**) + copies/updates all required Base Model JSON & tokenizer files.
2. **Live GPU VRAM, GPU Load/Temp & System RAM Meters** — Continuous 1-second hardware telemetry bar across idle, training, and CPU merge phases.
3. **All Losses Visible Live** — Pure PyQt5 real-time **Train Loss & Eval Loss Curve** + full **Step-by-Step Loss History Table** (Step, Epoch, Train Loss, Eval Loss, LR, Grad Norm, VRAM) + Best Train Loss card.
4. **Full Tunable Hyperparameters** — Learning Rate, LR Scheduler (`cosine`/`linear`/`constant_with_warmup`), **Checkpoint Every N Steps**, Epochs, Max Seq Length, LoRA Rank (`r`), LoRA Alpha, LoRA Dropout, Warmup Ratio, Weight Decay, Micro Batch Size, Grad Accum, Merge Precision.
5. **Single Rolling Checkpoint + Crash / Power-Off Auto-Resume**:
   - Every **N steps**, updates/replaces the previous checkpoint so only **1 rolling checkpoint** stays on disk (no SSD bloat).
   - If your PC loses power or stops mid-run, just re-open the Studio with the same QLoRA folder: it automatically skips any half-written corrupt checkpoint, restores the latest verified checkpoint (weights + AdamW optimizer + LR scheduler + step counter + prior loss curve), and continues from the exact step!

## Quick Start (Windows)
```powershell
git pull origin main
pip install -r qlora_studio\requirements.txt
python qlora_studio\qlora_studio_pyqt5.py
```
Or double-click **`qlora_studio\run_studio.bat`**.
