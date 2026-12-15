#!/usr/bin/env python3
"""Single logical-T gate (x1) by teleportation with a native |+>_L input and a ZLD |T>_L resource.

Protocol (blocks of n data qubits: A = input, B = resource; shared scratch ancillas from 2n):
    native FT |+>_L on A  and  ZLD |T>_L on B      (prepared in that order, noisy)
    TICK; transversal CX(B -> A)                    (noisy)
    measure A in Z (noisy readout), decode logical Z with the code LUT -> m
    if m = 1: transversal X then logical S on B      (noisy)
    ideal DEC on B, LUT correction, T_DAG; H; M      (0 = T|+>_L, i.e. the gate succeeded)
The native |+>_L input is the Guppy FT |0>_L preparation conjugated by H on every qubit
(X-basis resets/measurements, reversed CX), so no transversal H layer precedes the teleportation.
Discard = shots rejected by the input or resource flags (noiseless affine span).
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
ZERO_INPUT = {"steane": "input/zero_steane_guppy.tsim", "1715": "input/zero_1715_guppy.tsim",
              "1915": "input/zero_1915_guppy.tsim"}
# logical S = S on every qubit except these, which get S_DAG
S_DAG_QUBITS = {"1715": (), "1915": (8,), "steane": tuple(range(7))}


def x_basis_version(zero_lines):
    """H^n C H^n: R -> R;H, M -> H;M, CX reversed, H kept; adjacent H pairs cancel."""
    out, pending = [], set()

    def flush(qubits):
        hs = [q for q in qubits if q in pending]
        if hs:
            out.append("H " + " ".join(map(str, hs)))
            pending.difference_update(hs)

    for line in zero_lines:
        tokens = line.split()
        op, qubits = tokens[0], [int(t) for t in tokens[1:]]
        if op == "R":
            pending.difference_update(qubits)
            out.append(line)
            pending.update(qubits)
        elif op == "H":
            pending.symmetric_difference_update(qubits)
        elif op == "M":
            pending.symmetric_difference_update(qubits)
            flush(qubits)
            out.append(line)
        elif op == "CX":
            flush(qubits)
            out.append("CX " + " ".join("%d %d" % (b, a) for a, b in zip(qubits[::2], qubits[1::2])))
        else:
            raise ValueError(line)
    flush(sorted(pending))
    return out


def move(lines, n_data, data_offset, scratch_offset):
    """Map data qubits 0..n-1 to data_offset+q and every other qubit to the scratch region."""
    out = []
    for line in lines:
        tokens = line.split()
        if not tokens or tokens[0].startswith("#") or tokens[0] == "TICK":
            continue
        mapped = [t if not t.isdigit() else
                  str(data_offset + int(t) if int(t) < n_data else scratch_offset + int(t) - n_data)
                  for t in tokens[1:]]
        out.append(" ".join([tokens[0]] + mapped))
    return out


class Protocol:
    def __init__(self, case, p, input_kind="native_plus", schedule="shared_ancillas", model="standard"):
        code_name, resource = CASES[case]
        self.code = code = c.load_code(code_name)
        n = self.n = code.N_DATA
        self.a, self.b, scratch = 0, n, 2 * n
        zero = c.read_circuit(c.CIRCUITS / ZERO_INPUT[code_name])
        plus = (x_basis_version(zero) if input_kind == "native_plus"
                else zero + ["H " + " ".join(map(str, range(n)))])
        self.input = move(plus, n, self.a, scratch)
        if schedule in ("parallel", "aligned"):
            # separate ancillas so the two preparations can overlap in time
            scratch += max(int(t) for l in plus for t in l.split()[1:]) - n + 1
        self.resource = c.reset_unreset(move(c.read_circuit(c.CIRCUITS / resource), n, self.b, scratch))
        teleport = ["CX %d %d" % (self.b + q, self.a + q) for q in range(n)]
        if p == 0:
            pre = self.input + self.resource + teleport
        elif schedule in ("shared_ancillas", "parallel"):
            pre = c.noisy(self.input + self.resource + ["TICK"] + teleport, p, model)
        elif schedule == "sequential" and model != "standard":
            # A's tail idle and the wait for B form one gap (coherent idling grows as gap^2)
            pre = (c.noisy_then_wait(self.input, [self.a + q for q in range(n)],
                                     c.depth(self.resource), p, model)
                   + c.noisy(self.resource, p, model) + c.noisy(teleport, p, model))
        elif schedule == "sequential":
            # |+>_L finishes first and dephases while the whole |T>_L preparation runs
            wait = min(0.5, c.depth(self.resource) * c.P_IDLE_Z_PER_LAYER)
            pre = (c.noisy(self.input, p)
                   + ["Z_ERROR(%r) %s" % (wait, " ".join(str(self.a + q) for q in range(n)))]
                   + c.noisy(self.resource, p) + c.noisy(teleport, p))
        else:
            # aligned: the shorter preparation starts late so both finish together (no waiting)
            pre = c.noisy(self.input, p, model) + c.noisy(self.resource, p, model) + c.noisy(teleport, p, model)
        self.nflags, self.reference = c.reference_flags(self.input + self.resource)
        self.n_input_flags, self.input_reference = c.reference_flags(self.input)
        self.resource_reference = c.reference_flags(self.resource)[1]
        self.branch_column = self.nflags
        measure = []
        for q in range(n):
            if p > 0:
                measure.append("X_ERROR(%g) %d" % (c.readout_error(p, model), self.a + q))
            measure.append("M %d" % (self.a + q))
        self.template, self.sites = c.fault_sites(pre + measure)
        s_dag = S_DAG_QUBITS[code_name]
        feedforward = (["X %d" % (self.b + q) for q in range(n)]
                       + ["%s %d" % ("S_DAG" if q in s_dag else "S", self.b + q) for q in range(n)])
        self.ff_template, self.ff_sites = c.fault_sites(c.noisy(feedforward, p, model) if p > 0 else feedforward)
        self.final_column = self.nflags + n
        self.checks = [[q for q in range(n) if (row >> q) & 1] for row in code.PARITY_CHECK_MATRIX]
        self.logical = [q for q in range(n) if (code.LOGICAL_PAULI >> q) & 1]

    def assemble(self, faults, ff_faults, branch, correction):
        body = c.with_faults(self.template, self.sites, faults)
        if branch:
            body += c.with_faults(self.ff_template, self.ff_sites, ff_faults)
        enc = self.b + self.code.enc
        xc, zc = correction
        body += move(self.code.DEC, self.n, self.b, self.b)
        body += (["X %d" % enc] if xc else []) + (["Z %d" % enc] if zc else [])
        body += ["T_DAG %d" % enc, "H %d" % enc, "M %d" % enc]
        body += ["M %d" % (self.b + q) for q in self.code.anc]
        return "\n".join(body)

    def branch_of(self, rows):
        """Decoded logical-Z outcome of the transversal Z measurement of block A."""
        block = rows[:, self.branch_column:self.branch_column + self.n]
        syndrome = np.zeros(len(rows), np.int64)
        for index, qubits in enumerate(self.checks):
            syndrome |= (np.bitwise_xor.reduce(block[:, qubits], axis=1).astype(np.int64) << index)
        raw = np.bitwise_xor.reduce(block[:, self.logical], axis=1)
        flips = {s: self.code._bit(self.code.LOOKUP_TABLE_FLIPS, int(s)) for s in np.unique(syndrome)}
        return raw ^ np.array([flips[s] for s in syndrome], np.uint8)

    def evaluate(self, faults, ff_faults, shots, seed):
        """(accepted, input-flags accepted, resource-flags accepted, scored shots, failures among
        scored) for one fault configuration.

        Eight same-seed copies (branch x correction); each copy scores only the shots whose own
        decoded branch and correction match it, so every shot is scored exactly once in
        expectation even if symft consumes randomness differently between copies.
        """
        flags_accepted = input_accepted = resource_accepted = kept = failures = 0
        k = self.n_input_flags
        for branch in (0, 1):
            for index, correction in enumerate(c.CORRECTIONS):
                text = self.assemble(faults, ff_faults, branch, correction)
                rows = np.asarray(c.symft.Circuit(text).sample(shots=shots, seed=seed), np.uint8)
                accepted = c.accepted_rows(rows[:, :self.nflags].copy(), self.reference)
                if branch == 0 and index == 0:
                    flags_accepted = int(accepted.sum())
                    input_accepted = int(c.accepted_rows(rows[:, :k].copy(), self.input_reference).sum())
                    resource_accepted = int(c.accepted_rows(rows[:, k:self.nflags].copy(),
                                                            self.resource_reference).sum())
                    if not flags_accepted:
                        return 0, input_accepted, resource_accepted, 0, 0
                syndrome = rows[:, self.final_column + 1:]
                keep = (accepted & (self.branch_of(rows) == branch)
                        & (c.decode_table(syndrome, self.code) == index))
                kept += int(keep.sum())
                failures += int(rows[keep, self.final_column].sum())
        return flags_accepted, input_accepted, resource_accepted, kept, failures


def task(arguments):
    case, p, shots, seed, input_kind, schedule, model = arguments
    protocol = Protocol(case, p, input_kind, schedule, model)
    rng = np.random.default_rng(seed)
    configurations = c.sample_configurations(protocol.sites + protocol.ff_sites, shots, rng)
    n_main = len(protocol.sites)
    totals = np.zeros(5, np.int64)
    for faults, count in configurations.items():
        main = tuple(f for f in faults if f[0] < n_main)
        ff = tuple((i - n_main, choice) for i, choice in faults if i >= n_main)
        totals += protocol.evaluate(main, ff, count, int(rng.integers(2**31)))
    return tuple(int(x) for x in totals)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=sorted(CASES))
    parser.add_argument("--p", type=float, default=8e-4)
    parser.add_argument("--noise", choices=c.NOISE_MODELS, default="standard",
                        help="ali = fixed device-inspired Helios-alpha model (--p > 0 only "
                             "switches it on)")
    parser.add_argument("--shots", type=int, default=1_000_000)
    parser.add_argument("--batch", type=int, default=2_000)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--workers", type=int, default=90)
    parser.add_argument("--input", choices=("native_plus", "zero_then_h"), default="native_plus",
                        help="zero_then_h = old benchmark input (|0>_L prep + transversal H); "
                             "the scheduler delays that H to the teleportation, so the input "
                             "waits as |0>_L (immune to Z idling) -- for comparison only")
    parser.add_argument("--schedule", default="shared_ancillas",
                        choices=("shared_ancillas", "parallel", "sequential", "aligned"),
                        help="shared_ancillas: both preparations start at t=0 but share scratch "
                             "ancillas; parallel: separate ancillas, both start at t=0; "
                             "sequential: |T>_L starts after |+>_L is done; aligned: separate "
                             "ancillas and both finish together (no waiting)")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()

    started = time.monotonic()
    batches = math.ceil(args.shots / args.batch)
    seeds = np.random.SeedSequence(args.seed).generate_state(batches)
    jobs = [(args.case, args.p, min(args.batch, args.shots - i * args.batch), int(s), args.input,
             args.schedule, args.noise) for i, s in enumerate(seeds)]
    with ProcessPoolExecutor(max_workers=min(args.workers, batches)) as pool:
        parts = list(pool.map(task, jobs))
    accepted, input_accepted, resource_accepted, kept, failures = (
        sum(x[i] for x in parts) for i in range(5))
    result = {
        "kind": "gate_1T_x1", "case": args.case, "code": CASES[args.case][0],
        "resource": CASES[args.case][1], "input": args.input,
        "schedule": args.schedule, "p": args.p, "noise_model": args.noise,
        "noise": c.noise_parameters(args.p, args.noise), "seed": args.seed, "shots": args.shots,
        "accepted": accepted, "discard_rate": 1 - accepted / args.shots,
        "input_discard_rate": 1 - input_accepted / args.shots,
        "resource_discard_rate": 1 - resource_accepted / args.shots, "scored_shots": kept,
        "logical_failures": failures, "logical_error_rate": failures / kept if kept else None,
        "interval95": c.clopper_pearson(failures, kept) if kept else None,
        "seconds": time.monotonic() - started,
    }
    print(json.dumps(result))
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
