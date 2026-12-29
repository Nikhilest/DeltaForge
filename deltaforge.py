"""Run a checked example or a reproducible, in-memory benchmark."""
import argparse
import platform
import sqlite3
from contextlib import closing
from statistics import median
from time import perf_counter_ns

from engine import View
from reference import Reference
from workload import FIXTURE, workload


def demo():
    view = View(100)
    with closing(Reference(100)) as oracle:
        for step, event in enumerate(FIXTURE, 1):
            delta = view.apply(event)
            oracle.apply(event)
            result = view.snapshot()
            if result != oracle.snapshot():
                raise RuntimeError(f"SQLite mismatch at step {step}")
            print(f"{step:2} {event.table:8} ({event.product}, {event.value:3}) "
                  f"{event.weight:+}  delta={delta}  counts={result}")
    print("All fixture snapshots match SQLite.")


def measure(engine, initial, updates):
    start = perf_counter_ns()
    for event in initial:
        engine.apply(event)
    first = engine.snapshot()
    loaded = perf_counter_ns()
    results = []
    for event in updates:
        engine.apply(event)
        results.append(engine.snapshot())
    finished = perf_counter_ns()
    return (loaded - start) / 1e6, (finished - loaded) / 1e6, [first, *results]


def benchmark(args):
    initial, updates = workload(args.seed, args.initial, args.updates, args.keys, args.skew)
    print(f"Python {platform.python_version()} | SQLite {sqlite3.sqlite_version} | {platform.system()}")
    print(f"seed={args.seed} initial={args.initial} updates={args.updates} keys={args.keys} "
          f"skew={args.skew} repeats={args.repeats} minimum=100")
    for table in ("orders", "products"):
        inserts = sum(e.table == table and e.weight == 1 for e in updates)
        deletes = sum(e.table == table and e.weight == -1 for e in updates)
        print(f"{table}: {inserts} inserts, {deletes} deletes")
    timings = {"DeltaForge": [], "SQLite": []}
    for repeat in range(args.repeats):
        with closing(Reference(100)) as oracle:
            engines = [("DeltaForge", View(100)), ("SQLite", oracle)]
            if repeat % 2:
                engines.reverse()
            traces = {}
            for name, engine in engines:
                load_ms, update_ms, traces[name] = measure(engine, initial, updates)
                timings[name].append((load_ms, update_ms))
            for step, (actual, expected) in enumerate(zip(traces["DeltaForge"], traces["SQLite"], strict=True)):
                if actual != expected:
                    raise RuntimeError(f"SQLite mismatch at step {step}: {actual} != {expected}")
    print(f"Verified {(args.updates + 1) * args.repeats} matching snapshots including preloads.")
    medians = {}
    for name, samples in timings.items():
        load_ms = median(pair[0] for pair in samples)
        elapsed = median(pair[1] for pair in samples)
        medians[name] = elapsed
        print(f"{name}: median preload {load_ms:.3f} ms | updates + snapshots {elapsed:.3f} ms "
              f"| {args.updates * 1000 / elapsed:,.0f} updates/s")
    print(f"SQLite / DeltaForge median update time: {medians['SQLite'] / medians['DeltaForge']:.2f}x")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True)
    commands.add_parser("demo").set_defaults(run=lambda args: demo())
    bench = commands.add_parser("bench")
    bench.set_defaults(run=benchmark)
    for name, default in (("seed", 20261229), ("initial", 10000), ("updates", 300),
                          ("keys", 2000), ("repeats", 3)):
        bench.add_argument("--" + name, type=int, default=default)
    bench.add_argument("--skew", action="store_true")
    args = parser.parse_args()
    if args.run is benchmark and (args.initial < 0 or min(args.updates, args.keys, args.repeats) < 1):
        parser.error("initial must be nonnegative and updates, keys and repeats must be positive")
    args.run(args)


if __name__ == "__main__":
    main()
