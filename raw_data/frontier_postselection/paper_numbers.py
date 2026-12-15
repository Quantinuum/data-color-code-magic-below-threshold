"""Numbers for the supplement's Frontier-uncertainty post-selection text and table (Supp. Tab. 9).

    python paper_numbers.py

Reads the per-shot T-sequence data in data/t_sequence/all_experiments.json (acquisition order).
"""

import json
import math
from pathlib import Path

import numpy as np
from scipy.stats import beta

EXPORT = Path(__file__).resolve().parent / "data/t_sequence/all_experiments.json"
ONE_SIGMA = math.erf(1 / math.sqrt(2))


def main() -> None:
    export = json.loads(EXPORT.read_text())
    q_star = export["q_star"]
    data = {}
    for dataset in export["datasets"]:
        shots = dataset["shots"]
        data[dataset["code"], dataset["n_t"]] = tuple(
            np.array(shots[field]) for field in ("r_D", "logical_error", "live_flagged"))

    print("Per experiment (Table 9): S, E, discarded, retained E, F_mirror and error per T before / after")
    selected = {}
    for (code, num_t), (r, error, _) in data.items():
        shots, errors = len(r), int(error.sum())
        discard = math.floor(q_star * num_t * shots)
        kept = np.argsort(-r, kind="stable")[discard:]
        kept_errors = int(error[kept].sum())
        selected[code, num_t] = (shots, errors, discard, kept_errors)
        print(
            f"  {code:6s} {num_t:3d} T: S={shots:5d} E={errors:3d} | discard {discard:3d} ({discard / shots:.2%}) -> "
            f"E={kept_errors:3d} of S={shots - discard:5d} | {cell(errors, shots, num_t)}  ->  "
            f"{cell(kept_errors, shots - discard, num_t)}"
        )

    print("\nFailures by score (all scored mirror shots)")
    r_all = np.concatenate([d[0] for d in data.values()])
    e_all = np.concatenate([d[1] for d in data.values()])
    low, high = r_all < 1e-3, r_all >= 0.5
    print(f"  {len(r_all)} shots in {len(data)} experiments; r_D < 1e-3: {e_all[low].sum()} failures of {low.sum()}; "
          f"r_D >= 1/2: {e_all[high].sum()} of {high.sum()}")

    print("\nCalibration: sum of r_D vs observed failures")
    for key, (r, error, _) in data.items():
        print(f"  {key}: predicted {r.sum():.1f}, observed {error.sum()}")

    fractions = [discard / shots for shots, _, discard, _ in selected.values()]
    print(f"\nDiscard fractions at q*: {min(fractions):.2%} -- {max(fractions):.2%}")

    print("\nLambda_T = pooled Steane / pooled other-code error per T (rates use the retained shots)")
    for other in ("488", "666"):
        lengths = sorted(n for c, n in selected if c == other)
        for subset in {tuple(lengths), tuple(n for n in lengths if n <= 80)}:
            if not subset:
                continue
            before = [pooled(selected, code, subset, after=False) for code in ("steane", other)]
            after = [pooled(selected, code, subset, after=True) for code in ("steane", other)]
            print(f"  steane vs {other}, N_T {subset}: before {lambda_text(*before[0], *before[1])}"
                  f" | after {lambda_text(*after[0], *after[1])}")

    print("\nRanking vs erasure flags: discard as many shots as erasure filtering does")
    for (code, num_t), (r, error, flagged) in data.items():
        count = int(flagged.sum())
        kept = np.argsort(-r, kind="stable")[count:]
        print(f"  {code:6s} {num_t:3d} T: {count} flagged ({count / len(r):.1%}); erasure filtering leaves "
              f"{error[flagged == 0].sum()} failures, ranking by r_D leaves {error[kept].sum()}")


def cell(errors: int, shots: int, num_t: int) -> str:
    return f"F={1 - errors / shots:.4f} err/T={errors / (shots * num_t):.2e}"


def pooled(selected: dict, code: str, lengths: tuple, after: bool) -> tuple[int, int]:
    """(failures, T gates) pooled over the given sequence lengths."""
    errors = gates = 0
    for num_t in lengths:
        shots, e, discard, kept_e = selected[code, num_t]
        errors += kept_e if after else e
        gates += num_t * (shots - discard if after else shots)
    return errors, gates


def lambda_text(e3: int, g3: int, e5: int, g5: int) -> str:
    """Ratio of Poisson rates with a one-sigma Clopper-Pearson interval conditional on the total count."""
    n = e3 + e5
    lo = beta.ppf((1 - ONE_SIGMA) / 2, e3, n - e3 + 1) if e3 > 0 else 0.0
    hi = beta.ppf(1 - (1 - ONE_SIGMA) / 2, e3 + 1, n - e3) if e3 < n else 1.0
    to_ratio = lambda p: p / (1 - p) * g5 / g3
    value = (e3 / g3) / (e5 / g5) if e5 else math.inf
    return f"{value:.2f} +{to_ratio(hi) - value:.2f} -{value - to_ratio(lo):.2f} ({e3}/{g3} vs {e5}/{g5})"


if __name__ == "__main__":
    main()
