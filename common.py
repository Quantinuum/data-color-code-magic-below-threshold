"""Code shared by main_figures.ipynb, supplementary_figures.ipynb and tables.ipynb.

Paths, the plot style, the code lattices, statistics, loaders of the hardware records, the rotation-synthesis model
and the Frontier post-selection snapshots.
"""
import csv
import gzip
import itertools
import json
import math
import statistics
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib as mpl
import networkx as nx
import numpy as np
import stim
from matplotlib.font_manager import FontProperties
from matplotlib.text import Text
from matplotlib.transforms import ScaledTranslation
from scipy.optimize import brentq, minimize, minimize_scalar

ROOT = Path(__file__).resolve().parent
DATA, RAW = ROOT / "figure_data", ROOT / "raw_data"


# ---------------------------------------------------------------- plot style
# Every text in the paper's figures is 6.3 pt.
SIZE = 6.3
SIZES = {"font.size": SIZE, "axes.labelsize": SIZE, "axes.titlesize": SIZE,
         "xtick.labelsize": SIZE, "ytick.labelsize": SIZE, "legend.fontsize": SIZE}
# Computer Modern text; each figure starts from Matplotlib's defaults plus these settings.
STYLE = {"font.family": "serif", "font.serif": ["cmr10"], "mathtext.fontset": "cm", "axes.formatter.use_mathtext": True,
         **SIZES, "pdf.fonttype": 42, "axes.linewidth": .65, "savefig.facecolor": "white"}
CODES = ("steane", "488", "666")
COLORS = {"steane": "#4477AA", "488": "#997700", "666": "#CC6677"}
MARKERS = {"steane": "o", "488": "s", "666": "D"}
LABELS = {"steane": "$d=3$", "488": "4.8.8, $d=5$", "666": "6.6.6, $d=5$"}


def reset_style(*updates):
    """Matplotlib's default settings followed by each update, as for a figure drawn in a fresh Python process."""
    mpl.rc_file_defaults()
    for update in updates:
        mpl.rcParams.update(update)


def figure_label(fig, x, y, letter, title="", size=SIZE):
    """Bold '(letter)' and a roman title on one baseline, starting at figure coordinates (x, y)."""
    renderer = fig.canvas.get_renderer()
    mark = fig.text(x, y, f"({letter})", fontsize=size, fontfamily="cmb10", va="baseline")
    if title:
        font = FontProperties(family="cmr10", size=size)
        space = (renderer.get_text_width_height_descent("x x", font, ismath=False)[0]
                 - renderer.get_text_width_height_descent("xx", font, ismath=False)[0])
        fig.text(x + (mark.get_window_extent(renderer).width + space) / fig.bbox.width, y, title,
                 fontsize=size, va="baseline")


def panel_label(ax, letter, title="", dx=.4, dy=.1, size=SIZE):
    """Panel label dx inches left of and dy inches above the top-left corner of ax."""
    fig, position = ax.figure, ax.get_position()
    figure_label(fig, position.x0 - dx / fig.get_figwidth(), position.y1 + dy / fig.get_figheight(), letter, title, size)


def uniform_text(fig):
    """Set every text of a drawn supplementary figure to SIZE, as the paper does when saving it."""
    fig.canvas.draw()
    for text in fig.findobj(Text):
        text.set_fontsize(SIZE)


def tick_style(ax):
    ax.tick_params(direction="out", length=3, width=.65)


def x_scale_factor(ax, text=r"$\times10^{-4}$", raise_pt=2):
    """Write the x-axis scale factor just after the last tick label, on its baseline."""
    fig = ax.figure
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    label = ax.get_xticklabels()[-1]
    last = label.get_window_extent(renderer)
    font = label.get_fontproperties()
    # Both are mathtext; a box bottom sits one descent below its baseline.
    descent = (renderer.get_text_width_height_descent(label.get_text(), font, ismath=True)[2]
               - renderer.get_text_width_height_descent(text, font, ismath=True)[2])
    x, y = ax.transAxes.inverted().transform((last.x1 + 3 * fig.dpi / 72, last.y0 + descent))
    ax.text(x, y, text, transform=ax.transAxes, ha="left", va="bottom", fontproperties=font)
    # Raise the lowest label of a twin right axis so that it clears the factor.
    right = next((a for a in ax.get_shared_x_axes().get_siblings(ax) if a is not ax), None)
    if right is not None:
        lowest = right.yaxis.get_major_ticks()[0].label2
        lowest.set_transform(lowest.get_transform() + ScaledTranslation(0, raise_pt / 72, fig.dpi_scale_trans))


# ---------------------------------------------------------------- statistics
def wilson(failures, shots):
    """One-sigma (z = 1) Wilson interval for a failure probability."""
    p = failures / shots
    scale = 1 + 1 / shots
    center = (p + 1 / (2 * shots)) / scale
    radius = math.sqrt(p * (1 - p) / shots + 1 / (4 * shots**2)) / scale
    return center - radius, center + radius


def fields(record):
    """Values of each tag of a hardware record, which is a list of [tag, value] pairs."""
    values = defaultdict(list)
    for key, value in record:
        values[key].append(value)
    return values


def memory_rate(datasets, code, decoder, basis=None):
    """Failures per teleportation and its one-sigma Wilson interval from the pooled shots."""
    failures = shots = exposure = 0
    for dataset in datasets:
        if dataset["code"] != code:
            continue
        indices = (0, 1) if basis is None else (basis,)
        n = sum(dataset["shots"][i] for i in indices)
        k = sum(dataset["failures"][decoder][i] for i in indices)
        if not 0 <= k <= n:
            raise ValueError("Failures must be a subset of complete shots")
        failures += k
        shots += n
        exposure += n * dataset["injections"]
    lower, upper = wilson(failures, shots)
    return failures / exposure, lower * shots / exposure, upper * shots / exposure


def totals(datasets, code, decoder):
    failures = sum(sum(d["failures"][decoder]) for d in datasets if d["code"] == code)
    exposure = sum(sum(d["shots"]) * d["injections"] for d in datasets if d["code"] == code)
    return failures, exposure


# ---------------------------------------------------------------- mirror decay fit
# F_mirror = 1/2 + A (1 - 4 eps_T / 3)^N_T with 0 <= A <= 1/2 (Methods), fitted by binomial maximum likelihood to
# (failures, complete shots, N_T) rows. For one-sigma intervals the negative log-likelihood rises by 1/2
# with A fixed at its fitted value. These intervals exclude uncertainty in A.
EPS_MAX = 0.05


def mirror_rows(runs, code, lengths=None):
    """(failures, complete shots, N_T) rows of one code, optionally restricted to some lengths."""
    return tuple(sorted(((run["failures"], run["completed"], run["n_t"]) for run in runs
                         if run["code"] == code and (lengths is None or run["n_t"] in lengths)), key=lambda r: r[2]))


def _nll(rows, amplitude, eps):
    failures, shots, lengths = (np.array(c, dtype=float) for c in zip(*rows))
    q = np.clip(0.5 - amplitude * (1 - 4 * eps / 3) ** lengths, 1e-300, 1 - 1e-16)
    return float(-np.sum(failures * np.log(q) + (shots - failures) * np.log1p(-q)))


def _best_eps(rows, amplitude):
    if sum(r[0] for r in rows) == 0 and amplitude == 0.5:
        return 0.0
    return float(minimize_scalar(lambda e: _nll(rows, amplitude, e), bounds=(0.0, EPS_MAX), method="bounded",
                                 options={"xatol": 1e-12}).x)


def mirror_estimate(rows):
    """Maximum-likelihood (eps_T, A)."""
    eps = _best_eps(rows, 0.5)
    failures, shots, lengths = (np.array(c, dtype=float) for c in zip(*rows))
    decay = (1 - 4 * eps / 3) ** lengths
    q = np.clip(0.5 - 0.5 * decay, 1e-300, 1)
    # d NLL / d A at A = 1/2; a negative slope means the bound A <= 1/2 is active.
    if float(np.sum(decay * (failures / q - (shots - failures) / (1 - q)))) <= 0:
        return eps, 0.5
    best = minimize(lambda x: _nll(rows, x[0], x[1]), x0=(0.45, eps), bounds=[(0.0, 0.5), (0.0, EPS_MAX)],
                    method="L-BFGS-B")
    return float(best.x[1]), float(best.x[0])


def mirror_fit(rows, amplitude=None):
    """Best-fit eps_T, its one-sigma interval at the best-fit A (or at a given A), and A."""
    eps, amplitude = mirror_estimate(rows) if amplitude is None else (_best_eps(rows, amplitude), amplitude)
    floor = _nll(rows, amplitude, eps)
    rise = lambda e: _nll(rows, amplitude, e) - floor - 0.5
    lower = 0.0 if eps == 0 or rise(0.0) <= 0 else brentq(rise, 0.0, eps, xtol=1e-14)
    return {"eps": eps, "lower": lower, "upper": brentq(rise, eps, EPS_MAX, xtol=1e-14), "amplitude": amplitude}


def mirror_ratio(rows_3, rows_5):
    """Lambda = eps_3 / eps_5 and its one-sigma interval profiling eps_5 with both amplitudes fixed."""
    (e3, a3), (e5, a5) = mirror_estimate(rows_3), mirror_estimate(rows_5)
    if e3 == 0:
        return {"value": 0.0, "lower": math.nan, "upper": math.nan}
    floor = _nll(rows_3, a3, e3) + _nll(rows_5, a5, e5)

    def profile(lam):
        res = minimize_scalar(lambda e: _nll(rows_3, a3, lam * e) + _nll(rows_5, a5, e),
                              bounds=(0.0, min(EPS_MAX, EPS_MAX / lam)), method="bounded", options={"xatol": 1e-12})
        return res.fun - floor - 0.5

    if e5 == 0:
        # No retained distance-5 failure: only a lower bound exists.
        return {"value": math.inf, "lower": brentq(profile, 1e-3, 1e6, xtol=1e-10), "upper": math.inf}
    value = e3 / e5
    upper = brentq(profile, value, value * 50, xtol=1e-10) if profile(value * 50) > 0 else math.inf
    return {"value": value, "lower": brentq(profile, value / 50, value, xtol=1e-10), "upper": upper}


def mirror_curve(rows, n_t):
    """Fitted F_mirror at the lengths n_t."""
    eps, amplitude = mirror_estimate(rows)
    return 0.5 + amplitude * (1 - 4 * eps / 3) ** np.asarray(n_t)


def single_length_eps(failures, shots, n_t):
    """eps_T of one length with A = 1/2."""
    return 0.75 * (1 - (1 - 2 * failures / shots) ** (1 / n_t))


# ---------------------------------------------------------------- code lattices
S3 = math.sqrt(3)

FRAME = {"left": np.array([0.0, 0.0]), "right": np.array([1.0, 0.0]), "apex": np.array([0.5, S3 / 2])}

LATTICE_CODES = {
    "steane": dict(
        n=7, title=r"$[\![7,1,3]\!]$",
        faces=[[3, 4, 5, 6], [1, 2, 5, 6], [0, 2, 4, 6]],
        logical=[0, 1, 2], s_dag=set(range(7)),
    ),
    "color_488_d5": dict(
        n=17, title=r"$[\![17,1,5]\!]$ 4.8.8",
        faces=[[5, 9, 11, 12], [8, 10, 13, 15], [3, 7, 14, 16], [2, 6, 14, 16],
               [4, 5, 6, 7, 8, 10, 11, 16], [1, 4, 10, 13], [8, 9, 11, 15], [0, 2, 3, 14]],
        logical=[0, 1, 2, 4, 6], s_dag=set(),
    ),
    "color_666_d5": dict(
        n=19, title=r"$[\![19,1,5]\!]$ 6.6.6",
        faces=[[0, 1, 2, 4], [3, 5, 6, 8, 9, 12], [7, 11, 14, 16], [1, 2, 3, 5], [6, 9, 10, 13],
               [8, 11, 12, 14, 15, 17], [2, 4, 5, 7, 8, 11], [9, 12, 13, 15], [14, 16, 17, 18]],
        logical=[0, 1, 3, 6, 10], s_dag={8},
    ),
}

# Boundary colouring: faces on the base avoid blue, on the left side green, on the right side red.
FACE_COLORS = ["#f2a7a7", "#a9d6a9", "#a9c4ec"]

FORBIDDEN = {"base": 2, "left": 1, "right": 0}

# PECOS Color488 d=5 square-grid layout (as in the earlier figure), mapped onto our labels by
# incidence-graph isomorphism; the logical side 0-2-6-4-1 lies on y = 0.
PECOS_488_D5 = {
    0: (0, 0), 1: (16, 0), 2: (2, 0), 3: (4, 4), 4: (10, 0), 5: (8, 6), 6: (8, 0), 7: (6, 4),
    8: (12, 4), 9: (10, 8), 10: (12, 2), 11: (10, 6), 12: (8, 8), 13: (14, 2), 14: (4, 2),
    15: (14, 4), 16: (6, 2),
}
# Keys of LATTICE_CODES for the code names used everywhere else.
LATTICE_KEYS = {"steane": "steane", "488": "color_488_d5", "666": "color_666_d5"}


def corners(code):
    degree = [sum(q in f for f in code["faces"]) for q in range(code["n"])]
    ends = sorted(q for q in code["logical"] if degree[q] == 1)
    apex = next(q for q in range(code["n"]) if degree[q] == 1 and q not in code["logical"])
    return {"left": ends[0], "right": ends[1], "apex": apex}


def layout_488():
    base = PECOS_488_D5[1][0] - PECOS_488_D5[0][0]
    return {q: np.array(xy, dtype=float) / base for q, xy in PECOS_488_D5.items()}


def layout_hex(code):
    """Regular hexagonal coordinates from stim's color code, matched by incidence-graph isomorphism."""
    d = {7: 3, 19: 5}[code["n"]]
    circ = stim.Circuit.generated("color_code:memory_xyz", distance=d, rounds=2).flattened()
    coords = circ.get_final_qubit_coordinates()
    partners, measured = {}, set()
    for inst in circ:
        targets = [t.value for t in inst.targets_copy()]
        if inst.name == "CX":
            for a, b in zip(targets[::2], targets[1::2]):
                partners.setdefault(a, set()).add(b)
                partners.setdefault(b, set()).add(a)
        elif inst.name == "MR":
            measured |= set(targets)
    ref = [sorted(partners[m]) for m in sorted(measured)]

    def incidence(faces):
        g = nx.Graph()
        for i, f in enumerate(faces):
            g.add_node(("f", i), kind="f")
            for q in f:
                g.add_node(("q", q), kind="q")
                g.add_edge(("f", i), ("q", q))
        return g

    gm = nx.algorithms.isomorphism.GraphMatcher(
        incidence(code["faces"]), incidence(ref), node_match=lambda x, y: x["kind"] == y["kind"])
    # Of the equivalent matches, the one with the largest stim qubit indices; next() would depend on the hash seed.
    m = max(gm.isomorphisms_iter(), key=lambda match: [match[("q", q)][1] for q in range(code["n"])])
    raw = {q: np.array([coords[m[("q", q)][1]][0], coords[m[("q", q)][1]][1] * S3 / 2]) for q in range(code["n"])}
    # Affine map taking the three corners onto the equilateral frame (a similarity for this lattice).
    c = corners(code)
    src = np.array([np.append(raw[c[k]], 1) for k in ("left", "right", "apex")])
    dst = np.array([FRAME[k] for k in ("left", "right", "apex")])
    A = np.linalg.solve(src, dst)
    return {q: np.append(v, 1) @ A for q, v in raw.items()}


def cyclic(face, pos):
    centre = np.mean([pos[q] for q in face], axis=0)
    return sorted(face, key=lambda q: math.atan2(*(pos[q] - centre)[::-1]))


def side_of(code, cycles):
    """Split the boundary cycle (edges in exactly one face) at the three corners."""
    c = corners(code)
    count = Counter(tuple(sorted((cyc[i], cyc[(i + 1) % len(cyc)]))) for cyc in cycles for i in range(len(cyc)))
    boundary = nx.Graph([e for e, k in count.items() if k == 1])
    ends = {"base": ("left", "right", "apex"), "left": ("left", "apex", "right"), "right": ("right", "apex", "left")}
    sides = {}
    for name, (a, b, other) in ends.items():
        path = boundary.copy()
        path.remove_node(c[other])
        sides[name] = set(nx.shortest_path(path, c[a], c[b]))
    assert sides["base"] == set(code["logical"]), "logical support must be the base side"
    return sides


def boundary_colouring(code, sides):
    faces = code["faces"]
    adjacent = [(i, j) for i, j in itertools.combinations(range(len(faces)), 2)
                if len(set(faces[i]) & set(faces[j])) >= 2]
    banned = [{FORBIDDEN[s] for s, qs in sides.items() if len(set(f) & qs) >= 2} for f in faces]
    for colours in itertools.product(range(3), repeat=len(faces)):
        if all(colours[i] not in banned[i] for i in range(len(faces))) and all(colours[i] != colours[j] for i, j in adjacent):
            return colours
    raise ValueError("no boundary-consistent colouring")


def unit_spacing(code, pos):
    """Rescale so that the shortest lattice edge has length 1 and corner 0 sits at the origin."""
    cycles = [cyclic(f, pos) for f in code["faces"]]
    shortest = min(np.linalg.norm(pos[c[i]] - pos[c[(i + 1) % len(c)]]) for c in cycles for i in range(len(c)))
    origin = pos[corners(code)["left"]]
    return {q: (p - origin) / shortest for q, p in pos.items()}


# ---------------------------------------------------------------- hardware records: execution times and preparation attempts
TIMING = RAW / "memory_shot_timing"
LEGACY_MEMORY = TIMING / "per_shot_timing_memory.json"
MEMORY_CSV = {
    ("steane", 40): ["steane/steane_r40_rus3_shots1000_0915"],
    ("steane", 80): ["steane/steane_r80_rus3_shots1000_0915"],
    ("488", 40): ["color_488/color_488_d5_r40_rus3_shots1000", "color_488/color_488_d5_r40_rus3_shots1000_0918"],
    ("488", 80): ["color_488/color_488_d5_r80_rus3_shots500", "color_488/color_488_d5_r80_rus3_shots500_0918"],
    ("666", 40): ["color_666/color_666_d5_r40_rus3_shots750", "color_666/color_666_d5_r40_rus3_shots1000_0918"],
    ("666", 80): ["color_666/color_666_d5_r80_rus3_shots400", "color_666/color_666_d5_r80_rus3_shots500_0918"],
}
MIRROR_TIMING = RAW / "mirror_hardware" / "per_shot_timing_T_mirror.json"
# Recorded shots that enter the paper's mirror counts, over the jobs of one length in file order.
MIRROR_SNAPSHOT = {("488", 160): 500, ("666", 40): 2000, ("666", 80): 1000, ("666", 160): 500}
# Complete shots in the paper (Supp. Tabs. si_memory_decoder_failures and si_hardware_mirrors).
EXPECTED = {
    "memory": {("steane", 40): 2000, ("steane", 80): 1994, ("488", 40): 3953, ("488", 80): 2930,
               ("666", 40): 3591, ("666", 80): 2653},
    "mirror": {("steane", 40): 1996, ("steane", 80): 999, ("steane", 160): 497, ("488", 40): 1958,
               ("488", 80): 963, ("488", 160): 466, ("666", 40): 1983, ("666", 80): 979, ("666", 160): 464},
}
CODE_NAMES = {"Steane": "steane", "488 d5": "488", "666 d5": "666"}
MEMORY_RAW = RAW / "memory_hardware"
MEMORY_FILES = {"steane": "steane_{r}_injection_dd_new*.json", "488": "488_d5_new_injection_{r}*.json",
                "666": "666_d5_new_injection_{r}*.json"}
MIRROR_RAW = RAW / "mirror_hardware"
# Attempt limit of each code in the memory runs and in the 40, 80 and 160 T mirror runs.
LIMITS = {"memory": {"steane": 3, "488": 3, "666": 3}, "t": {"steane": 3, "488": 5, "666": 5}}
# Stabilizer-state teleportations before the forward sequence (Supplementary Section si_t_sequence).
WARMUP = {"steane": 1, "488": 2, "666": 2}


def quantile(values, q):
    values = sorted(values)
    return values[round(q * (len(values) - 1))]


def load_memory_durations():
    durations, gates = {}, {}
    for job in json.loads(LEGACY_MEMORY.read_text())["jobs"]:
        key = (CODE_NAMES[job["code"]], job["memory_rounds"])
        durations.setdefault(key, []).extend(s["duration_s"] for s in job["shots"] if s["completed"])
    for key, stems in MEMORY_CSV.items():
        for stem in stems:
            with open(TIMING / f"{stem}_shot_timing.csv") as handle:
                for row in csv.DictReader(handle):
                    if row["completed"] == "1":
                        durations[key].append(float(row["duration_s"]))
                        gates.setdefault(key, []).append((int(row["METRICS:INT:RZZ_COUNT"]), float(row["duration_s"])))
    return durations, gates


def load_mirror_durations():
    shots = {}
    for job in json.loads(MIRROR_TIMING.read_text())["jobs"]:
        key = (CODE_NAMES[job["code"]], job["num_t"])
        if key in EXPECTED["mirror"]:
            shots.setdefault(key, []).extend(sorted(job["shots"], key=lambda s: s["shot_id"]))
    return {key: [s["duration_s"] for s in values[:MIRROR_SNAPSHOT.get(key, len(values))] if s["completed"]]
            for key, values in shots.items()}


def summarize(durations):
    rows = []
    for (code, steps), values in sorted(durations.items()):
        median = statistics.median(values)
        rows.append(dict(code=code, steps=steps, complete_shots=len(values), median_s=median,
                         p05_s=quantile(values, .05), p95_s=quantile(values, .95), max_s=max(values),
                         median_per_step_ms=1e3 * median / steps))
    pooled = {code: 1e3 * statistics.median(v / steps for (c, steps), vs in durations.items() if c == code for v in vs)
              for code in {c for c, _ in durations}}
    return rows, pooled


def load_memory_attempts():
    """Accepted attempts of every stabilizer-state preparation, the number that failed every attempt and their attempts."""
    result = {code: [Counter(), 0, 0] for code in CODES}
    for (code, r), expected in EXPECTED["memory"].items():
        complete = 0
        for path in sorted(MEMORY_RAW.glob(MEMORY_FILES[code].format(r=r) + ".gz")):
            for record in json.load(gzip.open(path)):
                values = fields(record)
                result[code][0].update(x + 1 for x in values["retries"])
                if len(values["retries"]) == r + 1 and values["measurements"]:
                    complete += 1
                else:
                    result[code][1] += 1
                    result[code][2] += LIMITS["memory"][code]
        if complete != expected:
            raise ValueError(f"memory {code} r={r}: {complete} complete shots differ from the paper {expected}")
    return result


def load_mirror_attempts():
    """Accepted attempts of every magic-state preparation, the number that failed every attempt and their attempts.

    Only the 40, 80 and 160 T runs enter; the 6.6.6 runs at 320, 640 and 1000 T gates allow six attempts.
    """
    result = {code: [Counter(), 0, 0] for code in CODES}
    runs = json.loads((DATA / "experimental_rotation_results.json").read_text())
    for run in runs["mirrors"]:
        if run["n_t"] not in runs["mirror_snapshot"]["matched_t_counts"]:
            continue
        code, n_t, expected = run["code"], run["n_t"], run["completed"]
        if expected != EXPECTED["mirror"].get((code, n_t), expected):
            raise ValueError(f"mirror {code} {n_t}: figure data differ from the timing records")
        data = json.load(gzip.open(MIRROR_RAW / f"{code}_t_n_{n_t}_escalation_cap_1.json.gz"))
        records = [s for item in data["items"] for s in item["response"]["data"]["attributes"]["results"]]
        records = records[:MIRROR_SNAPSHOT.get((code, n_t), run.get("received", len(records)))]
        kinds = ["stabilizer"] * (1 + WARMUP[code]) + ["T"] * (n_t // 2) + ["stabilizer"] + ["T"] * (n_t // 2)
        complete = 0
        for record in records:
            values = fields(record)
            retries = values["rus_retries"]
            accepted = [x + 1 for kind, x in zip(kinds, retries) if kind == "T"]
            if max(accepted, default=0) > run["rus_limit"]:
                raise ValueError(f"mirror {code} {n_t}: more attempts than allowed")
            result[code][0].update(accepted)
            if values["outcome"]:
                if len(retries) != len(kinds):
                    raise ValueError(f"mirror {code} {n_t}: complete shot with {len(retries)} preparations")
                complete += 1
            elif kinds[len(retries)] != "T":
                raise ValueError(f"mirror {code} {n_t}: shot ended at a stabilizer-state preparation")
            else:
                result[code][1] += 1
                result[code][2] += run["rus_limit"]
        if complete != expected:
            raise ValueError(f"mirror {code} {n_t}: {complete} complete shots differ from the paper {expected}")
    return result


def distribution(accepted, exhausted, exhausted_attempts, limit):
    """Counts and fractions for attempts 1..limit and none, and the acceptance probability per attempt."""
    if max(accepted) > limit:
        raise ValueError("accepted attempt beyond the plotted limit")
    counts = np.array([accepted[k] for k in range(1, limit + 1)] + [exhausted])
    acceptance = counts[:-1].sum() / (sum(k * accepted[k] for k in accepted) + exhausted_attempts)
    return counts, counts / counts.sum(), acceptance


# ---------------------------------------------------------------- rotation synthesis
SYNTHESIS_RESULTS = DATA / "rotation_synthesis_results.json"
MIRROR_DATA = DATA / "experimental_rotation_results.json"
MATCHED_T_COUNTS = (40, 80, 160)
PROJECTED_DISTANCES = (7, 9, 11)
TARGET_INFIDELITIES = (0.01, 0.1)
METHODS = ("gridsynth_rz", "trasyn_rz", "gridsynth_zxz", "trasyn_su2")
# The N_T(delta) fits are not used beyond the synthesized range.
DELTA_MAX = 0.1
# Leading-order Ross-Selinger T count, 3 log2(1/delta), without the 9.19 offset of arXiv:2504.01897.
GRIDSYNTH_THEORY = (3.0, 0.0)


# ---------------------------------------------------------------- hardware
def measured_t_errors():
    """Entanglement infidelity per T gate from the mirror decay fit to the lengths common to all codes, and Lambda_T."""
    data = json.loads(MIRROR_DATA.read_text())
    lengths = data["mirror_snapshot"]["matched_t_counts"]
    rows = {code: mirror_rows(data["mirrors"], code, lengths) for code in CODES}
    eps = {code: mirror_estimate(r)[0] for code, r in rows.items()}
    lam = mirror_ratio(rows["steane"], rows["488"])
    return eps, (lam["value"], lam["lower"], lam["upper"])


# ---------------------------------------------------------------- model
def rotation_infidelity(eps_t, n_t, delta):
    """3(1-p^N_T)/4 + p^N_T delta^2 with Bloch contraction p = 1 - 4 eps_T / 3 per T gate."""
    decay = (1 - 4 * np.asarray(eps_t) / 3) ** np.asarray(n_t)
    return 0.75 * (1 - decay) + decay * np.asarray(delta) ** 2


def fit_t_count(groups):
    """Least-squares N_T = b log2(1/delta) + c on per-setting means."""
    x = [np.mean(np.log2(1 / np.array([r[1] for r in g["samples"]]))) for g in groups]
    y = [np.mean([r[0] for r in g["samples"]]) for g in groups]
    b, c = np.polyfit(x, y, 1)
    return float(b), float(c)


def optimum(eps_t, b, c):
    """delta_opt, N_T and rotation infidelity at the analytic optimum."""
    f = lambda ld: rotation_infidelity(eps_t, b * ld + c, 2.0 ** -ld)
    ld = minimize_scalar(f, bounds=(math.log2(1 / DELTA_MAX), 60.0), method="bounded").x
    return 2.0 ** -ld, b * ld + c, float(f(ld))


def numerical_curve(groups, eps_t):
    """Mean T count, and mean and mean +- standard error of rotation infidelity."""
    rows = []
    for g in groups:
        s = np.array(g["samples"], dtype=float)
        inf = rotation_infidelity(eps_t, s[:, 0], s[:, 1])
        sem = inf.std(ddof=1) / np.sqrt(len(inf))
        rows.append((s[:, 0].mean(), inf.mean(), inf.mean() - sem, inf.mean() + sem))
    return np.array(rows)


def summary(eps, lam, fits):
    rows = {}
    for code, e in list(eps.items()) + [
            (f"projected_d{d}", eps["steane"] * lam[0] ** (-(d - 3) / 2))
            for d in PROJECTED_DISTANCES]:
        entry = {"eps_t": e}
        for method, (b, c) in fits.items():
            delta, n_t, inf = optimum(e, b, c)
            entry[method] = {
                "delta_opt": delta, "t_count_opt": n_t, "rotation_infidelity_opt": inf,
                "max_rotations": {str(t): math.log(1 - t) / math.log(1 - inf)
                                  for t in TARGET_INFIDELITIES}}
        rows[code] = entry
    return rows


# ---------------------------------------------------------------- Frontier post-selection
# Entanglement infidelity per gate is 3/2 of the average infidelity under logical depolarizing noise.
ENTANGLEMENT = 1.5
# Discard rate per T gate quoted in Supp. sec:si_postselection.
Q_STAR = 2e-4
T_SELECTION_DATA = DATA / "t_frontier_postselection.json"
# Ref. liao_magic_2026 (arXiv:2611.22035, Sec. III A) at theta = pi/4; kept here because the results JSON is hash-guarded.
LATTICE_SURGERY_KT = {"errors": 6, "retained": 300462, "retention_fraction": .250}
# Garner et al., arXiv:2611.00404, XY-seed cultivation on ibm_phoenix: 10 of 71,060 accepted in 500,000 attempts.
GARNER_KT = {"errors": 10, "retained": 71060, "retention_fraction": 71060 / 500000}


def frontier_scored_runs(data):
    """Mirror counts of the shots scored by Frontier, which for codes in frontier_scored is an earlier snapshot."""
    scored = data["mirror_snapshot"].get("frontier_scored", [])
    codes = {run["code"] for run in scored}
    # Frontier scores only the lengths run in every code.
    lengths = data["mirror_snapshot"]["matched_t_counts"]
    return [run for run in data["mirrors"] if run["code"] not in codes and run["n_t"] in lengths] + scored


def refresh_frontier_snapshots(source=RAW / "frontier_postselection", hardware=None):
    """Rank the complete shots of every experiment by Frontier uncertainty (figure_data/*_frontier_postselection.json).

    hardware overrides the saved mirror counts that the T-sequence export must match.
    """
    if hardware is None:
        hardware = frontier_scored_runs(json.loads((DATA / "experimental_rotation_results.json").read_text()))
    memory = json.loads((DATA / "memory_decoder_results.json").read_text())["datasets"]
    payloads = {}
    for kind, filename, collection in (("t_sequence", "t_frontier_postselection.json", "runs"),
                                       ("memory", "memory_frontier_postselection.json", "datasets")):
        export_path = source / "data" / kind / "all_experiments.json"
        exported = json.loads(export_path.read_text())
        reference = hardware if kind == "t_sequence" else memory
        length_field = "n_t" if kind == "t_sequence" else "injections"
        expected = {(row["code"], row[length_field]): row for row in reference}
        rows = []
        seen = set()
        for dataset in exported["datasets"]:
            length = dataset["n_t" if kind == "t_sequence" else "n_injections"]
            key = dataset["code"], length
            if key not in expected or key in seen:
                raise ValueError(f"Unexpected or duplicate Frontier experiment: {key}")
            seen.add(key)
            saved = expected[key]
            count = saved["completed"] if kind == "t_sequence" else sum(saved["shots"])
            failures = saved["failures"] if kind == "t_sequence" else sum(saved["failures"]["full_frontier"])
            if dataset["shots_count"] != count or dataset["failures"] != failures:
                raise ValueError(f"Frontier coverage differs from the paper: {key}")
            if kind == "t_sequence" and not dataset["decoding_complete"]:
                raise ValueError(f"Frontier scoring is incomplete: {key}")
            shots = dataset["shots"]
            identity_fields = ("job_item", "shot_id") if kind == "t_sequence" else ("basis", "version", "shot_id")
            if any(len(shots[field]) != count for field in (*identity_fields, "r_D", "logical_error")):
                raise ValueError(f"Frontier per-shot arrays have different lengths: {key}")
            identities = set(zip(*(shots[field] for field in identity_fields)))
            if len(identities) != count:
                raise ValueError(f"Duplicate Frontier shot identities: {key}")
            scores = np.asarray(shots["r_D"], dtype=float)
            errors = np.asarray(shots["logical_error"])
            if (not np.isfinite(scores).all() or (scores < 0).any() or (scores > 1).any()
                    or not np.isin(errors, (0, 1)).all() or int(errors.sum()) != failures):
                raise ValueError(f"Invalid Frontier scores or outcomes: {key}")
            order = np.argsort(-scores, kind="stable")
            row = {"code": key[0], length_field: length,
                   "failure_ranks": np.flatnonzero(errors[order]).tolist(),
                   "top_uncertainties": scores[order][:math.floor(1e-3 * length * count) + 1].tolist()}
            if kind == "t_sequence":
                row.update(scored_shots=count, hardware_complete_shots=count)
            else:
                row["shots"] = count
            rows.append(row)
        if seen != set(expected):
            raise ValueError(f"Missing Frontier experiments: {set(expected) - seen}")
        payloads[filename] = {
            "description": "Complete-shot Frontier uncertainty ranks. Failed shots have zero-based ranks "
                           "after stable sorting by decreasing r_D in exported shot order. Top scores "
                           "cover discard rates through 1e-3 per gate or teleportation.",
            "source": str(export_path.relative_to(ROOT)), "generated": exported["generated"],
            "coverage": "All complete shots match the paper's hardware counts and failure totals.",
            collection: rows,
        }
    for filename, payload in payloads.items():
        (DATA / filename).write_text(json.dumps(payload, indent=1) + "\n")
        print("Refreshed", filename)
