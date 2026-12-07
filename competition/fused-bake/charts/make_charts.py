"""Draw the writeup's two figures from the kit reports, with matplotlib: the pipeline before and after, and the
speedup of the three kit runs. PNGs carry no text metadata (no Software or date chunk).

    python competition/fused-bake/charts/make_charts.py
"""

import math
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

HERE = Path(__file__).resolve().parent
RESULTS = HERE.parent / "kit-results"
SURFACE, INK, INK2, BLUE, GRID = "#ffffff", "#191919", "#666666", "#257de0", "#e5e5e5"
RUNS = [
    ("2026-12-07-b200-final", "B200 node, head 8bd8d47e\n(reported)"),
    ("2026-12-04-b200-final", "B200 node, head 504b643a\n(4 Dec, another node)"),
    ("2026-12-04-h100-087f7290", "H100 node, head 087f7290\n(before the first review fixes)"),
]
NO_METADATA = {"Software": None}
KEEP_CHUNKS = {b"IHDR", b"PLTE", b"tRNS", b"IDAT", b"IEND"}

plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 11,
        "text.color": INK,
        "axes.labelcolor": INK2,
        "xtick.color": INK2,
        "ytick.color": INK2,
        "svg.hashsalt": "fixed",
    }
)


def kit_row(run: str) -> tuple[float, float, float]:
    """(base rows/s, head rows/s, speedup) from the run's compare.py report."""
    line = next(ln for ln in (RESULTS / run / "report.txt").read_text().splitlines() if ln.startswith("whole sample"))
    base, head, speedup = re.findall(r"[\d,]+\.\d+", line)[:3]
    return float(base.replace(",", "")), float(head.replace(",", "")), float(speedup)


def bar_chart(path: Path) -> None:
    rows = [kit_row(run) for run, _ in RUNS]
    fig, ax = plt.subplots(figsize=(8, 4.6), dpi=200, facecolor=SURFACE)
    xs = range(len(rows))
    ax.bar(xs, [r[2] for r in rows], width=0.5, color=BLUE, edgecolor=SURFACE, linewidth=2, zorder=3)
    ax.axhline(1.0, color=INK2, linewidth=1, linestyle=(0, (4, 3)), zorder=2)
    ax.text(0.5, 1.03, "base = 1.0x", color=INK2, fontsize=9, ha="center", va="bottom")
    for x, (base, head, speedup) in zip(xs, rows, strict=True):
        ax.text(
            x,
            speedup + 0.05,
            f"{math.floor(speedup * 100) / 100:.2f}x",
            ha="center",
            va="bottom",
            fontsize=13,
            fontweight="bold",
        )
        ax.text(
            x,
            0.08,
            f"{base:,.0f} -> {head:,.0f}\nrows/s",
            ha="center",
            va="bottom",
            fontsize=8.5,
            color=SURFACE,
            zorder=4,
        )
    ax.set_xticks(list(xs), [label for _, label in RUNS], fontsize=9)
    ax.set_ylim(0, 2.5)
    ax.set_ylabel("speedup over base (whole sample)")
    ax.yaxis.grid(True, color=GRID, linewidth=1, zorder=0)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(axis="y", length=0)
    ax.set_title(
        "gpt-oss-20b-data-processing-cpu16: kit runs, 3 repeats per side, GPU idle", loc="left", fontsize=12, pad=14
    )
    fig.text(
        0.01,
        0.01,
        "compare.py run vs base 2e91de0e (Halo 1.3.0 images); all four CPU checks passed in every run; gains cut, not rounded",
        fontsize=8,
        color=INK2,
    )
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(path, facecolor=SURFACE, metadata=NO_METADATA)
    plt.close(fig)


def box(ax, x, y, w, h, text, fill, ink=INK, weight="normal"):
    ax.add_patch(
        FancyBboxPatch(
            (x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08", linewidth=1.2, edgecolor=INK2, facecolor=fill
        )
    )
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=9.5, color=ink, fontweight=weight)


def arrow(ax, x0, x1, y):
    ax.add_patch(FancyArrowPatch((x0, y), (x1, y), arrowstyle="-|>", mutation_scale=12, color=INK2, linewidth=1.2))


def pipeline_diagram(path: Path) -> None:
    fig, ax = plt.subplots(figsize=(11, 4.4), dpi=200, facecolor=SURFACE)
    ax.set_xlim(0, 11)
    ax.set_ylim(0, 4.4)
    ax.axis("off")
    h, w = 0.9, 1.55
    light, mid = "#f2f2f2", "#cce3fd"

    ax.text(0.1, 4.05, "Before: two passes", fontsize=12, fontweight="bold")
    y = 2.75
    steps = [
        ("text rows\n(loaded parquet)", light),
        ("map 1:\ntokenize", light),
        ("token dataset\nwritten, read back", light),
        ("map 2:\npack", light),
        ("packed\ndataset", light),
    ]
    xs = [0.1 + i * 2.2 for i in range(len(steps))]
    for x, (label, fill) in zip(xs, steps, strict=True):
        box(ax, x, y, w, h, label, fill)
    for x in xs[:-1]:
        arrow(ax, x + w + 0.03, x + 2.2 - 0.03, y + h / 2)

    ax.text(0.1, 1.75, "After: one pass", fontsize=12, fontweight="bold")
    y = 0.45
    box(ax, xs[0], y, w, h, "text rows\n(loaded parquet)", light)
    box(
        ax,
        xs[1],
        y,
        w + 2.2 + w - 0.95,
        h,
        "forked workers, one 1,000-row batch each:\nbatched encode + EOS + TRL pack",
        mid,
        weight="bold",
    )
    box(ax, xs[3] + 0.65, y, w - 0.65, h, "stream\nin order", light)
    box(ax, xs[4], y, w, h, "packed\nArrow file", light)
    arrow(ax, xs[0] + w + 0.03, xs[1] - 0.03, y + h / 2)
    arrow(ax, xs[1] + w + 2.2 + w - 0.95 + 0.03, xs[3] + 0.65 - 0.03, y + h / 2)
    arrow(ax, xs[3] + w + 0.03, xs[4] - 0.03, y + h / 2)
    ax.text(
        0.1,
        0.05,
        "Same packed rows; when resolve_one_pass_pack_refusal names a reason, Halo keeps the two passes.",
        fontsize=8.5,
        color=INK2,
    )
    fig.savefig(path, facecolor=SURFACE, metadata=NO_METADATA, bbox_inches="tight", pad_inches=0.15)
    plt.close(fig)


def strip_png(path: Path) -> None:
    """Keep only the chunks that draw the image: no text, time, or pixel-density chunk."""
    data = path.read_bytes()
    out, i = [data[:8]], 8
    while i < len(data):
        size = int.from_bytes(data[i : i + 4], "big")
        chunk = data[i : i + 12 + size]
        if chunk[4:8] in KEEP_CHUNKS:
            out.append(chunk)
        i += 12 + size
    path.write_bytes(b"".join(out))


if __name__ == "__main__":
    bar_chart(HERE / "speedup-kit-runs.png")
    pipeline_diagram(HERE / "pipeline-before-after.png")
    for png in HERE.glob("*.png"):
        strip_png(png)
