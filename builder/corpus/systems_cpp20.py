"""20 Distinct Master-Class C++20 Systems, RAII, Concurrency, Containers & Game-Engine Examples."""

from __future__ import annotations

from builder.schema import CodingExample

# (id, task_type, subtopics, eval_split, prompt, thinking, code, explanation)
_SPECS: list[tuple[str, str, list[str], bool, str, str, str, str]] = [
    (
        "cpp-sys-001",
        "algorithms",
        ["C++20", "ScopeGuard", "RAII", "defer", "noexcept"],
        False,
        "Implement a zero-overhead C++20 RAII `ScopeExit` guard (`defer`-style cleanup) supporting `.dismiss()` for rollback-on-failure patterns, move-only semantics, and CTAD (Class Template Argument Deduction).",
        r"""1. RAII ScopeGuard Details:
- Must be non-copyable so the cleanup callback never runs twice!
- Moving transfers ownership and sets `other.active_ = false` so the moved-from guard does nothing.
- Invoking `fn_()` inside `~ScopeExit()` MUST be `noexcept` (throwing from a destructor while unwinding calls `std::terminate()`!).
- Add a deduction guide `template <typename F> ScopeExit(F) -> ScopeExit<F>;` for clean `ScopeExit guard([&] { ... });` syntax!""",
        r'''#include <type_traits>
#include <utility>

template <typename F>
class ScopeExit {
public:
    explicit ScopeExit(F&& fn) noexcept(std::is_nothrow_move_constructible_v<F>)
        : fn_(std::move(fn)), active_(true) {}

    explicit ScopeExit(const F& fn) noexcept(std::is_nothrow_copy_constructible_v<F>)
        : fn_(fn), active_(true) {}

    ScopeExit(ScopeExit&& other) noexcept(std::is_nothrow_move_constructible_v<F>)
        : fn_(std::move(other.fn_)), active_(std::exchange(other.active_, false)) {}

    ScopeExit(const ScopeExit&) = delete;
    ScopeExit& operator=(const ScopeExit&) = delete;
    ScopeExit& operator=(ScopeExit&&) = delete;

    ~ScopeExit() noexcept {
        if (active_) fn_();
    }

    void dismiss() noexcept { active_ = false; }

private:
    F fn_;
    bool active_;
};

template <typename F>
ScopeExit(F) -> ScopeExit<std::decay_t<F>>;
''',
        "Provides zero-overhead move-only RAII cleanup with CTAD and `.dismiss()` for exception-safe transactional rollbacks.",
    ),
    (
        "cpp-sys-002",
        "algorithms",
        ["C++20", "StaticVector", "placement-new", "zero-heap", "game-dev"],
        False,
        "Implement a fixed-capacity, zero-heap-allocation `StaticVector<T, N>` in C++20 using properly aligned `std::byte` storage, placement `new`, explicit `std::destroy_at`, and `std::launder` for UB-free object lifetimes.",
        r"""1. Strict C++20 Lifetime & Alignment Rules:
- Using `T data_[N]` default-constructs all `N` elements even when `size() == 0`! Instead allocate `alignas(T) std::byte storage_[N * sizeof(T)]`!
- Construct elements with `std::construct_at(ptr, args...)` and destroy them with `std::destroy_at(ptr)` in `pop_back()`, `clear()`, and `~StaticVector()`!
- Use `std::launder(reinterpret_cast<T*>(...))` when indexing raw byte storage so strict C++20 pointer provenance rules are satisfied cleanly!""",
        r'''#include <cstddef>
#include <memory>
#include <new>
#include <stdexcept>
#include <utility>

template <typename T, std::size_t Capacity>
class StaticVector {
public:
    StaticVector() noexcept = default;
    ~StaticVector() { clear(); }

    StaticVector(const StaticVector&) = delete;
    StaticVector& operator=(const StaticVector&) = delete;

    [[nodiscard]] std::size_t size() const noexcept { return size_; }
    [[nodiscard]] static constexpr std::size_t capacity() noexcept { return Capacity; }
    [[nodiscard]] bool empty() const noexcept { return size_ == 0; }

    template <typename... Args>
    T& emplace_back(Args&&... args) {
        if (size_ >= Capacity) throw std::length_error("StaticVector capacity exceeded");
        T* slot = slot_ptr(size_);
        std::construct_at(slot, std::forward<Args>(args)...);
        ++size_;
        return *slot;
    }

    void pop_back() noexcept {
        if (size_ > 0) {
            --size_;
            std::destroy_at(slot_ptr(size_));
        }
    }

    void clear() noexcept {
        while (size_ > 0) pop_back();
    }

    T& operator[](std::size_t i) noexcept { return *slot_ptr(i); }
    const T& operator[](std::size_t i) const noexcept { return *slot_ptr(i); }

private:
    T* slot_ptr(std::size_t i) noexcept {
        return std::launder(reinterpret_cast<T*>(storage_ + i * sizeof(T)));
    }
    const T* slot_ptr(std::size_t i) const noexcept {
        return std::launder(reinterpret_cast<const T*>(storage_ + i * sizeof(T)));
    }

    alignas(T) std::byte storage_[Capacity * sizeof(T)];
    std::size_t size_ = 0;
};
''',
        "Zero heap allocations with proper `alignas(T)`, `std::construct_at`, `std::destroy_at`, and `std::launder` compliance.",
    ),
    (
        "cpp-sys-003",
        "algorithms",
        ["C++20", "SlotMap", "generational-handle", "ECS", "game-dev"],
        False,
        "Implement a C++20 Generational `SlotMap<T>` container giving O(1) insert, O(1) erase, O(1) dense iteration over active elements, and dangling-handle protection via 32-bit index + 32-bit generation keys.",
        r"""1. Game-Engine SlotMap Architecture:
- Raw pointers or plain integer indices dangle silently when slots are reused!
- Separate a **sparse slot array** (`{ dense_idx, generation, occupied }`) from a **dense packed values array** (`values_`) + parallel `erase_map_` (dense_idx -> sparse_idx)!
- On `erase(handle)`: verify `generation` matches; swap-pop the dense element with the last dense element, update moved element's sparse `dense_idx`, increment freed slot's `generation` (wrapping skips 0), and push onto free list!""",
        r'''#include <cstdint>
#include <utility>
#include <vector>

struct SlotKey {
    std::uint32_t index = 0;
    std::uint32_t generation = 0;
    bool operator==(const SlotKey&) const noexcept = default;
};

template <typename T>
class SlotMap {
public:
    template <typename... Args>
    SlotKey emplace(Args&&... args) {
        std::uint32_t slot_idx = 0;
        if (!free_list_.empty()) {
            slot_idx = free_list_.back();
            free_list_.pop_back();
        } else {
            slot_idx = static_cast<std::uint32_t>(slots_.size());
            slots_.push_back(Slot{0, 1, false});
        }

        const std::uint32_t dense_idx = static_cast<std::uint32_t>(values_.size());
        values_.emplace_back(std::forward<Args>(args)...);
        dense_to_slot_.push_back(slot_idx);

        slots_[slot_idx].dense_idx = dense_idx;
        slots_[slot_idx].occupied = true;
        return SlotKey{slot_idx, slots_[slot_idx].generation};
    }

    [[nodiscard]] T* get(SlotKey key) noexcept {
        if (key.index >= slots_.size()) return nullptr;
        const Slot& s = slots_[key.index];
        if (!s.occupied || s.generation != key.generation) return nullptr;
        return &values_[s.dense_idx];
    }

    bool erase(SlotKey key) noexcept {
        if (key.index >= slots_.size()) return false;
        Slot& s = slots_[key.index];
        if (!s.occupied || s.generation != key.generation) return false;

        const std::uint32_t dense_idx = s.dense_idx;
        const std::uint32_t last_dense = static_cast<std::uint32_t>(values_.size() - 1);

        if (dense_idx != last_dense) {
            values_[dense_idx] = std::move(values_[last_dense]);
            const std::uint32_t moved_slot = dense_to_slot_[last_dense];
            dense_to_slot_[dense_idx] = moved_slot;
            slots_[moved_slot].dense_idx = dense_idx;
        }
        values_.pop_back();
        dense_to_slot_.pop_back();

        s.occupied = false;
        s.generation = (s.generation + 1u == 0u) ? 1u : (s.generation + 1u);
        free_list_.push_back(key.index);
        return true;
    }

    [[nodiscard]] std::vector<T>& dense_values() noexcept { return values_; }
    [[nodiscard]] std::size_t size() const noexcept { return values_.size(); }

private:
    struct Slot {
        std::uint32_t dense_idx;
        std::uint32_t generation;
        bool occupied;
    };

    std::vector<Slot> slots_;
    std::vector<std::uint32_t> free_list_;
    std::vector<T> values_;
    std::vector<std::uint32_t> dense_to_slot_;
};
''',
        "Combines cache-friendly contiguous dense iteration with O(1) lookup/erasure and safe generational handles that reject stale references.",
    ),
    (
        "cpp-sys-004",
        "algorithms",
        ["C++20", "shared_mutex", "thread-safe-cache", "concurrency"],
        False,
        "Implement a thread-safe read-optimized `SharedCache<K, V>` in C++20 using `std::shared_mutex` (allowing concurrent readers via `std::shared_lock` and exclusive writers via `std::unique_lock`) with `get`, `put`, and `get_or_compute`.",
        r"""1. Concurrency & Locking Discipline:
- `get()` acquires `std::shared_lock` (multiple reader threads run in parallel!).
- `put()` acquires `std::unique_lock` (exclusive writer).
- In `get_or_compute(key, factory)`: NEVER hold the unique lock across a slow `factory()` if you can avoid it—check under `shared_lock`, compute outside any lock, then double-check under `unique_lock` (`try_emplace`) so concurrent writers don't overwrite cleanly!""",
        r'''#include <mutex>
#include <optional>
#include <shared_mutex>
#include <unordered_map>

template <typename K, typename V>
class SharedCache {
public:
    [[nodiscard]] std::optional<V> get(const K& key) const {
        std::shared_lock lock(mu_);
        auto it = map_.find(key);
        if (it == map_.end()) return std::nullopt;
        return it->second;
    }

    void put(K key, V value) {
        std::unique_lock lock(mu_);
        map_.insert_or_assign(std::move(key), std::move(value));
    }

    template <typename Factory>
    V get_or_compute(const K& key, Factory&& factory) {
        if (auto cached = get(key)) return *cached;
        V computed = factory();
        std::unique_lock lock(mu_);
        auto [it, inserted] = map_.try_emplace(key, std::move(computed));
        return it->second;
    }

    bool erase(const K& key) {
        std::unique_lock lock(mu_);
        return map_.erase(key) > 0;
    }

private:
    mutable std::shared_mutex mu_;
    std::unordered_map<K, V> map_;
};
''',
        "Allows concurrent lock-free-like reads via `std::shared_lock` while keeping `factory()` computation outside the exclusive write lock.",
    ),
    (
        "cpp-sys-005",
        "algorithms",
        ["C++20", "ThreadPool", "std::future", "concurrency", "jthread"],
        False,
        "Implement a clean C++20 `ThreadPool` with `submit(fn, args...) -> std::future<R>` and RAII graceful shutdown that drains all queued tasks before joining worker threads.",
        r"""1. ThreadPool Pitfalls Avoided:
- Always check `stopping_` inside `submit()` while holding `mu_` (throw `std::runtime_error` if shutting down so no orphaned promises hang forever!).
- Wake condition variable with `notify_all()` on shutdown, wait on `cv_.wait(lock, [&] { return stopping_ || !tasks_.empty(); })`, and finish draining `tasks_` before worker exits!
- Destructor joins all workers cleanly (RAII!).""",
        r'''#include <condition_variable>
#include <cstddef>
#include <functional>
#include <future>
#include <memory>
#include <mutex>
#include <queue>
#include <stdexcept>
#include <thread>
#include <type_traits>
#include <vector>

class ThreadPool {
public:
    explicit ThreadPool(std::size_t num_threads = std::thread::hardware_concurrency()) {
        const std::size_t count = num_threads > 0 ? num_threads : 1;
        workers_.reserve(count);
        for (std::size_t i = 0; i < count; ++i) {
            workers_.emplace_back([this] { worker_loop(); });
        }
    }

    ThreadPool(const ThreadPool&) = delete;
    ThreadPool& operator=(const ThreadPool&) = delete;

    ~ThreadPool() { shutdown(); }

    template <typename F, typename... Args>
    auto submit(F&& fn, Args&&... args)
        -> std::future<std::invoke_result_t<F, Args...>> {
        using R = std::invoke_result_t<F, Args...>;
        auto task = std::make_shared<std::packaged_task<R()>>(
            [f = std::forward<F>(fn), ... a = std::forward<Args>(args)]() mutable {
                return std::invoke(std::move(f), std::move(a)...);
            });
        std::future<R> fut = task->get_future();
        {
            std::lock_guard lock(mu_);
            if (stopping_) throw std::runtime_error("ThreadPool is shutting down");
            tasks_.emplace([task = std::move(task)] { (*task)(); });
        }
        cv_.notify_one();
        return fut;
    }

    void shutdown() noexcept {
        {
            std::lock_guard lock(mu_);
            if (stopping_) return;
            stopping_ = true;
        }
        cv_.notify_all();
        for (auto& t : workers_) {
            if (t.joinable()) t.join();
        }
    }

private:
    void worker_loop() {
        for (;;) {
            std::function<void()> job;
            {
                std::unique_lock lock(mu_);
                cv_.wait(lock, [this] { return stopping_ || !tasks_.empty(); });
                if (stopping_ && tasks_.empty()) return;
                job = std::move(tasks_.front());
                tasks_.pop();
            }
            job();
        }
    }

    std::mutex mu_;
    std::condition_variable cv_;
    std::queue<std::function<void()>> tasks_;
    std::vector<std::thread> workers_;
    bool stopping_ = false;
};
''',
        "Supports arbitrary return values and exceptions via `std::packaged_task`/`std::future` and drains all queued jobs before joining workers in `~ThreadPool()`.",
    ),
    (
        "cpp-sys-006",
        "algorithms",
        ["C++20", "strong-types", "units", "constexpr", "type-safety"],
        False,
        "Design zero-cost `constexpr` Strong Unit types (`Meters`, `Seconds`, `MetersPerSecond`) in C++20 so physics equations like `Meters / Seconds -> MetersPerSecond` are dimensionally checked at compile time and cannot accidentally mix speed with distance.",
        r"""1. Zero-Cost Type Safety for Game & Robotics Physics:
- Passing raw `double` everywhere causes catastrophic unit-mix bugs (like Mars Climate Orbiter!).
- Wrapper structs containing a single `double value` have exact `sizeof(double)` and zero runtime overhead when inlined!
- Mark constructors `explicit constexpr` and overload exact dimensional operators (`Meters / Seconds -> MetersPerSecond`, `MetersPerSecond * Seconds -> Meters`, spaceship `<=>`)!""",
        r'''#include <compare>

struct Seconds {
    double value;
    explicit constexpr Seconds(double v) noexcept : value(v) {}
    constexpr auto operator<=>(const Seconds&) const noexcept = default;
    constexpr Seconds operator+(Seconds rhs) const noexcept { return Seconds{value + rhs.value}; }
};

struct Meters {
    double value;
    explicit constexpr Meters(double v) noexcept : value(v) {}
    constexpr auto operator<=>(const Meters&) const noexcept = default;
    constexpr Meters operator+(Meters rhs) const noexcept { return Meters{value + rhs.value}; }
    constexpr Meters operator-(Meters rhs) const noexcept { return Meters{value - rhs.value}; }
};

struct MetersPerSecond {
    double value;
    explicit constexpr MetersPerSecond(double v) noexcept : value(v) {}
    constexpr auto operator<=>(const MetersPerSecond&) const noexcept = default;
};

constexpr MetersPerSecond operator/(Meters d, Seconds t) noexcept {
    return MetersPerSecond{d.value / t.value};
}

constexpr Meters operator*(MetersPerSecond v, Seconds t) noexcept {
    return Meters{v.value * t.value};
}
''',
        "Enforces dimensional correctness at compile time with zero runtime overhead and full `constexpr` / `<=>` support.",
    ),
    (
        "cpp-sys-007",
        "algorithms",
        ["C++20", "FlatMap", "cache-friendly", "sorted-vector"],
        False,
        "Implement a cache-friendly sorted `FlatMap<K, V>` in C++20 backed by a contiguous `std::vector<std::pair<K, V>>` with `O(log N)` binary-search lookup (`std::lower_bound`), ideal for read-heavy lookup tables in games and compilers.",
        r"""1. Why `FlatMap` Beats `std::map` on Read-Heavy Small/Medium Maps:
- `std::map` allocates a separate heap node per entry (pointer chasing -> L1 cache misses!).
- A contiguous sorted `std::vector` keeps all keys packed in sequential cache lines, often outperforming both `std::map` and `std::unordered_map` up to several thousand entries!
- Use `std::lower_bound` on `.first` cleanly; return `V*` / `const V*` from `find()`.""",
        r'''#include <algorithm>
#include <utility>
#include <vector>

template <typename K, typename V>
class FlatMap {
public:
    using Entry = std::pair<K, V>;

    V* find(const K& key) noexcept {
        auto it = lower_bound_it(key);
        return (it != data_.end() && it->first == key) ? &it->second : nullptr;
    }

    const V* find(const K& key) const noexcept {
        auto it = lower_bound_it(key);
        return (it != data_.end() && it->first == key) ? &it->second : nullptr;
    }

    void insert_or_assign(K key, V value) {
        auto it = lower_bound_it(key);
        if (it != data_.end() && it->first == key) {
            it->second = std::move(value);
        } else {
            data_.emplace(it, std::move(key), std::move(value));
        }
    }

    bool erase(const K& key) {
        auto it = lower_bound_it(key);
        if (it == data_.end() || it->first != key) return false;
        data_.erase(it);
        return true;
    }

    [[nodiscard]] std::size_t size() const noexcept { return data_.size(); }

private:
    auto lower_bound_it(const K& key) noexcept {
        return std::lower_bound(data_.begin(), data_.end(), key,
            [](const Entry& e, const K& k) { return e.first < k; });
    }
    auto lower_bound_it(const K& key) const noexcept {
        return std::lower_bound(data_.begin(), data_.end(), key,
            [](const Entry& e, const K& k) { return e.first < k; });
    }

    std::vector<Entry> data_;
};
''',
        "Eliminates per-node heap allocations and pointer chasing by storing sorted key-value pairs contiguously for cache-friendly `O(log N)` lookups.",
    ),
    (
        "cpp-sys-008",
        "algorithms",
        ["C++20", "Result", "expected", "std::variant", "error-handling"],
        False,
        "Implement a C++20 `Result<T, E>` value-or-error monad (similar to C++23 `std::expected`) backed by `std::variant<T, E>` with `has_value()`, `value()`, `error()`, `value_or()`, and monadic `map(fn)`.",
        r"""1. Exception-Free Error Handling in C++20:
- Ideal for game engines, embedded systems, and `-fno-exceptions` codebases!
- Use explicit index-based `std::variant<T, E>` construction (`std::in_place_index<0>` vs `std::in_place_index<1>`) so it works cleanly even when `T` and `E` are the EXACT same type (e.g., `Result<int, int>`)!
- Provide static factories `Result::ok(...)` and `Result::err(...)` for unambiguous call sites.""",
        r'''#include <functional>
#include <type_traits>
#include <utility>
#include <variant>

template <typename T, typename E>
class Result {
public:
    static Result ok(T val) { return Result(std::in_place_index<0>, std::move(val)); }
    static Result err(E err_val) { return Result(std::in_place_index<1>, std::move(err_val)); }

    [[nodiscard]] bool has_value() const noexcept { return storage_.index() == 0; }
    [[nodiscard]] explicit operator bool() const noexcept { return has_value(); }

    [[nodiscard]] const T& value() const& { return std::get<0>(storage_); }
    [[nodiscard]] T& value() & { return std::get<0>(storage_); }
    [[nodiscard]] const E& error() const& { return std::get<1>(storage_); }

    template <typename U>
    [[nodiscard]] T value_or(U&& fallback) const& {
        return has_value() ? std::get<0>(storage_) : static_cast<T>(std::forward<U>(fallback));
    }

    template <typename Fn>
    auto map(Fn&& fn) const -> Result<std::invoke_result_t<Fn, const T&>, E> {
        using U = std::invoke_result_t<Fn, const T&>;
        if (!has_value()) return Result<U, E>::err(std::get<1>(storage_));
        return Result<U, E>::ok(std::invoke(std::forward<Fn>(fn), std::get<0>(storage_)));
    }

private:
    template <std::size_t I, typename Arg>
    explicit Result(std::in_place_index_t<I> idx, Arg&& arg)
        : storage_(idx, std::forward<Arg>(arg)) {}

    std::variant<T, E> storage_;
};
''',
        "Uses index-tagged `std::variant` construction so `Result<T, E>` stays unambiguous even when `T` and `E` are identical types.",
    ),
    (
        "cpp-sys-009",
        "algorithms",
        ["C++20", "A-star", "pathfinding", "game-dev", "priority_queue"],
        False,
        "Implement a fast 4-directional A* Grid Pathfinder in C++20 using flat `std::vector` arrays (avoiding `std::unordered_map` per-node overhead) and Manhattan heuristic.",
        r"""1. Game-Engine A* Optimization in C++20:
- Replacing `std::unordered_map<Cell, int>` with flat `std::vector<int>` indexed by `r * cols + c` is typically 10x–30x faster!
- Guard invalid grid dimensions, blocked start/goal, and stale priority-queue entries (`if (cur.g > g_score[cur.idx]) continue;`).
2. Edge Cases & Trace:
- If `start == goal`, returns `{start}` immediately without touching the priority queue; if `goal` is unreachable, returns an empty `std::vector<GridPos>` cleanly.""",
        r'''#include <algorithm>
#include <cmath>
#include <cstdint>
#include <limits>
#include <queue>
#include <utility>
#include <vector>

struct GridPos {
    int r = 0;
    int c = 0;
    bool operator==(const GridPos&) const noexcept = default;
};

inline std::vector<GridPos> astar_grid(
    const std::vector<std::uint8_t>& blocked,
    int rows,
    int cols,
    GridPos start,
    GridPos goal) {
    auto in_bounds = [&](int r, int c) { return r >= 0 && r < rows && c >= 0 && c < cols; };
    auto idx_of = [&](int r, int c) { return static_cast<std::size_t>(r * cols + c); };
    auto passable = [&](int r, int c) { return in_bounds(r, c) && blocked[idx_of(r, c)] == 0; };

    if (rows <= 0 || cols <= 0 || !passable(start.r, start.c) || !passable(goal.r, goal.c)) {
        return {};
    }
    if (start == goal) return {start};

    const std::size_t total = static_cast<std::size_t>(rows) * static_cast<std::size_t>(cols);
    const int inf = std::numeric_limits<int>::max();
    std::vector<int> g_score(total, inf);
    std::vector<int> parent(total, -1);

    struct Node {
        int f;
        int g;
        int idx;
        bool operator>(const Node& o) const noexcept { return f > o.f; }
    };
    std::priority_queue<Node, std::vector<Node>, std::greater<Node>> open;

    auto heuristic = [&](int r, int c) { return std::abs(r - goal.r) + std::abs(c - goal.c); };
    const int start_i = static_cast<int>(idx_of(start.r, start.c));
    const int goal_i = static_cast<int>(idx_of(goal.r, goal.c));

    g_score[static_cast<std::size_t>(start_i)] = 0;
    open.push(Node{heuristic(start.r, start.c), 0, start_i});

    static constexpr int DR[4] = {-1, 1, 0, 0};
    static constexpr int DC[4] = {0, 0, -1, 1};

    while (!open.empty()) {
        const Node cur = open.top();
        open.pop();
        if (cur.g > g_score[static_cast<std::size_t>(cur.idx)]) continue;
        if (cur.idx == goal_i) {
            std::vector<GridPos> path;
            for (int k = goal_i; k != -1; k = parent[static_cast<std::size_t>(k)]) {
                path.push_back(GridPos{k / cols, k % cols});
            }
            std::reverse(path.begin(), path.end());
            return path;
        }

        const int r = cur.idx / cols;
        const int c = cur.idx % cols;
        for (int d = 0; d < 4; ++d) {
            const int nr = r + DR[d];
            const int nc = c + DC[d];
            if (!passable(nr, nc)) continue;
            const std::size_t ni = idx_of(nr, nc);
            const int ng = cur.g + 1;
            if (ng < g_score[ni]) {
                g_score[ni] = ng;
                parent[ni] = cur.idx;
                open.push(Node{ng + heuristic(nr, nc), ng, static_cast<int>(ni)});
            }
        }
    }
    return {};
}
''',
        "Uses flat contiguous `g_score` and `parent` arrays instead of hash maps for high-speed, cache-friendly game pathfinding.",
    ),
    (
        "cpp-sys-010",
        "algorithms",
        ["C++20", "SpatialHash", "game-dev", "broadphase", "collision"],
        False,
        "Implement a 2D Spatial Hash Grid in C++20 for game broadphase collision detection supporting `clear()`, `insert(id, x, y)`, and `query_radius(x, y, radius, out)` without allocating hash buckets every frame.",
        r"""1. Broadphase Collision Optimization:
- Map `(cell_x, cell_y)` via `std::floor(x / cell_size)` (NOT integer truncation `(int)(x / cell_size)`, which maps both `-0.5` and `+0.5` to cell `0`!!).
- Pack `(int32_t cx, int32_t cy)` into one `uint64_t` key cleanly via `uint32_t` bitcast!
- Query only the cells overlapping `[x - r, x + r] x [y - r, y + r]` in O(local density) instead of O(N^2)!""",
        r'''#include <cmath>
#include <cstdint>
#include <unordered_map>
#include <vector>

class SpatialHash2D {
public:
    explicit SpatialHash2D(float cell_size) noexcept
        : inv_cell_(cell_size > 0.0f ? (1.0f / cell_size) : 1.0f) {}

    void clear() noexcept {
        for (auto& [_, bucket] : cells_) bucket.clear();
    }

    void insert(std::uint32_t entity_id, float x, float y) {
        const std::uint64_t key = pack(cell_coord(x), cell_coord(y));
        cells_[key].push_back(entity_id);
    }

    void query_box(float min_x, float min_y, float max_x, float max_y,
                   std::vector<std::uint32_t>& out) const {
        const std::int32_t x0 = cell_coord(min_x);
        const std::int32_t x1 = cell_coord(max_x);
        const std::int32_t y0 = cell_coord(min_y);
        const std::int32_t y1 = cell_coord(max_y);

        for (std::int32_t cy = y0; cy <= y1; ++cy) {
            for (std::int32_t cx = x0; cx <= x1; ++cx) {
                auto it = cells_.find(pack(cx, cy));
                if (it == cells_.end()) continue;
                out.insert(out.end(), it->second.begin(), it->second.end());
            }
        }
    }

private:
    [[nodiscard]] std::int32_t cell_coord(float v) const noexcept {
        return static_cast<std::int32_t>(std::floor(v * inv_cell_));
    }

    static constexpr std::uint64_t pack(std::int32_t cx, std::int32_t cy) noexcept {
        return (static_cast<std::uint64_t>(static_cast<std::uint32_t>(cx)) << 32) |
               static_cast<std::uint64_t>(static_cast<std::uint32_t>(cy));
    }

    float inv_cell_;
    std::unordered_map<std::uint64_t, std::vector<std::uint32_t>> cells_;
};
''',
        "Uses `std::floor` (avoiding negative-coordinate truncation distortion near zero) and clears bucket vectors in place to reuse allocated capacity across frames.",
    ),
    (
        "cpp-sys-011",
        "algorithms",
        ["C++20", "string_view", "zero-copy", "tokenizer"],
        False,
        "Implement a zero-copy `split_view(std::string_view input, char delim)` helper in C++20 returning `std::vector<std::string_view>` (preserving empty trailing tokens like `\"a,b,\" -> [\"a\", \"b\", \"\"]`) without allocating a single `std::string`.",
        r"""1. Zero-Copy Parsing Edge Cases:
- Never allocate `std::string` per token in hot log/protocol parsers!
- Handle empty input cleanly (`""` -> `{}`), consecutive delimiters (`"a,,b"` -> `{"a", "", "b"}`), and trailing delimiters (`"a,"` -> `{"a", ""}`)!
- Remind callers clearly that returned `std::string_view` slices borrow from `input` and must not outlive its backing buffer!""",
        r'''#include <cstddef>
#include <string_view>
#include <vector>

inline std::vector<std::string_view> split_view(std::string_view input, char delim) {
    std::vector<std::string_view> out;
    if (input.empty()) return out;

    std::size_t start = 0;
    while (true) {
        const std::size_t pos = input.find(delim, start);
        if (pos == std::string_view::npos) {
            out.push_back(input.substr(start));
            break;
        }
        out.push_back(input.substr(start, pos - start));
        start = pos + 1;
    }
    return out;
}
''',
        "Preserves empty intermediate and trailing tokens without allocating any `std::string` copies.",
    ),
    (
        "cpp-sys-012",
        "algorithms",
        ["C++20", "concepts", "bitmask-enum", "type-safety"],
        False,
        "Use C++20 `concepts` to enable type-safe bitwise operators (`|`, `&`, `|=`, `has_flag`) ONLY for opt-in scoped `enum class` bitmasks without polluting unrelated enums.",
        r"""1. Why C++20 Concepts Solve Scoped Enum Flags Cleanly:
- Writing global `operator|` for every enum accidentally allows nonsense like `Color::Red | FileMode::Read` or bitwise ops on non-flag enums!
- Define an opt-in trait `template <typename E> inline constexpr bool enable_bitmask_v = false;` + `concept BitmaskEnum` requiring `std::is_enum_v<E> && enable_bitmask_v<E>`, casting cleanly via `std::underlying_type_t<E>`!""",
        r'''#include <type_traits>

template <typename E>
inline constexpr bool enable_bitmask_v = false;

template <typename E>
concept BitmaskEnum = std::is_enum_v<E> && enable_bitmask_v<E>;

template <BitmaskEnum E>
constexpr E operator|(E lhs, E rhs) noexcept {
    using U = std::underlying_type_t<E>;
    return static_cast<E>(static_cast<U>(lhs) | static_cast<U>(rhs));
}

template <BitmaskEnum E>
constexpr E operator&(E lhs, E rhs) noexcept {
    using U = std::underlying_type_t<E>;
    return static_cast<E>(static_cast<U>(lhs) & static_cast<U>(rhs));
}

template <BitmaskEnum E>
constexpr E& operator|=(E& lhs, E rhs) noexcept {
    lhs = lhs | rhs;
    return lhs;
}

template <BitmaskEnum E>
constexpr bool has_flag(E mask, E flag) noexcept {
    using U = std::underlying_type_t<E>;
    return (static_cast<U>(mask) & static_cast<U>(flag)) == static_cast<U>(flag);
}
''',
        "Constrains bitwise operators exclusively to opted-in `enum class` types via C++20 `BitmaskEnum` concepts.",
    ),
    (
        "cpp-sys-013",
        "algorithms",
        ["C++20", "DSU", "Union-Find", "graphs"],
        False,
        "Implement a high-speed Disjoint Set Union (Union-Find) class in C++20 with iterative path halving, union by size, and bounds checks.",
        r"""1. C++20 DSU Engineering:
- Flat `std::vector<std::uint32_t>` for `parent_` and `size_` maximizes CPU cache locality.
- Iterative path halving avoids stack overflow on deep trees; `std::swap` keeps smaller tree attached under larger tree for `O(alpha(N))` amortized performance!
2. Edge Cases & Trace:
- Calling `unite(a, b)` on already-connected nodes returns `false` without decrementing `components_`.
- Ideal for Kruskal's MST, island counting, and procedural room connectivity checks.""",
        r'''#include <cstdint>
#include <numeric>
#include <utility>
#include <vector>

class DisjointSet {
public:
    explicit DisjointSet(std::uint32_t n)
        : parent_(n), size_(n, 1u), components_(n) {
        std::iota(parent_.begin(), parent_.end(), 0u);
    }

    [[nodiscard]] std::uint32_t find(std::uint32_t x) noexcept {
        while (parent_[x] != x) {
            parent_[x] = parent_[parent_[x]];
            x = parent_[x];
        }
        return x;
    }

    bool unite(std::uint32_t a, std::uint32_t b) noexcept {
        std::uint32_t ra = find(a);
        std::uint32_t rb = find(b);
        if (ra == rb) return false;
        if (size_[ra] < size_[rb]) std::swap(ra, rb);
        parent_[rb] = ra;
        size_[ra] += size_[rb];
        --components_;
        return true;
    }

    [[nodiscard]] bool connected(std::uint32_t a, std::uint32_t b) noexcept {
        return find(a) == find(b);
    }

    [[nodiscard]] std::uint32_t components() const noexcept { return components_; }

private:
    std::vector<std::uint32_t> parent_;
    std::vector<std::uint32_t> size_;
    std::uint32_t components_;
};
''',
        "Uses compact `uint32_t` arrays with `std::iota`, iterative path halving, and union-by-size.",
    ),
    (
        "cpp-sys-014",
        "algorithms",
        ["C++20", "spinlock", "atomic", "concurrency", "TTAS"],
        False,
        "Implement a cache-friendly Test-and-Test-and-Set (TTAS) `SpinLock` in C++20 using `std::atomic<bool>` with proper `acquire`/`release` memory ordering and `std::atomic::wait`/`notify_one` (or yield) to reduce cache-line bouncing.",
        r"""1. Why Naive `exchange(true)` Spinlocks Thrash CPU Cores:
- Repeatedly executing atomic RMW (`exchange`) on a contended lock invalidates the cache line across ALL waiting cores (cache-coherency storm)!
- **TTAS pattern**: first attempt `exchange(true, acquire)`; if busy, spin on a **read-only** `load(relaxed)` loop (keeping the cache line Shared across cores!) and call `std::this_thread::yield()` until unlocked before retrying `exchange`!
- Satisfies C++ `BasicLockable` so it works seamlessly with `std::lock_guard<SpinLock>`!""",
        r'''#include <atomic>
#include <thread>

class SpinLock {
public:
    void lock() noexcept {
        for (;;) {
            if (!locked_.exchange(true, std::memory_order_acquire)) {
                return;
            }
            // Read-only spin keeps the cache line in Shared state across waiting cores
            while (locked_.load(std::memory_order_relaxed)) {
                std::this_thread::yield();
            }
        }
    }

    bool try_lock() noexcept {
        return !locked_.load(std::memory_order_relaxed) &&
               !locked_.exchange(true, std::memory_order_acquire);
    }

    void unlock() noexcept {
        locked_.store(false, std::memory_order_release);
    }

private:
    alignas(64) std::atomic<bool> locked_{false};
};
''',
        "Avoids cache-line bouncing via TTAS read-only spinning, isolates false sharing with `alignas(64)`, and satisfies `std::lock_guard`.",
    ),
    (
        "cpp-sys-015",
        "algorithms",
        ["C++20", "Signal", "observer", "RAII-connection", "game-dev"],
        False,
        "Implement a lightweight C++20 `Signal<Args...>` event dispatcher returning an RAII `ScopedConnection` that automatically unsubscribes on destruction and remains safe if a listener unsubscribes itself during `emit()`.",
        r"""1. Re-Entrant Observer Hazards:
- If a slot disconnects itself (or another slot!) inside `emit()`, erasing from the live `std::vector` invalidates iterators -> UB!
- Fix: Track `std::uint64_t id` per slot and mark disconnected slots as tombstones (`fn = nullptr`) during active `emit()` (tracked by `emitting_depth_`), compacting dead slots only when `emitting_depth_` drops back to `0`!
- Keep a `std::weak_ptr<State>` inside `ScopedConnection` so destroying the `Signal` BEFORE its `ScopedConnection` NEVER causes use-after-free!!""",
        r'''#include <algorithm>
#include <cstdint>
#include <functional>
#include <memory>
#include <utility>
#include <vector>

template <typename... Args>
class Signal {
    struct Slot {
        std::uint64_t id;
        std::function<void(Args...)> fn;
    };

    struct State {
        std::vector<Slot> slots;
        std::uint64_t next_id = 1;
        int emitting_depth = 0;

        void disconnect(std::uint64_t id) {
            for (auto& s : slots) {
                if (s.id == id) {
                    s.fn = nullptr;
                    break;
                }
            }
            if (emitting_depth == 0) compact();
        }

        void compact() {
            std::erase_if(slots, [](const Slot& s) { return !static_cast<bool>(s.fn); });
        }
    };

public:
    class ScopedConnection {
    public:
        ScopedConnection() noexcept = default;
        ScopedConnection(std::weak_ptr<State> state, std::uint64_t id) noexcept
            : state_(std::move(state)), id_(id) {}

        ScopedConnection(ScopedConnection&& other) noexcept
            : state_(std::move(other.state_)), id_(std::exchange(other.id_, 0)) {}

        ScopedConnection& operator=(ScopedConnection&& other) noexcept {
            if (this != &other) {
                reset();
                state_ = std::move(other.state_);
                id_ = std::exchange(other.id_, 0);
            }
            return *this;
        }

        ScopedConnection(const ScopedConnection&) = delete;
        ScopedConnection& operator=(const ScopedConnection&) = delete;
        ~ScopedConnection() { reset(); }

        void reset() noexcept {
            if (id_ != 0) {
                if (auto s = state_.lock()) s->disconnect(id_);
                id_ = 0;
            }
        }

    private:
        std::weak_ptr<State> state_;
        std::uint64_t id_ = 0;
    };

    Signal() : state_(std::make_shared<State>()) {}

    [[nodiscard]] ScopedConnection connect(std::function<void(Args...)> fn) {
        const std::uint64_t id = state_->next_id++;
        state_->slots.push_back(Slot{id, std::move(fn)});
        return ScopedConnection{state_, id};
    }

    void emit(Args... args) {
        ++state_->emitting_depth;
        const std::size_t count = state_->slots.size();
        for (std::size_t i = 0; i < count; ++i) {
            if (auto fn = state_->slots[i].fn) {
                fn(args...);
            }
        }
        if (--state_->emitting_depth == 0) state_->compact();
    }

private:
    std::shared_ptr<State> state_;
};
''',
        "Prevents both iterator invalidation during re-entrant `emit()` and dangling pointers when a `Signal` outlives or dies before its `ScopedConnection`.",
    ),
    (
        "cpp-sys-016",
        "algorithms",
        ["C++20", "Trie", "string_view", "prefix-search"],
        False,
        "Implement a compact ASCII/UTF-8 byte Trie in C++20 accepting `std::string_view` for zero-copy `insert`, `contains`, and `has_prefix` lookups with flat `std::vector` node pool allocation (zero per-node `new` fragmentation!).",
        r"""1. Pool-Allocated Trie Optimization:
- Allocating each Trie node individually with `std::make_unique<Node>()` fragments the heap and slows teardown!
- Store ALL nodes in one contiguous `std::vector<Node> pool_` addressed by `uint32_t` indices (`0` = root)!
- Works cleanly on arbitrary UTF-8 strings by indexing `uint8_t` bytes (`std::array<std::uint32_t, 256>` or compact edge list!). A small sorted edge vector per node keeps memory tiny even for large vocabularies!""",
        r'''#include <cstdint>
#include <string_view>
#include <utility>
#include <vector>

class CompactTrie {
public:
    CompactTrie() { nodes_.emplace_back(); }

    void insert(std::string_view word) {
        std::uint32_t cur = 0;
        for (char raw : word) {
            const auto ch = static_cast<std::uint8_t>(raw);
            std::uint32_t next = find_child(cur, ch);
            if (next == 0) {
                next = static_cast<std::uint32_t>(nodes_.size());
                nodes_.emplace_back();
                nodes_[cur].edges.emplace_back(ch, next);
            }
            cur = next;
        }
        nodes_[cur].terminal = true;
    }

    [[nodiscard]] bool contains(std::string_view word) const noexcept {
        const std::uint32_t node = walk(word);
        return node != kInvalid && nodes_[node].terminal;
    }

    [[nodiscard]] bool has_prefix(std::string_view prefix) const noexcept {
        return walk(prefix) != kInvalid;
    }

private:
    static constexpr std::uint32_t kInvalid = UINT32_MAX;

    struct Node {
        std::vector<std::pair<std::uint8_t, std::uint32_t>> edges;
        bool terminal = false;
    };

    [[nodiscard]] std::uint32_t find_child(std::uint32_t node, std::uint8_t ch) const noexcept {
        for (const auto& [k, idx] : nodes_[node].edges) {
            if (k == ch) return idx;
        }
        return 0;
    }

    [[nodiscard]] std::uint32_t walk(std::string_view sv) const noexcept {
        std::uint32_t cur = 0;
        for (char raw : sv) {
            const std::uint32_t next = find_child(cur, static_cast<std::uint8_t>(raw));
            if (next == 0) return kInvalid;
            cur = next;
        }
        return cur;
    }

    std::vector<Node> nodes_;
};
''',
        "Pools all nodes inside one contiguous `std::vector` and accepts `std::string_view` for zero-copy lookups.",
    ),
    (
        "cpp-sys-017",
        "algorithms",
        ["C++20", "RingBuffer", "std::optional", "fixed-capacity"],
        False,
        "Implement a generic fixed-capacity C++20 `RingBuffer<T, N>` (non-power-of-two friendly) with `try_push`, `try_pop` returning `std::optional<T>`, `size()`, and zero heap allocation.",
        r"""1. Clean C++20 Ring Buffer:
- Track `head_`, `tail_`, and `count_` explicitly so all `N` slots are usable!
- Use `std::array<std::optional<T>, N>` (or aligned storage) so non-default-constructible `T` types work cleanly without default-constructing `N` unused objects!
- Move out and `.reset()` popped slots immediately so destructors run deterministically when items are consumed!""",
        r'''#include <array>
#include <cstddef>
#include <optional>
#include <utility>

template <typename T, std::size_t N>
class RingBuffer {
    static_assert(N > 0, "RingBuffer capacity must be > 0");

public:
    bool try_push(T value) {
        if (count_ == N) return false;
        slots_[tail_].emplace(std::move(value));
        tail_ = (tail_ + 1u) % N;
        ++count_;
        return true;
    }

    std::optional<T> try_pop() {
        if (count_ == 0) return std::nullopt;
        std::optional<T> out(std::move(*slots_[head_]));
        slots_[head_].reset();
        head_ = (head_ + 1u) % N;
        --count_;
        return out;
    }

    [[nodiscard]] std::size_t size() const noexcept { return count_; }
    [[nodiscard]] bool empty() const noexcept { return count_ == 0; }
    [[nodiscard]] bool full() const noexcept { return count_ == N; }

private:
    std::array<std::optional<T>, N> slots_{};
    std::size_t head_ = 0;
    std::size_t tail_ = 0;
    std::size_t count_ = 0;
};
''',
        "Supports non-default-constructible types via `std::optional<T>` slots and destroys elements immediately upon popping.",
    ),
    (
        "cpp-sys-018",
        "algorithms",
        ["C++20", "IntervalMerge", "std::ranges", "scheduling"],
        False,
        "Implement an interval merger and overlap query in C++20 using `std::ranges::sort` cleanly over a `struct Interval { int start; int end; }`.",
        r"""1. Clean C++20 Ranges Design:
- Use `std::ranges::sort` with projection `&Interval::start` (or `<=>` default spaceship operator so ties sort by `end` deterministically!).
- Merge any interval with `cur.start <= merged.back().end`!
- Handle empty input cleanly without dereferencing `.front()`. 
2. Edge Cases & Trace:
- Touching intervals `[1, 3]` and `[3, 5]` merge cleanly into `[1, 5]`; disjoint sorted intervals remain untouched in exact `O(N log N)` time.""",
        r'''#include <algorithm>
#include <compare>
#include <vector>

struct Interval {
    int start = 0;
    int end = 0;
    auto operator<=>(const Interval&) const noexcept = default;
};

inline std::vector<Interval> merge_intervals(std::vector<Interval> intervals) {
    if (intervals.empty()) return {};
    std::ranges::sort(intervals);

    std::vector<Interval> merged;
    merged.reserve(intervals.size());
    merged.push_back(intervals.front());

    for (std::size_t i = 1; i < intervals.size(); ++i) {
        if (intervals[i].start <= merged.back().end) {
            merged.back().end = std::max(merged.back().end, intervals[i].end);
        } else {
            merged.push_back(intervals[i]);
        }
    }
    return merged;
}
''',
        "Takes input by value to sort in-place without mutating caller data, uses C++20 `<=>` and `std::ranges::sort`, and pre-reserves output capacity.",
    ),
    (
        "cpp-sys-019",
        "algorithms",
        ["C++20", "BloomFilter", "hashing", "bit-vector"],
        False,
        "Implement a compact C++20 `BloomFilter` using `std::vector<std::uint64_t>` bit storage and SplitMix64 double hashing (`h1 + i * h2`) over `std::string_view` keys.",
        r"""1. C++20 Bit-Packed Bloom Filter:
- Packing 64 bits per `uint64_t` avoids `std::vector<bool>` proxy pitfalls and stays crystal clear!
- Use FNV-1a 64-bit + SplitMix64 finalizer to derive two independent 64-bit hashes `(h1, h2 | 1ULL)` so `add` and `possibly_contains` are deterministic across compilers and platforms!
2. Edge Cases & Trace:
- Guards degenerate inputs (`expected_items == 0` or `fp_rate` out of `(0, 1)`) cleanly and packs 64 bits per `uint64_t` word for fast L1-cache bit tests.""",
        r'''#include <cmath>
#include <cstddef>
#include <cstdint>
#include <string_view>
#include <vector>

class BloomFilter {
public:
    BloomFilter(std::size_t expected_items, double fp_rate = 0.01) {
        const double n = expected_items > 0 ? static_cast<double>(expected_items) : 1.0;
        const double p = (fp_rate > 0.0 && fp_rate < 1.0) ? fp_rate : 0.01;
        const double ln2 = std::log(2.0);
        num_bits_ = static_cast<std::size_t>(std::ceil(-(n * std::log(p)) / (ln2 * ln2)));
        if (num_bits_ < 64) num_bits_ = 64;
        num_hashes_ = static_cast<std::size_t>(std::round((static_cast<double>(num_bits_) / n) * ln2));
        if (num_hashes_ < 1) num_hashes_ = 1;
        words_.assign((num_bits_ + 63u) / 64u, 0ULL);
    }

    void add(std::string_view key) noexcept {
        const auto [h1, h2] = hash_pair(key);
        for (std::size_t i = 0; i < num_hashes_; ++i) {
            const std::size_t bit = static_cast<std::size_t>((h1 + i * h2) % num_bits_);
            words_[bit >> 6] |= (1ULL << (bit & 63u));
        }
    }

    [[nodiscard]] bool possibly_contains(std::string_view key) const noexcept {
        const auto [h1, h2] = hash_pair(key);
        for (std::size_t i = 0; i < num_hashes_; ++i) {
            const std::size_t bit = static_cast<std::size_t>((h1 + i * h2) % num_bits_);
            if ((words_[bit >> 6] & (1ULL << (bit & 63u))) == 0ULL) return false;
        }
        return true;
    }

private:
    static std::uint64_t splitmix64(std::uint64_t x) noexcept {
        x += 0x9E3779B97F4A7C15ULL;
        x = (x ^ (x >> 30)) * 0xBF58476D1CE4E5B9ULL;
        x = (x ^ (x >> 27)) * 0x94D049BB133111EBULL;
        return x ^ (x >> 31);
    }

    static std::pair<std::uint64_t, std::uint64_t> hash_pair(std::string_view sv) noexcept {
        std::uint64_t fnv = 14695981039346656037ULL;
        for (char c : sv) {
            fnv ^= static_cast<std::uint8_t>(c);
            fnv *= 1099511628211ULL;
        }
        const std::uint64_t h1 = splitmix64(fnv);
        const std::uint64_t h2 = splitmix64(fnv ^ 0xA5A5A5A5A5A5A5A5ULL) | 1ULL;
        return {h1, h2};
    }

    std::size_t num_bits_ = 64;
    std::size_t num_hashes_ = 1;
    std::vector<std::uint64_t> words_;
};
''',
        "Computes optimal bit/hash sizing from `(expected_items, fp_rate)` and uses portable FNV-1a + SplitMix64 double hashing.",
    ),
    (
        "cpp-sys-020",
        "algorithms",
        ["C++20", "intrusive-refcount", "smart-pointer", "RAII"],
        True,
        "Implement a thread-safe intrusive reference-counted smart pointer (`IntrusiveRefBase` + `IntrusivePtr<T>`) in C++20 using proper `relaxed` increment and `acq_rel` decrement memory ordering before `delete`.",
        r"""1. Reference Counting Memory-Ordering Rules (Subtle Concurrency Trap!):
- Incrementing refcount only needs **`std::memory_order_relaxed`** (the caller already holds a valid reference so no reordering can resurrect a dead object!).
- Decrementing refcount MUST use **`std::memory_order_acq_rel`** (or `release` + `atomic_thread_fence(acquire)` before `delete`) so ALL writes to the object on other threads happen-before the destructor runs on the final thread!
- Handle self-assignment (`if (this != &other)` or copy-and-swap) cleanly!""",
        r'''#include <atomic>
#include <cstdint>
#include <utility>

class IntrusiveRefBase {
public:
    virtual ~IntrusiveRefBase() = default;

    void add_ref() const noexcept {
        ref_count_.fetch_add(1u, std::memory_order_relaxed);
    }

    void release_ref() const noexcept {
        if (ref_count_.fetch_sub(1u, std::memory_order_acq_rel) == 1u) {
            delete this;
        }
    }

    [[nodiscard]] std::uint32_t use_count() const noexcept {
        return ref_count_.load(std::memory_order_relaxed);
    }

private:
    mutable std::atomic<std::uint32_t> ref_count_{0u};
};

template <typename T>
class IntrusivePtr {
public:
    IntrusivePtr() noexcept = default;
    explicit IntrusivePtr(T* ptr) noexcept : ptr_(ptr) {
        if (ptr_) ptr_->add_ref();
    }

    IntrusivePtr(const IntrusivePtr& other) noexcept : ptr_(other.ptr_) {
        if (ptr_) ptr_->add_ref();
    }

    IntrusivePtr(IntrusivePtr&& other) noexcept : ptr_(std::exchange(other.ptr_, nullptr)) {}

    IntrusivePtr& operator=(IntrusivePtr other) noexcept {
        std::swap(ptr_, other.ptr_);
        return *this;
    }

    ~IntrusivePtr() noexcept {
        if (ptr_) ptr_->release_ref();
    }

    [[nodiscard]] T* get() const noexcept { return ptr_; }
    [[nodiscard]] T& operator*() const noexcept { return *ptr_; }
    [[nodiscard]] T* operator->() const noexcept { return ptr_; }
    [[nodiscard]] explicit operator bool() const noexcept { return ptr_ != nullptr; }

private:
    T* ptr_ = nullptr;
};
''',
        "Eliminates separate control-block heap allocations while preserving exact `relaxed`/`acq_rel` thread-safety and copy-and-swap self-assignment safety.",
    ),
]

EXAMPLES: list[CodingExample] = [
    CodingExample(
        id=eid,
        domain="C++",
        task_type=ttype,
        difficulty="master",
        thinking_style="medium",
        subtopics=subtopics,
        eval_split=is_eval,
        user_prompt=prompt,
        thinking=thinking,
        answer=f"```cpp\n{code.strip()}\n```\n\n{expl}",
    )
    for eid, ttype, subtopics, is_eval, prompt, thinking, code, expl in _SPECS
]
