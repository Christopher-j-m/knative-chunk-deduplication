#!/usr/bin/env python3
"""Compares the overlap of the bytes read at startup with the overlap of the full images"""
import argparse
import json

FIELDS = ["dedup_ratio_bytes", "total_bytes", "unique_bytes", "redundant_bytes"]


def corpus_metrics(path):
    with open(path) as file:
        return json.load(file)["corpus_metrics"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full", default="analysis/results/overlap-workload.json")
    parser.add_argument("--startup", default="analysis/results/overlap-startup-workload.json")
    parser.add_argument("--out", default="analysis/results/startup-vs-full-comparison.json")
    args = parser.parse_args()

    full = corpus_metrics(args.full)
    startup = corpus_metrics(args.startup)

    comparison = {
        "full_image": {field: full[field] for field in FIELDS},
        "startup_only": {field: startup[field] for field in FIELDS},
        "ratio_startup_to_full": startup["dedup_ratio_bytes"] / full["dedup_ratio_bytes"],
        "startup_bytes_fraction": startup["total_bytes"] / full["total_bytes"],
    }

    with open(args.out, "w") as file:
        file.write(json.dumps(comparison, indent=2))

    print(f"Bytes read at startup: {comparison['startup_bytes_fraction'] * 100:.1f} % of the full images")
    print(f"Startup deduplication relative to full images: {comparison['ratio_startup_to_full']:.3f}")
    print(f"Written to {args.out}")


if __name__ == "__main__":
    main()
