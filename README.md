# Incremental SQL View Maintenance Engine

*Repository identifier: DeltaForge · Version 1*

DeltaForge maintains a materialized grouped count after each individual insert or delete. The executable supports one parameterized query over two in-memory tables. It uses the Python standard library. SQLite is an independent reference and full recomputation baseline.

This AI-assisted V1 uses synthetic fixtures and generated workloads. The measurements describe a local experiment with one query.

## Run from the repository root

Use Python 3.10+ with SQLite support. Tested on Windows with Python 3.14.2 and SQLite 3.50.4. Substitute `python3` if that is your Python 3 executable.

```sh
python -B deltaforge.py demo
python -B -m unittest -v
python -B deltaforge.py bench
python -B deltaforge.py bench --initial 2000 --updates 100 --keys 400
python -B deltaforge.py bench --initial 2000 --updates 100 --keys 400 --skew
```

The demo prints signed changes and resulting counts for ten events. Each snapshot is checked against SQLite. The benchmark accepts optional flags for seed, initial rows, updates, keys, repeats and skew. See `python deltaforge.py bench --help`.

## Query contract

An order is a pair of product key and amount. A product row is a pair of product key and category. Both fields are signed 64-bit integers. Duplicate rows are permitted in either table. The reference query in `reference.py` uses the column name `value` for the amount or category.

```sql
SELECT p.value, COUNT(*)
FROM orders AS o
JOIN products AS p ON o.product = p.product
WHERE o.value >= ?
GROUP BY p.value
```

The CLI sets the inclusive minimum to 100. In Python, construct `View(minimum)` and pass a `Change(table, product, value, weight)` to `apply`. The table is `orders` or `products`. A weight of +1 inserts one occurrence and -1 removes one. A missing delete raises ValueError before altering state. The return value maps categories to signed count changes. `snapshot()` returns a copy of the current counts.

## Why the algorithm works

Let Q(k) be the number of qualifying orders for product k, and P(k,c) the number of product rows assigning k to category c. The maintained invariant is

**C(c) = sum over k of Q(k) × P(k,c).**

Every qualifying order matches every product row at its key. With two identical qualifying orders and three matching product rows, the group contains six joined rows. Deleting one order removes three. The fixture also includes an order below the threshold and a second category.

- A qualifying order change of weight w adds w × P(k,c) to each category at its key. An order below the threshold affects only the base row store.
- A product change of weight w adds w × Q(k) to its category. This works even when orders arrived first.
- Each event changes one factor at a time. If both tables receive matching inserts, the second event sees the first. This accounts for the cross-term in the two-input join delta.
- Zero counts and empty buckets are removed. The engine retains exact order multiplicities, including filtered rows, to validate deletes.

Expected time for a product change is O(1). A qualifying order change costs O(d) for d distinct matching categories, plus constant lookup overhead. A snapshot costs O(g) for g output groups. The engine stores distinct order pairs, qualifying-key counts, distinct product-category pairs and group counts. It never expands the full join.

## Verification and benchmark

`workload.py` contains the hand-written fixture and the seeded generator. The randomized test checks 32 seeds with 350 events each, varying the filter, key count and skew. It compares every snapshot to SQLite and separately reconstructs the result from the returned deltas. SQLite deletes a single matching row by rowid.

The benchmark uses generated input only. The default seed is 20261229. The generator targets 80% order events and 45% deletes during the update phase, choosing an existing occurrence for each delete. With skew enabled, half of new rows are assigned key zero and the remainder use uniform keys. Categories range from 0 to 15.

Each repeat starts with fresh engines. SQLite has indexes on both tables and uses a single in-memory connection with no per-update commits. Preload timing includes inserting all initial rows and reading the first result. The update interval includes each write and a full mapping of the current result for both engines. SQLite executes the complete query each time. Input generation, engine construction and result comparisons are outside timing. Both runs retain their snapshots for comparison and alternate execution order. The reported ratio divides the median SQLite update interval by the median DeltaForge interval.

See [BENCHMARK.txt](BENCHMARK.txt) for the observed runs. These are local measurements of a specialized incremental algorithm against SQL recomputation at every update. They depend on query shape, data and machine load. Short intervals are particularly sensitive to noise.

## Boundaries and next steps

V1 is a single-writer, fixed-query prototype. It accepts ordered events one at a time. It has no SQL parser, persistent storage, atomic batches, concurrency, NULL, outer joins or arbitrary predicates. The benchmark measures elapsed time and throughput. It does not measure memory or production traffic.

A useful next experiment is a generic incremental hash join that visits matching distinct rows. Compare it against the current per-key summary on identical streams, measuring memory and latency as fan-out grows. Then add an explicit atomic batch contract and test a failed deletion halfway through a batch.
