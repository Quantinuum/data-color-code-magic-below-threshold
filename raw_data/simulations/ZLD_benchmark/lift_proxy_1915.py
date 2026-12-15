#!/usr/bin/env python3
"""Lift a searcher-edited Clifford proxy of zld_1915_1r1_swap (T -> S, T_DAG -> S_DAG) back to Clifford+T.

The searcher may rewrite the proxy with identities that hold only because S is Clifford, so lines
cannot be matched against the baseline. Instead the T slots are found structurally:
  1. exp(-i pi/4 Z19 Z36 Z9) rewritten as `CZ 36 9; S 36; S 9; CZ 19 36; CZ 19 9; S 19` has no
     pi/8 analogue; it is replaced by the baseline gadget `CX 19 36; CX 36 9; T 9; CX 36 9; CX 19 36`.
  2. In every check block on data qubit q (`... H q; CZ a q; ... H q; <g> q; H q ...`, a = 0 or 4),
     the S/S_DAG just before `H q; CZ a q` and the gate between the next two H on q become T/T_DAG.
Always confirm the result with `state.py <case> --p 0` (100% accepted, 0 failures).

usage: lift_proxy_1915.py PROXY.tsim OUT.tsim
"""

import sys
from pathlib import Path

ZZZ_PROXY = ["CZ 36 9", "S 36", "S 9", "CZ 19 36", "CZ 19 9", "S 19"]
ZZZ_T = ["CX 19 36", "CX 36 9", "T 9", "CX 36 9", "CX 19 36"]
CHECK_ANCILLAS = ("0", "4")
LIFT = {"S": "T", "S_DAG": "T_DAG"}


def lift(lines):
    c = list(lines)
    starts = [i for i in range(len(c)) if c[i:i + len(ZZZ_PROXY)] == ZZZ_PROXY]
    for i in reversed(starts):
        c[i:i + len(ZZZ_PROXY)] = ZZZ_T

    def on(j, q):
        return q in c[j].split()[1:]

    slots = []
    for j, line in enumerate(c):
        k = line.split()
        if k[0] != "CZ" or k[1] not in CHECK_ANCILLAS:
            continue
        q = k[2]
        before = [p for p in range(j) if on(p, q)]
        after = [p for p in range(j + 1, len(c)) if on(p, q)]
        assert c[before[-1]] == "H " + q and c[before[-2]].split()[0] in LIFT, (q, c[before[-2]])
        h1, h2 = [p for p in after if c[p] == "H " + q][:2]
        middle = [p for p in after if h1 < p < h2]
        assert len(middle) == 1 and c[middle[0]].split()[0] in LIFT, (q, [c[p] for p in middle])
        slots += [before[-2], middle[0]]
    for s in slots:
        gate, q = c[s].split()
        c[s] = "%s %s" % (LIFT[gate], q)
    return c, len(starts), len(slots) // 2


def main():
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    proxy = [l.strip() for l in src.read_text().splitlines() if l.strip() and not l.startswith("#")]
    lifted, nzzz, nblocks = lift(proxy)
    nt = sum(l.split()[0] in ("T", "T_DAG") for l in lifted)
    header = ["# Clifford+T lift of the Clifford proxy %s (lift_proxy_1915.py):" % src,
              "# %d ZZZ gadget(s) restored, %d check blocks lifted, T-count %d." % (nzzz, nblocks, nt)]
    out.write_text("\n".join(header + lifted) + "\n")
    print("wrote %s: %d ZZZ gadget(s), %d check blocks, T-count %d" % (out, nzzz, nblocks, nt))


if __name__ == "__main__":
    main()
