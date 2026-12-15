"""Supplementary figures on Frontier uncertainty, in the style of the paper's figures.

    python make_paper_figures.py

Writes to paper_figures/:
  frontier_uncertainty_explained.pdf  mirror circuits: example posteriors, distribution of the score, and
                                      retained error after discarding shots in order of decreasing score
  frontier_memory_uncertainty.pdf     memory: distribution of the score and retained error

Its inputs, the per-shot Frontier decoder outputs (swarm_tseq_pecos/frontier_global/, written by the scripts
in pecos_dems/, and the full-record memory decoder records), are not included; the script is kept as provenance. The same per-shot scores are
in data/, from which supplementary_figures.ipynb draws these figures.
"""

import json
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

HERE = Path(__file__).resolve().parent
OUT = HERE / "paper_figures"
# Per-shot Frontier results on PECOS DEMs with the memory noise model (pecos_dems/ built and decoded them).
DATASETS = {(code, n_t): HERE / f"swarm_tseq_pecos/frontier_global/{code}_t_n_{n_t}_escalation_cap_1_frontier.jsonl"
            for code in ("steane", "488", "666") for n_t in (40, 80, 160)}
# Same colors and labels as the paper's figure scripts.
COLORS = {"steane": "#334E68", "488": "#2A9D8F", "666": "#C14953"}
LABELS = {"steane": "Steane, $d=3$", "488": "4.8.8, $d=5$", "666": "6.6.6, $d=5$"}
LINESTYLES = {40: "-", 80: "--", 160: ":"}
# Full-record Frontier memory decoder records, setting W=full (not included).
MEMORY_RESULTS = Path("<memory-frontier-results>")
MEMORY_DATASETS = {(code, rounds): f"{code}_r{rounds}" for code in ("steane", "488", "666") for rounds in (40, 80)}
NO_FAILURE, FAILURE, OTHER_CLASS = "0.8", "0.25", "0.75"
Q_STAR = 2e-4
mpl.rcParams.update({
    "font.family": "serif", "font.serif": ["cmr10"], "mathtext.fontset": "cm",
    "axes.formatter.use_mathtext": True, "font.size": 10,
    "axes.labelsize": 10, "xtick.labelsize": 9, "ytick.labelsize": 9,
    "pdf.fonttype": 42, "axes.linewidth": 0.65, "savefig.facecolor": "white",
})


def main() -> None:
    OUT.mkdir(exist_ok=True)
    shots = {key: load_rows(path) for key, path in DATASETS.items()}
    examples = json.loads((HERE / "example_posteriors.json").read_text())
    draw_explained_figure(shots, examples).savefig(OUT / "frontier_uncertainty_explained.pdf")
    draw_memory_figure(load_memory()).savefig(OUT / "frontier_memory_uncertainty.pdf")


def draw_explained_figure(shots: dict, examples: dict):
    fig = plt.figure(figsize=(7.05, 5.3))
    for x, name in zip((.075, .41, .74), ("low", "ambiguous", "high")):
        draw_example_panel(fig.add_axes([x, .64, .24, .26]), examples[name], first=name == "low")
    distribution_ax = fig.add_axes([.075, .1, .38, .3])
    postselection_ax = fig.add_axes([.59, .1, .38, .3])
    draw_distribution_panel(distribution_ax, shots)
    draw_postselection_panel(postselection_ax, shots)
    for axis in fig.axes:
        style(axis)
    for x, y, letter, title in ((.01, .945, "a", "Confident"), (.345, .945, "b", "Ambiguous"),
                                (.675, .945, "c", "Another class preferred"),
                                (.01, .455, "d", r"Distribution of $r_D$"),
                                (.525, .455, "e", r"Post-selection by $r_D$")):
        panel_label(fig, x, y, letter, title)
    fig.legend(handles=[Patch(color=COLORS["488"], label="Class applied by the bootstrap decoder"),
                        Patch(color=OTHER_CLASS, label="Other classes")],
               loc="center", bbox_to_anchor=(.5, .525), ncol=2, frameon=False, fontsize=9,
               handlelength=1.2, columnspacing=1.8)
    return fig


def draw_example_panel(ax, example: dict, first: bool) -> None:
    classes = example["classes"][:3]
    live = example["live_class"]
    if live not in [c for c, _ in classes]:
        classes = classes[:2] + [[live, example["live_posterior"]]]
    probabilities = [p for _, p in classes]
    colors = [COLORS["488"] if c == live else OTHER_CLASS for c, _ in classes]
    ax.bar(range(len(classes)), probabilities, width=.6, color=colors, zorder=2)
    for x, p in enumerate(probabilities):
        text = f"{p:.2f}" if p >= .005 else "0" if p == 0 else r"$<0.01$"
        ax.text(x, p + .03, text, ha="center", va="bottom", fontsize=7.5)
    r = 1 - example["live_posterior"]
    outcome = "logical failure" if example["logical_error"] else "no failure"
    ax.text(.98, .97, f"$r_D={format_r(r)}$\n{example['fired_detectors']} detectors\n{outcome}",
            transform=ax.transAxes, ha="right", va="top", fontsize=8, linespacing=1.3)
    ax.set_xlim(-.5, 2.5)
    ax.set_ylim(0, 1.25)
    ax.set_yticks([0, .5, 1])
    ax.set_xticks(range(len(classes)), [f"$\\ell_{x + 1}$" for x in range(len(classes))])
    ax.set_xlabel("logical class")
    if first:
        ax.set_ylabel(r"$\widehat P_{\mathrm{F}}(\ell\mid s)$")


def draw_distribution_panel(ax, shots: dict) -> None:
    r, error = pooled(shots)
    bins = np.logspace(-9, 0, 28)
    ax.hist(r[error == 0], bins=bins, color=NO_FAILURE, zorder=2, label="No failure")
    ax.hist(r[error == 1], bins=bins, color=FAILURE, zorder=3, label="Logical failure")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlim(1e-9, 1)
    ax.set_xticks([1e-9, 1e-7, 1e-5, 1e-3, 1e-1])
    ax.set_xlabel(r"Frontier uncertainty $r_D$")
    ax.set_ylabel("Complete shots")
    ax.legend(loc="upper left", frameon=False, fontsize=8.5, handlelength=1.2, borderaxespad=.2)


def draw_postselection_panel(ax, shots: dict) -> None:
    for (code, num_t), rows in shots.items():
        r = np.array([1 - row["p_live_correct"] for row in rows])
        error = np.array([row["logical_error"] for row in rows])
        ax.plot(*retained_error(r, error, num_t), color=COLORS[code], ls=LINESTYLES[num_t], lw=1.1,
                drawstyle="steps-post", zorder=2)
    ax.axvline(1e4 * Q_STAR, color="0.6", ls="--", lw=.8, zorder=1)
    ax.text(1e4 * Q_STAR + .15, 4.25, r"$q_\star$", color="0.4", fontsize=9)
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 4.6)
    ax.set_xlabel(r"Discard rate per $T$ gate, $q$ ($10^{-4}$)")
    ax.set_ylabel(r"Retained error per $T$ gate ($10^{-4}$)")
    two_legends(ax, ("steane", "488", "666"), "$N_T$", (40, 80, 160), .6)


def draw_memory_figure(memory: dict):
    fig = plt.figure(figsize=(7.05, 3.0))
    distribution_ax = fig.add_axes([.075, .17, .38, .69])
    postselection_ax = fig.add_axes([.59, .17, .38, .69])
    r = np.concatenate([score for score, _ in memory.values()])
    error = np.concatenate([failed for _, failed in memory.values()])
    decoded = r > 0
    bins = np.logspace(-13, np.log10(.5), 31)
    distribution_ax.hist(r[decoded & (error == 0)], bins=bins, color=NO_FAILURE, zorder=2, label="No failure")
    distribution_ax.hist(r[decoded & (error == 1)], bins=bins, color=FAILURE, zorder=3, label="Logical failure")
    distribution_ax.set_xscale("log")
    distribution_ax.set_yscale("log")
    distribution_ax.set_xlim(1e-13, .5)
    distribution_ax.set_ylim(.6, 20 * distribution_ax.get_ylim()[1])
    distribution_ax.set_xticks([1e-13, 1e-10, 1e-7, 1e-4, 1e-1])
    distribution_ax.set_xlabel(r"Frontier uncertainty $r_D$")
    distribution_ax.set_ylabel("Complete shots")
    distribution_ax.legend(loc="upper left", frameon=False, fontsize=8.5, handlelength=1.2, borderaxespad=.2)
    for (code, rounds), (score, failed) in memory.items():
        postselection_ax.plot(*retained_error(score, failed, rounds), color=COLORS[code], ls=LINESTYLES[rounds],
                              lw=1.1, drawstyle="steps-post", zorder=2)
    postselection_ax.axvline(1e4 * Q_STAR, color="0.6", ls="--", lw=.8, zorder=1)
    postselection_ax.text(1e4 * Q_STAR + .15, 1.85, r"$q_\star$", color="0.4", fontsize=9)
    postselection_ax.set_xlim(0, 10)
    postselection_ax.set_ylim(0, 2)
    postselection_ax.set_xlabel(r"Discard rate per teleportation, $q$ ($10^{-4}$)")
    postselection_ax.set_ylabel(r"Retained error per teleportation ($10^{-4}$)")
    two_legends(postselection_ax, ("steane", "488", "666"), "Teleportations", (40, 80), .58)
    for axis in fig.axes:
        style(axis)
    panel_label(fig, .01, .94, "a", r"Distribution of $r_D$")
    panel_label(fig, .52, .94, "b", r"Post-selection by $r_D$")
    return fig


def load_rows(path: Path) -> list[dict]:
    """Per-shot rows in acquisition order, so that shots with equal score are discarded in that order."""
    files = sorted(path.glob("*.jsonl")) if path.is_dir() else [path]
    rows = {}
    for line in (line for file in files for line in file.open()):
        # Skipped shots are written as null; Steane rows (one job per file) have no job_item.
        if row := json.loads(line):
            rows.setdefault((row.get("job_item", 0), row["shot_id"]), row)
    return [rows[key] for key in sorted(rows)]


def load_memory() -> dict:
    """Per experiment: Frontier uncertainty (0 without detection events) and logical failure per shot."""
    runs = json.loads((MEMORY_RESULTS / "window_frontier_detailed.json").read_text())["runs"]
    memory = {}
    for (code, rounds), name in MEMORY_DATASETS.items():
        scores, failures = [], []
        for basis in ("Z", "X"):
            entry = runs[name][basis]["window Frontier W=full K=512"]
            with np.load(MEMORY_RESULTS / entry["per_shot_file"], allow_pickle=False) as record:
                failed = record["failed"].astype(int)
                if (name, basis) == ("488_r80", "Z"):
                    # Near tie (r = 0.49997) that guppy-qec's full-record Frontier, used for the paper's counts, decodes correctly.
                    failed[(record["version"] == "v3") & (record["shot_id"] == 134)] = 0
                with np.errstate(over="ignore"):
                    score = 1 / (1 + np.exp(np.abs(record["llr"][:, 0])))
                score[record["status"][:, 0] == 0] = 0.0
                scores.append(score)
                failures.append(failed)
        memory[code, rounds] = (np.concatenate(scores), np.concatenate(failures))
    return memory


def retained_error(r: np.ndarray, error: np.ndarray, length: int) -> tuple[np.ndarray, np.ndarray]:
    """Discard rate per gate and retained error per gate (both in 1e-4) up to a rate of 1e-3."""
    ranked = error[np.argsort(-r, kind="stable")]
    count = len(r)
    discarded = np.arange(int(1e-3 * length * count) + 1)
    remaining = ranked.sum() - np.r_[0, np.cumsum(ranked)][discarded]
    return 1e4 * discarded / (count * length), 1e4 * remaining / ((count - discarded) * length)


def two_legends(ax, codes: tuple, length_title: str, lengths: tuple, length_x: float) -> None:
    legend = dict(loc="upper right", frameon=False, fontsize=8, title_fontsize=8, handlelength=2.2,
                  borderaxespad=.2, labelspacing=.3)
    ax.add_artist(ax.legend(handles=[Line2D([], [], color=COLORS[c], lw=1.1, label=LABELS[c]) for c in codes],
                            title="Code", bbox_to_anchor=(1, 1), **legend))
    ax.legend(handles=[Line2D([], [], color="0.35", ls=LINESTYLES[n], lw=1.1, label=str(n)) for n in lengths],
              title=length_title, bbox_to_anchor=(length_x, 1), **legend)


def style(axis) -> None:
    axis.grid(axis="both", color=".9", lw=.5, zorder=0)
    axis.spines[["top", "right"]].set_visible(False)
    axis.tick_params(direction="out", length=3, width=.65)
    axis.tick_params(which="minor", direction="out", length=1.5, width=.5)


def panel_label(fig, x: float, y: float, letter: str, title: str) -> None:
    fig.text(x, y, letter, fontsize=11, fontfamily="cmb10")
    fig.text(x + .03, y, title, fontsize=10)


def pooled(shots: dict) -> tuple[np.ndarray, np.ndarray]:
    rows = [row for group in shots.values() for row in group]
    return np.array([1 - row["p_live_correct"] for row in rows]), np.array([row["logical_error"] for row in rows])


def format_r(r: float) -> str:
    if r >= .01:
        return f"{r:.2f}"
    mantissa, exponent = f"{r:.1e}".split("e")
    return f"{mantissa}\\times10^{{{int(exponent)}}}"


if __name__ == "__main__":
    main()
