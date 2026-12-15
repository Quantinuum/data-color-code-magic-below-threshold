"""Export a repo cultivation variant (make_circuit('T')) as a plain prep circuit for evaluate_front_1715.py.

DETECTOR/OBSERVABLE lines are dropped (acceptance is the noiseless affine span, as for all
other circuits). Role-exchange SWAPs that the repo treats as ideal (VSWAP) are resolved as
controller relabelings, so they carry no gate or idle noise. [[17,1,5]] circuits are mapped
from the grow/spec frame back to the ft_check_17_1_5 frame used by the decoder.

usage: convert_cultivation.py VARIANT   (one variant per process: the repo modules monkeypatch their base)
"""
import importlib
import sys
from pathlib import Path

import numpy as np

REPO = Path("<workspace>/helios-emulator/Color-code-T-state-verification")
sys.path.insert(0, str(REPO))
import symft  # noqa: E402

OUT = Path(__file__).resolve().parent / "circuits" / "state"
VARIANTS = {
    "cult_1715": ("ft_check_cultivation_17_1_5", "1715"),
    "cult_1715_swap": ("ft_check_cultivation_17_1_5_swap", "1715"),
    "cult_1715_cat": ("ft_check_cultivation_17_1_5_cat", "1715"),
    "cult_1915": ("ft_check_cultivation_19_1_5", "1915"),
    "cult_1915_balanced_rotating": ("ft_check_cultivation_19_1_5_balanced_rotating", "1915"),
    "cult_steane": ("ft_check_cultivation_steane", "steane"),
}


def is_virtual(module_name, pair):
    if module_name.startswith("ft_check_cultivation_17_1_5_"):
        import ft_check_cultivation_17_1_5_swap as swap
        return frozenset(pair) in swap._VIRTUAL_SWAP_PAIRS
    if module_name == "ft_check_cultivation_19_1_5_balanced_rotating":
        return True
    return False


def relabel(lines, mapping):
    out = []
    for line in lines:
        tokens = line.split()
        if not tokens or tokens[0].startswith("#") or tokens[0] == "TICK":
            out.append(line)
            continue
        out.append(" ".join([tokens[0]] + [str(mapping.get(int(t), int(t))) if t.isdigit() else t
                                           for t in tokens[1:]]))
    return out


def resolve_virtual_swaps(lines, module_name):
    where, steps = {}, []
    for line in lines:
        tokens = line.split()
        if tokens and tokens[0] == "SWAP":
            qs = [int(t) for t in tokens[1:]]
            pairs = list(zip(qs[::2], qs[1::2]))
            if all(is_virtual(module_name, p) for p in pairs):
                for a, b in pairs:
                    where[a], where[b] = where.get(b, b), where.get(a, a)
                continue
            if any(is_virtual(module_name, p) for p in pairs):
                sys.exit("mixed virtual/physical SWAP line: " + line)
        steps.append(relabel([line], dict(where))[0])
    # rename physical slots so every logical label ends where it started
    final = {physical: name for name, physical in where.items()}
    return relabel(steps, final), len(where)


def gf2_rank(rows):
    rows = [int("".join(map(str, r)), 2) for r in rows]
    rank = 0
    for bit in reversed(range(max((r.bit_length() for r in rows), default=0))):
        pivot = next((r for r in rows if r >> bit & 1), None)
        if pivot is None:
            continue
        rows = [r ^ pivot if r >> bit & 1 else r for r in rows if r != pivot]
        rank += 1
    return rank


def main():
    variant = sys.argv[1]
    module_name, code = VARIANTS[variant]
    module = importlib.import_module(module_name)
    text = module.make_circuit("T")
    n = symft.Circuit(text).num_measurements
    detectors, body = [], []
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("DETECTOR"):
            row = np.zeros(n, np.uint8)
            for offset in s.split()[1:]:
                row[n + int(offset[4:-1])] ^= 1
            detectors.append(row)
        elif not s.startswith("OBSERVABLE_INCLUDE"):
            body.append(line)
    body, relabeled = resolve_virtual_swaps(body, module_name)
    if code == "1715":
        spec = module.base._STANDARD_TO_SPEC if hasattr(module, "base") else module._STANDARD_TO_SPEC
        body = relabel(body, {s: q for q, s in enumerate(spec)})
    OUT.mkdir(exist_ok=True)
    path = OUT / (variant + ".tsim")
    path.write_text("# %s.make_circuit('T'); virtual SWAPs resolved as relabelings%s\n"
                    % (module_name, "; spec->standard frame" if code == "1715" else "")
                    + "\n".join(body) + "\n")

    rows = np.asarray(symft.Circuit("\n".join(body)).sample(shots=3000, seed=7), np.uint8)
    random_rank = gf2_rank(rows ^ rows[0])
    ops = {}
    for line in body:
        t = line.split()
        if t and not t[0].startswith("#"):
            key = t[0] + ("(rec)" if "rec[" in line else "")
            ops[key] = ops.get(key, 0) + 1
    print("%s code=%s measurements=%d repo_detectors=%d (rank %d) span_constraints=%d "
          "virtual_swap_qubits=%d -> %s\n  %s"
          % (variant, code, n, len(detectors), gf2_rank(detectors), n - random_rank,
             relabeled, path.name, dict(sorted(ops.items()))))


if __name__ == "__main__":
    main()
