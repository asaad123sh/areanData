"""Modern C++20/23 Master-Class Deep-Thinking Examples."""

from builder.schema import CodingExample

EXAMPLES: list[CodingExample] = [
    CodingExample(
        id="cpp-001",
        domain="C++",
        task_type="architecture",
        difficulty="master",
        subtopics=["C++20", "multithreading", "condition_variable", "MPMC-queue", "move-only", "shutdown"],
        user_prompt=(
            "Implement a thread-safe, bounded, multi-producer multi-consumer (MPMC) queue in "
            "modern C++20 that supports move-only types (like `std::unique_ptr`), handles spurious "
            "wakeups properly, supports graceful `close()` draining so consumer threads never "
            "deadlock on shutdown, and avoids subtle condition-variable lost-wakeup bugs."
        ),
        thinking=r"""1. Deconstruct Concurrency & C++20 Type-Safety Requirements:
- Bounded capacity (`max_size > 0`) for backpressure: producers block when full, consumers block when empty.
- Supports move-only `T` (e.g., `std::unique_ptr<Job>`): cannot require `T` to be copyable!
- Graceful `close()`:
  - Producers blocked in `push()` immediately wake up and return `false` (queue closed).
  - Consumers blocked in `pop()` drain all remaining queued elements FIRST, and ONLY once BOTH `closed_ == true` AND `queue_.empty()` do they return `std::nullopt`!
- Zero lost wakeups, zero spurious wakeup bugs, zero deadlocks on shutdown.

2. Exhaustive C++ Concurrency & Exception-Safety Audit:
- **Trap 1: Spurious wakeups (`cv.wait(lock)` without predicate)!**
  Calling `cv.wait(lock)` without a predicate loop breaks under OS spurious wakeups and steals-before-wakeup races! Always pass a predicate lambda:
  `not_full_.wait(lock, [this] { return closed_ || queue_.size() < capacity_; });`
  `not_empty_.wait(lock, [this] { return closed_ || !queue_.empty(); });`
- **Trap 2: Calling `notify_one()` on `close()` instead of `notify_all()`!**
  If 8 producer threads and 8 consumer threads are sleeping when `close()` runs, `notify_one()` wakes only 1 thread—the other 7 hang FOREVER! `close()` MUST set `closed_ = true` **under the mutex** (CRITICAL: modifying `closed_` outside the mutex creates a **lost-wakeup race** between predicate check and `wait()`!) and call BOTH `not_empty_.notify_all()` AND `not_full_.notify_all()`!
- **Trap 3: Exception safety when moving `T` out of `queue_`!**
  In `pop()`:
  ```cpp
  T item = std::move(queue_.front());
  queue_.pop_front();
  ```
  If `T`'s move constructor throws (rare, usually `noexcept`, but possible for arbitrary `T`), moving BEFORE `pop_front()` leaves `queue_.front()` intact/valid if move throws before modifying it (and `std::optional<T> out(std::move(queue_.front())); queue_.pop_front();` ensures we only pop after constructing `out`). Even cleaner: unlock `lock.unlock()` BEFORE calling `not_full_.notify_one()` to avoid the "hurry up and wait" lock convoy where the woken thread immediately blocks trying to acquire the mutex still held by the notifier!
- **Trap 4: Invalid capacity `0`!**
  `capacity == 0` would cause producers to block forever (`queue_.size() < 0` is always false). Throw `std::invalid_argument` if `capacity == 0`.
- **Trap 5: Non-copyable, non-movable queue!**
  `std::mutex` and `std::condition_variable` are non-copyable/non-movable—explicitly `= delete` copy/move operations for clean diagnostics.
- **Trap 6: Using `std::deque<T>` vs `std::vector`!**
  `std::deque<T>` gives O(1) `emplace_back`/`pop_front` with zero iterator invalidation on ends and no need for `T` to be default-constructible (unlike a fixed `std::vector<T>(capacity)`!).
- **Trap 7: `try_push` / `try_pop` non-blocking overloads + `[[nodiscard]]`!**
  Super useful in production and clean to provide alongside blocking `push`/`pop`.

3. Compiler Check (`-std=c++20 -Wall -Wextra -Wpedantic`):
- Headers: `<condition_variable>`, `<cstddef>`, `<deque>`, `<mutex>`, `<optional>`, `<stdexcept>`, `<utility>`.
- Verify zero unused params, zero signed/unsigned comparison warnings, `noexcept` where appropriate.""",
        answer=r"""A production MPMC queue must guard against three classic condition-variable bugs: **spurious wakeups** (always pass a predicate to `wait`), **lost wakeups on shutdown** (always mutate `closed_` while holding the mutex, then call `notify_all()` on both condition variables), and **lock convoys** (unlock before calling `notify_one()`).

```cpp
#include <condition_variable>
#include <cstddef>
#include <deque>
#include <mutex>
#include <optional>
#include <stdexcept>
#include <utility>

template <typename T>
class BoundedMpmcQueue {
public:
    explicit BoundedMpmcQueue(std::size_t capacity) : capacity_(capacity) {
        if (capacity_ == 0) {
            throw std::invalid_argument("BoundedMpmcQueue capacity must be > 0");
        }
    }

    BoundedMpmcQueue(const BoundedMpmcQueue&) = delete;
    BoundedMpmcQueue& operator=(const BoundedMpmcQueue&) = delete;
    BoundedMpmcQueue(BoundedMpmcQueue&&) = delete;
    BoundedMpmcQueue& operator=(BoundedMpmcQueue&&) = delete;

    // Blocks while full. Returns false if the queue was closed before the item could be enqueued.
    [[nodiscard]] bool push(T value) {
        std::unique_lock<std::mutex> lock(mutex_);
        not_full_.wait(lock, [this] {
            return closed_ || queue_.size() < capacity_;
        });

        if (closed_) {
            return false;
        }

        queue_.push_back(std::move(value));
        // Unlock before notifying so the woken consumer does not immediately block on mutex_
        lock.unlock();
        not_empty_.notify_one();
        return true;
    }

    // Non-blocking enqueue attempt.
    [[nodiscard]] bool try_push(T value) {
        std::unique_lock<std::mutex> lock(mutex_);
        if (closed_ || queue_.size() >= capacity_) {
            return false;
        }

        queue_.push_back(std::move(value));
        lock.unlock();
        not_empty_.notify_one();
        return true;
    }

    // Blocks while empty. Drains remaining items after close(), then returns std::nullopt.
    [[nodiscard]] std::optional<T> pop() {
        std::unique_lock<std::mutex> lock(mutex_);
        not_empty_.wait(lock, [this] {
            return closed_ || !queue_.empty();
        });

        if (queue_.empty()) {
            return std::nullopt; // Queue is closed AND fully drained
        }

        std::optional<T> item(std::move(queue_.front()));
        queue_.pop_front();
        lock.unlock();
        not_full_.notify_one();
        return item;
    }

    // Non-blocking dequeue attempt.
    [[nodiscard]] std::optional<T> try_pop() {
        std::unique_lock<std::mutex> lock(mutex_);
        if (queue_.empty()) {
            return std::nullopt;
        }

        std::optional<T> item(std::move(queue_.front()));
        queue_.pop_front();
        lock.unlock();
        not_full_.notify_one();
        return item;
    }

    // Signals graceful shutdown: rejects new pushes while allowing consumers to drain remaining items.
    void close() noexcept {
        {
            // Mutate closed_ under the mutex to eliminate lost-wakeup races
            std::lock_guard<std::mutex> lock(mutex_);
            closed_ = true;
        }
        not_empty_.notify_all();
        not_full_.notify_all();
    }

    [[nodiscard]] std::size_t size() const {
        std::lock_guard<std::mutex> lock(mutex_);
        return queue_.size();
    }

private:
    const std::size_t capacity_;
    mutable std::mutex mutex_;
    std::condition_variable not_empty_;
    std::condition_variable not_full_;
    std::deque<T> queue_;
    bool closed_ = false;
};
```

### Key Safeguards
- **Move-only friendly**: Works seamlessly with `std::unique_ptr<T>` and non-default-constructible types (`std::deque` never pre-constructs empty `T` slots).
- **Zero shutdown deadlocks**: `close()` sets `closed_` under `mutex_` and broadcasts `notify_all()` to both producers and consumers.
- **Drain semantics**: Consumers process every item pushed prior to `close()` before observing `std::nullopt`.""",
    ),
    CodingExample(
        id="cpp-002",
        domain="C++",
        task_type="bug_hunt",
        difficulty="master",
        subtopics=["undefined-behavior", "string_view", "iterator-invalidation", "virtual-destructor", "signed-overflow"],
        user_prompt=(
            "This C++20 code compiles with zero errors under default flags, works in Debug mode, "
            "and randomly crashes or corrupts memory in `-O2` Release mode. Find EVERY single "
            "Undefined Behavior (UB) and lifetime bug and provide the clean C++20 fix:\n\n"
            "```cpp\n"
            "#include <iostream>\n"
            "#include <memory>\n"
            "#include <string>\n"
            "#include <string_view>\n"
            "#include <vector>\n"
            "\n"
            "struct Base {\n"
            "    ~Base() = default;\n"
            "    virtual void run() = 0;\n"
            "};\n"
            "struct Derived : Base {\n"
            "    std::string payload = \"important\";\n"
            "    void run() override {}\n"
            "};\n"
            "\n"
            "std::string_view make_greeting(std::string_view name) {\n"
            "    return std::string(\"Hello, \") + std::string(name);\n"
            "}\n"
            "\n"
            "bool will_overflow(int a, int b) {\n"
            "    return (a + b) < a;\n"
            "}\n"
            "\n"
            "void duplicate_matches(std::vector<int>& v, int target) {\n"
            "    for (const int& x : v) {\n"
            "        if (x == target) v.push_back(x);\n"
            "    }\n"
            "}\n"
            "```"
        ),
        thinking=r"""1. Hunt Down ALL 4 Distinct C++ Undefined Behavior Bugs (Why `-O2` Destroys Them!):

- **UB #1: Missing `virtual` Destructor on Polymorphic `Base`!**
  `struct Base { ~Base() = default; virtual void run() = 0; };`
  Deleting a `Derived` through a `std::unique_ptr<Base>` or `Base*` when `~Base()` is non-virtual is **Undefined Behavior** (`[expr.delete]/3`)! In practice, `Derived::~Derived()` never runs, leaking `Derived::payload` (and heap allocators can corrupt metadata if sizes/offsets differ!).
  Fix: `virtual ~Base() = default;` (and remember Rule of Five: declaring a virtual destructor suppresses implicit move operations, so either explicitly default/delete copy & move or make `Base` non-copyable!).

- **UB #2: Dangling `std::string_view` Returned from Temporary `std::string`!**
  `std::string_view make_greeting(std::string_view name) { return std::string("Hello, ") + std::string(name); }`
  The concatenated temporary `std::string` is **destroyed at the semicolon when `make_greeting` returns**! The returned `std::string_view` holds a **dangling pointer into freed stack/heap memory** -> Use-After-Free UB! (In Debug mode, small-string buffer stack memory sometimes happens not to be overwritten immediately, hiding the bug until `-O2` reuses the stack frame!)
  Fix: Return an owning **`std::string`** (`std::string make_greeting(std::string_view name)`), reserving capacity upfront (`out.reserve(7 + name.size())`) to avoid extra allocations!

- **UB #3: Signed Integer Overflow UB in `will_overflow(int a, int b)`!**
  `return (a + b) < a;`
  In C and C++, **signed integer overflow is Undefined Behavior**!
  Under `-O2`, GCC/Clang legally assume signed overflow NEVER happens! So for `b >= 0`, the optimizer proves `(a + b) < a` is ALWAYS `false` and **COMPLETELY DELETES THE CHECK**, compiling `will_overflow` down to `return b < 0;`!!
  Fix: Check BEFORE adding using `std::numeric_limits<int>::max()` / `min()` (handling BOTH positive overflow AND negative underflow!):
  - If `b > 0 && a > std::numeric_limits<int>::max() - b` -> overflow!
  - If `b < 0 && a < std::numeric_limits<int>::min() - b` -> underflow!
  (Zero UB, works for every combination of positive and negative `int`s including `INT_MIN` and `INT_MAX`!)

- **UB #4: Iterator & Reference Invalidation During Range-Based `for` Loop!**
  ```cpp
  for (const int& x : v) {
      if (x == target) v.push_back(x);
  }
  ```
  Two bugs at once:
  1. `v.push_back(x)` can reallocate `v`'s internal buffer, **immediately invalidating** the hidden begin/end iterators of the range-based `for` loop AND invalidating the reference `x` itself -> Use-After-Free crash!
  2. Even if `v.reserve(...)` prevented reallocation, appending `target` to the end while iterating to `v.end()` would loop **infinitely** if `end()` were re-evaluated (or invalidate the cached `end` iterator on reallocation)!
  Fix: Snapshot the original size (`const std::size_t original_size = v.size();`), optionally count matches and `v.reserve(original_size + match_count)`, and iterate by **index** `for (std::size_t i = 0; i < original_size; ++i)` (copying value `int val = v[i];` before `push_back` so even without reserve, `push_back(val)` never aliases invalidated element memory!).
  WAIT A SECOND! Catch that extra subtle C++ bug too: `v.push_back(v[i])` is actually allowed by the C++ standard (vector must handle self-aliasing in `push_back`), EXCEPT doing `const int val = v[i]; v.push_back(val);` + `reserve` upfront makes it both faster (single allocation!) and 100% immune to any aliasing hazard!

2. Verify Clean C++20 Compilation (`-std=c++20 -Wall -Wextra -Wpedantic`):
- Check all headers: `<algorithm>`, `<cstddef>`, `<limits>`, `<memory>`, `<string>`, `<string_view>`, `<vector>`.
- Verify `Base` has `virtual ~Base() = default;` and clean special member declarations.
- Verify `will_add_overflow(int a, int b)` handles both positive overflow and negative underflow cleanly.""",
        answer=r"""Every single function in the snippet invokes **Undefined Behavior (UB)**—which is why Debug builds appear to work while `-O2` optimizations expose crashes and deleted checks:

1. **Non-virtual destructor in polymorphic `Base`**: Deleting a `Derived` object through a `Base*` or `std::unique_ptr<Base>` without `virtual ~Base()` is UB (`Derived::payload` leaks or corrupts the heap).
2. **Dangling `std::string_view`**: `make_greeting` returns a view pointing to a temporary `std::string` destroyed upon function exit (Use-After-Free).
3. **Signed integer overflow UB (`(a + b) < a`)**: Because signed overflow is UB in C++, `-O2` optimizers assume it never occurs and optimize the overflow check away completely!
4. **Iterator & reference invalidation**: Calling `v.push_back(x)` inside a range-based `for` loop over `v` reallocates the vector buffer, invalidating both the loop iterators and the reference `x`.

### UB-Free Modern C++20 Rewrite
```cpp
#include <algorithm>
#include <cstddef>
#include <limits>
#include <memory>
#include <string>
#include <string_view>
#include <vector>

struct Base {
    Base() = default;
    // Polymorphic base classes MUST have a public virtual (or protected non-virtual) destructor
    virtual ~Base() = default;

    // Prevent object slicing through Base
    Base(const Base&) = delete;
    Base& operator=(const Base&) = delete;
    Base(Base&&) = delete;
    Base& operator=(Base&&) = delete;

    virtual void run() = 0;
};

struct Derived final : Base {
    std::string payload = "important";
    void run() override {}
};

// Return an owning std::string (never a std::string_view to a local temporary)
[[nodiscard]] std::string make_greeting(std::string_view name) {
    constexpr std::string_view kPrefix = "Hello, ";
    std::string result;
    result.reserve(kPrefix.size() + name.size());
    result.append(kPrefix);
    result.append(name);
    return result;
}

// Check bounds BEFORE performing signed addition (handles both overflow and underflow with zero UB)
[[nodiscard]] constexpr bool will_add_overflow(int a, int b) noexcept {
    if (b > 0 && a > std::numeric_limits<int>::max() - b) {
        return true;
    }
    if (b < 0 && a < std::numeric_limits<int>::min() - b) {
        return true;
    }
    return false;
}

// Pre-reserve and iterate over the original index range to eliminate iterator/reference invalidation
void duplicate_matches(std::vector<int>& v, int target) {
    const std::size_t original_size = v.size();
    const auto matches = static_cast<std::size_t>(std::count(v.begin(), v.end(), target));
    if (matches == 0) {
        return;
    }

    v.reserve(original_size + matches);
    for (std::size_t i = 0; i < original_size; ++i) {
        if (v[i] == target) {
            v.push_back(target);
        }
    }
}
```

### Verification Tip
Always run C++ test suites under **`-fsanitize=address,undefined -fno-omit-frame-pointer`** (ASan + UBSan) in CI: both the dangling `string_view`, vector reallocation UAF, and signed integer overflow are caught immediately on the first run.""",
    ),
    CodingExample(
        id="cpp-003",
        domain="C++",
        task_type="feature_engineering",
        difficulty="master",
        subtopics=["C++20", "arena-allocator", "std::align", "concepts", "placement-new", "memory-alignment"],
        user_prompt=(
            "Implement a fast, alignment-safe fixed-buffer Bump/Arena Allocator in C++20 for "
            "per-frame scratch allocations. It must enforce proper `alignof(T)` alignment using "
            "`std::align`, prevent pointer/size overflow UB, constrain `create<T>()` with C++20 "
            "concepts so non-trivially-destructible types cannot silently leak resources on "
            "`reset()`, and support safe object creation via placement `new`."
        ),
        thinking=r"""1. Deconstruct All Low-Level C++20 Memory & Lifetime Traps:
- **Trap 1: Misaligned allocations (Undefined Behavior on strict architectures & SIMD crashes!)**
  Suppose caller allocates a `char` (1 byte) then allocates a `double` (align 8) or `alignas(32)` SIMD struct!
  Without aligning the bump pointer up to `alignof(T)`, placement `new` constructs `T` at a misaligned address -> immediate UB / SIGBUS / AVX crash!
  Fix: Use **`std::align(alignment, size, ptr, space)`**! `std::align` computes the exact aligned pointer, adjusts `space` down by the padding bytes, and returns `nullptr` cleanly if it doesn't fit—zero hand-rolled uintptr_t overflow bugs!
- **Trap 2: Silent destructor leaks on `reset()`!**
  A bump arena resets in O(1) by moving `offset_ = 0` WITHOUT calling destructors!
  If a caller allocates `arena.create<std::string>("hello")` or `arena.create<std::vector<int>>()` and then calls `arena.reset()`, `~std::string()` NEVER runs -> **massive heap memory leak!**
  Fix: Constrain `create<T>()` and `allocate_array<T>()` with a C++20 `requires` clause:
  `requires std::is_trivially_destructible_v<T>`!
  Now attempting `arena.create<std::string>()` fails at **compile time** with a crystal-clear concept diagnostic! (And if you ever want non-trivial types, explain you'd need a separate destructor-node linked list—keeping this scratch arena zero-overhead and 100% leak-proof!)
- **Trap 3: Integer overflow in `allocate_array<T>(count)`!**
  If caller passes `count = SIZE_MAX`, computing `count * sizeof(T)` wraps around to a tiny number -> buffer overflow!
  Fix: Check `if (count > std::numeric_limits<std::size_t>::max() / sizeof(T)) return std::span<T>{};` BEFORE multiplying!
- **Trap 4: Invalid alignment parameter in raw `allocate(size, alignment)`!**
  `std::align` has UB if `alignment` is NOT a power of two (`alignment == 0` or `alignment == 3`)!
  Fix: Check `if (!std::has_single_bit(alignment)) return nullptr;` using C++20 `<bit>`!
- **Trap 5: Backing buffer alignment!**
  Using `std::unique_ptr<std::byte[]>` (from `new std::byte[capacity]`): `operator new[]` guarantees at least `__STDCPP_DEFAULT_NEW_ALIGNMENT__` (typically 16 bytes on 64-bit). Because `std::align` aligns *within* the buffer, even over-aligned types (`alignas(64)`) are aligned cleanly as long as `capacity` has enough room for the padding!
- **Trap 6: Exception safety inside `create<T>(args...)`!**
  If `T`'s constructor throws an exception during placement `new (mem) T(std::forward<Args>(args)...)`, the bump pointer has already advanced (or we roll back `offset_` on throw!). Rolling back `offset_ = saved_offset` in a `catch (...)` block gives **strong exception safety**!
- **Trap 7: Zero-size allocation edge case!**
  What if `allocate(0, alignment)` or `allocate_array<T>(0)` is called? Handle cleanly (return valid empty span / non-failing behavior without UB!).

2. Compiler Verification (`-std=c++20 -Wall -Wextra -Wpedantic`):
- Headers: `<bit>`, `<cstddef>`, `<limits>`, `<memory>`, `<new>`, `<span>`, `<stdexcept>`, `<type_traits>`, `<utility>`.
- Check pointer arithmetic: convert `void*` back via `static_cast<std::byte*>(ptr)`, compute `offset_ = static_cast<std::size_t>(aligned_byte_ptr - buffer_.get()) + size`.
- Check `std::has_single_bit(alignment)` (C++20 `<bit>`).
- Check `std::construct_at` (C++20 `<memory>` — cleaner and `constexpr`-friendly replacement for raw placement `new`!).""",
        answer=r"""A fast scratch arena resets in O(1) without calling destructors, so the two most important C++20 safeguards are: (1) constraining object allocation with `std::is_trivially_destructible_v<T>` so resource-owning types like `std::string` fail at **compile time** instead of silently leaking, and (2) using `std::align` + `std::has_single_bit` + overflow checks to guarantee alignment and memory safety.

```cpp
#include <bit>
#include <cstddef>
#include <limits>
#include <memory>
#include <new>
#include <span>
#include <stdexcept>
#include <type_traits>
#include <utility>

class ScratchArena {
public:
    explicit ScratchArena(std::size_t capacity_bytes)
        : buffer_(std::make_unique<std::byte[]>(capacity_bytes)),
          capacity_(capacity_bytes) {
        if (capacity_bytes == 0) {
            throw std::invalid_argument("ScratchArena capacity must be > 0");
        }
    }

    ScratchArena(const ScratchArena&) = delete;
    ScratchArena& operator=(const ScratchArena&) = delete;
    ScratchArena(ScratchArena&&) noexcept = default;
    ScratchArena& operator=(ScratchArena&&) noexcept = default;

    [[nodiscard]] void* allocate(std::size_t size, std::size_t alignment = alignof(std::max_align_t)) noexcept {
        // std::align requires alignment to be a non-zero power of two
        if (!std::has_single_bit(alignment)) {
            return nullptr;
        }
        if (size == 0) {
            size = 1;
        }

        std::size_t remaining = capacity_ - offset_;
        void* current = buffer_.get() + offset_;

        void* aligned = std::align(alignment, size, current, remaining);
        if (aligned == nullptr) {
            return nullptr; // Out of arena space
        }

        auto* aligned_bytes = static_cast<std::byte*>(aligned);
        offset_ = static_cast<std::size_t>(aligned_bytes - buffer_.get()) + size;
        return aligned;
    }

    // Concept prevents silently leaking non-trivial resources (std::string, std::vector, etc.) on reset()
    template <typename T, typename... Args>
        requires std::is_trivially_destructible_v<T> && std::constructible_from<T, Args...>
    [[nodiscard]] T* create(Args&&... args) {
        const std::size_t checkpoint = offset_;
        void* mem = allocate(sizeof(T), alignof(T));
        if (mem == nullptr) {
            return nullptr;
        }

        try {
            return std::construct_at(static_cast<T*>(mem), std::forward<Args>(args)...);
        } catch (...) {
            // Strong exception safety: roll back arena pointer if T's constructor throws
            offset_ = checkpoint;
            throw;
        }
    }

    // Allocates and default-constructs a contiguous array of trivially destructible objects
    template <typename T>
        requires std::is_trivially_destructible_v<T> && std::default_initializable<T>
    [[nodiscard]] std::span<T> allocate_array(std::size_t count) {
        if (count == 0) {
            return {};
        }
        // Guard against size_t multiplication wraparound
        if (count > std::numeric_limits<std::size_t>::max() / sizeof(T)) {
            return {};
        }

        const std::size_t total_bytes = count * sizeof(T);
        const std::size_t checkpoint = offset_;
        void* mem = allocate(total_bytes, alignof(T));
        if (mem == nullptr) {
            return {};
        }

        T* first = static_cast<T*>(mem);
        try {
            std::uninitialized_value_construct_n(first, count);
        } catch (...) {
            offset_ = checkpoint;
            throw;
        }
        return std::span<T>(first, count);
    }

    // O(1) frame reset (safe because all created objects are trivially destructible)
    void reset() noexcept {
        offset_ = 0;
    }

    [[nodiscard]] std::size_t used_bytes() const noexcept { return offset_; }
    [[nodiscard]] std::size_t capacity_bytes() const noexcept { return capacity_; }

private:
    std::unique_ptr<std::byte[]> buffer_;
    std::size_t capacity_ = 0;
    std::size_t offset_ = 0;
};
```

### Safeguards Verified
- **Compile-time leak prevention**: `requires std::is_trivially_destructible_v<T>` rejects types with non-trivial destructors at compile time.
- **Strict alignment & over-aligned types**: `std::has_single_bit` + `std::align` safely supports everything up to cache-line/SIMD alignments (`alignas(64)`).
- **Strong exception safety**: Constructor exceptions roll back `offset_` cleanly so failed allocations waste zero arena bytes.""",
    ),
    CodingExample(
        id="cpp-004",
        domain="C++",
        task_type="optimization",
        difficulty="master",
        subtopics=["lock-free", "SPSC", "std::atomic", "memory-ordering", "false-sharing", "C++20"],
        user_prompt=(
            "Implement a wait-free, single-producer single-consumer (SPSC) lock-free ring buffer "
            "in C++20 for ultra-low-latency audio/telemetry streaming. Explain the exact "
            "`std::memory_order` semantics required (`relaxed`, `acquire`, `release`), prevent "
            "CPU cache-line false sharing between producer and consumer indices, and avoid "
            "capacity/wraparound off-by-one bugs."
        ),
        thinking=r"""1. Deconstruct Lock-Free SPSC Memory-Model & Microarchitecture Requirements:
- **Exact contract**: Strictly ONE producer thread calls `try_push`, strictly ONE consumer thread calls `try_pop`. (NOT MPMC!)
- **Capacity & Index Scheme**:
  - Require `Capacity` (number of usable slots) to be a **power of two** (`std::has_single_bit(Capacity)`) — wait: compare the two classic SPSC designs:
    - Design A (1 wasted slot): `head == tail` is empty, `(tail + 1) % N == head` is full. Usable capacity = `N - 1`.
    - Design B (Monotonic unsigned `size_t` counters, zero wasted slots!):
      - `write_idx_` and `read_idx_` are monotonically increasing `std::size_t` counters (never manually modulo'd; wrapped naturally modulo $2^{64}$!).
      - Slot index is `idx & (Capacity - 1)` (requires `Capacity` power of two, and since $2^{64}$ is a multiple of every power-of-two `Capacity`, unsigned wrap-around of `std::size_t` after $2^{64}$ pushes is 100% exact and UB-free!).
      - `size = write_idx - read_idx`: empty when `write_idx == read_idx`; full when `(write_idx - read_idx) == Capacity`!
      - Clean, zero wasted slot, works even for `Capacity == 1`!
- **False Sharing Prevention**:
  - If `write_idx_` and `read_idx_` sit in the **same 64-byte CPU cache line**, every producer increment invalidates the consumer's cache line across cores (cache-line ping-ponging -> 5–10x throughput collapse!).
  - Fix: Put `alignas(kCacheLineSize)` on BOTH `write_idx_` and `read_idx_` (and cached shadow indices `cached_read_` / `cached_write_`!) where `kCacheLineSize = 64` (note: `std::hardware_destructive_interference_size` triggers ABI warnings on GCC `-Winterference-size` unless carefully suppressed or defaulted to 64; using `constexpr std::size_t kCacheLineSize = 64;` compiles cleanly everywhere with zero `-Winterference-size` warnings!).
  - **BONUS PRO OPTIMIZATION**: Keep a producer-local `cached_read_` and consumer-local `cached_write_` on each side's own cache line! The producer only performs an atomic `acquire` load of `read_idx_` when its local `write_idx_ - cached_read_ == Capacity`! That cuts cross-core cache traffic dramatically!
- **Exact `std::memory_order` Proof (ZERO data races on ARM64 / Apple Silicon / POWER, not just x86!)**:
  Why is `memory_order_relaxed` on everything BROKEN on ARM64?
  - In `try_push(item)`:
    1. Producer reads its OWN `write_idx_` with **`memory_order_relaxed`** (only the producer writes `write_idx_`, so no cross-thread synchronization needed!).
    2. Producer checks space against `read_idx_.load(std::memory_order_acquire)`:
       - **Why `acquire`?** Synchronizes-with consumer's `read_idx_.store(..., std::memory_order_release)` so the consumer's prior read/destruction of `slots_[slot]` **happens-before** the producer overwrites `slots_[slot]`! Without `acquire`, the producer could overwrite a slot while the consumer is still reading it on weakly-ordered CPUs (ARM64)!
    3. Producer writes `slots_[w & kMask] = std::move(item)`.
    4. Producer publishes `write_idx_.store(w + 1, std::memory_order_release)`:
       - **Why `release`?** Guarantees the write to `slots_[w & kMask]` is visible BEFORE `write_idx_` advances!
  - In `try_pop(out)`:
    1. Consumer reads its OWN `read_idx_` with **`memory_order_relaxed`**.
    2. Consumer checks availability against `write_idx_.load(std::memory_order_acquire)`:
       - **Why `acquire`?** Synchronizes-with producer's `write_idx_.store(..., std::memory_order_release)` so the producer's write to `slots_[r & kMask]` **happens-before** the consumer reads it!
    3. Consumer moves out `out = std::move(slots_[r & kMask])`.
    4. Consumer publishes `read_idx_.store(r + 1, std::memory_order_release)`:
       - **Why `release`?** Guarantees the consumer finished reading `slots_[r & kMask]` BEFORE signaling to the producer that the slot is free to overwrite!
- **Check Object Lifetime & Type Constraints**:
  - For simplicity and zero exception-hazard during lock-free reads/writes, constrain `T` with `requires std::is_nothrow_move_assignable_v<T> && std::is_default_constructible_v<T>` (or use `std::aligned_storage`/byte slots + `construct_at`/`destroy_at` for non-default-constructible types; wait: byte storage with `alignas(T) std::byte storage_[sizeof(T)]` + `std::construct_at` + `std::destroy_at` + `std::launder` + destructor draining remaining elements handles even non-default-constructible move-only types cleanly AND doesn't default-construct `Capacity` dummy objects!).
  - Let's double check `std::construct_at` + `std::destroy_at` in `SpscRingBuffer`:
    - In `try_push`: `std::construct_at(slot_ptr(w & kMask), std::move(value));` (if `noexcept`, zero throw!)
    - In `try_pop`: `T* ptr = std::launder(slot_ptr(r & kMask)); out = std::move(*ptr); std::destroy_at(ptr);` (or return `std::optional<T>` constructed directly from `std::move(*ptr)` then `std::destroy_at(ptr)`!).
    - In `~SpscRingBuffer()`: drain any remaining `[read_idx_, write_idx_)` elements calling `std::destroy_at` so zero resource leaks on destruction!
  - Wait: check `-Wall -Wextra -Wpedantic`!
    `struct alignas(T) Slot { std::byte data[sizeof(T)]; };`
    `T* slot_ptr(std::size_t idx) noexcept { return std::launder(reinterpret_cast<T*>(slots_[idx].data)); }`
    Let's trace `std::construct_at(reinterpret_cast<T*>(slots_[idx].data), std::move(value))` -> `construct_at` starts the lifetime of `T` in `slots_[idx].data`, and `std::launder(reinterpret_cast<T*>(...))` retrieves a legal pointer to the live `T` object! And if `T` is `std::is_nothrow_move_constructible_v<T> && std::is_nothrow_destructible_v<T>`, both `try_push` and `try_pop` are completely `noexcept`!

2. Verify Compiler Cleanliness (`-std=c++20 -Wall -Wextra -Wpedantic`):
- Headers: `<array>`, `<atomic>`, `<bit>`, `<cstddef>`, `<memory>`, `<new>`, `<optional>`, `<type_traits>`, `<utility>`.
- `static_assert(Capacity > 0 && std::has_single_bit(Capacity))`.
- Zero warnings, zero false sharing, strict ARM64-safe acquire/release synchronization!""",
        answer=r"""A correct lock-free SPSC ring buffer needs three ingredients:
1. **Exact `acquire`/`release` synchronization pairs** (relaxed-only ordering causes silent data corruption on weakly ordered CPUs like ARM64 / Apple Silicon).
2. **Cache-line padding (`alignas(64)`)** separating producer state from consumer state so the two CPU cores never invalidate each other's cache lines (false sharing).
3. **Cached shadow indices** so neither core touches the peer's atomic index unless its local view looks full/empty.

```cpp
#include <array>
#include <atomic>
#include <bit>
#include <cstddef>
#include <memory>
#include <new>
#include <optional>
#include <type_traits>
#include <utility>

template <typename T, std::size_t Capacity>
    requires (Capacity > 0 && std::has_single_bit(Capacity) &&
              std::is_nothrow_move_constructible_v<T> &&
              std::is_nothrow_destructible_v<T>)
class SpscRingBuffer {
public:
    static constexpr std::size_t kCacheLineSize = 64;
    static constexpr std::size_t kMask = Capacity - 1;

    SpscRingBuffer() = default;
    SpscRingBuffer(const SpscRingBuffer&) = delete;
    SpscRingBuffer& operator=(const SpscRingBuffer&) = delete;

    ~SpscRingBuffer() noexcept {
        // Destroy any unconsumed elements still residing in the ring buffer
        const std::size_t r = read_idx_.load(std::memory_order_relaxed);
        const std::size_t w = write_idx_.load(std::memory_order_relaxed);
        for (std::size_t i = r; i != w; ++i) {
            std::destroy_at(slot_ptr(i & kMask));
        }
    }

    // Call ONLY from the single producer thread.
    [[nodiscard]] bool try_push(T value) noexcept {
        // Producer owns write_idx_, so relaxed load is exact
        const std::size_t w = write_idx_.load(std::memory_order_relaxed);

        // Fast check against producer-local cached_read_ avoids cross-core cache traffic
        if (w - cached_read_ == Capacity) {
            // Acquire synchronizes-with consumer's release store on read_idx_,
            // guaranteeing the consumer finished destroying the slot before we reuse it
            cached_read_ = read_idx_.load(std::memory_order_acquire);
            if (w - cached_read_ == Capacity) {
                return false; // Ring buffer is full
            }
        }

        std::construct_at(raw_slot(w & kMask), std::move(value));

        // Release guarantees the constructed element is visible BEFORE write_idx_ advances
        write_idx_.store(w + 1, std::memory_order_release);
        return true;
    }

    // Call ONLY from the single consumer thread.
    [[nodiscard]] std::optional<T> try_pop() noexcept {
        // Consumer owns read_idx_, so relaxed load is exact
        const std::size_t r = read_idx_.load(std::memory_order_relaxed);

        if (cached_write_ == r) {
            // Acquire synchronizes-with producer's release store on write_idx_,
            // guaranteeing we observe the fully constructed element
            cached_write_ = write_idx_.load(std::memory_order_acquire);
            if (cached_write_ == r) {
                return std::nullopt; // Ring buffer is empty
            }
        }

        T* ptr = slot_ptr(r & kMask);
        std::optional<T> out(std::move(*ptr));
        std::destroy_at(ptr);

        // Release guarantees slot destruction completes BEFORE producer can reuse this slot
        read_idx_.store(r + 1, std::memory_order_release);
        return out;
    }

    [[nodiscard]] static constexpr std::size_t capacity() noexcept { return Capacity; }

private:
    struct alignas(T) RawSlot {
        std::byte bytes[sizeof(T)];
    };

    [[nodiscard]] T* raw_slot(std::size_t idx) noexcept {
        return reinterpret_cast<T*>(slots_[idx].bytes);
    }

    [[nodiscard]] T* slot_ptr(std::size_t idx) noexcept {
        return std::launder(raw_slot(idx));
    }

    // Producer cache line (isolated from consumer writes)
    alignas(kCacheLineSize) std::atomic<std::size_t> write_idx_{0};
    std::size_t cached_read_{0};

    // Consumer cache line (isolated from producer writes)
    alignas(kCacheLineSize) std::atomic<std::size_t> read_idx_{0};
    std::size_t cached_write_{0};

    // Element storage starts on its own cache line
    alignas(kCacheLineSize) std::array<RawSlot, Capacity> slots_{};
};
```

### Memory-Ordering Proof Summary
- **Producer → Consumer**: `write_idx_.store(release)` synchronizes-with `write_idx_.load(acquire)` → element construction happens-before consumer move.
- **Consumer → Producer**: `read_idx_.store(release)` synchronizes-with `read_idx_.load(acquire)` → element destruction happens-before producer overwrites the same slot.
- **Unsigned Wraparound Safety**: Because `Capacity` is a power of two and divides $2^{64}$ evenly, `w - r` and `idx & (Capacity - 1)` remain mathematically exact across `std::size_t` overflow.""",
    ),
    CodingExample(
        id="cpp-005",
        domain="C++",
        task_type="architecture",
        difficulty="advanced",
        subtopics=["RAII", "Rule-of-Five", "noexcept-move", "POSIX-fd", "resource-management"],
        user_prompt=(
            "Write a zero-leak RAII wrapper `UniqueFd` for POSIX file descriptors in C++20. "
            "Explain why marking move constructor & move assignment `noexcept` matters critically "
            "for `std::vector<UniqueFd>`, handle self-move-assignment safely, never let exceptions "
            "escape the destructor, and avoid closing `stdin` (fd 0) accidentally."
        ),
        thinking=r"""1. Deconstruct All RAII & POSIX File Descriptor Edge Cases:
- **Edge Case 1: FD `0` IS A VALID FILE DESCRIPTOR (`stdin`)!**
  Classic C/C++ bug: `if (fd_) close(fd_);`! If `fd_ == 0`, `if (fd_)` is `false` and leaks `stdin`!
  The ONLY invalid POSIX fd sentinel is **`-1`** (`fd_ >= 0` is valid!).
- **Edge Case 2: Self-Move-Assignment (`fd = std::move(fd);`)!**
  If move assignment closes `fd_` and steals `other.fd_` without checking `if (this != &other)`, `fd = std::move(fd)` closes its own fd AND sets itself to `-1` (or double-closes!)!
  Fix: Either explicit `if (this != &other)` check OR `reset(other.release())` (Wait: trace `reset(other.release())` on `fd = std::move(fd)`! `other.release()` sets `fd_ = -1` and returns old fd, then `reset(old_fd)` sets `fd_ = old_fd` without closing! Still, `if (this != &other)` is crystal-clear and zero extra work!).
- **Edge Case 3: Why `noexcept` on Move Constructor Matters for `std::vector`!**
  When `std::vector<T>` grows and reallocates, it MUST preserve strong exception safety:
  - If `T`'s move constructor is **`noexcept`**, `std::vector` **moves** elements (O(1) pointer/int transfer).
  - If `T` is copyable AND its move constructor is NOT `noexcept`, `std::vector` silently falls back to **COPYING** every element instead of moving (massive hidden performance bug)!
  - Even for move-only types like `UniqueFd`, `noexcept` move guarantees `std::vector` reallocation is clean and enables `std::move_if_noexcept`.
- **Edge Case 4: `close(fd)` Failure / `EINTR` Subtlety!**
  - Never throw exceptions out of `~UniqueFd()` (destructors are implicitly `noexcept`; throwing during stack unwinding calls `std::terminate()`!).
  - On Linux, do NOT blindly retry `close(fd)` in a loop on `EINTR`! (On Linux, even if `close()` returns `EINTR`, the kernel has ALREADY closed the fd; retrying `close(fd)` in a multithreaded process can accidentally close a brand-new fd opened by another thread that reused the same fd number! Calling `::close(fd)` once and setting `fd_ = -1` is the POSIX/Linux-safe rule!)
- **Edge Case 5: Implicit conversion to `int` trap!**
  NEVER provide `operator int() const`! Otherwise someone writes `close(my_unique_fd)` or `my_unique_fd + 1` or `if (my_unique_fd == other_int)` by mistake and causes double-close! Provide explicit `get()` and `explicit operator bool() const noexcept { return fd_ >= 0; }`!
- **Edge Case 6: `open` with `O_CLOEXEC`!**
  Provide a clean static factory `UniqueFd::open(...)` that automatically ORs in `O_CLOEXEC` (so child processes forked by other threads don't inherit leaked open FDs!) and returns `std::optional` / error code (or throws `std::system_error(errno, std::generic_category())`).

2. Verify Clean C++20 Compilation (`-std=c++20 -Wall -Wextra -Wpedantic`):
- Headers: `<cerrno>`, `<fcntl.h>`, `<system_error>`, `<unistd.h>`, `<utility>`.
- Double-check `::open(path, flags | O_CLOEXEC, mode)` and `::close(fd)`.
- Verify all `[[nodiscard]]` attributes, `explicit` constructors, and `noexcept` specifications.""",
        answer=r"""Two classic bugs plague custom POSIX FD wrappers: treating `fd == 0` as invalid (it is valid `stdin`; only `< 0` is invalid) and forgetting `noexcept` on move operations (which forces `std::vector` to fall back from moving to copying on copyable types to preserve strong exception safety).

```cpp
#include <cerrno>
#include <fcntl.h>
#include <string>
#include <system_error>
#include <unistd.h>
#include <utility>

class UniqueFd {
public:
    constexpr UniqueFd() noexcept = default;

    // Explicit prevents accidental implicit int -> UniqueFd conversion & double-close
    explicit constexpr UniqueFd(int fd) noexcept : fd_(fd) {}

    // Non-copyable: unique ownership prevents double-close bugs
    UniqueFd(const UniqueFd&) = delete;
    UniqueFd& operator=(const UniqueFd&) = delete;

    // noexcept move ensures std::vector and std::move_if_noexcept always move instead of copy
    UniqueFd(UniqueFd&& other) noexcept : fd_(std::exchange(other.fd_, -1)) {}

    UniqueFd& operator=(UniqueFd&& other) noexcept {
        if (this != &other) {
            reset(other.release());
        }
        return *this;
    }

    ~UniqueFd() noexcept {
        reset();
    }

    // Factory that enforces O_CLOEXEC so concurrent fork/exec never leaks descriptors
    [[nodiscard]] static UniqueFd open(const char* path, int flags, mode_t mode = 0644) {
        const int fd = ::open(path, flags | O_CLOEXEC, mode);
        if (fd < 0) {
            throw std::system_error(errno, std::generic_category(), std::string("open failed: ") + path);
        }
        return UniqueFd(fd);
    }

    [[nodiscard]] constexpr int get() const noexcept { return fd_; }
    [[nodiscard]] constexpr bool valid() const noexcept { return fd_ >= 0; }
    explicit constexpr operator bool() const noexcept { return valid(); }

    // Relinquishes ownership without closing
    [[nodiscard]] int release() noexcept {
        return std::exchange(fd_, -1);
    }

    // Closes currently owned descriptor (if any) and adopts new_fd
    void reset(int new_fd = -1) noexcept {
        const int old_fd = std::exchange(fd_, new_fd);
        if (old_fd >= 0) {
            // On Linux/POSIX, never retry close() on EINTR: the fd is already released and
            // retrying could close a descriptor just reused by another thread.
            (void)::close(old_fd);
        }
    }

    // Explicit fallible close for callers that need to observe flush/I/O errors (e.g., NFS)
    void close_checked() {
        const int old_fd = std::exchange(fd_, -1);
        if (old_fd >= 0 && ::close(old_fd) != 0) {
            throw std::system_error(errno, std::generic_category(), "close failed");
        }
    }

    friend void swap(UniqueFd& a, UniqueFd& b) noexcept {
        std::swap(a.fd_, b.fd_);
    }

private:
    int fd_ = -1;
};
```

### Critical Details Verified
- **`fd == 0` safety**: Checks `old_fd >= 0`, never `if (fd_)`.
- **No implicit `operator int()`**: Prevents accidentally passing `UniqueFd` directly to raw `::close(fd)`.
- **Explicit `close_checked()` + `noexcept` destructor**: Destructors never throw (avoiding `std::terminate`), while callers writing critical files can still check `close()` errors explicitly via `close_checked()`.""",
    ),
    CodingExample(
        id="cpp-006",
        domain="C++",
        task_type="optimization",
        difficulty="master",
        subtopics=["data-oriented-design", "SoA", "cache-locality", "std::span", "SIMD", "C++20"],
        eval_split=True,
        user_prompt=(
            "Our game/simulation engine updates 250,000 particles per frame using "
            "`std::vector<std::unique_ptr<Particle>>` with virtual `update(float dt)`, taking "
            "9.5ms per frame due to L1/L2 cache misses and pointer chasing. Refactor this into "
            "a cache-friendly, SIMD-vectorizable Structure-of-Arrays (SoA) system in C++20 with "
            "O(1) swap-and-pop removal, safe `dt` handling, and zero heap allocations per frame."
        ),
        thinking=r"""1. Diagnose Why `std::vector<std::unique_ptr<Particle>>` Takes 9.5ms for 250K Particles:
- **Pointer chasing**: Each `std::unique_ptr<Particle>` lives at a scattered heap address -> every single particle misses L1/L2 cache (~50–100ns RAM latency)!
- **Cold data pollution**: If `Particle` stores name/texture_id/color/metadata alongside `pos`/`vel`/`life`, 80% of every 64-byte cache line loaded during physics integration is completely unused garbage!
- **Virtual call barrier**: `virtual void update(float dt)` prevents compiler auto-vectorization (SSE/AVX/NEON) and inlining!
- **O(N) `erase()` shifting**: Removing dead particles from the middle shifts hundreds of thousands of pointers!

2. Architect the Master-Class SoA (Structure-of-Arrays) Particle System:
- Split hot physics arrays (`px, py, pz, vx, vy, vz, life`) into contiguous `std::vector<float>` arrays (parallel indices `0..count_-1`).
- Keep cold rendering/metadata arrays separate (or only touched during render pass).
- **Auto-vectorizable hot integration loop**:
  - Separate the **branchless physics integration loop** from the **dead-particle compaction pass**!
  - WHY? Putting `if (life[i] <= 0) swap_and_pop(i)` inside the physics loop creates loop-carried dependencies and branches that **completely block SIMD auto-vectorization**!
  - Splitting into:
    1. Pure tight branchless loop over `0..n` using `float* __restrict` (or local raw `data()` pointers passed to a `noexcept` helper) -> GCC/Clang auto-vectorizes cleanly into 8-wide AVX2 / 4-wide NEON FMA instructions!
    2. Separate O(N) swap-and-pop compaction loop for dead particles (`while (i < count_)`): when `life[i] <= 0.0f`, swap index `i` with `last = count_ - 1` across all arrays and decrement `count_` WITHOUT incrementing `i` (so the swapped-in element from the back gets checked on the very next iteration!!).
    - **CLASSIC SWAP-AND-POP BUG**: Incrementing `i++` after swapping the last element into slot `i` skips checking whether the swapped-in element is ALSO dead! Using a `while (i < count_)` loop that only increments `++i` on the `else` branch catches consecutive dead elements cleanly!

3. Exhaustive Edge-Case Audit:
- **Edge Case 1: Invalid `dt` (`dt <= 0.0f`, `NaN`, `Inf`)!**
  Passing `NaN` or negative `dt` corrupts all 250,000 positions permanently! Validate `if (!std::isfinite(dt) || dt <= 0.0f) return;` (and optionally clamp huge hitch `dt`, e.g., `dt = std::min(dt, 0.1f)`!).
- **Edge Case 2: Swap-and-pop when `i == last` (the last element itself is dead)!**
  If `i < last`, copy `[last]` into `[i]`; then ALWAYS pop/decrement `count_` (no self-copy needed, and notice we don't even have to `pop_back()` on all 7 vectors if we maintain `count_` separately—or calling `pop_back()` keeps `vector::size()` strictly equal to `count_` with zero reallocation because `pop_back()` never shrinks `capacity()`!). Keeping all vectors strictly synchronized in length (`size() == count_`) makes `std::span<const float>` accessors 100% bug-proof!
- **Edge Case 3: Capacity & Zero Frame Allocations!**
  Pre-reserve `max_particles` in constructor -> `spawn()` checks `if (size() >= capacity_) return false;` -> guaranteed ZERO heap allocations during gameplay!
- **Edge Case 4: `std::span` read-only views for renderer!**
  Expose `std::span<const float> pos_x() const noexcept` etc. so rendering/GPU upload copies contiguous float buffers straight to a VBO/SSBO with a single `memcpy`!

4. Compiler Verification (`-std=c++20 -Wall -Wextra -Wpedantic`):
- Note: `__restrict` is a GCC/Clang/MSVC extension (`__restrict__` under `-Wpedantic` or standard clean local `float* const` pointers—GCC/Clang `-O3` auto-vectorizes distinct `std::vector<float>::data()` arrays or we can check aliasing cleanly without non-standard keywords so `-Wpedantic` emits ZERO warnings!). Let's verify: inside a clean loop over separate `std::vector` pointers, checking if they don't alias (the compiler generates a 1-cycle runtime alias check and full AVX2 vector loop automatically—100% standard ISO C++20 with ZERO `-Wpedantic` warnings!).""",
        answer=r"""Refactoring from `std::vector<std::unique_ptr<Particle>>` to a **Structure-of-Arrays (SoA)** layout eliminates pointer chasing, keeps hot physics fields densely packed in L1 cache, enables SIMD auto-vectorization by separating branchless integration from compaction, and removes dead particles in O(1) via swap-and-pop.

```cpp
#include <algorithm>
#include <cmath>
#include <cstddef>
#include <span>
#include <vector>

class ParticleSystemSoA {
public:
    explicit ParticleSystemSoA(std::size_t max_particles) : max_particles_(max_particles) {
        px_.reserve(max_particles_);
        py_.reserve(max_particles_);
        pz_.reserve(max_particles_);
        vx_.reserve(max_particles_);
        vy_.reserve(max_particles_);
        vz_.reserve(max_particles_);
        life_.reserve(max_particles_);
    }

    // Zero heap allocations after construction: fails cleanly if at capacity
    [[nodiscard]] bool spawn(
        float x, float y, float z,
        float vx, float vy, float vz,
        float lifetime_sec
    ) noexcept {
        if (px_.size() >= max_particles_ || !std::isfinite(lifetime_sec) || lifetime_sec <= 0.0f) {
            return false;
        }
        px_.push_back(x);
        py_.push_back(y);
        pz_.push_back(z);
        vx_.push_back(vx);
        vy_.push_back(vy);
        vz_.push_back(vz);
        life_.push_back(lifetime_sec);
        return true;
    }

    void update(float dt, float gravity_y = -9.81f, float drag = 0.99f) noexcept {
        if (!std::isfinite(dt) || dt <= 0.0f) {
            return;
        }
        // Clamp frame spikes to preserve simulation stability
        dt = std::min(dt, 0.1f);

        const std::size_t n = px_.size();
        if (n == 0) {
            return;
        }

        // Pass 1: Pure branchless, contiguous loops (fully auto-vectorizable into AVX2/NEON)
        const float grav_delta = gravity_y * dt;
        const float damping = std::clamp(drag, 0.0f, 1.0f);

        float* const px = px_.data();
        float* const py = py_.data();
        float* const pz = pz_.data();
        float* const vx = vx_.data();
        float* const vy = vy_.data();
        float* const vz = vz_.data();
        float* const life = life_.data();

        for (std::size_t i = 0; i < n; ++i) {
            vx[i] *= damping;
            vy[i] = (vy[i] + grav_delta) * damping;
            vz[i] *= damping;

            px[i] += vx[i] * dt;
            py[i] += vy[i] * dt;
            pz[i] += vz[i] * dt;

            life[i] -= dt;
        }

        // Pass 2: O(1)-per-removal swap-and-pop compaction (kept out of Pass 1 so SIMD stays intact)
        std::size_t i = 0;
        while (i < life_.size()) {
            if (life_[i] <= 0.0f) {
                swap_and_pop(i);
                // Do NOT increment i: the element swapped in from the back must also be inspected
            } else {
                ++i;
            }
        }
    }

    [[nodiscard]] std::size_t count() const noexcept { return px_.size(); }
    [[nodiscard]] std::size_t capacity() const noexcept { return max_particles_; }

    // Contiguous read-only spans ready for direct GPU upload / rendering
    [[nodiscard]] std::span<const float> pos_x() const noexcept { return px_; }
    [[nodiscard]] std::span<const float> pos_y() const noexcept { return py_; }
    [[nodiscard]] std::span<const float> pos_z() const noexcept { return pz_; }
    [[nodiscard]] std::span<const float> lifetimes() const noexcept { return life_; }

private:
    void swap_and_pop(std::size_t idx) noexcept {
        const std::size_t last = px_.size() - 1;
        if (idx != last) {
            px_[idx] = px_[last];
            py_[idx] = py_[last];
            pz_[idx] = pz_[last];
            vx_[idx] = vx_[last];
            vy_[idx] = vy_[last];
            vz_[idx] = vz_[last];
            life_[idx] = life_[last];
        }
        // pop_back() never deallocates reserved capacity -> zero frame allocations
        px_.pop_back();
        py_.pop_back();
        pz_.pop_back();
        vx_.pop_back();
        vy_.pop_back();
        vz_.pop_back();
        life_.pop_back();
    }

    std::size_t max_particles_;
    std::vector<float> px_, py_, pz_;
    std::vector<float> vx_, vy_, vz_;
    std::vector<float> life_;
};
```

### Why This Drops 9.5ms Down to Sub-Millisecond
1. **Sequential hardware prefetching**: Every array is dense contiguous `float`s—zero heap pointer chasing.
2. **Two-pass SIMD separation**: Moving the `life <= 0` branch and swap-and-pop out of the physics loop allows the compiler to emit wide SIMD instructions for Pass 1.
3. **Swap-and-pop correctness**: Avoiding `++i` after a swap guarantees a dead particle swapped in from the end is never skipped.""",
    ),
]
