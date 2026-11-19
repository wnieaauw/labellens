"""Figures for the Week 6 write-up, from the run of 2026-11-10 (labellens/results/runs.jsonl).

    python make_figures.py        # writes fig_groups.pdf and fig_runs.pdf next to this file
"""
import json
import os
import statistics as st
from collections import defaultdict

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Patch, Rectangle  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
RUNS = os.path.join(HERE, "..", "labellens", "results", "runs.jsonl")

# Reference categorical palette (validated: scripts/validate_palette.js, light mode), text and chrome tokens.
BLUE, ORANGE = "#2a78d6", "#eb6834"
INK, INK2, MUTED, GRID = "#0b0b0b", "#52514e", "#8a8984", "#e4e3df"
PASS_FILL, FAIL_FILL = "#e9e8e4", "#d03b3b"   # neutral pass, status "critical" for a fail (with a ✗ glyph)

plt.rcParams.update({
    "font.family": "sans-serif", "font.sans-serif": ["Helvetica", "Arial", "DejaVu Sans"],
    "font.size": 7.5, "axes.edgecolor": GRID, "axes.labelcolor": INK2, "xtick.color": INK2,
    "ytick.color": INK2, "axes.linewidth": 0.8, "pdf.fonttype": 42,
})

rows = [json.loads(line) for line in open(RUNS, encoding="utf-8") if line.strip()]
agent = [r for r in rows if r["system"] == "agent"]
base = [r for r in rows if r["system"] == "baseline"]


def style(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.tick_params(length=0)
    ax.grid(axis="y", color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)


# ---------------------------------------------------------------- accuracy by task group
groups = [("ordinary", "Ordinary (20)"), ("traces", "Allergen only in traces (10)"), ("edge", "Edge cases (5)"),
          ("missing", "Unanswerable (5)"), ("multi", "Multi-turn (10)")]
fig, ax = plt.subplots(figsize=(3.33, 1.85))
h, gap = 0.32, 0.04
for i, (g, _) in enumerate(groups):
    y = len(groups) - 1 - i
    a = 100 * st.mean(r["pass"] for r in agent if r["group"] == g)
    b = 100 * st.mean(r["pass"] for r in base if r["group"] == g)
    ax.barh(y + h / 2 + gap / 2, a, h, color=BLUE, linewidth=0)
    ax.barh(y - h / 2 - gap / 2, b, h, color=ORANGE, linewidth=0)
ax.set_yticks(range(len(groups)), [lab for _, lab in reversed(groups)])
ax.set_xlim(0, 100)
ax.set_xticks([0, 25, 50, 75, 100], ["0", "25", "50", "75", "100"])
ax.set_xlabel("pass rate (%)", color=INK2, labelpad=2)
for sp in ("top", "right", "left"):
    ax.spines[sp].set_visible(False)
ax.tick_params(length=0)
ax.grid(axis="x", color=GRID, linewidth=0.6)
ax.set_axisbelow(True)
fig.tight_layout(pad=0.3, rect=(0, 0, 1, 0.9))
fig.legend(handles=[Patch(color=BLUE, label="Agent (150 runs)"), Patch(color=ORANGE, label="Baseline script (50 runs)")],
           loc="upper left", bbox_to_anchor=(0.01, 1.0), ncol=2, frameon=False, handlelength=1, handleheight=0.8,
           labelcolor=INK, columnspacing=1.2)
fig.savefig(os.path.join(HERE, "fig_groups.pdf"))

# ---------------------------------------------------------------- run-by-run outcome grid
order = sorted({r["id"] for r in rows}, key=lambda t: int(t[1:]))   # t01..t50, the order of tasks.jsonl
outcome = defaultdict(dict)
for r in agent:
    outcome[r["id"]][r["run"]] = r["pass"]


def cross(ax, x, y, size, **kw):
    ax.plot([x - size, x + size], [y - size, y + size], solid_capstyle="round", **kw)
    ax.plot([x - size, x + size], [y + size, y - size], solid_capstyle="round", **kw)


fig, ax = plt.subplots(figsize=(3.33, 1.55))
pad, per_block = 0.12, 25
blocks = [order[:per_block], order[per_block:]]
for b, ids in enumerate(blocks):
    top = 3 - b * 4.6                       # block 0 rows at y 2..0, block 1 rows at y -2.6..-4.6
    for x, tid in enumerate(ids):
        for run in (1, 2, 3):
            ok = outcome[tid][run]
            y = top - run
            ax.add_patch(Rectangle((x + pad / 2, y + pad / 2), 1 - pad, 1 - pad, linewidth=0,
                                   color=PASS_FILL if ok else FAIL_FILL))
            if not ok:
                cross(ax, x + 0.5, y + 0.5, 0.22, color="white", linewidth=0.9)
        if not all(outcome[tid][k] for k in (1, 2, 3)):
            ax.text(x + 0.5, top - 3.15, tid, ha="center", va="top", color=INK, fontsize=6)
    ax.text(0.5, top - 3.15, ids[0], ha="center", va="top", color=MUTED, fontsize=6)
    ax.text(len(ids) - 0.5, top - 3.15, ids[-1], ha="center", va="top", color=MUTED, fontsize=6)
    for run in (1, 2, 3):
        ax.text(-0.4, top - run + 0.5, f"run {run}", ha="right", va="center", color=INK2, fontsize=6)
ax.set_xlim(-3.2, per_block)
ax.set_ylim(-4.6 - 0.9, 3.9)
ax.set_xticks([]); ax.set_yticks([])
for sp in ax.spines.values():
    sp.set_visible(False)
# legend: a grey swatch for pass, a red swatch with a white cross for fail (never colour alone)
lx, ly = per_block - 8.5, 3.15
ax.add_patch(Rectangle((lx, ly), 0.8, 0.6, color=PASS_FILL, linewidth=0, clip_on=False))
ax.text(lx + 1.1, ly + 0.3, "pass", va="center", color=INK, fontsize=6.5)
ax.add_patch(Rectangle((lx + 4.3, ly), 0.8, 0.6, color=FAIL_FILL, linewidth=0, clip_on=False))
cross(ax, lx + 4.7, ly + 0.3, 0.2, color="white", linewidth=0.9, clip_on=False)
ax.text(lx + 5.4, ly + 0.3, "fail", va="center", color=INK, fontsize=6.5)
fig.tight_layout(pad=0.15)
fig.savefig(os.path.join(HERE, "fig_runs.pdf"))
print("wrote fig_groups.pdf, fig_runs.pdf")
