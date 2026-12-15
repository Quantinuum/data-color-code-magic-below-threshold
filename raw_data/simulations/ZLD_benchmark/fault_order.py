#!/usr/bin/env python3
"""Fault distance of a |T>_L preparation: the fewest faults that give an accepted logical failure.

1. Every single fault (each noise site x each Pauli it can apply) is simulated on its own.
2. A full noisy state run is repeated, and every fault configuration that yields an accepted
   failure is logged; each one is then shrunk to a minimal failing subset (all subsets of size
   1 and 2 are tried).
A failure is "accepted and wrong after ideal LUT recovery", exactly as in state.py. Faults are
reported by kind so that very-low-probability locations (readout flips) can be told apart.

usage: fault_order.py CASE CODE [--shots N] [--seed S] [--workers W] [--out JSON]
"""

import argparse
import itertools
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor

import numpy as np

import common as c
import state as s

P = 8e-4
CHOICES = {"DEPOLARIZE1": 3, "DEPOLARIZE2": 15}
G = {}


def setup(case, code_name):
    s.CASES.setdefault(case, (code_name, "state/%s.tsim" % case))
    code = c.load_code(code_name)
    prep = c.reset_unreset(c.read_circuit(c.CIRCUITS / s.CASES[case][1]))
    nflags, reference = c.reference_flags(prep)
    template, sites = c.fault_sites(c.noisy(prep, P))
    G.update(code=code, nflags=nflags, reference=reference, template=template, sites=sites)


def failure_rate(faults, shots=256, seed=12345):
    accepted, failures = s.evaluate(G["template"], G["sites"], tuple(faults), G["nflags"],
                                    G["reference"], shots, seed, G["code"])[:2]
    return failures / accepted if accepted else 0.0


def single(index):
    kind = G["sites"][index][1]
    return [(index, choice, failure_rate([(index, choice)]))
            for choice in range(CHOICES.get(kind, 1))]


def noisy_batch(arguments):
    shots, seed = arguments
    rng = np.random.default_rng(seed)
    bad = []
    for faults, count in c.sample_configurations(G["sites"], shots, rng).items():
        if not faults:
            continue
        result = s.evaluate(G["template"], G["sites"], faults, G["nflags"], G["reference"],
                            count, int(rng.integers(2**31)), G["code"])
        if result[1]:
            bad.append(faults)
    return bad


def minimal(faults):
    for k in (1, 2):
        for subset in itertools.combinations(faults, k):
            if failure_rate(subset, shots=512) > 0:
                return list(subset)
    return list(faults)


def describe(faults):
    return [{"site": i, "kind": G["sites"][i][1], "qubits": G["sites"][i][2], "choice": ch}
            for i, ch in faults]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("case")
    ap.add_argument("code")
    ap.add_argument("--shots", type=int, default=64_000_000)
    ap.add_argument("--batch", type=int, default=50_000)
    ap.add_argument("--seed", type=int, default=20262201)
    ap.add_argument("--workers", type=int, default=90)
    ap.add_argument("--out")
    args = ap.parse_args()
    setup(args.case, args.code)
    sites = G["sites"]
    with ProcessPoolExecutor(args.workers, initializer=setup, initargs=(args.case, args.code)) as pool:
        singles = [r for rows in pool.map(single, range(len(sites)), chunksize=8) for r in rows]
        bad1 = [(i, ch, rate) for i, ch, rate in singles if rate > 0]
        seeds = np.random.SeedSequence(args.seed).generate_state(args.shots // args.batch)
        logged = [f for b in pool.map(noisy_batch, [(args.batch, int(x)) for x in seeds]) for f in b]
        minimal_sets = list(pool.map(minimal, logged))
    weights = Counter(len(f) for f in logged)
    min_weights = Counter(len(m) for m in minimal_sets)
    pairs = {tuple(sorted(m)) for m in minimal_sets if len(m) == 2}
    report = {
        "case": args.case, "p": P, "fault_sites": len(sites),
        "single_faults_tested": len(singles),
        "single_faults_causing_accepted_failure": [describe([(i, ch)])[0] | {"rate": r} for i, ch, r in bad1],
        "noisy_shots": args.shots, "failing_configurations": len(logged),
        "faults_per_failing_configuration": dict(sorted(weights.items())),
        "minimal_failing_subset_sizes": dict(sorted(min_weights.items())),
        "distinct_minimal_failing_pairs": [describe(list(p)) for p in sorted(pairs)],
    }
    text = json.dumps(report, indent=1)
    if args.out:
        open(args.out, "w").write(text + "\n")
    print("sites %d | single faults tested %d | single faults that fail: %d"
          % (len(sites), len(singles), len(bad1)))
    print("failing configurations in %d noisy shots: %d | faults per config %s | minimal subset sizes %s"
          % (args.shots, len(logged), dict(sorted(weights.items())), dict(sorted(min_weights.items()))))
    for p in sorted(pairs):
        print("  minimal failing pair:", [(d["kind"], d["qubits"]) for d in describe(list(p))])


if __name__ == "__main__":
    main()
