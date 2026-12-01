# Universal QLoRA Studio (PyQt5) — Zero-Extra-Install Edition

Engineered to run **directly inside your existing `.venv`** with **ZERO extra installs** (no `trl` and no `datasets` required!):
- Verified compatible with **`torch 2.5.1+cu121`**, **`transformers 4.44.2`** *(and `4.51+`/`5.x`!)*, **`tokenizers 0.19.1`**, **`peft 0.19.1`**, **`bitsandbytes 0.44.1`**, **`accelerate 0.34.2`**, **`safetensors 0.4.4`**, **`PyQt5 5.15.10`**, **`psutil 5.9.8`**, and **`pynvml 13.0.1`**.

## Built-In Compatibility Bridges
- **Zero `trl` / `datasets` dependency**: Pure PyTorch `Dataset` + `transformers.Trainer` + `peft.get_peft_model` QLoRA loop.
- **Built-In `Qwen3ForCausalLM` Polyfill for `transformers 4.44.2`**: Automatically registers weight-for-weight exact Qwen3 (`q_norm`, `k_norm`, GQA, RoPE `rope_theta=5000000`, SwiGLU, tied embeddings, Flash SDPA, 4-bit NF4, gradient checkpointing) whenever `transformers < 4.51` is detected.
- **Tokenizer 5.x → 4.44.2 Bridge**: Safely loads `tokenizer.json` via `PreTrainedTokenizerFast` even if `tokenizer_config.json` came from `transformers 5.2.0` (`extra_special_tokens` list), and injects a lossless ChatML `chat_template` preserving `<think>` and `<tool_call>`.

## Run Inside Your Existing `.venv` (No `pip install` Needed!)
```powershell
git pull origin main
python qlora_studio\qlora_studio_pyqt5.py
```
