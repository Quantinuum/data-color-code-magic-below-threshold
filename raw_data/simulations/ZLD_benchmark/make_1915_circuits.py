#!/usr/bin/env python3
"""Build the [[19,1,5]] superdense circuits used here from the repo's SymFT sources.

TPP gadgets are expanded exactly as ft_check_19_1_5.prep_lines does:
    TPP(_DAG) Za*Zb -> CX a b; T(_DAG) b; CX a b        (exp(-/+ i pi/8 Z Z))
    TPP(_DAG) Yq    -> S_DAG q; H q; T(_DAG) q; H q; S q (exp(-/+ i pi/8 Y))
For the balanced role-exchange ("_swap") versions every SWAP is an ideal controller
relabelling: later operations are renamed instead of applying a gate, so SWAPs carry no
gate or idle noise, and the final renaming puts every logical label back on its own qubit.
"""

import re
import sys
from pathlib import Path

REPO = Path("<workspace>/helios-emulator/Color-code-T-state-verification")
OUT = Path(__file__).resolve().parent / "circuits" / "state"
SOURCES = {
    "zld_1915_1r1": "t_state_1915_1r1_superdense_ft.tsim",
    "zld_1915_2r2": "t_state_1915_2r2_superdense_ft.tsim",
    "zld_1915_1r1_swap": "t_state_1915_1r1_superdense_ft_balanced_swap.tsim",
    "zld_1915_2r2_swap": "t_state_1915_2r2_superdense_ft_balanced_swap.tsim",
}
ZZ = re.compile(r"^\s*TPP(_DAG)?\s+Z(\d+)\*Z(\d+)\s*$")
Y = re.compile(r"^\s*TPP(_DAG)?\s+Y(\d+)\s*$")


def expand_tpp(lines):
    out = []
    for line in lines:
        if m := ZZ.match(line):
            t = "T_DAG" if m.group(1) else "T"
            out += ["CX %s %s" % m.group(2, 3), "%s %s" % (t, m.group(3)), "CX %s %s" % m.group(2, 3)]
        elif m := Y.match(line):
            t, q = ("T_DAG" if m.group(1) else "T"), m.group(2)
            out += ["S_DAG " + q, "H " + q, "%s %s" % (t, q), "H " + q, "S " + q]
        elif line.strip() and not line.startswith("#"):
            out.append(line)
    return out


def relabel(line, mapping):
    tokens = line.split()
    return " ".join([tokens[0]] + [str(mapping.get(int(t), int(t))) if t.isdigit() else t
                                   for t in tokens[1:]])


def resolve_swaps(lines):
    where, steps = {}, []
    for line in lines:
        tokens = line.split()
        if tokens[0] == "SWAP":
            qs = [int(t) for t in tokens[1:]]
            for a, b in zip(qs[::2], qs[1::2]):
                where[a], where[b] = where.get(b, b), where.get(a, a)
            continue
        steps.append(line if tokens[0] == "TICK" else relabel(line, where))
    final = {physical: name for name, physical in where.items()}
    return [line if line == "TICK" else relabel(line, final) for line in steps]


def main():
    for case in sys.argv[1:] or SOURCES:
        source = REPO / SOURCES[case]
        lines = resolve_swaps(expand_tpp(source.read_text().splitlines()))
        header = "# %s with TPP expanded%s\n" % (
            source.name, "; SWAPs resolved as ideal relabellings" if case.endswith("_swap") else "")
        (OUT / (case + ".tsim")).write_text(header + "\n".join(lines) + "\n")
        print(case, len(lines), "lines")


if __name__ == "__main__":
    main()
