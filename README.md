# Master Coding `<think>` Dataset v3 — 4B QLoRA & Full BF16 Weight-Merge Edition

A production-engineered, compiler-verified, calibrated Chain-of-Thought (`<think>...</think>`) `.jsonl` fine-tuning corpus built specifically for **4B-parameter coding models** (QLoRA NF4 training + permanent BF16/FP16 `merge_and_unload()` weight fusion).

Every single example is hand-authored with zero synthetic boilerplate, balanced across **11 programming languages & ecosystems**, **full end-to-end game engineering (including Unity 6000 / Unity 6)**, **full-stack website creation**, **anti-hallucination fact-checking**, and **multi-turn autonomous coding-agent & parallel sub-agent tool-use loops**.

---

## Verified Dataset Snapshot (`v3`)

| Metric | Verified Value |
| :--- | :--- |
| **Total Examples** | **568** (`525` train / `43` stratified eval) |
| **Total Estimated Tokens** | **~539,299 tokens** (~949 avg / 4,744 max) |
| **Recommended `max_seq_length`** | **`6144`** (fits 100% of examples with zero truncation) |
| **Multi-Turn Agent Trajectories** | **35 full trajectories** (**142 verified JSON `<tool_call>` calls**) |
| **Real Compiler-Verified Code Blocks** | **319 blocks** (`Python 3.11`: 104, `JS/Node v22`: 115, `gcc -std=c17 -Werror`: 49, `g++ -std=c++20 -Werror`: 51) |
| **Runtime Unit-Tested Curriculum** | **140+ live runtime tests** (`60` Python 3.11 + `40` Node.js v22 + `20` C17 binaries + `20` C++20 binaries + `60` algo suites) |
| **Calibrated `<think>` Distribution** | **`concise`**: 145 (25.5%) · **`medium`**: 294 (51.8%) · **`deep`**: 94 (16.5%) · **`multi_turn`**: 35 (6.2%) |
| **Primary Dataset Size** | `2.34 MB` (`master_coding_think_full.jsonl`, zero NUL/CR bytes, UTF-8 LF) |

---

## Language, Systems & Agent Coverage

1. **HTML5** (`33+` core + full website + agent tasks): WAI-ARIA tabs/combobox/tables, `<dialog>`, Popover API, `<details name>`, `<picture>` AVIF/WebP LCP, `inert`, `sandbox` security, SEO/OpenGraph/JSON-LD, forms & OTP.
2. **CSS3** (`33+` core + full website + agent tasks): Container Queries, `@layer`, `subgrid`, Scroll-Driven Animations, `color-mix(in oklch, ...)`, `:has()` + `:user-invalid`, `100dvh` + safe-area insets, sticky tables, RTL logical properties, `@media print`, `tabular-nums`, GPU-only animations.
3. **JavaScript (ES2024)** (`61+` core + full games + algorithms): `toSorted`, Prototype Pollution defense, `AbortController`, `SingleFlight`, `CircuitBreaker`, `LruCache`, `PrefixTrie`, `MinHeap`, RFC 4180 CSV parser, XSS-safe `html` tagged template, fixed-timestep game loop, Canvas 2D Snake/Tetris/Space Shooter.
4. **Node.js 22 (ESM)** (`25+` core + backend + multiplayer): `node:crypto` HMAC/`timingSafeEqual`, AES-256-GCM, async `scrypt`, HS256 JWT (pinning `alg`), NDJSON `Transform` backpressure streams, bounded JSON readers (`413`), CORS/ETag/304, `/healthz` vs `/readyz` draining, authoritative multiplayer game room.
5. **PHP 8.3 (`strict_types=1`)** (`33+` core + SaaS + security): Native PDO (`ATTR_EMULATE_PREPARES => false`), HMAC webhook replay protection, CSV formula-injection defense, `Money` value object with penny-exact allocation, transactional outbox, atomic MySQL rate limiter, multi-tenant IDOR scoping, `pcntl` graceful CLI workers, RBAC, audit logging.
6. **MySQL 8.0 / 8.4 (InnoDB)** (`33+` core + SaaS + tuning): Sargable ranges, `NOT EXISTS` vs `NULL`, `utf8mb4_0900_ai_ci`, `O(log N)` keyset pagination, `FOR UPDATE SKIP LOCKED` job queues, `BINARY(16)` UUIDv7, `ROW_NUMBER()` top-N & gaps-and-islands streaks, `RANGE INTERVAL` rolling averages, `AS new` upserts, virtual JSON indexes, zero-downtime `ALGORITHM=INSTANT` expand-contract migrations.
7. **Python 3.11+** (`98+` core + algorithms + security + async): `asyncio.TaskGroup` bounded concurrency, `asyncio.timeout`, deadlock-free lock ordering, `SpatialHash2D`, `WeightedTable`, `TTLLRUCache`, `SlidingWindowLimiter`, Zip Slip/Bomb defense, SSRF `ipv4_mapped` guard, ReDoS prevention, iterative Kosaraju SCC / Kruskal MST / Quickselect / K-way merge / BSP roguelike dungeon.
8. **ISO C17 (`-Wall -Wextra -Wpedantic -Werror`)** (`48+` core + systems): Overflow-safe `checked_add_i64` / `checked_mul_size`, constant-time `ct_memeq`, strict-aliasing-safe big-endian codecs, LEB128 varint, `ByteRing`, compact `uint64_t` bitset, FNV-1a, SplitMix64, CRC-16/CCITT-FALSE, strict RFC 3629 UTF-8 validator, Q16.16 fixed-point, arena/slab/memory pools, ASan/UBSan bug hunts.
9. **C++20 (`-Wall -Wextra -Wpedantic -Werror`)** (`48+` core + engine): `std::span`, `std::string_view` lifetime safety, `std::erase_if`, `ScopeGuard` RAII, `std::variant`/`Overloaded`, `concepts`, transparent heterogeneous `unordered_map`, Ray-vs-AABB slab intersection, `std::scoped_lock`, `std::jthread`/`stop_token`, generational `SlotMap<T>`, `FenwickTree`, `PrefixSum2D`, `weak_ptr` observer channel, Behavior Tree AI.
10. **C# (.NET 8 / 9)** (`28+` core + backend): Bounded `Channel<T>`, zero-alloc `ReadOnlySpan<char>` parsers, `Result<T>` structs, `PeriodicTimer`, `ArrayPool<T>` safe pooling, `System.Text.Json` AOT source generation, ref-counted `AsyncKeyedLock<TKey>`, `SocketsHttpHandler`, `TimeProvider`, `IAsyncEnumerable` `[EnumeratorCancellation]`, PBKDF2-SHA512, `FrozenDictionary`, `Parallel.ForEachAsync`.
11. **C# for Unity 6000 (Unity 6)** (`40+` core + full games + agents): Native pooled `Awaitable` + `destroyCancellationToken`, `Rigidbody.linearVelocity` / `Rigidbody2D.linearVelocity`, `ObjectPool<T>`, `ScriptableObject` Event Channels, `RaycastCommand.ScheduleBatch` (`QueryParameters`), UI Toolkit runtime data binding (`[CreateProperty]`), URP `RenderGraph` (`RecordRenderGraph`) & SRP Batcher facts, Input System lifecycle, atomic `.tmp`/`.bak` Save/Load, `FindAnyObjectByType`, additive scenes, `OverlapSphereNonAlloc`, `NavMeshAgent`, NGO `NetworkVariable`, Burst `IJobParallelFor`, `Addressables`, RPG Inventory/Dialogue/Stats/Hitstop.
12. **Autonomous Multi-Turn Coding Agents, Parallel Sub-Agents & Fact-Checking** (`35` multi-turn trajectories + `22` fact-checking/anti-hallucination examples): Realistic `<think>` → `<tool_call>` → `<tool_result>` loops (`read_file`, `edit_file`, `search_code`, `run_command`, parallel `spawn_subagent` with disjoint file ownership, ASan/TSan/pytest/PHPUnit/Node/Unity test recovery, and refusing to hallucinate unverified config/APIs).

---

## Generated `.jsonl` Deliverables (`dataset/`)

All 6 synchronized training formats are generated automatically by `scripts/build_dataset.py`:

| File | Records | Format / Use Case |
| :--- | :---: | :--- |
| `dataset/master_coding_think_train.jsonl` | 525 | ChatML `messages` (`<think>...</think>`) + `metadata` — **Primary QLoRA train split** |
| `dataset/master_coding_think_eval.jsonl` | 43 | Stratified held-out validation split across all domains & multi-turn agents |
| `dataset/master_coding_think_full.jsonl` | 568 | Combined full dataset (`train + eval`) with metadata |
| `dataset/master_coding_think_openai_pure.jsonl` | 568 | Pure `{"messages": [...]}` (no metadata) for OpenAI / TRL / Unsloth / Axolotl |
| `dataset/master_coding_think_sharegpt.jsonl` | 568 | ShareGPT `conversations` format (`system` / `human` / `gpt`) for LLaMA-Factory / Axolotl |
| `dataset/master_coding_think_reasoning_split.jsonl` | 568 | Separate `reasoning_content` + `content` fields (DeepSeek-R1 / Qwen3 native reasoning style) |
| `dataset/DATASET_STATS.json` | — | Exact domain, task-type, thinking-style, character, and token statistics |

---

## Quick Start: Build, Validate, Convert & Train (4B QLoRA → Permanent BF16 Merge)

### 1. Rebuild & Run Full Compiler + Schema Validation

```bash
python3 scripts/build_dataset.py
python3 scripts/validate_dataset.py
```

`scripts/validate_dataset.py` enforces:
- JSONL integrity, unique IDs, zero train/eval leakage, exact calibrated `<think>...</think>` depth per style (`concise`, `medium`, `deep`, `multi_turn`).
- Strict JSON schema validation on all `142` `<tool_call>` blocks inside multi-turn trajectories.
- Real syntax & compiler verification via Python `ast.parse`, `node --check`, `gcc -std=c17 -Wall -Wextra -Wpedantic -Werror`, and `g++ -std=c++20 -Wall -Wextra -Wpedantic -Werror`.

### 2. Convert to Alpaca or Custom Formats

```bash
python3 scripts/convert_format.py \
  --input dataset/master_coding_think_train.jsonl \
  --output /tmp/master_coding_alpaca.jsonl \
  --format alpaca
```

### 3. Fine-Tune a 4B Coding Model with NF4 QLoRA & Permanently Merge into BF16

```bash
python3 scripts/train_qlora_and_merge.py \
  --base-model Qwen/Qwen3-4B \
  --train-file dataset/master_coding_think_train.jsonl \
  --eval-file dataset/master_coding_think_eval.jsonl \
  --output-dir ./outputs/qwen3-4b-master-coder \
  --max-seq-length 6144 \
  --epochs 4 \
  --lora-r 32 \
  --lora-alpha 64 \
  --merge-dtype bfloat16
```

This trains 4-bit NF4 QLoRA adapters across all attention + MLP projections (`q/k/v/o/gate/up/down_proj`) with cosine LR decay and assistant-only loss masking, then reloads the base model in clean BF16 and runs `PeftModel.merge_and_unload()` to export a standalone production model ready for **vLLM, Ollama, llama.cpp (GGUF), or Hugging Face**.
