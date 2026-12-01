"""20 Distinct Master-Class ISO C17 Systems, Memory, Parsing, Encoding & Data-Structure Examples."""

from __future__ import annotations

from builder.schema import CodingExample

# (id, task_type, subtopics, eval_split, prompt, thinking, code, explanation)
_SPECS: list[tuple[str, str, list[str], bool, str, str, str, str]] = [
    (
        "c-sys-001",
        "algorithms",
        ["C17", "ring-buffer", "FIFO", "zero-allocation"],
        False,
        "Implement a fixed-capacity byte Ring Buffer (FIFO) in ISO C17 supporting `rb_init`, `rb_write`, `rb_read`, `rb_available`, and `rb_free_space` using two-segment `memcpy` without heap allocations or modulo-bias bugs.",
        r"""1. Ring Buffer Design & Safety:
- Track `head` (read index), `tail` (write index), `count` (stored bytes), and `cap`! Storing `count` explicitly removes the classic 1-byte wasted-slot ambiguity between full and empty (`head == tail`) and works cleanly for ANY capacity (even non-power-of-two!).
- Handle wrap-around reads/writes in at most 2 contiguous `memcpy` calls (`first = min(n, cap - tail)`, `second = n - first`).
- Guard NULL pointers and `len == 0` cleanly; check `gcc -std=c17 -Wall -Wextra -Wpedantic -Werror`.""",
        r'''#include <stddef.h>
#include <stdint.h>
#include <string.h>

typedef struct {
    uint8_t *buf;
    size_t cap;
    size_t head;
    size_t tail;
    size_t count;
} ByteRing;

void rb_init(ByteRing *rb, uint8_t *backing, size_t capacity) {
    rb->buf = backing;
    rb->cap = capacity;
    rb->head = 0;
    rb->tail = 0;
    rb->count = 0;
}

size_t rb_available(const ByteRing *rb) { return rb->count; }
size_t rb_free_space(const ByteRing *rb) { return rb->cap - rb->count; }

size_t rb_write(ByteRing *rb, const uint8_t *src, size_t len) {
    if (!rb || !src || len == 0 || rb->cap == 0) return 0;
    size_t avail = rb->cap - rb->count;
    size_t n = len < avail ? len : avail;
    if (n == 0) return 0;

    size_t first = rb->cap - rb->tail;
    if (first > n) first = n;
    memcpy(rb->buf + rb->tail, src, first);
    if (n > first) {
        memcpy(rb->buf, src + first, n - first);
    }
    rb->tail = (rb->tail + n) % rb->cap;
    rb->count += n;
    return n;
}

size_t rb_read(ByteRing *rb, uint8_t *dst, size_t len) {
    if (!rb || !dst || len == 0 || rb->count == 0) return 0;
    size_t n = len < rb->count ? len : rb->count;

    size_t first = rb->cap - rb->head;
    if (first > n) first = n;
    memcpy(dst, rb->buf + rb->head, first);
    if (n > first) {
        memcpy(dst + first, rb->buf, n - first);
    }
    rb->head = (rb->head + n) % rb->cap;
    rb->count -= n;
    return n;
}
''',
        "Tracks `count` explicitly to use 100% of buffer capacity for any `cap` and copies wrapped spans in at most two `memcpy` calls.",
    ),
    (
        "c-sys-002",
        "algorithms",
        ["C17", "CRC32", "IEEE-802.3", "checksum"],
        False,
        "Implement an incremental IEEE 802.3 CRC-32 checksum in ISO C17 (`crc32_init`, `crc32_update`, `crc32_final`) using the reflected polynomial `0xEDB88320u`, zero global mutable state, and strict unsigned arithmetic.",
        r"""1. CRC-32 Engineering Invariants:
- Standard IEEE 802.3 CRC-32 (ZIP/PNG/Ethernet): initial state `0xFFFFFFFFu`, reflected polynomial `0xEDB88320u`, final XOR `0xFFFFFFFFu`.
- Incremental `crc32_update(state, data, len)` lets callers stream gigabyte files chunk-by-chunk!
- Table-free nibble/bit loop or caller-initialized 256-entry `uint32_t table[256]` avoids thread-unsafe lazy global table initialization! Provide a clean `crc32_build_table` + incremental update!
- Known test vector: CRC-32 of `"123456789"` MUST equal `0xCBF43926u`.""",
        r'''#include <stddef.h>
#include <stdint.h>

typedef struct {
    uint32_t table[256];
} Crc32Table;

void crc32_build_table(Crc32Table *t) {
    for (uint32_t i = 0; i < 256u; ++i) {
        uint32_t c = i;
        for (int bit = 0; bit < 8; ++bit) {
            c = (c & 1u) ? (0xEDB88320u ^ (c >> 1u)) : (c >> 1u);
        }
        t->table[i] = c;
    }
}

uint32_t crc32_init(void) { return 0xFFFFFFFFu; }

uint32_t crc32_update(const Crc32Table *t, uint32_t crc, const uint8_t *data, size_t len) {
    for (size_t i = 0; i < len; ++i) {
        crc = t->table[(crc ^ data[i]) & 0xFFu] ^ (crc >> 8u);
    }
    return crc;
}

uint32_t crc32_final(uint32_t crc) { return crc ^ 0xFFFFFFFFu; }
''',
        "Avoids thread-unsafe global mutable tables by keeping `Crc32Table` caller-owned and supports streaming updates across arbitrarily large buffers.",
    ),
    (
        "c-sys-003",
        "security_audit",
        ["C17", "UTF-8", "decoder", "overlong", "surrogates"],
        False,
        "Write a strict RFC 3629 UTF-8 codepoint decoder `utf8_decode_one` in ISO C17 that rejects overlong encodings, UTF-16 surrogates (`U+D800..U+DFFF`), codepoints above `U+10FFFF`, and truncated sequences cleanly.",
        r"""1. UTF-8 Security Hazards (Overlong & Surrogate Attacks):
- Accepting overlong encodings (e.g., `0xC0 0xAF` decoding to `'/'`) has caused real path-traversal CVEs!
- Enforce exact minimum codepoint per byte-length:
  - 1 byte: `0x00..0x7F`
  - 2 bytes: `0xC2..0xDF` -> `U+0080..U+07FF`
  - 3 bytes: `0xE0..0xEF` -> `U+0800..U+FFFF` excluding surrogates `U+D800..U+DFFF`!
  - 4 bytes: `0xF0..0xF4` -> `U+10000..U+10FFFF`!
- Verify every continuation byte matches `(b & 0xC0u) == 0x80u` AND `len >= needed` before reading!""",
        r'''#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

/* Returns bytes consumed (1..4) on valid UTF-8, or 0 on invalid/truncated input. */
size_t utf8_decode_one(const uint8_t *src, size_t len, uint32_t *out_cp) {
    if (!src || !out_cp || len == 0) return 0;

    uint8_t b0 = src[0];
    if (b0 <= 0x7Fu) {
        *out_cp = b0;
        return 1;
    }

    if (b0 >= 0xC2u && b0 <= 0xDFu) {
        if (len < 2 || (src[1] & 0xC0u) != 0x80u) return 0;
        *out_cp = ((uint32_t)(b0 & 0x1Fu) << 6) | (uint32_t)(src[1] & 0x3Fu);
        return 2;
    }

    if (b0 >= 0xE0u && b0 <= 0xEFu) {
        if (len < 3 || (src[1] & 0xC0u) != 0x80u || (src[2] & 0xC0u) != 0x80u) return 0;
        uint32_t cp = ((uint32_t)(b0 & 0x0Fu) << 12) |
                      ((uint32_t)(src[1] & 0x3Fu) << 6) |
                      (uint32_t)(src[2] & 0x3Fu);
        if (cp < 0x800u || (cp >= 0xD800u && cp <= 0xDFFFu)) return 0; /* Overlong or surrogate */
        *out_cp = cp;
        return 3;
    }

    if (b0 >= 0xF0u && b0 <= 0xF4u) {
        if (len < 4 || (src[1] & 0xC0u) != 0x80u || (src[2] & 0xC0u) != 0x80u || (src[3] & 0xC0u) != 0x80u) {
            return 0;
        }
        uint32_t cp = ((uint32_t)(b0 & 0x07u) << 18) |
                      ((uint32_t)(src[1] & 0x3Fu) << 12) |
                      ((uint32_t)(src[2] & 0x3Fu) << 6) |
                      (uint32_t)(src[3] & 0x3Fu);
        if (cp < 0x10000u || cp > 0x10FFFFu) return 0;
        *out_cp = cp;
        return 4;
    }

    return 0;
}
''',
        "Strictly enforces RFC 3629 bounds, rejecting overlong encodings, UTF-16 surrogates (`U+D800..U+DFFF`), truncated sequences, and codepoints above `U+10FFFF`.",
    ),
    (
        "c-sys-004",
        "algorithms",
        ["C17", "varint", "LEB128", "serialization", "protobuf"],
        False,
        "Implement unsigned 64-bit LEB128 (Varint) encoder and decoder in ISO C17 with strict buffer bounds checks and 10-byte / 64-bit overflow rejection (preventing shift UB!).",
        r"""1. LEB128 Overflow & Shift-UB Traps:
- A 64-bit unsigned integer takes at most **10 bytes** (`9 * 7 = 63` bits + 1 bit in the 10th byte!).
- In C, shifting a `uint64_t` by `>= 64` bits is **Undefined Behavior**!
- On the 10th byte (`shift == 63`), ONLY bit 0 may be set (`byte <= 0x01u`); if `byte > 0x01u`, the varint overflows `uint64_t` -> reject cleanly by returning `0`!""",
        r'''#include <stddef.h>
#include <stdint.h>

/* Returns bytes written (1..10), or 0 if dst_cap is insufficient. */
size_t uleb128_encode(uint64_t value, uint8_t *dst, size_t dst_cap) {
    size_t i = 0;
    do {
        if (i >= dst_cap) return 0;
        uint8_t byte = (uint8_t)(value & 0x7Fu);
        value >>= 7;
        if (value != 0) byte |= 0x80u;
        dst[i++] = byte;
    } while (value != 0);
    return i;
}

/* Returns bytes consumed (1..10), or 0 on truncation or uint64 overflow. */
size_t uleb128_decode(const uint8_t *src, size_t src_len, uint64_t *out_val) {
    if (!src || !out_val) return 0;
    uint64_t result = 0;
    unsigned shift = 0;

    for (size_t i = 0; i < src_len && i < 10u; ++i) {
        uint8_t byte = src[i];
        if (i == 9u && byte > 0x01u) return 0; /* Overflow > UINT64_MAX or >10 bytes */
        result |= (uint64_t)(byte & 0x7Fu) << shift;
        if ((byte & 0x80u) == 0) {
            *out_val = result;
            return i + 1u;
        }
        shift += 7u;
    }
    return 0;
}
''',
        "Prevents `uint64_t` shift Undefined Behavior by capping decoding at 10 bytes and rejecting any 10th byte exceeding `0x01`.",
    ),
    (
        "c-sys-005",
        "security_audit",
        ["C17", "strtoll", "parsing", "integer-overflow"],
        False,
        "Write a strict, UB-free `parse_i64_strict(const char *s, int64_t *out)` helper in ISO C17 using `strtoll` that rejects NULL, empty strings, leading/trailing whitespace or garbage, and out-of-range overflow (`ERANGE`).",
        r"""1. Why `atoi` and Naive `strtoll` Are Dangerous in C:
- `atoi("abc")` silently returns `0` and overflows with Undefined Behavior!
- `strtoll` skips leading whitespace (`"  42"`) and ignores trailing garbage (`"42xyz"`) unless explicitly checked!
- Always set `errno = 0` BEFORE calling `strtoll`, reject `isspace((unsigned char)s[0])`, verify `end != s && *end == '\0'`, verify `errno != ERANGE`, and verify bounds `[INT64_MIN, INT64_MAX]`!""",
        r'''#include <ctype.h>
#include <errno.h>
#include <limits.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdlib.h>

bool parse_i64_strict(const char *s, int64_t *out) {
    if (!s || !out || s[0] == '\0') return false;
    if (isspace((unsigned char)s[0])) return false;

    errno = 0;
    char *end = NULL;
    long long val = strtoll(s, &end, 10);

    if (errno == ERANGE || end == s || *end != '\0') return false;
    if (val < INT64_MIN || val > INT64_MAX) return false;

    *out = (int64_t)val;
    return true;
}
''',
        "Eliminates `atoi` UB and naive `strtoll` traps by resetting `errno`, blocking leading whitespace and trailing characters, and validating exact `int64_t` bounds.",
    ),
    (
        "c-sys-006",
        "algorithms",
        ["C17", "arena-allocator", "alignment", "memory"],
        False,
        "Implement a bump Arena Allocator in ISO C17 supporting arbitrary power-of-two alignments (`arena_alloc_aligned`), integer-overflow-safe pointer alignment arithmetic, `arena_mark` / `arena_rewind`, and zero dynamic allocations.",
        r"""1. Alignment & Overflow Hazards in C:
- Naive `(offset + align - 1) & ~(align - 1)` overflows `size_t` when `offset` is near `SIZE_MAX`! Check `align` is a power of two (`align != 0 && (align & (align - 1)) == 0`), align the actual base+offset address via `uintptr_t` (so even an unaligned backing buffer produces properly aligned pointers!), and verify `padding + size <= cap - offset` without overflow!""",
        r'''#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

typedef struct {
    uint8_t *base;
    size_t cap;
    size_t offset;
} Arena;

void arena_init(Arena *a, void *backing, size_t cap) {
    a->base = (uint8_t *)backing;
    a->cap = cap;
    a->offset = 0;
}

size_t arena_mark(const Arena *a) { return a->offset; }
void arena_rewind(Arena *a, size_t mark) { if (mark <= a->offset) a->offset = mark; }
void arena_reset(Arena *a) { a->offset = 0; }

void *arena_alloc_aligned(Arena *a, size_t size, size_t align) {
    if (!a || !a->base || align == 0 || (align & (align - 1u)) != 0) return NULL;
    uintptr_t curr = (uintptr_t)(a->base + a->offset);
    size_t misalign = (size_t)(curr & (uintptr_t)(align - 1u));
    size_t pad = misalign == 0 ? 0 : (align - misalign);

    size_t remaining = a->cap - a->offset;
    if (pad > remaining || size > remaining - pad) return NULL;

    void *ptr = a->base + a->offset + pad;
    a->offset += pad + size;
    return ptr;
}
''',
        "Aligns against the real `uintptr_t` address, prevents `size_t` overflow on large allocations, and provides O(1) `mark`/`rewind` scoped scratch memory.",
    ),
    (
        "c-sys-007",
        "algorithms",
        ["C17", "base64", "encoding", "RFC-4648"],
        False,
        "Implement an RFC 4648 Base64 encoder in ISO C17 with overflow-checked output buffer sizing (`base64_encoded_size`), exact `=` padding, and NUL-termination guarantee.",
        r"""1. Base64 Sizing & Overflow Checks:
- Encoded length for `n` bytes is `4 * ((n + 2) / 3)` plus `1` for `'\0'`.
- Check `n > (SIZE_MAX - 2u) / 4u * 3u` (or check `(n / 3u) + 1u` cleanly) before multiplying so huge lengths never wrap `size_t`!
- Process full 3-byte triplets in the hot loop, then handle `rem == 1` (`==`) and `rem == 2` (`=`) cleanly!
2. Edge Cases & Trace:
- Empty input (`src_len == 0`) writes `dst[0] = '\0'` and returns `0`.
- Verify RFC 4648 vectors: `"f" -> "Zg=="`, `"fo" -> "Zm8="`, `"foo" -> "Zm9v"`.""",
        r'''#include <stddef.h>
#include <stdint.h>

static const char B64_TAB[65] =
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";

/* Returns required buffer size INCLUDING NUL terminator, or 0 on size_t overflow. */
size_t base64_encoded_buf_size(size_t src_len) {
    size_t groups = src_len / 3u + (src_len % 3u != 0u ? 1u : 0u);
    if (groups > (SIZE_MAX - 1u) / 4u) return 0;
    return groups * 4u + 1u;
}

/* Returns encoded char count (excluding NUL), or 0 if dst_cap too small (when src_len > 0). */
size_t base64_encode(const uint8_t *src, size_t src_len, char *dst, size_t dst_cap) {
    size_t need = base64_encoded_buf_size(src_len);
    if (need == 0 || !dst || dst_cap < need) return 0;

    size_t i = 0;
    size_t out = 0;
    while (i + 3u <= src_len) {
        uint32_t v = ((uint32_t)src[i] << 16) | ((uint32_t)src[i + 1u] << 8) | src[i + 2u];
        dst[out++] = B64_TAB[(v >> 18) & 0x3Fu];
        dst[out++] = B64_TAB[(v >> 12) & 0x3Fu];
        dst[out++] = B64_TAB[(v >> 6) & 0x3Fu];
        dst[out++] = B64_TAB[v & 0x3Fu];
        i += 3u;
    }

    size_t rem = src_len - i;
    if (rem == 1u) {
        uint32_t v = (uint32_t)src[i] << 16;
        dst[out++] = B64_TAB[(v >> 18) & 0x3Fu];
        dst[out++] = B64_TAB[(v >> 12) & 0x3Fu];
        dst[out++] = '=';
        dst[out++] = '=';
    } else if (rem == 2u) {
        uint32_t v = ((uint32_t)src[i] << 16) | ((uint32_t)src[i + 1u] << 8);
        dst[out++] = B64_TAB[(v >> 18) & 0x3Fu];
        dst[out++] = B64_TAB[(v >> 12) & 0x3Fu];
        dst[out++] = B64_TAB[(v >> 6) & 0x3Fu];
        dst[out++] = '=';
    }

    dst[out] = '\0';
    return out;
}
''',
        "Guards `size_t` multiplication overflow before encoding, emits exact RFC 4648 padding, and guarantees NUL termination.",
    ),
    (
        "c-sys-008",
        "algorithms",
        ["C17", "hash-table", "open-addressing", "tombstones", "FNV-1a"],
        False,
        "Implement a fixed-buffer open-addressing hash table (`uint64_t -> int64_t`) in ISO C17 with FNV-1a/SplitMix64 hashing, proper tombstone deletion (so probe chains never break!), and load-factor guarding.",
        r"""1. Classic Open-Addressing Bug (Deleting by Clearing to EMPTY):
- If you delete a key by marking its slot `EMPTY`, every later key in that linear-probe chain becomes unreachable (`get()` stops prematurely at `EMPTY`)!
- Fix: Use 3 slot states (`SLOT_EMPTY`, `SLOT_FILLED`, `SLOT_TOMBSTONE`). On `put()`, remember the FIRST `TOMBSTONE` slot seen while continuing to probe until `EMPTY` (to avoid inserting a duplicate key further down the chain!), then reuse that tombstone if the key wasn't already present!
- Require power-of-two capacity (`cap & (cap - 1) == 0`) for fast bitmask wrap `(idx + 1) & mask`.""",
        r'''#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

typedef enum { SLOT_EMPTY = 0, SLOT_FILLED = 1, SLOT_TOMBSTONE = 2 } SlotState;

typedef struct {
    uint64_t key;
    int64_t value;
    uint8_t state;
} HashSlot;

typedef struct {
    HashSlot *slots;
    size_t cap;   /* Must be power of two */
    size_t count; /* Active FILLED entries */
} FixedHashMap;

static uint64_t mix64(uint64_t x) {
    x += 0x9E3779B97F4A7C15ULL;
    x = (x ^ (x >> 30)) * 0xBF58476D1CE4E5B9ULL;
    x = (x ^ (x >> 27)) * 0x94D049BB133111EBULL;
    return x ^ (x >> 31);
}

bool hmap_init(FixedHashMap *m, HashSlot *backing, size_t cap) {
    if (!m || !backing || cap < 2 || (cap & (cap - 1u)) != 0) return false;
    m->slots = backing;
    m->cap = cap;
    m->count = 0;
    for (size_t i = 0; i < cap; ++i) m->slots[i].state = SLOT_EMPTY;
    return true;
}

bool hmap_put(FixedHashMap *m, uint64_t key, int64_t value) {
    size_t mask = m->cap - 1u;
    size_t idx = (size_t)mix64(key) & mask;
    size_t first_tomb = m->cap;

    for (size_t step = 0; step < m->cap; ++step) {
        HashSlot *s = &m->slots[idx];
        if (s->state == SLOT_FILLED && s->key == key) {
            s->value = value;
            return true;
        }
        if (s->state == SLOT_TOMBSTONE && first_tomb == m->cap) {
            first_tomb = idx;
        } else if (s->state == SLOT_EMPTY) {
            size_t target = (first_tomb != m->cap) ? first_tomb : idx;
            m->slots[target].key = key;
            m->slots[target].value = value;
            m->slots[target].state = SLOT_FILLED;
            m->count++;
            return true;
        }
        idx = (idx + 1u) & mask;
    }
    if (first_tomb != m->cap) {
        m->slots[first_tomb].key = key;
        m->slots[first_tomb].value = value;
        m->slots[first_tomb].state = SLOT_FILLED;
        m->count++;
        return true;
    }
    return false; /* Table completely full */
}

bool hmap_get(const FixedHashMap *m, uint64_t key, int64_t *out_value) {
    size_t mask = m->cap - 1u;
    size_t idx = (size_t)mix64(key) & mask;
    for (size_t step = 0; step < m->cap; ++step) {
        const HashSlot *s = &m->slots[idx];
        if (s->state == SLOT_EMPTY) return false;
        if (s->state == SLOT_FILLED && s->key == key) {
            if (out_value) *out_value = s->value;
            return true;
        }
        idx = (idx + 1u) & mask;
    }
    return false;
}

bool hmap_delete(FixedHashMap *m, uint64_t key) {
    size_t mask = m->cap - 1u;
    size_t idx = (size_t)mix64(key) & mask;
    for (size_t step = 0; step < m->cap; ++step) {
        HashSlot *s = &m->slots[idx];
        if (s->state == SLOT_EMPTY) return false;
        if (s->state == SLOT_FILLED && s->key == key) {
            s->state = SLOT_TOMBSTONE;
            m->count--;
            return true;
        }
        idx = (idx + 1u) & mask;
    }
    return false;
}
''',
        "Preserves linear-probe chains across deletions with tombstones, reuses tombstones on insert without creating duplicate keys, and mixes keys via SplitMix64.",
    ),
    (
        "c-sys-009",
        "algorithms",
        ["C17", "binary-heap", "priority-queue", "zero-allocation"],
        False,
        "Implement a zero-heap-allocation fixed-capacity Min-Heap of `(int64_t priority, uint32_t id)` entries in ISO C17 supporting `heap_push`, `heap_pop`, and `heap_peek` cleanly.",
        r"""1. Embedded/Game C Priority Queue:
- Zero `malloc()` calls — caller supplies backing array `HeapItem *items` + `size_t cap`.
- Use strict `size_t` indexing (`left = 2 * i + 1`, `right = 2 * i + 2`, `parent = (i - 1) / 2`) so there is zero signed overflow or sign-compare warning under `-Wall -Wextra -Werror`!
2. Edge Cases & Trace:
- Pushing when `len == cap` returns `false` without memory writes; popping an empty heap returns `false` cleanly.
- Breaking ties on `item.id` makes event scheduling deterministic.""",
        r'''#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

typedef struct {
    int64_t priority;
    uint32_t id;
} HeapItem;

typedef struct {
    HeapItem *data;
    size_t len;
    size_t cap;
} MinHeap;

void heap_init(MinHeap *h, HeapItem *backing, size_t cap) {
    h->data = backing;
    h->len = 0;
    h->cap = cap;
}

static bool item_less(HeapItem a, HeapItem b) {
    return a.priority < b.priority || (a.priority == b.priority && a.id < b.id);
}

bool heap_push(MinHeap *h, HeapItem item) {
    if (!h || h->len >= h->cap) return false;
    size_t i = h->len++;
    h->data[i] = item;
    while (i > 0) {
        size_t p = (i - 1u) / 2u;
        if (!item_less(h->data[i], h->data[p])) break;
        HeapItem tmp = h->data[i];
        h->data[i] = h->data[p];
        h->data[p] = tmp;
        i = p;
    }
    return true;
}

bool heap_pop(MinHeap *h, HeapItem *out) {
    if (!h || h->len == 0) return false;
    if (out) *out = h->data[0];
    h->len--;
    if (h->len > 0) {
        h->data[0] = h->data[h->len];
        size_t i = 0;
        for (;;) {
            size_t left = 2u * i + 1u;
            size_t right = left + 1u;
            size_t best = i;
            if (left < h->len && item_less(h->data[left], h->data[best])) best = left;
            if (right < h->len && item_less(h->data[right], h->data[best])) best = right;
            if (best == i) break;
            HeapItem tmp = h->data[i];
            h->data[i] = h->data[best];
            h->data[best] = tmp;
            i = best;
        }
    }
    return true;
}
''',
        "Zero dynamic memory allocations, deterministic tie-breaking by `id`, and overflow-free `size_t` tree indexing.",
    ),
    (
        "c-sys-010",
        "algorithms",
        ["C17", "fixed-point", "Q16.16", "deterministic-math", "game-dev"],
        False,
        "Implement deterministic Q16.16 fixed-point arithmetic (`q16_mul`, `q16_div`, `q16_from_int`) in ISO C17 using widening `int64_t` intermediates and saturating clamps to eliminate signed overflow UB in deterministic game physics.",
        r"""1. Fixed-Point C17 Safety Rules:
- Signed integer overflow in C is Undefined Behavior! Never do `a * b >> 16` directly in `int32_t`!
- Widen operands to `int64_t` for multiply (`((int64_t)a * (int64_t)b) >> 16` — note: avoid right-shifting negative signed integers in portable C by adding bias or using division `/ 65536` since signed right-shift is implementation-defined in C17!) and saturate back into `[INT32_MIN, INT32_MAX]`!
- In `q16_div(a, b)`: guard `b == 0` cleanly (saturate to `INT32_MAX` / `INT32_MIN` or return `false` via out-param!).""",
        r'''#include <limits.h>
#include <stdbool.h>
#include <stdint.h>

typedef int32_t q16_t;
#define Q16_SCALE 65536LL

static q16_t clamp_i64_to_q16(int64_t v) {
    if (v > INT32_MAX) return INT32_MAX;
    if (v < INT32_MIN) return INT32_MIN;
    return (q16_t)v;
}

q16_t q16_from_int(int32_t x) {
    return clamp_i64_to_q16((int64_t)x * Q16_SCALE);
}

q16_t q16_add(q16_t a, q16_t b) {
    return clamp_i64_to_q16((int64_t)a + (int64_t)b);
}

q16_t q16_mul(q16_t a, q16_t b) {
    int64_t prod = (int64_t)a * (int64_t)b;
    return clamp_i64_to_q16(prod / Q16_SCALE);
}

bool q16_div(q16_t a, q16_t b, q16_t *out) {
    if (b == 0 || !out) return false;
    int64_t num = (int64_t)a * Q16_SCALE;
    *out = clamp_i64_to_q16(num / (int64_t)b);
    return true;
}
''',
        "Widens intermediates to `int64_t`, uses portable division instead of implementation-defined signed right-shift, and saturates safely against `int32_t` overflow.",
    ),
    (
        "c-sys-011",
        "algorithms",
        ["C17", "intrusive-list", "container_of", "kernel-style"],
        False,
        "Implement a circular sentinel-headed intrusive doubly-linked list in ISO C17 (Linux kernel `list_head` style) with O(1) `list_push_back`, `list_remove`, `list_is_empty`, and safe `LIST_ENTRY` (`offsetof`) macro.",
        r"""1. Why Circular Sentinel Intrusive Lists Shine in C:
- Zero per-node `malloc()` overhead — embed `ListNode link;` inside any struct!
- Circular sentinel (`head.next = head.prev = &head`) eliminates EVERY `NULL` pointer branch on insert and unlink!
- Reset removed node's pointers back to self (`node->next = node->prev = node`) so accidental double-remove is a harmless O(1) no-op instead of memory corruption!""",
        r'''#include <stdbool.h>
#include <stddef.h>

typedef struct ListNode {
    struct ListNode *prev;
    struct ListNode *next;
} ListNode;

#define LIST_ENTRY(ptr, type, member) \
    ((type *)((char *)(ptr) - offsetof(type, member)))

static inline void list_init(ListNode *head) {
    head->prev = head;
    head->next = head;
}

static inline bool list_is_empty(const ListNode *head) {
    return head->next == head;
}

static inline void list_insert_between(ListNode *node, ListNode *prev, ListNode *next) {
    node->prev = prev;
    node->next = next;
    prev->next = node;
    next->prev = node;
}

static inline void list_push_back(ListNode *head, ListNode *node) {
    list_insert_between(node, head->prev, head);
}

static inline void list_remove(ListNode *node) {
    node->prev->next = node->next;
    node->next->prev = node->prev;
    node->prev = node;
    node->next = node;
}
''',
        "Uses a circular sentinel for branch-free O(1) insertion/removal and self-links unlinked nodes to stay safe against accidental double-removal.",
    ),
    (
        "c-sys-012",
        "algorithms",
        ["C17", "wildcard", "glob", "O1-space"],
        False,
        "Implement an O(1)-extra-space wildcard glob matcher (`?` and `*`) in ISO C17 without recursion so untrusted patterns can never trigger stack overflow or exponential backtracking.",
        r"""1. Security & Performance in C:
- Recursive `glob_match` crashes the stack on deeply nested `*` patterns!
- Track only the most recent `*` pointer (`star_p`) and corresponding text pointer (`star_t`) in one iterative loop -> O(1) stack space, zero heap allocation, NULL-safe!
2. Edge Cases & Trace:
- Consecutive stars (`"**"`) collapse naturally without extra loops, trailing stars match empty suffixes cleanly, and NULL pointers return `false` safely.""",
        r'''#include <stdbool.h>
#include <stddef.h>

bool glob_match(const char *text, const char *pattern) {
    if (!text || !pattern) return false;
    const char *star_p = NULL;
    const char *star_t = NULL;

    while (*text != '\0') {
        if (*pattern == '?' || *pattern == *text) {
            ++text;
            ++pattern;
        } else if (*pattern == '*') {
            star_p = pattern++;
            star_t = text;
        } else if (star_p != NULL) {
            pattern = star_p + 1;
            text = ++star_t;
        } else {
            return false;
        }
    }

    while (*pattern == '*') {
        ++pattern;
    }
    return *pattern == '\0';
}
''',
        "Iterative pointer backtracking uses zero heap memory and O(1) stack space, making it immune to recursive stack exhaustion.",
    ),
    (
        "c-sys-013",
        "algorithms",
        ["C17", "safe-string", "strlcpy", "bounds-safety"],
        False,
        "Write portable ISO C17 bounded string utilities `safe_str_copy` (BSD `strlcpy` semantics) and `safe_str_append` (BSD `strlcat` semantics) that ALWAYS NUL-terminate when `dst_cap > 0` and return the untruncated total length so callers detect truncation reliably.",
        r"""1. Why `strncpy` Is Infamously Broken:
- `strncpy` does NOT NUL-terminate if `strlen(src) >= dst_cap` AND wastes time zero-padding the entire remaining buffer!
- BSD `strlcpy`/`strlcat` semantics guarantee NUL termination whenever `dst_cap > 0` AND return `needed_len` so `if (safe_str_copy(buf, sizeof buf, src) >= sizeof buf)` immediately detects truncation!""",
        r'''#include <stddef.h>
#include <string.h>

size_t safe_str_copy(char *dst, size_t dst_cap, const char *src) {
    size_t src_len = strlen(src);
    if (dst && dst_cap > 0) {
        size_t copy_len = src_len < dst_cap - 1u ? src_len : dst_cap - 1u;
        memcpy(dst, src, copy_len);
        dst[copy_len] = '\0';
    }
    return src_len;
}

size_t safe_str_append(char *dst, size_t dst_cap, const char *src) {
    size_t dst_len = 0;
    while (dst && dst_len < dst_cap && dst[dst_len] != '\0') {
        ++dst_len;
    }
    size_t src_len = strlen(src);
    if (!dst || dst_len == dst_cap) {
        return dst_len + src_len;
    }
    size_t space = dst_cap - dst_len - 1u;
    size_t copy_len = src_len < space ? src_len : space;
    memcpy(dst + dst_len, src, copy_len);
    dst[dst_len + copy_len] = '\0';
    return dst_len + src_len;
}
''',
        "Always NUL-terminates non-empty destinations and returns untruncated lengths so callers detect truncation via `ret >= dst_cap`.",
    ),
    (
        "c-sys-014",
        "algorithms",
        ["C17", "bitset", "bit-manipulation", "zero-allocation"],
        False,
        "Implement a compact fixed-buffer Bitset in ISO C17 backed by `uint64_t` words supporting `bs_set`, `bs_clear`, `bs_test`, `bs_popcount` (portable Kernighan/SWAR), and `bs_find_first_zero`.",
        r"""1. Bitset Precision & Portability:
- Use `1ULL << (bit & 63u)` (unsigned 64-bit literal!) — NEVER `1 << bit` (signed 32-bit shift UB when `bit >= 31`!).
- Bound every index with `if (bit >= bs->num_bits)` so out-of-bounds reads/writes never touch adjacent memory!
- `bs_find_first_zero` skips completely full words (`word == UINT64_MAX`) in 1 instruction per 64 bits!""",
        r'''#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

typedef struct {
    uint64_t *words;
    size_t num_bits;
    size_t num_words;
} Bitset;

void bs_init(Bitset *bs, uint64_t *backing, size_t num_bits) {
    bs->words = backing;
    bs->num_bits = num_bits;
    bs->num_words = (num_bits + 63u) / 64u;
    for (size_t i = 0; i < bs->num_words; ++i) bs->words[i] = 0ULL;
}

void bs_set(Bitset *bs, size_t bit) {
    if (bit < bs->num_bits) bs->words[bit >> 6] |= (1ULL << (bit & 63u));
}

void bs_clear(Bitset *bs, size_t bit) {
    if (bit < bs->num_bits) bs->words[bit >> 6] &= ~(1ULL << (bit & 63u));
}

bool bs_test(const Bitset *bs, size_t bit) {
    if (bit >= bs->num_bits) return false;
    return (bs->words[bit >> 6] & (1ULL << (bit & 63u))) != 0ULL;
}

bool bs_find_first_zero(const Bitset *bs, size_t *out_bit) {
    for (size_t w = 0; w < bs->num_words; ++w) {
        if (bs->words[w] == UINT64_MAX) continue;
        uint64_t inv = ~bs->words[w];
        for (size_t b = 0; b < 64u; ++b) {
            size_t idx = (w << 6) + b;
            if (idx >= bs->num_bits) return false;
            if ((inv & (1ULL << b)) != 0ULL) {
                *out_bit = idx;
                return true;
            }
        }
    }
    return false;
}
''',
        "Uses `1ULL` shifts throughout to prevent signed-shift UB and skips full 64-bit words in O(1) when searching for free slots.",
    ),
    (
        "c-sys-015",
        "algorithms",
        ["C17", "hex", "codec", "constant-time"],
        False,
        "Implement strict Hex encoding and decoding (`hex_encode`, `hex_decode`) in ISO C17 handling uppercase/lowercase input cleanly, rejecting odd lengths and non-hex characters without locale-dependent `isxdigit` surprises.",
        r"""1. Hex Codec Safety:
- `hex_encode`: requires `dst_cap >= src_len * 2 + 1` (check overflow `src_len > (SIZE_MAX - 1) / 2`).
- `hex_decode`: requires even input length (`hex_len % 2 == 0`) and `dst_cap >= hex_len / 2`. Decode nibbles via explicit ASCII range checks (`'0'..'9'`, `'a'..'f'`, `'A'..'F'`) returning `-1` on any invalid byte!
2. Edge Cases & Trace:
- Empty buffer (`len == 0`) succeeds cleanly with `dst[0] = '\0'` on encode and `*out_len = 0` on decode; lowercase and uppercase hex digits decode identically.""",
        r'''#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

static int hex_nibble(char c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    return -1;
}

bool hex_encode(const uint8_t *src, size_t src_len, char *dst, size_t dst_cap) {
    static const char DIGITS[17] = "0123456789abcdef";
    if (!dst || src_len > (SIZE_MAX - 1u) / 2u || dst_cap < src_len * 2u + 1u) return false;
    for (size_t i = 0; i < src_len; ++i) {
        dst[2u * i] = DIGITS[(src[i] >> 4) & 0x0Fu];
        dst[2u * i + 1u] = DIGITS[src[i] & 0x0Fu];
    }
    dst[src_len * 2u] = '\0';
    return true;
}

bool hex_decode(const char *hex, size_t hex_len, uint8_t *dst, size_t dst_cap, size_t *out_len) {
    if (!hex || !dst || (hex_len & 1u) != 0u) return false;
    size_t n = hex_len / 2u;
    if (dst_cap < n) return false;
    for (size_t i = 0; i < n; ++i) {
        int hi = hex_nibble(hex[2u * i]);
        int lo = hex_nibble(hex[2u * i + 1u]);
        if (hi < 0 || lo < 0) return false;
        dst[i] = (uint8_t)((hi << 4) | lo);
    }
    if (out_len) *out_len = n;
    return true;
}
''',
        "Checks overflow on buffer capacities, rejects odd-length or invalid hex strings cleanly, and avoids locale-dependent `ctype` functions.",
    ),
    (
        "c-sys-016",
        "algorithms",
        ["C17", "merge-sort", "bottom-up", "O1-stack", "stable-sort"],
        False,
        "Implement an iterative bottom-up stable Merge Sort for `int64_t` arrays in ISO C17 using a caller-provided scratch buffer (zero recursion, zero `malloc` inside sort).",
        r"""1. Why Bottom-Up Iterative Merge Sort:
- Unlike `qsort` (unstable, `O(N^2)` worst-case on some libc implementations!), Merge Sort is **guaranteed `O(N log N)` worst-case AND stable**!
- Bottom-up doubling width (`1, 2, 4, 8, ...`) uses `O(1)` stack space; verify `width < n` carefully avoiding `mid` / `right` `size_t` overflow!
2. Edge Cases & Trace:
- Handles `n == 0` and `n == 1` as instant no-ops.
- Ping-ponging `src` and `dst` halves memory bandwidth, copying back to `arr` at most once if the pass count was odd.""",
        r'''#include <stddef.h>
#include <stdint.h>
#include <string.h>

static void merge_runs(const int64_t *src, int64_t *dst, size_t left, size_t mid, size_t right) {
    size_t i = left;
    size_t j = mid;
    size_t k = left;
    while (i < mid && j < right) {
        if (src[i] <= src[j]) dst[k++] = src[i++]; /* <= preserves stability */
        else dst[k++] = src[j++];
    }
    while (i < mid) dst[k++] = src[i++];
    while (j < right) dst[k++] = src[j++];
}

void merge_sort_i64(int64_t *arr, int64_t *scratch, size_t n) {
    if (!arr || !scratch || n < 2) return;
    int64_t *src = arr;
    int64_t *dst = scratch;

    for (size_t width = 1; width < n; width <<= 1) {
        for (size_t left = 0; left < n; left += 2u * width) {
            size_t mid = (left + width < n) ? (left + width) : n;
            size_t right = (mid + width < n) ? (mid + width) : n;
            merge_runs(src, dst, left, mid, right);
        }
        int64_t *tmp = src;
        src = dst;
        dst = tmp;
    }

    if (src != arr) {
        memcpy(arr, src, n * sizeof(int64_t));
    }
}
''',
        "Ping-pongs between `arr` and `scratch` to avoid per-pass copies while delivering guaranteed `O(N log N)` stable sorting in O(1) stack space.",
    ),
    (
        "c-sys-017",
        "algorithms",
        ["C17", "binary-search", "lower-bound", "overflow-safe"],
        False,
        "Write overflow-safe `lower_bound_i64` and `upper_bound_i64` binary search functions in ISO C17 using half-open `[lo, hi)` bounds and `lo + (hi - lo) / 2`.",
        r"""1. C Binary Search Safety:
- `(lo + hi) / 2` can overflow `size_t` on huge buffers; `lo + (hi - lo) / 2` NEVER overflows!
- Half-open `[lo, hi)` works cleanly even when `n == 0` (returns `0`) and never decrements `size_t` below `0` (avoiding unsigned underflow to `SIZE_MAX`!).
2. Edge Cases & Trace:
- On `[1, 2, 2, 4]`, `lower_bound(..., 2) == 1`, `upper_bound(..., 2) == 3`, and searching a value larger than all elements cleanly returns `n` without out-of-bounds reads.""",
        r'''#include <stddef.h>
#include <stdint.h>

size_t lower_bound_i64(const int64_t *arr, size_t n, int64_t target) {
    size_t lo = 0;
    size_t hi = n;
    while (lo < hi) {
        size_t mid = lo + (hi - lo) / 2u;
        if (arr[mid] < target) lo = mid + 1u;
        else hi = mid;
    }
    return lo;
}

size_t upper_bound_i64(const int64_t *arr, size_t n, int64_t target) {
    size_t lo = 0;
    size_t hi = n;
    while (lo < hi) {
        size_t mid = lo + (hi - lo) / 2u;
        if (arr[mid] <= target) lo = mid + 1u;
        else hi = mid;
    }
    return lo;
}
''',
        "Uses half-open `[lo, hi)` ranges and `lo + (hi - lo) / 2` to guarantee zero `size_t` overflow or underflow.",
    ),
    (
        "c-sys-018",
        "security_audit",
        ["C17", "constant-time", "crypto", "timing-attack"],
        False,
        "Implement a constant-time byte-buffer comparison `ct_memeq(const void *a, const void *b, size_t len)` and non-optimizable `secure_zero(void *ptr, size_t len)` in ISO C17 so compilers do not optimize away secret wiping or leak HMAC timing.",
        r"""1. Compiler-Optimization Security Pitfalls in C:
- Standard `memcmp()` short-circuits on the first differing byte -> leaks MAC/token bytes via timing side-channel! Accumulate `diff |= pa[i] ^ pb[i]` across ALL `len` bytes and return `diff == 0`!
- Standard `memset(key, 0, len)` right before `free(key)` or function return is legally **deleted by GCC/Clang dead-store elimination**! Writing through a `volatile uint8_t *` pointer forces the compiler to emit every zero store!""",
        r'''#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

bool ct_memeq(const void *a, const void *b, size_t len) {
    if (len == 0) return true;
    if (!a || !b) return false;
    const volatile uint8_t *pa = (const volatile uint8_t *)a;
    const volatile uint8_t *pb = (const volatile uint8_t *)b;
    uint8_t diff = 0;
    for (size_t i = 0; i < len; ++i) {
        diff |= (uint8_t)(pa[i] ^ pb[i]);
    }
    return diff == 0;
}

void secure_zero(void *ptr, size_t len) {
    if (!ptr || len == 0) return;
    volatile uint8_t *p = (volatile uint8_t *)ptr;
    for (size_t i = 0; i < len; ++i) {
        p[i] = 0;
    }
}
''',
        "Prevents short-circuit timing leaks during MAC verification and defeats dead-store elimination when wiping sensitive key material from memory.",
    ),
    (
        "c-sys-019",
        "algorithms",
        ["C17", "endianness", "binary-protocol", "strict-aliasing"],
        False,
        "Write strict-aliasing-safe, alignment-safe big-endian and little-endian integer readers/writers (`read_u32_be`, `write_u32_be`, `read_u64_le`, `write_u64_le`) in ISO C17 for network and file-format parsers.",
        r"""1. Why Casting `*(uint32_t *)buf` Is Undefined Behavior in C17:
- Violates strict aliasing rules AND triggers unaligned-access UB / SIGBUS on strict architectures!
- Byte-wise shift-and-OR on `const uint8_t *` is 100% portable, endianness-independent, strict-aliasing-compliant, AND compiles down to a single `mov` + `bswap` instruction under GCC/Clang `-O2`!""",
        r'''#include <stdint.h>

uint32_t read_u32_be(const uint8_t *p) {
    return ((uint32_t)p[0] << 24) |
           ((uint32_t)p[1] << 16) |
           ((uint32_t)p[2] << 8)  |
           (uint32_t)p[3];
}

void write_u32_be(uint8_t *p, uint32_t v) {
    p[0] = (uint8_t)((v >> 24) & 0xFFu);
    p[1] = (uint8_t)((v >> 16) & 0xFFu);
    p[2] = (uint8_t)((v >> 8)  & 0xFFu);
    p[3] = (uint8_t)(v & 0xFFu);
}

uint64_t read_u64_le(const uint8_t *p) {
    return ((uint64_t)p[0])       |
           ((uint64_t)p[1] << 8)  |
           ((uint64_t)p[2] << 16) |
           ((uint64_t)p[3] << 24) |
           ((uint64_t)p[4] << 32) |
           ((uint64_t)p[5] << 40) |
           ((uint64_t)p[6] << 48) |
           ((uint64_t)p[7] << 56);
}

void write_u64_le(uint8_t *p, uint64_t v) {
    for (unsigned i = 0; i < 8u; ++i) {
        p[i] = (uint8_t)((v >> (i * 8u)) & 0xFFu);
    }
}
''',
        "Zero unaligned-access or strict-aliasing UB, host-endianness independent, and auto-optimized by GCC/Clang into native loads and byte-swaps.",
    ),
    (
        "c-sys-020",
        "algorithms",
        ["C17", "CLI-parser", "getopt-alternative", "zero-allocation"],
        True,
        "Implement a portable, re-entrant, zero-allocation CLI option parser in ISO C17 supporting short flags (`-v`), short options with values (`-o file` and `-ofile`), long options (`--port 8080` and `--port=8080`), and `--` end-of-options sentinel.",
        r"""1. Why Standard `getopt` Breaks in Libraries:
- POSIX `getopt()` relies on global mutable variables (`optind`, `optarg`, `opterr`) -> not thread-safe and not available natively on MSVC Windows!
- Keep all parser state in a caller-owned `ArgParser` struct (`argc`, `argv`, `idx`), handle `--` cleanly by stopping option parsing and returning remaining args as positionals, and distinguish missing-value errors cleanly!""",
        r'''#include <stdbool.h>
#include <stddef.h>
#include <string.h>

typedef struct {
    int argc;
    char *const *argv;
    int index;
    bool end_of_opts;
} ArgParser;

void arg_parser_init(ArgParser *p, int argc, char *const *argv) {
    p->argc = argc;
    p->argv = argv;
    p->index = 1;
    p->end_of_opts = false;
}

/* Matches "--name value" or "--name=value". Returns true if matched and advances index. */
bool arg_match_long_value(ArgParser *p, const char *name, const char **out_val) {
    if (!p || !name || !out_val || p->end_of_opts || p->index >= p->argc) return false;
    const char *arg = p->argv[p->index];
    if (arg[0] != '-' || arg[1] != '-') return false;
    if (arg[2] == '\0') {
        p->end_of_opts = true;
        p->index++;
        return false;
    }

    size_t nlen = strlen(name);
    if (strncmp(arg + 2, name, nlen) != 0) return false;

    if (arg[2 + nlen] == '=') {
        *out_val = arg + 3 + nlen;
        p->index++;
        return true;
    }
    if (arg[2 + nlen] == '\0' && p->index + 1 < p->argc) {
        *out_val = p->argv[p->index + 1];
        p->index += 2;
        return true;
    }
    return false;
}

bool arg_match_flag(ArgParser *p, const char *long_name, char short_name) {
    if (!p || p->end_of_opts || p->index >= p->argc) return false;
    const char *arg = p->argv[p->index];
    if (long_name && arg[0] == '-' && arg[1] == '-' && strcmp(arg + 2, long_name) == 0) {
        p->index++;
        return true;
    }
    if (short_name != '\0' && arg[0] == '-' && arg[1] == short_name && arg[2] == '\0') {
        p->index++;
        return true;
    }
    return false;
}
''',
        "Fully re-entrant with zero global state, works identically across Linux/macOS/Windows, and cleanly handles `--name=value`, `--name value`, short flags, and `--`.",
    ),
]

EXAMPLES: list[CodingExample] = [
    CodingExample(
        id=eid,
        domain="C",
        task_type=ttype,
        difficulty="master",
        thinking_style="medium",
        subtopics=subtopics,
        eval_split=is_eval,
        user_prompt=prompt,
        thinking=thinking,
        answer=f"```c\n{code.strip()}\n```\n\n{expl}",
    )
    for eid, ttype, subtopics, is_eval, prompt, thinking, code, expl in _SPECS
]
