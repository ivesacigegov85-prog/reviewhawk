"""Compare two trusted source trees on the same synthetic patches, without network I/O."""

import argparse
import csv
import gc
import importlib
import importlib.util
import json
import statistics
import sys
import time
import tracemalloc
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKLOADS = [
    ("large diff", 20, 1000, "result = normalize(item.id, item.value)"),
    ("many files", 500, 20, "result = normalize(item.id, item.value)"),
    ("many findings", 10, 500, "print(item.id)"),
]


def load_engine(root, name):
    """Import each checkout as a separate package so the runs can alternate."""
    source = root / "reviewhawk" / "__init__.py"
    spec = importlib.util.spec_from_file_location(name, source)
    package = importlib.util.module_from_spec(spec)
    sys.modules[name] = package
    spec.loader.exec_module(package)
    return importlib.import_module(f"{name}.engine").analyze


def make_patch(files, edits, line):
    changes = "-value = 42\n" * edits + f"+{line}\n" * edits
    return "".join(
        f"diff --git a/src/f{i}.py b/src/f{i}.py\n--- a/src/f{i}.py\n+++ b/src/f{i}.py\n"
        f"@@ -1,{edits} +1,{edits} @@\n{changes}"
        for i in range(files)
    )


def review(engine, patch):
    result = engine(patch, no_ai=True)
    return result.render("markdown"), result.render("json")


def compare(engines, patch, rounds):
    # Reject discrepancies in the shared review fields before timing either version.
    reports = [json.loads(review(engine, patch)[1]) for engine in engines]
    for report in reports:
        report["risk"].pop("per_file", None)  # Added in 0.2.0.
    if reports[0] != reports[1]:
        raise ValueError("Review results differ. Inspect the change before comparing times.")

    samples = [[], []]
    for iteration in range(rounds):
        for index in (0, 1) if iteration % 2 == 0 else (1, 0):
            gc.collect()
            start = time.perf_counter()
            review(engines[index], patch)
            samples[index].append(1000 * (time.perf_counter() - start))

    for engine, times in zip(engines, samples, strict=True):
        gc.collect()
        tracemalloc.start()
        review(engine, patch)
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        yield round(statistics.median(times), 2), round(peak / 1024, 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "baseline", type=Path, help="Trusted checkout containing reviewhawk/engine.py"
    )
    parser.add_argument("--rounds", type=int, default=9)
    args = parser.parse_args()
    if args.rounds < 1:
        parser.error("rounds must be positive")
    engines = [load_engine(args.baseline, "baseline"), load_engine(ROOT, "candidate")]
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(
        ["workload", "changed_lines", "before_ms", "after_ms", "before_peak_KiB", "after_peak_KiB"]
    )
    for label, files, edits, line in WORKLOADS:
        before, after = compare(engines, make_patch(files, edits, line), args.rounds)
        writer.writerow([label, 2 * files * edits, before[0], after[0], before[1], after[1]])
        sys.stdout.flush()


if __name__ == "__main__":
    main()
