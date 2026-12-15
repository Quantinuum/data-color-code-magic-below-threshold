#!/usr/bin/env python3
"""
ft_check_steane.py
==================
Closed-loop feed-forward benchmark for the Steane [[7,1,3]] code, in the same
self-contained / p-parameterised / tqdm style as ft_check_17_1_5.py.

Per Monte-Carlo shot:
  1. Flagged Goto |T> preparation (guppy steane/magic.py _run_prepare_t_rus_proxy,
     mode "T" exact Clifford+T; 5 verification ancillas 7..11 -> post-select flags).
     Helios circuit noise is self-sampled into explicit Pauli errors so every shot
     is a deterministic Clifford+T circuit that symft evaluates exactly.
  2. Noiseless INVERSE ENCODER (srep19578 Fig.1A: reversed CNOTs + H on {1,2,3})
     ->  logical qubit lands on qubit 0 (ENCODING_QUBIT),
     the 6 stabilizer syndromes land on qubits 1..6 (single-qubit Z reads).
  3. Decode the syndrome with the guppy-qec steane lookup table
     (LOOKUP_TABLE_FLIPS, 3 stabilizers, 8 syndromes, max_weight=1)
     -> logical X_L and Z_L corrections.
  4. Apply the X0 / Z0 correction on qubit 0 *before* T_dag  (feed-forward),
     then T_dag; H; measure  -> should read 0 (|+>) if corrected.
  5. Fault-tolerant post-selection on the prep's 5 verification flags.

Reports raw (no correction) vs feed-forward-corrected logical error rate.

Requires:  symft  +  numpy.   Optional:  tqdm.
Run:
    python ft_check_steane.py                 # default sweep 1e-3,5e-3,1e-2
    python ft_check_steane.py P N [SB SEED]   # single point
"""

import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import symft

RESULTS_DIR = Path(__file__).resolve().parent / "Results"
if os.environ.get("FT_RESULTS_SUBDIR"):
    RESULTS_DIR /= os.environ["FT_RESULTS_SUBDIR"]

MEASUREMENT_ERROR_RATIO = float(os.environ.get("FT_MEASUREMENT_ERROR_RATIO", "0.001"))
ONE_QUBIT_ERROR_RATE = os.environ.get("FT_ONE_QUBIT_ERROR_RATE")
IDLE_ERROR_RATE = os.environ.get("FT_IDLE_ERROR_RATE")
INIT_ERROR_RATE = os.environ.get("FT_INIT_ERROR_RATE")
IDLE_Z_LINEAR_RATE = os.environ.get("FT_IDLE_Z_LINEAR_RATE")
IDLE_Z_QUADRATIC_RATE = os.environ.get("FT_IDLE_Z_QUADRATIC_RATE")
USE_PECOS_STIM_NOISE = os.environ.get("FT_PECOS_STIM_NOISE", "0") == "1"

try:
    from tqdm import tqdm
except ImportError:  # pragma: no cover

    def tqdm(iterable=None, **kwargs):
        return iterable if iterable is not None else range(0)

# ===========================================================================
# Embedded data  (Steane [[7,1,3]])
# ===========================================================================
N_DATA = 7
N_STAB = 3
ENC = 0                       # ENCODING_QUBIT: logical lands here after decoding

# inverse-encoder gate lists (srep19578 Fig.1A; ENCODING_QUBIT=0)
H_QUBITS = [1, 2, 3]
CNOT_LIST = [(0, 5), (0, 6), (1, 0), (3, 4), (2, 6), (1, 5), (2, 4), (3, 6), (1, 4), (2, 0), (3, 5)]

# guppy-qec steane lookup table (verbatim): PARITY_CHECK_MATRIX = X-stabs {3,4,5,6},{1,2,5,6},{0,2,4,6}
# LOGICAL_PAULI = 7 = {0,1,2}.  LOOKUP_TABLE_FLIPS: 1x64 bits = 8 syndromes.
PARITY_CHECK_MATRIX = [120, 102, 85]
LOGICAL_PAULI = 7
LOOKUP_TABLE_FLIPS = [84]

# flagged Goto |T> prep (T-mode), verbatim from _run_prepare_t_rus_proxy (ancillas 7..11)
PREP_LINES = ['R 7 8 9 10 11', 'H 3', 'H 1', 'H 2', 'H 7', 'CX 3 5', 'CX 1 0', 'CX 7 6', 'CX 2 6', 'CX 1 4', 'CX 2 0', 'CX 3 6', 'CX 1 5', 'H 8', 'CX 8 9', 'S_DAG 3', 'S_DAG 5', 'H 1', 'H 6', 'CX 1 6', 'T 6', 'CX 1 6', 'H 1', 'H 6', 'S_DAG 3', 'H 3', 'T_DAG 3', 'H 3', 'S 3', 'CZ 8 3', 'S_DAG 3', 'H 3', 'T 3', 'H 3', 'S 3', 'S_DAG 5', 'H 5', 'T_DAG 5', 'H 5', 'S 5', 'CZ 9 5', 'S_DAG 5', 'H 5', 'T 5', 'H 5', 'S 5', 'SQRT_X 3', 'SQRT_X 5', 'S_DAG 0', 'S_DAG 2', 'CX 7 6', 'CX 3 10', 'S_DAG 0', 'H 0', 'T_DAG 0', 'H 0', 'S 0', 'CZ 8 0', 'S_DAG 0', 'H 0', 'T 0', 'H 0', 'S 0', 'S_DAG 2', 'H 2', 'T_DAG 2', 'H 2', 'S 2', 'CZ 9 2', 'S_DAG 2', 'H 2', 'T 2', 'H 2', 'S 2', 'H 7', 'SQRT_X 0', 'SQRT_X 2', 'S_DAG 1', 'CX 6 4', 'S_DAG 1', 'H 1', 'T_DAG 1', 'H 1', 'S 1', 'CZ 8 1', 'S_DAG 1', 'H 1', 'T 1', 'H 1', 'S 1', 'SQRT_X 1', 'H 11', 'CX 11 2', 'S_DAG 4', 'S_DAG 6', 'CX 2 10', 'CX 11 3', 'S_DAG 4', 'H 4', 'T_DAG 4', 'H 4', 'S 4', 'CZ 8 4', 'S_DAG 4', 'H 4', 'T 4', 'H 4', 'S 4', 'S_DAG 6', 'H 6', 'T_DAG 6', 'H 6', 'S 6', 'CZ 9 6', 'S_DAG 6', 'H 6', 'T 6', 'H 6', 'S 6', 'SQRT_X 4', 'SQRT_X 6', 'CX 8 9', 'CX 1 10', 'CX 11 4', 'H 8', 'CX 4 10', 'CX 11 1', 'H 11', 'M 7 8 9 10 11']

# ===========================================================================
# Helios-style circuit noise model (self-sampled), matches ft_check_17_1_5.py
#   2q=p, 1q=p*0.01, readout=p*0.001, reset=p, idle=p*0.1
# ===========================================================================
ONEQ = ("H", "X", "Y", "Z", "S", "S_DAG", "T", "T_DAG",
        "SQRT_X", "SQRT_X_DAG", "SQRT_Y", "SQRT_Y_DAG")
TWOQ = ("CX", "CZ", "CY", "SWAP")


# Clifford-proxy prep (mode "S"):  T -> S  (magic injection),  CH -> CX  (T_op gadget).
# This makes the whole prep Clifford; it prepares the stabiliser state |+_L> (verified
# <X_L>=+1), sharing the T-state prep's 2-qubit fault structure.  Being Clifford it has
# NO T_dag randomization, so the syndrome is deterministic and the decode is clean.
PREP_LINES_S = ['R 7 8 9 10 11', 'H 3', 'H 1', 'H 2', 'H 7', 'CX 3 5', 'CX 1 0', 'CX 7 6', 'CX 2 6', 'CX 1 4', 'CX 2 0', 'CX 3 6', 'CX 1 5', 'H 8', 'CX 8 9', 'S_DAG 3', 'S_DAG 5', 'H 1', 'H 6', 'CX 1 6', 'S 6', 'CX 1 6', 'H 1', 'H 6', 'CX 8 3', 'CX 9 5', 'SQRT_X 3', 'SQRT_X 5', 'S_DAG 0', 'S_DAG 2', 'CX 7 6', 'CX 3 10', 'CX 8 0', 'CX 9 2', 'H 7', 'SQRT_X 0', 'SQRT_X 2', 'S_DAG 1', 'CX 6 4', 'CX 8 1', 'SQRT_X 1', 'H 11', 'CX 11 2', 'S_DAG 4', 'S_DAG 6', 'CX 2 10', 'CX 11 3', 'CX 8 4', 'CX 9 6', 'SQRT_X 4', 'SQRT_X 6', 'CX 8 9', 'CX 1 10', 'CX 11 4', 'H 8', 'CX 4 10', 'CX 11 1', 'H 11', 'M 7 8 9 10 11']


def prep_lines(mode="T"):
    """mode 'T' = exact |T> (T-injection); mode 'S' = Clifford proxy (T->S, CH->CX)."""
    return list(PREP_LINES_S if mode == "S" else PREP_LINES)


def tail(mode="T"):
    """Readout of the logical qubit.
    'T': rotate |T> -> |+> via T_dag, then measure X_L.
    'S': the Clifford proxy already prepares |+_L>, so just measure X_L."""
    if mode == "S":
        return ["H %d" % ENC, "M %d" % ENC]
    return ["T_DAG %d" % ENC, "H %d" % ENC, "M %d" % ENC]


def helios_prep(lines, p):
    if USE_PECOS_STIM_NOISE:
        from noise_model import CustomErrorModel, add_noise_fast

        error_model = CustomErrorModel(
            p_1q=float(ONE_QUBIT_ERROR_RATE),
            p_2q=p,
            p_meas=p * MEASUREMENT_ERROR_RATIO,
            p_init=float(INIT_ERROR_RATE),
            p_linear_mem=float(IDLE_Z_LINEAR_RATE),
            p_coherent_mem=float(IDLE_Z_QUADRATIC_RATE),
            p_leakage=float(IDLE_ERROR_RATE),
        )
        return add_noise_fast("\n".join(lines), error_model).splitlines()
    e1 = float(ONE_QUBIT_ERROR_RATE) if ONE_QUBIT_ERROR_RATE is not None else p * 0.01
    eidle = float(IDLE_ERROR_RATE) if IDLE_ERROR_RATE is not None else p * 0.1
    e2, ero, ers = p, p * MEASUREMENT_ERROR_RATIO, p
    moments = []; cur = []; used = set()

    def flush():
        if cur:
            moments.append(("ops", list(cur), set(used)))
        cur.clear(); used.clear()

    for l in lines:
        s = l.strip()
        if not s or s.startswith("#"):
            cur.append(("raw", l, None)); continue
        t = s.split(); op = t[0]; args = t[1:]
        if op == "TICK":
            flush(); moments.append(("tick", [("raw", l, None)], set())); continue
        qs = [int(x) for x in args]
        if used & set(qs):
            flush()
        cur.append(("op", l, (op, qs))); used.update(qs)
    flush()
    out = []; live = set()
    for kind, items, mused in moments:
        if kind == "tick":
            out.append(items[0][1]); continue
        lb = set(live)
        for it in items:
            if it[0] == "raw":
                out.append(it[1]); continue
            _, l, (op, qs) = it
            if op == "R":
                out.append(l)
                if ers > 0: out.append("X_ERROR(%g) %s" % (ers, " ".join(map(str, qs))))
            elif op == "M":
                if ero > 0: out.append("X_ERROR(%g) %s" % (ero, " ".join(map(str, qs))))
                out.append(l)
            elif op in ONEQ:
                out.append(l)
                if e1 > 0: out.append("DEPOLARIZE1(%g) %s" % (e1, " ".join(map(str, qs))))
            elif op in TWOQ:
                out.append(l)
                if e2 > 0:
                    for k in range(0, len(qs) - 1, 2):
                        out.append("DEPOLARIZE2(%g) %d %d" % (e2, qs[k], qs[k + 1]))
            else:
                out.append(l)
        live.update(mused); idle = sorted(lb - mused)
        if eidle > 0 and idle:
            out.append("DEPOLARIZE1(%g) %s" % (eidle, " ".join(map(str, idle))))
    return out


_P2 = [(a, b) for a in "IXYZ" for b in "IXYZ" if a + b != "II"]


def sample_prep(hlines, rng):
    out = []
    for l in hlines:
        s = l.strip()
        if (s.startswith("DEPOLARIZE1(") or s.startswith("X_ERROR(")
            or s.startswith("Z_ERROR(")):
            pr = float(s[s.index("(") + 1 : s.index(")")]); qs = s.split(")")[1].split()
            x_only = s.startswith("X_ERROR(")
            z_only = s.startswith("Z_ERROR(")
            for q in qs:
                r = rng.random()
                if x_only:
                    if r < pr: out.append("X " + q)
                elif z_only:
                    if r < pr: out.append("Z " + q)
                else:
                    if r < pr / 3: out.append("X " + q)
                    elif r < 2 * pr / 3: out.append("Y " + q)
                    elif r < pr: out.append("Z " + q)
        elif s.startswith("DEPOLARIZE2("):
            pr = float(s[s.index("(") + 1 : s.index(")")]); qs = s.split(")")[1].split()
            for i in range(0, len(qs) - 1, 2):
                if rng.random() < pr:
                    pa, pb = _P2[rng.integers(15)]
                    if pa != "I": out.append("%s %s" % (pa, qs[i]))
                    if pb != "I": out.append("%s %s" % (pb, qs[i + 1]))
        else:
            out.append(l)
    return out

# ===========================================================================
# Inverse encoder + guppy-LUT decoder
# ===========================================================================
DEC = ["CX %d %d" % (a, b) for a, b in reversed(CNOT_LIST)] + ["H %d" % q for q in H_QUBITS]
ANC = [q for q in range(N_DATA) if q != ENC]


def _bit(table, s):
    return (table[s >> 6] >> (s & 63)) & 1


def _E_conj(x, z):
    x, z = x.copy(), z.copy()
    for q in H_QUBITS:
        x[q], z[q] = z[q], x[q]
    for a, b in CNOT_LIST:
        x[b] ^= x[a]; z[a] ^= z[b]
    return x, z


def _solve_gens(target):
    M = np.array([[(PARITY_CHECK_MATRIX[r] >> q) & 1 for q in range(N_DATA)] for r in range(N_STAB)], np.uint8)
    b = np.array([(target >> q) & 1 for q in range(N_DATA)], np.uint8)
    W = M.copy(); tr = np.eye(N_STAB, dtype=np.uint8); rr = 0
    for col in range(N_DATA):
        piv = next((r for r in range(rr, N_STAB) if W[r, col]), None)
        if piv is None: continue
        W[[rr, piv]] = W[[piv, rr]]; tr[[rr, piv]] = tr[[piv, rr]]
        for r in range(N_STAB):
            if r != rr and W[r, col]: W[r] ^= W[rr]; tr[r] ^= tr[rr]
        rr += 1
    v = np.zeros(N_STAB, np.uint8); bb = b.copy()
    for r in range(rr):
        cc = np.nonzero(W[r])[0]
        if len(cc) and bb[cc[0]]: bb ^= W[r]; v ^= tr[r]
    return v


def _inv(A):
    I = np.eye(N_STAB, dtype=np.uint8); W = A.copy(); rr = 0
    for col in range(N_STAB):
        piv = next((r for r in range(rr, N_STAB) if W[r, col]), None)
        W[[rr, piv]] = W[[piv, rr]]; I[[rr, piv]] = I[[piv, rr]]
        for r in range(N_STAB):
            if r != rr and W[r, col]: W[r] ^= W[rr]; I[r] ^= I[rr]
        rr += 1
    return I


_Xanc = sorted(set(H_QUBITS))                        # X-syndrome (detect Z errors)
_Zanc = sorted(set(ANC) - set(H_QUBITS))             # Z-syndrome (detect X errors)


def _conv(anc, use_x):
    A = np.zeros((N_STAB, N_STAB), np.uint8)
    for i, q in enumerate(anc):
        x = np.zeros(N_DATA, np.uint8); z = np.zeros(N_DATA, np.uint8); z[q] = 1
        ex, ez = _E_conj(x, z)
        supp = int(sum(int((ex if use_x else ez)[k]) << k for k in range(N_DATA)))
        A[i] = _solve_gens(supp)
    return _inv(A)


_AiX = _conv(_Xanc, True)
_AiZ = _conv(_Zanc, False)
_x0 = np.zeros(N_DATA, np.uint8); _z0 = np.zeros(N_DATA, np.uint8); _x0[ENC] = 1
_exX, _ = _E_conj(_x0, _z0)
_gX = _solve_gens(LOGICAL_PAULI ^ int(sum(int(_exX[k]) << k for k in range(N_DATA))))
_x0 = np.zeros(N_DATA, np.uint8); _z0 = np.zeros(N_DATA, np.uint8); _z0[ENC] = 1
_, _ezZ = _E_conj(_x0, _z0)
_gZ = _solve_gens(LOGICAL_PAULI ^ int(sum(int(_ezZ[k]) << k for k in range(N_DATA))))


def decode(anc):
    mX = np.array([anc[q] for q in _Xanc], np.uint8); sX = (_AiX @ mX) % 2
    zc = _bit(LOOKUP_TABLE_FLIPS, int(sum(int(sX[r]) << r for r in range(N_STAB)))) ^ int(np.dot(sX, _gX) % 2)
    mZ = np.array([anc[q] for q in _Zanc], np.uint8); sZ = (_AiZ @ mZ) % 2
    xc = _bit(LOOKUP_TABLE_FLIPS, int(sum(int(sZ[r]) << r for r in range(N_STAB)))) ^ int(np.dot(sZ, _gZ) % 2)
    return xc, zc


def _gf2_basis(rows):
    b = []
    for r in rows:
        r = r.copy()
        for piv, v in b:
            if r[piv]: r ^= v
        nz = np.nonzero(r)[0]
        if len(nz): b.append((nz[0], r))
    return b


# FT-detector reference (the 5 prep flags).  The flags are deterministic 0 in BOTH
# modes, so one reference (computed from the T-mode circuit) serves both.
_clean = "\n".join(prep_lines("T") + DEC + tail("T") + ["M %d" % q for q in ANC])
_C0 = symft.Circuit(_clean)
NFT = _C0.num_measurements - N_DATA          # tail = 1 logical + 6 ancilla = 7 = N_DATA; NFT = 5 prep flags
_F0 = np.asarray(_C0.sample(shots=400, seed=7))[:, :NFT].astype(np.uint8)
_m0 = _F0[0]
_basis = _gf2_basis(_F0 ^ _m0)


def _ft_ok(ftrow):
    M = (ftrow ^ _m0).reshape(1, -1).copy()
    for piv, row in _basis:
        if M[:, piv].any(): M[M[:, piv].astype(bool)] ^= row
    return not M.any()


# ===========================================================================
# Monte Carlo  —  SINGLE-CIRCUIT branch-matched feed-forward
#
# The Steane prep does NOT project the data-qubit stabilizers; it only measures
# 5 flag ancillas.  The syndrome ancillas (1..6, measured after the inverse
# decoder) are in a superposition until they are measured — so using two
# separate circuit runs (one for syndrome, one for the corrected logical) gives
# the wrong answer: the two runs can collapse to *different* branches, applying
# the correction from branch A to the state in branch B.
#
# Fix: for each noise realization we run 4 circuits in parallel, one for each
# possible correction (I, X, Z, XZ) on qubit ENC.  Every circuit measures the
# ancilla syndrome mid-circuit (projecting the state onto a definite branch)
# and then applies its correction before T_dag.  For each shot we read the
# syndrome from the mid-circuit measurements, decode it to (xc,zc), and keep
# only the shot from the circuit whose correction matches — that is the shot
# whose syndrome measurement was consistent with the applied correction.
#
# Circuit layout per branch (xc,zc):
#   [noisy prep] + DEC + M(ANC)  <-- syndrome measured here, state projected
#   + correction(xc,zc) on ENC
#   + T_DAG ENC ; H ENC ; M ENC  <-- logical readout
#   Total measurements = NFT (flags) + N_ANC (syndrome) + 1 (logical)
# ===========================================================================
_CORRECTIONS = [(0, 0), (1, 0), (0, 1), (1, 1)]  # (xc, zc)
_N_ANC = len(ANC)
_N_TAIL = _N_ANC + 1  # syndrome ancillas + logical


def _build_branch_circuits(ex, mode="T"):
    """Return 4 compiled circuits, one per (xc,zc) correction."""
    circs = []
    tl = tail(mode)
    for xc, zc in _CORRECTIONS:
        corr = (["X %d" % ENC] if xc else []) + (["Z %d" % ENC] if zc else [])
        txt = "\n".join(ex + DEC + ["M %d" % q for q in ANC] + corr + tl)
        circs.append(symft.Circuit(txt).compile_sampler())
    return circs


def run(p, N, sb=8, seed=0, progress=True, mode="T"):
    rng = np.random.default_rng(seed)
    hbase = helios_prep(prep_lines(mode), p)
    tl = tail(mode)
    acc = 0; raw = 0.0; ff = 0.0
    bar = tqdm(range(N), desc="%s p=%g" % (mode, p), unit="shot", dynamic_ncols=True, disable=not progress)
    for _i in bar:
        ex = sample_prep(hbase, rng)
        # raw: one circuit with no correction, measure syndrome then readout
        c_raw = "\n".join(ex + DEC + ["M %d" % q for q in ANC] + tl)
        S_raw = np.asarray(symft.Circuit(c_raw).sample(shots=sb, seed=int(rng.integers(2**31)))).astype(np.uint8)
        if not _ft_ok(S_raw[0, :NFT]):
            continue
        acc += 1
        raw += S_raw[:, -1].mean()   # logical readout (no correction)
        # branch-matched feed-forward: run all 4 corrections, pick matching branch
        samplers = _build_branch_circuits(ex, mode)
        ff_sum = 0.0; ff_n = 0
        for bi, (xc_branch, zc_branch) in enumerate(_CORRECTIONS):
            S = np.asarray(samplers[bi].sample(shots=sb, seed=int(rng.integers(2**31)))).astype(np.uint8)
            # mid-circuit syndrome is at columns NFT .. NFT+N_ANC-1
            for j in range(sb):
                if not _ft_ok(S[j, :NFT]):
                    continue
                anc = {ANC[i]: int(S[j, NFT + i]) for i in range(_N_ANC)}
                xc_dec, zc_dec = decode(anc)
                if (xc_dec, zc_dec) == (xc_branch, zc_branch):
                    ff_sum += int(S[j, -1]); ff_n += 1
        ff += (ff_sum / ff_n) if ff_n else 0.5  # 0.5 if no branch matched (rare)
        if hasattr(bar, "set_postfix") and (_i & 1023) == 0 and acc:
            bar.set_postfix(accept="%.1f%%" % (100 * acc / (_i + 1)),
                            raw="%.2e" % (raw / acc), ff="%.2e" % (ff / acc))
    a = acc / N
    return {"p": p, "N": N, "accepted": acc, "accept_frac": a,
            "raw_pL": (raw / acc if acc else float("nan")),
            "feedforward_pL": (ff / acc if acc else float("nan")),
            "raw_error_sum": raw, "feedforward_error_sum": ff}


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
    sizes = [N // workers + (i < N % workers) for i in range(workers)]
    child_seeds = np.random.SeedSequence(seed).spawn(workers)
    jobs = [(p, size, sb, int(ch.generate_state(1, dtype=np.uint64)[0]), mode)
            for size, ch in zip(sizes, child_seeds)]
    partial = []
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(_run_chunk, j) for j in jobs]
        for fut in tqdm(as_completed(futures), total=len(futures), desc="%s p=%g" % (mode, p),
                        unit="chunk", dynamic_ncols=True):
            partial.append(fut.result())
    accepted = sum(r["accepted"] for r in partial)
    raw = sum(r["raw_error_sum"] for r in partial)
    ff = sum(r["feedforward_error_sum"] for r in partial)
    return {"p": p, "N": N, "mode": mode, "accepted": accepted, "accept_frac": accepted / N,
            "raw_pL": raw / accepted if accepted else float("nan"),
            "feedforward_pL": ff / accepted if accepted else float("nan")}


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
    import math
    if len(sys.argv) >= 3:
        p = float(sys.argv[1]); N = int(sys.argv[2])
        sb = int(sys.argv[3]) if len(sys.argv) > 3 else 8
        seed = int(sys.argv[4]) if len(sys.argv) > 4 else 0
        mode = sys.argv[5] if len(sys.argv) > 5 else "T"   # "T" exact | "S" Clifford proxy
        r = run_parallel(p, N, sb, seed, mode)
        print("mode=%s p=%.4g N=%d accepted=%d(%.1f%%)  raw_pL=%.4e  feedforward_pL=%.4e"
              % (mode, r["p"], r["N"], r["accepted"], 100 * r["accept_frac"], r["raw_pL"], r["feedforward_pL"]))
        save_results(
            "ft_check_steane_%s_p%s_N%d.json" % (mode, format(p, "g"), N),
            {"code": "[[7,1,3]]", "preparation": "flagged Goto prep", "mode": mode,
               "sb": sb, "seed": seed, "workers": min(_available_cores(), N),
               "noise": {"p_2q": p,
                       "p_1q": float(ONE_QUBIT_ERROR_RATE) if ONE_QUBIT_ERROR_RATE is not None else p * 0.01,
                       "p_reset": p,
                       "p_measure": p * MEASUREMENT_ERROR_RATIO,
                       "p_memory": float(IDLE_ERROR_RATE) if IDLE_ERROR_RATE is not None else p * 0.1},
               "results": [r]},
        )
        return
    N = 10**6
    print("Helios-noise feed-forward benchmark, Steane [[7,1,3]] (flagged Goto prep).")
    print("modes: T = exact |T> (T-injection);  S = Clifford proxy (T->S, CH->CX, prepares |+_L>)")
    print("(pass  P N SB SEED MODE  for a single point; MODE in {T,S})\n")
    all_res = {}
    for mode in ("T", "S"):
        print("===== mode %s =====" % mode)
        print("%-8s %9s %9s %14s %16s" % ("p", "N", "accept", "raw p_L", "feedfwd p_L"))
        res = []
        for p in (8e-4, 1e-3, 2e-3, 4e-3, 6e-3, 8e-3):
            r = run_parallel(p, N, sb=8, seed=0, mode=mode); res.append(r)
            print("%-8g %9d %8.1f%% %14.3e %16.3e"
                  % (p, r["N"], 100 * r["accept_frac"], r["raw_pL"], r["feedforward_pL"]))

        def slope(key):
            a, b = res[0], res[-1]
            if a[key] > 0 and b[key] > 0:
                return math.log(a[key] / b[key]) / math.log(a["p"] / b["p"])
            return float("nan")

        rs, fs = slope("raw_pL"), slope("feedforward_pL")
        print("slope  raw = %.2f    feed-forward = %.2f\n" % (rs, fs))
        all_res[mode] = {"slopes": {"raw": rs, "feedforward": fs}, "results": res}
    save_results(
        "ft_check_steane_sweep_N%d.json" % N,
        {"code": "[[7,1,3]]", "preparation": "flagged Goto prep",
         "sb": 8, "seed": 0, "workers": min(_available_cores(), N), "by_mode": all_res},
    )


if __name__ == "__main__":
    main()
