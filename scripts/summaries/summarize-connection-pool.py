#!/usr/bin/env python3
"""Compares the chunk proxy with two and with sixteen kept-open registry connections at 80 ms"""
import argparse
import re
import sys
from pathlib import Path

import pandas as pd

from result_paths import summary_path, find_benchmarks

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cell_bootstrap import difference_interval, mean_interval, pooled_mean, repetition_groups  # noqa: E402

POOL_SIZES = ["2", "16"]


def newest_cell(prefix, config, image):
    pattern = re.compile(rf"^{re.escape(prefix)}-config{config}-{re.escape(image)}-rtt80ms-rate600mbit-\d{{8}}T\d{{6}}\.csv$")
    matches = sorted(path for path in find_benchmarks(f"{prefix}-config{config}-{image}-rtt80ms-*.csv") if pattern.match(path.name))
    if not matches:
        return None
    return matches[-1]


def phase_groups(frame):
    seed = frame[frame.phase == "seed"].ready_seconds.to_numpy(dtype=float)
    cold = frame[(frame.phase == "scaleout") & (frame.warm == "no")]
    return seed, repetition_groups(cold)


def column_total(frame, column):
    if column not in frame:
        return ""
    return int(pd.to_numeric(frame[column], errors="coerce").fillna(0).sum())


def summarize(image, config, reference_prefix):
    frames = {}
    for size in POOL_SIZES:
        path = newest_cell(f"connection-pool-idle{size}", config, image)
        if path is None:
            return None
        frames[size] = pd.read_csv(path)

    row = {"image": image, "config": config}
    groups = {size: phase_groups(frame) for size, frame in frames.items()}

    for phase_index, phase in enumerate(["seed", "cold"]):
        for size in POOL_SIZES:
            values = groups[size][phase_index]
            low, high = mean_interval(values)
            row[f"{phase}_idle{size}_mean"] = round(pooled_mean(values), 3)
            row[f"{phase}_idle{size}_ci"] = f"{low:.3f}-{high:.3f}"

        estimate, low, high = difference_interval(groups["16"][phase_index], groups["2"][phase_index])
        row[f"{phase}_difference"] = round(estimate, 3)
        row[f"{phase}_difference_ci"] = f"{low:.3f}-{high:.3f}"
        row[f"{phase}_moves"] = "yes" if (low > 0 or high < 0) else "no"

    reference_path = newest_cell(reference_prefix, config, image)
    if reference_path is not None:
        reference_seed, reference_cold = phase_groups(pd.read_csv(reference_path))
        row["seed_reference_mean"] = round(pooled_mean(reference_seed), 3)
        row["cold_reference_mean"] = round(pooled_mean(reference_cold), 3)

    for size, frame in frames.items():
        row[f"retries_idle{size}"] = column_total(frame, "registry_retries")
        row[f"fetch_errors_idle{size}"] = column_total(frame, "registry_fetch_errors")
        row[f"restarts_idle{size}"] = column_total(frame, "restart_count")
        row[f"netem_dropped_idle{size}"] = column_total(frame, "netem_dropped")
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--reference-prefix", default="distance100k")
    parser.add_argument("--output", default=str(summary_path("connection-pool-summary.csv")))
    arguments = parser.parse_args()

    rows = []
    for config in ["2", "4"]:
        for image in ["fn-python-hello", "fn-python-ml"]:
            row = summarize(image, config, arguments.reference_prefix)
            if row is not None:
                rows.append(row)

    if not rows:
        sys.exit("no complete connection-pool cell found")
    table = pd.DataFrame(rows)
    table.to_csv(arguments.output, index=False)
    print(table.to_string(index=False))


if __name__ == "__main__":
    main()
