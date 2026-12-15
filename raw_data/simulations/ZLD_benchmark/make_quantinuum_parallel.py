#!/usr/bin/env python3
"""Quantinuum Hom-code |T>_L protocol with our verification stage in place of theirs.

Keeps noiseless_state_prep.clifft up to the end of the X_L feed-forward (Steane magic state,
17-qubit |+>_L, homomorphic CNOTs) and replaces the flagged logical check + 6 X / 2 Z flagged
stabiliser checks with the scheme of our researcher circuits:
  - two independent logical checks inside one shared T_DAG..T sandwich per data qubit, each a
    2-member cat with a 9/8 split, the two splits different;
  - weight-4 checks on one bare ancilla (X: A, B, D, F; Z: B, F), weight-8 X checks (E, G) on a
    2-member cat.
Per data qubit the order is always logical legs, T, X legs, Z legs, so the circuit equals running
the checks one after another (exact by construction). A random search over leg orders and splits
keeps the candidate with the smallest depth (common.depth with initialisation resets).
Writes Quantinuum/noiseless_state_prep_parallel.clifft (Hom wires, DETECTORs) and
circuits/state/quantinuum_1715_parallel.tsim (wires 0-16 relabelled with WIRE_TO_488).
"""

import random
import sys
from pathlib import Path

import numpy as np

import common as c

SRC = Path("<workspace>/helios-emulator-2/Quantinuum/noiseless_state_prep.clifft")
OUT_HOM = SRC.with_name("noiseless_state_prep_parallel.clifft")
OUT_488 = c.CIRCUITS / "state" / "quantinuum_1715_parallel.tsim"
KEEP_UNTIL = "end_half_Bell_Z_measurement_and_XL_feedforward"
WIRE_TO_488 = [5, 8, 12, 15, 9, 11, 13, 10, 3, 14, 7, 16, 1, 4, 0, 2, 6]
DATA = range(17)
# Quantinuum's checked generators (Hom wires; 17_1_5_Hom.json mapped with hom17_to_wire)
X_CHECKS = {"A": [0, 2, 12, 13], "B": [1, 3, 12, 13], "D": [4, 5, 12, 13], "F": [10, 11, 14, 15],
            "E": [2, 3, 4, 6, 13, 14, 15, 16], "G": [2, 3, 4, 7, 12, 14, 15, 16]}
Z_CHECKS = {"B": [1, 3, 12, 13], "F": [10, 11, 14, 15]}
LOGICAL_CATS = [(17, 18), (19, 20)]
X_ANC = {"A": (21,), "B": (22,), "D": (23,), "F": (24,), "E": (25, 26), "G": (27, 28)}
Z_ANC = {"B": (29,), "F": (30,)}


def prefix():
    lines = []
    for line in SRC.read_text().splitlines():
        lines.append(line)
        if KEEP_UNTIL in line:
            return lines
    raise ValueError("marker %r not found" % KEEP_UNTIL)


def split(rng, qubits, members):
    q = list(qubits)
    rng.shuffle(q)
    size = -(-len(q) // members)
    return [q[i * size:(i + 1) * size] for i in range(members)]


def verification(rng):
    """One candidate verification stage (list of instructions, measurements tagged '# check')."""
    ops = ["T_DAG %d" % q for q in DATA]
    legs = []                                   # (member, data) inside the sandwich
    for cat in LOGICAL_CATS:
        ops += ["R %d %d" % cat, "H %d" % cat[0], "CX %d %d" % cat]
        for member, part in zip(cat, split(rng, DATA, len(cat))):
            legs += [(member, q) for q in part]
    rng.shuffle(legs)
    remaining = {q: 2 for q in DATA}
    for member, q in legs:
        ops.append("CX %d %d" % (member, q))
        remaining[q] -= 1
        if not remaining[q]:
            ops.append("T %d" % q)
    for cat in LOGICAL_CATS:
        ops += ["CX %d %d" % cat, "H %d" % cat[0], "M %d" % cat[0], "M %d" % cat[1]]

    def checks(table, ancillas, x_type):
        body, opened, closing = [], [], []
        legs = []
        for name, support in table.items():
            anc = ancillas[name]
            opened += ["R " + " ".join(map(str, anc))] + (["H %d" % anc[0]] if x_type else [])
            if len(anc) == 2:
                opened.append("CX %d %d" % anc if x_type else "CX %d %d" % anc[::-1])
            for member, part in zip(anc, split(rng, support, len(anc))):
                legs += [(member, q) for q in part]
            close = (["CX %d %d" % anc] if len(anc) == 2 and x_type else
                     ["CX %d %d" % anc[::-1]] if len(anc) == 2 else [])
            close += (["H %d" % anc[0]] if x_type else []) + ["M %d" % a for a in anc]
            closing += close
        rng.shuffle(legs)
        body = ["CX %d %d" % ((m, q) if x_type else (q, m)) for m, q in legs]
        return opened, body, closing

    xo, xb, xc = checks(X_CHECKS, X_ANC, True)
    zo, zb, zc = checks(Z_CHECKS, Z_ANC, False)
    return ops + xo + zo + xb + zb + xc + zc


def strip(lines):
    return [l.split("#")[0].strip() for l in lines
            if l.split("#")[0].strip() and l.split()[0] not in ("TICK", "DETECTOR")]


def main(trials=20000, seed=1):
    rng = random.Random(seed)
    head = prefix()
    best = None
    for _ in range(trials):
        tail = verification(rng)
        d = c.depth(c.reset_unreset(strip(head) + tail))
        if best is None or d < best[0]:
            best = (d, tail)
    depth, tail = best
    full = strip(head) + tail
    rows = np.asarray(c.symft.Circuit("\n".join(full)).sample(shots=2000, seed=11), np.uint8)
    n_new = sum(len(l.split()) - 1 for l in tail if l.startswith("M "))
    new = rows[:, -n_new:]
    assert not new.any(), "a new check is not deterministically 0 in the noiseless circuit"
    hom = head + ["TICK  # begin_parallel_verification"]
    for l in tail:
        hom.append(l)
        if l.startswith("M "):
            hom.append("DETECTOR rec[-1]")
    OUT_HOM.write_text("\n".join(hom) + "\n")
    relabel = lambda l: " ".join([l.split()[0]] + [t if not t.isdigit() or int(t) > 16
                                                   else str(WIRE_TO_488[int(t)]) for t in l.split()[1:]])
    header = ["# %s from %s" % (OUT_HOM.name, OUT_HOM),
              "# Generated by make_quantinuum_parallel.py; wires 0-16 relabelled Hom -> ft_check_17_1_5."]
    OUT_488.write_text("\n".join(header + [relabel(l) for l in full]) + "\n")
    print("depth %d (all %d new measurements deterministic 0); wrote %s and %s"
          % (depth, n_new, OUT_HOM, OUT_488))


if __name__ == "__main__":
    main(*map(int, sys.argv[1:]))
