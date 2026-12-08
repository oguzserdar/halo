"""Base vs trained, tasks passed per seed, from results/rescore.py's JSON: official and dev, or official only.
    python3 charts/make_chart.py <rescore.json> <out.png> [--official-only]   (needs matplotlib)"""
import json
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

runs = json.load(open(sys.argv[1]))["runs"]
BASE, OURS, INK, MUTED, GRID = "#9aa0a6", "#2f6fb0", "#1f1f1f", "#5f6368", "#e6e6e6"
only = "--official-only" in sys.argv
PANELS = [("official", 200, "scored after the model was chosen"), ("dev", 213, "used to choose the model")][: 1 if only else 2]
fig, axes = plt.subplots(1, len(PANELS), figsize=(5.6 if only else 9.6, 4.4), dpi=200, squeeze=False)
axes = axes[0]
for ax, (split, total, note) in zip(axes, PANELS):
    seeds = (1234, 2234, 3234)
    b = [runs[f"base-{split}-s{s}"]["pass"] for s in seeds]
    o = [runs[f"v3full158-{split}-s{s}"]["pass"] for s in seeds]
    x = range(len(seeds)); w = 0.36
    for xs, vals, col, lab in (([i - w / 2 - 0.01 for i in x], b, BASE, "base"), ([i + w / 2 + 0.01 for i in x], o, OURS, "trained")):
        bars = ax.bar(xs, vals, w, color=col, label=lab, zorder=2)
        for r, v in zip(bars, vals):
            ax.text(r.get_x() + r.get_width() / 2, v + 1.2, str(v), ha="center", va="bottom", fontsize=9, color=INK)
    ax.set_xticks(list(x), [f"seed {s}" for s in seeds], color=MUTED, fontsize=9)
    top = max(b + o)
    ax.set_ylim(0, top * 1.18)
    ax.set_title(f"{split}, {total} tasks ({note})", fontsize=10, color=INK, loc="left")
    ax.yaxis.grid(True, color=GRID, zorder=0); ax.set_axisbelow(True)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(GRID); ax.tick_params(axis="y", colors=MUTED, labelsize=8, length=0)
axes[0].set_ylabel("tasks passed", color=MUTED, fontsize=9)
handles, labels = axes[0].get_legend_handles_labels()
fig.legend(handles, labels, frameon=False, fontsize=9, loc="upper right", ncol=2, bbox_to_anchor=(0.99, 0.87 if only else 0.93))
fig.suptitle("Nemotron 3.5 Lightning, held-out Verilog circuit families:\nbase vs LoRA SFT on its own passing traces" if only else
             "Nemotron 3.5 Lightning on held-out Verilog circuit families: base vs LoRA SFT on its own passing traces",
             fontsize=10.5, color=INK, x=0.01, ha="left")
fig.tight_layout(rect=(0, 0, 1, 0.86 if only else 0.88))
fig.savefig(sys.argv[2], facecolor="white")
