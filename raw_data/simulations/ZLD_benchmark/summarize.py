#!/usr/bin/env python3
"""Pool the result files in results/ and print the state and gate tables (Lambda relative to Steane)."""

import json
from collections import defaultdict
from pathlib import Path

from scipy.stats import beta

RESULTS = Path(__file__).resolve().parent / "results"
ORDER = ["steane", "zld_1715_1r1", "zld_1715_2r2", "front_1715_02", "front_1715_09",
         "round14_1715_s2", "round14_1715_s5", "researcher10_1715", "researcher21_1715",
         "researcher48_1715_reset", "researcher104_1715_reset", "researcher113_1715_reset",
         "researcher167_1715_reset", "variant_1715_reset", "circuitbest_1715_reset",
         "quantinuum_1715", "quantinuum_1715_parallel", "cult_1715", "cult_1715_swap", "cult_1715_cat",
         "zld_1915_1r1", "zld_1915_2r2", "zld_1915_1r1_swap", "zld_1915_2r2_swap", "front_1915_01",
         "round12_1915_s3", "researcher11_1915", "strict_1915", "search1013b_1915",
         "researcher199_1915_reset", "optimal_1915_reset", "optimal_1915_clean", "optimal_1915_noframe",
         "optimal_1915_noframe_withR6M6", "cult_1915", "cult_1915_balanced_rotating"]


def clopper_pearson(k, n):
    return (float(beta.ppf(0.025, k, n - k + 1)) if k else 0.0,
            float(beta.isf(0.025, k + 1, n - k)) if k < n else 1.0)


def pooled(kind, condition):
    """{(case, condition): [shots, accepted, scored, failures, files]} summed over seeds."""
    groups = defaultdict(lambda: [0, 0, 0, 0, 0])
    for path in sorted((RESULTS / kind).glob("*.json")):
        r = json.loads(path.read_text())
        # The *_withR6M6 files ran an earlier optimal_1915_noframe.tsim that still had its "R 6; M 6"
        # reset check; they are kept apart from the optimal_1915_noframe runs.
        case = r["case"] + ("_withR6M6" if "_withR6M6" in path.name else "")
        g = groups[(case, condition(r))]
        g[0] += r["shots"]
        g[1] += r["accepted"]
        g[2] += r.get("scored_shots", r["accepted"])
        g[3] += r["logical_failures"]
        g[4] += 1
    return groups


def order(case):
    """Position in ORDER; cases not listed there follow in alphabetical order."""
    return (ORDER.index(case), "") if case in ORDER else (len(ORDER), case)


def table(title, groups):
    print("\n" + title)
    print("| case | condition | runs | shots | accepted | failures | error | 95% CI | discard | Lambda |")
    print("|---|---|---:|---:|---:|---:|---:|---|---:|---:|")
    steane = {cond: g[3] / g[2] for (case, cond), g in groups.items() if case == "steane" and g[3]}
    for (case, cond), (shots, accepted, scored, failures, runs) in sorted(
            groups.items(), key=lambda item: (item[0][1], order(item[0][0]))):
        rate = failures / scored
        low, high = clopper_pearson(failures, scored)
        lam = steane[cond] / rate if cond in steane and failures else float("nan")
        print("| %s | %s | %d | %d | %d | %d | %.3e | [%.2e, %.2e] | %.2f%% | %.1f |"
              % (case, cond, runs, shots, accepted, failures, rate, low, high,
                 100 * (1 - accepted / shots), lam))


def main():
    table("STATE (|T>_L infidelity)",
          pooled("state", lambda r: "init error on all qubits" if r["init_error_on_all_qubits"]
                 else "as built"))
    table("GATE (single T by teleportation, x1)",
          pooled("gate", lambda r: "input %s, %s" % (r["input"], r.get("schedule", "shared_ancillas"))))


if __name__ == "__main__":
    main()
