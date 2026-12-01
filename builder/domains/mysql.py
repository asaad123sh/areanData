"""MySQL 8.0 / 8.4 Master-Class Deep-Thinking Examples."""

from builder.schema import CodingExample

EXAMPLES: list[CodingExample] = [
    CodingExample(
        id="mysql-001",
        domain="MySQL",
        task_type="optimization",
        difficulty="master",
        subtopics=["indexing", "ESR-rule", "SARGable", "keyset-pagination", "EXPLAIN-ANALYZE"],
        user_prompt=(
            "This MySQL 8.0 query takes 8.4 seconds on a 12-million-row `orders` table (especially "
            "on deep pages) even though we have single-column indexes on `tenant_id`, `status`, "
            "`created_at`, and `total_cents`. Explain every reason it is slow, design the optimal "
            "composite index, and rewrite the query to run under 5ms:\n\n"
            "```sql\n"
            "SELECT id, customer_id, status, total_cents, created_at\n"
            "FROM orders\n"
            "WHERE tenant_id = 42\n"
            "  AND status = 'PAID'\n"
            "  AND YEAR(created_at) = 2026\n"
            "  AND total_cents >= 10000\n"
            "ORDER BY created_at DESC, id DESC\n"
            "LIMIT 50 OFFSET 250000;\n"
            "```"
        ),
        thinking=r"""1. Diagnose ALL 4 Performance Killers in This Query:

- **Killer 1: Non-SARGable Predicate `YEAR(created_at) = 2026`!**
  Wrapping an indexed column `created_at` in a function (`YEAR(created_at)`) makes it **non-SARGable** (Search ARGument-able): MySQL CANNOT use a B+Tree range scan on `created_at`!
  Fix: Rewrite to a half-open range predicate:
  `created_at >= '2026-01-01 00:00:00' AND created_at < '2027-01-01 00:00:00'`!
  (Never use `BETWEEN '2026-01-01' AND '2026-12-31 23:59:59'`—it misses fractional microseconds like `.999999` or misbehaves with `DATETIME(6)`! Half-open `[start, next_year_start)` is ALWAYS exact!)

- **Killer 2: Single-Column Indexes Instead of a Composite Index (ESR Rule Failure)!**
  MySQL almost always picks ONLY ONE index per table reference (index merge is expensive and rarely beats a composite B+Tree).
  Look at our predicates + sort:
  - Equality (`E`): `tenant_id = 42`, `status = 'PAID'`
  - Sort (`S`): `ORDER BY created_at DESC, id DESC`
  - Range (`R`): `created_at >= ... AND created_at < ...`, AND `total_cents >= 10000`
  WAIT A SECOND! **Subtle ESR Rule Analysis** — we have TWO range predicates (`created_at` AND `total_cents`), AND we sort by `(created_at DESC, id DESC)`!
  Let's compare composite index candidates carefully!
  - Candidate A: `(tenant_id, status, total_cents, created_at)`
    - Because `total_cents >= 10000` is a range column BEFORE `created_at`, `created_at` is NOT ordered across different `total_cents` values -> MySQL MUST do a **full filesort** of all matching rows (`Using filesort`) and cannot stop early at `LIMIT 50`!
  - Candidate B: `(tenant_id, status, created_at DESC, id DESC, total_cents, customer_id)` (Wait: in InnoDB, `id` is the PRIMARY KEY, which is automatically appended to every secondary index—Wait: if we want `(created_at DESC, id DESC)` in MySQL 8.0, remember MySQL 8 supports true descending index parts, OR `(tenant_id, status, created_at, id)` scanned via `Backward index scan`!).
    - Wait: Let's check **covering index** + **Backward index scan**!
    - With `INDEX idx_orders_tenant_status_created_cover (tenant_id, status, created_at, id, total_cents, customer_id)`:
      1. `tenant_id = 42` AND `status = 'PAID'` narrows straight to one contiguous B+Tree slice.
      2. Within that slice, rows are ALREADY physically sorted by `(created_at, id)`!
      3. MySQL scans **backwards** (`Backward index scan`) starting from `'2027-01-01'` down to `'2026-01-01'`, filtering `total_cents >= 10000` **directly inside the index leaf pages (`Using index`)** with **ZERO table lookups (zero random PK I/O!)** and **ZERO filesort**, stopping the instant it finds 50 matching rows!
    - WAIT: What if `total_cents >= 10000` is super selective (matches only 0.01% of rows)? Mention that caveat! If `total_cents >= 10000` matches e.g. 20–80% of orders (typical), `(tenant_id, status, created_at, id, total_cents, customer_id)` avoids filesort and scans only ~60–250 index entries (< 2ms!). Only if `total_cents >= 10000` matched 1 in 100,000 rows would `(tenant_id, status, total_cents, created_at)` beat it! Explaining that selectivity trade-off is true master-class DBA reasoning!

- **Killer 3: `LIMIT 50 OFFSET 250000` Deep Pagination Trap!**
  Even with a perfect index, `OFFSET 250000` forces MySQL to walk and discard **250,050 rows** (and do 250,050 random clustered-index lookups if not covering!) just to throw away the first 250,000 and return 50!
  Fix: **Keyset (Cursor) Pagination** using the exact `(created_at, id)` tie-breaker tuple from the last row of the previous page:
  ```sql
  AND (created_at, id) < (:cursor_created_at, :cursor_id)
  ```
  Wait — check MySQL 8.0 optimizer behavior on row-value constructor `(created_at, id) < (?, ?)`!
  In MySQL 8.0, row-value constructors (`(a, b) < (x, y)`) DO use B+Tree index range scans properly (`range` access)! Even better, verify: `created_at < :cursor_created_at OR (created_at = :cursor_created_at AND id < :cursor_id)` is equivalent, and MySQL 8.0 explicitly optimizes `(created_at, id) < (?, ?)` directly into a single clean B+Tree index seek (remember to keep `created_at >= '2026-01-01 00:00:00'` as the lower bound!).
  Let's double-check descending order!
  Page 1 returns rows in `ORDER BY created_at DESC, id DESC`. Suppose the 50th row has `created_at = '2026-06-15 10:00:00'`, `id = 981234`.
  Page 2 wants rows STRICTLY AFTER that in descending order -> i.e., `(created_at, id) < ('2026-06-15 10:00:00', 981234)`!
  And with `WHERE tenant_id = 42 AND status = 'PAID' AND created_at >= '2026-01-01 00:00:00' AND (created_at, id) < ('2026-06-15 10:00:00', 981234) AND total_cents >= 10000 ORDER BY created_at DESC, id DESC LIMIT 50`:
  - Page 1 and Page 5,000 take the **EXACT SAME O(log N) ~1–3ms**!

- **Killer 4: Duplicate / Unnecessary Single-Column Indexes!**
  Redundant single-column indexes slow down every `INSERT`/`UPDATE` and bloat the InnoDB Buffer Pool. Show how to inspect with `EXPLAIN ANALYZE`!

2. Mental Trace of `EXPLAIN ANALYZE` After Optimization:
- Access type: `range` on `idx_orders_tenant_status_created_cover`.
- Extra: `Using where; Backward index scan; Using index` (ZERO `Using filesort`, ZERO `Using temporary`, ZERO clustered-table random lookups!).
- Rows examined: ~50–150 instead of millions!""",
        answer=r"""### Why the Original Query Takes 8.4 Seconds
1. **Non-SARGable function (`YEAR(created_at) = 2026`)**: Calling a function on an indexed column prevents MySQL from using a B+Tree range scan on `created_at`.
2. **Single-column indexes cannot satisfy multi-column filtering + sorting**: MySQL typically uses only one index per table, forcing massive row fetches and a `Using filesort` pass.
3. **Deep `OFFSET 250000`**: MySQL must scan and discard 250,050 rows before returning 50—making latency grow linearly with page depth.
4. **Random table lookups**: Even after finding matching index entries, fetching `customer_id` and `total_cents` requires hopping back to the primary-key clustered index for every row.

---

### 1. Optimal Composite Covering Index
Following the **Equality → Sort/Range → Covering** ordering:
```sql
CREATE INDEX idx_orders_tenant_status_created_cover
  ON orders (tenant_id, status, created_at, id, total_cents, customer_id);
```
- `tenant_id, status`: Equality predicates pin the scan to a single contiguous B+Tree slice.
- `created_at, id`: Matches both the date range and `ORDER BY created_at DESC, id DESC` via a `Backward index scan` with **zero filesort**.
- `total_cents, customer_id`: Makes the index **covering** (`Using index`), filtering `total_cents >= 10000` and returning all selected columns directly from index leaf pages with **zero table lookups**.

*(Trade-off note: If `total_cents >= 10000` is extraordinarily selective—matching < 0.1% of rows—putting `total_cents` before `created_at` can examine fewer rows at the cost of a small filesort. Verify with `EXPLAIN ANALYZE` on production data.)*

---

### 2. Rewritten Query (SARGable Range + Keyset Cursor Pagination)

#### First Page
```sql
SELECT id, customer_id, status, total_cents, created_at
FROM orders
WHERE tenant_id = 42
  AND status = 'PAID'
  AND created_at >= '2026-01-01 00:00:00'
  AND created_at <  '2027-01-01 00:00:00'
  AND total_cents >= 10000
ORDER BY created_at DESC, id DESC
LIMIT 50;
```

#### Subsequent Pages (Pass `(created_at, id)` of the Last Row Returned)
```sql
SELECT id, customer_id, status, total_cents, created_at
FROM orders
WHERE tenant_id = 42
  AND status = 'PAID'
  AND created_at >= '2026-01-01 00:00:00'
  AND (created_at, id) < ('2026-06-15 10:24:11', 981234)
  AND total_cents >= 10000
ORDER BY created_at DESC, id DESC
LIMIT 50;
```

### 3. Verify with `EXPLAIN ANALYZE`
```sql
EXPLAIN ANALYZE
SELECT id, customer_id, status, total_cents, created_at
FROM orders
WHERE tenant_id = 42
  AND status = 'PAID'
  AND created_at >= '2026-01-01 00:00:00'
  AND (created_at, id) < ('2026-06-15 10:24:11', 981234)
  AND total_cents >= 10000
ORDER BY created_at DESC, id DESC
LIMIT 50;
```
Confirm the plan shows `Backward index scan` + `Using index` and **no** `filesort` or `Table scan`. Page 5,000 now executes in **O(log N)** (~1–4ms), identical to Page 1.""",
    ),
    CodingExample(
        id="mysql-002",
        domain="MySQL",
        task_type="bug_hunt",
        difficulty="master",
        subtopics=["InnoDB", "deadlocks", "gap-locks", "next-key-locks", "isolation-levels", "UPSERT"],
        user_prompt=(
            "Under high concurrency in MySQL 8.0 (`REPEATABLE READ`), two workers running "
            "`INSERT INTO user_quotas (user_id, period, used) VALUES (?, ?, 1) "
            "ON DUPLICATE KEY UPDATE used = used + 1` on DIFFERENT non-existent `user_id` values "
            "keep deadlocking with `ERROR 1213 (40001): Deadlock found when trying to get lock`! "
            "Why on earth do two DIFFERENT keys deadlock in InnoDB, and how do we fix it properly?"
        ),
        thinking=r"""1. Deep InnoDB Locking Diagnosis — Why TWO DIFFERENT Non-Existent Keys Deadlock!
This is one of the most famous and baffling MySQL InnoDB production mysteries! Let's trace it step by step with 100% precision:

- Under MySQL's default isolation level **`REPEATABLE READ`**, InnoDB uses **Next-Key Locks** (record lock + **Gap Lock**) to prevent phantom reads!
- Suppose `user_quotas` currently has a unique index `uq_user_period (user_id, period)` with rows `(10, '2026-12')` and `(50, '2026-12')`.
- Now **Tx A** tries to `INSERT (20, '2026-12') ON DUPLICATE KEY UPDATE ...` and **Tx B** simultaneously tries to `INSERT (30, '2026-12') ON DUPLICATE KEY UPDATE ...` (or deletes/checks non-existent rows in the gap `(10, 50)`!).
- Even more commonly with `INSERT ... ON DUPLICATE KEY UPDATE` (or `DELETE WHERE unique_col = ?` followed by `INSERT`):
  1. Both `20` and `30` fall inside the **SAME index gap `(10, 50)`**!
  2. In `REPEATABLE READ`, checking/locking a non-existent key (or secondary unique index duplicate check / failed `UPDATE` / `SELECT ... FOR UPDATE` on a missing row) acquires a **Gap Lock (X, gap)** on the gap `(10, 50)`!
  3. **Crucial InnoDB fact**: **Gap locks are purely inhibitive — TWO transactions CAN BOTH hold conflicting-sounding X gap locks on the EXACT SAME gap `(10, 50)` simultaneously!** Gap locks only block **Insert Intention Locks**!
  4. Now trace the deadlock cycle:
     - Tx A acquires a **Gap Lock** on `(10, 50)`.
     - Tx B acquires a **Gap Lock** on `(10, 50)` (allowed! gap locks don't block other gap locks!).
     - Tx A now tries to insert `(20, '2026-12')` -> requests an **Insert Intention Lock** in `(10, 50)` -> **BLOCKS waiting for Tx B's Gap Lock!**
     - Tx B now tries to insert `(30, '2026-12')` -> requests an **Insert Intention Lock** in `(10, 50)` -> **BLOCKS waiting for Tx A's Gap Lock!**
     - **BOOM! Instant circular deadlock (`ERROR 1213`) between two completely different keys!**

- Also check the **Secondary Unique Index + `INSERT ... ON DUPLICATE KEY UPDATE` Deadlock**:
  - When `user_quotas` has an `AUTO_INCREMENT` surrogate PK `id` PLUS a separate `UNIQUE KEY (user_id, period)`, `INSERT ... ON DUPLICATE KEY UPDATE` takes locks on BOTH the secondary unique index (gap/next-key locks!) AND the clustered primary key!
  - If `(user_id, period)` IS the **PRIMARY KEY** (natural composite PK, no unnecessary surrogate `id`!), there is NO secondary unique index lookup/gap-lock dance!

2. Evaluate ALL Production Fixes & Trade-Offs:
- **Fix 1 (Schema Design)**: Make `(user_id, period)` the **clustered `PRIMARY KEY`** (drop redundant surrogate `id` + secondary `UNIQUE KEY`), eliminating secondary-unique-index duplicate-check gap lock contention!
- **Fix 2 (Isolation Level)**: Switch the session/service (or transaction) to **`SET TRANSACTION ISOLATION LEVEL READ COMMITTED`**!
  - Why? Under `READ COMMITTED`, InnoDB **disables gap locking** for normal DML (`UPDATE`, `DELETE`, `SELECT ... FOR UPDATE`), retaining gap locks ONLY for foreign-key constraint checks and duplicate-key checks (significantly slashing gap-lock deadlocks!).
  - Caveat: Note `binlog_format = ROW` (the MySQL 8 default!) is required for `READ COMMITTED`, and understand that `READ COMMITTED` allows non-repeatable reads within the same multi-SELECT transaction (fine for single-statement upserts and most OLTP workloads!).
- **Fix 3 (Query Pattern — `UPDATE` First Only When Row Usually Exists, or Atomic Single-Statement Upsert)**:
  - Never run `SELECT ... FOR UPDATE` on a missing row before `INSERT` under `REPEATABLE READ` (that GUARANTEES the Gap Lock + Insert Intention deadlock!).
  - Keep transactions ultra-short (single statement, autocommit or minimal statements before commit!).
- **Fix 4 (Application-Level Retry)**: Even with optimal locking, MySQL documentation explicitly states deadlocks can still happen in InnoDB under contention (e.g., concurrent identical-key upserts) and applications MUST treat `1213` as retryable!
- **Diagnostic Command**: Always include `SHOW ENGINE INNODB STATUS\G` (specifically the `LATEST DETECTED DEADLOCK` section) so the engineer can confirm `lock_mode X locks gap before rec` vs `insert intention waiting`!

3. Verify SQL Syntax & Accuracy:
- Note MySQL 8.0.19+ syntax: `VALUES(col)` in `ON DUPLICATE KEY UPDATE` is deprecated in MySQL 8.0.20+ — using `used = used + 1` (or row alias `AS new_row ON DUPLICATE KEY UPDATE used = user_quotas.used + new_row.used`) is 100% modern MySQL 8.0/8.4 warning-free!""",
        answer=r"""### Why Two Completely Different Keys Deadlock in InnoDB
Under MySQL's default **`REPEATABLE READ`** isolation level, InnoDB protects index ranges with **Gap Locks** to prevent phantom reads—and two different non-existent keys (e.g., `user_id = 20` and `user_id = 30`) that fall between the same existing keys (e.g., `10` and `50`) land in the **exact same gap `(10, 50)`**.

Here is the exact deadlock cycle InnoDB hits:
1. **Gap locks do not block other gap locks**: Both **Tx A** and **Tx B** simultaneously acquire a Gap Lock on `(10, 50)` (triggered during a `SELECT ... FOR UPDATE` miss, `DELETE` miss, or secondary unique-index check in `INSERT ... ON DUPLICATE KEY UPDATE`).
2. **Gap locks DO block Insert Intention Locks**:
   - **Tx A** tries to insert `20` → requests an **Insert Intention Lock** on `(10, 50)` → blocks waiting on **Tx B's** gap lock.
   - **Tx B** tries to insert `30` → requests an **Insert Intention Lock** on `(10, 50)` → blocks waiting on **Tx A's** gap lock.
3. InnoDB detects the cycle and immediately rolls back one victim with `ERROR 1213 (40001)`.

### 1. Confirm via InnoDB Diagnostics
```sql
SHOW ENGINE INNODB STATUS\G
```
In the `LATEST DETECTED DEADLOCK` section, look for one transaction holding `locks gap before rec` while both wait on `locks gap before rec insert intention waiting`.

---

### 2. Root-Cause Fixes

#### Fix A: Use a Natural Composite Primary Key (Eliminate Secondary Unique Index)
If your table currently has an `id AUTO_INCREMENT PRIMARY KEY` plus a separate `UNIQUE KEY (user_id, period)`, drop the surrogate `id` and make `(user_id, period)` the clustered Primary Key:
```sql
CREATE TABLE user_quotas (
  user_id BIGINT UNSIGNED NOT NULL,
  period  CHAR(7) NOT NULL, -- e.g. '2026-12'
  used    INT UNSIGNED NOT NULL DEFAULT 0,
  updated_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
  PRIMARY KEY (user_id, period)
) ENGINE=InnoDB;
```
Removing the secondary unique index removes the extra secondary-index gap/next-key lock acquisition phase.

#### Fix B: Use `READ COMMITTED` for High-Concurrency OLTP Upserts
`READ COMMITTED` eliminates gap locking for standard DML statements (supported cleanly with MySQL 8's default `binlog_format = ROW`):
```sql
SET SESSION TRANSACTION ISOLATION LEVEL READ COMMITTED;

-- Modern MySQL 8.0.19+ / 8.4 alias syntax (avoids deprecated VALUES() function)
INSERT INTO user_quotas (user_id, period, used)
VALUES (?, ?, 1) AS new_row
ON DUPLICATE KEY UPDATE used = user_quotas.used + new_row.used;
```

#### Fix C: Never Pre-Lock Missing Rows with `SELECT ... FOR UPDATE` Before `INSERT`
Running `SELECT ... FOR UPDATE` on a non-existent key under `REPEATABLE READ` locks the surrounding gap and virtually guarantees Insert Intention deadlocks under concurrency. Let the atomic single-statement upsert handle insert-vs-update in one short transaction.

#### Fix D: Always Implement Bounded Retry on MySQL Errno `1213`
Even under `READ COMMITTED`, concurrent upserts targeting the **same** key can still experience duplicate-key lock contention. Wrap write transactions in a 3–5 attempt jittered retry loop for `SQLSTATE 40001` / errno `1213`.""",
    ),
    CodingExample(
        id="mysql-003",
        domain="MySQL",
        task_type="architecture",
        difficulty="master",
        subtopics=["schema-design", "InnoDB", "UUIDv7", "DECIMAL", "utf8mb4", "zero-downtime-DDL"],
        user_prompt=(
            "Design a production MySQL 8.4 multi-tenant SaaS invoicing schema (`tenants`, `invoices`, "
            "`invoice_lines`). Explain why `FLOAT` money, `utf8` charset, and random `VARCHAR(36)` "
            "UUIDv4 primary keys destroy InnoDB performance and correctness—and show how to structure "
            "IDs, money, constraints, and zero-downtime schema alterations."
        ),
        thinking=r"""1. Audit Every Classic MySQL Schema Anti-Pattern:
- **Anti-Pattern 1: `FLOAT` / `DOUBLE` for Money!**
  Binary floating point cannot represent `$0.10` or `$19.99` exactly -> rounding errors accumulate in financial reports (`SUM()` fails reconciliation!).
  Fix: Either exact **`BIGINT` minor units** (cents) OR **`DECIMAL(19, 4)`** (exact base-10 fixed-point arithmetic — `DECIMAL(19,4)` handles multi-currency fractional rates/taxes cleanly up to trillions!).
- **Anti-Pattern 2: `CHARSET=utf8` (alias for `utf8mb3`)!**
  MySQL's legacy `utf8` (`utf8mb3`) only stores 1–3 byte UTF-8 characters! Any 4-byte character (emojis, CJK Extension B, mathematical symbols) fails with `Incorrect string value` or silent truncation!
  Fix: Always use **`CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci`** (full 4-byte Unicode 9.0 collation, MySQL 8 default!).
- **Anti-Pattern 3: Random `VARCHAR(36)` UUIDv4 as InnoDB Clustered Primary Key!**
  In InnoDB, the **Primary Key IS the clustered index** (all table rows live in PK B+Tree leaf pages!), AND **every secondary index stores a full copy of the Primary Key** as its row pointer!
  Using a random `VARCHAR(36)` UUIDv4 (`utf8mb4` = up to 144 bytes!) causes THREE disasters:
  1. **Random page splits & ~50% page fragmentation**: Every insert lands in a random leaf page, destroying sequential write I/O and doubling buffer-pool RAM waste!
  2. **Massive secondary index bloat**: Every secondary index embeds 36+ bytes per row instead of 8 bytes (`BIGINT`) or 16 bytes (`BINARY(16)`)!
  3. **Slow string comparisons** instead of fast integer/binary comparisons.
  **Master-Class Fix**:
  - Use **`BIGINT UNSIGNED AUTO_INCREMENT` (8 bytes)** as the internal InnoDB `PRIMARY KEY` for optimal sequential leaf appends + compact secondary indexes, paired with a **`BINARY(16)` UUIDv7** (time-ordered!) `public_id` unique column if external opaque IDs are exposed in APIs—OR if distributed generation demands UUID as PK, use **time-ordered UUIDv7 stored in `BINARY(16)`** (monotonic prefix -> zero random page splits, 16 bytes instead of 36+ bytes!).
- **Anti-Pattern 4: Multi-Tenant Cross-Tenant Foreign Key Leak!**
  If `invoice_lines` only references `invoice_id` without composite tenant consistency (or if `invoices` lacks `(tenant_id, invoice_number)` uniqueness), bugs can accidentally link Tenant A's line item to Tenant B's invoice!
  Using composite unique `(tenant_id, invoice_number)` and including `tenant_id` in leading composite indexes ensures every tenant query stays strictly isolated and index-local!
- **Anti-Pattern 5: Unsafe `ALTER TABLE` Locking Production Tables!**
  MySQL 8.0/8.4 supports `ALGORITHM=INSTANT` (instant metadata-only column additions, including middle columns in 8.0.29+!) and `ALGORITHM=INPLACE, LOCK=NONE` (online index builds without blocking writes!). Specifying `ALGORITHM=INSTANT` or `ALGORITHM=INPLACE, LOCK=NONE` explicitly makes MySQL **fail fast** if an alteration would secretly fall back to `COPY` + table lock—protecting production uptime!

2. Verify MySQL 8.4 DDL Syntax & Constraints:
- `CHECK` constraints are **actually enforced** in MySQL 8.0.16+ / 8.4! (In MySQL 5.7 they were silently parsed and ignored!)
- `GENERATED ALWAYS AS (...) STORED` / `VIRTUAL` for `line_total_cents` or `UUID_TO_BIN` helper note.
- Check foreign key index alignment: referencing `(tenant_id, id)` on `invoices` requires an index starting with `(tenant_id, id)` (a `UNIQUE KEY (tenant_id, id)` makes the composite FK `(tenant_id, invoice_id)` enforce cross-tenant integrity at the database engine level!).
- Check `TIMESTAMP` vs `DATETIME(6)`: `TIMESTAMP` hits the Year 2038 limit (32-bit signed epoch in MySQL 8.0/8.4!) — for long-lived contracts/due dates/future schedules, use **`DATETIME(6)`** stored strictly in UTC! HUGE CATCH!""",
        answer=r"""### Why Common MySQL Schema Shortcuts Fail at Scale
1. **`FLOAT` / `DOUBLE` money**: Binary floats cannot represent decimal cents accurately (`0.1 + 0.2 != 0.3`), breaking ledger reconciliation. Use `DECIMAL(19, 4)` or `BIGINT` minor units.
2. **`CHARSET=utf8` (`utf8mb3`)**: Rejects 4-byte UTF-8 characters (emojis, rare CJK) because it is limited to 3 bytes. Always use `utf8mb4`.
3. **Random `VARCHAR(36)` UUIDv4 Primary Keys**: InnoDB clusters table rows inside the PK B+Tree and embeds the PK inside **every** secondary index. Random UUIDv4 strings cause constant mid-tree page splits, ~50% buffer-pool fragmentation, and huge secondary indexes. Use `BIGINT UNSIGNED AUTO_INCREMENT` internally (with a `BINARY(16)` **UUIDv7** `public_id` for external APIs), or `BINARY(16)` time-ordered UUIDv7 if distributed PK generation is required.
4. **`TIMESTAMP` vs `DATETIME(6)`**: MySQL's `TIMESTAMP` still wraps at **2038-01-19**. Use `DATETIME(6)` in UTC for invoice dates, due dates, and long-lived financial records.

### Production MySQL 8.4 Multi-Tenant Invoicing Schema
```sql
CREATE TABLE tenants (
  id         BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  public_id  BINARY(16) NOT NULL, -- Store time-ordered UUIDv7 via UUID_TO_BIN(uuid, 0)
  name       VARCHAR(200) NOT NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY (id),
  UNIQUE KEY uq_tenants_public_id (public_id)
) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE invoices (
  id             BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  public_id      BINARY(16) NOT NULL,
  tenant_id      BIGINT UNSIGNED NOT NULL,
  invoice_number VARCHAR(64) NOT NULL,
  currency       CHAR(3) NOT NULL,
  status         ENUM('DRAFT', 'ISSUED', 'PAID', 'VOID') NOT NULL DEFAULT 'DRAFT',
  subtotal       DECIMAL(19, 4) NOT NULL DEFAULT 0.0000,
  tax_total      DECIMAL(19, 4) NOT NULL DEFAULT 0.0000,
  grand_total    DECIMAL(19, 4) NOT NULL DEFAULT 0.0000,
  issued_at      DATETIME(6) NULL,
  due_at         DATETIME(6) NULL,
  created_at     DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  updated_at     DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),

  PRIMARY KEY (id),
  UNIQUE KEY uq_invoices_public_id (public_id),
  UNIQUE KEY uq_invoices_tenant_number (tenant_id, invoice_number),
  -- Supports composite FK below to enforce tenant isolation at the engine level
  UNIQUE KEY uq_invoices_tenant_id_id (tenant_id, id),
  -- Optimal tenant-scoped listing index
  KEY idx_invoices_tenant_status_created (tenant_id, status, created_at, id),

  CONSTRAINT fk_invoices_tenant
    FOREIGN KEY (tenant_id) REFERENCES tenants (id) ON DELETE RESTRICT,
  CONSTRAINT chk_invoices_non_negative
    CHECK (subtotal >= 0 AND tax_total >= 0 AND grand_total >= 0),
  CONSTRAINT chk_invoices_total_math
    CHECK (grand_total = subtotal + tax_total)
) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE invoice_lines (
  id          BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  tenant_id   BIGINT UNSIGNED NOT NULL,
  invoice_id  BIGINT UNSIGNED NOT NULL,
  line_no     SMALLINT UNSIGNED NOT NULL,
  description VARCHAR(500) NOT NULL,
  quantity    DECIMAL(12, 4) NOT NULL,
  unit_price  DECIMAL(19, 4) NOT NULL,
  line_total  DECIMAL(19, 4) GENERATED ALWAYS AS (ROUND(quantity * unit_price, 4)) STORED,

  PRIMARY KEY (id),
  UNIQUE KEY uq_lines_invoice_lineno (invoice_id, line_no),
  KEY idx_lines_tenant_invoice (tenant_id, invoice_id),

  -- Composite FK guarantees a line item can NEVER reference another tenant's invoice
  CONSTRAINT fk_lines_tenant_invoice
    FOREIGN KEY (tenant_id, invoice_id)
    REFERENCES invoices (tenant_id, id)
    ON DELETE CASCADE,
  CONSTRAINT chk_lines_positive_qty CHECK (quantity > 0),
  CONSTRAINT chk_lines_non_neg_price CHECK (unit_price >= 0)
) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_0900_ai_ci;
```

### Zero-Downtime Online DDL Guardrails
Always specify `ALGORITHM` and `LOCK` explicitly so MySQL aborts immediately instead of silently locking a huge table with a `COPY` rebuild:
```sql
-- Metadata-only column addition (instant, zero table lock)
ALTER TABLE invoices
  ADD COLUMN external_ref VARCHAR(128) NULL,
  ALGORITHM=INSTANT;

-- Online secondary index build (allows concurrent reads & writes)
ALTER TABLE invoices
  ADD INDEX idx_invoices_tenant_due (tenant_id, due_at),
  ALGORITHM=INPLACE,
  LOCK=NONE;
```""",
    ),
    CodingExample(
        id="mysql-004",
        domain="MySQL",
        task_type="bug_hunt",
        difficulty="master",
        subtopics=["recursive-CTE", "cycle-detection", "window-functions", "ROWS-vs-RANGE", "MySQL-8"],
        user_prompt=(
            "Write two MySQL 8.0 analytical queries and fix the subtle bugs that usually break them: "
            "(1) A recursive CTE walking an `org_units (id, parent_id, name)` hierarchy that will NOT "
            "infinite-loop if corrupted data contains a cycle (A -> B -> A), and "
            "(2) A per-account running balance + 7-day rolling revenue sum where multiple transactions "
            "share the exact same timestamp (avoiding the classic `RANGE` vs `ROWS` window-frame bug)."
        ),
        thinking=r"""1. Analyze Part 1 — Safe Recursive CTE with Cycle Detection in MySQL 8:
- **Bug 1: Corrupted cycle (`A -> B -> A`) crashes query with `ERROR 3636: Recursive query aborted after 1001 iterations`!**
  MySQL does NOT yet implement PostgreSQL's `CYCLE ... SET is_cycle` sugar clause in 8.0/8.4, so you MUST implement explicit **path cycle detection**!
- **Bug 2: Naive `FIND_IN_SET` or `LIKE` path-string substring collision!**
  If you build path as `'1,12'` and check `path NOT LIKE '%2%'`, ID `2` FALSELY matches `'12'`!
  Fix: Wrap EVERY node ID with leading AND trailing delimiters: `CONCAT(',', id, ',')` -> e.g., `',1,12,'` and check `INSTR(c.visited_path, CONCAT(',', u.id, ',')) = 0` (or `JSON_CONTAINS` / `FIND_IN_SET` on comma-separated string)!
  WAIT A SECOND! **CATCH A HUGE MYSQL 8 RECURSIVE CTE TRUNCATION TRAP!**
  In MySQL recursive CTEs, the data type and max length of a column are determined strictly by the **non-recursive anchor `SELECT`**!
  If the anchor writes `CONCAT(',', id, ',') AS visited_path`, MySQL infers a tiny `VARCHAR(22)` and throws `ERROR 1406: Data too long for column 'visited_path'` at depth 5!!
  Fix: Explicitly **`CAST(CONCAT(',', id, ',') AS CHAR(2000))`** (and `CAST(name AS CHAR(2000))` for `full_path`) in the anchor member, AND enforce a sane `depth < 50` guardrail!
  WHAT A MASSIVE CATCH!

2. Analyze Part 2 — Window Function `RANGE` vs `ROWS` Frame Bug with Duplicate Timestamps!
- **The Infamous Default Frame Bug**:
  In SQL, writing:
  ```sql
  SUM(amount_cents) OVER (PARTITION BY account_id ORDER BY created_at)
  ```
  implicitly defaults to **`RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`** (NOT `ROWS`!)!
  What happens when Account 1 has TWO transactions at the exact same timestamp `12:00:00` (`+$100`, `+$50`)?
  - Under default **`RANGE`**, both rows are "peers" (equal `ORDER BY` key), so BOTH rows show `running_balance = $150`! Neither row shows `$100`!
  - Even worse, if you add `id` as a deterministic tie-breaker AND use explicit **`ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`**, row 1 shows `$100` and row 2 shows `$150`—strictly deterministic, accurate ledger balance!
- **Now Check the 7-Day Rolling Revenue Sum (`INTERVAL 6 DAY` vs `ROWS`)!**
  Here is the OPPOSITE trap!
  - If you write `ROWS BETWEEN 6 PRECEDING AND CURRENT ROW`, that sums the last **7 ROWS**, NOT the last **7 CALENDAR DAYS** (if an account has 20 transactions today, 6 preceding rows is only 10 minutes ago; if it has 1 transaction per month, 6 preceding rows is 6 months ago!).
  - For a **time-based** 7-day rolling window in MySQL 8.0, you ACTUALLY WANT **`RANGE BETWEEN INTERVAL 6 DAY PRECEDING AND CURRENT ROW`** (or `INTERVAL 7 DAY PRECEDING` for an exact 168-hour rolling lookback on `DATETIME`) ordered by `created_at` (which MUST be a single `ORDER BY` temporal/numeric column for `RANGE ... INTERVAL`!).
  - Wait: Double-check MySQL 8 syntax! With `RANGE BETWEEN INTERVAL 7 DAY PRECEDING AND CURRENT ROW`, MySQL allows ONLY ONE `ORDER BY` expression (`ORDER BY created_at`) and it includes all rows with `created_at` in `[current - 7 days, current]`. That contrast (`ROWS` for running ledger balance with `(created_at, id)` tie-breaker vs `RANGE INTERVAL` for time-based rolling window) is pure SQL mastery!

3. Verify Both Queries Against MySQL 8.0 / 8.4 Syntax:
- Query 1: `WITH RECURSIVE org_tree AS (...)` with `CAST(... AS CHAR(2000))`, `INSTR(t.visited_path, CONCAT(',', child.id, ',')) = 0`, `t.depth < 50`, and `cycle_detected` check (or excluding cyclic revisits cleanly). Wait: we can even flag or safely prune cycles! Pruning (`INSTR(...) = 0`) guarantees termination cleanly; we can also show how `LEFT JOIN` or `WHERE INSTR(...) = 0` avoids infinite recursion.
- Query 2: Single pass computing BOTH:
  - `running_balance_cents`: `SUM(amount_cents) OVER (PARTITION BY account_id ORDER BY created_at ASC, id ASC ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)`
  - `rolling_7d_inflow_cents`: `SUM(CASE WHEN amount_cents > 0 THEN amount_cents ELSE 0 END) OVER (PARTITION BY account_id ORDER BY created_at ASC RANGE BETWEEN INTERVAL 7 DAY PRECEDING AND CURRENT ROW)`
  - `prev_amount_cents`: `LAG(amount_cents) OVER (PARTITION BY account_id ORDER BY created_at ASC, id ASC)`
  Zero syntax issues, 100% valid MySQL 8.0/8.4!""",
        answer=r"""### 1. Cycle-Safe Recursive CTE in MySQL 8
Two hidden traps break recursive CTEs in MySQL:
1. **Unbounded column length truncation**: MySQL locks each recursive column's length to the **anchor query's** inferred type. Without `CAST(... AS CHAR(2000))`, concatenating paths throws `ERROR 1406: Data too long` after a few levels.
2. **Substring collision in cycle checks**: Checking `path NOT LIKE '%2%'` falsely matches ID `12`. Wrapping every ID in delimiters (`,1,12,`) and checking `INSTR(visited_path, CONCAT(',', child.id, ',')) = 0` prevents false matches.

```sql
WITH RECURSIVE org_tree AS (
  -- Anchor member: explicitly widen path columns so recursion never hits ERROR 1406
  SELECT
    u.id,
    u.parent_id,
    u.name,
    0 AS depth,
    CAST(u.name AS CHAR(2000)) AS breadcrumb,
    CAST(CONCAT(',', u.id, ',') AS CHAR(2000)) AS visited_path
  FROM org_units AS u
  WHERE u.parent_id IS NULL

  UNION ALL

  -- Recursive member: prune cycles and enforce a defensive max depth
  SELECT
    child.id,
    child.parent_id,
    child.name,
    t.depth + 1 AS depth,
    CONCAT(t.breadcrumb, ' > ', child.name) AS breadcrumb,
    CONCAT(t.visited_path, child.id, ',') AS visited_path
  FROM org_units AS child
  INNER JOIN org_tree AS t
    ON child.parent_id = t.id
  WHERE t.depth < 50
    AND INSTR(t.visited_path, CONCAT(',', child.id, ',')) = 0
)
SELECT id, parent_id, name, depth, breadcrumb
FROM org_tree
ORDER BY breadcrumb;
```

*(Index `org_units(parent_id, id)` so every recursive join step performs an index lookup rather than a full table scan.)*

---

### 2. Running Balance vs. 7-Day Rolling Window (`ROWS` vs. `RANGE` Trap)
- **Running Ledger Balance Trap**: `SUM(x) OVER (PARTITION BY account_id ORDER BY created_at)` defaults to **`RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`**. When two transactions share the exact same timestamp, `RANGE` treats them as peers and assigns both rows the combined sum instead of sequential balances. Use explicit **`ROWS`** with a deterministic `(created_at, id)` tie-breaker.
- **Time-Based Rolling Window Trap**: Conversely, `ROWS BETWEEN 6 PRECEDING` counts **7 rows**, not **7 days**. For true time-window aggregation in MySQL 8, use **`RANGE BETWEEN INTERVAL 7 DAY PRECEDING AND CURRENT ROW`** ordered by a single temporal column (`created_at`).

```sql
SELECT
  id,
  account_id,
  created_at,
  amount_cents,

  -- Exact row-by-row running balance (immune to duplicate timestamps via ROWS + id tie-breaker)
  SUM(amount_cents) OVER (
    PARTITION BY account_id
    ORDER BY created_at ASC, id ASC
    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
  ) AS running_balance_cents,

  -- True 7-day time-based rolling inflow (not 7 rows!)
  SUM(CASE WHEN amount_cents > 0 THEN amount_cents ELSE 0 END) OVER (
    PARTITION BY account_id
    ORDER BY created_at ASC
    RANGE BETWEEN INTERVAL 7 DAY PRECEDING AND CURRENT ROW
  ) AS rolling_7d_inflow_cents,

  -- Deterministic previous transaction delta
  LAG(amount_cents) OVER (
    PARTITION BY account_id
    ORDER BY created_at ASC, id ASC
  ) AS prev_amount_cents
FROM account_transactions
WHERE account_id = 1001
ORDER BY created_at ASC, id ASC;
```""",
    ),
    CodingExample(
        id="mysql-005",
        domain="MySQL",
        task_type="architecture",
        difficulty="master",
        subtopics=["job-queue", "SKIP-LOCKED", "visibility-timeout", "dead-letter", "concurrency"],
        user_prompt=(
            "Build a crash-safe distributed background job queue in pure MySQL 8.0 using "
            "`FOR UPDATE SKIP LOCKED` for 20 concurrent workers. It must prevent duplicate job "
            "execution, automatically reclaim jobs if a worker crashes mid-processing (visibility "
            "lease), support exponential backoff retries, route permanently failing jobs to a "
            "dead-letter state, and avoid lock contention."
        ),
        thinking=r"""1. Deconstruct All Failure Modes of SQL-Backed Job Queues:
- **Failure 1: Two workers pick the same job (or block each other)!**
  - Plain `SELECT ... LIMIT 1` -> race condition, 20 workers run the same job!
  - `SELECT ... FOR UPDATE` WITHOUT `SKIP LOCKED` -> Worker 1 locks row #1; Workers 2..20 ALL stall waiting on row #1 even though 10,000 other jobs are ready!
  - Fix: **`SELECT ... FOR UPDATE SKIP LOCKED`** (MySQL 8.0+): Worker 1 locks row #1, Worker 2 skips row #1 and immediately locks row #2, zero blocking!
- **Failure 2: Worker crashes (OOM / SIGKILL / pod evicted) AFTER claiming a job!**
  If you only set `status = 'RUNNING'` with no lease expiration, that job stays stuck in `'RUNNING'` FOREVER!
  Fix: **Visibility Timeout / Lease (`locked_until` + `lock_token`)**:
  - When claiming, set `status = 'RUNNING'`, `locked_until = NOW(6) + INTERVAL 60 SECOND`, `lock_token = UUID()`, `attempts = attempts + 1`.
  - A job is claimable if:
    - `(status = 'PENDING' AND available_at <= NOW(6))` OR
    - `(status = 'RUNNING' AND locked_until <= NOW(6))` (crashed worker's expired lease!).
  - **CRITICAL FENCING BUG CHECK!**
    What if Worker A didn't crash—it just paused for 70 seconds (GC pause / network stall), its 60s lease expired, Worker B reclaimed the job (getting a NEW `lock_token`), and then Worker A wakes up and runs `UPDATE jobs SET status = 'COMPLETED' WHERE id = ?`?!
    Without checking `AND lock_token = :my_lock_token`, stale Worker A would overwrite Worker B's active job state!
    Fix: Every `complete`, `fail`, and `heartbeat/extend-lease` `UPDATE` MUST require **`WHERE id = :id AND status = 'RUNNING' AND lock_token = :lock_token`** and verify `ROW_COUNT() = 1`! That's a textbook distributed-systems **fencing token**!
- **Failure 3: Querying `WHERE (status='PENDING' AND available_at <= NOW()) OR (status='RUNNING' AND locked_until <= NOW())` breaks single-index seek!**
  WATCH OUT!! That `OR` across two different timestamp columns forces a scan or index merge if you aren't careful!
  **ELEGANT UNIFIED DESIGN**:
  Use ONE column `available_at` (which means "when this job next becomes eligible to claim"):
  - New job: `status = 'QUEUED'`, `available_at = NOW(6)` (or future scheduled time).
  - Claimed job: `status = 'RUNNING'`, `available_at = NOW(6) + INTERVAL 60 SECOND` (serves as the lease expiry!), `lock_token = ...`, `attempts = attempts + 1`.
  - Wait: Can we unify even `status` or query with `WHERE status IN ('QUEUED', 'RUNNING') AND available_at <= NOW(6)`?
    Let's trace!
    With index `idx_jobs_poll (queue_name, status, available_at, priority DESC, id)` — Wait: if `status IN ('QUEUED', 'RUNNING')` AND `available_at <= NOW(6)`, MySQL 8 does a `range` scan across `('default','QUEUED', <= NOW)` and `('default','RUNNING', <= NOW)`, OR even cleaner: keep `state` as `'READY'` (includes both pending and leased-in-flight with future `available_at`!) vs `'DONE'` vs `'DEAD'`!
    WHOA! Pause and verify that!
    - If `state = 'ACTIVE'` for both queued AND currently leased jobs (with `locked_by` / `lock_token` NULL when unleased and non-NULL when leased, and `available_at` set to `NOW(6) + lease_seconds` when leased!):
      - Claim query becomes a **SINGLE equality + range seek**:
        `WHERE queue_name = ? AND state = 'ACTIVE' AND available_at <= NOW(6) ORDER BY available_at ASC, id ASC LIMIT 1 FOR UPDATE SKIP LOCKED`!
      - Index `(queue_name, state, available_at, id)` satisfies the ENTIRE query with **zero `OR`**, **zero filesort**, **instant B+Tree seek**, and automatically picks up expired leases the exact microsecond `available_at <= NOW(6)`!
    - Check: What if a job exceeds `max_attempts` after repeated worker crashes (poison pill)?
      Before claiming or right after fetching, if `attempts >= max_attempts`, transition straight to `state = 'DEAD'` (`last_error = 'Max attempts exceeded (possible worker crash)'`) instead of infinite crash-looping!
      Better yet: add `AND attempts < max_attempts` or handle dead-lettering cleanly when `attempts >= max_attempts` so poison pills never stall the queue forever!
- **Failure 4: Deleting or archiving completed jobs!**
  Keep `state = 'ACTIVE'` small in the index, and periodically purge old `'COMPLETED'` rows so table/index size stays tiny.

2. Mental Dry-Run:
- Insert job: `state = 'ACTIVE'`, `available_at = NOW(6)`, `attempts = 0`, `max_attempts = 5`, `lock_token = NULL`.
- 20 workers run claim transaction concurrently:
  - `BEGIN;`
  - `SELECT id, payload, attempts, max_attempts FROM jobs WHERE queue_name = 'emails' AND state = 'ACTIVE' AND available_at <= NOW(6) ORDER BY available_at ASC, id ASC LIMIT 1 FOR UPDATE SKIP LOCKED;`
  - If `attempts >= max_attempts` -> `UPDATE jobs SET state = 'DEAD', lock_token = NULL, last_error = 'Exceeded max attempts via lease expiry' WHERE id = ?; COMMIT;` and loop for next job!
  - Otherwise -> `UPDATE jobs SET attempts = attempts + 1, lock_token = :worker_token, available_at = NOW(6) + INTERVAL 60 SECOND WHERE id = ?; COMMIT;`
- Worker finishes -> `UPDATE jobs SET state = 'COMPLETED', lock_token = NULL, completed_at = NOW(6) WHERE id = ? AND state = 'ACTIVE' AND lock_token = :worker_token;` (fenced!).
- Worker fails (retryable) -> if `attempts < max_attempts`, set `lock_token = NULL`, `available_at = NOW(6) + INTERVAL POW(2, attempts) * 5 SECOND`, `last_error = ?`; else set `state = 'DEAD'`, `lock_token = NULL`!
- Worker crashes with `SIGKILL` -> 60 seconds later `available_at <= NOW(6)` becomes true -> another worker automatically reclaims it (up to `max_attempts`, after which it moves to `'DEAD'`)!""",
        answer=r"""The cleanest way to build a lock-free, crash-safe MySQL 8 job queue is to combine **`FOR UPDATE SKIP LOCKED`**, a **unified `available_at` visibility-lease column** (avoiding index-breaking `OR` predicates), and a **`lock_token` fencing guard** (preventing paused/zombie workers from overwriting a reclaimed job).

### 1. Schema & Optimal Index
```sql
CREATE TABLE jobs (
  id           BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  queue_name   VARCHAR(64) NOT NULL DEFAULT 'default',
  state        ENUM('ACTIVE', 'COMPLETED', 'DEAD') NOT NULL DEFAULT 'ACTIVE',
  available_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  attempts     TINYINT UNSIGNED NOT NULL DEFAULT 0,
  max_attempts TINYINT UNSIGNED NOT NULL DEFAULT 5,
  lock_token   CHAR(36) NULL,
  payload      JSON NOT NULL,
  last_error   TEXT NULL,
  created_at   DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  completed_at DATETIME(6) NULL,

  PRIMARY KEY (id),
  -- Single equality + range + order index: zero OR, zero filesort
  KEY idx_jobs_claim (queue_name, state, available_at, id)
) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_0900_ai_ci;
```

### 2. Atomic Claim Transaction (Run by Each Worker)
Generate a fresh UUID `:token` in the worker before claiming, and keep the claim transaction ultra-short (never hold a DB transaction open while executing the job itself!):

```sql
START TRANSACTION;

SELECT id, payload, attempts, max_attempts
FROM jobs
WHERE queue_name = :queue_name
  AND state = 'ACTIVE'
  AND available_at <= NOW(6)
ORDER BY available_at ASC, id ASC
LIMIT 1
FOR UPDATE SKIP LOCKED;

-- Case A: If a row was returned and attempts >= max_attempts (poison pill crashed repeatedly):
UPDATE jobs
SET state = 'DEAD',
    lock_token = NULL,
    last_error = COALESCE(last_error, 'Exceeded max_attempts after repeated lease expirations')
WHERE id = :job_id;

-- Case B: Otherwise, acquire a 60-second visibility lease with a unique fencing token:
UPDATE jobs
SET attempts = attempts + 1,
    lock_token = :token,
    available_at = NOW(6) + INTERVAL 60 SECOND
WHERE id = :job_id;

COMMIT;
```

### 3. Lease Heartbeat (For Long-Running Jobs)
```sql
UPDATE jobs
SET available_at = NOW(6) + INTERVAL 60 SECOND
WHERE id = :job_id
  AND state = 'ACTIVE'
  AND lock_token = :token;
-- Check affected_rows === 1; if 0, lease was lost and worker MUST abort processing.
```

### 4. Fenced Completion or Exponential-Backoff Retry / Dead-Letter
```sql
-- On success (fenced by lock_token so a zombie worker cannot clobber a reclaimed job):
UPDATE jobs
SET state = 'COMPLETED',
    lock_token = NULL,
    completed_at = NOW(6)
WHERE id = :job_id
  AND state = 'ACTIVE'
  AND lock_token = :token;

-- On failure (automatic backoff or dead-letter transition):
UPDATE jobs
SET state = CASE WHEN attempts >= max_attempts THEN 'DEAD' ELSE 'ACTIVE' END,
    lock_token = NULL,
    available_at = CASE
      WHEN attempts >= max_attempts THEN available_at
      ELSE NOW(6) + INTERVAL (POW(2, attempts) * 5) SECOND
    END,
    last_error = :error_message
WHERE id = :job_id
  AND state = 'ACTIVE'
  AND lock_token = :token;
```

### Why This Design Scales Cleanly
- **Zero worker contention**: `SKIP LOCKED` lets 20+ workers dequeue distinct jobs simultaneously without waiting on each other's row locks.
- **Automatic crash recovery**: If a worker is `SIGKILL`'d, `available_at` naturally expires after 60s and the job becomes claimable again—no separate sweeper daemon required.
- **Fencing safety**: Requiring `lock_token = :token` on every update guarantees a stalled worker waking up after lease expiry cannot corrupt a job already reclaimed by another worker.""",
    ),
    CodingExample(
        id="mysql-006",
        domain="MySQL",
        task_type="bug_hunt",
        difficulty="master",
        subtopics=["NULL-three-valued-logic", "NOT-IN", "implicit-type-coercion", "ONLY_FULL_GROUP_BY", "SQL-bugs"],
        eval_split=True,
        user_prompt=(
            "Three separate production bugs hit our MySQL 8.0 service this week. Explain the exact "
            "root cause of each and provide the fixed SQL:\n\n"
            "1. Finding users without a manager returns **0 rows** even though 4,000 users match:\n"
            "```sql\n"
            "SELECT id, email FROM users WHERE id NOT IN (SELECT manager_id FROM departments);\n"
            "```\n"
            "2. Looking up an order by string SKU matches the WRONG rows AND causes a full table scan "
            "even though `order_code` (`VARCHAR(32)`) is indexed:\n"
            "```sql\n"
            "SELECT * FROM orders WHERE order_code = 12345;\n"
            "```\n"
            "3. Upgrading to MySQL 8 broke our 'latest order per customer' report with `ER_WRONG_FIELD_WITH_GROUP` "
            "(`ONLY_FULL_GROUP_BY`):\n"
            "```sql\n"
            "SELECT customer_id, id, total_cents, MAX(created_at)\n"
            "FROM orders GROUP BY customer_id;\n"
            "```"
        ),
        thinking=r"""1. Root-Cause Audit of ALL 3 Classic MySQL Production Traps:

- **Bug 1: `NOT IN (subquery)` Returns 0 Rows Because of SQL Three-Valued Logic (`TRUE`, `FALSE`, `UNKNOWN`)!**
  - Suppose `departments.manager_id` contains `(5, 12, NULL)` (just ONE department has no manager yet!).
  - `id NOT IN (5, 12, NULL)` expands logically to:
    `id <> 5 AND id <> 12 AND id <> NULL`
  - Because `anything <> NULL` evaluates to **`UNKNOWN`** (NOT `TRUE`!), the entire `AND` expression evaluates to `UNKNOWN` (or `FALSE`) for **EVERY SINGLE USER**! `WHERE` filters out `UNKNOWN` -> **0 rows returned!**
  - **Fixes**:
    1. Best & most idiomatic: **`NOT EXISTS`** (handles `NULL` cleanly AND supports semi-join / anti-join optimization in MySQL 8!):
       ```sql
       SELECT u.id, u.email
       FROM users AS u
       WHERE NOT EXISTS (
         SELECT 1 FROM departments AS d WHERE d.manager_id = u.id
       );
       ```
    2. Alternative: `LEFT JOIN departments d ON d.manager_id = u.id WHERE d.manager_id IS NULL` (careful if multiple departments share a manager—with `IS NULL` it's still 1 row per unmatched user, though `NOT EXISTS` expresses intent clearest!).
    3. Or filtering `WHERE manager_id IS NOT NULL` inside `NOT IN` (still inferior to `NOT EXISTS` because future schema edits can reintroduce `NULL` bugs).

- **Bug 2: Implicit String-to-Number Type Coercion (`WHERE varchar_col = 12345`)!**
  - When comparing a `VARCHAR` column (`order_code`) to an integer literal (`12345`), MySQL converts the **STRING COLUMN** to a `DOUBLE` (NOT the integer to a string!)!
  - TWO catastrophic consequences:
    1. **Index Destruction**: Wrapping every row's `order_code` in an implicit numeric conversion makes it non-SARGable -> **FULL TABLE SCAN** on millions of rows!
    2. **Wrong Data Matched**: In MySQL, `'12345-BETA'`, `'12345abc'`, `'00012345'`, and `'12345 '` ALL cast to numeric `12345.0` and **MATCH `= 12345`**!! (And `'abc'` casts to `0`, so `WHERE order_code = 0` matches ALL alphabetic rows—a famous authentication/lookup bypass!)
  - **Fix**: Always match the column's exact string type (`WHERE order_code = '12345'`, and in application code bind as string `PDO::PARAM_STR` / JS `String(...)`, never integer!).

- **Bug 3: `ONLY_FULL_GROUP_BY` Caught a Silent Data-Corruption Bug!**
  - Many developers panic and disable `ONLY_FULL_GROUP_BY`—**TERRIBLE MISTAKE!**
  - In MySQL 5.7 (without `ONLY_FULL_GROUP_BY`), `SELECT customer_id, id, total_cents, MAX(created_at) FROM orders GROUP BY customer_id` did **NOT** return the `id` and `total_cents` belonging to `MAX(created_at)`! It returned `id` and `total_cents` from an **arbitrary random row** mixed with `MAX(created_at)` from a DIFFERENT row! `ONLY_FULL_GROUP_BY` saved them from silently shipping corrupted financial numbers!
  - **Fix**: Keep `ONLY_FULL_GROUP_BY` enabled and use MySQL 8's **`ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY created_at DESC, id DESC)`**!
    - Deterministic tie-breaking via `id DESC` when two orders share the exact same `created_at`!
    - Index `(customer_id, created_at, id)` makes it fast!

2. Final SQL Check:
- Verify all 3 fixed queries are 100% valid MySQL 8.0 / 8.4 syntax with strict `sql_mode` (`ONLY_FULL_GROUP_BY`, `STRICT_TRANS_TABLES`).""",
        answer=r"""Each of these is a classic MySQL pitfall—and in Bug #3, MySQL 8's `ONLY_FULL_GROUP_BY` actually prevented silent data corruption.

---

### 1. `NOT IN` + `NULL` Three-Valued Logic Trap
**Root Cause**: If even a single row in `departments` has `manager_id IS NULL`, `id NOT IN (5, 12, NULL)` evaluates as `id <> 5 AND id <> 12 AND id <> NULL`. Because `id <> NULL` is always `UNKNOWN`, the `WHERE` predicate never evaluates to `TRUE`, returning **0 rows**.

**Fix (`NOT EXISTS` Anti-Join)**:
```sql
SELECT u.id, u.email
FROM users AS u
WHERE NOT EXISTS (
  SELECT 1
  FROM departments AS d
  WHERE d.manager_id = u.id
);
```
*(Ensure an index exists on `departments(manager_id)`.)*

---

### 2. Implicit `VARCHAR`-to-Number Conversion Trap
**Root Cause**: Comparing a `VARCHAR` column to an integer literal forces MySQL to convert **every row's string value** into a floating-point number. This:
1. Destroys B+Tree index usage (forcing a full table scan).
2. Matches unrelated strings whose leading digits equal `12345` (e.g., `'12345-EU'`, `'0012345'`, `'12345xyz'`).

**Fix (Match Column Type Strictly)**:
```sql
SELECT id, order_code, customer_id, total_cents
FROM orders
WHERE order_code = '12345';
```
In application code, always bind string parameters explicitly (e.g., `PDO::PARAM_STR` in PHP or `String(code)` in Node.js).

---

### 3. `ONLY_FULL_GROUP_BY` (Top-1-Per-Group Bug)
**Root Cause**: Never disable `ONLY_FULL_GROUP_BY` to silence this error. In older MySQL versions, selecting non-aggregated columns (`id`, `total_cents`) alongside `MAX(created_at)` silently combined `MAX(created_at)` from one order with `id` and `total_cents` from a completely different, arbitrary order!

**Fix (MySQL 8 `ROW_NUMBER()` Window Function with Deterministic Tie-Breaker)**:
```sql
WITH ranked_orders AS (
  SELECT
    customer_id,
    id,
    total_cents,
    created_at,
    ROW_NUMBER() OVER (
      PARTITION BY customer_id
      ORDER BY created_at DESC, id DESC
    ) AS rn
  FROM orders
)
SELECT customer_id, id, total_cents, created_at
FROM ranked_orders
WHERE rn = 1;
```
*(An index on `orders(customer_id, created_at, id)` allows efficient partition ordering.)*""",
    ),
]
