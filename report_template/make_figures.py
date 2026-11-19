"""Figures for the final report, from run 3 (labellens/results/run3, regraded).

    python make_figures.py        # writes fig_groups.pdf and fig_cost.pdf next to this file
"""
import json
import os
import statistics as st

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
RUN = os.path.join(HERE, "..", "labellens", "results", "run3")

# Reference categorical palette in its fixed order (validated light mode: all hard checks pass;
# slots 3-4 are below 3:1 on white, so every chart here prints its values or names next to the marks).
SYSTEMS = [("D", "D (ours)", "#2a78d6", "o"), ("C", "C (no verifier)", "#eb6834", "s"),
           ("N", "N (LLM only)", "#1baf7a", "^"), ("script", "Script", "#eda100", "D")]
INK, INK2, MUTED, GRID = "#0b0b0b", "#52514e", "#8a8984", "#e4e3df"

plt.rcParams.update({
    "font.family": "sans-serif", "font.sans-serif": ["Helvetica", "Arial", "DejaVu Sans"],
    "font.size": 7.5, "axes.edgecolor": GRID, "axes.labelcolor": INK2, "xtick.color": INK2,
    "ytick.color": INK2, "axes.linewidth": 0.8, "pdf.fonttype": 42,
})


def load(name):
    with open(os.path.join(RUN, name, "runs.jsonl"), encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


rows = {"script": [r for r in load("D") if r["system"] == "baseline"]}
for v in "DCN":
    rows[v] = [r for r in load(v) if r["system"] == "agent"]

# ---------------------------------------------------------------- pass^1 by task group
GROUPS = [("ordinary", "Ordinary", 60), ("traces", "Allergen only in traces", 25), ("edge", "Edge: missing data", 15),
          ("missing", "Not in OFF / no barcode", 15), ("multi", "Multi-turn", 35), ("additives", "Additive questions", 15),
          ("alternatives", "Alternatives", 15), ("photo", "Barcode photos", 10), ("label", "Label photos", 10)]
rate = {k: {g: 100 * st.mean(r["pass"] for r in rs if r["group"] == g) for g, _, _ in GROUPS} for k, rs in rows.items()}

fig = plt.figure(figsize=(7.0, 2.15))
ax = fig.add_axes((0.20, 0.17, 0.50, 0.68))
tab = fig.add_axes((0.72, 0.17, 0.27, 0.68))
n = len(GROUPS)
for i, (g, label, size) in enumerate(GROUPS):
    y = n - 1 - i
    ax.plot([0, 100], [y, y], color=GRID, linewidth=0.6, zorder=0)
    for k, _, color, marker in reversed(SYSTEMS):           # D drawn last, on top
        ax.scatter(rate[k][g], y, s=26, color=color, marker=marker, edgecolors="white", linewidths=0.9, zorder=3)
ax.set_yticks(range(n), [f"{label} ({size})" for _, label, size in reversed(GROUPS)])
ax.set_xlim(-3, 103)
ax.set_ylim(-0.6, n - 0.4)
ax.set_xticks([0, 25, 50, 75, 100], ["0", "25", "50", "75", "100"])
ax.set_xlabel("pass$^1$ (%), 3 runs per task (script: 1)", color=INK2, labelpad=2)
for sp in ("top", "right", "left"):
    ax.spines[sp].set_visible(False)
ax.tick_params(length=0)
ax.legend(handles=[Line2D([], [], linestyle="", marker=m, markersize=5.5, color=c, label=lab)
                   for _, lab, c, m in SYSTEMS],
          loc="lower left", bbox_to_anchor=(-0.02, 1.0), ncol=4, frameon=False, handletextpad=0.3,
          columnspacing=1.1, labelcolor=INK)
# table view: the exact values, one column per system, aligned with the rows
tab.set_xlim(0, 4)
tab.set_ylim(-0.6, n - 0.4)
tab.axis("off")
for j, (k, _, color, marker) in enumerate(SYSTEMS):
    tab.scatter(j + 0.5, n - 0.4 + 0.55, s=20, color=color, marker=marker, linewidths=0, clip_on=False)
    tab.text(j + 0.5, n - 0.4 + 0.95, {"D": "D", "C": "C", "N": "N", "script": "Script"}[k], ha="center",
             va="bottom", color=INK, fontsize=7, clip_on=False)
    for i, (g, _, _) in enumerate(GROUPS):
        tab.text(j + 0.5, n - 1 - i, f"{rate[k][g]:.0f}", ha="center", va="center", color=INK, fontsize=7)
fig.savefig(os.path.join(HERE, "fig_groups.pdf"))

# ---------------------------------------------------------------- accuracy vs tokens per correct answer
fig, ax = plt.subplots(figsize=(3.33, 1.95))
pts = {}
for k, rs in rows.items():
    p1 = 100 * st.mean(r["pass"] for r in rs)
    tok = st.mean(r["tokens"] for r in rs)
    pts[k] = (tok / (p1 / 100), p1)
offsets = {"D": (-6, 3, "right", "bottom"), "C": (6, -3, "left", "top"), "N": (-6, 5, "right", "bottom"),
           "script": (6, 0, "left", "center")}
for k, lab, color, marker in SYSTEMS:
    x, y = pts[k]
    ax.scatter(x, y, s=38, color=color, marker=marker, edgecolors="white", linewidths=1.0, zorder=3)
    dx, dy, ha, va = offsets[k]
    ax.annotate(f"{lab}\n{y:.1f}%, {x:,.0f} tokens", (x, y), xytext=(dx, dy), textcoords="offset points",
                ha=ha, va=va, color=INK, fontsize=6.8, linespacing=1.1)
ax.set_xlim(-600, 12500)
ax.set_ylim(0, 108)
ax.set_xticks([0, 3000, 6000, 9000, 12000], ["0", "3k", "6k", "9k", "12k"])
ax.set_yticks([0, 25, 50, 75, 100], ["0", "25", "50", "75", "100"])
ax.set_xlabel("tokens per correct answer", color=INK2, labelpad=2)
ax.set_ylabel("pass$^1$ (%)", color=INK2, labelpad=2)
for sp in ("top", "right"):
    ax.spines[sp].set_visible(False)
ax.tick_params(length=0)
ax.grid(color=GRID, linewidth=0.6)
ax.set_axisbelow(True)
fig.tight_layout(pad=0.3)
fig.savefig(os.path.join(HERE, "fig_cost.pdf"))
print("wrote fig_groups.pdf, fig_cost.pdf", {k: (round(v[0]), round(v[1], 1)) for k, v in pts.items()})
