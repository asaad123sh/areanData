"""C# (.NET 8 / .NET 9) Master-Class Deep-Thinking Examples."""

from builder.schema import CodingExample

EXAMPLES: list[CodingExample] = [
    CodingExample(
        id="cs-001",
        domain="C#",
        task_type="bug_hunt",
        difficulty="master",
        subtopics=["async-await", "deadlock", "async-void", "ConfigureAwait", "Task.WhenAll", "CancellationToken"],
        user_prompt=(
            "Our .NET 8 service and desktop client suffer from intermittent deadlocks, sudden "
            "process crashes from unhandled exceptions, and lost error details during batch calls. "
            "Diagnose EVERY async/await bug in this C# class and rewrite it cleanly:\n\n"
            "```csharp\n"
            "public class OrderNotifier {\n"
            "    public string GetStatusSync(int orderId) => FetchStatusAsync(orderId).Result;\n"
            "    public async void OnOrderCreated(int orderId) {\n"
            "        await SendEmailAsync(orderId);\n"
            "    }\n"
            "    public async Task NotifyAllAsync(IEnumerable<int> ids) {\n"
            "        var tasks = ids.Select(id => SendEmailAsync(id));\n"
            "        try { await Task.WhenAll(tasks); }\n"
            "        catch (Exception ex) { Console.WriteLine(ex.Message); }\n"
            "    }\n"
            "    private async Task<string> FetchStatusAsync(int id) {\n"
            "        await Task.Delay(50);\n"
            "        return \"OK\";\n"
            "    }\n"
            "    private Task SendEmailAsync(int id) => Task.Delay(50);\n"
            "}\n"
            "```"
        ),
        thinking=r"""1. Exhaustive Audit of ALL 5 Classic C# Async/Await Bugs:

- **Bug 1: Sync-over-Async Deadlock & Thread-Pool Starvation (`.Result`)!**
  `FetchStatusAsync(orderId).Result` causes TWO disasters:
  1. **UI / Legacy ASP.NET SynchronizationContext Deadlock**: On a single-threaded UI SynchronizationContext (WPF/WinForms/MAUI/Unity), `.Result` blocks the UI thread waiting for `FetchStatusAsync` to finish; meanwhile `await Task.Delay(50)` (without `ConfigureAwait(false)`) tries to resume its continuation ON that exact blocked UI thread -> **instant permanent deadlock!**
  2. **ASP.NET Core Thread-Pool Starvation**: Even without a SynchronizationContext, `.Result` blocks a thread-pool worker thread synchronously; under load, thread-pool exhaustion drives latency through the roof!
  Fix: Go **async all the way** (`GetStatusAsync(..., CancellationToken ct)`), AND inside reusable library code use `.ConfigureAwait(false)` on internal awaits!

- **Bug 2: `async void OnOrderCreated(...)` Process Crash!**
  Exceptions thrown inside an `async void` method CANNOT be caught by the caller—they are posted straight to the active `SynchronizationContext` or ThreadPool, **crashing the entire .NET process**! Also callers cannot `await` completion or test it reliably!
  Fix: Return `Task` (`public Task OnOrderCreatedAsync(...)`)! If a framework event signature *forces* `void` (e.g., UI button click handler), wrap the entire body in `try { await ... } catch (OperationCanceledException) { ... } catch (Exception ex) { logger.LogError(ex, ...); }` so no exception can ever escape unhandled!

- **Bug 3: `Task.WhenAll(tasks)` Drops All Exceptions Except the First!**
  Look closely at:
  ```csharp
  var tasks = ids.Select(id => SendEmailAsync(id)); // BUG 3A: Deferred IEnumerable!
  try { await Task.WhenAll(tasks); }                // BUG 3B: Only unwraps 1st exception!
  catch (Exception ex) { ... }
  ```
  - **Bug 3A (Deferred LINQ `IEnumerable<Task>`)**: Because `tasks` is not materialized (`.ToArray()`), enumerating `tasks` a second time (e.g., to inspect failed tasks) would **re-invoke `SendEmailAsync` and send DUPLICATE emails**!!
  - **Bug 3B (Silent exception loss in `await Task.WhenAll`)**: `await` unwraps ONLY the **FIRST** exception from `allTask.Exception` (`AggregateException`)! If 15 emails failed with different errors, catching `Exception ex` only logs 1 and silently drops the other 14!
  Fix: Store `Task whenAllTask = Task.WhenAll(taskArray);` BEFORE awaiting, and in `catch` inspect `whenAllTask.Exception?.Flatten().InnerExceptions` (while preserving `OperationCanceledException` propagation cleanly)!

- **Bug 4: Missing `CancellationToken` & Unbounded Concurrency in `NotifyAllAsync`!**
  Passing 50,000 `ids` to `ids.Select(SendEmailAsync)` fires 50,000 simultaneous SMTP/HTTP calls at once!
  Fix: Accept `CancellationToken cancellationToken = default` everywhere AND bound concurrency with `Parallel.ForEachAsync` (.NET 6+/8+!) or `SemaphoreSlim`!
  WAIT A SECOND! Check `Parallel.ForEachAsync` vs `SemaphoreSlim` for partial-failure reporting:
  `Parallel.ForEachAsync` stops scheduling new iterations as soon as one fails, whereas if you want ALL notifications attempted with bounded concurrency AND every failure collected into an `AggregateException` (or structured failure list), `SemaphoreSlim` + `Task.WhenAll` (or `ConcurrentBag<Exception>` inside `Parallel.ForEachAsync`) works super cleanly! Let's show `Task.WhenAll` with `whenAllTask.Exception` inspection + `SemaphoreSlim` bounded concurrency + `CancellationToken`!

- **Bug 5: Never Swallowing `OperationCanceledException`!**
  When `cancellationToken` is cancelled, `OperationCanceledException` should propagate (not be swallowed silently as a generic error).

2. Mental Check (.NET 8 / C# 12 Syntax):
- Primary constructor or clean DI constructor with `ILogger<OrderNotifier>` (`ArgumentNullException.ThrowIfNull(logger)`).
- `ConfigureAwait(false)` in internal library awaits.
- Zero `async void`, zero `.Result`/`.Wait()`, proper `SemaphoreSlim` disposal (`using var gate = new SemaphoreSlim(maxConcurrency, maxConcurrency);` and `try { ... } finally { gate.Release(); }`).""",
        answer=r"""The original class suffers from **5 classic .NET async/await defects**: sync-over-async deadlock & thread-pool starvation (`.Result`), process-crashing `async void`, deferred LINQ `IEnumerable<Task>` re-execution risk, lost exceptions from `await Task.WhenAll(...)` (which unwraps only the first failure), and unbounded fan-out with no `CancellationToken`.

### Fixed Production C# (.NET 8) Implementation
```csharp
using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;

public sealed class OrderNotifier(ILogger<OrderNotifier> logger)
{
    private readonly ILogger<OrderNotifier> _logger =
        logger ?? throw new ArgumentNullException(nameof(logger));

    // Fix 1: Go async all the way—never block with .Result / .Wait()
    public async Task<string> GetStatusAsync(int orderId, CancellationToken cancellationToken = default)
    {
        return await FetchStatusAsync(orderId, cancellationToken).ConfigureAwait(false);
    }

    // Fix 2: Return Task instead of async void so callers can await and catch exceptions
    public Task OnOrderCreatedAsync(int orderId, CancellationToken cancellationToken = default)
    {
        return SendEmailAsync(orderId, cancellationToken);
    }

    // Only if forced to attach to a legacy `void` event handler, guard the top-level boundary:
    public async void OnLegacyOrderCreatedEvent(object? sender, int orderId)
    {
        try
        {
            await SendEmailAsync(orderId, CancellationToken.None).ConfigureAwait(false);
        }
        catch (OperationCanceledException)
        {
            // Expected cancellation
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Unhandled failure processing legacy order event {OrderId}", orderId);
        }
    }

    // Fix 3 & 4: Bounded concurrency, materialized task array, and full AggregateException capture
    public async Task NotifyAllAsync(
        IEnumerable<int> orderIds,
        int maxConcurrency = 8,
        CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(orderIds);
        ArgumentOutOfRangeException.ThrowIfLessThan(maxConcurrency, 1);

        using var gate = new SemaphoreSlim(maxConcurrency, maxConcurrency);

        // Materialize immediately with .ToArray() so tasks are started once and never re-enumerated
        Task[] tasks = orderIds.Select(id => SendBoundedAsync(id, gate, cancellationToken)).ToArray();
        if (tasks.Length == 0)
        {
            return;
        }

        Task whenAllTask = Task.WhenAll(tasks);
        try
        {
            await whenAllTask.ConfigureAwait(false);
        }
        catch (OperationCanceledException) when (cancellationToken.IsCancellationRequested)
        {
            throw; // Never swallow caller cancellation
        }
        catch
        {
            // Inspect whenAllTask.Exception to observe EVERY failure, not just the first one
            if (whenAllTask.Exception is { } aggregate)
            {
                AggregateException flattened = aggregate.Flatten();
                foreach (Exception inner in flattened.InnerExceptions)
                {
                    _logger.LogError(inner, "Order notification failed");
                }
                throw flattened;
            }
            throw;
        }
    }

    private async Task SendBoundedAsync(int orderId, SemaphoreSlim gate, CancellationToken cancellationToken)
    {
        await gate.WaitAsync(cancellationToken).ConfigureAwait(false);
        try
        {
            await SendEmailAsync(orderId, cancellationToken).ConfigureAwait(false);
        }
        finally
        {
            gate.Release();
        }
    }

    private async Task<string> FetchStatusAsync(int id, CancellationToken cancellationToken)
    {
        await Task.Delay(50, cancellationToken).ConfigureAwait(false);
        return $"OK:{id}";
    }

    private Task SendEmailAsync(int id, CancellationToken cancellationToken)
    {
        return Task.Delay(50, cancellationToken);
    }
}
```

### Key Safeguards Verified
- **Zero deadlocks**: Eliminating `.Result` and adding `ConfigureAwait(false)` prevents UI `SynchronizationContext` deadlocks and server thread-pool starvation.
- **No lost exceptions**: Retaining `Task whenAllTask = Task.WhenAll(tasks)` lets you read every failure in `whenAllTask.Exception.Flatten().InnerExceptions`.
- **Safe bounded concurrency**: `SemaphoreSlim` prevents firing tens of thousands of simultaneous outbound requests.""",
    ),
    CodingExample(
        id="cs-002",
        domain="C#",
        task_type="architecture",
        difficulty="master",
        subtopics=["Channels", "backpressure", "BackgroundService", "producer-consumer", "graceful-drain"],
        user_prompt=(
            "Build a high-throughput, backpressure-safe telemetry ingestion pipeline in .NET 8 "
            "using `System.Threading.Channels` and `BackgroundService`. Multiple HTTP request "
            "threads enqueue events, a background consumer writes them in batches (either when "
            "batch size reaches 100 OR every 500ms), and on application shutdown the consumer "
            "must flush all remaining buffered events cleanly without losing data."
        ),
        thinking=r"""1. Deconstruct All Concurrency, Backpressure & Shutdown Hazards:
- **Multiple HTTP producers -> Single background batching consumer**:
  - Use `Channel.CreateBounded<TelemetryEvent>(new BoundedChannelOptions(capacity) { FullMode = BoundedChannelFullMode.Wait, SingleWriter = false, SingleReader = true })`!
  - Why `Bounded` instead of `Unbounded`? If the downstream DB/storage slows down, an unbounded channel (or `ConcurrentQueue`) balloons RAM until the container OOM-kills! `Bounded` enforces true backpressure!
  - Why `SingleReader = true`? Enables lock-free internal reader optimizations in `Channel<T>`!
- **Batching with BOTH Size Trigger (100) AND Time Trigger (500ms) — The Subtle Cancellation Trap!**
  Let's trace carefully how to batch up to `100` items OR flush after `500ms` WITHOUT busy-spinning CPU or losing the item that was just read!
  1. Wait for the **first** item of a new batch using `await reader.WaitToReadAsync(stoppingToken)`.
     - Wait: What happens when `stoppingToken` fires on graceful shutdown?
     - **CRITICAL SHUTDOWN TRAP!** If `BackgroundService.ExecuteAsync(CancellationToken stoppingToken)` passes `stoppingToken` to `WaitToReadAsync`, the moment K8s sends `SIGTERM`, `WaitToReadAsync` throws `OperationCanceledException` and **ABORTS BEFORE DRAINING** the 5,000 events already sitting inside the `Channel`!!
     - **Master-Class Graceful Drain Pattern**:
       1. In `StopAsync(CancellationToken cancellationToken)` (override on `BackgroundService`!), FIRST call `_channel.Writer.TryComplete()` so no new events are accepted!
       2. Do NOT cancel the consumer's drain loop prematurely on `stoppingToken`—instead, let `ExecuteAsync` read until `reader.Completion` finishes (i.e., `WaitToReadAsync` returns `false` once the writer is completed AND the channel is completely drained!) using `CancellationToken.None` for the drain (respecting `StopAsync`'s own shutdown timeout token only as a hard ceiling)!
       3. Trace that!
          - Normal run: `WaitToReadAsync(CancellationToken.None)` sleeps efficiently with 0% CPU until an event arrives OR `_channel.Writer.TryComplete()` is called!
          - First event arrives -> start a 500ms batch-flush deadline (`using var batchCts = new CancellationTokenSource(batchWindow)`).
          - Inner loop: drain immediately available items via `reader.TryRead(out var item)` up to `batchSize`; if `< batchSize` and channel currently empty, `await reader.WaitToReadAsync(batchCts.Token)`!
          - When `batchCts.Token` fires (`OperationCanceledException`), break inner loop and flush the partial batch immediately!
          - When `_channel.Writer.TryComplete()` is called in `StopAsync`, `WaitToReadAsync` returns `false` once the channel is empty -> inner loop breaks -> final partial batch flushes cleanly -> outer loop exits cleanly -> `StopAsync` returns!
- **Edge Case Audit**:
  - **Producers calling `EnqueueAsync` after `TryComplete()`**: `WriteAsync` throws `ChannelClosedException` -> catch cleanly or expose `ValueTask<bool> TryEnqueueAsync(...)` returning `false` so HTTP endpoints return `503 Service Unavailable` cleanly during shutdown!
  - **Downstream flush throws transient exception**: Don't kill the entire `BackgroundService` on one transient DB hiccup! Log error, optionally retry/dead-letter, and always clear `batch` safely!
  - **Reuse a single `List<TelemetryEvent>(batchSize)`**: Zero per-batch list reallocation; clear after flush!

2. Mental Dry-Run:
- 5 events arrive at t=0ms -> outer loop wakes, reads all 5 via `TryRead`, waits on `WaitToReadAsync(500ms)`.
- At t=500ms -> `batchCts` expires -> flushes batch of 5 -> clears list -> loops back to wait for next event.
- 250 events burst at t=1000ms -> Batch 1 fills 100 items immediately via `TryRead` (0ms wait!) -> flushes -> Batch 2 fills 100 items -> flushes -> Batch 3 reads 50 -> waits 500ms -> flushes 50!
- `SIGTERM` arrives while 42 events are queued -> `StopAsync` calls `_channel.Writer.TryComplete()` -> consumer reads all 42, sees `WaitToReadAsync` return `false`, flushes the final 42 events, exits cleanly -> ZERO lost telemetry!""",
        answer=r"""A common mistake with `BackgroundService` + `Channel<T>` is passing `stoppingToken` directly to `WaitToReadAsync`: on `SIGTERM`, that cancels the consumer immediately and **drops** every event still buffered in the channel. Instead, override `StopAsync` to call `_channel.Writer.TryComplete()`, letting the consumer drain until the channel naturally closes and flush its final partial batch.

```csharp
using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Channels;
using System.Threading.Tasks;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;

public sealed record TelemetryEvent(string EventName, DateTimeOffset TimestampUtc, double Value);

public interface ITelemetrySink
{
    Task WriteBatchAsync(IReadOnlyList<TelemetryEvent> batch, CancellationToken cancellationToken);
}

public sealed class TelemetryPipeline : BackgroundService
{
    private readonly Channel<TelemetryEvent> _channel;
    private readonly ITelemetrySink _sink;
    private readonly ILogger<TelemetryPipeline> _logger;
    private readonly int _maxBatchSize;
    private readonly TimeSpan _maxBatchDelay;

    public TelemetryPipeline(
        ITelemetrySink sink,
        ILogger<TelemetryPipeline> logger,
        int channelCapacity = 10_000,
        int maxBatchSize = 100,
        TimeSpan? maxBatchDelay = null)
    {
        ArgumentNullException.ThrowIfNull(sink);
        ArgumentNullException.ThrowIfNull(logger);
        ArgumentOutOfRangeException.ThrowIfLessThan(channelCapacity, 1);
        ArgumentOutOfRangeException.ThrowIfLessThan(maxBatchSize, 1);

        _sink = sink;
        _logger = logger;
        _maxBatchSize = maxBatchSize;
        _maxBatchDelay = maxBatchDelay ?? TimeSpan.FromMilliseconds(500);

        // Bounded channel applies backpressure instead of OOMing under downstream slowdowns
        _channel = Channel.CreateBounded<TelemetryEvent>(new BoundedChannelOptions(channelCapacity)
        {
            FullMode = BoundedChannelFullMode.Wait,
            SingleWriter = false, // Multiple concurrent HTTP request threads
            SingleReader = true,  // Enables lock-free reader fast paths
        });
    }

    /// <summary>
    /// Enqueues an event with backpressure. Returns false if the service is shutting down.
    /// </summary>
    public async ValueTask<bool> TryEnqueueAsync(
        TelemetryEvent item,
        CancellationToken requestAborted = default)
    {
        try
        {
            await _channel.Writer.WriteAsync(item, requestAborted).ConfigureAwait(false);
            return true;
        }
        catch (ChannelClosedException)
        {
            return false; // Host is shutting down cleanly
        }
    }

    public override Task StopAsync(CancellationToken cancellationToken)
    {
        // Signal no new items will arrive, allowing ExecuteAsync to drain remaining items gracefully
        _channel.Writer.TryComplete();
        return base.StopAsync(cancellationToken);
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        var reader = _channel.Reader;
        var batch = new List<TelemetryEvent>(_maxBatchSize);

        // Wait without stoppingToken so StopAsync -> Writer.TryComplete() drains all queued events
        while (await reader.WaitToReadAsync(CancellationToken.None).ConfigureAwait(false))
        {
            batch.Clear();

            // Fast synchronous drain of immediately available items
            while (batch.Count < _maxBatchSize && reader.TryRead(out TelemetryEvent? item))
            {
                batch.Add(item);
            }

            // If batch is not full yet, wait up to _maxBatchDelay for more items before flushing
            if (batch.Count < _maxBatchSize && !reader.Completion.IsCompleted)
            {
                using var delayCts = new CancellationTokenSource(_maxBatchDelay);
                try
                {
                    while (batch.Count < _maxBatchSize)
                    {
                        if (reader.TryRead(out TelemetryEvent? item))
                        {
                            batch.Add(item);
                            continue;
                        }

                        bool more = await reader.WaitToReadAsync(delayCts.Token).ConfigureAwait(false);
                        if (!more)
                        {
                            break; // Channel completed & drained
                        }
                    }
                }
                catch (OperationCanceledException) when (delayCts.IsCancellationRequested)
                {
                    // Flush window elapsed: proceed to flush partial batch
                }
            }

            if (batch.Count > 0)
            {
                await FlushSafeAsync(batch).ConfigureAwait(false);
            }
        }
    }

    private async Task FlushSafeAsync(List<TelemetryEvent> batch)
    {
        try
        {
            // Give final sink flush a bounded timeout so shutdown cannot hang forever
            using var flushCts = new CancellationTokenSource(TimeSpan.FromSeconds(10));
            await _sink.WriteBatchAsync(batch, flushCts.Token).ConfigureAwait(false);
        }
        catch (Exception ex)
        {
            // Keep the background consumer alive across transient sink errors
            _logger.LogError(ex, "Failed to flush telemetry batch of {Count} events", batch.Count);
        }
    }
}
```

### Architecture Highlights
- **Zero lost events on rolling restart**: `StopAsync` completes the writer first; `ExecuteAsync` drains every buffered item and flushes the final partial batch before exiting.
- **Zero busy-waiting**: Blocks asynchronously in `WaitToReadAsync` when idle, and switches to synchronous `TryRead` under burst traffic.
- **Minimal GC pressure**: Reuses a single pre-sized `List<TelemetryEvent>(_maxBatchSize)` across batches.""",
    ),
    CodingExample(
        id="cs-003",
        domain="C#",
        task_type="optimization",
        difficulty="master",
        subtopics=["Span", "ReadOnlySpan", "SearchValues", "ArrayPool", "zero-allocation", ".NET-8"],
        user_prompt=(
            "Our .NET 8 ingestion service parses 500,000 structured log lines per second of the "
            "format `ts=1700000000;level=ERR;code=503;latency=42.75`, and `string.Split(';')` + "
            "`string.Split('=')` is creating gigabytes of Gen0/Gen2 GC garbage. Rewrite the "
            "parser using `ReadOnlySpan<char>` and .NET 8 `SearchValues<char>` for **zero heap "
            "allocations per line**, plus show how to safely use `ArrayPool<T>` when a scratch "
            "buffer is needed."
        ),
        thinking=r"""1. Deconstruct Performance & `Span<T>` Safety Rules:
- Input line format: `ts=1700000000;level=ERR;code=503;latency=42.75` (keys can appear in any order, extra whitespace or unknown fields may exist, malformed fields must return `false` cleanly without throwing!).
- **Zero heap allocations per line**:
  - NO `string.Split(...)` (allocates `string[]` + every substring!).
  - NO `Substring(...)` (allocates new `string`!).
  - NO `Dictionary<string, string>`!
  - NO boxing or `enum.TryParse(string)`!
  - Use `ReadOnlySpan<char>` slicing + `long.TryParse(span, NumberStyles.Integer, CultureInfo.InvariantCulture, out ...)` + `double.TryParse(span, NumberStyles.Float, CultureInfo.InvariantCulture, out ...)` + `span.SequenceEqual("ERR")`!
  - Notice **`CultureInfo.InvariantCulture`**! HUGE real-world bug catch: on European/German/French locales, `double.TryParse("42.75")` without `CultureInfo.InvariantCulture` expects a comma `42,75` and parses `"42.75"` as `4275.0` or fails!!
- **Use .NET 8 `SearchValues<char>`**:
  - `SearchValues.Create(";\r\n")` or `SearchValues.Create(" \t")` leverages SIMD (`IndexOfAny`) hardware acceleration in .NET 8!
- **Struct Return Type (`readonly record struct ParsedLogEntry`)**:
  - Lives completely on the stack -> 0 bytes allocated on the managed heap!
  - Use an enum `LogLevel` instead of storing a `string` for `level` (so parsing `level=ERR` allocates ZERO strings!).
- **`ArrayPool<T>` Safety Rules (for streaming/batch UTF-8 decoding or scratch buffers)**:
  1. `ArrayPool<T>.Shared.Rent(minLength)` returns an array that is **AT LEAST** `minLength` (often LARGER—e.g. next power of two!) AND contains **dirty leftover data from previous renters**!
     - NEVER iterate `buffer.Length`! Always slice `buffer.AsSpan(0, actualLength)`!
  2. ALWAYS return inside `finally { ArrayPool<T>.Shared.Return(buffer, clearArray: containsSensitiveData); }`!
  3. NEVER return the same rented array twice (double-return corrupts the pool across unrelated threads!) — guard by nulling or strict local `try/finally` scope!
  4. Remember `Span<T>` is a `ref struct` and **cannot cross `await` boundaries** (use `Memory<T>` across `await`, then `.Span` inside synchronous helper methods!).

2. Edge-Case Audit of the Span Parser:
- Empty line / trailing semicolon (`...;latency=42.75;`) -> skip empty segments cleanly!
- Missing `=` in a segment -> return `false` (malformed).
- Missing required field (track bitmask `int seenMask`, require all 4 bits `0b1111` set!) -> catches partial/truncated lines AND duplicate/missing fields!
- `double.IsFinite(latency)` check -> rejects `NaN` / `Infinity` in `latency=NaN`!
- Negative latency or negative HTTP status -> validate cleanly!

3. Mental Dry-Run:
- Input: `"ts=1700000000;level=ERR;code=503;latency=42.75"`.
- Loop slices up to next `';'` via `remaining.IndexOf(';')` (or `remaining.IndexOfAny(FieldDelimiters)`).
- Splits token on `'='` via `token.IndexOf('=')`.
- Key `"ts"` -> `long.TryParse(..., InvariantCulture)` -> sets bit 1.
- Key `"level"` -> `ParseLevel(val)` via `SequenceEqual` -> `LogLevel.Error`, sets bit 2.
- Key `"code"` -> `int.TryParse(..., InvariantCulture)` -> `503`, sets bit 4.
- Key `"latency"` -> `double.TryParse(..., InvariantCulture)` + `double.IsFinite` -> `42.75`, sets bit 8.
- Loop ends: `seenMask == 0b1111` -> returns `true` with `entry` on stack -> **0 bytes heap allocated!**""",
        answer=r"""Replacing `string.Split` with `ReadOnlySpan<char>` slicing, stack-allocated `readonly record struct` output, `SearchValues<char>`, and `CultureInfo.InvariantCulture` numeric span parsing drops per-line heap allocations to **0 bytes**.

```csharp
using System;
using System.Buffers;
using System.Globalization;
using System.Text;

public enum LogLevel : byte
{
    Unknown = 0,
    Debug = 1,
    Info = 2,
    Warn = 3,
    Error = 4,
}

public readonly record struct ParsedLogEntry(
    long TimestampUnix,
    LogLevel Level,
    int StatusCode,
    double LatencyMs
);

public static class ZeroAllocLogParser
{
    // .NET 8 SIMD-accelerated character search sets
    private static readonly SearchValues<char> WhitespaceChars = SearchValues.Create(" \t\r\n");

    private const int FlagTs = 1 << 0;
    private const int FlagLevel = 1 << 1;
    private const int FlagCode = 1 << 2;
    private const int FlagLatency = 1 << 3;
    private const int RequiredFlags = FlagTs | FlagLevel | FlagCode | FlagLatency;

    /// <summary>
    /// Parses a structured log line with ZERO managed heap allocations.
    /// </summary>
    public static bool TryParseLine(ReadOnlySpan<char> line, out ParsedLogEntry entry)
    {
        entry = default;

        long ts = 0;
        LogLevel level = LogLevel.Unknown;
        int code = 0;
        double latency = 0;
        int seenFlags = 0;

        ReadOnlySpan<char> remaining = TrimSpan(line);
        while (!remaining.IsEmpty)
        {
            int sepIdx = remaining.IndexOf(';');
            ReadOnlySpan<char> token;
            if (sepIdx < 0)
            {
                token = remaining;
                remaining = ReadOnlySpan<char>.Empty;
            }
            else
            {
                token = remaining[..sepIdx];
                remaining = remaining[(sepIdx + 1)..];
            }

            token = TrimSpan(token);
            if (token.IsEmpty)
            {
                continue; // Tolerate trailing semicolons cleanly
            }

            int eqIdx = token.IndexOf('=');
            if (eqIdx <= 0 || eqIdx == token.Length - 1)
            {
                return false; // Malformed key=value segment
            }

            ReadOnlySpan<char> key = TrimSpan(token[..eqIdx]);
            ReadOnlySpan<char> value = TrimSpan(token[(eqIdx + 1)..]);

            if (key.SequenceEqual("ts"))
            {
                if (!long.TryParse(value, NumberStyles.Integer, CultureInfo.InvariantCulture, out ts) || ts < 0)
                    return false;
                seenFlags |= FlagTs;
            }
            else if (key.SequenceEqual("level"))
            {
                if (!TryParseLevel(value, out level))
                    return false;
                seenFlags |= FlagLevel;
            }
            else if (key.SequenceEqual("code"))
            {
                if (!int.TryParse(value, NumberStyles.Integer, CultureInfo.InvariantCulture, out code) || code < 100 || code > 599)
                    return false;
                seenFlags |= FlagCode;
            }
            else if (key.SequenceEqual("latency"))
            {
                // Always pass InvariantCulture so '.' works regardless of OS locale, and reject NaN/Infinity
                if (!double.TryParse(value, NumberStyles.Float, CultureInfo.InvariantCulture, out latency)
                    || !double.IsFinite(latency)
                    || latency < 0)
                    return false;
                seenFlags |= FlagLatency;
            }
            // Unknown extra keys are safely ignored for forward compatibility
        }

        if (seenFlags != RequiredFlags)
        {
            return false;
        }

        entry = new ParsedLogEntry(ts, level, code, latency);
        return true;
    }

    /// <summary>
    /// Safely parses a UTF-8 byte line using stackalloc for typical lines and ArrayPool for large lines.
    /// </summary>
    public static bool TryParseUtf8Line(ReadOnlySpan<byte> utf8Line, out ParsedLogEntry entry)
    {
        int maxCharCount = Encoding.UTF8.GetMaxCharCount(utf8Line.Length);

        // Stack-allocate small lines (<= 512 chars) for zero pool overhead
        if (maxCharCount <= 512)
        {
            Span<char> stackBuf = stackalloc char[maxCharCount];
            int charLen = Encoding.UTF8.GetChars(utf8Line, stackBuf);
            return TryParseLine(stackBuf[..charLen], out entry);
        }

        // Rent from ArrayPool for large lines: NEVER trust rented.Length (it is >= maxCharCount and dirty)
        char[] rented = ArrayPool<char>.Shared.Rent(maxCharCount);
        try
        {
            int charLen = Encoding.UTF8.GetChars(utf8Line, rented);
            return TryParseLine(rented.AsSpan(0, charLen), out entry);
        }
        finally
        {
            // Pass clearArray: true if log lines can contain secrets/PII
            ArrayPool<char>.Shared.Return(rented, clearArray: false);
        }
    }

    private static ReadOnlySpan<char> TrimSpan(ReadOnlySpan<char> span)
    {
        int start = span.IndexOfAnyExcept(WhitespaceChars);
        if (start < 0)
        {
            return ReadOnlySpan<char>.Empty;
        }
        int end = span.LastIndexOfAnyExcept(WhitespaceChars);
        return span[start..(end + 1)];
    }

    private static bool TryParseLevel(ReadOnlySpan<char> value, out LogLevel level)
    {
        if (value.SequenceEqual("DBG")) { level = LogLevel.Debug; return true; }
        if (value.SequenceEqual("INF")) { level = LogLevel.Info; return true; }
        if (value.SequenceEqual("WRN")) { level = LogLevel.Warn; return true; }
        if (value.SequenceEqual("ERR")) { level = LogLevel.Error; return true; }
        level = LogLevel.Unknown;
        return false;
    }
}
```

### Critical Pitfalls Avoided
1. **Locale corruption**: Always pass `CultureInfo.InvariantCulture` to `double.TryParse` so `42.75` does not misparse on comma-decimal locales.
2. **`ArrayPool` dirty/oversized buffer bug**: `Rent(n)` may return an array much larger than `n` filled with stale data; always slice strictly to `rented.AsSpan(0, charLen)` and return inside `finally`.
3. **`stackalloc` stack-overflow guard**: Only uses `stackalloc` when `maxCharCount <= 512`, falling back safely to `ArrayPool<char>.Shared` for unexpectedly long lines.""",
    ),
    CodingExample(
        id="cs-004",
        domain="C#",
        task_type="optimization",
        difficulty="master",
        subtopics=["EF-Core", "N+1-query", "Cartesian-explosion", "AsNoTracking", "optimistic-concurrency", "DbContext"],
        user_prompt=(
            "Our ASP.NET Core + EF Core 8 endpoint has three severe problems: (1) fetching 50 "
            "orders with items and shipments returns 120,000 SQL rows (Cartesian explosion) and "
            "burns RAM tracking read-only entities, (2) running two `Task.WhenAll` queries on the "
            "injected `AppDbContext` throws `InvalidOperationException: A second operation was "
            "started on this context instance`, and (3) two admins editing an order simultaneously "
            "silently overwrite each other's changes. Fix all three properly."
        ),
        thinking=r"""1. Diagnose ALL 3 Classic EF Core 8 Production Issues:

- **Issue 1: Cartesian Explosion + Unnecessary Change Tracking!**
  - Doing `.Include(o => o.Items).Include(o => o.Shipments)` in a SINGLE SQL `LEFT JOIN` multiplies `Items × Shipments` per order! (50 orders × 50 items × 48 shipments = **120,000 duplicate rows** over the wire!).
  - Furthermore, fetching full entity graphs WITHOUT `.AsNoTracking()` registers every entity and navigation inside EF Core's Change Tracker (burning CPU & RAM on a read-only GET endpoint!).
  - **Master-Class Fixes**:
    1. Best for read endpoints: **Project directly into lightweight DTOs via `.Select(...)`** + `.AsNoTracking()` (fetches ONLY the columns the API actually needs AND skips Change Tracker overhead!).
    2. When loading multiple sibling collections in one query (whether full entities or projected collections): add **`.AsSplitQuery()`** so EF Core runs 3 crisp indexed queries (`orders`, `items`, `shipments`) instead of a massive Cartesian `JOIN`! (Note: remember deterministic `.OrderBy(o => o.Id)` is required with `AsSplitQuery()` + `Skip`/`Take` so split queries match the exact same page of parent rows!)

- **Issue 2: `DbContext` Is NOT Thread-Safe (`Task.WhenAll` Crash)!**
  - A single `DbContext` instance holds a single database connection and non-thread-safe Change Tracker. Calling `Task.WhenAll(db.Orders.CountAsync(), db.Customers.CountAsync())` on the same scoped `AppDbContext` crashes with `InvalidOperationException`!
  - Fix: Either **await sequentially** (often plenty fast!) OR, when genuinely parallel DB queries are needed, inject **`IDbContextFactory<AppDbContext>`** (registered via `AddDbContextFactory<AppDbContext>`) and open an independent short-lived `await using var ctx = await _dbFactory.CreateDbContextAsync(ct)` per concurrent task!

- **Issue 3: Lost Update Race Condition (Two Admins Overwriting Each Other)!**
  - Admin A loads Order (Status = Pending, Notes = "A"). Admin B loads Order (same snapshot). Admin A saves Notes = "Ship Friday". Admin B saves Notes = "Hold" -> silently clobbers Admin A's change!
  - Fix: **Optimistic Concurrency Control**!
    - Add a concurrency token on `Order`: `byte[] RowVersion` with `[Timestamp]` (SQL Server) OR `[ConcurrencyCheck]` / `IsConcurrencyToken()` `long Version` incremented on every save (works identically on **MySQL, PostgreSQL, SQLite, AND SQL Server** — HUGE cross-database catch, since MySQL does NOT have SQL Server's auto-updating `rowversion` binary column!).
    - Pass the client's `ExpectedVersion` back on update, set `db.Entry(order).Property(o => o.Version).OriginalValue = request.ExpectedVersion;`, increment `order.Version++`, and catch **`DbUpdateConcurrencyException`** -> map to HTTP **409 Conflict**!
    - CRITICAL SUBTLETY: If you just load `order` from DB and DON'T set `OriginalValue = request.ExpectedVersion`, EF Core generates `WHERE Version = <freshly loaded version>` and **COMPLETELY DEFEATS** optimistic concurrency across HTTP requests!! Setting `OriginalValue = request.ExpectedVersion` forces `UPDATE Orders SET ..., Version = @newVer WHERE Id = @id AND Version = @expectedVer` so stale HTTP clients are GUARANTEED to get `DbUpdateConcurrencyException`!

2. Mental Check:
- Verify all 3 solutions are crisp, idiomatic EF Core 8 / C# 12 with `CancellationToken` propagation, `AsNoTracking()`, `AsSplitQuery()`, `OrderBy`, `IDbContextFactory<AppDbContext>`, and explicit `OriginalValue` concurrency token binding!""",
        answer=r"""Each of these three failures has a clean, idiomatic EF Core 8 solution:

### 1. Eliminating Cartesian Explosions & Tracking Overhead
Project directly into DTOs (fetching only required columns), disable change tracking with `AsNoTracking()`, add a deterministic `OrderBy`, and split multi-collection queries via `AsSplitQuery()`.

```csharp
using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.EntityFrameworkCore;

public sealed record OrderSummaryDto(
    long Id,
    string Status,
    long Version,
    List<OrderItemDto> Items,
    List<ShipmentDto> Shipments
);

public sealed record OrderItemDto(long ProductId, int Quantity, long UnitPriceCents);
public sealed record ShipmentDto(string TrackingNumber, string Carrier);

public sealed class OrderQueryService(IDbContextFactory<AppDbContext> dbFactory)
{
    public async Task<List<OrderSummaryDto>> GetRecentOrdersAsync(
        int take,
        CancellationToken cancellationToken)
    {
        await using AppDbContext db = await dbFactory.CreateDbContextAsync(cancellationToken);

        return await db.Orders
            .AsNoTracking()
            // Splits Orders, Items, and Shipments into 3 clean queries instead of a Cartesian JOIN
            .AsSplitQuery()
            // Deterministic OrderBy is mandatory with AsSplitQuery() + Take()
            .OrderByDescending(o => o.CreatedAtUtc)
            .ThenByDescending(o => o.Id)
            .Take(take)
            .Select(o => new OrderSummaryDto(
                o.Id,
                o.Status,
                o.Version,
                o.Items.Select(i => new OrderItemDto(i.ProductId, i.Quantity, i.UnitPriceCents)).ToList(),
                o.Shipments.Select(s => new ShipmentDto(s.TrackingNumber, s.Carrier)).ToList()
            ))
            .ToListAsync(cancellationToken);
    }

    // Fix 2: Never share one DbContext across Task.WhenAll—create one short-lived context per task
    public async Task<(int PendingOrders, int ActiveCustomers)> GetDashboardCountsAsync(
        CancellationToken cancellationToken)
    {
        Task<int> ordersTask = CountPendingOrdersAsync(cancellationToken);
        Task<int> customersTask = CountActiveCustomersAsync(cancellationToken);

        await Task.WhenAll(ordersTask, customersTask);
        return (await ordersTask, await customersTask);
    }

    private async Task<int> CountPendingOrdersAsync(CancellationToken ct)
    {
        await using AppDbContext db = await dbFactory.CreateDbContextAsync(ct);
        return await db.Orders.AsNoTracking().CountAsync(o => o.Status == "Pending", ct);
    }

    private async Task<int> CountActiveCustomersAsync(CancellationToken ct)
    {
        await using AppDbContext db = await dbFactory.CreateDbContextAsync(ct);
        return await db.Customers.AsNoTracking().CountAsync(c => c.IsActive, ct);
    }
}
```

---

### 3. Stopping Silent Overwrites with Optimistic Concurrency
Use a database-agnostic integer concurrency token (`Version`) so it works identically on MySQL, PostgreSQL, and SQL Server. **Crucially**, bind `OriginalValue` to the client's `expectedVersion`—otherwise EF Core checks against the version it just re-fetched from the database and silently misses stale writes.

```csharp
using System.ComponentModel.DataAnnotations;
using Microsoft.EntityFrameworkCore;

public sealed class Order
{
    public long Id { get; set; }
    public string Status { get; set; } = "Pending";
    public string Notes { get; set; } = string.Empty;
    public DateTime CreatedAtUtc { get; set; }

    [ConcurrencyCheck]
    public long Version { get; set; }

    public List<OrderItem> Items { get; set; } = [];
    public List<Shipment> Shipments { get; set; } = [];
}

public sealed class ConcurrencyConflictException(long orderId)
    : Exception($"Order {orderId} was modified by another user. Reload and retry.");

public sealed class OrderCommandService(AppDbContext db)
{
    public async Task UpdateOrderNotesAsync(
        long orderId,
        string newNotes,
        long expectedVersion,
        CancellationToken cancellationToken)
    {
        Order? order = await db.Orders
            .FirstOrDefaultAsync(o => o.Id == orderId, cancellationToken);

        if (order is null)
        {
            throw new KeyNotFoundException($"Order {orderId} not found.");
        }

        // CRITICAL: Force EF Core's WHERE clause to check the client's original version
        db.Entry(order).Property(o => o.Version).OriginalValue = expectedVersion;

        order.Notes = newNotes;
        order.Version = expectedVersion + 1;

        try
        {
            // Generates: UPDATE Orders SET Notes = @p0, Version = @p1 WHERE Id = @p2 AND Version = @expectedVersion
            await db.SaveChangesAsync(cancellationToken);
        }
        catch (DbUpdateConcurrencyException)
        {
            // Map this to HTTP 409 Conflict at the API layer
            throw new ConcurrencyConflictException(orderId);
        }
    }
}
```""",
    ),
    CodingExample(
        id="cs-005",
        domain="C#",
        task_type="bug_hunt",
        difficulty="master",
        subtopics=["HttpClient", "socket-exhaustion", "SocketsHttpHandler", "IAsyncDisposable", "IDisposable"],
        user_prompt=(
            "Under moderate traffic, our .NET 8 microservice throws `SocketException: Only one "
            "usage of each socket address is normally permitted` (port exhaustion), and when we "
            "switched to a single static `HttpClient`, it stopped noticing blue/green DNS IP "
            "changes. Explain why both failed and write a production typed HTTP client wrapper "
            "using `SocketsHttpHandler` + proper `IDisposable`/`IAsyncDisposable` resource hygiene."
        ),
        thinking=r"""1. Diagnose BOTH Famous .NET `HttpClient` Traps:
- **Trap 1: `using var client = new HttpClient()` per request -> Ephemeral Port Exhaustion (`TIME_WAIT`)!**
  Disposing `HttpClient` closes the underlying TCP socket, leaving it in OS `TIME_WAIT` for 60–240 seconds! Under 500 req/s, all ~16,000–64,000 ephemeral TCP ports fill up with `TIME_WAIT` sockets -> instant `SocketException`!
- **Trap 2: Single `static readonly HttpClient` with default settings -> Stale DNS Forever!**
  `HttpClient` pools persistent TCP connections indefinitely by default, and DNS is resolved ONLY when opening a brand-new TCP connection! When an upstream load balancer rotates IPs during a blue/green deploy, the static `HttpClient` keeps sending traffic to the dead/old IP forever!
- **The Official .NET 8 Master-Class Solution** (TWO valid production patterns):
  1. **Pattern A (ASP.NET Core DI)**: `IHttpClientFactory` (`services.AddHttpClient<BillingApiClient>(...)`) — automatically rotates `HttpMessageHandler` lifetimes cleanly!
  2. **Pattern B (Standalone / Non-DI / High-Perf Long-Lived Singleton)**: Long-lived `HttpClient` backed by **`SocketsHttpHandler`** with **`PooledConnectionLifetime = TimeSpan.FromMinutes(2)`** (or 5m) and `PooledConnectionIdleTimeout = TimeSpan.FromMinutes(1)` and `ConnectTimeout = TimeSpan.FromSeconds(5)`!
     - Why does `SocketsHttpHandler.PooledConnectionLifetime` solve BOTH problems simultaneously?
       - Connections ARE pooled and reused across requests (zero `TIME_WAIT` port exhaustion!).
       - Any connection older than `PooledConnectionLifetime` is gracefully recycled after completing its current request, forcing a fresh DNS lookup (zero stale DNS during blue/green deploys!).
       - No `IHttpClientFactory` handler-rotation cookie/state gotchas!

2. Exhaustive `HttpClient` & Disposal Edge-Case Audit:
- **Edge Case 1: `HttpCompletionOption.ResponseHeadersRead` + `using HttpResponseMessage response`!**
  Always dispose `HttpResponseMessage` (especially on error paths or streaming!) so the underlying pooled connection returns cleanly to the pool!
- **Edge Case 2: `ObjectDisposedException.ThrowIf(_disposed, this)` + Thread-Safe Idempotent Disposal!**
  Use `Interlocked.Exchange(ref _disposed, 1) != 0` so concurrent `Dispose()` / `DisposeAsync()` calls never double-dispose!
- **Edge Case 3: Per-Request Timeout vs `HttpClient.Timeout`!**
  `HttpClient.Timeout` applies globally and mutating it after first request throws `InvalidOperationException`! Set `HttpClient.Timeout = Timeout.InfiniteTimeSpan` (or sensible upper cap) and enforce per-call timeouts via `CancellationTokenSource.CreateLinkedTokenSource(ct)` with `CancelAfter(perCallTimeout)`—and distinguish caller cancellation from timeout cleanly!
- **Edge Case 4: `HttpRequestMessage` cannot be sent twice!**
  Always create a fresh `using var request = new HttpRequestMessage(...)` per attempt (important if ever retrying!).

3. Mental Dry-Run:
- Constructor builds `SocketsHttpHandler` (`PooledConnectionLifetime = 2m`, `PooledConnectionIdleTimeout = 1m`, `ConnectTimeout = 5s`, `MaxConnectionsPerServer = 64`), passes to `new HttpClient(handler, disposeHandler: true)`.
- `GetInvoiceAsync(id, ct)`: checks `ObjectDisposedException.ThrowIf`, links timeout CTS, sends `HttpRequestMessage` with `ResponseHeadersRead`, `using var response`, checks `EnsureSuccessStatusCode()`, deserializes JSON via `ReadFromJsonAsync`.
- `Dispose()` / `DisposeAsync()`: atomic `Interlocked.Exchange` guard, disposes `_httpClient` (which disposes `SocketsHttpHandler` via `disposeHandler: true`) cleanly once!""",
        answer=r"""### Why Both Approaches Failed
1. **`using var client = new HttpClient()` per request**: Disposing `HttpClient` tears down the TCP socket into OS `TIME_WAIT` (~60–240s), exhausting ephemeral ports under load.
2. **Default `static HttpClient`**: Keeps pooled TCP connections open indefinitely and never re-resolves DNS, so traffic continues hitting retired IPs after blue/green deployments.

### The .NET 8 Fix: Long-Lived `HttpClient` + `SocketsHttpHandler.PooledConnectionLifetime`
Setting `PooledConnectionLifetime` (typically 2–5 minutes) keeps connections pooled (zero port exhaustion) while gracefully recycling old sockets so DNS updates are picked up automatically. *(In ASP.NET Core DI, you can also register this class as a singleton or wire `AddHttpClient<T>()` with `ConfigurePrimaryHttpMessageHandler`.)*

```csharp
using System;
using System.Net;
using System.Net.Http;
using System.Net.Http.Json;
using System.Threading;
using System.Threading.Tasks;

public sealed record InvoiceDto(string Id, long AmountCents, string Currency);

public sealed class BillingApiClient : IDisposable, IAsyncDisposable
{
    private readonly HttpClient _httpClient;
    private readonly TimeSpan _defaultRequestTimeout;
    private int _disposed; // 0 = active, 1 = disposed (Interlocked for thread-safe idempotency)

    public BillingApiClient(Uri baseAddress, TimeSpan? defaultRequestTimeout = null)
    {
        ArgumentNullException.ThrowIfNull(baseAddress);
        _defaultRequestTimeout = defaultRequestTimeout ?? TimeSpan.FromSeconds(10);

        var handler = new SocketsHttpHandler
        {
            // Forces periodic connection recycling so DNS changes are respected
            PooledConnectionLifetime = TimeSpan.FromMinutes(2),
            PooledConnectionIdleTimeout = TimeSpan.FromMinutes(1),
            ConnectTimeout = TimeSpan.FromSeconds(5),
            MaxConnectionsPerServer = 64,
            AutomaticDecompression = DecompressionMethods.GZip | DecompressionMethods.Brotli,
        };

        // disposeHandler: true ensures _httpClient.Dispose() also disposes SocketsHttpHandler
        _httpClient = new HttpClient(handler, disposeHandler: true)
        {
            BaseAddress = baseAddress,
            // Manage per-request timeouts via linked CancellationTokenSource instead of global Timeout
            Timeout = Timeout.InfiniteTimeSpan,
        };
    }

    public async Task<InvoiceDto?> GetInvoiceAsync(
        string invoiceId,
        CancellationToken cancellationToken = default)
    {
        ObjectDisposedException.ThrowIf(Volatile.Read(ref _disposed) != 0, this);
        ArgumentException.ThrowIfNullOrWhiteSpace(invoiceId);

        using var timeoutCts = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken);
        timeoutCts.CancelAfter(_defaultRequestTimeout);

        using var request = new HttpRequestMessage(
            HttpMethod.Get,
            $"v1/invoices/{Uri.EscapeDataString(invoiceId)}");

        try
        {
            // Always dispose HttpResponseMessage so the pooled connection returns cleanly
            using HttpResponseMessage response = await _httpClient
                .SendAsync(request, HttpCompletionOption.ResponseHeadersRead, timeoutCts.Token)
                .ConfigureAwait(false);

            if (response.StatusCode == HttpStatusCode.NotFound)
            {
                return null;
            }

            response.EnsureSuccessStatusCode();

            return await response.Content
                .ReadFromJsonAsync<InvoiceDto>(cancellationToken: timeoutCts.Token)
                .ConfigureAwait(false);
        }
        catch (OperationCanceledException) when (!cancellationToken.IsCancellationRequested)
        {
            // Distinguish our per-request timeout from external caller cancellation
            throw new TimeoutException(
                $"GET invoice '{invoiceId}' timed out after {_defaultRequestTimeout.TotalSeconds:F1}s.");
        }
    }

    public void Dispose()
    {
        if (Interlocked.Exchange(ref _disposed, 1) != 0)
        {
            return;
        }
        _httpClient.Dispose();
    }

    public ValueTask DisposeAsync()
    {
        Dispose();
        return ValueTask.CompletedTask;
    }
}
```

### Resource Hygiene Verified
- **Thread-safe idempotent disposal**: `Interlocked.Exchange` prevents double-disposal races and `ObjectDisposedException.ThrowIf` guards post-dispose calls.
- **Zero socket starvation + fresh DNS**: `PooledConnectionLifetime = 2 minutes` + `using HttpResponseMessage` keeps sockets pooled and DNS fresh.
- **Safe URI encoding**: `Uri.EscapeDataString(invoiceId)` prevents path-segment injection.""",
    ),
    CodingExample(
        id="cs-006",
        domain="C#",
        task_type="feature_engineering",
        difficulty="master",
        subtopics=["rate-limiter", "TokenBucket", "TimeProvider", "ConcurrentDictionary", "thread-safety", ".NET-8"],
        eval_split=True,
        user_prompt=(
            "Implement a thread-safe, memory-bounded per-tenant Token Bucket rate limiter in .NET 8 "
            "that uses `TimeProvider` (so unit tests can deterministically control time without "
            "`Thread.Sleep`), handles `ConcurrentDictionary.GetOrAdd` value-factory races properly, "
            "evicts stale idle keys to prevent unbounded memory growth, and avoids floating-point "
            "clock-drift bugs."
        ),
        thinking=r"""1. Deconstruct All Concurrency, Timing & Memory Traps:
- **Trap 1: Using `DateTime.UtcNow` instead of `TimeProvider.GetTimestamp()`!**
  1. `DateTime.UtcNow` jumps backward/forward on NTP adjustments!
  2. Hardcoding `Stopwatch.GetTimestamp()` directly makes unit testing impossible without flaky `Task.Delay`!
  3. **.NET 8's `TimeProvider`** solves BOTH: `timeProvider.GetTimestamp()` + `timeProvider.GetElapsedTime(lastTicks, nowTicks)` is **monotonic** in production (`TimeProvider.System`) AND **100% deterministic** in unit tests (`FakeTimeProvider`)!
- **Trap 2: `ConcurrentDictionary.GetOrAdd` Factory Race & Stale-Eviction Race!**
  - `ConcurrentDictionary.GetOrAdd(key, k => new Bucket(...))` can invoke the factory delegate MULTIPLE times concurrently (discarding extras)—for a pure `new Bucket(...)` without unmanaged resources that's fine, though passing a static factory lambda `(k, state) => new Bucket(...)` avoids closure allocations on every lookup!
  - **MUCH BIGGER RACE (Eviction vs Acquisition Race!!)**:
    Suppose Thread A gets `bucket` from `_buckets` and is about to lock `bucket`, while Thread B (cleanup sweep) sees `bucket` was idle > 10 minutes and removes `key` from `_buckets`!
    Now Thread A acquires a token from an **orphaned evicted bucket** while Thread C creates a BRAND-NEW full bucket for the same tenant!
    Fix: Store a `bool _evicted` flag inside `Bucket` (mutated ONLY while holding `bucket`'s lock!):
    - Cleanup sweep locks `bucket`, checks if still idle, sets `_evicted = true`, and removes via `_buckets.TryRemove(KeyValuePair.Create(key, bucket))` (value-matched remove in .NET 5+/8+!).
    - `TryAcquire` locks `bucket`: if `_evicted` is `true`, release lock and retry `_buckets.GetOrAdd(...)` once!
    WHAT A MASTER-CLASS CONCURRENCY CATCH!
- **Trap 3: Unbounded Memory Growth Under Random-Key DDoS!**
  If an attacker hits the API from 5,000,000 random spoofed IPs/keys, `_buckets` grows forever and OOMs!
  Fix:
  1. Enforce `maxTrackedKeys` cap (when count approaches cap, trigger an idle-eviction sweep; if still above cap, fail-closed or evict safely).
  2. Run periodic lightweight eviction (e.g., triggered every N calls or via explicit `EvictIdleBuckets()` method—avoiding background timers that leak if caller forgets `Dispose()`, OR implementing `IDisposable` cleanly if using `ITimer`). Keeping `EvictIdleBuckets()` both callable on demand AND automatically triggered periodically via an `Interlocked` cadence guard is zero-leak and completely deterministic under `TimeProvider`!
- **Trap 4: Token Refill Precision & Negative Elapsed Time!**
  - Compute elapsed seconds via `_timeProvider.GetElapsedTime(lastRefillTicks, nowTicks).TotalSeconds`.
  - Guard `if (elapsedSec > 0)` before adding tokens, and clamp `tokens = Math.Min(capacity, tokens + elapsedSec * refillPerSec)` (never exceeds burst capacity!).
  - Guard against `tokensRequested <= 0` or `tokensRequested > capacity`!

2. Mental Dry-Run:
- Capacity = 10, refillRate = 2 tokens/sec.
- t = 0s: 10 calls succeed (tokens: 10 -> 0); 11th call returns `Allowed = false`, `RetryAfter = 0.5s`!
- Advance `FakeTimeProvider` by 1.5s: refill adds `3.0` tokens -> next 3 calls succeed, 4th denied with `RetryAfter = 0.5s`!
- Advance `FakeTimeProvider` by 15 minutes -> idle sweep locks bucket, sees idle > `idleTtl`, marks `_evicted = true`, removes `(key, bucket)` -> memory reclaimed cleanly!
- Concurrent acquire racing with eviction -> sees `_evicted == true`, loops and gets fresh bucket cleanly with zero lost updates!""",
        answer=r"""Building a production-grade per-tenant rate limiter in .NET 8 requires solving three subtle issues: (1) using `TimeProvider.GetTimestamp()` / `GetElapsedTime()` for monotonic, unit-testable timing, (2) preventing a **check-then-evict race** where a thread acquires tokens from a bucket that was just evicted, and (3) bounding key cardinality so spoofed-key floods cannot exhaust RAM.

```csharp
using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Threading;

public readonly record struct RateLimitLease(
    bool IsAllowed,
    double RemainingTokens,
    TimeSpan RetryAfter
);

public sealed class TokenBucketRateLimiter
{
    private sealed class Bucket(double initialTokens, long nowTicks)
    {
        public readonly object Sync = new();
        public double Tokens = initialTokens;
        public long LastRefillTicks = nowTicks;
        public long LastAccessTicks = nowTicks;
        public bool Evicted;
    }

    private readonly ConcurrentDictionary<string, Bucket> _buckets = new(StringComparer.Ordinal);
    private readonly double _capacity;
    private readonly double _refillPerSecond;
    private readonly TimeSpan _idleTtl;
    private readonly int _maxTrackedKeys;
    private readonly TimeProvider _timeProvider;
    private int _opsSinceSweep;
    private int _sweepInProgress;

    public TokenBucketRateLimiter(
        double capacity,
        double refillPerSecond,
        TimeSpan? idleTtl = null,
        int maxTrackedKeys = 100_000,
        TimeProvider? timeProvider = null)
    {
        if (!double.IsFinite(capacity) || capacity <= 0)
            throw new ArgumentOutOfRangeException(nameof(capacity), "Capacity must be positive.");
        if (!double.IsFinite(refillPerSecond) || refillPerSecond <= 0)
            throw new ArgumentOutOfRangeException(nameof(refillPerSecond), "Refill rate must be positive.");
        ArgumentOutOfRangeException.ThrowIfLessThan(maxTrackedKeys, 1);

        _capacity = capacity;
        _refillPerSecond = refillPerSecond;
        _idleTtl = idleTtl ?? TimeSpan.FromMinutes(10);
        _maxTrackedKeys = maxTrackedKeys;
        _timeProvider = timeProvider ?? TimeProvider.System;
    }

    public RateLimitLease TryAcquire(string tenantKey, double tokensRequested = 1.0)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(tenantKey);
        if (!double.IsFinite(tokensRequested) || tokensRequested <= 0)
            throw new ArgumentOutOfRangeException(nameof(tokensRequested));
        if (tokensRequested > _capacity)
            return new RateLimitLease(false, 0, TimeSpan.MaxValue);

        // Trigger periodic non-blocking idle sweep to bound memory under high key churn
        if ((Interlocked.Increment(ref _opsSinceSweep) & 1023) == 0 || _buckets.Count > _maxTrackedKeys)
        {
            TrySweepIdleBuckets();
        }

        long nowTicks = _timeProvider.GetTimestamp();

        // Loop handles the rare race where a fetched bucket is simultaneously evicted by a sweep
        while (true)
        {
            // If key is brand new and we are still at hard cardinality cap after sweeping, fail closed
            if (!_buckets.TryGetValue(tenantKey, out Bucket? bucket))
            {
                if (_buckets.Count >= _maxTrackedKeys)
                {
                    return new RateLimitLease(false, 0, TimeSpan.FromSeconds(1));
                }

                // Allocation-free factory overload passes state explicitly
                bucket = _buckets.GetOrAdd(
                    tenantKey,
                    static (_, state) => new Bucket(state.Capacity, state.NowTicks),
                    (Capacity: _capacity, NowTicks: nowTicks));
            }

            lock (bucket.Sync)
            {
                if (bucket.Evicted)
                {
                    continue; // Bucket was just evicted; fetch/create the current instance
                }

                TimeSpan elapsed = _timeProvider.GetElapsedTime(bucket.LastRefillTicks, nowTicks);
                if (elapsed > TimeSpan.Zero)
                {
                    double replenished = elapsed.TotalSeconds * _refillPerSecond;
                    bucket.Tokens = Math.Min(_capacity, bucket.Tokens + replenished);
                    bucket.LastRefillTicks = nowTicks;
                }

                bucket.LastAccessTicks = nowTicks;

                if (bucket.Tokens >= tokensRequested)
                {
                    bucket.Tokens -= tokensRequested;
                    return new RateLimitLease(true, bucket.Tokens, TimeSpan.Zero);
                }

                double deficit = tokensRequested - bucket.Tokens;
                TimeSpan retryAfter = TimeSpan.FromSeconds(deficit / _refillPerSecond);
                return new RateLimitLease(false, bucket.Tokens, retryAfter);
            }
        }
    }

    public int EvictIdleBuckets()
    {
        long nowTicks = _timeProvider.GetTimestamp();
        int removed = 0;

        foreach (KeyValuePair<string, Bucket> kvp in _buckets)
        {
            Bucket bucket = kvp.Value;
            bool shouldRemove = false;

            lock (bucket.Sync)
            {
                if (!bucket.Evicted && _timeProvider.GetElapsedTime(bucket.LastAccessTicks, nowTicks) >= _idleTtl)
                {
                    bucket.Evicted = true;
                    shouldRemove = true;
                }
            }

            if (shouldRemove && _buckets.TryRemove(kvp))
            {
                removed++;
            }
        }

        return removed;
    }

    private void TrySweepIdleBuckets()
    {
        // Only one thread runs a sweep at a time; others proceed immediately without blocking
        if (Interlocked.Exchange(ref _sweepInProgress, 1) != 0)
        {
            return;
        }
        try
        {
            EvictIdleBuckets();
        }
        finally
        {
            Volatile.Write(ref _sweepInProgress, 0);
        }
    }

    public int TrackedKeyCount => _buckets.Count;
}
```

### Safeguards Verified
- **Deterministic unit testing**: Inject `FakeTimeProvider` (from `Microsoft.Extensions.TimeProvider.Testing`) to test exact burst refill and TTL eviction in milliseconds with zero `Thread.Sleep`.
- **No eviction race**: Setting `bucket.Evicted = true` under `bucket.Sync` and removing with `_buckets.TryRemove(kvp)` ensures no caller ever mutates an orphaned bucket.
- **Closure-free lookups**: Uses the `GetOrAdd(key, static factory, state)` overload to avoid per-call lambda allocations.""",
    ),
]
