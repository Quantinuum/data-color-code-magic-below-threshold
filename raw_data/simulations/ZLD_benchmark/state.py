#!/usr/bin/env python3
"""Magic-state benchmark: discard rate and |T>_L infidelity of a ZLD state-preparation circuit.

Per shot: noisy preparation (explicit Pauli faults) -> accept iff every flag pattern lies in the
noiseless affine span -> ideal inverse encoder (DEC) -> LUT correction from the ideal syndrome ->
T_DAG; H; M on the logical qubit (0 = ideal |T>_L).
"""

import argparse
import json
import math
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

import common as c

CASES = {
    "steane": ("steane", "state/steane.tsim"),
    "zld_1715_1r1": ("1715", "state/zld_1715_1r1.tsim"),
    "zld_1715_2r2": ("1715", "state/zld_1715_2r2.tsim"),
    "front_1715_02": ("1715", "state/front_1715_02.tsim"),
    "front_1715_09": ("1715", "state/front_1715_09.tsim"),
    "round14_1715_s2": ("1715", "state/round14_1715_s2.tsim"),
    "round14_1715_s5": ("1715", "state/round14_1715_s5.tsim"),
    "researcher10_1715": ("1715", "state/researcher10_1715.tsim"),
    "researcher21_1715": ("1715", "state/researcher21_1715.tsim"),
    "researcher48_1715_reset": ("1715", "state/researcher48_1715_reset.tsim"),
    "researcher104_1715_reset": ("1715", "state/researcher104_1715_reset.tsim"),
    "researcher113_1715_reset": ("1715", "state/researcher113_1715_reset.tsim"),
    "researcher167_1715_reset": ("1715", "state/researcher167_1715_reset.tsim"),
    "variant_1715_reset": ("1715", "state/variant_1715_reset.tsim"),
    "circuitbest_1715_reset": ("1715", "state/circuitbest_1715_reset.tsim"),
    "quantinuum_1715": ("1715", "state/quantinuum_1715.tsim"),
    "quantinuum_1715_parallel": ("1715", "state/quantinuum_1715_parallel.tsim"),
    "cult_1715": ("1715", "state/cult_1715.tsim"),
    "cult_1715_swap": ("1715", "state/cult_1715_swap.tsim"),
    "cult_1715_cat": ("1715", "state/cult_1715_cat.tsim"),
    "zld_1915_1r1": ("1915", "state/zld_1915_1r1.tsim"),
    "zld_1915_2r2": ("1915", "state/zld_1915_2r2.tsim"),
    "zld_1915_1r1_swap": ("1915", "state/zld_1915_1r1_swap.tsim"),
    "zld_1915_2r2_swap": ("1915", "state/zld_1915_2r2_swap.tsim"),
    "front_1915_01": ("1915", "state/front_1915_01.tsim"),
    "round12_1915_s3": ("1915", "state/round12_1915_s3.tsim"),
    "researcher11_1915": ("1915", "state/researcher11_1915.tsim"),
    "strict_1915": ("1915", "state/strict_1915.tsim"),
    "search1013b_1915": ("1915", "state/search1013b_1915.tsim"),
    "researcher199_1915_reset": ("1915", "state/researcher199_1915_reset.tsim"),
    "optimal_1915_reset": ("1915", "state/optimal_1915_reset.tsim"),
    "optimal_1915_clean": ("1915", "state/optimal_1915_clean.tsim"),
    "optimal_1915_noframe": ("1915", "state/optimal_1915_noframe.tsim"),
    "cult_1915": ("1915", "state/cult_1915.tsim"),
    "cult_1915_balanced_rotating": ("1915", "state/cult_1915_balanced_rotating.tsim"),
}


def circuit_text(template, sites, faults, correction, code):
    xc, zc = correction
    return "\n".join(c.with_faults(template, sites, faults) + code.DEC
                     + ["M %d" % q for q in code.anc]
                     + (["X %d" % code.enc] if xc else []) + (["Z %d" % code.enc] if zc else [])
                     + code.tail("T"))


def evaluate(template, sites, faults, nflags, reference, shots, seed, code):
    """(accepted, failures, fallback_shots, raw_accepted, raw_failures, detected_accepted,
    detected_failures) for `shots` shots sharing one fault configuration. Raw = no LUT correction:
    fail unless DEC output is |T>|0..0>. Detected = discard nonzero syndrome, no correction."""
    def sample(correction):
        text = circuit_text(template, sites, faults, correction, code)
        return np.asarray(c.symft.Circuit(text).sample(shots=shots, seed=seed), np.uint8)

    prefix = nflags + len(code.anc)

    def accept_and_decode(rows):
        return (c.accepted_rows(rows[:, :nflags], reference),
                c.decode_table(rows[:, nflags:prefix], code))

    # one copy per correction, same seed: each accepted shot is scored on its own correction
    first = sample(c.CORRECTIONS[0])
    accepted, choice = accept_and_decode(first)
    if not accepted.any():
        return 0, 0, 0, 0, 0, 0, 0
    raw_accepted = int(accepted.sum())
    clean = accepted & ~first[:, nflags:prefix].any(axis=1)
    raw = int((accepted & ~(clean & (first[:, -1] == 0))).sum())
    detected = (int(clean.sum()), int((clean & (first[:, -1] == 1)).sum()))
    rows = [first] + [sample(x) for x in c.CORRECTIONS[1:]]
    if all(np.array_equal(first[:, :prefix], other[:, :prefix]) for other in rows[1:]):
        logical = np.stack([r[:, -1] for r in rows], axis=1)[accepted, choice[accepted]]
        return int(accepted.sum()), int(logical.sum()), 0, raw_accepted, raw, *detected
    # symft consumed randomness differently across copies: keep, from each copy, only its own
    # accepted shots whose decoded correction equals that copy's correction (unbiased)
    kept = fails = 0
    for index, own in enumerate(rows):
        own_accepted, own_choice = accept_and_decode(own)
        keep = own_accepted & (own_choice == index)
        kept += int(keep.sum())
        fails += int(own[keep, -1].sum())
    return kept, fails, shots, raw_accepted, raw, *detected


def task(arguments):
    case, p, shots, seed, init_all, model = arguments
    code_name, path = CASES[case]
    code = c.load_code(code_name)
    prep = c.read_circuit(c.CIRCUITS / path)
    if init_all:
        prep = c.reset_unreset(prep)
    nflags, reference = c.reference_flags(prep)
    template, sites = c.fault_sites(c.noisy(prep, p, model) if p > 0 else prep)
    rng = np.random.default_rng(seed)
    totals = np.zeros(7, np.int64)
    for faults, count in c.sample_configurations(sites, shots, rng).items():
        totals += evaluate(template, sites, faults, nflags, reference, count,
                           int(rng.integers(2**31)), code)
    return tuple(int(x) for x in totals)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=sorted(CASES))
    parser.add_argument("--p", type=float, default=8e-4)
    parser.add_argument("--shots", type=int, default=20_000_000)
    parser.add_argument("--batch", type=int, default=50_000)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--workers", type=int, default=90)
    parser.add_argument("--as-built", action="store_true",
                        help="do not add resets (init error) on qubits the circuit never resets")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--noise", choices=c.NOISE_MODELS, default="standard",
                        help="scaled: 1q, reset and idle rates also scale with p (equal at p=8e-4); "
                             "ali: fixed device-inspired Helios-alpha model (--p > 0 only "
                             "switches it on)")
    args = parser.parse_args()

    started = time.monotonic()
    batches = math.ceil(args.shots / args.batch)
    seeds = np.random.SeedSequence([args.seed, 0]).generate_state(batches)
    jobs = [(args.case, args.p, min(args.batch, args.shots - i * args.batch), int(s), not args.as_built,
             args.noise) for i, s in enumerate(seeds)]
    with ProcessPoolExecutor(max_workers=min(args.workers, batches)) as pool:
        parts = list(pool.map(task, jobs))
    accepted, failures, fallback, raw_accepted, raw, det_accepted, det_failures = (
        sum(x[i] for x in parts) for i in range(7))
    result = {
        "kind": "state", "case": args.case, "code": CASES[args.case][0],
        "circuit": CASES[args.case][1], "p": args.p, "noise_model": args.noise,
        "noise": c.noise_parameters(args.p, args.noise),
        "init_error_on_all_qubits": not args.as_built, "seed": args.seed, "shots": args.shots,
        "accepted": accepted, "discard_rate": 1 - accepted / args.shots,
        "logical_failures": failures, "infidelity": failures / accepted if accepted else None,
        "infidelity_interval95": c.clopper_pearson(failures, accepted) if accepted else None,
        "raw_accepted": raw_accepted, "raw_failures": raw,
        "raw_infidelity": raw / raw_accepted if raw_accepted else None,
        "raw_infidelity_interval95": c.clopper_pearson(raw, raw_accepted) if raw_accepted else None,
        "detected_accepted": det_accepted, "detected_failures": det_failures,
        "detected_discard_rate": 1 - det_accepted / args.shots,
        "detected_infidelity": det_failures / det_accepted if det_accepted else None,
        "detected_infidelity_interval95":
            c.clopper_pearson(det_failures, det_accepted) if det_accepted else None,
        "fallback_shots": fallback, "seconds": time.monotonic() - started,
    }
    print(json.dumps(result))
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
