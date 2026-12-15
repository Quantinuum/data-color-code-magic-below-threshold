#!/usr/bin/env python3
"""Publication figure: (a) |T>_L state infidelity, (b) state discard rate, (c) 2-qubit gate depth
(with each code's FT |0>_L preparation as reference), (d) single-T gate error.

(a) and (b) show the full Clifford+T circuit (symft, filled) next to the Clifford proxy (open,
CLIFFORD_PROXY; no proxy point for cult_1715_swap, where the proxy is not valid). (c) is circuit
structure. (d) is the full-circuit gate error for GATE_SCHEDULE (sequential: |+>_L first, then |T>_L).
Points are pooled over seeds (as summarize.py) with 95% Clopper-Pearson intervals.
Writes plots/infidelity.{pdf,png}. Needs matplotlib + scipy, e.g.
python plot_results.py
Text uses LaTeX's Computer Modern fonts (matplotlib's bundled cmr10 + mathtext 'cm');
full usetex is not used because the server's TeX lacks the type1cm package matplotlib needs.
"""

import json
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from scipy.stats import beta  # noqa: E402

HERE = Path(__file__).resolve().parent

# (group label, colour, FT |0>_L reference circuit, [(tick label, case, marker)]); Okabe-Ito colours
GROUPS = [
    ("Steane [[7,1,3]]", "#4D4D4D", "zero_steane_guppy", [("Steane", "steane", "D")]),
    ("[[17,1,5]]", "#0072B2", "zero_1715_guppy",
     [("ZLD 1r1", "zld_1715_1r1", "o"), ("ZLD 2r2", "zld_1715_2r2", "o"),
      ("Branch cover 02", "front_1715_02", "s"), ("Branch cover 09", "front_1715_09", "s"),
      ("Round 14 s2", "round14_1715_s2", "v"), ("Round 14 s5", "round14_1715_s5", "v"),
      ("Researcher 10", "researcher10_1715", "P"), ("Researcher 21", "researcher21_1715", "P"),
      ("Researcher 48", "researcher48_1715_reset", "P"),
      ("Researcher 104", "researcher104_1715_reset", "P"),
      ("Researcher 113", "researcher113_1715_reset", "P"),
      ("Quantinuum", "quantinuum_1715", "X"),
      ("Quantinuum, our checks", "quantinuum_1715_parallel", "X"),
      ("Cultivation", "cult_1715_swap", "^")]),
    ("[[19,1,5]]", "#D55E00", "zero_1915_guppy",
     [("ZLD 1r1", "zld_1915_1r1", "o"), ("ZLD 1r1 swap", "zld_1915_1r1_swap", "o"),
      ("ZLD 2r2", "zld_1915_2r2", "o"), ("ZLD 2r2 swap", "zld_1915_2r2_swap", "o"),
      ("Branch cover 01", "front_1915_01", "s"), ("Round 12 s3", "round12_1915_s3", "v"),
      ("Researcher 11", "researcher11_1915", "P"),
      ("Strict (cross-pair)", "strict_1915", "P"),
      ("Cultivation", "cult_1915_balanced_rotating", "^")]),
]
GROUP_GAP = 0.8
TWO_Q = {"CX", "CNOT", "CY", "CZ", "SWAP"}
GATE_SCHEDULE = "sequential"
# Clifford-proxy state runs: case -> (infidelity, 95% low, 95% high, discard %); cult_1715_swap
# is left out because the proxy invalidates its T-based check (infidelity 2.4e-4).
CLIFFORD_PROXY = {
    "steane": (3.046e-5, 3.01e-5, 3.08e-5, 3.77),
    "zld_1715_1r1": (5.116e-6, 4.96e-6, 5.28e-6, 22.28),
    "zld_1715_2r2": (1.290e-6, 1.20e-6, 1.38e-6, 38.84),
    "front_1715_02": (2.776e-6, 2.66e-6, 2.90e-6, 21.95),
    "front_1715_09": (1.851e-6, 1.76e-6, 1.95e-6, 23.57),
    "zld_1915_1r1": (5.773e-6, 5.61e-6, 5.94e-6, 21.35),
    "zld_1915_1r1_swap": (5.064e-6, 4.91e-6, 5.22e-6, 18.90),
    "zld_1915_2r2": (3.319e-7, 2.89e-7, 3.79e-7, 34.92),
    "zld_1915_2r2_swap": (3.218e-7, 2.81e-7, 3.67e-7, 31.02),
    "front_1915_01": (3.587e-6, 3.45e-6, 3.73e-6, 27.89),
    "cult_1915_balanced_rotating": (4.886e-7, 4.31e-7, 5.52e-7, 47.40),
}


def style():
    plt.rcParams.update({
        "font.family": "serif",
        "font.serif": ["cmr10"],
        "mathtext.fontset": "cm",
        "axes.formatter.use_mathtext": True,
        "axes.unicode_minus": False,
        "font.size": 9, "axes.labelsize": 9, "axes.titlesize": 9, "legend.fontsize": 8,
        "xtick.labelsize": 8, "ytick.labelsize": 8,
        "axes.linewidth": 0.7, "xtick.major.width": 0.7, "ytick.major.width": 0.7,
        "ytick.minor.width": 0.5, "xtick.direction": "in", "ytick.direction": "in",
        "ytick.right": True, "xtick.top": False, "xtick.major.size": 0,
        "errorbar.capsize": 2.5, "savefig.bbox": "tight", "savefig.pad_inches": 0.02,
    })


def pooled(kind):
    """{case: (shots, accepted, scored, failures)} with init error everywhere; gate runs of GATE_SCHEDULE."""
    groups = defaultdict(lambda: [0, 0, 0, 0])
    for path in (HERE / "results" / kind).glob("*.json"):
        r = json.loads(path.read_text())
        if kind == "state" and not r["init_error_on_all_qubits"]:
            continue
        if kind == "gate" and (r["input"] != "native_plus"
                               or r.get("schedule", "shared_ancillas") != GATE_SCHEDULE):
            continue
        g = groups[r["case"]]
        g[0] += r["shots"]
        g[1] += r["accepted"]
        g[2] += r.get("scored_shots", r["accepted"])
        g[3] += r["logical_failures"]
    return groups


def interval(k, n):
    return (float(beta.ppf(0.025, k, n - k + 1)) if k else 0.0,
            float(beta.isf(0.025, k + 1, n - k)) if k < n else 1.0)


def two_qubit_depth(path):
    """Layers when only 2-qubit gates are packed ASAP (feedback and 1-qubit gates take no time)."""
    time, depth = defaultdict(int), 0
    for line in path.read_text().splitlines():
        tokens = line.split()
        if not tokens or tokens[0] not in TWO_Q or any("rec[" in t for t in tokens):
            continue
        qs = [int(t) for t in tokens[1:]]
        for a, b in zip(qs[::2], qs[1::2]):
            time[a] = time[b] = max(time[a], time[b]) + 1
            depth = max(depth, time[a])
    return depth


def positions():
    x, out, bounds = 0.0, [], []
    for group, color, zero, methods in GROUPS:
        start = x
        for label, case, marker in methods:
            out.append((x, label, case, marker, color))
            x += 1
        bounds.append((start, x - 1, group, color, zero))
        x += GROUP_GAP
    return out, bounds


def draw(ax, points, values, log, reference=None, dx=0.0, hollow=False):
    for x, _, case, marker, color in points:
        if case not in values:
            continue
        value, low, high = values[case]
        ax.errorbar(x + dx, value, yerr=[[value - low], [high - value]], fmt=marker, color=color,
                    markerfacecolor="white" if hollow else color, markeredgecolor=color,
                    markersize=4.5, elinewidth=0.9, capthick=0.9, zorder=3)
    if reference is not None:
        ax.axhline(reference, color="#4D4D4D", ls=(0, (4, 3)), lw=0.7, zorder=1)
    if log:
        ax.set_yscale("log")
    ax.grid(axis="y", which="major", color="0.88", lw=0.5, zorder=0)


def main():
    style()
    state, gate = pooled("state"), pooled("gate")
    infidelity, discard, gate_error = {}, {}, {}
    for case, (shots, accepted, scored, failures) in state.items():
        low, high = interval(failures, scored)
        infidelity[case] = (failures / scored, low, high)
        dlow, dhigh = interval(shots - accepted, shots)
        discard[case] = (100 * (shots - accepted) / shots, 100 * dlow, 100 * dhigh)
    for case, (shots, accepted, scored, failures) in gate.items():
        low, high = interval(failures, scored)
        gate_error[case] = (failures / scored, low, high)
    proxy_infidelity = {case: v[:3] for case, v in CLIFFORD_PROXY.items()}
    proxy_discard = {case: (v[3],) * 3 for case, v in CLIFFORD_PROXY.items()}

    points, bounds = positions()
    depth = {case: (d, d, d) for _, _, case, _, _ in points
             for d in [two_qubit_depth(HERE / "circuits" / "state" / (case + ".tsim"))]}
    fig, axes = plt.subplots(4, 1, figsize=(6.8, 9.2), sharex=True,
                             gridspec_kw={"height_ratios": [1.15, 0.8, 0.8, 1.15], "hspace": 0.08})
    draw(axes[0], points, infidelity, log=True, reference=infidelity["steane"][0], dx=-0.15)
    draw(axes[0], points, proxy_infidelity, log=True, dx=0.15, hollow=True)
    draw(axes[1], points, discard, log=False, dx=-0.15)
    draw(axes[1], points, proxy_discard, log=False, dx=0.15, hollow=True)
    draw(axes[2], points, depth, log=False)
    draw(axes[3], points, gate_error, log=True, reference=gate_error["steane"][0])
    for start, end, _, color, zero in bounds:
        reference = two_qubit_depth(HERE / "circuits" / "input" / (zero + ".tsim"))
        axes[2].hlines(reference, start - 0.4, end + 0.4, color=color, ls=(0, (1, 1.5)), lw=1.1,
                       zorder=2)
    axes[0].set_ylabel(r"State infidelity $1-F$")
    axes[1].set_ylabel("State discard rate (%)")
    axes[2].set_ylabel("2-qubit gate depth")
    axes[3].set_ylabel(r"Gate error (single $T$)")
    axes[1].set_ylim(0, 68)
    axes[2].set_ylim(0, 82)
    axes[2].legend(handles=[Line2D([], [], ls=(0, (1, 1.5)), lw=1.1, color="0.3",
                                   label=r"FT $|0\rangle_L$ preparation (reference)")],
                   loc="upper left", bbox_to_anchor=(0.035, 1.0), frameon=False)

    for ax, tag in zip(axes, "abcd"):
        ax.text(0.008, 0.96, "(%s)" % tag, transform=ax.transAxes, va="top", ha="left",
                fontsize=9)
        for (start, end, *_), (next_start, *_) in zip(bounds, bounds[1:]):
            ax.axvline((end + next_start) / 2, color="0.75", lw=0.5, zorder=0)
    for start, end, group, color, _ in bounds:
        axes[0].text((start + end) / 2, 1.02, group, transform=axes[0].get_xaxis_transform(),
                     ha="center", va="bottom", color=color, fontsize=9)

    axes[3].set_xticks([x for x, *_ in points])
    axes[3].set_xticklabels([label for _, label, *_ in points], rotation=40, ha="right")
    axes[3].set_xlim(points[0][0] - 0.6, points[-1][0] + 0.6)

    axes[1].legend(handles=[
        Line2D([], [], ls="", marker="o", color="0.3", markersize=4.5, label="Full circuit"),
        Line2D([], [], ls="", marker="o", color="0.3", markerfacecolor="white", markersize=4.5,
               label="Clifford proxy")],
        loc="upper center", ncol=2, frameon=False, handletextpad=0.3, columnspacing=1.5)

    out = HERE / "plots"
    out.mkdir(exist_ok=True)
    for suffix in ("pdf", "png"):
        fig.savefig(out / ("infidelity." + suffix), dpi=300)
        print("wrote", out / ("infidelity." + suffix))


if __name__ == "__main__":
    main()
