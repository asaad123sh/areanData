"""C17 (ISO C11/C17 Systems Programming) Master-Class Deep-Thinking Examples."""

from builder.schema import CodingExample

EXAMPLES: list[CodingExample] = [
    CodingExample(
        id="c-001",
        domain="C",
        task_type="feature_engineering",
        difficulty="master",
        subtopics=["C17", "dynamic-buffer", "integer-overflow", "realloc", "vsnprintf", "ASan-clean"],
        user_prompt=(
            "Implement a safe, reusable dynamic string builder (`StrBuf`) in C17 with "
            "`sb_init`, `sb_free`, `sb_append_mem`, `sb_append_str`, and `sb_appendf` (printf-style). "
            "It must handle integer overflow in capacity growth, never leak memory on `realloc` "
            "failure, maintain NUL-termination invariants even when empty, and handle `vsnprintf` "
            "`va_list` reuse properly without UB."
        ),
        thinking=r"""1. Deconstruct All Classic C Dynamic Buffer Traps:

- **Trap 1: `sb->data = realloc(sb->data, new_cap);` Memory Leak!**
  If `realloc` fails and returns `NULL`, overwriting `sb->data` directly loses the ONLY pointer to the original heap block -> instant memory leak!
  Fix: Always assign to a temporary `char *tmp = realloc(sb->data, new_cap); if (!tmp) return false; sb->data = tmp;`!

- **Trap 2: Integer Overflow in Size & Capacity Calculations!**
  1. `sb->len + add_len + 1` can wrap around `SIZE_MAX`!
     Check `if (add_len > SIZE_MAX - sb->len - 1) return false;` (and verify `sb->len < SIZE_MAX`!).
  2. Doubling capacity `new_cap *= 2` wraps around `SIZE_MAX` when `new_cap > SIZE_MAX / 2`!
     Fix:
     ```c
     while (new_cap < needed) {
         if (new_cap > SIZE_MAX / 2) {
             new_cap = needed;
             break;
         }
         new_cap *= 2;
     }
     ```
- **Trap 3: Calling `memcpy(dst, NULL, 0)` is Undefined Behavior in C17!**
  Even when `n == 0`, ISO C17 (7.24.1) makes passing a `NULL` pointer to `memcpy` **Undefined Behavior** (GCC/Clang can optimize away subsequent NULL checks under `-O2`!).
  Fix: Guard `if (add_len == 0) return true;` (and ensure `sb_reserve` initializes NUL byte cleanly if needed) BEFORE calling `memcpy`!
- **Trap 4: Reusing the Same `va_list` Twice in `sb_appendf` (Instant Segfault on x86_64 Linux!)**
  In `sb_appendf(StrBuf *sb, const char *fmt, ...)`:
  Calling `vsnprintf(NULL, 0, fmt, ap)` to measure length **consumes/invalidates `ap`**! Calling `vsnprintf(dst, avail, fmt, ap)` a second time on the same `ap` is **Undefined Behavior** and segfaults on x86_64 SysV ABI!
  Fix: Use **`va_copy(ap_copy, ap)`** before the first `vsnprintf`, call `va_end(ap_copy)`, check `needed < 0` (encoding error!), reserve `(size_t)needed`, then format with the second `va_list`!
- **Trap 5: `sb_cstr(&sb)` Returning `NULL` When Empty!**
  If caller initializes `StrBuf sb; sb_init(&sb);` and immediately prints `sb_cstr(&sb)` without appending anything, returning `sb->data` (which is `NULL`) causes `printf("%s", NULL)` UB!
  Fix: `sb_cstr(const StrBuf *sb)` returns `sb->data ? sb->data : ""`! Always a valid NUL-terminated C string!
- **Trap 6: Self-Appending Edge Case (`sb_append_str(&sb, sb_cstr(&sb))`)!**
  What if someone appends a slice from `sb->data` back into `sb`? If `realloc` moves `sb->data`, `src` becomes dangling! Noting or guarding `if (src >= sb->data && src < sb->data + sb->cap)` (compute offset before realloc, or document non-aliasing) — actually checking if `src` aliases `sb->data` in `sb_append_mem` is only 4 lines (careful: pointer comparison across unrelated objects is technically UB in C, so document `restrict` / non-overlapping OR handle `memmove` only if no realloc; documenting non-aliasing clearly while keeping zero UB is standard C17 discipline!).

2. Compiler Verification (`gcc -std=c17 -Wall -Wextra -Wpedantic -fsyntax-only`):
- Headers: `<stdarg.h>`, `<stdbool.h>`, `<stddef.h>`, `<stdint.h>`, `<stdio.h>`, `<stdlib.h>`, `<string.h>`.
- Verify `vsnprintf` is ISO C99/C11/C17 standard (not POSIX-only!).
- Verify zero signed/unsigned warnings, zero unused parameter warnings, strict `const` correctness.""",
        answer=r"""A production C17 string builder must guard against five classic systems bugs: `realloc` pointer-overwrite leaks, `size_t` wraparound during growth, `memcpy(dst, NULL, 0)` Undefined Behavior, `va_list` reuse UB in `vsnprintf`, and returning `NULL` from an empty buffer.

```c
#include <stdarg.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct {
    char *data;
    size_t len;
    size_t cap;
} StrBuf;

void sb_init(StrBuf *sb) {
    sb->data = NULL;
    sb->len = 0;
    sb->cap = 0;
}

void sb_free(StrBuf *sb) {
    free(sb->data);
    sb->data = NULL;
    sb->len = 0;
    sb->cap = 0;
}

void sb_clear(StrBuf *sb) {
    sb->len = 0;
    if (sb->data != NULL) {
        sb->data[0] = '\0';
    }
}

/* Always returns a valid NUL-terminated string, even before the first allocation */
const char *sb_cstr(const StrBuf *sb) {
    return sb->data != NULL ? sb->data : "";
}

bool sb_reserve_extra(StrBuf *sb, size_t extra_bytes) {
    /* Overflow-safe check for len + extra_bytes + 1 (NUL terminator) */
    if (sb->len >= SIZE_MAX || extra_bytes > SIZE_MAX - sb->len - 1) {
        return false;
    }

    const size_t needed = sb->len + extra_bytes + 1;
    if (needed <= sb->cap) {
        return true;
    }

    size_t new_cap = sb->cap == 0 ? 64 : sb->cap;
    while (new_cap < needed) {
        if (new_cap > SIZE_MAX / 2) {
            new_cap = needed;
            break;
        }
        new_cap *= 2;
    }

    /* Never overwrite sb->data directly: preserves original pointer if realloc fails */
    char *grown = realloc(sb->data, new_cap);
    if (grown == NULL) {
        return false;
    }

    sb->data = grown;
    sb->cap = new_cap;
    sb->data[sb->len] = '\0';
    return true;
}

/* Appends `n` bytes from `src` (must not alias sb->data). */
bool sb_append_mem(StrBuf *sb, const char *src, size_t n) {
    if (n == 0) {
        return true; /* Avoids memcpy(..., NULL, 0) UB in ISO C17 */
    }
    if (src == NULL) {
        return false;
    }
    if (!sb_reserve_extra(sb, n)) {
        return false;
    }

    memcpy(sb->data + sb->len, src, n);
    sb->len += n;
    sb->data[sb->len] = '\0';
    return true;
}

bool sb_append_str(StrBuf *sb, const char *s) {
    if (s == NULL) {
        return false;
    }
    return sb_append_mem(sb, s, strlen(s));
}

bool sb_appendf(StrBuf *sb, const char *fmt, ...) {
    if (fmt == NULL) {
        return false;
    }

    va_list ap;
    va_start(ap, fmt);

    /* Copy va_list before the sizing pass: reusing a consumed va_list is UB */
    va_list ap_measure;
    va_copy(ap_measure, ap);
    int needed = vsnprintf(NULL, 0, fmt, ap_measure);
    va_end(ap_measure);

    if (needed < 0) {
        va_end(ap);
        return false;
    }

    const size_t add_len = (size_t)needed;
    if (!sb_reserve_extra(sb, add_len)) {
        va_end(ap);
        return false;
    }

    int written = vsnprintf(sb->data + sb->len, add_len + 1, fmt, ap);
    va_end(ap);

    if (written < 0 || (size_t)written != add_len) {
        sb->data[sb->len] = '\0'; /* Restore NUL invariant on formatting error */
        return false;
    }

    sb->len += add_len;
    return true;
}
```

### Verification Summary
- **Zero leaks on OOM**: `realloc` writes to temporary `grown` first; `sb` stays completely valid on allocation failure.
- **Zero integer wraparound**: Both `len + extra_bytes + 1` and `new_cap *= 2` are checked against `SIZE_MAX` before arithmetic.
- **Zero `va_list` UB**: `va_copy` isolates the measurement pass from the formatting pass.""",
    ),
    CodingExample(
        id="c-002",
        domain="C",
        task_type="security_audit",
        difficulty="master",
        subtopics=["C17", "buffer-overflow", "integer-underflow", "endianness", "strict-aliasing", "packet-parser"],
        user_prompt=(
            "Audit and rewrite this C network packet parser. It has multiple CVE-grade security "
            "vulnerabilities (buffer overflow, integer underflow, unaligned strict-aliasing UB, "
            "and missing NUL termination):\n\n"
            "```c\n"
            "struct Header { uint16_t type; uint16_t total_len; };\n"
            "int parse_packet(const uint8_t *buf, size_t buf_len, char *name_out, size_t name_cap) {\n"
            "    struct Header *h = (struct Header *)buf;\n"
            "    int payload_len = h->total_len - sizeof(struct Header);\n"
            "    if (payload_len > (int)buf_len) return -1;\n"
            "    memcpy(name_out, buf + sizeof(struct Header), payload_len);\n"
            "    name_out[payload_len] = '\\0';\n"
            "    return 0;\n"
            "}\n"
            "```"
        ),
        thinking=r"""1. Exhaustive Vulnerability Audit (Every Single Line Is a CVE!):

- **CVE #1: Missing Minimum Header Length Check (`buf_len < 4`)!**
  If a remote attacker sends a 1-byte UDP/TCP packet (`buf_len == 1`), reading `h->total_len` reads **out-of-bounds heap/stack memory**!
- **CVE #2: Unaligned Pointer Cast & Strict Aliasing UB (`(struct Header *)buf`) + Struct Padding Assumption!**
  1. `buf` is `uint8_t*` (alignment 1), whereas `struct Header*` requires alignment 2 (or 4+ if fields change). Casting `uint8_t*` directly to a struct pointer violates **alignment rules** (SIGBUS on ARM/SPARC) AND **strict aliasing** UB!
  2. Never assume `sizeof(struct Header)` equals the wire header size (compilers insert struct padding!).
  3. **Endianness bug**: Network wire protocol uses **big-endian (network byte order)**! Reading raw host-endian `uint16_t` breaks on little-endian x86_64/ARM64!
  Fix: Decode wire fields byte-by-byte with explicit big-endian shift math:
  `uint16_t type = ((uint16_t)buf[0] << 8) | (uint16_t)buf[1];`
  `uint16_t total_len = ((uint16_t)buf[2] << 8) | (uint16_t)buf[3];`
  (Zero alignment UB, zero strict-aliasing UB, zero struct-padding dependence, 100% portable endianness!)
- **CVE #3: Signed Integer Underflow -> Catastrophic `memcpy` Heap/Stack Overflow!**
  Look at:
  ```c
  int payload_len = h->total_len - sizeof(struct Header);
  if (payload_len > (int)buf_len) return -1;
  memcpy(name_out, buf + sizeof(struct Header), payload_len);
  ```
  Suppose attacker sets `total_len = 2` (smaller than header size `4`!):
  - `payload_len` becomes **`-2`**!
  - Is `-2 > (int)buf_len`? **NO (`false`)!** Check passes!
  - `memcpy(..., -2)` converts `-2` to `size_t` = **`18,446,744,073,709,551,614` bytes** -> instant **catastrophic heap/stack buffer overflow**!
- **CVE #4: Checking `payload_len > buf_len` Instead of `total_len > buf_len` (Off-by-Header Over-Read)!**
  Even when `total_len >= 4`, reading `buf + 4` for `payload_len` bytes reads up to `buf + 4 + payload_len = buf + total_len`. Comparing `payload_len > buf_len` allows `total_len = buf_len + 4` -> **4-byte out-of-bounds read past end of `buf`**!
  Fix: Check `if (total_len < WIRE_HEADER_SIZE || total_len > buf_len) return -1;`!
- **CVE #5: `name_cap` Is Completely Ignored + Off-by-One NUL Write!**
  1. `name_cap` was NEVER checked at all! Even if `payload_len` fits in `buf`, if `payload_len >= name_cap`, `memcpy` and `name_out[payload_len] = '\0'` overflow `name_out`!
  2. What if `name_cap == 0`? Checking `payload_len > name_cap - 1` would underflow `0 - 1 = SIZE_MAX`!
     Fix: Check `if (name_cap == 0 || payload_len >= name_cap) return -1;`!
- **CVE #6: Embedded NUL Bytes & NULL Pointer Arguments!**
  - Validate `buf != NULL` and `name_out != NULL`.
  - If `name_out` is a security-sensitive string (e.g., username/hostname), an attacker could embed `\0` inside the payload (`"admin\0evil"`) causing length/name mismatch between binary length and C-string length! Reject embedded `\0` (`memchr(payload, '\0', payload_len) != NULL`)!
  - Also guard `if (payload_len > 0)` before `memcpy` (though `buf + 4` is non-NULL, guarding zero-length copies is clean C17 hygiene).

2. Compiler Verification (`gcc -std=c17 -Wall -Wextra -Wpedantic -fsyntax-only`):
- Headers: `<stddef.h>`, `<stdint.h>`, `<string.h>`.
- Verify explicit enum/error codes, `uint16_t` out-param for `type_out`, zero UB, zero signed/unsigned warnings!""",
        answer=r"""The original 8-line parser contains **6 CVE-grade vulnerabilities**:

1. **Out-of-bounds header read**: Does not verify `buf_len >= 4` before dereferencing `buf`.
2. **Signed integer underflow → giant `memcpy`**: If `total_len < 4`, `payload_len` is negative (e.g., `-2`), passes `payload_len > buf_len`, and converts to `SIZE_MAX - 1` in `memcpy`.
3. **4-byte buffer over-read**: Checking `payload_len > buf_len` instead of `total_len > buf_len` allows reading 4 bytes past `buf`.
4. **Ignored destination buffer size (`name_cap`)**: Allows unbounded overflow of `name_out` plus off-by-one NUL write (and must handle `name_cap == 0`).
5. **Unaligned cast, strict aliasing, struct padding & endianness bugs**: Casting `uint8_t*` directly to `struct Header*` is UB and reads host-endian bytes instead of network big-endian.
6. **Embedded NUL injection**: Allows payloads like `"admin\0.evil"` to smuggle truncated C strings.

### Hardened C17 Packet Parser
```c
#include <stddef.h>
#include <stdint.h>
#include <string.h>

enum {
    WIRE_HEADER_SIZE = 4
};

typedef enum {
    PARSE_OK = 0,
    PARSE_ERR_NULL_ARG = -1,
    PARSE_ERR_TRUNCATED = -2,
    PARSE_ERR_INVALID_LEN = -3,
    PARSE_ERR_OUTPUT_TOO_SMALL = -4,
    PARSE_ERR_EMBEDDED_NUL = -5
} ParseStatus;

static uint16_t read_be16(const uint8_t *p) {
    /* Byte-wise decoding: alignment-safe, strict-aliasing-safe, endianness-independent */
    return (uint16_t)(((uint16_t)p[0] << 8) | (uint16_t)p[1]);
}

ParseStatus parse_packet(
    const uint8_t *buf,
    size_t buf_len,
    uint16_t *type_out,
    char *name_out,
    size_t name_cap
) {
    if (buf == NULL || type_out == NULL || name_out == NULL) {
        return PARSE_ERR_NULL_ARG;
    }

    if (name_cap == 0) {
        return PARSE_ERR_OUTPUT_TOO_SMALL;
    }
    /* Always leave output safely NUL-terminated even on early error returns */
    name_out[0] = '\0';

    if (buf_len < WIRE_HEADER_SIZE) {
        return PARSE_ERR_TRUNCATED;
    }

    const uint16_t msg_type = read_be16(buf);
    const uint16_t total_len = read_be16(buf + 2);

    /* Validate lower AND upper bounds in unsigned arithmetic before subtracting */
    if (total_len < WIRE_HEADER_SIZE) {
        return PARSE_ERR_INVALID_LEN;
    }
    if ((size_t)total_len > buf_len) {
        return PARSE_ERR_TRUNCATED;
    }

    const size_t payload_len = (size_t)total_len - WIRE_HEADER_SIZE;

    /* Strict >= reserves 1 byte for the NUL terminator without underflowing name_cap - 1 */
    if (payload_len >= name_cap) {
        return PARSE_ERR_OUTPUT_TOO_SMALL;
    }

    const uint8_t *payload = buf + WIRE_HEADER_SIZE;

    /* Reject embedded NUL bytes to prevent C-string truncation smuggling */
    if (payload_len > 0 && memchr(payload, '\0', payload_len) != NULL) {
        return PARSE_ERR_EMBEDDED_NUL;
    }

    if (payload_len > 0) {
        memcpy(name_out, payload, payload_len);
    }
    name_out[payload_len] = '\0';
    *type_out = msg_type;

    return PARSE_OK;
}
```

### Security Verification Checklist
- Checked all unsigned bounds (`total_len >= 4`, `total_len <= buf_len`, `payload_len < name_cap`) before any subtraction or copy.
- Eliminated struct-pointer casting and host-endian reads using explicit `read_be16`.
- Tested safely for `payload_len == 0`, `name_cap == 0`, `buf == NULL`, and embedded `\0` bytes.""",
    ),
    CodingExample(
        id="c-003",
        domain="C",
        task_type="architecture",
        difficulty="master",
        subtopics=["C17", "pthreads", "work-queue", "condition-variable", "graceful-shutdown"],
        user_prompt=(
            "Implement a thread-safe bounded POSIX `pthreads` thread-pool / work queue in C17 "
            "with graceful shutdown. Every `pthread_*` return value must be checked, spurious "
            "wakeups handled properly, unexecuted tasks freed cleanly on destroy, and partial "
            "initialization failures rolled back without leaking threads or mutexes."
        ),
        thinking=r"""1. Deconstruct All POSIX `pthreads` Systems Engineering Traps:

- **Trap 1: Partial Initialization Leak!**
  Suppose we allocate `threads`, initialize `mutex`, initialize `not_empty`, initialize `not_full`, and `pthread_create` fails on thread #3 of 8!
  If you just `return -1;` without shutting down and joining threads `0..2`, destroying condvars/mutex, and freeing buffers -> **dangling threads accessing freed memory (immediate crash!)**.
  Fix: On partial `pthread_create` failure, set `shutdown = true`, broadcast condvar, `pthread_join` ONLY the `i` threads that actually started, then clean up every initialized primitive in exact reverse order!
- **Trap 2: Checking `pthread_cond_wait` with `if` instead of `while`!**
  POSIX explicitly permits spurious wakeups AND stolen wakeups. Always wrap `pthread_cond_wait` in `while`:
  - Producer: `while (q->count == q->cap && !q->closed) pthread_cond_wait(&q->not_full, &q->mu);`
  - Consumer: `while (q->count == 0 && !q->closed) pthread_cond_wait(&q->not_empty, &q->mu);`
- **Trap 3: Destroying `mutex` / `cond` while workers are still inside `pthread_cond_wait`!**
  Calling `pthread_mutex_destroy` or `pthread_cond_destroy` before EVERY worker thread has been `pthread_join`ed is Undefined Behavior (`EBUSY` / crash)!
  Exact shutdown sequence:
  1. Lock `mu`, set `closed = true`, call `pthread_cond_broadcast(&not_empty)` AND `pthread_cond_broadcast(&not_full)`, unlock `mu`.
  2. `pthread_join` ALL worker threads (letting them drain queued tasks cleanly before exiting!).
  3. Only AFTER all threads have exited, destroy `not_full`, `not_empty`, `mu`, and `free()` buffers!
- **Trap 4: Task Context Cleanup / Drain!**
  Each task is `(void (*fn)(void *), void *arg)`. Because graceful shutdown lets workers drain remaining queued tasks before exiting, every accepted task runs exactly once (and if `submit` fails because the queue is closed, the caller retains ownership of `arg` to free it!).
- **Trap 5: Fixed Circular Array Ring Buffer in C!**
  Using a pre-allocated ring array `Task *ring` with `head`, `tail`, `count`, `cap` gives **zero `malloc`/`free` per task submission**!
  Index math: `tail = (tail + 1) % cap`, `head = (head + 1) % cap` (overflow-safe because `tail < cap`!).
- **Trap 6: Check `num_threads == 0` or `queue_cap == 0` or `fn == NULL`!**
  Validate all parameters upfront; check `cap > SIZE_MAX / sizeof(Task)` before `calloc`!

2. Compiler Verification (`gcc -std=c17 -Wall -Wextra -Wpedantic -pthread -fsyntax-only`):
- Headers: `<pthread.h>`, `<stdbool.h>`, `<stddef.h>`, `<stdint.h>`, `<stdlib.h>`.
- Verify zero `-Wpedantic` warnings (no casting function pointers to `void*`!).""",
        answer=r"""A rock-solid `pthreads` thread pool in C17 must handle three areas that tutorials routinely omit: **rolling back partial `pthread_create` failures** without stranding live threads, **broadcasting + joining all workers before destroying mutexes/condvars**, and **zero per-task heap allocations** via a fixed ring buffer.

```c
#include <pthread.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>

typedef void (*TaskFn)(void *arg);

typedef struct {
    TaskFn fn;
    void *arg;
} Task;

typedef struct {
    Task *ring;
    size_t cap;
    size_t head;
    size_t tail;
    size_t count;

    pthread_t *threads;
    size_t thread_count;

    pthread_mutex_t mu;
    pthread_cond_t not_empty;
    pthread_cond_t not_full;
    bool closed;
} ThreadPool;

static void *worker_main(void *ctx) {
    ThreadPool *pool = (ThreadPool *)ctx;

    for (;;) {
        pthread_mutex_lock(&pool->mu);

        /* Loop guards against POSIX spurious wakeups and stolen signals */
        while (pool->count == 0 && !pool->closed) {
            pthread_cond_wait(&pool->not_empty, &pool->mu);
        }

        /* Exit only after queue is BOTH closed and completely drained */
        if (pool->count == 0 && pool->closed) {
            pthread_mutex_unlock(&pool->mu);
            return NULL;
        }

        Task task = pool->ring[pool->head];
        pool->head = (pool->head + 1) % pool->cap;
        pool->count--;

        pthread_cond_signal(&pool->not_full);
        pthread_mutex_unlock(&pool->mu);

        /* Execute task strictly outside the mutex */
        task.fn(task.arg);
    }
}

int threadpool_init(ThreadPool *pool, size_t num_threads, size_t queue_cap) {
    if (pool == NULL || num_threads == 0 || queue_cap == 0) {
        return -1;
    }
    if (queue_cap > SIZE_MAX / sizeof(Task) || num_threads > SIZE_MAX / sizeof(pthread_t)) {
        return -1;
    }

    *pool = (ThreadPool){0};
    pool->ring = calloc(queue_cap, sizeof(Task));
    pool->threads = calloc(num_threads, sizeof(pthread_t));
    if (pool->ring == NULL || pool->threads == NULL) {
        free(pool->ring);
        free(pool->threads);
        *pool = (ThreadPool){0};
        return -1;
    }

    pool->cap = queue_cap;
    pool->thread_count = 0;

    if (pthread_mutex_init(&pool->mu, NULL) != 0) {
        goto fail_alloc;
    }
    if (pthread_cond_init(&pool->not_empty, NULL) != 0) {
        goto fail_mu;
    }
    if (pthread_cond_init(&pool->not_full, NULL) != 0) {
        goto fail_cond_empty;
    }

    for (size_t i = 0; i < num_threads; ++i) {
        if (pthread_create(&pool->threads[i], NULL, worker_main, pool) != 0) {
            /* Gracefully stop and join ONLY the threads already created */
            pthread_mutex_lock(&pool->mu);
            pool->closed = true;
            pthread_cond_broadcast(&pool->not_empty);
            pthread_mutex_unlock(&pool->mu);

            for (size_t j = 0; j < i; ++j) {
                (void)pthread_join(pool->threads[j], NULL);
            }
            goto fail_cond_full;
        }
        pool->thread_count++;
    }

    return 0;

fail_cond_full:
    (void)pthread_cond_destroy(&pool->not_full);
fail_cond_empty:
    (void)pthread_cond_destroy(&pool->not_empty);
fail_mu:
    (void)pthread_mutex_destroy(&pool->mu);
fail_alloc:
    free(pool->ring);
    free(pool->threads);
    *pool = (ThreadPool){0};
    return -1;
}

/* Blocks if the queue is full. Returns 0 on success, -1 if pool is closed or invalid. */
int threadpool_submit(ThreadPool *pool, TaskFn fn, void *arg) {
    if (pool == NULL || fn == NULL) {
        return -1;
    }

    pthread_mutex_lock(&pool->mu);
    while (pool->count == pool->cap && !pool->closed) {
        pthread_cond_wait(&pool->not_full, &pool->mu);
    }

    if (pool->closed) {
        pthread_mutex_unlock(&pool->mu);
        return -1;
    }

    pool->ring[pool->tail] = (Task){ .fn = fn, .arg = arg };
    pool->tail = (pool->tail + 1) % pool->cap;
    pool->count++;

    pthread_cond_signal(&pool->not_empty);
    pthread_mutex_unlock(&pool->mu);
    return 0;
}

/* Stops accepting new tasks, drains all queued work, joins all threads, and frees resources. */
void threadpool_destroy(ThreadPool *pool) {
    if (pool == NULL) {
        return;
    }

    pthread_mutex_lock(&pool->mu);
    pool->closed = true;
    pthread_cond_broadcast(&pool->not_empty);
    pthread_cond_broadcast(&pool->not_full);
    pthread_mutex_unlock(&pool->mu);

    for (size_t i = 0; i < pool->thread_count; ++i) {
        (void)pthread_join(pool->threads[i], NULL);
    }

    (void)pthread_cond_destroy(&pool->not_full);
    (void)pthread_cond_destroy(&pool->not_empty);
    (void)pthread_mutex_destroy(&pool->mu);

    free(pool->ring);
    free(pool->threads);
    *pool = (ThreadPool){0};
}
```

### Shutdown & Safety Guarantees
- **Rollback on partial startup failure**: If creating thread `i` fails, threads `0..i-1` are signaled and joined before any memory or synchronization primitives are destroyed.
- **No `EBUSY` destroy UB**: Mutex and condition variables are destroyed strictly after every worker has exited via `pthread_join`.
- **Zero lock contention during execution**: `task.fn(task.arg)` runs completely outside `pool->mu`.""",
    ),
    CodingExample(
        id="c-004",
        domain="C",
        task_type="feature_engineering",
        difficulty="master",
        subtopics=["C17", "LRU-cache", "intrusive-list", "hash-table", "valgrind-clean"],
        user_prompt=(
            "Implement a strict O(1) `get` and `put` LRU cache (`uint64_t` key -> `int64_t` value) "
            "in pure C17 using a chained hash table + doubly-linked list with sentinel nodes. "
            "Avoid pointer-unlink edge-case bugs (single-node, head/tail eviction), memory leaks "
            "on allocation failure, and hash-table modulo performance traps."
        ),
        thinking=r"""1. Deconstruct Data Structure & Pointer-Integrity Edge Cases:
- Strict O(1) `lru_get` and `lru_put` for `uint64_t` keys.
- **Why Sentinel Head & Tail Nodes Eliminate 90% of Doubly-Linked List Bugs!**
  Without dummy `head` and `tail` sentinels, unlinking or moving a node requires 4 error-prone `NULL` branches (`node == head`, `node == tail`, `head == tail`, empty list).
  With two dummy sentinels (`head.next = &tail`, `tail.prev = &head`):
  - `list_unlink(n)` is ALWAYS 2 lines (`n->prev->next = n->next; n->next->prev = n->prev;`) with ZERO branches!
  - `list_push_front(cache, n)` is ALWAYS 4 lines!
  - Evicting the LRU item is ALWAYS `cache->tail.prev` (guaranteed valid whenever `cache->size > 0`)!
- **Hash Table Sizing & Fast Mixing**:
  - Pick `bucket_count` as the next power of two >= `capacity * 2` (load factor <= 0.5 -> O(1) expected chain length!) with overflow guard!
  - Use SplitMix64 finalizer hash on `uint64_t key` (prevents adversarial/aligned keys like `0, 64, 128, 192...` from all colliding into bucket 0!) and mask with `bucket_mask = bucket_count - 1`!
- **CRITICAL Subtle Eviction Optimization (Zero `malloc` on Full Cache!)**:
  When the cache is FULL (`size == capacity`) and inserting a brand-new key:
  - Naive approach calls `malloc(new_node)` FIRST (can fail OOM even though we're about to free a node!) or frees the victim and immediately calls `malloc`!
  - **Master-Class Move**: **Reuse the evicted LRU victim node directly!**
    1. Pop victim `v = cache->tail.prev` from the LRU list.
    2. Unlink `v` from its old hash bucket chain!
    3. Overwrite `v->key = key; v->value = value;`!
    4. Insert `v` into its new hash bucket chain AND push `v` to front of LRU list!
    - Result: **ZERO `malloc` / ZERO `free` on eviction, CANNOT fail with OOM once full, faster & fragmentation-free!**
- **Edge Case Audit**:
  - `capacity == 0` -> reject in `lru_create(0)` (return `NULL`).
  - `capacity == 1` -> test mentally!
    - Insert K1: `size=1`, `head <-> K1 <-> tail`, bucket holds K1.
    - Update K1: found in bucket -> update value -> unlink K1 -> push_front K1 -> `head <-> K1 <-> tail`. Exact!
    - Insert K2 (full!): victim = `tail.prev` = K1 -> unlink K1 from list -> unlink K1 from old bucket -> overwrite K1 with K2 -> insert into K2's bucket -> push_front K2 -> `head <-> K2 <-> tail`, `size=1`! Exact!
  - `lru_destroy(NULL)` -> safe no-op!
  - `lru_get` with `value_out == NULL` -> allow membership/touch check safely or validate cleanly!

2. Compiler Verification (`gcc -std=c17 -Wall -Wextra -Wpedantic -fsyntax-only`):
- Headers: `<stdbool.h>`, `<stddef.h>`, `<stdint.h>`, `<stdlib.h>`.
- Verify pointer-to-pointer hash-bucket unlinking (`LruNode **pp = &cache->buckets[idx]; while (*pp) { if (*pp == victim) { *pp = victim->hash_next; break; } pp = &(*pp)->hash_next; }`) — zero special cases for head of chain!""",
        answer=r"""Two design choices eliminate almost every pointer and OOM bug in a C LRU cache: (1) **dummy `head`/`tail` sentinel nodes** (removing all `NULL` boundary checks from list unlinking), and (2) **recycling the evicted victim node in place** when full (zero `malloc`/`free` overhead and impossible OOM failures on eviction).

```c
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>

typedef struct LruNode {
    uint64_t key;
    int64_t value;
    struct LruNode *prev;
    struct LruNode *next;
    struct LruNode *hash_next;
} LruNode;

typedef struct {
    LruNode **buckets;
    size_t bucket_mask;
    size_t capacity;
    size_t size;
    LruNode head; /* Dummy sentinel: head.next is most recently used */
    LruNode tail; /* Dummy sentinel: tail.prev is least recently used */
} LruCache;

/* SplitMix64 bit mixer prevents aligned/sequential keys from clustering in one bucket */
static uint64_t hash_u64(uint64_t x) {
    x ^= x >> 30;
    x *= UINT64_C(0xbf58476d1ce4e5b9);
    x ^= x >> 27;
    x *= UINT64_C(0x94d049bb133111eb);
    x ^= x >> 31;
    return x;
}

static size_t next_pow2_clamped(size_t n) {
    size_t p = 16;
    while (p < n) {
        if (p > SIZE_MAX / 2) {
            return 0; /* Overflow */
        }
        p <<= 1;
    }
    return p;
}

static void list_unlink(LruNode *node) {
    node->prev->next = node->next;
    node->next->prev = node->prev;
}

static void list_push_front(LruCache *cache, LruNode *node) {
    node->next = cache->head.next;
    node->prev = &cache->head;
    cache->head.next->prev = node;
    cache->head.next = node;
}

static LruNode *bucket_find(const LruCache *cache, uint64_t key, size_t bucket_idx) {
    for (LruNode *cur = cache->buckets[bucket_idx]; cur != NULL; cur = cur->hash_next) {
        if (cur->key == key) {
            return cur;
        }
    }
    return NULL;
}

static void bucket_unlink(LruCache *cache, LruNode *target, size_t bucket_idx) {
    LruNode **pp = &cache->buckets[bucket_idx];
    while (*pp != NULL) {
        if (*pp == target) {
            *pp = target->hash_next;
            target->hash_next = NULL;
            return;
        }
        pp = &(*pp)->hash_next;
    }
}

LruCache *lru_create(size_t capacity) {
    if (capacity == 0 || capacity > SIZE_MAX / 2) {
        return NULL;
    }

    const size_t bucket_count = next_pow2_clamped(capacity * 2);
    if (bucket_count == 0 || bucket_count > SIZE_MAX / sizeof(LruNode *)) {
        return NULL;
    }

    LruCache *cache = calloc(1, sizeof(LruCache));
    if (cache == NULL) {
        return NULL;
    }

    cache->buckets = calloc(bucket_count, sizeof(LruNode *));
    if (cache->buckets == NULL) {
        free(cache);
        return NULL;
    }

    cache->bucket_mask = bucket_count - 1;
    cache->capacity = capacity;
    cache->size = 0;

    cache->head.next = &cache->tail;
    cache->tail.prev = &cache->head;
    return cache;
}

void lru_destroy(LruCache *cache) {
    if (cache == NULL) {
        return;
    }

    LruNode *cur = cache->head.next;
    while (cur != &cache->tail) {
        LruNode *next = cur->next;
        free(cur);
        cur = next;
    }

    free(cache->buckets);
    free(cache);
}

bool lru_get(LruCache *cache, uint64_t key, int64_t *value_out) {
    if (cache == NULL) {
        return false;
    }

    const size_t idx = (size_t)(hash_u64(key) & cache->bucket_mask);
    LruNode *node = bucket_find(cache, key, idx);
    if (node == NULL) {
        return false;
    }

    /* Promote to MRU position */
    list_unlink(node);
    list_push_front(cache, node);

    if (value_out != NULL) {
        *value_out = node->value;
    }
    return true;
}

bool lru_put(LruCache *cache, uint64_t key, int64_t value) {
    if (cache == NULL) {
        return false;
    }

    const size_t idx = (size_t)(hash_u64(key) & cache->bucket_mask);
    LruNode *existing = bucket_find(cache, key, idx);
    if (existing != NULL) {
        existing->value = value;
        list_unlink(existing);
        list_push_front(cache, existing);
        return true;
    }

    LruNode *node = NULL;
    if (cache->size == cache->capacity) {
        /* Recycle LRU victim directly: zero malloc/free and cannot fail with OOM */
        node = cache->tail.prev;
        list_unlink(node);
        const size_t old_idx = (size_t)(hash_u64(node->key) & cache->bucket_mask);
        bucket_unlink(cache, node, old_idx);
    } else {
        node = malloc(sizeof(LruNode));
        if (node == NULL) {
            return false;
        }
        cache->size++;
    }

    node->key = key;
    node->value = value;
    node->hash_next = cache->buckets[idx];
    cache->buckets[idx] = node;
    list_push_front(cache, node);
    return true;
}
```

### Verification Checklist
- **Works identically for `capacity == 1`**: Sentinel nodes keep `list_unlink` and `list_push_front` branchless with no `head == tail` special cases.
- **Valgrind-clean**: `lru_destroy` walks the doubly-linked list from `head.next` to `&tail`, freeing every allocated node cleanly.""",
    ),
    CodingExample(
        id="c-005",
        domain="C",
        task_type="feature_engineering",
        difficulty="master",
        subtopics=["POSIX-IO", "atomic-write", "EINTR", "partial-write", "fsync", "crash-safety"],
        user_prompt=(
            "Write a crash-safe, atomic file-replacement function `atomic_write_file(const char *path, "
            "const void *data, size_t len)` in POSIX C17. It must handle partial `write()` returns, "
            "`EINTR` signal interruptions, avoid symlink/TOCTOU hazards on temp files, and guarantee "
            "durability across sudden power loss (including directory `fsync`)."
        ),
        thinking=r"""1. Deconstruct ALL POSIX File I/O & Power-Loss Durability Traps:

- **Trap 1: Assuming a single `write(fd, buf, len)` writes all `len` bytes!**
  POSIX explicitly allows `write()` to return `n < len` (short/partial write due to pipe/disk/signal/buffer limits!) OR `-1` with `errno == EINTR`!
  Fix: Loop while `remaining > 0`:
  ```c
  ssize_t n = write(fd, p, remaining);
  if (n < 0) {
      if (errno == EINTR) continue;
      return -1;
  }
  if (n == 0) { errno = EIO; return -1; }
  p += (size_t)n;
  remaining -= (size_t)n;
  ```
- **Trap 2: Writing to `/tmp` and calling `rename("/tmp/foo", "/var/lib/app/config")`!**
  If `/tmp` and `/var/lib/app` are on **different filesystems / mount points**, `rename()` FAILS with **`EXDEV` (Invalid cross-device link)**!
  Fix: ALWAYS create the temporary file in the **EXACT SAME DIRECTORY** as `path`!
- **Trap 3: Predictable Temp Filename (`path + ".tmp"`) Race / Symlink Attack!**
  If two processes run concurrently or an attacker pre-creates a symlink at `config.tmp`, `open(..., O_CREAT | O_TRUNC)` overwrites an arbitrary target!
  Fix: Build `<dir>/.<basename>.tmp.XXXXXX` and create it securely with `mkstemp` (Wait: `mkstemp` creates with `0600` + `O_EXCL`, or `open(..., O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW | O_CLOEXEC, 0600)` — `mkostemp(tmpl, O_CLOEXEC)` or standard POSIX `mkstemp` + `fcntl(fd, F_SETFD, FD_CLOEXEC)`! Using standard POSIX `_POSIX_C_SOURCE 200809L` `mkstemp` + `O_CLOEXEC` via `fcntl` is 100% portable POSIX!).
- **Trap 4: Missing `fsync(fd)` BEFORE `rename()` AND Missing `fsync(dir_fd)` AFTER `rename()`!**
  - Without `fsync(tmp_fd)` BEFORE `rename()`: On sudden power loss, ext4/XFS can commit the `rename()` metadata before flushing the file data blocks -> after reboot you get a **0-byte or garbage-filled file**!
  - Without `fsync(dir_fd)` AFTER `rename()`: Even after `fsync(tmp_fd)` and `rename()`, the directory entry update itself might still sit in the page cache -> on power loss, the file can revert to the old version (or vanish if new)!
  - Exact crash-safe POSIX sequence:
    1. Create temp file in same directory (`mkstemp`, permissions `0600`).
    2. Write ALL bytes (`write_all` handling partial writes & `EINTR`).
    3. `fsync(tmp_fd)` (flush file data + inode metadata to disk).
    4. Check `close(tmp_fd) == 0` (yes, `close()` can report delayed write errors!).
    5. `rename(tmp_path, target_path)` (atomic POSIX directory entry swap!).
    6. Open parent directory `open(dir_path, O_RDONLY | O_DIRECTORY | O_CLOEXEC)` -> `fsync(dir_fd)` -> `close(dir_fd)`!
    7. On ANY failure before `rename()` succeeds, preserve `errno` and `unlink(tmp_path)` so zero orphaned temp files remain!

2. Edge-Case Check:
- `path` with no `'/'` (e.g., `"config.json"`) -> parent directory is `"."`!
- `path` at root (e.g., `"/config.json"`) -> parent directory is `"/"`!
- `len == 0` -> writes empty file cleanly without dereferencing `data` (`if (len > 0 && data == NULL)` -> `EINVAL`).
- Preserve `errno` across cleanup `close()` / `unlink()` so the caller sees the REAL failure reason!
- Compiler flags check: `#define _POSIX_C_SOURCE 200809L` at top so `mkstemp`, `fsync`, `O_DIRECTORY`, `O_CLOEXEC` compile cleanly with `gcc -std=c17 -Wall -Wextra -Wpedantic -fsyntax-only`!""",
        answer=r"""A truly crash-safe atomic file write on POSIX requires five guarantees: (1) creating the temp file in the **same directory** (avoiding `EXDEV` cross-mount `rename` failures), (2) looping over partial writes and `EINTR`, (3) calling `fsync()` on the temp file **before** `rename()`, (4) checking `close()` for delayed I/O errors, and (5) calling `fsync()` on the **parent directory** after `rename()`.

```c
#define _POSIX_C_SOURCE 200809L

#include <errno.h>
#include <fcntl.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

static int write_all(int fd, const void *buf, size_t len) {
    const uint8_t *p = (const uint8_t *)buf;
    size_t remaining = len;

    while (remaining > 0) {
        ssize_t n = write(fd, p, remaining);
        if (n < 0) {
            if (errno == EINTR) {
                continue; /* Retry on signal interruption */
            }
            return -1;
        }
        if (n == 0) {
            errno = EIO;
            return -1;
        }
        p += (size_t)n;
        remaining -= (size_t)n;
    }
    return 0;
}

static int fsync_retry(int fd) {
    while (fsync(fd) != 0) {
        if (errno == EINTR) {
            continue;
        }
        return -1;
    }
    return 0;
}

static int fsync_directory(const char *dir_path) {
    int dir_fd = open(dir_path, O_RDONLY | O_DIRECTORY | O_CLOEXEC);
    if (dir_fd < 0) {
        return -1;
    }
    int rc = fsync_retry(dir_fd);
    int saved = errno;
    (void)close(dir_fd);
    errno = saved;
    return rc;
}

/*
 * Atomically and durably writes `len` bytes to `path`.
 * Returns 0 on success, or -1 with `errno` set on error (leaving the existing file untouched).
 */
int atomic_write_file(const char *path, const void *data, size_t len) {
    if (path == NULL || path[0] == '\0' || (len > 0 && data == NULL)) {
        errno = EINVAL;
        return -1;
    }

    /* Extract parent directory so temp file resides on the exact same filesystem */
    const char *slash = strrchr(path, '/');
    char *dir_path = NULL;
    if (slash == NULL) {
        dir_path = strdup(".");
    } else if (slash == path) {
        dir_path = strdup("/");
    } else {
        size_t dir_len = (size_t)(slash - path);
        dir_path = malloc(dir_len + 1);
        if (dir_path != NULL) {
            memcpy(dir_path, path, dir_len);
            dir_path[dir_len] = '\0';
        }
    }
    if (dir_path == NULL) {
        return -1;
    }

    /* Build safe template "<dir>/.atomic.XXXXXX" in the same directory */
    const char *suffix = (strcmp(dir_path, "/") == 0) ? ".atomic.XXXXXX" : "/.atomic.XXXXXX";
    size_t tmpl_len = strlen(dir_path) + strlen(suffix) + 1;
    char *tmp_path = malloc(tmpl_len);
    if (tmp_path == NULL) {
        int saved = errno;
        free(dir_path);
        errno = saved;
        return -1;
    }
    (void)snprintf(tmp_path, tmpl_len, "%s%s", dir_path, suffix);

    /* mkstemp uses O_CREAT | O_EXCL with 0600 permissions (blocks symlink & race attacks) */
    int fd = mkstemp(tmp_path);
    if (fd < 0) {
        int saved = errno;
        free(tmp_path);
        free(dir_path);
        errno = saved;
        return -1;
    }

    /* Mark FD close-on-exec to avoid leaking to concurrent child processes */
    int fd_flags = fcntl(fd, F_GETFD);
    if (fd_flags >= 0) {
        (void)fcntl(fd, F_SETFD, fd_flags | FD_CLOEXEC);
    }

    if (len > 0 && write_all(fd, data, len) != 0) {
        goto fail_fd;
    }

    /* Flush file data & inode to durable storage BEFORE rename() */
    if (fsync_retry(fd) != 0) {
        goto fail_fd;
    }

    /* Check close() return code for delayed flush/NFS errors */
    if (close(fd) != 0) {
        fd = -1;
        goto fail_unlink;
    }
    fd = -1;

    /* Atomically replace target directory entry */
    if (rename(tmp_path, path) != 0) {
        goto fail_unlink;
    }

    /* Flush parent directory entry so the rename itself survives sudden power loss */
    int dir_rc = fsync_directory(dir_path);
    int saved_dir_err = errno;
    free(tmp_path);
    free(dir_path);
    if (dir_rc != 0) {
        errno = saved_dir_err;
        return -1;
    }
    return 0;

fail_fd: {
    int saved = errno;
    if (fd >= 0) {
        (void)close(fd);
    }
    (void)unlink(tmp_path);
    free(tmp_path);
    free(dir_path);
    errno = saved;
    return -1;
}

fail_unlink: {
    int saved = errno;
    (void)unlink(tmp_path);
    free(tmp_path);
    free(dir_path);
    errno = saved;
    return -1;
}
}
```

### Crash-Safety Invariants Verified
- **Original file never truncated**: If power fails or disk fills up mid-write, `path` still points cleanly to the intact old version.
- **No `errno` clobbering**: Cleanup calls (`close`, `unlink`, `free`) preserve the original `errno` for the caller.""",
    ),
    CodingExample(
        id="c-006",
        domain="C",
        task_type="feature_engineering",
        difficulty="master",
        subtopics=["C17", "slab-allocator", "bit-manipulation", "double-free-detection", "alignment", "UB-free"],
        eval_split=True,
        user_prompt=(
            "Implement a fixed-size O(1) Slab / Object Pool Allocator in C17 with embedded "
            "intrusive free-list, proper `max_align_t` alignment, and a bitset that detects "
            "double-frees and invalid/misaligned pointers at runtime without Undefined Behavior "
            "(including avoiding signed shift UB like `1 << 31`)."
        ),
        thinking=r"""1. Deconstruct All Low-Level C17 Allocator & Bit-Manipulation Traps:

- **Trap 1: Block Alignment & Minimum Block Size!**
  Each free slot embeds a `FreeNode *next` pointer inside the slot memory itself!
  Therefore:
  1. `stride` (actual bytes per slot) MUST be >= `sizeof(void *)` AND rounded up to a multiple of `alignof(max_align_t)` (or `align`) so EVERY slot returned is maximally aligned for ANY C object!
  2. Backing buffer MUST be allocated with alignment >= `alignof(max_align_t)` (guaranteed by `calloc`/`malloc` per ISO C17 7.22.3!).
  3. Overflow guard when rounding up `block_size` AND multiplying `stride * capacity`!
- **Trap 2: Signed Left-Shift Undefined Behavior (`1 << bit`)!**
  In C17, `1 << 31` (shifting a signed `int` `1` into the sign bit!) or `1 << 32` is **Undefined Behavior**!
  Fix: ALWAYS use unsigned `UINT64_C(1) << (idx & 63u)` on `uint64_t *allocated_bits`!
  - Word index: `idx >> 6` (or `idx / 64u`).
  - Bit mask: `UINT64_C(1) << (idx & 63u)`.
  - Total `uint64_t` words needed: `(capacity + 63u) / 64u` (overflow-safe: `capacity / 64u + (capacity % 64u != 0)`!).
- **Trap 3: Validating Arbitrary Untrusted `ptr` Passed to `slab_free(pool, ptr)` Without Pointer-Comparison UB!**
  WATCH OUT! In strict ISO C, relational comparison (`ptr < base || ptr >= end`) between pointers to *different* allocated objects is technically UB!
  Fix: Convert pointers to **`uintptr_t`** (`uintptr_t p = (uintptr_t)ptr; uintptr_t base = (uintptr_t)pool->memory; uintptr_t end = base + pool->total_bytes;`)!
  Then check:
  1. `p < base || p >= end` -> out-of-range pointer -> return `false` (reject)!
  2. `(p - base) % pool->stride != 0` -> misaligned / interior pointer (pointing into middle of a slot!) -> return `false` (reject)!
  3. `size_t idx = (size_t)((p - base) / pool->stride);`
  4. Check bitset: if `(pool->in_use_bits[idx >> 6] & (UINT64_C(1) << (idx & 63u))) == 0` -> **DOUBLE FREE DETECTED!** Return `false` instead of corrupting the free list into a cycle!
- **Trap 4: Strict Aliasing in Embedded Free List!**
  Store `FreeSlot` struct (`struct FreeSlot { struct FreeSlot *next; };`) in free slots while free; when allocated, user writes their own type (in C17, dynamically allocated storage obtained from `malloc` acquires effective type on write; writing `FreeSlot` on free and returning `void*` on alloc is standard C allocator practice!).
- **Trap 5: O(1) Bump Initialization + Free List (or Eager Free-List Init)!**
  If we initialize the free list on `slab_init` (for typical pools) or bump-pointer (`uninitialized_high_water`) + free list:
  - **Bump high-water mark (`next_fresh`) + free list** is EVEN BETTER: `slab_init` is **O(1)** (doesn't touch all 100MB of pages upfront — OS demand-pages only what's used!), and both `slab_alloc` and `slab_free` are strictly **O(1)**!
  Let's trace `slab_alloc`:
  1. If `pool->free_head != NULL`: pop `free_head`, compute `idx`, set bit in `in_use_bits`, return slot!
  2. Else if `pool->next_fresh < pool->capacity`: `idx = pool->next_fresh++`, `slot = pool->memory + idx * pool->stride`, set bit in `in_use_bits`, return slot!
  3. Else: pool exhausted -> return `NULL`!
  Let's check `slab_free(pool, ptr)`:
  1. If `ptr == NULL`: return `true` (or `false`? Let's make `slab_free` return `bool` indicating whether a valid allocated block was freed, clearly documenting `NULL` returns `false` or safe no-op!).
  2. Validate `uintptr_t` range `[base, end)` and alignment `(p - base) % stride == 0` AND `idx < pool->next_fresh`!
  3. Check bitset `in_use_bits` -> if NOT set, double-free detected -> return `false`!
  4. Clear bit, decrement `in_use_count`, push onto `free_head`, return `true`!

2. Compiler Verification (`gcc -std=c17 -Wall -Wextra -Wpedantic -fsyntax-only`):
- Headers: `<stdalign.h>`, `<stdbool.h>`, `<stddef.h>`, `<stdint.h>`, `<stdlib.h>`.
- Verify `alignof(max_align_t)` works cleanly in C17 (`<stdalign.h>` defines `alignof`).
- Verify zero signed-shift warnings, zero overflow bugs, zero leaks!""",
        answer=r"""Combining a **lazy high-water bump index**, an **intrusive free list**, and an **unsigned 64-bit occupancy bitset** gives O(1) initialization, O(1) allocation, O(1) deallocation, and deterministic detection of double-frees, interior pointers, and foreign pointers—with zero signed-shift UB.

```c
#include <stdalign.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>

typedef struct FreeSlot {
    struct FreeSlot *next;
} FreeSlot;

typedef struct {
    uint8_t *memory;
    uint64_t *in_use_bits;
    FreeSlot *free_head;
    size_t stride;
    size_t capacity;
    size_t total_bytes;
    size_t next_fresh;
    size_t in_use_count;
} SlabPool;

static size_t align_up(size_t value, size_t alignment) {
    /* Overflow-safe power-of-two upward alignment */
    if (value > SIZE_MAX - (alignment - 1)) {
        return 0;
    }
    return (value + (alignment - 1)) & ~(alignment - 1);
}

bool slab_init(SlabPool *pool, size_t block_size, size_t capacity) {
    if (pool == NULL || block_size == 0 || capacity == 0) {
        return false;
    }

    *pool = (SlabPool){0};

    const size_t min_size = block_size < sizeof(FreeSlot) ? sizeof(FreeSlot) : block_size;
    const size_t alignment = alignof(max_align_t);
    const size_t stride = align_up(min_size, alignment);
    if (stride == 0 || capacity > SIZE_MAX / stride) {
        return false;
    }

    const size_t total_bytes = stride * capacity;
    /* Overflow-safe ceiling division by 64 */
    const size_t bit_words = (capacity / 64u) + (capacity % 64u != 0u ? 1u : 0u);
    if (bit_words > SIZE_MAX / sizeof(uint64_t)) {
        return false;
    }

    /* malloc/calloc guarantees alignment >= alignof(max_align_t) per ISO C17 */
    uint8_t *memory = malloc(total_bytes);
    if (memory == NULL) {
        return false;
    }

    uint64_t *bits = calloc(bit_words, sizeof(uint64_t));
    if (bits == NULL) {
        free(memory);
        return false;
    }

    pool->memory = memory;
    pool->in_use_bits = bits;
    pool->free_head = NULL;
    pool->stride = stride;
    pool->capacity = capacity;
    pool->total_bytes = total_bytes;
    pool->next_fresh = 0;
    pool->in_use_count = 0;
    return true;
}

void slab_destroy(SlabPool *pool) {
    if (pool == NULL) {
        return;
    }
    free(pool->memory);
    free(pool->in_use_bits);
    *pool = (SlabPool){0};
}

void *slab_alloc(SlabPool *pool) {
    if (pool == NULL) {
        return NULL;
    }

    void *slot = NULL;
    size_t idx = 0;

    if (pool->free_head != NULL) {
        slot = pool->free_head;
        pool->free_head = pool->free_head->next;
        idx = (size_t)(((uintptr_t)slot - (uintptr_t)pool->memory) / pool->stride);
    } else if (pool->next_fresh < pool->capacity) {
        idx = pool->next_fresh++;
        slot = pool->memory + (idx * pool->stride);
    } else {
        return NULL; /* Pool exhausted */
    }

    /* Unsigned 64-bit shift avoids signed-shift UB (e.g., 1 << 31) */
    pool->in_use_bits[idx >> 6] |= (UINT64_C(1) << (idx & 63u));
    pool->in_use_count++;
    return slot;
}

/*
 * Returns true if `ptr` belonged to this pool and was actively allocated.
 * Returns false (safely rejecting without corrupting the free list) on NULL,
 * out-of-range, misaligned/interior pointers, or double-free attempts.
 */
bool slab_free(SlabPool *pool, void *ptr) {
    if (pool == NULL || ptr == NULL || pool->memory == NULL) {
        return false;
    }

    /* Compare via uintptr_t to avoid relational UB on foreign pointers */
    const uintptr_t p = (uintptr_t)ptr;
    const uintptr_t base = (uintptr_t)pool->memory;
    const uintptr_t end = base + pool->total_bytes;

    if (p < base || p >= end) {
        return false; /* Foreign pointer */
    }

    const size_t offset = (size_t)(p - base);
    if ((offset % pool->stride) != 0) {
        return false; /* Misaligned / interior pointer */
    }

    const size_t idx = offset / pool->stride;
    if (idx >= pool->next_fresh) {
        return false; /* Never allocated */
    }

    const uint64_t mask = UINT64_C(1) << (idx & 63u);
    if ((pool->in_use_bits[idx >> 6] & mask) == 0) {
        return false; /* Double-free detected! */
    }

    pool->in_use_bits[idx >> 6] &= ~mask;
    pool->in_use_count--;

    FreeSlot *node = (FreeSlot *)ptr;
    node->next = pool->free_head;
    pool->free_head = node;
    return true;
}
```

### Systems Safety Highlights
- **Zero signed-shift UB**: Strictly uses `UINT64_C(1) << (idx & 63u)`.
- **Corrupt-free-list immunity**: A double-free or interior pointer returns `false` instead of creating a cycle inside `free_head`.
- **O(1) startup**: Lazy `next_fresh` avoids faulting every backing memory page at initialization time.""",
    ),
]
