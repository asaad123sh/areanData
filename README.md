# Master-Class Deep-Thinking Coding Dataset (`areanData`)

A handcrafted, compiler-verified `.jsonl` reasoning dataset engineered specifically for **QLoRA fine-tuning of 4B parameter coding models** (and permanently merging the LoRA adapter into a standalone model).

Every single example forces deep, structured pre-flight engineering thought inside `<think>...</think>` tags—auditing requirements, architectural trade-offs, edge cases, security vulnerabilities, memory/concurrency hazards, undefined behavior, and version-specific API deprecations **before** outputting clean, production-grade code.

---

## Core Language & Stack Coverage (70 Master-Class Examples · ~171K Est. Tokens)

| Domain | Examples | Core Mastery Topics Covered |
| --- | :---: | --- |
| **HTML** | 6 | Native `<dialog>` focus/backdrop/`returnValue` edge cases, accessible checkout forms (`inputmode`/`autocomplete`), LCP/CLS `<picture>` art direction, multi-level ARIA tables, zero-JS Popover + `<details name>`, JSON-LD XSS escaping & SRI |
| **CSS** | 6 | Grid `minmax(0, 1fr)` blowout fixes + Subgrid + `@container`, stacking contexts & `overflow: clip` sticky fixes, `@layer` + `light-dark()` + `:has()` zero-JS theming, 60fps compositor animations & `@starting-style`, WCAG-safe `clamp()` + RTL logical properties, Windows `forced-colors` switches |
| **JavaScript (ES2024+)** | 6 | `AbortController` race-condition & DOM XSS fixes, bounded concurrency pool with full-jitter backoff, memory-leak / `WeakMap` / non-overlapping polling fixes, Prototype Pollution–proof deep merge, Event Loop microtask starvation vs Web Workers + `Transferable`, re-entrancy-safe finite state machine |
| **Node.js (v20/v22 ESM)** | 6 | Backpressure-safe `stream/promises` `pipeline` + `StringDecoder`, hardened HTTP API (`timingSafeEqual`, strict CORS, Slowloris, K8s `SIGTERM` graceful shutdown), bounded `worker_threads` pool with crash/timeout recovery, async `scrypt` + rotating refresh tokens with replay detection, `mysql2` idempotent deadlock-safe wallet transfers, DNS-rebinding & IPv6-mapped SSRF-proof HTTP client |
| **PHP (8.3+)** | 6 | `strict_types` + native PDO prepares + Argon2id + timing-safe auth & session fixation defense, RCE/polyglot/decompression-bomb-proof GD image uploader, context-aware XSS (`javascript:` URL & `JSON_HEX_TAG`) + CSRF, constant-memory keyset-paginated CLI migrator with `pcntl`, `readonly` Value Objects & Backed Enums, flash-sale TOCTOU & deadlock-safe checkout |
| **MySQL (8.0 / 8.4)** | 6 | ESR composite covering indexes + SARGable rewrites + keyset cursor pagination, InnoDB Gap-Lock / Insert-Intention deadlock diagnosis (`READ COMMITTED` & natural PK), multi-tenant `DECIMAL` + `utf8mb4` + UUIDv7 `BINARY(16)` + `ALGORITHM=INSTANT` schema, cycle-safe recursive CTEs + `ROWS` vs `RANGE` window-frame bugs, `FOR UPDATE SKIP LOCKED` fenced job queue, `NOT IN` + `NULL` three-valued logic & implicit coercion traps |
| **Python (3.11+)** | 6 | `asyncio.TaskGroup` + `Semaphore` + `CancelledError` & backoff hygiene, mutable defaults / late-binding closures / `Decimal` / shallow-copy bug hunt, constant-RAM 20GB JSONL streaming analyzer (`heapq` + Welford + histograms), async LRU+TTL cache with single-flight stampede protection & `time.monotonic()`, deadlock-free `spawn` `ProcessPoolExecutor` chunking, command-injection + prefix-bypass path traversal + symlink escape hardening |
| **C++ (C++20)** | 6 | Thread-safe bounded MPMC queue with graceful `close()` draining, UB & lifetime audit (virtual dtor, dangling `string_view`, signed overflow UB, iterator invalidation), aligned C++20 `ScratchArena` with `std::align` & `requires std::is_trivially_destructible_v`, lock-free SPSC ring buffer (`acquire`/`release` + cache-line padding), RAII `UniqueFd` with `noexcept` move & `O_CLOEXEC`, cache-friendly SIMD SoA particle system |
| **C (ISO C17)** | 6 | Overflow-safe dynamic `StrBuf` (`realloc` safety, `va_copy`, NUL invariants), CVE-hardened network packet parser (endianness, integer underflow, strict aliasing), `pthreads` thread pool with partial-init rollback, O(1) LRU cache with sentinel nodes & victim recycling, crash-safe POSIX `atomic_write_file` (`EINTR`, partial writes, file + dir `fsync`), O(1) Slab allocator with unsigned bitset double-free detection |
| **C# (.NET 8/9)** | 6 | Fixing `.Result` deadlocks, `async void`, & `Task.WhenAll` exception loss, `System.Threading.Channels` backpressure pipeline with graceful `StopAsync` drain, zero-alloc `ReadOnlySpan<char>` + `SearchValues<char>` + `ArrayPool<T>` parser, EF Core `AsSplitQuery` / `AsNoTracking` / `IDbContextFactory` / optimistic concurrency, `SocketsHttpHandler.PooledConnectionLifetime` + `IAsyncDisposable`, `TimeProvider`-testable thread-safe Token Bucket rate limiter |
| **C# for Unity 6000 (Unity 6)** | 8 | Full Unity 2022 → Unity 6000 migration (`linearVelocity`, `FindAnyObjectByType`, `Awaitable`, Input System), zero-GC 3D `Rigidbody` controller (`PhysicsMaterial`, coyote/jump buffer, slope projection), `Awaitable.BackgroundThreadAsync()` / `MainThreadAsync()` + `destroyCancellationToken`, zero-GC `ObjectPool<T>` + `MaterialPropertyBlock` + `_BaseColor`, Unity 6 URP 17 **RenderGraph** (`RecordRenderGraph`, `AddBlitPass`, `requiresIntermediateTexture`), Burst + `IJobParallelForTransform` + `NativeArray` disposal safety, `0 B/frame` HUD profiler audit (`TMP_Text.SetText`, Unity `== null` vs `?.` trap), Disable Domain Reload safety (`SubsystemRegistration`, immutable SO configs, reverse-iterated SO Event Channels) |
| **Cross-Stack & FFI** | 2 | End-to-end HTML + CSS + JS + Node.js + MySQL idempotent bookmark flow; C++20 `extern "C"` ABI ↔ Unity 6 C# P/Invoke + `SafeHandle` |

---

## Generated `.jsonl` Files in `dataset/`

All files are generated deterministically by `scripts/build_dataset.py` and verified by `scripts/validate_dataset.py`:

- **`dataset/master_coding_think_train.jsonl`** *(58 examples)* — Primary QLoRA training split (`messages` + `metadata`).
- **`dataset/master_coding_think_eval.jsonl`** *(12 examples)* — Stratified held-out validation split (1 example per domain + cross-stack) to monitor overfitting during QLoRA training.
- **`dataset/master_coding_think_full.jsonl`** *(70 examples)* — Complete dataset (`messages` + `metadata`).
- **`dataset/master_coding_think_openai_pure.jsonl`** *(70 examples)* — Strict OpenAI `{"messages": [...]}` format with no extra top-level keys.
- **`dataset/master_coding_think_sharegpt.jsonl`** *(70 examples)* — ShareGPT `{"conversations": [...]}` format for Axolotl / LLaMA-Factory.
- **`dataset/master_coding_think_reasoning_split.jsonl`** *(70 examples)* — Split `reasoning_content` + `content` format for DeepSeek-R1 / Qwen3 thinking templates.
- **`dataset/DATASET_STATS.json`** — Exact domain counts, length distributions, and sequence-length statistics (`max ~3,632 tokens` → fits cleanly inside `max_seq_length = 4096` with **zero truncation**).

---

## Automated Quality & Compiler Verification

Every build runs `scripts/validate_dataset.py`, which checks:
- Valid UTF-8 JSONL across all 6 `.jsonl` files (zero NUL/CR artifacts, zero duplicates).
- Strict single `<think>\n...\n</think>\n\n...` formatting and balanced code fences.
- **Real syntax & strict compiler verification** on answer code blocks:
  - Python blocks parsed via `ast.parse()`
  - JavaScript & Node.js blocks verified via `node --check`
  - C17 blocks compiled via `gcc -std=c17 -Wall -Wextra -Wpedantic -Werror -pthread -fsyntax-only`
  - C++20 blocks compiled via `g++ -std=c++20 -Wall -Wextra -Wpedantic -Werror -fsyntax-only`

```bash
python3 scripts/build_dataset.py
python3 scripts/validate_dataset.py
```

---

## Fine-Tuning a 4B Model with QLoRA & Permanently Merging Weights

### Recommended 4B Hyperparameters
- **Base models**: `Qwen/Qwen3-4B`, `Qwen/Qwen3-4B-Thinking-2507`, `google/gemma-3-4b-it`, `microsoft/Phi-4-mini-instruct`, or any 3B–4B causal LLM supporting chat templates.
- **Sequence length**: `max_seq_length = 4096` (covers 100% of examples without cutting off answers).
- **QLoRA rank**: `r = 32`, `lora_alpha = 64`, `lora_dropout = 0.05`, targeting all attention + MLP projections (`q_proj, k_proj, v_proj, o_proj, gate_proj, up_proj, down_proj`).
- **Learning rate & epochs**: `1.5e-4` cosine schedule, 3 epochs (watch `eval_loss` on `master_coding_think_eval.jsonl` to stop before overfitting).

### Run Training + Clean Permanent Merge
> **Important**: Never call `merge_and_unload()` directly on a 4-bit BitsAndBytes quantized model—that degrades weight precision. `scripts/train_qlora_and_merge.py` trains in 4-bit NF4, saves the LoRA adapter, frees VRAM, reloads the clean BF16/FP16 base model on CPU, merges permanently with `merge_and_unload()`, and writes a standalone model directory ready for vLLM, Ollama, or GGUF conversion.

```bash
pip install "torch>=2.3" "transformers>=4.46" "peft>=0.13" "trl>=0.12" "bitsandbytes>=0.44" "datasets>=3.0" "accelerate>=1.0"

python3 scripts/train_qlora_and_merge.py \
  --base-model Qwen/Qwen3-4B \
  --train-file dataset/master_coding_think_train.jsonl \
  --eval-file dataset/master_coding_think_eval.jsonl \
  --adapter-dir outputs/qlora-adapter \
  --merged-dir outputs/master-coder-4b-merged
```

### Convert Formats Anytime
```bash
python3 scripts/convert_format.py \
  --input dataset/master_coding_think_full.jsonl \
  --output /tmp/alpaca.jsonl \
  --format alpaca
```
