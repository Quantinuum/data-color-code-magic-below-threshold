#!/usr/bin/env python3
"""What each measurement of the final Clifford section of a [[19,1,5]] |T>_L circuit measures.

The section after the last T/T_DAG is Clifford. Every measurement there is propagated back to the
start of the section (fresh qubits start in |0>), and the resulting Pauli on the live qubits is
written as a product of the code's stabilizer generators, the logical operators and the remaining
(cat / ancilla) qubits. The code generators at the section start are obtained by propagating the
standard STABILIZERS from the final data block 0..18 back through the same section.

usage: stabilizer_readout.py CIRCUIT
"""

import sys

import numpy as np
import stim

sys.path.insert(0, "codes")
import ft_check_19_1_5 as code  # noqa: E402

N = code.N_DATA
DATA = {9} | set(range(19, 37))     # Candidate 2 data block entering the final section
ONEQ = {"H", "S", "S_DAG", "X", "Y", "Z", "SQRT_X", "SQRT_X_DAG"}


def section(lines):
    ops = [l.split() for l in lines if l.strip() and not l.startswith("#")]
    last_t = max(i for i, o in enumerate(ops) if o[0] in ("T", "T_DAG"))
    live = {q for o in ops[:last_t + 1] for q in o[1:]}
    return ops[last_t + 1:], live


def build(ops, live):
    """Unitary stim circuit of the section; qubits reset inside it get fresh labels."""
    name, fresh, nxt = {}, set(), [1000]
    circ, meas = stim.Circuit(), []
    for o in ops:
        g, qs = o[0], o[1:]
        if g == "R":
            for q in qs:
                name[q] = nxt[0]
                fresh.add(nxt[0])
                nxt[0] += 1
            continue
        ids = []
        for q in qs:
            if q not in live and q not in name:      # first use: implicit reset to |0>
                name[q] = nxt[0]
                fresh.add(nxt[0])
                nxt[0] += 1
            ids.append(name.get(q, int(q)))
        if g == "M":
            meas += [(q, i) for q, i in zip(qs, ids)]
            continue
        circ.append(g, ids)
    return circ, meas, name, fresh


def pauli_rows(ps, qubits):
    x = np.array([[p[q] in (1, 2) for q in qubits] for p in ps], dtype=np.uint8)
    z = np.array([[p[q] in (2, 3) for q in qubits] for p in ps], dtype=np.uint8)
    return np.hstack([x, z])


def solve(A, b):
    """x with x @ A = b over GF(2), or None."""
    A, b = A.copy() % 2, b.copy() % 2
    rows, cols = A.shape
    aug = np.hstack([A.T, b[:, None]])
    piv, r = [], 0
    for c in range(rows):
        p = next((i for i in range(r, cols) if aug[i, c]), None)
        if p is None:
            continue
        aug[[r, p]] = aug[[p, r]]
        for i in range(cols):
            if i != r and aug[i, c]:
                aug[i] ^= aug[r]
        piv.append(c)
        r += 1
    if any(aug[i, -1] for i in range(r, cols)):
        return None
    x = np.zeros(rows, dtype=np.uint8)
    for i, c in enumerate(piv):
        x[c] = aug[i, -1]
    return x


def main():
    global DATA
    if len(sys.argv) > 2:
        DATA = {int(q) for q in sys.argv[2].split(",")}
    ops, live = section(open(sys.argv[1]).read().splitlines())
    circ, meas, name, fresh = build(ops, live)
    width = max([int(q) for q in live] + list(fresh) + [int(o[1]) for o in ops if len(o) > 1]) + 1
    circ.append("I", [width - 1])
    inv = stim.Tableau.from_circuit(circ).inverse()

    def back(p):
        ps = stim.PauliString(width)
        for q, c in p.items():
            ps[q] = c
        return inv(ps)

    final = [name.get(str(q), q) for q in range(N)]          # data block at the end
    # the unitary includes the closing frame layer after the last M, so back-propagating the
    # standard generators from the final block gives the code at the section start
    full_inv = inv

    def code_op(s):
        ps = stim.PauliString(width)
        for k, ch in enumerate(s):
            if ch != "I":
                ps[final[k]] = "_XYZ".index(ch)
        return full_inv(ps)

    first = {}
    for o in ops:
        for q in o[1:]:
            first.setdefault(q, o[0])
    start_live = sorted(int(q) for q in live if first.get(q) not in ("R", None))
    gens = [code_op(s) for s in code.STABILIZERS]
    logs = [code_op(code.X_LOGICALS[0]), code_op(code.Z_LOGICALS[0])]
    names = ["S%d(%s)" % (k, "X" if k < 9 else "Z") for k in range(18)] + ["X_L", "Z_L"]
    data0 = sorted({q for g in gens + logs for q in start_live if g[q]})
    print("live at section start:", start_live)
    extra = [q for q in start_live if q not in DATA]
    for k, g in enumerate(gens):
        bad = [f for f in fresh if f < width and g[f] in (1, 2)]
        if bad:
            print("warning: generator %d has X/Y on fresh qubits %s" % (k, bad))
    basis = gens + logs
    B = pauli_rows(basis, start_live)
    single = []
    for q in extra:
        for c in (1, 3):
            ps = stim.PauliString(width)
            ps[q] = c
            single.append(ps)
            names.append("%s%d" % ("X" if c == 1 else "Z", q))
    B = np.vstack([B, pauli_rows(single, start_live)])
    M = B.copy()
    r = 0
    for c in range(M.shape[1]):
        p = next((i for i in range(r, len(M)) if M[i, c]), None)
        if p is None:
            continue
        M[[r, p]] = M[[p, r]]
        for i in range(len(M)):
            if i != r and M[i, c]:
                M[i] ^= M[r]
        r += 1
    print("basis rows %d, GF(2) rank %d (decomposition %s)"
          % (len(B), r, "unique" if r == len(B) else "NOT unique"))

    print("section: %d ops, %d measurements, %d fresh qubits; live at start: %s"
          % (len(ops), len(meas), len(fresh), start_live))
    for q, i in meas:
        p = back({i: 3})
        if any(p[f] in (1, 2) for f in fresh if f < width):
            print("M %-3s random (anticommutes with a fresh |0>)" % q)
            continue
        x = solve(B, pauli_rows([p], start_live)[0])
        if x is None:
            print("M %-3s not in span: %s" % (q, p))
            continue
        terms = [names[k] for k in range(len(names)) if x[k]]
        code_terms = [t for t in terms if t.startswith("S") or t.endswith("_L")]
        other = [t for t in terms if t not in code_terms]
        print("M %-3s = %s%s" % (q, " * ".join(code_terms) or "1",
                                  ("   x  " + " ".join(other)) if other else ""))


if __name__ == "__main__":
    main()
