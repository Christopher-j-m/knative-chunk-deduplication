#!/usr/bin/env python3
"""Draws the figures of the overlap analysis from its results"""
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator
import numpy as np


def load_results(path: str) -> dict:
    with open(path) as f:
        return json.load(f)


def plot_coverage_curves(results: dict, output_dir: Path):
    scenarios = results.get("coverage_scenarios", [])
    if not scenarios:
        return

    fig, ax = plt.subplots(figsize=(6.5, 3.5))
    colors = plt.cm.tab10(np.linspace(0, 1, len(scenarios)))

    for i, scenario in enumerate(scenarios):
        curve = scenario["curve"]
        indices = list(range(len(curve)))
        byte_rates = [p["potential_hit_rate_bytes"] * 100 for p in curve]
        ax.plot(indices, byte_rates, marker="o", color=colors[i],
                label=scenario["name"], linewidth=1.5, markersize=3)

    ax.set_ylabel("Ideal byte hit rate (%)")
    ax.set_xlabel("Image index (order of arrival)")
    ax.set_ylim(0, 100)
    ax.xaxis.set_major_locator(MaxNLocator(integer=True))
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=3, frameon=False, fontsize="small")
    ax.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig(output_dir / "coverage_curves_scenarios.pdf", dpi=300)
    plt.close()


def main():
    if len(sys.argv) < 2:
        print("Usage: visualize.py <overlap-results.json> [output-dir]")
        sys.exit(1)

    results = load_results(sys.argv[1])
    output_dir = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("analysis/results/figures")
    output_dir.mkdir(parents=True, exist_ok=True)

    plot_coverage_curves(results, output_dir)

    print(f"Figures saved to {output_dir}/")


if __name__ == "__main__":
    main()
