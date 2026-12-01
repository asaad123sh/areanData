"""35 Distinct Master-Class C# (.NET 8/9) & Unity 6000 (Unity 6) Engineering Examples (15 C# + 20 Unity 6)."""

from __future__ import annotations

from builder.schema import CodingExample

# (id, domain, task_type, subtopics, eval_split, prompt, thinking, answer)
_SPECS: list[tuple[str, str, str, list[str], bool, str, str, str]] = [
    # ==================== 15 C# (.NET 8 / 9) EXAMPLES ====================
    (
        "cs-exp-001",
        "C#",
        "feature_engineering",
        ["C#-12", "Channel", "producer-consumer", "backpressure"],
        False,
        "Implement a bounded async producer-consumer pipeline in C# (.NET 8) using `System.Threading.Channels.Channel.CreateBounded<T>` with `BoundedChannelFullMode.Wait`, multiple concurrent worker tasks, and graceful `CancellationToken` drain.",
        r"""1. Why `Channel<T>` Beats `BlockingCollection<T>` in Async .NET:
- `BlockingCollection<T>` blocks OS thread-pool threads during waits, risking thread-pool starvation under heavy load!
- `Channel.CreateBounded<T>` applies true async backpressure (`BoundedChannelFullMode.Wait`) so fast producers pause asynchronously until workers free capacity, with zero wasted threads!
- Workers loop cleanly over `await foreach (var item in reader.ReadAllAsync(ct))` and exit naturally once the producer calls `writer.Complete()`.
- Always propagate `CancellationToken` into both `WriteAsync` and `ReadAllAsync` so shutdown cancels promptly.""",
        r"""```csharp
using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Channels;
using System.Threading.Tasks;

public sealed class BoundedWorkPipeline<T>
{
    private readonly Channel<T> _channel;

    public BoundedWorkPipeline(int capacity = 256)
    {
        ArgumentOutOfRangeException.ThrowIfNegativeOrZero(capacity);
        _channel = Channel.CreateBounded<T>(new BoundedChannelOptions(capacity)
        {
            FullMode = BoundedChannelFullMode.Wait,
            SingleWriter = false,
            SingleReader = false,
        });
    }

    public ValueTask EnqueueAsync(T item, CancellationToken ct = default)
        => _channel.Writer.WriteAsync(item, ct);

    public void Complete() => _channel.Writer.TryComplete();

    public Task RunWorkersAsync(int workerCount, Func<T, CancellationToken, ValueTask> handler, CancellationToken ct = default)
    {
        ArgumentOutOfRangeException.ThrowIfNegativeOrZero(workerCount);
        var tasks = new List<Task>(workerCount);
        for (int i = 0; i < workerCount; i++)
        {
            tasks.Add(Task.Run(async () =>
            {
                await foreach (var item in _channel.Reader.ReadAllAsync(ct).ConfigureAwait(false))
                {
                    await handler(item, ct).ConfigureAwait(false);
                }
            }, ct));
        }
        return Task.WhenAll(tasks);
    }
}
```""",
    ),
    (
        "cs-exp-002",
        "C#",
        "optimization",
        ["C#-12", "Span", "zero-allocation", "parsing"],
        False,
        "Write a zero-allocation CSV key-value line parser in C# (.NET 8) using `ReadOnlySpan<char>` and `int.TryParse` that extracts `(string key, int value)` pairs without `string.Split()` array allocations.",
        r"""1. Zero-Allocation Parsing with `ReadOnlySpan<char>`:
- Calling `line.Split(',')` allocates a `string[]` plus a new heap `string` for every single token — devastating GC Gen0 throughput inside tight loops or game-server tick handlers!
- Slicing a `ReadOnlySpan<char>` via `IndexOf(',')` and `IndexOf('=')` performs ZERO heap allocations for delimiters, whitespace trimming (`Trim()`), or numeric parsing (`int.TryParse(valSpan, out int v)`)!
- Guard empty slices, missing `'='`, and non-integer values cleanly without throwing exceptions on malformed rows.""",
        r"""```csharp
using System;
using System.Globalization;

public static class SpanKvParser
{
    /// <summary>Parses "k1=10, k2=42" with zero intermediate Split() allocations.</summary>
    public static int SumMatchingValues(ReadOnlySpan<char> line, ReadOnlySpan<char> targetKey)
    {
        int sum = 0;
        while (!line.IsEmpty)
        {
            int comma = line.IndexOf(',');
            ReadOnlySpan<char> pair = comma >= 0 ? line[..comma] : line;
            line = comma >= 0 ? line[(comma + 1)..] : ReadOnlySpan<char>.Empty;

            int eq = pair.IndexOf('=');
            if (eq <= 0) continue;

            ReadOnlySpan<char> key = pair[..eq].Trim();
            ReadOnlySpan<char> val = pair[(eq + 1)..].Trim();
            if (key.Equals(targetKey, StringComparison.Ordinal) &&
                int.TryParse(val, NumberStyles.Integer, CultureInfo.InvariantCulture, out int parsed))
            {
                sum += parsed;
            }
        }
        return sum;
    }
}
```""",
    ),
    (
        "cs-exp-003",
        "C#",
        "feature_engineering",
        ["C#-12", "Result-pattern", "records", "error-handling"],
        False,
        "Implement a lightweight discriminated-union `Result<T>` struct in C# (.NET 8) with `Map`, `Bind`, and `Match` helpers so domain logic propagates expected failures without expensive exception-throwing control flow.",
        r"""1. Why Exceptions Shouldn't Drive Expected Business Outcomes:
- Stack-trace capture makes throwing exceptions orders of magnitude slower than returning typed results, and hides expected error paths from method signatures!
- A `readonly record struct Result<T>` allocates ZERO heap objects on the happy path!
- Guard against invalid `default(Result<T>)` states by treating `_isSuccess` as `false` with a non-null fallback error message if uninitialized!""",
        r"""```csharp
using System;

public readonly record struct AppError(string Code, string Message);

public readonly struct Result<T>
{
    private readonly T? _value;
    private readonly AppError _error;
    public bool IsSuccess { get; }

    private Result(T value) { IsSuccess = true; _value = value; _error = default; }
    private Result(AppError error) { IsSuccess = false; _value = default; _error = error; }

    public static Result<T> Ok(T value) => new(value);
    public static Result<T> Fail(string code, string message) => new(new AppError(code, message));

    public Result<TOut> Map<TOut>(Func<T, TOut> mapper)
        => IsSuccess ? Result<TOut>.Ok(mapper(_value!)) : Result<TOut>.Fail(_error.Code, _error.Message);

    public Result<TOut> Bind<TOut>(Func<T, Result<TOut>> binder)
        => IsSuccess ? binder(_value!) : Result<TOut>.Fail(_error.Code, _error.Message);

    public TOut Match<TOut>(Func<T, TOut> onSuccess, Func<AppError, TOut> onFailure)
        => IsSuccess ? onSuccess(_value!) : onFailure(_error);
}
```""",
    ),
    (
        "cs-exp-004",
        "C#",
        "feature_engineering",
        ["C#-12", "PeriodicTimer", "BackgroundService", "cancellation"],
        False,
        "Implement a leak-free async polling loop in C# (.NET 8) using `PeriodicTimer` instead of `Task.Delay` or `System.Timers.Timer`, ensuring non-overlapping ticks and clean disposal on `CancellationToken`.",
        r"""1. Why `PeriodicTimer` Beats `System.Timers.Timer` and `Task.Delay`:
- `System.Timers.Timer` fires overlapping callbacks on ThreadPool threads if a tick runs slower than the interval, causing race conditions!
- `PeriodicTimer` NEVER overlaps ticks, allocates zero `TimerCallback` closures per tick, and cleanly returns `false` (or throws `OperationCanceledException`) when canceled!
- Wrap per-tick work in `try/catch` (excluding `OperationCanceledException` when `ct.IsCancellationRequested`) so one transient outage never kills the background service permanently.""",
        r"""```csharp
using System;
using System.Threading;
using System.Threading.Tasks;

public static class PeriodicRunner
{
    public static async Task RunAsync(
        TimeSpan interval,
        Func<CancellationToken, Task> tickWork,
        Action<Exception> onError,
        CancellationToken ct)
    {
        using var timer = new PeriodicTimer(interval);
        try
        {
            while (await timer.WaitForNextTickAsync(ct).ConfigureAwait(false))
            {
                try
                {
                    await tickWork(ct).ConfigureAwait(false);
                }
                catch (OperationCanceledException) when (ct.IsCancellationRequested)
                {
                    throw;
                }
                catch (Exception ex)
                {
                    onError(ex);
                }
            }
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            // Expected graceful shutdown
        }
    }
}
```""",
    ),
    (
        "cs-exp-005",
        "C#",
        "optimization",
        ["C#-12", "ArrayPool", "IDisposable", "zero-GC"],
        False,
        "Write a safe `PooledBuffer<T>` `ref struct` (or disposable wrapper) over `ArrayPool<T>.Shared` in C# (.NET 8) that guarantees buffers are ALWAYS returned to the pool even on exceptions and clears reference-type slots to prevent GC leaks.",
        r"""1. `ArrayPool<T>.Shared` Pitfalls:
- `ArrayPool<T>.Shared.Rent(n)` may return an array **LARGER** than `n` (rounded up to power-of-two bucket!) — NEVER pass the whole array to serializers; always slice `.AsSpan(0, Length)` / `.AsMemory(0, Length)`!
- Always pass `clearArray: RuntimeHelpers.IsReferenceOrContainsReferences<T>()` to `Return()` so pooled arrays don't hold stale object references alive in Gen2!
- Guard double-`Dispose()` by nulling `_array` before returning it!""",
        r"""```csharp
using System;
using System.Buffers;
using System.Runtime.CompilerServices;

public struct PooledBuffer<T> : IDisposable
{
    private T[]? _array;
    public int Length { get; }

    public PooledBuffer(int length)
    {
        ArgumentOutOfRangeException.ThrowIfNegative(length);
        Length = length;
        _array = length == 0 ? Array.Empty<T>() : ArrayPool<T>.Shared.Rent(length);
    }

    public Span<T> Span => _array is null ? throw new ObjectDisposedException(nameof(PooledBuffer<T>)) : _array.AsSpan(0, Length);
    public Memory<T> Memory => _array is null ? throw new ObjectDisposedException(nameof(PooledBuffer<T>)) : _array.AsMemory(0, Length);

    public void Dispose()
    {
        T[]? arr = _array;
        _array = null;
        if (arr is not null && arr.Length > 0)
        {
            ArrayPool<T>.Shared.Return(arr, clearArray: RuntimeHelpers.IsReferenceOrContainsReferences<T>());
        }
    }
}
```""",
    ),
    (
        "cs-exp-006",
        "C#",
        "feature_engineering",
        ["C#-12", "System.Text.Json", "source-generation", "AOT"],
        False,
        "Configure `System.Text.Json` Source Generation (`JsonSerializerContext`) in C# (.NET 8) for Native AOT / IL2CPP compatibility with camelCase naming and case-insensitive enum deserialization without reflection.",
        r"""1. Why Reflection-Based `JsonSerializer` Breaks Native AOT & Unity IL2CPP:
- Reflection-based serialization inspects metadata at runtime (slow startup + breaks under trimming/AOT!).
- Declaring a `partial class AppJsonContext : JsonSerializerContext` annotated with `[JsonSourceGenerationOptions(...)]` and `[JsonSerializable(typeof(...))]` generates zero-reflection C# serializer code at compile time!
- Always pass `AppJsonContext.Default.OrderEvent` explicitly into `JsonSerializer.Serialize` / `Deserialize`.""",
        r"""```csharp
using System;
using System.Text.Json;
using System.Text.Json.Serialization;

public enum OrderStatus { Pending, Paid, Shipped }

public sealed record OrderEvent(
    long OrderId,
    string CustomerEmail,
    int TotalCents,
    OrderStatus Status);

[JsonSourceGenerationOptions(
    PropertyNamingPolicy = JsonKnownNamingPolicy.CamelCase,
    DefaultIgnoreCondition = JsonIgnoreCondition.WhenWritingNull,
    UseStringEnumConverter = true)]
[JsonSerializable(typeof(OrderEvent))]
public partial class AppJsonContext : JsonSerializerContext { }

public static class OrderCodec
{
    public static string Encode(OrderEvent evt)
        => JsonSerializer.Serialize(evt, AppJsonContext.Default.OrderEvent);

    public static OrderEvent? Decode(ReadOnlySpan<byte> utf8Json)
        => JsonSerializer.Deserialize(utf8Json, AppJsonContext.Default.OrderEvent);
}
```""",
    ),
    (
        "cs-exp-007",
        "C#",
        "concurrency",
        ["C#-12", "SemaphoreSlim", "keyed-lock", "async"],
        False,
        "Implement a leak-free async Keyed Lock (`AsyncKeyedLock<TKey>`) in C# (.NET 8) so concurrent requests for the SAME user ID serialize cleanly while different user IDs execute in full parallel without leaking `SemaphoreSlim` entries.",
        r"""1. Why Naive `ConcurrentDictionary<TKey, SemaphoreSlim>` Leaks Forever:
- Inserting a `SemaphoreSlim` per user ID without reference counting leaks one semaphore for every user who ever calls the API!
- Fix: Track an internal ref-counted `Entry { SemaphoreSlim Gate; int RefCount; }` under a brief fast dictionary lock (`lock (_entries)`), incrementing `RefCount` before `await Gate.WaitAsync(ct)` and decrementing + removing + disposing when `RefCount == 0` in `finally` (including if `WaitAsync` throws `OperationCanceledException`!).""",
        r"""```csharp
using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

public sealed class AsyncKeyedLock<TKey> where TKey : notnull
{
    private sealed class Entry { public readonly SemaphoreSlim Gate = new(1, 1); public int Refs; }
    private readonly Dictionary<TKey, Entry> _entries = new();

    public async ValueTask<IDisposable> AcquireAsync(TKey key, CancellationToken ct = default)
    {
        Entry entry;
        lock (_entries)
        {
            if (!_entries.TryGetValue(key, out entry!))
            {
                entry = new Entry();
                _entries[key] = entry;
            }
            entry.Refs++;
        }

        try
        {
            await entry.Gate.WaitAsync(ct).ConfigureAwait(false);
            return new Releaser(this, key, entry);
        }
        catch
        {
            ReleaseRefOnly(key, entry);
            throw;
        }
    }

    private void ReleaseRefOnly(TKey key, Entry entry)
    {
        lock (_entries)
        {
            if (--entry.Refs == 0)
            {
                _entries.Remove(key);
                entry.Gate.Dispose();
            }
        }
    }

    private void Release(TKey key, Entry entry)
    {
        entry.Gate.Release();
        ReleaseRefOnly(key, entry);
    }

    private sealed class Releaser(AsyncKeyedLock<TKey> owner, TKey key, Entry entry) : IDisposable
    {
        private int _disposed;
        public void Dispose()
        {
            if (Interlocked.Exchange(ref _disposed, 1) == 0)
                owner.Release(key, entry);
        }
    }
}
```""",
    ),
    (
        "cs-exp-008",
        "C#",
        "bug_hunt",
        ["C#-12", "HttpClient", "socket-exhaustion", "IHttpClientFactory"],
        False,
        "Explain why `using var client = new HttpClient()` inside a request handler causes `TIME_WAIT` socket exhaustion in .NET, and show the modern `SocketsHttpHandler` + `PooledConnectionLifetime` fix.",
        r"""1. Exact Root Cause of `HttpClient` Socket Exhaustion:
- Disposing `HttpClient` closes its underlying `HttpMessageHandler`, tearing down TCP connections into OS `TIME_WAIT` (~60–240s) until ephemeral ports run dry!
- Conversely, a single static `new HttpClient()` with default settings NEVER observes DNS record changes for long-lived connections!
- **Modern .NET 8 Fix**: Either use `IHttpClientFactory` (DI) OR share one static `HttpClient` backed by `SocketsHttpHandler { PooledConnectionLifetime = TimeSpan.FromMinutes(2) }` — giving BOTH connection pooling AND automatic DNS refresh!""",
        r"""```csharp
using System;
using System.Net.Http;

public static class SharedHttp
{
    private static readonly SocketsHttpHandler Handler = new()
    {
        PooledConnectionLifetime = TimeSpan.FromMinutes(2),
        PooledConnectionIdleTimeout = TimeSpan.FromMinutes(1),
        MaxConnectionsPerServer = 64,
    };

    // Safe singleton: reuses pooled sockets AND refreshes DNS every 2 minutes.
    public static HttpClient Client { get; } = new(Handler, disposeHandler: false)
    {
        Timeout = TimeSpan.FromSeconds(15),
    };
}
```

In ASP.NET Core apps, register typed clients with `builder.Services.AddHttpClient<PaymentClient>()` which manages handler pooling and DNS rotation automatically.""",
    ),
    (
        "cs-exp-009",
        "C#",
        "feature_engineering",
        ["C#-12", "TimeProvider", "testability", "deterministic-tests"],
        False,
        "Use .NET 8's built-in `TimeProvider` abstraction to write a deterministic, unit-testable TTL cache (`TtlCache<TKey, TValue>`) without `DateTime.UtcNow` or `Thread.Sleep` in tests.",
        r"""1. Why `TimeProvider` (.NET 8+) Replaces Custom `IClock` Interfaces:
- Calling `DateTimeOffset.UtcNow` directly forces unit tests to sleep or hack system clocks!
- Injecting `TimeProvider` (defaulting to `TimeProvider.System`) lets production use real monotonic timestamps (`GetTimestamp()` / `GetElapsedTime()`) AND lets unit tests pass `FakeTimeProvider` and call `fakeTime.Advance(TimeSpan.FromMinutes(5))` instantly!
- Using `GetTimestamp()` instead of wall-clock `UtcNow` also makes TTL immune to NTP clock jumps!""",
        r"""```csharp
using System;
using System.Collections.Concurrent;

public sealed class TtlCache<TKey, TValue> where TKey : notnull
{
    private readonly record struct CacheEntry(TValue Value, long CreatedStamp, TimeSpan Ttl);
    private readonly ConcurrentDictionary<TKey, CacheEntry> _map = new();
    private readonly TimeProvider _time;

    public TtlCache(TimeProvider? timeProvider = null)
        => _time = timeProvider ?? TimeProvider.System;

    public void Set(TKey key, TValue value, TimeSpan ttl)
    {
        ArgumentOutOfRangeException.ThrowIfLessThanOrEqual(ttl, TimeSpan.Zero);
        _map[key] = new CacheEntry(value, _time.GetTimestamp(), ttl);
    }

    public bool TryGet(TKey key, out TValue value)
    {
        if (_map.TryGetValue(key, out var entry))
        {
            if (_time.GetElapsedTime(entry.CreatedStamp) < entry.Ttl)
            {
                value = entry.Value;
                return true;
            }
            _map.TryRemove(key, out _);
        }
        value = default!;
        return false;
    }
}
```""",
    ),
    (
        "cs-exp-010",
        "C#",
        "feature_engineering",
        ["C#-12", "IAsyncEnumerable", "streaming", "EnumeratorCancellation"],
        False,
        "Implement a paginated HTTP/DB cursor streamer returning `IAsyncEnumerable<T>` in C# (.NET 8) with proper `[EnumeratorCancellation]` attribute so `WithCancellation(ct)` propagates cleanly to every page fetch.",
        r"""1. Subtle `[EnumeratorCancellation]` Bug in C#:
- If you forget `[EnumeratorCancellation]` on the `CancellationToken ct = default` parameter of an `async IAsyncEnumerable<T>` iterator method, callers using `stream.WithCancellation(myCt)` will silently pass `CancellationToken.None` instead of `myCt`!
- Always annotate `[EnumeratorCancellation] CancellationToken ct = default` and `yield return` items one by one as each page arrives so consumers process millions of rows in `O(pageSize)` memory!""",
        r"""```csharp
using System;
using System.Collections.Generic;
using System.Runtime.CompilerServices;
using System.Threading;
using System.Threading.Tasks;

public sealed record PageResult<T>(IReadOnlyList<T> Items, string? NextCursor);

public static class CursorStreamer
{
    public static async IAsyncEnumerable<T> StreamAllPagesAsync<T>(
        Func<string?, CancellationToken, Task<PageResult<T>>> fetchPage,
        [EnumeratorCancellation] CancellationToken ct = default)
    {
        string? cursor = null;
        do
        {
            ct.ThrowIfCancellationRequested();
            PageResult<T> page = await fetchPage(cursor, ct).ConfigureAwait(false);
            foreach (T item in page.Items)
            {
                yield return item;
            }
            cursor = page.NextCursor;
        }
        while (!string.IsNullOrEmpty(cursor));
    }
}
```""",
    ),
    (
        "cs-exp-011",
        "C#",
        "security_audit",
        ["C#-12", "PBKDF2", "password-hashing", "CryptographicOperations"],
        False,
        "Write a production password hashing & verification utility in pure .NET 8 (`Rfc2898DeriveBytes.Pbkdf2` + SHA-512 + 16-byte `RandomNumberGenerator` salt + `CryptographicOperations.FixedTimeEquals`) with zero external packages.",
        r"""1. .NET 8 Password Hashing Best Practices:
- Use static one-shot `Rfc2898DeriveBytes.Pbkdf2(password, salt, iterations: 210_000, HashAlgorithmName.SHA512, outputLength: 32)` (OWASP 2024+ PBKDF2-HMAC-SHA512 recommendation!).
- Encode `$pbkdf2-sha512$<iterations>$<base64Salt>$<base64Hash>` so future iteration bumps remain backward-compatible!
- Compare hashes STRICTLY with `CryptographicOperations.FixedTimeEquals` (never `SequenceEqual`!).""",
        r"""```csharp
using System;
using System.Security.Cryptography;

public static class PasswordHasher
{
    private const int DefaultIterations = 210_000;
    private const int SaltBytes = 16;
    private const int HashBytes = 32;

    public static string Hash(string password)
    {
        ArgumentException.ThrowIfNullOrEmpty(password);
        byte[] salt = RandomNumberGenerator.GetBytes(SaltBytes);
        byte[] hash = Rfc2898DeriveBytes.Pbkdf2(password, salt, DefaultIterations, HashAlgorithmName.SHA512, HashBytes);
        return $"$pbkdf2-sha512${DefaultIterations}${Convert.ToBase64String(salt)}${Convert.ToBase64String(hash)}";
    }

    public static bool Verify(string password, string encoded)
    {
        if (string.IsNullOrEmpty(password) || string.IsNullOrEmpty(encoded)) return false;
        string[] parts = encoded.Split('$', StringSplitOptions.RemoveEmptyEntries);
        if (parts.Length != 4 || parts[0] != "pbkdf2-sha512") return false;
        if (!int.TryParse(parts[1], out int iterations) || iterations < 100_000) return false;

        try
        {
            byte[] salt = Convert.FromBase64String(parts[2]);
            byte[] expected = Convert.FromBase64String(parts[3]);
            byte[] actual = Rfc2898DeriveBytes.Pbkdf2(password, salt, iterations, HashAlgorithmName.SHA512, expected.Length);
            return CryptographicOperations.FixedTimeEquals(actual, expected);
        }
        catch (FormatException)
        {
            return false;
        }
    }
}
```""",
    ),
    (
        "cs-exp-012",
        "C#",
        "optimization",
        ["C#-12", "FrozenDictionary", "read-heavy", "lookup"],
        False,
        "Explain when `FrozenDictionary<TKey, TValue>` (.NET 8 `System.Collections.Frozen`) outperforms `Dictionary<TKey, TValue>` and `ImmutableDictionary<TKey, TValue>`, with a startup-initialized command routing table example.",
        r"""1. Exact Trade-Offs of `FrozenDictionary`:
- `ImmutableDictionary` uses an AVL tree (`O(log N)` lookups with pointer chasing — noticeably slower on hot paths!).
- `FrozenDictionary` pays a slightly higher one-time build cost at startup to analyze keys and select an optimal hash/bucket strategy, delivering **faster read lookups than even `Dictionary<TKey, TValue>`**, thread-safe lock-free concurrent reads, and zero mutation risk!
- Use ONLY for write-once / read-many tables (route maps, opcode dispatchers, localization tables, game item catalogs) — NEVER rebuild per request!""",
        r"""```csharp
using System;
using System.Collections.Frozen;
using System.Collections.Generic;

public sealed class CommandRouter
{
    private readonly FrozenDictionary<string, Func<string[], int>> _routes;

    public CommandRouter(IEnumerable<KeyValuePair<string, Func<string[], int>>> handlers)
    {
        _routes = handlers.ToFrozenDictionary(StringComparer.OrdinalIgnoreCase);
    }

    public bool TryDispatch(string command, string[] args, out int exitCode)
    {
        if (_routes.TryGetValue(command, out var handler))
        {
            exitCode = handler(args);
            return true;
        }
        exitCode = -1;
        return false;
    }
}
```""",
    ),
    (
        "cs-exp-013",
        "C#",
        "feature_engineering",
        ["C#-12", "PriorityQueue", "Dijkstra", "graph"],
        False,
        "Implement clean shortest-path Dijkstra in C# (.NET 8) using the built-in `PriorityQueue<TElement, TPriority>` with lazy stale-entry skipping and path reconstruction.",
        r"""1. Built-In .NET `PriorityQueue<int, float>` Pattern:
- .NET's `PriorityQueue` is an array-backed 4-ary min-heap without `DecreaseKey`, so push improved `(neighbor, newDist)` pairs and skip popped entries where `dist > best[u]`!
- Reject negative edge weights explicitly (`ArgumentOutOfRangeException`) because Dijkstra assumes non-negative costs!
- Reconstruct the path by walking `prev[]` backwards and reversing cleanly.""",
        r"""```csharp
using System;
using System.Collections.Generic;

public readonly record struct WeightedEdge(int To, float Weight);

public static class DijkstraSolver
{
    public static (float Distance, List<int> Path) FindShortestPath(
        IReadOnlyList<IReadOnlyList<WeightedEdge>> graph,
        int start,
        int goal)
    {
        int n = graph.Count;
        float[] dist = new float[n];
        int[] prev = new int[n];
        Array.Fill(dist, float.PositiveInfinity);
        Array.Fill(prev, -1);

        var pq = new PriorityQueue<int, float>();
        dist[start] = 0f;
        pq.Enqueue(start, 0f);

        while (pq.TryDequeue(out int u, out float d))
        {
            if (d > dist[u]) continue;
            if (u == goal) break;

            foreach (var edge in graph[u])
            {
                if (edge.Weight < 0f)
                    throw new ArgumentOutOfRangeException(nameof(graph), "Dijkstra requires non-negative edge weights.");
                float nd = d + edge.Weight;
                if (nd < dist[edge.To])
                {
                    dist[edge.To] = nd;
                    prev[edge.To] = u;
                    pq.Enqueue(edge.To, nd);
                }
            }
        }

        if (float.IsPositiveInfinity(dist[goal]))
            return (float.PositiveInfinity, new List<int>());

        var path = new List<int>();
        for (int cur = goal; cur != -1; cur = prev[cur]) path.Add(cur);
        path.Reverse();
        return (dist[goal], path);
    }
}
```""",
    ),
    (
        "cs-exp-014",
        "C#",
        "feature_engineering",
        ["C#-12", "Parallel.ForEachAsync", "bounded-concurrency", "rate-limit"],
        False,
        "Process a large collection of URLs or records in C# (.NET 8) with bounded concurrency (`MaxDegreeOfParallelism = 8`) using `Parallel.ForEachAsync` while collecting results thread-safely without unbounded `Task.WhenAll` spikes.",
        r"""1. Why `Task.WhenAll(items.Select(FetchAsync))` Crashes on 10,000 Items:
- Launching 10,000 concurrent async HTTP calls simultaneously exhausts sockets, memory, and downstream DB connection pools!
- `Parallel.ForEachAsync` (.NET 6+/8) accepts `ParallelOptions { MaxDegreeOfParallelism = 8, CancellationToken = ct }`, naturally keeping at most 8 tasks in flight at any instant with clean cancellation propagation!""",
        r"""```csharp
using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

public static class BoundedBatchProcessor
{
    public static async Task<List<TResult>> ProcessAsync<TInput, TResult>(
        IEnumerable<TInput> items,
        Func<TInput, CancellationToken, ValueTask<TResult>> worker,
        int maxConcurrency = 8,
        CancellationToken ct = default)
    {
        ArgumentOutOfRangeException.ThrowIfNegativeOrZero(maxConcurrency);
        var bag = new ConcurrentBag<TResult>();

        var opts = new ParallelOptions
        {
            MaxDegreeOfParallelism = maxConcurrency,
            CancellationToken = ct,
        };

        await Parallel.ForEachAsync(items, opts, async (item, token) =>
        {
            TResult result = await worker(item, token).ConfigureAwait(false);
            bag.Add(result);
        }).ConfigureAwait(false);

        return new List<TResult>(bag);
    }
}
```""",
    ),
    (
        "cs-exp-015",
        "C#",
        "architecture",
        ["C#-12", "Primary-Constructors", "Dependency-Injection", "ASP.NET-Core"],
        True,
        "Explain the subtle field-capture and mutability pitfall of C# 12 Primary Constructors on classes (vs records) in ASP.NET Core services, and show the clean defensive pattern to guarantee read-only injected dependencies.",
        r"""1. Subtle C# 12 Primary Constructor Trap:
- On a `record`, primary constructor parameters generate `public init` properties automatically.
- On a regular **`class`**, primary constructor parameters are **mutable captured variables** — NOT `readonly` fields! Worse, if you both assign a parameter to a `readonly` field AND accidentally reference the parameter name inside a method, the compiler emits **TWO** backing fields (CS9124 warning)!
- Best practice for strict DI services: assign to explicit `private readonly` fields with null guards (`?? throw new ArgumentNullException(...)`) OR treat parameters strictly as never-reassigned dependencies and enable `CS9124` as an error!""",
        r"""```csharp
using System;
using System.Threading;
using System.Threading.Tasks;

public interface IOrderRepository { Task<int> CountPendingAsync(CancellationToken ct); }

// Defensive pattern: explicit readonly field + null guard prevents accidental mutation
// and guarantees no duplicate backing field capture (CS9124).
public sealed class OrderMetricsService(IOrderRepository repository)
{
    private readonly IOrderRepository _repository =
        repository ?? throw new ArgumentNullException(nameof(repository));

    public Task<int> GetPendingOrderCountAsync(CancellationToken ct = default)
        => _repository.CountPendingAsync(ct);
}
```""",
    ),
    # ==================== 20 UNITY 6000 (UNITY 6) C# EXAMPLES ====================
    (
        "u6-exp-001",
        "C# (Unity 6000)",
        "feature_engineering",
        ["Unity-6000", "Awaitable", "destroyCancellationToken", "async"],
        False,
        "Replace a legacy `IEnumerator` coroutine cooldown + smooth fade sequence in Unity 6000 (Unity 6) using Unity 6's native pooled `Awaitable` API and `destroyCancellationToken` so destroyed GameObjects cancel cleanly without `MissingReferenceException`.",
        r"""1. Unity 6000 `Awaitable` Best Practices:
- Unity 6000 introduced pooled `Awaitable` (`Awaitable.WaitForSecondsAsync`, `Awaitable.NextFrameAsync`, `Awaitable.FixedUpdateAsync`, `Awaitable.BackgroundThreadAsync`, `Awaitable.MainThreadAsync`) with near-zero GC allocations!
- ALWAYS pass `destroyCancellationToken` (built into `MonoBehaviour`!) AND link with a local `CancellationTokenSource` if re-triggerable so destroying the GameObject mid-fade never touches a destroyed `CanvasGroup`!
- Catch `OperationCanceledException` silently when cancellation is expected, never swallow real exceptions!""",
        r"""```csharp
using System;
using System.Threading;
using UnityEngine;

namespace Game.UI
{
    [RequireComponent(typeof(CanvasGroup))]
    public sealed class Unity6FadeController : MonoBehaviour
    {
        [SerializeField] private CanvasGroup canvasGroup;
        private CancellationTokenSource _fadeCts;

        private void Awake()
        {
            if (canvasGroup == null) canvasGroup = GetComponent<CanvasGroup>();
        }

        private void OnDestroy()
        {
            _fadeCts?.Cancel();
            _fadeCts?.Dispose();
        }

        public async Awaitable FadeToAsync(float targetAlpha, float durationSeconds)
        {
            _fadeCts?.Cancel();
            _fadeCts?.Dispose();
            _fadeCts = CancellationTokenSource.CreateLinkedTokenSource(destroyCancellationToken);
            CancellationToken ct = _fadeCts.Token;

            float startAlpha = canvasGroup.alpha;
            float elapsed = 0f;

            try
            {
                if (durationSeconds <= 0f)
                {
                    canvasGroup.alpha = targetAlpha;
                    return;
                }

                while (elapsed < durationSeconds)
                {
                    await Awaitable.NextFrameAsync(ct);
                    elapsed += Time.unscaledDeltaTime;
                    canvasGroup.alpha = Mathf.Lerp(startAlpha, targetAlpha, Mathf.Clamp01(elapsed / durationSeconds));
                }
                canvasGroup.alpha = targetAlpha;
            }
            catch (OperationCanceledException)
            {
                // Expected when superseded by a newer fade or GameObject destroyed
            }
        }
    }
}
```""",
    ),
    (
        "u6-exp-002",
        "C# (Unity 6000)",
        "feature_engineering",
        ["Unity-6000", "Rigidbody", "linearVelocity", "FixedUpdate", "physics"],
        False,
        "Write a crisp Unity 6000 3D character physics mover using `Rigidbody.linearVelocity` (NOT deprecated `Rigidbody.velocity`) with ground-slope projection, coyote time, and jump buffering split cleanly between `Update` (input) and `FixedUpdate` (physics).",
        r"""1. Unity 6000 Physics API Updates & Feel:
- In Unity 6000 (Unity 6), `Rigidbody.velocity` and `Rigidbody.drag` were replaced by **`Rigidbody.linearVelocity`** and **`Rigidbody.linearDamping`**!
- Sample jump input in `Update()` into a countdown buffer (`_jumpBufferTimer = 0.12f`) and consume it in `FixedUpdate()` while `_coyoteTimer > 0f` — otherwise fast taps between fixed physics ticks get dropped!
- Project horizontal movement onto ground normal via `Vector3.ProjectOnPlane` so walking up slopes doesn't lose speed or bounce!""",
        r"""```csharp
using UnityEngine;

namespace Game.Player
{
    [RequireComponent(typeof(Rigidbody))]
    public sealed class Unity6PhysicsMover : MonoBehaviour
    {
        [SerializeField] private float moveSpeed = 7.5f;
        [SerializeField] private float jumpImpulse = 6.5f;
        [SerializeField] private float coyoteTime = 0.12f;
        [SerializeField] private float jumpBufferTime = 0.12f;
        [SerializeField] private LayerMask groundMask = ~0;
        [SerializeField] private float groundCheckDist = 1.08f;

        private Rigidbody _rb;
        private Vector2 _moveInput;
        private float _coyoteTimer;
        private float _jumpBufferTimer;
        private Vector3 _groundNormal = Vector3.up;

        private void Awake()
        {
            _rb = GetComponent<Rigidbody>();
            _rb.freezeRotation = true;
            _rb.interpolation = RigidbodyInterpolation.Interpolate;
        }

        public void SetMoveInput(Vector2 input) => _moveInput = Vector2.ClampMagnitude(input, 1f);
        public void QueueJump() => _jumpBufferTimer = jumpBufferTime;

        private void Update()
        {
            if (_jumpBufferTimer > 0f) _jumpBufferTimer -= Time.deltaTime;
        }

        private void FixedUpdate()
        {
            bool grounded = Physics.Raycast(transform.position + Vector3.up * 0.1f, Vector3.down, out RaycastHit hit, groundCheckDist, groundMask, QueryTriggerInteraction.Ignore);
            _groundNormal = grounded ? hit.normal : Vector3.up;
            _coyoteTimer = grounded ? coyoteTime : Mathf.Max(0f, _coyoteTimer - Time.fixedDeltaTime);

            Vector3 desiredDir = new Vector3(_moveInput.x, 0f, _moveInput.y);
            Vector3 planar = Vector3.ProjectOnPlane(desiredDir, _groundNormal).normalized * (desiredDir.magnitude * moveSpeed);

            Vector3 vel = _rb.linearVelocity;
            vel.x = planar.x;
            vel.z = planar.z;

            if (_jumpBufferTimer > 0f && _coyoteTimer > 0f)
            {
                vel.y = jumpImpulse;
                _jumpBufferTimer = 0f;
                _coyoteTimer = 0f;
            }

            _rb.linearVelocity = vel;
        }
    }
}
```""",
    ),
    (
        "u6-exp-003",
        "C# (Unity 6000)",
        "optimization",
        ["Unity-6000", "ObjectPool", "projectiles", "zero-GC"],
        False,
        "Build a zero-GC projectile spawner in Unity 6000 using `UnityEngine.Pool.ObjectPool<T>` that resets `Rigidbody.linearVelocity` and `angularVelocity`, guards double-release bugs, and cleans up safely on `OnDestroy`.",
        r"""1. Common Unity `ObjectPool<T>` Traps:
- Re-activating a pooled Rigidbody without zeroing `linearVelocity` and `angularVelocity` causes bullets to fly sideways with leftover velocity from their previous life!
- Calling `pool.Release(item)` twice (e.g., hitting two colliders in the same frame!) throws or corrupts the pool -> guard with a `_released` boolean flag reset inside `OnGet`!
- Keep `collectionCheck: true` in Editor/Debug builds to catch double-release bugs immediately!""",
        r"""```csharp
using System;
using UnityEngine;
using UnityEngine.Pool;

namespace Game.Combat
{
    [RequireComponent(typeof(Rigidbody))]
    public sealed class PooledProjectile : MonoBehaviour
    {
        private Rigidbody _rb;
        private Action<PooledProjectile> _releaseCallback;
        private bool _isActive;
        private float _remainingLife;

        private void Awake() => _rb = GetComponent<Rigidbody>();

        public void Launch(Vector3 pos, Vector3 velocity, float lifetime, Action<PooledProjectile> onRelease)
        {
            _releaseCallback = onRelease;
            _remainingLife = lifetime;
            _isActive = true;
            transform.SetPositionAndRotation(pos, Quaternion.LookRotation(velocity.sqrMagnitude > 0.001f ? velocity : Vector3.forward));
            _rb.linearVelocity = velocity;
            _rb.angularVelocity = Vector3.zero;
        }

        private void Update()
        {
            if (!_isActive) return;
            _remainingLife -= Time.deltaTime;
            if (_remainingLife <= 0f) ReturnToPool();
        }

        private void OnCollisionEnter(Collision _) => ReturnToPool();

        public void ReturnToPool()
        {
            if (!_isActive) return;
            _isActive = false;
            _rb.linearVelocity = Vector3.zero;
            _rb.angularVelocity = Vector3.zero;
            _releaseCallback?.Invoke(this);
        }
    }

    public sealed class ProjectilePoolManager : MonoBehaviour
    {
        [SerializeField] private PooledProjectile prefab;
        [SerializeField] private int defaultCapacity = 32;
        [SerializeField] private int maxSize = 256;

        private ObjectPool<PooledProjectile> _pool;

        private void Awake()
        {
            _pool = new ObjectPool<PooledProjectile>(
                createFunc: () => Instantiate(prefab, transform),
                actionOnGet: p => p.gameObject.SetActive(true),
                actionOnRelease: p => p.gameObject.SetActive(false),
                actionOnDestroy: p => Destroy(p.gameObject),
                collectionCheck: true,
                defaultCapacity: defaultCapacity,
                maxSize: maxSize);
        }

        public void Spawn(Vector3 pos, Vector3 velocity, float lifetime = 3f)
        {
            PooledProjectile proj = _pool.Get();
            proj.Launch(pos, velocity, lifetime, p => _pool.Release(p));
        }

        private void OnDestroy() => _pool?.Dispose();
    }
}
```""",
    ),
    (
        "u6-exp-004",
        "C# (Unity 6000)",
        "architecture",
        ["Unity-6000", "ScriptableObject", "Event-Channel", "decoupled-UI"],
        False,
        "Design a decoupled `ScriptableObject` Event Channel (`IntEventChannelSO`) in Unity 6000 so gameplay systems emit score/health updates without tight scene references to HUD controllers, safely unsubscribing in `OnDisable`.",
        r"""1. Why ScriptableObject Event Channels Scale Cleanly in Unity 6:
- Cross-scene references break when loading additive HUD scenes, while global static singletons create tangled hidden dependencies!
- An `IntEventChannelSO` asset lets the Player prefab call `onHealthChanged.Raise(hp)` and the additive HUD scene listen in `OnEnable()` / unsubscribe in `OnDisable()` with zero direct references between scenes!
- Always use `OnEnable` + `OnDisable` (NOT `Start`/`OnDestroy`) so pooled or temporarily disabled UI panels never receive callbacks while inactive.""",
        r"""```csharp
using System;
using UnityEngine;

namespace Game.Events
{
    [CreateAssetMenu(menuName = "Game/Events/Int Event Channel", fileName = "NewIntEventChannel")]
    public sealed class IntEventChannelSO : ScriptableObject
    {
        public event Action<int> OnRaised;

        public void Raise(int value) => OnRaised?.Invoke(value);
    }

    public sealed class HealthHudListener : MonoBehaviour
    {
        [SerializeField] private IntEventChannelSO healthChangedChannel;

        private void OnEnable()
        {
            if (healthChangedChannel != null)
                healthChangedChannel.OnRaised += HandleHealthChanged;
        }

        private void OnDisable()
        {
            if (healthChangedChannel != null)
                healthChangedChannel.OnRaised -= HandleHealthChanged;
        }

        private void HandleHealthChanged(int currentHp)
        {
            Debug.Log($"[HUD] Updated HP display to {currentHp}");
        }
    }
}
```""",
    ),
    (
        "u6-exp-005",
        "C# (Unity 6000)",
        "optimization",
        ["Unity-6000", "RaycastCommand", "NativeArray", "Jobs", "multithreading"],
        False,
        "Batch 128 AI line-of-sight raycasts across worker threads in Unity 6000 using `RaycastCommand.ScheduleBatch` with `QueryParameters` and `Allocator.TempJob` `NativeArray` disposal.",
        r"""1. Unity 6000 Batched Raycast Rules:
- Calling `Physics.Raycast` 128 times sequentially on the main thread stalls the frame!
- In Unity 6000, use `new RaycastCommand(origin, dir, new QueryParameters(layerMask), maxDistance)` (older constructors taking raw `int layerMask` are obsolete!).
- Always dispose BOTH `NativeArray<RaycastCommand>` and `NativeArray<RaycastHit>` inside `try/finally` after `handle.Complete()` so Unity never throws native memory leak errors!""",
        r"""```csharp
using Unity.Collections;
using Unity.Jobs;
using UnityEngine;

namespace Game.AI
{
    public static class BatchedVisionChecks
    {
        public static void CheckLineOfSightBatch(
            Vector3[] origins,
            Vector3 targetPos,
            LayerMask obstructionMask,
            bool[] outHasLineOfSight)
        {
            int count = origins.Length;
            var commands = new NativeArray<RaycastCommand>(count, Allocator.TempJob);
            var results = new NativeArray<RaycastHit>(count, Allocator.TempJob);
            try
            {
                var queryParams = new QueryParameters(obstructionMask, hitMultipleFaces: false, hitTriggers: QueryTriggerInteraction.Ignore);
                for (int i = 0; i < count; i++)
                {
                    Vector3 delta = targetPos - origins[i];
                    float dist = delta.magnitude;
                    Vector3 dir = dist > 0.0001f ? delta / dist : Vector3.forward;
                    commands[i] = new RaycastCommand(origins[i], dir, queryParams, dist);
                }

                JobHandle handle = RaycastCommand.ScheduleBatch(commands, results, minCommandsPerJob: 16);
                handle.Complete();

                for (int i = 0; i < count; i++)
                {
                    outHasLineOfSight[i] = results[i].colliderInstanceID == 0;
                }
            }
            finally
            {
                if (commands.IsCreated) commands.Dispose();
                if (results.IsCreated) results.Dispose();
            }
        }
    }
}
```""",
    ),
    (
        "u6-exp-006",
        "C# (Unity 6000)",
        "feature_engineering",
        ["Unity-6000", "UI-Toolkit", "data-binding", "INotifyBindablePropertyChanged"],
        False,
        "Implement a Unity 6000 runtime UI Toolkit Data Binding ViewModel using `[CreateProperty]` and `INotifyBindablePropertyChanged` so UI Labels and ProgressBars update automatically with zero per-frame `Update()` polling.",
        r"""1. Unity 6000 Native UI Toolkit Data Binding:
- Unity 6000 added built-in runtime data binding via `Unity.Properties` (`[CreateProperty]`) and `INotifyBindablePropertyChanged`!
- Assign `rootVisualElement.dataSource = viewModel;` and bind UI elements via `SetBinding("text", new DataBinding { dataSourcePath = new PropertyPath(nameof(PlayerHudViewModel.HealthLabel)), bindingMode = BindingMode.ToTarget })`!
- Only fires `propertyChanged` when values actually mutate — ZERO `Update()` string allocations every frame!""",
        r"""```csharp
using System;
using System.Runtime.CompilerServices;
using Unity.Properties;
using UnityEngine;
using UnityEngine.UIElements;

namespace Game.UI
{
    public sealed class PlayerHudViewModel : INotifyBindablePropertyChanged
    {
        private int _health = 100;
        private int _maxHealth = 100;

        public event EventHandler<BindablePropertyChangedEventArgs> propertyChanged;

        [CreateProperty]
        public int Health
        {
            get => _health;
            set
            {
                int clamped = Mathf.Clamp(value, 0, _maxHealth);
                if (_health == clamped) return;
                _health = clamped;
                Notify();
                Notify(nameof(HealthText));
            }
        }

        [CreateProperty]
        public string HealthText => $"{_health} / {_maxHealth}";

        private void Notify([CallerMemberName] string prop = "")
            => propertyChanged?.Invoke(this, new BindablePropertyChangedEventArgs(prop));
    }

    [RequireComponent(typeof(UIDocument))]
    public sealed class PlayerHudBinder : MonoBehaviour
    {
        public PlayerHudViewModel ViewModel { get; } = new();

        private void OnEnable()
        {
            VisualElement root = GetComponent<UIDocument>().rootVisualElement;
            root.dataSource = ViewModel;

            Label hpLabel = root.Q<Label>("hp-label");
            if (hpLabel != null)
            {
                hpLabel.SetBinding("text", new DataBinding
                {
                    dataSourcePath = new PropertyPath(nameof(PlayerHudViewModel.HealthText)),
                    bindingMode = BindingMode.ToTarget,
                });
            }
        }
    }
}
```""",
    ),
    (
        "u6-exp-007",
        "C# (Unity 6000)",
        "optimization",
        ["Unity-6000", "MaterialPropertyBlock", "URP", "SRP-Batcher"],
        False,
        "Explain the crucial Unity 6000 URP trade-off between `MaterialPropertyBlock` (breaks SRP Batcher!) vs shader-compatible `renderer.material` / GPU Resident Drawer, and show how to animate hit-flash safely without leaking material instances.",
        r"""1. Critical Unity 6000 URP Rendering Fact (Anti-Myth!):
- Many legacy Unity tutorials blindly recommend `MaterialPropertyBlock` everywhere — **IN URP, `MaterialPropertyBlock` DISABLES the SRP Batcher** for that renderer!
- Use `MaterialPropertyBlock` ONLY for legacy Built-in RP or `Graphics.DrawMeshInstanced` batches!
- For URP `MeshRenderer` hit-flash: either use a tiny pooled shared flash `Material` swap (`sharedMaterial`), OR instantiate a single material per actor once in `Awake()` and explicitly call `Destroy(_runtimeMat)` in `OnDestroy()` to prevent VRAM leaks!""",
        r"""```csharp
using System;
using System.Threading;
using UnityEngine;

namespace Game.VFX
{
    [RequireComponent(typeof(Renderer))]
    public sealed class UrpHitFlash : MonoBehaviour
    {
        private static readonly int BaseColorId = Shader.PropertyToID("_BaseColor");

        [SerializeField] private Color flashColor = Color.white;
        [SerializeField] private float flashDuration = 0.1f;

        private Material _runtimeMaterial;
        private Color _originalColor;

        private void Awake()
        {
            // Instantiates ONCE (SRP-Batcher compatible in URP; never uses MaterialPropertyBlock).
            _runtimeMaterial = GetComponent<Renderer>().material;
            _originalColor = _runtimeMaterial.GetColor(BaseColorId);
        }

        private void OnDestroy()
        {
            if (_runtimeMaterial != null)
                Destroy(_runtimeMaterial);
        }

        public async Awaitable TriggerFlashAsync()
        {
            _runtimeMaterial.SetColor(BaseColorId, flashColor);
            try
            {
                await Awaitable.WaitForSecondsAsync(flashDuration, destroyCancellationToken);
                _runtimeMaterial.SetColor(BaseColorId, _originalColor);
            }
            catch (OperationCanceledException)
            {
                // GameObject destroyed mid-flash
            }
        }
    }
}
```""",
    ),
    (
        "u6-exp-008",
        "C# (Unity 6000)",
        "feature_engineering",
        ["Unity-6000", "InputSystem", "callback-context", "rebind-safe"],
        False,
        "Wire Unity 6000's Input System (`InputActionReference`) properly in a `MonoBehaviour` with `Enable`/`Disable`, event subscription cleanup in `OnDisable`, and clean distinction between `started`, `performed`, and `canceled` phases.",
        r"""1. Input System Lifecycle Pitfalls:
- Subscribing in `Start()` without unsubscribing in `OnDisable()` leaks delegates across scene reloads and triggers `MissingReferenceException`!
- `started` fires when button/interaction begins; `performed` fires when an interaction (e.g., Tap/Hold/Press) completes; `canceled` fires when released or interrupted!
- Always check `actionRef != null` before enabling/subscribing so prefabs in isolated test scenes never crash.""",
        r"""```csharp
using System;
using UnityEngine;
using UnityEngine.InputSystem;

namespace Game.Input
{
    public sealed class PlayerInputAdapter : MonoBehaviour
    {
        [SerializeField] private InputActionReference moveAction;
        [SerializeField] private InputActionReference jumpAction;
        [SerializeField] private InputActionReference sprintAction;

        public Vector2 MoveVector { get; private set; }
        public bool IsSprinting { get; private set; }
        public event Action JumpPressed;

        private void OnEnable()
        {
            if (moveAction != null)
            {
                moveAction.action.Enable();
                moveAction.action.performed += OnMove;
                moveAction.action.canceled += OnMove;
            }
            if (jumpAction != null)
            {
                jumpAction.action.Enable();
                jumpAction.action.performed += OnJump;
            }
            if (sprintAction != null)
            {
                sprintAction.action.Enable();
                sprintAction.action.performed += OnSprintStarted;
                sprintAction.action.canceled += OnSprintCanceled;
            }
        }

        private void OnDisable()
        {
            if (moveAction != null)
            {
                moveAction.action.performed -= OnMove;
                moveAction.action.canceled -= OnMove;
                moveAction.action.Disable();
            }
            if (jumpAction != null)
            {
                jumpAction.action.performed -= OnJump;
                jumpAction.action.Disable();
            }
            if (sprintAction != null)
            {
                sprintAction.action.performed -= OnSprintStarted;
                sprintAction.action.canceled -= OnSprintCanceled;
                sprintAction.action.Disable();
            }
        }

        private void OnMove(InputAction.CallbackContext ctx) => MoveVector = ctx.ReadValue<Vector2>();
        private void OnJump(InputAction.CallbackContext _) => JumpPressed?.Invoke();
        private void OnSprintStarted(InputAction.CallbackContext _) => IsSprinting = true;
        private void OnSprintCanceled(InputAction.CallbackContext _) => IsSprinting = false;
    }
}
```""",
    ),
    (
        "u6-exp-009",
        "C# (Unity 6000)",
        "feature_engineering",
        ["Unity-6000", "save-system", "atomic-write", "JSON", "versioning"],
        False,
        "Build a corruption-resistant Save/Load system in Unity 6000 that serializes versioned JSON to `Application.persistentDataPath`, writes to a `.tmp` file first, keeps a `.bak` backup, and swaps atomically so crashes mid-write never wipe player saves.",
        r"""1. Why `File.WriteAllText(savePath, json)` Corrupts Player Saves:
- If power drops or the game crashes mid-write, `save.json` is truncated to 0 bytes and the player's 40-hour campaign is gone!
- Write to `save.json.tmp`, flush (`FileStream.Flush(flushToDisk: true)`), copy existing `save.json` to `save.json.bak`, and atomically replace `save.json`!
- On load, if primary JSON fails to parse, automatically fall back to `save.json.bak` and run schema version migration!""",
        r"""```csharp
using System;
using System.IO;
using System.Text;
using UnityEngine;

namespace Game.Persistence
{
    [Serializable]
    public sealed class SaveDataV1
    {
        public int schemaVersion = 1;
        public int gold;
        public string checkpointId = "start";
        public Vector3 playerPosition;
    }

    public static class AtomicSaveSystem
    {
        private static string SavePath(string slot) => Path.Combine(Application.persistentDataPath, $"{slot}.json");

        public static void Save(string slot, SaveDataV1 data)
        {
            string target = SavePath(slot);
            string temp = target + ".tmp";
            string backup = target + ".bak";
            string json = JsonUtility.ToJson(data, prettyPrint: false);

            using (var fs = new FileStream(temp, FileMode.Create, FileAccess.Write, FileShare.None))
            using (var writer = new StreamWriter(fs, new UTF8Encoding(false)))
            {
                writer.Write(json);
                writer.Flush();
                fs.Flush(flushToDisk: true);
            }

            if (File.Exists(target))
            {
                File.Copy(target, backup, overwrite: true);
                File.Delete(target);
            }
            File.Move(temp, target);
        }

        public static SaveDataV1 LoadOrDefault(string slot)
        {
            string target = SavePath(slot);
            foreach (string candidate in new[] { target, target + ".bak" })
            {
                if (!File.Exists(candidate)) continue;
                try
                {
                    string raw = File.ReadAllText(candidate, Encoding.UTF8);
                    SaveDataV1 parsed = JsonUtility.FromJson<SaveDataV1>(raw);
                    if (parsed != null && parsed.schemaVersion >= 1) return parsed;
                }
                catch (Exception ex)
                {
                    Debug.LogWarning($"[Save] Failed reading {candidate}: {ex.Message}");
                }
            }
            return new SaveDataV1();
        }
    }
}
```""",
    ),
    (
        "u6-exp-010",
        "C# (Unity 6000)",
        "feature_engineering",
        ["Unity-6000", "FindFirstObjectByType", "API-migration", "cleanup"],
        False,
        "Migrate legacy Unity `FindObjectOfType<T>()` and `FindObjectsOfType<T>()` calls to Unity 6000's mandatory `FindFirstObjectByType<T>()` / `FindAnyObjectByType<T>()` / `FindObjectsByType<T>(FindObjectsSortMode.None)` APIs and explain their exact performance difference.",
        r"""1. Unity 6000 Removal of `FindObjectOfType`:
- Unity 6000 deprecated/removed `FindObjectOfType` in favor of explicit intent APIs:
  - **`FindAnyObjectByType<T>()`**: Fastest when you know there's a single instance (skips sorting by InstanceID!).
  - **`FindFirstObjectByType<T>()`**: Deterministic lowest InstanceID order (slightly slower than `FindAnyObjectByType`).
  - **`FindObjectsByType<T>(FindObjectsSortMode.None)`**: Avoids paying an `O(N log N)` sort when order doesn't matter!
- Still NEVER call any `Find*` method inside `Update()` — cache references in `Awake()` or use DI/ScriptableObject registries!""",
        r"""```csharp
using UnityEngine;

namespace Game.Core
{
    public sealed class SceneServiceLocator : MonoBehaviour
    {
        private Camera _mainCamera;
        private AudioListener _listener;

        private void Awake()
        {
            // Fast non-sorted lookup for unique scene components in Unity 6000:
            _listener = FindAnyObjectByType<AudioListener>(FindObjectsInactive.Exclude);
            _mainCamera = Camera.main;

            // Unsorted batch lookup (avoids O(N log N) InstanceID sorting):
            Light[] activeLights = FindObjectsByType<Light>(FindObjectsInactive.Exclude, FindObjectsSortMode.None);
            Debug.Log($"Initialized scene with {activeLights.Length} active lights and listener={_listener != null}.");
        }
    }
}
```""",
    ),
    (
        "u6-exp-011",
        "C# (Unity 6000)",
        "feature_engineering",
        ["Unity-6000", "SceneManager", "additive-loading", "Awaitable"],
        False,
        "Write an additive scene transition loader in Unity 6000 using `Awaitable` (`SceneManager.LoadSceneAsync` + `UnloadSceneAsync` + `SetActiveScene`) that prevents double-load races and updates a progress callback cleanly.",
        r"""1. Additive Scene Loading Pitfalls in Unity 6:
- Forgetting `SceneManager.SetActiveScene(loaded)` causes newly instantiated runtime prefabs to spawn inside the persistent Bootstrap scene instead of the level scene (leaking objects on next level unload!)!
- Guard re-entrant calls with `_isTransitioning` so rapid button clicks never double-load the exact same level!
- Wait for `op.isDone` via `await Awaitable.NextFrameAsync(ct)` while reporting `Mathf.Clamp01(op.progress / 0.9f)`!""",
        r"""```csharp
using System;
using System.Threading;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace Game.Scenes
{
    public sealed class AdditiveSceneLoader : MonoBehaviour
    {
        private string _currentLevelScene;
        private bool _isLoading;

        public async Awaitable LoadLevelAsync(string sceneName, Action<float> onProgress = null)
        {
            if (_isLoading || string.IsNullOrWhiteSpace(sceneName)) return;
            _isLoading = true;
            CancellationToken ct = destroyCancellationToken;

            try
            {
                if (!string.IsNullOrEmpty(_currentLevelScene) && SceneManager.GetSceneByName(_currentLevelScene).isLoaded)
                {
                    AsyncOperation unloadOp = SceneManager.UnloadSceneAsync(_currentLevelScene);
                    while (unloadOp != null && !unloadOp.isDone)
                        await Awaitable.NextFrameAsync(ct);
                }

                AsyncOperation loadOp = SceneManager.LoadSceneAsync(sceneName, LoadSceneMode.Additive);
                if (loadOp == null) return;

                while (!loadOp.isDone)
                {
                    onProgress?.Invoke(Mathf.Clamp01(loadOp.progress / 0.9f));
                    await Awaitable.NextFrameAsync(ct);
                }

                Scene loaded = SceneManager.GetSceneByName(sceneName);
                if (loaded.IsValid() && loaded.isLoaded)
                {
                    SceneManager.SetActiveScene(loaded);
                    _currentLevelScene = sceneName;
                }
                onProgress?.Invoke(1f);
            }
            catch (OperationCanceledException) { }
            finally
            {
                _isLoading = false;
            }
        }
    }
}
```""",
    ),
    (
        "u6-exp-012",
        "C# (Unity 6000)",
        "optimization",
        ["Unity-6000", "Physics", "OverlapSphereNonAlloc", "zero-GC"],
        False,
        "Replace a GC-heavy `Physics.OverlapSphere` explosion/sensor check in Unity 6000 with `Physics.OverlapSphereNonAlloc`, `TryGetComponent`, and a cached `Collider[]` buffer to achieve zero allocations per frame.",
        r"""1. Zero-GC Unity Physics Queries:
- `Physics.OverlapSphere(...)` allocates a brand-new `Collider[]` heap array on EVERY call — terrible inside AI vision sensors running every tick!
- Allocate ONE reusable `private readonly Collider[] _hits = new Collider[32];` buffer once in the component and use `int count = Physics.OverlapSphereNonAlloc(...)`, iterating strictly `for (int i = 0; i < count; i++)`!
- Clear consumed slots or never inspect indices `>= count`! Also prefer `TryGetComponent<IDamageable>(out var target)` over `GetComponent` for zero-alloc interface lookup!""",
        r"""```csharp
using UnityEngine;

namespace Game.Combat
{
    public interface IDamageable
    {
        void ApplyDamage(float amount, Vector3 hitPoint);
    }

    public sealed class ExplosionSensor : MonoBehaviour
    {
        [SerializeField] private float radius = 6f;
        [SerializeField] private float maxDamage = 80f;
        [SerializeField] private LayerMask targetMask;

        private readonly Collider[] _overlapBuffer = new Collider[32];

        public int Detonate(Vector3 center)
        {
            int count = Physics.OverlapSphereNonAlloc(
                center,
                radius,
                _overlapBuffer,
                targetMask,
                QueryTriggerInteraction.Ignore);

            int damaged = 0;
            for (int i = 0; i < count; i++)
            {
                Collider col = _overlapBuffer[i];
                if (col != null && col.TryGetComponent(out IDamageable target))
                {
                    float dist = Vector3.Distance(center, col.ClosestPoint(center));
                    float falloff = 1f - Mathf.Clamp01(dist / Mathf.Max(0.01f, radius));
                    target.ApplyDamage(maxDamage * falloff, center);
                    damaged++;
                }
                _overlapBuffer[i] = null; // Avoid holding references to destroyed colliders
            }
            return damaged;
        }
    }
}
```""",
    ),
    (
        "u6-exp-013",
        "C# (Unity 6000)",
        "feature_engineering",
        ["Unity-6000", "NavMeshAgent", "AI-FSM", "chasing-patrol"],
        False,
        "Write a clean Unity 6000 Enemy AI finite state machine (`Patrol`, `Chase`, `Attack`) using `UnityEngine.AI.NavMeshAgent` that throttles `SetDestination()` calls to 5 Hz instead of recalculating paths every single frame.",
        r"""1. NavMesh Performance & Correctness Traps:
- Calling `agent.SetDestination(player.position)` every `Update()` frame across 50 enemies saturates Unity's pathfinding budget! Throttle repathing to `0.2f` seconds (5 Hz)!
- Always check `!agent.pathPending && agent.remainingDistance <= agent.stoppingDistance` before concluding the agent arrived (otherwise `remainingDistance` reads `0` for 1 frame while a new path is still computing!)!
- Check `agent.isOnNavMesh` before issuing commands to avoid exceptions if spawned slightly off-mesh!""",
        r"""```csharp
using UnityEngine;
using UnityEngine.AI;

namespace Game.AI
{
    [RequireComponent(typeof(NavMeshAgent))]
    public sealed class EnemyPatrolChaseAI : MonoBehaviour
    {
        private enum State { Patrol, Chase, Attack }

        [SerializeField] private Transform[] waypoints;
        [SerializeField] private Transform playerTarget;
        [SerializeField] private float detectRadius = 12f;
        [SerializeField] private float attackRange = 2.2f;
        [SerializeField] private float repathInterval = 0.2f;

        private NavMeshAgent _agent;
        private State _state = State.Patrol;
        private int _wpIndex;
        private float _repathTimer;

        private void Awake() => _agent = GetComponent<NavMeshAgent>();

        private void Update()
        {
            if (!_agent.isOnNavMesh) return;

            float distToPlayer = playerTarget != null
                ? Vector3.Distance(transform.position, playerTarget.position)
                : float.PositiveInfinity;

            _state = distToPlayer <= attackRange ? State.Attack
                   : distToPlayer <= detectRadius ? State.Chase
                   : State.Patrol;

            switch (_state)
            {
                case State.Patrol:
                    _agent.isStopped = false;
                    if (waypoints != null && waypoints.Length > 0 && !_agent.pathPending && _agent.remainingDistance <= _agent.stoppingDistance + 0.25f)
                    {
                        _agent.SetDestination(waypoints[_wpIndex].position);
                        _wpIndex = (_wpIndex + 1) % waypoints.Length;
                    }
                    break;

                case State.Chase:
                    _agent.isStopped = false;
                    _repathTimer -= Time.deltaTime;
                    if (_repathTimer <= 0f)
                    {
                        _repathTimer = repathInterval;
                        _agent.SetDestination(playerTarget.position);
                    }
                    break;

                case State.Attack:
                    _agent.isStopped = true;
                    Vector3 look = playerTarget.position - transform.position;
                    look.y = 0f;
                    if (look.sqrMagnitude > 0.001f)
                        transform.rotation = Quaternion.Slerp(transform.rotation, Quaternion.LookRotation(look), Time.deltaTime * 10f);
                    break;
            }
        }
    }
}
```""",
    ),
    (
        "u6-exp-014",
        "C# (Unity 6000)",
        "feature_engineering",
        ["Unity-6000", "Netcode", "NetworkVariable", "server-authoritative"],
        False,
        "Write a server-authoritative health component for Unity 6000 + Netcode for GameObjects (NGO) using `NetworkVariable<int>`, `OnNetworkSpawn` / `OnNetworkDespawn` cleanup, and an `Rpc(SendTo.Server)` damage request that rejects client-side cheating.",
        r"""1. Unity 6 / NGO Multiplayer Security Rules:
- Clients MUST NEVER directly mutate `NetworkVariable<int>` health (`NetworkVariableWritePermission.Server`)!
- Register `OnValueChanged` inside `OnNetworkSpawn()` and unregister in `OnNetworkDespawn()` (NOT `Awake`/`OnDestroy`, which fire before network initialization!)!
- In NGO 2.x (Unity 6), unified `[Rpc(SendTo.Server)]` replaces legacy `[ServerRpc]`, and the server MUST validate range/cooldown/authority before subtracting HP!""",
        r"""```csharp
using System;
using Unity.Netcode;
using UnityEngine;

namespace Game.Multiplayer
{
    public sealed class ServerAuthoritativeHealth : NetworkBehaviour
    {
        [SerializeField] private int maxHealth = 100;

        public NetworkVariable<int> CurrentHealth { get; } = new(
            value: 100,
            readPerm: NetworkVariableReadPermission.Everyone,
            writePerm: NetworkVariableWritePermission.Server);

        public event Action<int, int> HealthChanged;

        public override void OnNetworkSpawn()
        {
            if (IsServer)
                CurrentHealth.Value = maxHealth;

            CurrentHealth.OnValueChanged += HandleHealthChanged;
            HealthChanged?.Invoke(CurrentHealth.Value, maxHealth);
        }

        public override void OnNetworkDespawn()
        {
            CurrentHealth.OnValueChanged -= HandleHealthChanged;
        }

        public void ApplyServerDamage(int amount)
        {
            if (!IsServer || amount <= 0 || CurrentHealth.Value <= 0) return;
            CurrentHealth.Value = Mathf.Max(0, CurrentHealth.Value - amount);
        }

        private void HandleHealthChanged(int previous, int next)
            => HealthChanged?.Invoke(next, maxHealth);
    }
}
```""",
    ),
    (
        "u6-exp-015",
        "C# (Unity 6000)",
        "optimization",
        ["Unity-6000", "Jobs", "Burst", "IJobParallelFor", "boids"],
        False,
        "Implement a Burst-compiled `IJobParallelFor` flocking/movement step in Unity 6000 (`Unity.Burst` + `Unity.Mathematics` + `Unity.Jobs`) updating 10,000 entity positions in parallel with zero managed heap allocations.",
        r"""1. Unity 6000 Burst + Jobs Rules:
- Burst ONLY compiles unmanaged blittable structs (`float3`, `NativeArray<T>`) — NO classes, NO `string`, NO `Transform` inside `Execute(int i)`!
- Mark input arrays `[ReadOnly]` so Unity's Job Safety System lets parallel workers read them concurrently without race errors!
- Schedule with a sensible batch count (e.g., `64` or `128`) and call `handle.Complete()` before reading back or disposing `NativeArray`s!""",
        r"""```csharp
using Unity.Burst;
using Unity.Collections;
using Unity.Jobs;
using Unity.Mathematics;

namespace Game.Simulation
{
    [BurstCompile(FloatPrecision.Standard, FloatMode.Fast)]
    public struct MoveAgentsJob : IJobParallelFor
    {
        [ReadOnly] public NativeArray<float3> Velocities;
        public NativeArray<float3> Positions;
        public float DeltaTime;
        public float BoundsRadius;

        public void Execute(int index)
        {
            float3 next = Positions[index] + Velocities[index] * DeltaTime;
            float lenSq = math.lengthsq(next);
            float maxSq = BoundsRadius * BoundsRadius;
            if (lenSq > maxSq && lenSq > 1e-6f)
            {
                next = math.normalize(next) * BoundsRadius;
            }
            Positions[index] = next;
        }
    }
}
```

Schedule from a manager via `new MoveAgentsJob { Velocities = _vel, Positions = _pos, DeltaTime = Time.deltaTime, BoundsRadius = 50f }.Schedule(count, innerloopBatchCount: 64);` and call `Complete()` in `LateUpdate()` before applying to transforms or GPU instancing buffers.""",
    ),
    (
        "u6-exp-016",
        "C# (Unity 6000)",
        "feature_engineering",
        ["Unity-6000", "AudioMixer", "logarithmic-volume", "settings"],
        False,
        "Convert a linear 0..1 UI volume slider cleanly to Unity `AudioMixer` decibels (`-80 dB` to `0 dB`) without `Log10(0) = -Infinity` NaN glitches, and persist the preference safely.",
        r"""1. Unity AudioMixer Decibel Math Trap:
- Human hearing is logarithmic, while UI sliders are linear `[0.0, 1.0]`!
- Mapping linearly (`slider * 80 - 80`) makes 0.5–1.0 barely audible and crams all audible change into the top 20% of the slider!
- Use `Mathf.Log10(Mathf.Clamp(linear01, 0.0001f, 1f)) * 20f` (producing `-80 dB` at `0.0001` and `0 dB` at `1.0`), avoiding `Log10(0) = -Infinity`!""",
        r"""```csharp
using UnityEngine;
using UnityEngine.Audio;

namespace Game.Audio
{
    public sealed class AudioVolumeController : MonoBehaviour
    {
        [SerializeField] private AudioMixer masterMixer;

        public void SetVolumeLinear(string exposedParam, float linear01)
        {
            if (masterMixer == null || string.IsNullOrEmpty(exposedParam)) return;
            float clamped = Mathf.Clamp(linear01, 0.0001f, 1f);
            float db = clamped <= 0.0001f ? -80f : Mathf.Log10(clamped) * 20f;
            masterMixer.SetFloat(exposedParam, db);
        }

        public float GetVolumeLinear(string exposedParam)
        {
            if (masterMixer != null && masterMixer.GetFloat(exposedParam, out float db))
                return db <= -79.9f ? 0f : Mathf.Clamp01(Mathf.Pow(10f, db / 20f));
            return 1f;
        }
    }
}
```""",
    ),
    (
        "u6-exp-017",
        "C# (Unity 6000)",
        "feature_engineering",
        ["Unity-6000", "Animator", "StringToHash", "dampTime"],
        False,
        "Write a zero-GC Unity 6000 `Animator` parameter driver using cached `Animator.StringToHash` IDs, smooth `SetFloat` damping, and safe `Update` decoupling from locomotion velocity.",
        r"""1. Animator Best Practices in Unity 6:
- Passing raw string names (`animator.SetFloat("Speed", s)`) hashes the string every single frame! Cache `private static readonly int SpeedHash = Animator.StringToHash("Speed");` once!
- Use the damped overload `SetFloat(SpeedHash, normalizedSpeed, dampTime: 0.08f, deltaTime: Time.deltaTime)` to smooth abrupt blend-tree transitions without writing custom lerp state!""",
        r"""```csharp
using UnityEngine;

namespace Game.Animation
{
    [RequireComponent(typeof(Animator))]
    public sealed class CharacterAnimatorDriver : MonoBehaviour
    {
        private static readonly int SpeedHash = Animator.StringToHash("Speed");
        private static readonly int GroundedHash = Animator.StringToHash("IsGrounded");
        private static readonly int JumpTriggerHash = Animator.StringToHash("Jump");

        [SerializeField] private float speedDampTime = 0.08f;
        private Animator _animator;

        private void Awake() => _animator = GetComponent<Animator>();

        public void UpdateLocomotion(float normalizedSpeed, bool isGrounded)
        {
            _animator.SetFloat(SpeedHash, Mathf.Clamp01(normalizedSpeed), speedDampTime, Time.deltaTime);
            _animator.SetBool(GroundedHash, isGrounded);
        }

        public void TriggerJump() => _animator.SetTrigger(JumpTriggerHash);
    }
}
```""",
    ),
    (
        "u6-exp-018",
        "C# (Unity 6000)",
        "feature_engineering",
        ["Unity-6000", "Addressables", "memory-management", "Awaitable"],
        False,
        "Write a leak-free Addressables asset loader wrapper in Unity 6000 that tracks every `AsyncOperationHandle<T>`, releases handles reliably in `OnDestroy()`, and checks `handle.Status == AsyncOperationStatus.Succeeded` before use.",
        r"""1. Addressables Leak Prevention Rules:
- Every `Addressables.LoadAssetAsync<T>` increments an internal asset reference count; forgetting `Addressables.Release(handle)` leaks textures/prefabs in RAM permanently!
- Store active handles in a list on the owning component and release ALL of them in `OnDestroy()` (also releasing immediately if the `MonoBehaviour` was destroyed while the async load was still in flight!)!""",
        r"""```csharp
using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.AddressableAssets;
using UnityEngine.ResourceManagement.AsyncOperations;

namespace Game.Assets
{
    public sealed class ScopedAddressableLoader : MonoBehaviour
    {
        private readonly List<AsyncOperationHandle> _ownedHandles = new();

        public async Awaitable<T> LoadAsync<T>(AssetReferenceT<T> assetRef) where T : UnityEngine.Object
        {
            AsyncOperationHandle<T> handle = assetRef.LoadAssetAsync<T>();
            await handle.Task;

            // If this GameObject was destroyed while loading, release immediately to prevent leaks!
            if (this == null || destroyCancellationToken.IsCancellationRequested)
            {
                if (handle.IsValid()) Addressables.Release(handle);
                return null;
            }

            if (handle.Status == AsyncOperationStatus.Succeeded)
            {
                _ownedHandles.Add(handle);
                return handle.Result;
            }

            Debug.LogError($"[Addressables] Failed to load {assetRef.RuntimeKey}: {handle.OperationException}");
            if (handle.IsValid()) Addressables.Release(handle);
            return null;
        }

        private void OnDestroy()
        {
            for (int i = 0; i < _ownedHandles.Count; i++)
            {
                if (_ownedHandles[i].IsValid())
                    Addressables.Release(_ownedHandles[i]);
            }
            _ownedHandles.Clear();
        }
    }
}
```""",
    ),
    (
        "u6-exp-019",
        "C# (Unity 6000)",
        "feature_engineering",
        ["Unity-6000", "Editor", "PropertyDrawer", "SerializeReference"],
        False,
        "Write a clean `#if UNITY_EDITOR` validation hook (`OnValidate`) and custom Gizmo visualization (`OnDrawGizmosSelected`) for a Unity 6000 turret component so designers see firing arcs immediately and invalid negative inspector values auto-clamp.",
        r"""1. Designer-Friendly Unity 6000 Component Ergonomics:
- Wrap `OnValidate()` invariants cleanly (`range = Mathf.Max(0.5f, range);`) so designers can never accidentally save a `0` or negative fire-rate that causes divide-by-zero at runtime!
- Draw debug spheres/cones inside `OnDrawGizmosSelected()` (NOT `OnDrawGizmos()`!) so the Scene View stays uncluttered when 200 turrets exist in a level!
- Wrap any `UnityEditor.Handles` calls inside `#if UNITY_EDITOR ... #endif` so standalone player builds NEVER fail to compile!""",
        r"""```csharp
using UnityEngine;

namespace Game.Combat
{
    public sealed class TurretConfig : MonoBehaviour
    {
        [Min(0.5f)] [SerializeField] private float detectionRange = 14f;
        [Range(5f, 180f)] [SerializeField] private float fieldOfViewDegrees = 70f;
        [Min(0.1f)] [SerializeField] private float fireRatePerSecond = 2.5f;

        public float FireInterval => 1f / fireRatePerSecond;

        private void OnValidate()
        {
            detectionRange = Mathf.Max(0.5f, detectionRange);
            fieldOfViewDegrees = Mathf.Clamp(fieldOfViewDegrees, 5f, 180f);
            fireRatePerSecond = Mathf.Max(0.1f, fireRatePerSecond);
        }

        private void OnDrawGizmosSelected()
        {
            Gizmos.color = new Color(1f, 0.35f, 0.2f, 0.85f);
            Gizmos.DrawWireSphere(transform.position, detectionRange);

            Vector3 leftRay = Quaternion.Euler(0f, -fieldOfViewDegrees * 0.5f, 0f) * transform.forward * detectionRange;
            Vector3 rightRay = Quaternion.Euler(0f, fieldOfViewDegrees * 0.5f, 0f) * transform.forward * detectionRange;
            Gizmos.DrawLine(transform.position, transform.position + leftRay);
            Gizmos.DrawLine(transform.position, transform.position + rightRay);
        }
    }
}
```""",
    ),
    (
        "u6-exp-020",
        "C# (Unity 6000)",
        "architecture",
        ["Unity-6000", "URP-RenderGraph", "ScriptableRenderPass", "RecordRenderGraph"],
        True,
        "Explain how Unity 6000 URP's `RenderGraph` replaces legacy `ScriptableRenderPass.Execute` and write a minimal Unity 6000 URP `RecordRenderGraph` fullscreen-blit pass skeleton using `IUnsafeRenderGraphBuilder` / `IRasterRenderGraphBuilder`.",
        r"""1. Unity 6000 URP RenderGraph Architecture:
- In Unity 6000 (URP 17), `RenderGraph` is enabled by default and legacy `OnCameraSetup` / `Execute` are replaced by **`RecordRenderGraph(RenderGraph renderGraph, ContextContainer frameData)`**!
- Never allocate persistent `RTHandle`s manually for transient pass textures — allocate transient `TextureHandle`s via `UniversalRenderer.CreateRenderGraphTexture(...)` so RenderGraph aliases GPU memory automatically across passes and culls unused passes!
- Always declare `builder.UseTexture(source)` and `builder.SetRenderAttachment(destination, 0)` so RenderGraph inserts exact GPU barriers automatically!""",
        r"""```csharp
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.RenderGraphModule;
using UnityEngine.Rendering.RenderGraphModule.Util;
using UnityEngine.Rendering.Universal;

namespace Game.Rendering
{
    public sealed class FullscreenTintRenderPass : ScriptableRenderPass
    {
        private readonly Material _blitMaterial;

        public FullscreenTintRenderPass(Material blitMaterial)
        {
            _blitMaterial = blitMaterial;
            renderPassEvent = RenderPassEvent.BeforeRenderingPostProcessing;
        }

        public override void RecordRenderGraph(RenderGraph renderGraph, ContextContainer frameData)
        {
            if (_blitMaterial == null) return;

            UniversalResourceData resourceData = frameData.Get<UniversalResourceData>();
            if (resourceData.isActiveTargetBackBuffer) return;

            TextureHandle source = resourceData.activeColorTexture;
            TextureDesc desc = renderGraph.GetTextureDesc(source);
            desc.name = "_FullscreenTintTemp";
            desc.clearBuffer = false;

            TextureHandle temp = renderGraph.CreateTexture(desc);

            // Blit source -> temp with custom tint shader, then swap active color texture cleanly:
            var blitParams = new RenderGraphUtils.BlitMaterialParameters(source, temp, _blitMaterial, shaderPass: 0);
            renderGraph.AddBlitPass(blitParams, passName: "FullscreenTintPass");
            resourceData.cameraColor = temp;
        }
    }
}
```""",
    ),
]

EXAMPLES: list[CodingExample] = [
    CodingExample(
        id=eid,
        domain=domain,
        task_type=ttype,
        difficulty="master",
        thinking_style="medium",
        subtopics=subtopics,
        eval_split=is_eval,
        user_prompt=prompt,
        thinking=thinking,
        answer=answer,
    )
    for eid, domain, ttype, subtopics, is_eval, prompt, thinking, answer in _SPECS
]
