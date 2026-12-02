"""Creates the figures (pdf) for the evaluation sections"""

import os
import re
import sys

import matplotlib
import matplotlib.ticker
from matplotlib.lines import Line2D
import matplotlib.pyplot as plt
import pandas as pd

matplotlib.use("Agg")

OUT = os.path.dirname(os.path.abspath(__file__))

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../scripts/summaries"))
from result_paths import summary_path, find_benchmarks  # noqa: E402

CONFIG_COLORS = {
    1: "#0072b2",
    2: "#e69f00",
    3: "#56b4e9",
    4: "#009e73",
    "2s": "#cc79a7",
}
CONFIG_LABELS = {
    1: "Eager pulling",
    2: "Proxy without cache",
    3: "Dragonfly",
    4: "Our cache",
    "2s": "Plain Nydus",
}

plt.rcParams.update({
    "font.size": 9,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "axes.grid.axis": "y",
    "grid.color": "#dddddd",
    "grid.linewidth": 0.6,
    "axes.axisbelow": True,
    "legend.frameon": False,
})


DISTANCE_PREFIX = "distance100k"
DEFAULTS_PREFIX = "plain-defaults-distance100k"
POOL_PREFIX = "distance-pool"
DISTANCE_RTTS = [0, 10, 25, 50, 80, 100]

MEASUREMENT_FILE = re.compile(r"-\d{8}T\d{6}\.csv$")


def newest_measurement(pattern):
    files = sorted(path for path in [str(path) for path in find_benchmarks(pattern)]
                   if MEASUREMENT_FILE.search(path))
    if not files:
        return None
    return pd.read_csv(files[-1])


def distance_stats(frame, warm):
    values = frame[(frame["phase"] == "scaleout") & (frame["warm"] == warm)]["ready_seconds"]
    return values.median(), values.min(), values.max()


def distance_series(image):
    sources = [
        (CONFIG_LABELS[1], CONFIG_COLORS[1], "-", "o", "{prefix}-config1-{image}-rtt{rtt}ms-rate600mbit-*.csv"),
        (CONFIG_LABELS[2], CONFIG_COLORS[2], "-", "o",
         POOL_PREFIX + "-config2-{image}-rtt{rtt}ms-rate600mbit-*.csv"),
        ("Plain Nydus, prefetch off", CONFIG_COLORS["2s"], "-", "o",
         DEFAULTS_PREFIX + "-config2s-{image}-nydus-zstd-prefetchoff-rtt{rtt}ms-rate600mbit-*.csv"),
        ("Plain Nydus defaults", CONFIG_COLORS["2s"], "--", "^",
         DEFAULTS_PREFIX + "-config2s-{image}-nydus-zstd-prefetchall-rtt{rtt}ms-rate600mbit-*.csv"),
        (CONFIG_LABELS[4], CONFIG_COLORS[4], "-", "o", "{prefix}-config4-{image}-rtt{rtt}ms-rate600mbit-*.csv"),
    ]
    series = []
    for label, color, style, marker, pattern in sources:
        xs, medians, lows, highs = [], [], [], []
        for rtt in DISTANCE_RTTS:
            frame = newest_measurement(pattern.format(prefix=DISTANCE_PREFIX, image=image, rtt=rtt))
            if frame is None:
                continue
            median, low, high = distance_stats(frame, "no")
            xs.append(rtt)
            medians.append(median)
            lows.append(low)
            highs.append(high)
        if xs:
            series.append((label, color, style, marker, xs, medians, lows, highs))
    return series


def distance_figure():
    panels = [("fn-python-hello", "python-hello (197 MB)"),
              ("fn-python-ml", "python-ml (546 MB)")]

    fig, axes = plt.subplots(1, 2, figsize=(5.9, 3.2), sharey=True)
    for ax, (image, title) in zip(axes, panels):
        for label, color, style, marker, xs, medians, lows, highs in distance_series(image):
            ax.fill_between(xs, lows, highs, color=color, alpha=0.15, linewidth=0)
            ax.plot(xs, medians, color=color, linestyle=style, marker=marker,
                    markersize=3.5, linewidth=1.6,
                    label=label if image == panels[0][0] else None)
        ax.set_yscale("log")
        ax.set_yticks([2, 3, 5, 10, 20, 50])
        ax.get_yaxis().set_major_formatter(matplotlib.ticker.ScalarFormatter())
        ax.get_yaxis().set_minor_formatter(matplotlib.ticker.NullFormatter())
        ax.set_title(title, fontsize=9)
        ax.set_xlabel("Emulated registry RTT (ms)")
        ax.set_xticks(DISTANCE_RTTS)
    axes[0].set_ylabel("Scale-out cold start (s)")

    fig.legend(loc="upper center", ncol=2, fontsize=7.5, bbox_to_anchor=(0.5, 1.0))
    fig.tight_layout(rect=(0, 0, 1, 0.84))
    fig.savefig(os.path.join(OUT, "eval_distance.pdf"), bbox_inches="tight")
    plt.close(fig)


def bandwidth_figure():
    summary = pd.read_csv(summary_path("bandwidth-summary.csv"))
    summary = summary[summary["probe_period_s"] == 1]

    images = [("fn-python-hello", "python-hello", "-"),
              ("fn-java-springboot", "springboot", "--"),
              ("fn-pytorch-cpu", "pytorch-cpu", ":")]

    fig, (ax_rate, ax_rtt) = plt.subplots(1, 2, figsize=(5.9, 2.9))

    for image, image_label, style in images:
        cells = summary[(summary["image"] == image) & (summary["experiment"] == "bandwidth-one-pod")]
        for config in (1, 4):
            rows = cells[cells["config"] == config].sort_values("rate_mbit")
            if rows.empty:
                continue
            xs = list(rows["rate_mbit"])
            ys = list(rows["cold_fast_s"])
            if len(xs) < 3:
                ax_rate.plot(xs, ys, linestyle="none", marker="o", markersize=4.5,
                             color=CONFIG_COLORS[config])
            else:
                ax_rate.plot(xs, ys, linestyle=style, marker="o", markersize=3.5,
                             linewidth=1.6, color=CONFIG_COLORS[config])

    ax_rate.set_xscale("log")
    ax_rate.set_xlabel("Registry rate (Mbit/s)")
    ax_rate.set_ylabel("Cold start (s)")

    for image, image_label, style in images:
        for config in (1, 4):
            experiments = ["distance-eager"] if config == 1 else ["distance", "distance-repeat"]
            two_pod = summary[(summary["image"] == image) & (summary["config"] == config)
                              & (summary["experiment"].isin(experiments)) & (summary["rate_mbit"] == 600)]
            if two_pod.empty:
                continue
            two_pod = two_pod.sort_values("rtt_ms")
            xs = list(two_pod["rtt_ms"])
            ys = list(two_pod["cold_fast_s"])
            if len(xs) < 3:
                ax_rtt.plot(xs, ys, linestyle="none", marker="o", markersize=4.5,
                            color=CONFIG_COLORS[config])
            else:
                ax_rtt.plot(xs, ys, linestyle=style, marker="o", markersize=3.5,
                            linewidth=1.6, color=CONFIG_COLORS[config])

    ax_rtt.set_xlabel("Registry round trip (ms)")
    ax_rtt.set_ylabel("Cold start (s)")

    config_handles = [Line2D([0], [0], color=CONFIG_COLORS[c], linewidth=1.8,
                             label=CONFIG_LABELS[c]) for c in (1, 4)]
    image_handles = [Line2D([0], [0], color="#333333", linestyle=style, linewidth=1.4,
                            label=image_label) for _, image_label, style in images]
    fig.legend(handles=config_handles + image_handles, loc="upper center",
              ncol=3, fontsize=7.5, bbox_to_anchor=(0.5, 1.0))
    fig.tight_layout(rect=(0, 0, 1, 0.82))
    fig.savefig(os.path.join(OUT, "eval_bandwidth.pdf"), bbox_inches="tight")
    plt.close(fig)


def floor_decomposition():
    summary = pd.read_csv(summary_path("bandwidth-summary.csv"))
    clean = summary[(summary["probe_period_s"] == 1) & (summary["experiment"] == "bandwidth-one-pod")]

    bands = [("app_init_s", "Application init", "#666666"),
             ("fetch_s", "Cluster-cache fetch", "#009e73"),
             ("transfer_s", "Registry transfer", "#0072b2")]

    bar_labels = {1: "Eager", 4: "Our cache"}

    positions, labels, stacks, spreads = [], [], [], []
    image_centers, image_names = [], []
    for image in ["fn-python-hello", "fn-java-springboot", "fn-pytorch-cpu"]:
        cells = clean[clean["image"] == image]
        if cells.empty:
            continue
        rate = int(cells["rate_mbit"].max())

        group_start = len(image_names) * 2.5
        image_centers.append(group_start + 0.5)
        image_names.append(image)
        for offset, config in enumerate((1, 4)):
            row = cells[(cells["config"] == config) & (cells["rate_mbit"] == rate)]
            if row.empty:
                continue
            positions.append(group_start + offset)
            labels.append(bar_labels[config])
            stacks.append([max(0.0, float(row[column].iloc[0])) for column, _, _ in bands])
            spread = row["contention_s"].iloc[0]
            spreads.append(float(spread) if pd.notna(spread) else 0.0)

    fig, ax = plt.subplots(figsize=(6.6, 3.4))
    bottoms = [0.0] * len(stacks)
    for index, (_, band_label, color) in enumerate(bands):
        heights = [stack[index] for stack in stacks]
        ax.bar(positions, heights, bottom=bottoms, color=color, label=band_label, width=0.8,
               zorder=2)
        bottoms = [bottom + height for bottom, height in zip(bottoms, heights)]

    ax.errorbar(positions, bottoms, yerr=spreads, fmt="none", ecolor="#e69f00",
                elinewidth=1.3, capsize=3, zorder=3,
                label="Spread between pods")

    ax.set_ylabel("Cold start (s)")
    ax.set_xticks(positions)
    ax.set_xticklabels(labels, fontsize=10)

    for center, name in zip(image_centers, image_names):
        ax.annotate(name, xy=(center, 0), xycoords=("data", "axes fraction"),
                    xytext=(0, -30), textcoords="offset points",
                    ha="center", va="top", fontsize=10)

    ax.legend(fontsize=9, ncol=1, loc="upper left", frameon=False)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "eval_floor_decomposition.pdf"), bbox_inches="tight")
    plt.close(fig)


def main():
    distance_figure()
    bandwidth_figure()
    floor_decomposition()
    print("figures written to", OUT)


if __name__ == "__main__":
    main()
