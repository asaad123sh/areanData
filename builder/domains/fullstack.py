"""Cross-Stack & FFI Master-Class Deep-Thinking Examples."""

from builder.schema import CodingExample

EXAMPLES: list[CodingExample] = [
    CodingExample(
        id="fullstack-001",
        domain="Full-Stack (HTML+CSS+JS+Node.js+MySQL)",
        task_type="architecture",
        difficulty="master",
        subtopics=["HTML5", "CSS", "JavaScript", "Node.js", "MySQL", "CSRF", "optimistic-UI", "idempotency"],
        user_prompt=(
            "Build a complete, end-to-end, production-hardened 'Bookmark / Save Item' feature "
            "spanning HTML, CSS, Vanilla JS (`fetch` + `AbortController`), Node.js (`mysql2/promise`), "
            "and MySQL 8. Guard against double-click race conditions, CSRF, SQL injection, "
            "accessibility gaps (`aria-pressed`), and out-of-sync UI state when a request fails."
        ),
        thinking=r"""1. Deconstruct Full-Stack Invariants Across All 5 Layers:
- **MySQL 8 Layer**:
  - Table `user_bookmarks (user_id BIGINT UNSIGNED, item_id BIGINT UNSIGNED, created_at DATETIME(6), PRIMARY KEY (user_id, item_id))`.
  - Why composite `PRIMARY KEY (user_id, item_id)`? Guarantees **100% database-level idempotency** (impossible to insert duplicate bookmarks even under double-click races!) AND fast lookup by `user_id`!
  - Adding bookmark: `INSERT IGNORE INTO user_bookmarks (user_id, item_id) VALUES (?, ?)` (or `ON DUPLICATE KEY UPDATE created_at = created_at` so real FK/type errors aren't silenced!).
  - Removing bookmark: `DELETE FROM user_bookmarks WHERE user_id = ? AND item_id = ?` (naturally idempotent!).
- **Node.js API Layer**:
  - **CRITICAL DESIGN INSIGHT**: Do **NOT** make a single `/toggle` endpoint! Why? A `/toggle` endpoint is **NOT idempotent**—if a mobile client retries a timed-out toggle, it flips the state BACK!
  - Instead, expose **idempotent desired-state endpoints**: `PUT /api/bookmarks/:itemId` (ensure saved -> `200`/`204`) and `DELETE /api/bookmarks/:itemId` (ensure removed -> `200`/`204`)!
  - Authenticate `userId` strictly from the verified server-side session/JWT (NEVER trust `userId` from request body!).
  - Defend against CSRF via custom header / CSRF token validation + `SameSite=Lax`/`Strict` session cookies + Origin check.
  - Validate `itemId` as strict positive integer (`BigInt` / regex `/^[1-9]\d{0,18}$/`).
- **HTML & CSS Layer**:
  - Native `<button type="button" class="bookmark-btn" data-item-id="42" aria-pressed="false">` (NEVER `<div onclick>`!).
  - Visual pressed state driven directly by `[aria-pressed="true"]` in CSS—single source of truth between accessibility state and visual styling!
  - Forced-colors safe border + `:focus-visible` outline.
- **Vanilla JS Layer**:
  - Optimistic UI update immediately flips `aria-pressed` for snappy feel, disables/tracks per-item `AbortController` (cancelling stale older click if user rapidly clicks Save -> Unsave -> Save -> only the **LATEST desired state** wins via `PUT` or `DELETE`!).
  - Wait: Trace rapid clicking (Save -> Unsave -> Save in 100ms)!
    - Click 1: desired = `true`, fires `PUT` with `controller1`, `seq = 1`.
    - Click 2: aborts `controller1`, desired = `false`, fires `DELETE` with `controller2`, `seq = 2`.
    - Click 3: aborts `controller2`, desired = `true`, fires `PUT` with `controller3`, `seq = 3`.
    - Because `PUT` and `DELETE` are idempotent, even if `controller1`'s `PUT` already reached MySQL right before abort, `controller3`'s `PUT` guarantees the final DB state is `saved = true`, matching the UI!
    - If Click 3's network call fails (500 / offline) and `seq === latestSeq`: **revert** `aria-pressed` to the last confirmed server state and announce error via `role="alert"`!

2. Verify Syntax Across All 5 Languages:
- SQL: Valid MySQL 8 InnoDB `CREATE TABLE` + parameterized queries.
- Node.js: Clean ESM handler validating `itemId`, CSRF token, session `userId`, handling FK violation `1452` (`404 Item not found`).
- HTML/CSS/JS: Semantic, accessible, CSP-safe, zero XSS, zero race conditions!""",
        answer=r"""A common mistake in bookmark/like features is building a `POST /toggle` endpoint—if a flaky mobile network retries a request, toggling flips the state backward. Using **idempotent `PUT` (save) and `DELETE` (remove)** backed by a composite MySQL primary key guarantees that even rapid click-spamming converges to the exact desired state.

### 1. MySQL 8 Schema
```sql
CREATE TABLE user_bookmarks (
  user_id    BIGINT UNSIGNED NOT NULL,
  item_id    BIGINT UNSIGNED NOT NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY (user_id, item_id),
  KEY idx_bookmarks_item (item_id),
  CONSTRAINT fk_bookmarks_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  CONSTRAINT fk_bookmarks_item FOREIGN KEY (item_id) REFERENCES items(id) ON DELETE CASCADE
) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_0900_ai_ci;
```

### 2. Node.js (`mysql2/promise`) Idempotent Endpoint Handler
```js
import { timingSafeEqual } from 'node:crypto';

const POSITIVE_INT_RE = /^[1-9]\d{0,18}$/;
const MYSQL_ERR_NO_REFERENCED_ROW = 1452;

function validCsrf(sessionToken, headerToken) {
  if (typeof sessionToken !== 'string' || typeof headerToken !== 'string') return false;
  const a = Buffer.from(sessionToken, 'utf8');
  const b = Buffer.from(headerToken, 'utf8');
  return a.length > 0 && a.length === b.length && timingSafeEqual(a, b);
}

/**
 * Handles PUT /api/bookmarks/:itemId and DELETE /api/bookmarks/:itemId.
 */
export async function handleBookmarkRequest(req, res, pool) {
  // Always derive userId from verified server session, NEVER from client payload
  const userId = req.session?.userId;
  if (!userId) {
    return res.status(401).json({ error: 'Authentication required' });
  }

  if (!validCsrf(req.session.csrfToken, req.headers['x-csrf-token'])) {
    return res.status(403).json({ error: 'Invalid CSRF token' });
  }

  const rawItemId = req.params.itemId;
  if (typeof rawItemId !== 'string' || !POSITIVE_INT_RE.test(rawItemId)) {
    return res.status(400).json({ error: 'Invalid itemId' });
  }

  try {
    if (req.method === 'PUT') {
      // Idempotent upsert without silencing real FK/constraint errors (unlike INSERT IGNORE)
      await pool.execute(
        `INSERT INTO user_bookmarks (user_id, item_id)
         VALUES (?, ?)
         ON DUPLICATE KEY UPDATE created_at = created_at`,
        [userId, rawItemId]
      );
      return res.status(200).json({ saved: true });
    }

    if (req.method === 'DELETE') {
      await pool.execute(
        `DELETE FROM user_bookmarks WHERE user_id = ? AND item_id = ?`,
        [userId, rawItemId]
      );
      return res.status(200).json({ saved: false });
    }

    return res.status(405).json({ error: 'Method Not Allowed' });
  } catch (err) {
    if (err?.errno === MYSQL_ERR_NO_REFERENCED_ROW) {
      return res.status(404).json({ error: 'Item not found' });
    }
    throw err;
  }
}
```

### 3. Semantic HTML + Accessible CSS
```html
<button
  type="button"
  class="bookmark-btn"
  data-item-id="42"
  aria-pressed="false"
>
  <span class="bookmark-btn__label">Save item</span>
</button>
<p id="bookmark-alert" role="alert" aria-live="assertive"></p>
```

```css
.bookmark-btn {
  display: inline-flex;
  align-items: center;
  gap: 0.5rem;
  padding: 0.5rem 0.9rem;
  border: 2px solid #475569;
  border-radius: 8px;
  background: #ffffff;
  color: #0f172a;
  font-weight: 600;
  cursor: pointer;
}

/* Single source of truth: visual state directly reflects aria-pressed */
.bookmark-btn[aria-pressed="true"] {
  background: #1d4ed8;
  border-color: #1d4ed8;
  color: #ffffff;
}

.bookmark-btn:focus-visible {
  outline: 3px solid #2563eb;
  outline-offset: 2px;
}

@media (forced-colors: active) {
  .bookmark-btn[aria-pressed="true"] {
    background-color: Highlight;
    border-color: Highlight;
    color: HighlightText;
  }
}
```

### 4. Race-Free Optimistic Vanilla JS Controller
```js
export function bindBookmarkButton(button, { csrfToken, alertEl = null }) {
  const itemId = button.dataset.itemId;
  const labelEl = button.querySelector('.bookmark-btn__label');

  let confirmedSaved = button.getAttribute('aria-pressed') === 'true';
  let activeController = null;
  let seq = 0;

  function renderState(isSaved) {
    button.setAttribute('aria-pressed', String(isSaved));
    if (labelEl) {
      labelEl.textContent = isSaved ? 'Saved' : 'Save item';
    }
  }

  async function onClick() {
    const desiredSaved = button.getAttribute('aria-pressed') !== 'true';
    const currentSeq = ++seq;

    // Abort any older in-flight mutation for this item
    activeController?.abort();
    const controller = new AbortController();
    activeController = controller;

    // Optimistic UI update
    renderState(desiredSaved);
    if (alertEl) alertEl.textContent = '';

    try {
      const res = await fetch(`/api/bookmarks/${encodeURIComponent(itemId)}`, {
        method: desiredSaved ? 'PUT' : 'DELETE',
        credentials: 'same-origin',
        headers: {
          'X-CSRF-Token': csrfToken,
          Accept: 'application/json',
        },
        signal: controller.signal,
      });

      if (!res.ok) {
        throw new Error(`HTTP ${res.status}`);
      }

      const payload = await res.json();
      if (currentSeq === seq) {
        confirmedSaved = Boolean(payload.saved);
        renderState(confirmedSaved);
      }
    } catch (err) {
      if (err?.name === 'AbortError') return;
      if (currentSeq === seq) {
        // Roll back cleanly to the last server-confirmed state
        renderState(confirmedSaved);
        if (alertEl) {
          alertEl.textContent = 'Could not update bookmark. Please try again.';
        }
      }
    } finally {
      if (activeController === controller) {
        activeController = null;
      }
    }
  }

  button.addEventListener('click', onClick);
  return () => {
    activeController?.abort();
    button.removeEventListener('click', onClick);
  };
}
```""",
    ),
    CodingExample(
        id="fullstack-002",
        domain="Full-Stack (C++ / C ABI + C# Unity 6 P/Invoke)",
        task_type="architecture",
        difficulty="master",
        subtopics=["C++20", "C-ABI", "extern-C", "P/Invoke", "Unity-6000", "SafeHandle", "FFI"],
        eval_split=True,
        user_prompt=(
            "We have a high-performance C++20 pathfinding/math library that we need to call from "
            "C# in Unity 6000 (native plugin via P/Invoke). Show the exact crash-proof C ABI "
            "boundary in C++20 AND the matching C# P/Invoke wrapper using `SafeHandle`. Guard "
            "against C++ exceptions crossing the FFI boundary, allocator mismatch crashes, struct "
            "padding/bool ABI bugs, and IL2CPP/Unity 6 marshaling pitfalls."
        ),
        thinking=r"""1. Exhaustive Audit of Every Deadly C++ <-> C# / Unity 6 FFI Trap:

- **Fatal Trap 1: C++ Exceptions Crossing `extern "C"` Into C# / CLR / IL2CPP!**
  Throwing a C++ exception (`std::bad_alloc`, `std::runtime_error`) across a `DllImport` boundary is **instant Undefined Behavior / hard process abort**!
  Fix: Wrap EVERY exported `extern "C"` function body in **`try { ... } catch (...) { return ERR_INTERNAL; }`** (returning explicit `int32_t` error codes, NEVER letting an exception escape!).

- **Fatal Trap 2: Allocator Mismatch Across DLL Boundaries!**
  If C++ allocates memory with `new` / `malloc` inside the native DLL, C# MUST NEVER call `Marshal.FreeHGlobal` on it (different CRT heaps on Windows -> instant heap corruption crash!).
  Fix: Export an opaque handle (`typedef struct PathEngine PathEngine;`) with paired **`pe_create(...)`** and **`pe_destroy(PathEngine*)`** functions so the EXACT same C++ library allocates AND frees its own memory!

- **Fatal Trap 3: Non-Portable Types (`long`, `size_t`, `bool`, `std::string`, `std::vector`) in the ABI!**
  - `long` is 32-bit on Windows x64 (LLP64) and 64-bit on Linux/macOS x64 (LP64)!
  - C# `bool` defaults to **4-byte Win32 `BOOL`** in P/Invoke, whereas C/C++ `bool` is **1 byte**!! Putting `bool` in a struct silently misaligns every field after it!
  - Fix: Use **strictly fixed-width `<cstdint>` types** (`int32_t`, `uint32_t`, `float`, `uint8_t` instead of `bool`), explicit `#[StructLayout(LayoutKind.Sequential)]` matching C struct field order and alignment (`static_assert(sizeof(Vec3f) == 12)`!), and caller-provided output buffers (`Vec3f* out_points, int32_t max_points, int32_t* out_count`) so C# can pass pinned/stack/NativeArray buffers with **ZERO native heap allocations per call**!

- **Fatal Trap 4: Calling Convention Mismatch (`__cdecl` vs `__stdcall` on x86) & Symbol Visibility!**
  Export with explicit `PE_API` macro (`__declspec(dllexport)` on Windows, `__attribute__((visibility("default")))` on Linux/macOS/Android/iOS) and `CallingConvention.Cdecl` on `[DllImport]`!
  Also note **Unity 6 iOS/WebGL static linking**: on iOS/WebGL (`UNITY_IOS || UNITY_WEBGL`), `DllImport` MUST use `"__Internal"` instead of `"PathEngine"`!

- **Fatal Trap 5: Raw `IntPtr` Leaks & GC Finalizer Races in C#!**
  If C# holds a raw `IntPtr` without `SafeHandle`, an unhandled exception or forgotten `Dispose()` leaks native C++ objects forever (or GC collects the managed wrapper while a P/Invoke call is still mid-execution, freeing the C++ object underneath it!!).
  Fix: Subclass **`SafeHandleZeroOrMinusOneIsInvalid`** (`PathEngineHandle`)! `SafeHandle` guarantees:
  1. Automatic reference counting during every P/Invoke call (GC CANNOT finalize/destroy the native handle while a native call is in flight!).
  2. Deterministic `Dispose()` + finalizer fallback calling `pe_destroy(handle)` cleanly ONCE!

2. Verify Both C++20 (`g++ -std=c++20 -Wall -Wextra -Wpedantic`) AND Unity 6 C# Code:
- C++20: Clean header/implementation with `extern "C"`, `noexcept`, `try/catch(...)`, `static_assert(sizeof(PeVec3) == 12)`, null-pointer & negative-capacity checks!
- C# Unity 6: `SafeHandleZeroOrMinusOneIsInvalid`, `UNITY_IOS && !UNITY_EDITOR` `"__Internal"` constant, `CallingConvention.Cdecl`, `[StructLayout(LayoutKind.Sequential)]`, `ObjectDisposedException` safety, zero per-call marshaling GC using `fixed` pointer or `PeVec3[]` blittable array!""",
        answer=r"""Crossing the C++20 ↔ C# (Unity 6) FFI boundary safely requires **five ironclad rules**:
1. **Never let C++ exceptions cross `extern "C"`** (wrap every entry point in `try { ... } catch (...)` returning explicit `int32_t` status codes).
2. **Use fixed-width blittable types only** (`int32_t`, `float`, `uint8_t`—never `long` or `bool`, since C# marshals `bool` as 4 bytes by default while C++ `bool` is 1 byte).
3. **Opaque handles + paired create/destroy** so the native DLL frees its own memory (preventing cross-CRT heap corruption).
4. **Caller-allocated output buffers** for zero-allocation hot-path calls.
5. **Wrap native pointers in `SafeHandle`** so the GC cannot finalize a handle while a P/Invoke call is still executing.

---

### 1. C++20 Native Plugin Boundary (`path_engine_abi.cpp`)
```cpp
#include <algorithm>
#include <cstdint>
#include <memory>
#include <new>
#include <vector>

#if defined(_WIN32)
  #define PE_API __declspec(dllexport)
#else
  #define PE_API __attribute__((visibility("default")))
#endif

extern "C" {

enum PeStatus : int32_t {
    PE_OK = 0,
    PE_ERR_NULL_ARG = -1,
    PE_ERR_INVALID_ARG = -2,
    PE_ERR_OUT_OF_MEMORY = -3,
    PE_ERR_BUFFER_TOO_SMALL = -4,
    PE_ERR_INTERNAL = -99
};

struct PeVec3 {
    float x;
    float y;
    float z;
};
static_assert(sizeof(PeVec3) == 12, "PeVec3 must be 12 tightly packed bytes");

struct PeEngineHandle;

} // extern "C"

// Internal C++ implementation hidden behind the opaque handle
struct PeEngineImpl {
    int32_t grid_width = 0;
    int32_t grid_height = 0;
    std::vector<uint8_t> walkability;

    PeEngineImpl(int32_t w, int32_t h)
        : grid_width(w), grid_height(h), walkability(static_cast<std::size_t>(w) * static_cast<std::size_t>(h), 1) {}
};

extern "C" {

PE_API int32_t pe_create(int32_t width, int32_t height, PeEngineHandle** out_handle) noexcept {
    if (out_handle == nullptr) {
        return PE_ERR_NULL_ARG;
    }
    *out_handle = nullptr;

    if (width <= 0 || height <= 0 || width > 4096 || height > 4096) {
        return PE_ERR_INVALID_ARG;
    }

    try {
        auto impl = std::make_unique<PeEngineImpl>(width, height);
        *out_handle = reinterpret_cast<PeEngineHandle*>(impl.release());
        return PE_OK;
    } catch (const std::bad_alloc&) {
        return PE_ERR_OUT_OF_MEMORY;
    } catch (...) {
        return PE_ERR_INTERNAL;
    }
}

PE_API void pe_destroy(PeEngineHandle* handle) noexcept {
    if (handle == nullptr) {
        return;
    }
    try {
        delete reinterpret_cast<PeEngineImpl*>(handle);
    } catch (...) {
        // Never allow exceptions to escape across FFI boundary
    }
}

// Writes waypoints into caller-owned buffer (zero native heap allocation per call)
PE_API int32_t pe_find_path(
    const PeEngineHandle* handle,
    PeVec3 start,
    PeVec3 goal,
    PeVec3* out_points,
    int32_t max_points,
    int32_t* out_count
) noexcept {
    if (handle == nullptr || out_points == nullptr || out_count == nullptr) {
        return PE_ERR_NULL_ARG;
    }
    *out_count = 0;

    if (max_points < 2) {
        return PE_ERR_BUFFER_TOO_SMALL;
    }

    try {
        const auto* impl = reinterpret_cast<const PeEngineImpl*>(handle);
        (void)impl; // Run A* / navmesh search on impl->walkability here

        out_points[0] = start;
        out_points[1] = goal;
        *out_count = 2;
        return PE_OK;
    } catch (const std::bad_alloc&) {
        return PE_ERR_OUT_OF_MEMORY;
    } catch (...) {
        return PE_ERR_INTERNAL;
    }
}

} // extern "C"
```

---

### 2. Matching Unity 6000 C# P/Invoke Wrapper (`NativePathEngine.cs`)
```csharp
using System;
using System.Runtime.InteropServices;
using Microsoft.Win32.SafeHandles;
using UnityEngine;

[StructLayout(LayoutKind.Sequential)]
public struct PeVec3
{
    public float X;
    public float Y;
    public float Z;

    public static implicit operator Vector3(PeVec3 v) => new Vector3(v.X, v.Y, v.Z);
    public static implicit operator PeVec3(Vector3 v) => new PeVec3 { X = v.x, Y = v.y, Z = v.z };
}

internal static class PathEngineNative
{
    // Unity iOS/WebGL link static plugins into "__Internal"; desktop/Android load the shared library
#if (UNITY_IOS || UNITY_WEBGL) && !UNITY_EDITOR
    private const string LibName = "__Internal";
#else
    private const string LibName = "PathEngine";
#endif

    [DllImport(LibName, CallingConvention = CallingConvention.Cdecl, ExactSpelling = true)]
    internal static extern int pe_create(int width, int height, out IntPtr outHandle);

    [DllImport(LibName, CallingConvention = CallingConvention.Cdecl, ExactSpelling = true)]
    internal static extern void pe_destroy(IntPtr handle);

    // SafeHandle parameter automatically AddRefs/Releases across the call so GC cannot finalize mid-call
    [DllImport(LibName, CallingConvention = CallingConvention.Cdecl, ExactSpelling = true)]
    internal static extern int pe_find_path(
        PathEngineSafeHandle handle,
        PeVec3 start,
        PeVec3 goal,
        [Out] PeVec3[] outPoints,
        int maxPoints,
        out int outCount);
}

internal sealed class PathEngineSafeHandle : SafeHandleZeroOrMinusOneIsInvalid
{
    private PathEngineSafeHandle() : base(ownsHandle: true) { }

    internal PathEngineSafeHandle(IntPtr existingHandle) : base(ownsHandle: true)
    {
        SetHandle(existingHandle);
    }

    protected override bool ReleaseHandle()
    {
        PathEngineNative.pe_destroy(handle);
        return true;
    }
}

public sealed class NativePathEngine : IDisposable
{
    private readonly PathEngineSafeHandle _handle;
    private bool _disposed;

    public NativePathEngine(int width, int height)
    {
        int rc = PathEngineNative.pe_create(width, height, out IntPtr raw);
        if (rc != 0 || raw == IntPtr.Zero)
        {
            throw new InvalidOperationException($"pe_create failed with native status {rc}");
        }
        _handle = new PathEngineSafeHandle(raw);
    }

    /// <summary>
    /// Fills a caller-provided reusable PeVec3[] buffer with zero per-call GC allocations.
    /// </summary>
    public int FindPath(Vector3 start, Vector3 goal, PeVec3[] reusableBuffer)
    {
        ObjectDisposedException.ThrowIf(_disposed, this);
        if (reusableBuffer == null || reusableBuffer.Length == 0)
        {
            throw new ArgumentException("Buffer must be non-empty.", nameof(reusableBuffer));
        }

        int rc = PathEngineNative.pe_find_path(
            _handle,
            start,
            goal,
            reusableBuffer,
            reusableBuffer.Length,
            out int count);

        if (rc != 0)
        {
            throw new InvalidOperationException($"pe_find_path failed with native status {rc}");
        }
        return count;
    }

    public void Dispose()
    {
        if (_disposed) return;
        _disposed = true;
        _handle.Dispose();
    }
}
```""",
    ),
]
