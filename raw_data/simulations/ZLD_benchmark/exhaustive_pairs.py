#!/usr/bin/env python3
"""Exhaustive weight-2 fault check of a |T>_L preparation (distance-5 test: no pair may fail).

Every pair of single faults (noise site x Pauli choice, two different sites) is simulated with
fault_order.failure_rate. A pair "fails" if any accepted shot is a logical failure after ideal
LUT recovery, exactly as in state.py.

usage: exhaustive_pairs.py CASE CODE [--shots N] [--workers W] [--out JSON]
"""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor

import fault_order as f


def faults():
    return [(i, ch) for i, site in enumerate(f.G["sites"])
            for ch in range(f.CHOICES.get(site[1], 1))]


def row(arguments):
    a, shots = arguments
    singles = faults()
    first = singles[a]
    return [(first, second) for second in singles[a + 1:]
            if second[0] != first[0] and f.failure_rate([first, second], shots=shots) > 0]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("case")
    ap.add_argument("code")
    ap.add_argument("--shots", type=int, default=64)
    ap.add_argument("--workers", type=int, default=90)
    ap.add_argument("--out")
    args = ap.parse_args()
    f.setup(args.case, args.code)
    singles = faults()
    sites = f.G["sites"]
    with ProcessPoolExecutor(args.workers, initializer=f.setup, initargs=(args.case, args.code)) as pool:
        bad = [p for rows in pool.map(row, [(a, args.shots) for a in range(len(singles))])
               for p in rows]
    prob = lambda i, ch: sites[i][3] / f.CHOICES.get(sites[i][1], 1)
    report = {
        "case": args.case, "p": f.P, "single_faults": len(singles),
        "pairs_tested": sum(1 for a in range(len(singles)) for b in singles[a + 1:]
                            if b[0] != singles[a][0]),
        "failing_pairs": len(bad),
        "failing_pair_probability": sum(prob(*x) * prob(*y) for x, y in bad),
        "pairs": [f.describe([x, y]) + [prob(*x) * prob(*y)] for x, y in bad],
    }
    print("%s: %d single faults, %d pairs tested, %d failing pairs, total probability %.3e"
          % (args.case, report["single_faults"], report["pairs_tested"], len(bad),
             report["failing_pair_probability"]))
    for x, y in bad:
        print("  ", f.describe([x, y]), "%.2e" % (prob(*x) * prob(*y)))
    if args.out:
        json.dump(report, open(args.out, "w"), indent=1)


if __name__ == "__main__":
    main()
