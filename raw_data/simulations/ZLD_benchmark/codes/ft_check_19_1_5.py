#!/usr/bin/env python3
"""
ft_check_19_1_5.py
==================
Closed-loop feed-forward benchmark for the [[19,1,5]] 6.6.6 (hexagonal) color-code
T-state preparation under a Helios-style circuit noise model.

Per Monte-Carlo shot:
  1. SUPERDENSE fault-tolerant prep of |T_L>  (encoder + magic injection
     exp(-i pi/8 Z2 Z9) + C(H)-based T_op verification + superdense stabilizer round).
     Every TPP / TPP_DAG Pauli-product rotation is expanded to EXACT Clifford+T
     (symft treats native SPP[T] only as a Clifford proxy, so we expand):
        TPP Za*Zb   -> CX a b ; T b ; CX a b
        TPP Yq      -> S_DAG q ; H q ; T q ; H q ; S q     (= exp(-i pi/8 Y))
        (T_DAG variants use T_DAG).
     Helios circuit noise is self-sampled into explicit Pauli errors so every shot
     is a deterministic Clifford+T circuit that symft evaluates exactly.
  2. Noiseless INVERSE ENCODER  ->  logical qubit lands on qubit 3 (ENCODING_QUBIT),
     the 18 stabilizer syndromes land on the other qubits (single-qubit Z reads).
  3. Decode the syndrome with the guppy-qec color_666_d5 lookup table
     (LOOKUP_TABLE_FLIPS, 9 stabilizers, 512 syndromes, max_weight=3)
     -> logical X_L and Z_L corrections.
  4. Apply the X / Z correction on qubit 3 *before* T_dag  (feed-forward),
     then T_dag; H; measure  -> should read 0 (|+>) if corrected.
  5. Fault-tolerant post-selection on the prep's verification detectors.

Reports raw (no correction) vs feed-forward-corrected logical error rate.
The X-type correction is the crucial one: it CANNOT be done in post-processing
(T_dag turns an uncorrected X error into a coin-flip); it must be a real gate
before T_dag, which is what this script does.

Requires:  symft (Clifford+T sampler)  +  numpy.   Optional:  tqdm (progress bar).
Run with the python that has symft, e.g.:
    python ft_check_19_1_5.py
Optionally:  ... ft_check_19_1_5.py  P  N  SB  SEED
    P    physical error rate (default: sweep 1e-3, 2e-3, 4e-3, 6e-3, 8e-3)
    N    number of Monte-Carlo shots (default 1e5)
    SB   readout repeats per shot to resolve random outcomes (default 8)
    SEED rng seed (default 0)
"""

import json
import os
import re
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import symft

RESULTS_DIR = Path(__file__).resolve().parent / "Results"
if os.environ.get("FT_RESULTS_SUBDIR"):
    RESULTS_DIR /= os.environ["FT_RESULTS_SUBDIR"]

MEASUREMENT_ERROR_RATIO = float(os.environ.get("FT_MEASUREMENT_ERROR_RATIO", "0.001"))

# Optional progress bar: `pip install tqdm`. Falls back to a no-op if absent.
try:
    from tqdm import tqdm
except ImportError:  # pragma: no cover

    def tqdm(iterable=None, **kwargs):
        return iterable if iterable is not None else range(0)

# ===========================================================================
# Embedded data  ([[19,1,5]] 6.6.6 hexagonal color code)
# ===========================================================================
N_DATA = 19
N_STAB = 9            # 9 X-stabilizers (= 9 Z-stabilizers, self-dual); 18 total
ENC = 3         # ENCODING_QUBIT: the logical qubit lands here after decoding

# ---- inverse-encoder gate lists (encoder_19_1_5) --------------------------
H_QUBITS = [2, 4, 5, 8, 9, 10, 12, 14, 17]
CNOT_LIST = [(10, 3), (8, 7), (5, 3), (4, 0), (10, 13), (17, 11), (5, 8), (4, 7), (12, 6), (0, 3), (7, 16), (13, 15), (8, 11), (9, 6), (3, 1), (16, 18), (15, 17), (14, 11), (8, 9), (3, 6), (2, 1), (17, 18), (5, 3), (14, 16), (12, 15), (9, 13), (6, 10), (11, 7), (2, 4), (1, 0)]
STABILIZERS = ['XXXIXIIIIIIIIIIIIII', 'IIIXIXXIXXIIXIIIIII', 'IIIIIIIXIIIXIIXIXII', 'IXXXIXIIIIIIIIIIIII', 'IIIIIIXIIXXIIXIIIII', 'IIIIIIIIXIIXXIXXIXI', 'IIXIXXIXXIIXIIIIIII', 'IIIIIIIIIXIIXXIXIII', 'IIIIIIIIIIIIIIXIXXX', 'ZZZIZIIIIIIIIIIIIII', 'IIIZIZZIZZIIZIIIIII', 'IIIIIIIZIIIZIIZIZII', 'IZZZIZIIIIIIIIIIIII', 'IIIIIIZIIZZIIZIIIII', 'IIIIIIIIZIIZZIZZIZI', 'IIZIZZIZZIIZIIIIIII', 'IIIIIIIIIZIIZZIZIII', 'IIIIIIIIIIIIIIZIZZZ']
X_LOGICALS = ['XXIXIIXIIIXIIIIIIII']
Z_LOGICALS = ['ZZIZIIZIIIZIIIIIIII']

# ---- guppy-qec color_666_d5 lookup table (verbatim) -----------------------
# PARITY_CHECK_MATRIX: 9 X-stabilizers, bit-packed (qubit q -> bit q).
# LOGICAL_PAULI = 1099.  LOOKUP_TABLE_FLIPS: 8x64 bits = 512 syndromes.
PARITY_CHECK_MATRIX = [23, 4968, 84096, 46, 9792, 186624, 2484, 45568, 475136]
LOGICAL_PAULI = 1099
LOOKUP_TABLE_FLIPS = [18445220730161698434, 24040993797597481, 1423910759956485, 18422801821210116010, 24037669240923682, 18446631412422384008, 18422818335611355050, 0]

# Fixed balanced superdense ownership and globally disjoint role exchanges.
# SWAP denotes an ideal controller-level ion-role remap, not a physical gate.
BALANCED_SWAP_MATCHING = (
    (0, 19), (2, 20), (7, 21), (14, 22), (1, 23), (3, 24),
    (6, 25), (10, 26), (12, 27), (13, 28), (16, 29), (17, 30),
    (8, 31), (9, 32), (15, 33), (11, 34), (4, 35), (5, 36),
)

_BALANCED_CNOT_REPLACEMENTS = {
    "CX 6 32": "CX 6 31",
    "CX 31 9": "CX 32 9",
    "CX 31 5": "CX 32 5",
    "CX 32 12": "CX 31 12",
    "CX 32 6": "CX 31 6",
    "CX 32 8": "CX 31 8",
    "CX 12 34": "CX 12 33",
    "CX 33 14": "CX 34 14",
    "CX 33 8": "CX 34 8",
    "CX 34 15": "CX 33 15",
    "CX 34 17": "CX 33 17",
    "CX 34 12": "CX 33 12",
    "CX 8 36": "CX 8 35",
    "CX 35 7": "CX 36 7",
    "CX 35 2": "CX 36 2",
    "CX 36 11": "CX 35 11",
    "CX 36 8": "CX 35 8",
    "CX 36 4": "CX 35 4",
}

# ---- the superdense fault-tolerant prep circuit (|T_L>), verbatim ---------
PREP_TSIM = '# Generated by qasm_to_tsim.py — exact Clifford+T H-state prep; n_data=19\nH 0\nH 4\nH 5\nH 8\nH 9\nH 10\nH 11\nH 13\nH 16\nH 17\nCX 17 14\nCX 9 6\nCX 10 12\nCX 14 7\nCX 11 18\nCX 8 2\nCX 4 2\nCX 5 3\nCX 7 4\nCX 9 15\nCX 16 18\nCX 0 1\nCX 8 12\nCX 0 5\nCX 0 12\nCX 13 10\nCX 6 18\nCX 8 11\nCX 18 17\nCX 10 6\nCX 12 15\nCX 4 0\nCX 0 2\nTPP Z2*Z9\nCX 0 2\nCX 5 2\nCX 13 9\nCX 16 14\nCX 2 1\nCX 11 7\n# ENCODER_END n_data=19\nTICK\nX 0\nX 1\nX 2\nX 3\nX 4\nX 5\nX 6\nX 7\nX 8\nX 9\nX 10\nX 11\nX 12\nX 13\nX 14\nX 15\nX 16\nX 17\nX 18\nH 0\nH 1\nH 2\nH 3\nH 4\nH 5\nH 6\nH 7\nH 8\nH 9\nH 10\nH 11\nH 12\nH 13\nH 14\nH 15\nH 16\nH 17\nH 18\nS_DAG 0\nS_DAG 1\nS_DAG 2\nS_DAG 3\nS_DAG 4\nS_DAG 5\nS_DAG 6\nS_DAG 7\nS_DAG 9\nS_DAG 10\nS_DAG 11\nS_DAG 12\nS_DAG 13\nS_DAG 14\nS_DAG 15\nS_DAG 16\nS_DAG 17\nS_DAG 18\nS 8\nR 19\nR 20\nR 21\nR 22\nH 19\nCX 19 21\nCX 19 20\nCX 19 21\nM 21\nR 21\n# BEGIN_CH 19 0\nTPP_DAG Y0\nCZ 19 0\nTPP Y0\n# END_CH\n# BEGIN_CH 19 1\nTPP_DAG Y1\nCZ 19 1\nTPP Y1\n# END_CH\n# BEGIN_CH 19 2\nTPP_DAG Y2\nCZ 19 2\nTPP Y2\n# END_CH\n# BEGIN_CH 19 3\nTPP_DAG Y3\nCZ 19 3\nTPP Y3\n# END_CH\n# BEGIN_CH 19 4\nTPP_DAG Y4\nCZ 19 4\nTPP Y4\n# END_CH\n# BEGIN_CH 19 5\nTPP_DAG Y5\nCZ 19 5\nTPP Y5\n# END_CH\n# BEGIN_CH 19 6\nTPP_DAG Y6\nCZ 19 6\nTPP Y6\n# END_CH\n# BEGIN_CH 19 7\nTPP_DAG Y7\nCZ 19 7\nTPP Y7\n# END_CH\n# BEGIN_CH 19 8\nTPP_DAG Y8\nCZ 19 8\nTPP Y8\n# END_CH\n# BEGIN_CH 19 9\nTPP_DAG Y9\nCZ 19 9\nTPP Y9\n# END_CH\n# BEGIN_CH 20 10\nTPP_DAG Y10\nCZ 20 10\nTPP Y10\n# END_CH\n# BEGIN_CH 20 11\nTPP_DAG Y11\nCZ 20 11\nTPP Y11\n# END_CH\n# BEGIN_CH 20 12\nTPP_DAG Y12\nCZ 20 12\nTPP Y12\n# END_CH\n# BEGIN_CH 20 13\nTPP_DAG Y13\nCZ 20 13\nTPP Y13\n# END_CH\n# BEGIN_CH 20 14\nTPP_DAG Y14\nCZ 20 14\nTPP Y14\n# END_CH\n# BEGIN_CH 20 15\nTPP_DAG Y15\nCZ 20 15\nTPP Y15\n# END_CH\n# BEGIN_CH 20 16\nTPP_DAG Y16\nCZ 20 16\nTPP Y16\n# END_CH\n# BEGIN_CH 20 17\nTPP_DAG Y17\nCZ 20 17\nTPP Y17\n# END_CH\n# BEGIN_CH 20 18\nTPP_DAG Y18\nCZ 20 18\nTPP Y18\n# END_CH\nCX 19 20\nM 20\nH 19\nM 19\nTICK\nR 19\nR 20\nR 21\nR 22\nR 23\nR 24\nR 25\nR 26\nR 27\nR 28\nR 29\nR 30\nR 31\nR 32\nR 33\nR 34\nR 35\nR 36\nH 19\nH 21\nH 23\nH 25\nH 27\nH 29\nH 31\nH 33\nH 35\nCX 19 20\nCX 21 22\nCX 23 24\nCX 25 26\nCX 27 28\nCX 29 30\nCX 31 32\nCX 33 34\nCX 35 36\nTICK\nCX 1 19\nCX 16 22\nCX 3 24\nCX 15 28\nCX 8 31\nCX 17 33\nCX 11 35\nCX 2 20\nCX 7 21\nCX 5 24\nCX 18 30\nCX 6 32\nCX 12 34\nCX 8 36\nCX 4 20\nCX 2 23\nCX 10 26\nCX 13 28\nCX 9 32\nCX 14 34\nCX 5 36\nCX 0 19\nCX 14 22\nCX 1 23\nCX 9 25\nCX 16 29\nCX 12 31\nCX 15 33\nCX 4 35\nCX 11 21\nCX 13 26\nCX 12 27\nCX 14 29\nCX 5 32\nCX 8 34\nCX 7 36\nCX 6 25\nCX 9 27\nCX 17 30\nCX 3 32\nCX 11 34\nCX 2 36\nTICK\nCX 20 2\nCX 24 5\nCX 26 13\nCX 27 12\nCX 30 18\nCX 31 9\nCX 33 14\nCX 35 7\nCX 20 4\nCX 22 14\nCX 23 1\nCX 27 9\nCX 30 17\nCX 32 3\nCX 34 15\nCX 36 11\nCX 19 1\nCX 22 16\nCX 24 3\nCX 25 6\nCX 28 15\nCX 32 12\nCX 34 11\nCX 36 8\nCX 21 11\nCX 28 13\nCX 31 5\nCX 33 8\nCX 35 2\nCX 23 2\nCX 25 9\nCX 29 16\nCX 32 6\nCX 34 17\nCX 36 4\nCX 19 0\nCX 21 7\nCX 26 10\nCX 29 14\nCX 32 8\nCX 34 12\nCX 36 5\nTICK\nCX 19 20\nCX 21 22\nCX 23 24\nCX 25 26\nCX 27 28\nCX 29 30\nCX 31 32\nCX 33 34\nCX 35 36\nH 19\nH 21\nH 23\nH 25\nH 27\nH 29\nH 31\nH 33\nH 35\nM 19\nM 20\nM 21\nM 22\nM 23\nM 24\nM 25\nM 26\nM 27\nM 28\nM 29\nM 30\nM 31\nM 32\nM 33\nM 34\nM 35\nM 36\nS 0\nS 1\nS 2\nS 3\nS 4\nS 5\nS 6\nS 7\nS 9\nS 10\nS 11\nS 12\nS 13\nS 14\nS 15\nS 16\nS 17\nS 18\nS_DAG 8\nH 0\nH 1\nH 2\nH 3\nH 4\nH 5\nH 6\nH 7\nH 8\nH 9\nH 10\nH 11\nH 12\nH 13\nH 14\nH 15\nH 16\nH 17\nH 18\nX 0\nX 1\nX 2\nX 3\nX 4\nX 5\nX 6\nX 7\nX 8\nX 9\nX 10\nX 11\nX 12\nX 13\nX 14\nX 15\nX 16\nX 17\nX 18'

# ===========================================================================
# Prep loading: expand TPP / TPP_DAG to exact Clifford+T
# ===========================================================================
_RE_ZZ = re.compile(r"^\s*TPP(_DAG)?\s+Z(\d+)\*Z(\d+)\s*$")
_RE_Y  = re.compile(r"^\s*TPP(_DAG)?\s+Y(\d+)\s*$")
# Clifford proxy: a full C(H) gadget  ->  a single CX (control = ancilla, target = data)
_RE_CH = re.compile(
    r"# BEGIN_CH (\d+) (\d+)\nTPP_DAG Y\d+\nCZ \d+ \d+\nTPP Y\d+\n# END_CH"
)


def _balanced_role_exchange(lines):
    missing = set(_BALANCED_CNOT_REPLACEMENTS) - set(lines)
    if missing:
        raise ValueError("missing balanced-schedule CNOTs: %s" % sorted(missing))
    balanced = [_BALANCED_CNOT_REPLACEMENTS.get(line, line) for line in lines]

    segments = [[]]
    for line in balanced:
        if line.strip() == "TICK":
            segments.append([])
        else:
            segments[-1].append(line)
    if len(segments) != 6:
        raise ValueError("expected six 1r1 circuit segments")

    forward_selected = {
        "CX %d %d" % pair for pair in BALANCED_SWAP_MATCHING
    }
    reverse_selected = {
        "CX %d %d" % (ancilla, data)
        for data, ancilla in BALANCED_SWAP_MATCHING
    }
    if not forward_selected.issubset(set(segments[3])):
        raise ValueError("missing selected data-to-ancilla CNOT")
    if not reverse_selected.issubset(set(segments[4])):
        raise ValueError("missing selected ancilla-to-data CNOT")

    segments[3] = [
        line for line in segments[3] if line not in forward_selected
    ]
    segments[4] = (
        ["SWAP %d %d" % pair for pair in BALANCED_SWAP_MATCHING]
        + ["CX %d %d" % pair for pair in BALANCED_SWAP_MATCHING]
        + [line for line in segments[4] if line not in reverse_selected]
    )
    output = []
    for index, segment in enumerate(segments):
        if index:
            output.append("TICK")
        output.extend(segment)
    return output


def prep_lines(mode="T"):
    """Prep circuit lines with the magic gadgets expanded.

    mode="T": exact Clifford+T -- every TPP/TPP_DAG Pauli-product rotation is expanded
              to Clifford+T (TPP Za*Zb -> CX;T;CX,  TPP Yq -> S_DAG;H;T;H;S).
    mode="S": Clifford proxy -- each C(H) verification gadget collapses to a single CX
              and the magic injection exp(-i pi/8 Z2 Z9) becomes CX;S;CX.  No T gates
              remain -> prepares |Y+_L>; fast & exact Clifford cross-check that shares
              the same 2-qubit fault structure as the T prep.
    """
    if mode == "S":
        raw = _RE_CH.sub(r"CX \1 \2", PREP_TSIM)
        raw = raw.replace("TPP Z2*Z9", "CX 2 9\nS 9\nCX 2 9")
        assert "TPP" not in raw, "unconverted TPP in Clifford proxy"
        return _balanced_role_exchange(raw.splitlines())
    out = []
    for l in PREP_TSIM.splitlines():
        m = _RE_ZZ.match(l)
        if m:
            dag, a, b = m.group(1), m.group(2), m.group(3)
            t = "T_DAG" if dag else "T"
            out += ["CX %s %s" % (a, b), "%s %s" % (t, b), "CX %s %s" % (a, b)]
            continue
        m = _RE_Y.match(l)
        if m:
            dag, q = m.group(1), m.group(2)
            t = "T_DAG" if dag else "T"
            out += ["S_DAG %s" % q, "H %s" % q, "%s %s" % (t, q), "H %s" % q, "S %s" % q]
            continue
        out.append(l)
    return _balanced_role_exchange(out)


def tail(mode="T"):
    """Logical readout tail on qubit ENC.  T-mode: T_dag;H;M (reads 0 = |+> when the
    injected |T_L> is corrected).  S-mode measures Y via S_dag;H;M (reads 0 = |Y+>)."""
    if mode == "S":
        return ["S_DAG %d" % ENC, "H %d" % ENC, "M %d" % ENC]
    return ["T_DAG %d" % ENC, "H %d" % ENC, "M %d" % ENC]

# ===========================================================================
# Helios-style circuit noise model  (matches _diag_harness._helios_prep)
#   2-qubit gate depolarize = p, 1-qubit = p*0.01, readout = p*0.001,
#   reset = p, idle (per greedy moment, bounded by TICK) = p*0.1
# ===========================================================================
ONEQ = ("H", "X", "Y", "Z", "S", "S_DAG", "T", "T_DAG")
TWOQ = ("CX", "CZ", "CY")


def helios_prep(lines, p):
    """Insert Helios DEPOLARIZE/X_ERROR channels after each gate/reset/measure."""
    e1, e2, ero, ers, eidle = p * 0.01, p, p * MEASUREMENT_ERROR_RATIO, p, p * 0.1
    moments = []
    cur = []
    used = set()

    def flush():
        if cur:
            moments.append(("ops", list(cur), set(used)))
        cur.clear()
        used.clear()

    for l in lines:
        s = l.strip()
        if not s or s.startswith("#"):
            cur.append(("raw", l, None))
            continue
        t = s.split()
        op = t[0]
        args = t[1:]
        if op == "TICK":
            flush()
            moments.append(("tick", [("raw", l, None)], set()))
            continue
        if op == "SWAP":
            cur.append(("raw", l, None))
            continue
        qs = [int(x) for x in args]
        if used & set(qs):
            flush()
        cur.append(("op", l, (op, qs)))
        used.update(qs)
    flush()
    out = []
    live = set()
    for kind, items, mused in moments:
        if kind == "tick":
            out.append(items[0][1])
            continue
        lb = set(live)
        for it in items:
            if it[0] == "raw":
                out.append(it[1])
                continue
            _, l, (op, qs) = it
            if op == "R":
                out.append(l)
                if ers > 0:
                    out.append("X_ERROR(%g) %s" % (ers, " ".join(map(str, qs))))
            elif op == "M":
                if ero > 0:
                    out.append("X_ERROR(%g) %s" % (ero, " ".join(map(str, qs))))
                out.append(l)
            elif op in ONEQ:
                out.append(l)
                if e1 > 0:
                    out.append("DEPOLARIZE1(%g) %s" % (e1, " ".join(map(str, qs))))
            elif op in TWOQ:
                out.append(l)
                if e2 > 0:
                    for k in range(0, len(qs) - 1, 2):
                        out.append("DEPOLARIZE2(%g) %d %d" % (e2, qs[k], qs[k + 1]))
            else:
                out.append(l)
        live.update(mused)
        idle = sorted(lb - mused)
        if eidle > 0 and idle:
            out.append("DEPOLARIZE1(%g) %s" % (eidle, " ".join(map(str, idle))))
    return out


# ---- self-sample the DEPOLARIZE/X_ERROR channels into explicit Paulis -----
_P2 = [(a, b) for a in "IXYZ" for b in "IXYZ" if a + b != "II"]


def sample_prep(hlines, rng):
    out = []
    for l in hlines:
        s = l.strip()
        if s.startswith("DEPOLARIZE1(") or s.startswith("X_ERROR("):
            pr = float(s[s.index("(") + 1 : s.index(")")])
            qs = s.split(")")[1].split()
            single = s.startswith("X_ERROR(")
            for q in qs:
                r = rng.random()
                if single:
                    if r < pr:
                        out.append("X " + q)
                else:
                    if r < pr / 3:
                        out.append("X " + q)
                    elif r < 2 * pr / 3:
                        out.append("Y " + q)
                    elif r < pr:
                        out.append("Z " + q)
        elif s.startswith("DEPOLARIZE2("):
            pr = float(s[s.index("(") + 1 : s.index(")")])
            qs = s.split(")")[1].split()
            for i in range(0, len(qs) - 1, 2):
                if rng.random() < pr:
                    pa, pb = _P2[rng.integers(15)]
                    if pa != "I":
                        out.append("%s %s" % (pa, qs[i]))
                    if pb != "I":
                        out.append("%s %s" % (pb, qs[i + 1]))
        else:
            out.append(l)
    return out

# ===========================================================================
# Inverse encoder + syndrome -> logical-correction decoder (guppy 666 LUT)
# ===========================================================================
# inverse encoder = reversed(CNOT_LIST) then H on H_QUBITS
DEC = (
    [""]
    + ["CX %d %d" % (a, b) for a, b in reversed(CNOT_LIST)]
    + ["H %d" % q for q in H_QUBITS]
)
ANC = [q for q in range(N_DATA) if q != ENC]   # 18 syndrome qubits


def _bit(table, s):
    return (table[s >> 6] >> (s & 63)) & 1


def _E_conj(x, z):
    """Forward encoder E = H(H_QUBITS) then CNOT_LIST, conjugating a Pauli (x|z)."""
    x, z = x.copy(), z.copy()
    for q in H_QUBITS:
        x[q], z[q] = z[q], x[q]
    for a, b in CNOT_LIST:
        x[b] ^= x[a]
        z[a] ^= z[b]
    return x, z


def _solve_gens(target):
    """Express an N_DATA-bit support as XOR of the N_STAB stabilizer generators (GF2)."""
    M = np.array(
        [[(PARITY_CHECK_MATRIX[r] >> q) & 1 for q in range(N_DATA)] for r in range(N_STAB)],
        np.uint8,
    )
    b = np.array([(target >> q) & 1 for q in range(N_DATA)], np.uint8)
    W = M.copy()
    tr = np.eye(N_STAB, dtype=np.uint8)
    rr = 0
    for col in range(N_DATA):
        piv = next((r for r in range(rr, N_STAB) if W[r, col]), None)
        if piv is None:
            continue
        W[[rr, piv]] = W[[piv, rr]]
        tr[[rr, piv]] = tr[[piv, rr]]
        for r in range(N_STAB):
            if r != rr and W[r, col]:
                W[r] ^= W[rr]
                tr[r] ^= tr[rr]
        rr += 1
    v = np.zeros(N_STAB, np.uint8)
    bb = b.copy()
    for r in range(rr):
        cc = np.nonzero(W[r])[0]
        if len(cc) and bb[cc[0]]:
            bb ^= W[r]
            v ^= tr[r]
    return v


def _inv(A):
    I = np.eye(N_STAB, dtype=np.uint8)
    W = A.copy()
    rr = 0
    for col in range(N_STAB):
        piv = next((r for r in range(rr, N_STAB) if W[r, col]), None)
        W[[rr, piv]] = W[[piv, rr]]
        I[[rr, piv]] = I[[piv, rr]]
        for r in range(N_STAB):
            if r != rr and W[r, col]:
                W[r] ^= W[rr]
                I[r] ^= I[rr]
        rr += 1
    return I


# ancilla-measurement (decoded frame) -> stabilizer-generator syndrome maps
_Xanc = sorted(set(H_QUBITS))                        # X-syndrome reads (detect Z errors)
_Zanc = sorted(set(ANC) - set(H_QUBITS))             # Z-syndrome reads (detect X errors)


def _conv(anc, use_x):
    A = np.zeros((N_STAB, N_STAB), np.uint8)
    for i, q in enumerate(anc):
        x = np.zeros(N_DATA, np.uint8)
        z = np.zeros(N_DATA, np.uint8)
        z[q] = 1
        ex, ez = _E_conj(x, z)
        supp = int(sum(int((ex if use_x else ez)[k]) << k for k in range(N_DATA)))
        A[i] = _solve_gens(supp)
    return _inv(A)


_AiX = _conv(_Xanc, True)
_AiZ = _conv(_Zanc, False)
# representative corrections (0 for this encoder, kept general): qubit-ENC X/Z meas
_x0 = np.zeros(N_DATA, np.uint8); _z0 = np.zeros(N_DATA, np.uint8); _x0[ENC] = 1
_exX, _ = _E_conj(_x0, _z0)
_gX = _solve_gens(LOGICAL_PAULI ^ int(sum(int(_exX[k]) << k for k in range(N_DATA))))
_x0 = np.zeros(N_DATA, np.uint8); _z0 = np.zeros(N_DATA, np.uint8); _z0[ENC] = 1
_, _ezZ = _E_conj(_x0, _z0)
_gZ = _solve_gens(LOGICAL_PAULI ^ int(sum(int(_ezZ[k]) << k for k in range(N_DATA))))


def decode(anc):
    """anc: dict qubit->bit for the 18 syndrome qubits. Returns (xc, zc) on qubit ENC."""
    mX = np.array([anc[q] for q in _Xanc], np.uint8)
    sX = (_AiX @ mX) % 2
    zc = _bit(LOOKUP_TABLE_FLIPS, int(sum(int(sX[r]) << r for r in range(N_STAB)))) ^ int(
        np.dot(sX, _gX) % 2
    )
    mZ = np.array([anc[q] for q in _Zanc], np.uint8)
    sZ = (_AiZ @ mZ) % 2
    xc = _bit(LOOKUP_TABLE_FLIPS, int(sum(int(sZ[r]) << r for r in range(N_STAB)))) ^ int(
        np.dot(sZ, _gZ) % 2
    )
    return xc, zc


# ===========================================================================
# Fault-tolerant post-selection on the prep's verification detectors
# ===========================================================================
def _gf2_basis(rows):
    b = []
    for r in rows:
        r = r.copy()
        for piv, v in b:
            if r[piv]:
                r ^= v
        nz = np.nonzero(r)[0]
        if len(nz):
            b.append((nz[0], r))
    return b


_TAIL_ANC = ["M %d" % q for q in ANC]

# noiseless reference for the FT-detector affine span (computed lazily per mode; the
# T->S proxy changes the prep, so its verification-detector span differs per mode).
_FT_REF = {}


def _ft_reference(mode):
    if mode not in _FT_REF:
        clean = "\n".join(prep_lines(mode) + DEC + tail(mode) + _TAIL_ANC)
        C0 = symft.Circuit(clean)
        nft = C0.num_measurements - N_DATA      # tail = 1 logical + 18 ancilla = N_DATA
        F0 = np.asarray(C0.sample(shots=400, seed=7))[:, :nft].astype(np.uint8)
        m0 = F0[0]
        _FT_REF[mode] = (nft, m0, _gf2_basis(F0 ^ m0))
    return _FT_REF[mode]


def _ft_ok(ftrow, mode):
    nft, m0, basis = _ft_reference(mode)
    M = (ftrow ^ m0).reshape(1, -1).copy()
    for piv, row in basis:
        if M[:, piv].any():
            M[M[:, piv].astype(bool)] ^= row
    return not M.any()


def _ft_ok_rows(rows, mode):
    _, m0, basis = _ft_reference(mode)
    M = (rows ^ m0).copy()
    for piv, row in basis:
        hit = M[:, piv].astype(bool)
        if hit.any():
            M[hit] ^= row
    return ~M.any(axis=1)


def _accepted_readout_mean(circuit, sb, nft, mode, rng):
    """Mean final readout over shots whose verification flags pass."""
    for _ in range(64):
        S = np.asarray(circuit.sample(shots=sb, seed=int(rng.integers(2**31)))).astype(np.uint8)
        ok = _ft_ok_rows(S[:, :nft], mode)
        if ok.any():
            return S[ok, -1].mean()
    raise RuntimeError("no passing readout for an accepted realization")


# ===========================================================================
# Monte Carlo
# ===========================================================================
def run(p, N, sb=8, seed=0, progress=True, mode="T"):
    rng = np.random.default_rng(seed)
    hbase = helios_prep(prep_lines(mode), p)
    nft = _ft_reference(mode)[0]
    _tail = tail(mode)
    acc = 0
    raw = 0.0
    ff = 0.0
    n_anc = len(ANC)
    bar = tqdm(
        range(N), desc="p=%g" % p, unit="shot", dynamic_ncols=True,
        disable=not progress,
    )
    for _i in bar:
        ex = sample_prep(hbase, rng)
        # circuit 1: raw logical (M ENC) + syndrome (ancillas) + FT detectors
        c1 = "\n".join(ex + DEC + _tail + _TAIL_ANC)
        S1 = np.asarray(symft.Circuit(c1).sample(shots=sb, seed=int(rng.integers(2**31)))).astype(np.uint8)
        ok1 = _ft_ok_rows(S1[:, :nft], mode)
        if not ok1[0]:
            continue
        acc += 1
        raw += S1[ok1, -(n_anc + 1)].mean()                       # M ENC (logical), no correction
        anc = {ANC[i]: int(S1[0, -n_anc + i]) for i in range(n_anc)}
        xc, zc = decode(anc)
        corr = (["X %d" % ENC] if xc else []) + (["Z %d" % ENC] if zc else [])
        # circuit 2: SAME errors, correction applied BEFORE T_dag
        c2 = symft.Circuit("\n".join(ex + DEC + corr + _tail))
        ff += _accepted_readout_mean(c2, sb, nft, mode, rng)
        if hasattr(bar, "set_postfix") and (_i & 1023) == 0 and acc:
            bar.set_postfix(
                accept="%.1f%%" % (100 * acc / (_i + 1)),
                raw="%.2e" % (raw / acc),
                ff="%.2e" % (ff / acc),
            )
    a = acc / N
    return {
        "p": p, "N": N, "accepted": acc, "accept_frac": a,
        "raw_pL": (raw / acc if acc else float("nan")),
        "feedforward_pL": (ff / acc if acc else float("nan")),
        "raw_error_sum": raw, "feedforward_error_sum": ff,
    }


def _run_chunk(args):
    p, n, sb, seed, mode = args
    return run(p, n, sb, seed, progress=False, mode=mode)


def _available_cores():
    try:
        return len(os.sched_getaffinity(0))
    except AttributeError:
        return os.cpu_count() or 1


def run_parallel(p, N, sb=8, seed=0, mode="T"):
    workers = min(_available_cores(), N)
    sizes = [N // workers + (index < N % workers) for index in range(workers)]
    child_seeds = np.random.SeedSequence(seed).spawn(workers)
    jobs = [
        (p, size, sb, int(child.generate_state(1, dtype=np.uint64)[0]), mode)
        for size, child in zip(sizes, child_seeds)
    ]
    partial = []
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(_run_chunk, job) for job in jobs]
        for future in tqdm(
            as_completed(futures), total=len(futures), desc="p=%g" % p,
            unit="chunk", dynamic_ncols=True,
        ):
            partial.append(future.result())
    accepted = sum(result["accepted"] for result in partial)
    raw = sum(result["raw_error_sum"] for result in partial)
    ff = sum(result["feedforward_error_sum"] for result in partial)
    return {
        "p": p, "N": N, "accepted": accepted, "accept_frac": accepted / N,
        "raw_pL": raw / accepted if accepted else float("nan"),
        "feedforward_pL": ff / accepted if accepted else float("nan"),
    }


def save_results(filename, payload):
    def json_safe(value):
        if isinstance(value, float) and not np.isfinite(value):
            return None
        if isinstance(value, dict):
            return {key: json_safe(item) for key, item in value.items()}
        if isinstance(value, list):
            return [json_safe(item) for item in value]
        return value

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = RESULTS_DIR / filename
    with out_path.open("w") as out_file:
        json.dump(json_safe(payload), out_file, indent=2, allow_nan=False)
    print("Saved results -> %s" % out_path)


def main():
    # single point:  P N [SB SEED MODE]
    if len(sys.argv) >= 3:
        p = float(sys.argv[1]); N = int(sys.argv[2])
        sb = int(sys.argv[3]) if len(sys.argv) > 3 else 8
        seed = int(sys.argv[4]) if len(sys.argv) > 4 else 0
        mode = sys.argv[5] if len(sys.argv) > 5 else "T"
        r = run_parallel(p, N, sb, seed, mode=mode)
        print("mode=%s p=%.4g N=%d accepted=%d(%.1f%%)  raw_pL=%.4e  feedforward_pL=%.4e"
              % (mode, r["p"], r["N"], r["accepted"], 100 * r["accept_frac"], r["raw_pL"], r["feedforward_pL"]))
        save_results(
            "ft_check_19_1_5_balanced_swap_1r1_%s_p%s_N%d.json"
            % (mode, format(p, "g"), N),
            {
                "code": "[[19,1,5]]",
                "preparation": "balanced 1r1 superdense prep with ideal role exchanges",
                "mode": mode,
                "ideal_role_exchanges": len(BALANCED_SWAP_MATCHING),
                "removed_cnot": len(BALANCED_SWAP_MATCHING),
                "sb": sb,
                "seed": seed,
                "workers": min(_available_cores(), N),
                "results": [r],
            },
        )
        return
    import math
    N = 10**6
    print("Helios-noise feed-forward benchmark, [[19,1,5]] T-state (1r1 superdense prep).")
    print("(default runs BOTH modes: T = exact |T_L>, S = Clifford proxy |Y+_L>)")
    print("(pass  P N SB SEED MODE  for a single high-statistics point)\n")

    def slope(res, key):
        a, b = res[0], res[-1]
        if a[key] > 0 and b[key] > 0:
            return math.log(a[key] / b[key]) / math.log(a["p"] / b["p"])
        return float("nan")

    by_mode = {}
    for mode in ("T", "S"):
        label = "exact |T_L>" if mode == "T" else "Clifford proxy |Y+_L>"
        print("===== mode %s  (%s) =====" % (mode, label))
        print("%-8s %9s %9s %14s %16s" % ("p", "N", "accept", "raw p_L", "feedfwd p_L"))
        res = []
        for p in (8e-4, 1e-3, 2e-3, 4e-3, 6e-3, 8e-3):
            r = run_parallel(p, N, sb=8, seed=0, mode=mode)
            res.append(r)
            print("%-8g %9d %8.1f%% %14.3e %16.3e"
                  % (p, r["N"], 100 * r["accept_frac"], r["raw_pL"], r["feedforward_pL"]))
        raw_slope = slope(res, "raw_pL")
        feedforward_slope = slope(res, "feedforward_pL")
        print("\nslope  raw = %.2f    feed-forward = %.2f\n" % (raw_slope, feedforward_slope))
        by_mode[mode] = {
            "slopes": {"raw": raw_slope, "feedforward": feedforward_slope},
            "results": res,
        }

    save_results(
        "ft_check_19_1_5_balanced_swap_1r1_sweep_N%d.json" % N,
        {
            "code": "[[19,1,5]]",
            "preparation": "balanced 1r1 superdense prep with ideal role exchanges",
            "ideal_role_exchanges": len(BALANCED_SWAP_MATCHING),
            "removed_cnot": len(BALANCED_SWAP_MATCHING),
            "sb": 8,
            "seed": 0,
            "workers": min(_available_cores(), N),
            "by_mode": by_mode,
        },
    )


if __name__ == "__main__":
    main()
