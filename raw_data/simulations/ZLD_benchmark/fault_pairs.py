#!/usr/bin/env python3
"""Low-order fault enumeration for a state-preparation circuit.

Every single fault and every pair of faults (on different sites) is inserted explicitly and run
through the same acceptance + LUT decoding as state.py, with `--shots` simulator shots per
configuration (the T gates make outcomes random). With the scaled noise model every fault
probability is proportional to p, so

    infidelity = c1 p + c2 p^2 + O(p^3),
    c1 = sum_i w_i f_i,   c2 = sum_{i<j} w_i w_j f_ij,

where w = (event probability) / p and f = P(accepted and logical failure | those faults).
"""

import argparse
import json
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

import common as c
import state

G = {}


def setup(path, code_name, p):
    prep = c.reset_unreset(c.read_circuit(c.CIRCUITS / path))
    G["code"] = c.load_code(code_name)
    G["nflags"], G["reference"] = c.reference_flags(prep)
    G["template"], G["sites"] = c.fault_sites(c.noisy(prep, p, "scaled"))
    G["events"] = [(i, choice) for i, (_, kind, _, _) in enumerate(G["sites"])
                   for choice in range(15 if kind == "DEPOLARIZE2" else 3 if kind == "DEPOLARIZE1" else 1)]


def event_weight(event, p):
    _, kind, _, probability = G["sites"][event[0]]
    return probability / (15 if kind == "DEPOLARIZE2" else 3 if kind == "DEPOLARIZE1" else 1) / p


def failure(faults, shots, seed, metric="lut"):
    """(P(accepted and fail), P(accepted)) for one fault configuration.

    metric="detected": also discard any nonzero final syndrome, no correction (= a noiseless
    extra stabilizer round with postselection)."""
    accepted, fails, _, raw_accepted, _, det_accepted, det_failures = state.evaluate(
        G["template"], G["sites"], faults, G["nflags"], G["reference"], shots, seed, G["code"])
    if metric == "detected":
        return det_failures / shots, det_accepted / shots
    if not accepted:
        return 0.0, raw_accepted / shots
    return fails / accepted * raw_accepted / shots, raw_accepted / shots


def worker(arguments):
    path, code_name, p, first_indices, shots, order, metric = arguments
    setup(path, code_name, p)
    events, hits = G["events"], []
    for a in first_indices:
        partners = [None] if order == 1 else range(a + 1, len(events))
        for b in partners:
            if b is not None and events[a][0] == events[b][0]:
                continue                                  # one site gives one Pauli, not two
            faults = (events[a],) if b is None else (events[a], events[b])
            f, acc = failure(faults, shots, seed=a * 100003 + (b or 0), metric=metric)
            if f > 0:
                hits.append((a, b, f, acc))
    return hits


def describe(event):
    position, kind, qubits, _ = G["sites"][event[0]]
    if kind == "DEPOLARIZE2":
        pauli = "".join(c.PAULIS_2[event[1]])
    elif kind == "DEPOLARIZE1":
        pauli = c.PAULIS_1[event[1]]
    else:
        pauli = {"X_ERROR": "X", "Z_ERROR": "Z", "M": "flip"}[kind]
    gate = G["template"][position - 1] if position else "start"
    return f"{kind}:{pauli}@{','.join(qubits)} after '{gate}' (line {position})"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("circuit", help="path under circuits/, e.g. state/researcher167_1715_reset.tsim")
    parser.add_argument("--code", default="1715")
    parser.add_argument("--p", type=float, default=8e-4, help="only sets the fault weights' scale")
    parser.add_argument("--shots", type=int, default=32)
    parser.add_argument("--workers", type=int, default=90)
    parser.add_argument("--metric", choices=("lut", "detected"), default="lut",
                        help="detected: noiseless extra stabilizer round, discard nonzero syndrome")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()

    setup(args.circuit, args.code, args.p)
    n = len(G["events"])
    w = np.array([event_weight(e, args.p) for e in G["events"]])
    print(f"{len(G['sites'])} fault sites, {n} single events, {n * (n - 1) // 2} pairs")

    result = {"circuit": args.circuit, "code": args.code, "shots_per_config": args.shots,
              "metric": args.metric, "noise": c.noise_parameters(args.p, "scaled")}
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for order in (1, 2):
            started = time.monotonic()
            jobs = [(args.circuit, args.code, args.p, list(range(k, n, args.workers * 4)), args.shots, order,
                     args.metric) for k in range(args.workers * 4)]
            hits = [h for part in pool.map(worker, jobs) for h in part]
            coeff = sum(f * w[a] * (w[b] if b is not None else 1.0) for a, b, f, _ in hits)
            print(f"\norder {order}: {len(hits)} failing configurations, c{order} = {coeff:.4g}"
                  f"  ({time.monotonic() - started:.0f}s)")
            top = sorted(hits, key=lambda h: -h[2] * w[h[0]] * (w[h[1]] if h[1] is not None else 1))
            for a, b, f, acc in top[:15]:
                label = describe(G["events"][a]) + ("" if b is None else "  +  " + describe(G["events"][b]))
                print(f"  f={f:.3f} weight={w[a] * (w[b] if b is not None else 1):.3g}  {label}")
            result[f"order{order}"] = {"failing": len(hits), "coefficient": coeff,
                                       "configs": [[int(a), None if b is None else int(b), f, acc]
                                                   for a, b, f, acc in hits]}
            if order == 1 and hits:
                print("  single faults can fail: the circuit is not fault tolerant at first order")
    if args.out:
        args.out.write_text(json.dumps(result, indent=1))
        print(f"\nwrote {args.out}")


if __name__ == "__main__":
    main()
