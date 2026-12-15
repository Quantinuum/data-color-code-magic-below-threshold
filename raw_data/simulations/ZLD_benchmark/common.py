"""Shared machinery: noise model, explicit per-shot fault sampling, acceptance, decoding."""

import importlib
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "codes"))
import symft  # noqa: E402
from noise_model import (CustomErrorModel, abstract_to_symft_text, add_idling_gates_fast,  # noqa: E402
                         add_noise_fast, symft_text_to_abstract)

CIRCUITS = HERE / "circuits"
CODE_MODULES = {"1715": "ft_check_17_1_5", "1915": "ft_check_19_1_5", "steane": "ft_check_steane"}
CORRECTIONS = ((0, 0), (1, 0), (0, 1), (1, 1))
PAULIS_1 = ("X", "Y", "Z")
PAULIS_2 = [(a, b) for a in "IXYZ" for b in "IXYZ" if a + b != "II"]

# Standard Helios-like model at the 2q error rate p (the benchmark uses p = 8e-4).
P_1Q = 2.5e-5
MEASUREMENT_RATIO = 0.00125
P_INIT = 8e-4
P_IDLE_Z_PER_LAYER = 1.89e-4
# "scaled": every rate is multiplied by p / P_REF, so it equals "standard" at p = P_REF.
P_REF = 8e-4

# Device-inspired model ("ali"): pecos_selene.qsystem_model_alpha() with d=5, n_patch=6, scale 0.75, 0.035 per layer
_ALPHA = dict(p1=2.5e-5, p2=8e-4, p_meas_0=1e-6, p_prep=5e-4, linear_rate=0.0079,
              quadratic_rate=0.058, z_fraction=0.23, leak_fraction=0.77, xtalk_local=1.5e-5,
              xtalk_global=1.5e-5)
_D, _N_PATCH, _SCALE, _LAYER_TIME = 5, 6, 0.75, 0.035
ALI = {
    "p_1q": 1.5 * _ALPHA["p1"],
    "p_2q": 1.25 * _ALPHA["p2"],
    "p_meas": _ALPHA["p_meas_0"] + _ALPHA["xtalk_local"]
              + ((3 * _D ** 2 + 1) / 4 - 2) * _N_PATCH / 2 * _ALPHA["xtalk_global"],
    "p_init": _ALPHA["p_prep"],
    "p_linear_mem": _SCALE * 1.5 * _ALPHA["z_fraction"] * _ALPHA["linear_rate"] * _LAYER_TIME,
    "p_coherent_mem": _SCALE ** 2 * 1.5 * (np.pi * _LAYER_TIME * _ALPHA["quadratic_rate"]) ** 2,
    "p_leakage": _SCALE * 1.5 * _ALPHA["leak_fraction"] * _ALPHA["linear_rate"] * _LAYER_TIME,
}
NOISE_MODELS = ("standard", "ali", "scaled")


def noise_parameters(p, model="standard"):
    if model == "ali":
        return {"model": "ali", **ALI}
    s = p / P_REF if model == "scaled" else 1.0
    return {"model": model, "p_2q": p, "p_1q": P_1Q * s, "p_meas": p * MEASUREMENT_RATIO,
            "p_init": P_INIT * s, "p_idle_z_per_layer": P_IDLE_Z_PER_LAYER * s}


def error_model(p, model="standard"):
    """standard: only p_2q, p_meas follow p; scaled: all rates follow p; ali: fixed (p ignored)."""
    if model == "ali":
        return CustomErrorModel(**ALI)
    n = noise_parameters(p, model)
    return CustomErrorModel(p_1q=n["p_1q"], p_2q=p, p_meas=n["p_meas"], p_init=n["p_init"],
                            p_linear_mem=n["p_idle_z_per_layer"], p_coherent_mem=0.0,
                            p_leakage=0.0)


def readout_error(p, model="standard"):
    return ALI["p_meas"] if model == "ali" else p * MEASUREMENT_RATIO


def noisy(lines, p, model="standard"):
    """Insert the noise (ASAP + postpone scheduling, idling-aware) into a circuit."""
    return add_noise_fast("\n".join(lines), error_model(p, model)).splitlines()


def noisy_then_wait(lines, qubits, layers, p, model="standard"):
    """noisy(lines), with `qubits` idling `layers` more layers after the end as one idle gap."""
    abstract = add_idling_gates_fast(symft_text_to_abstract("\n".join(lines)))
    last = {g.targets[0]: i for i, g in enumerate(abstract) if g.name == "IDLE"}
    for q in qubits:
        abstract[last[q]].arg += layers
    return abstract_to_symft_text(abstract, error_model(p, model)).splitlines()


def depth(lines):
    """Number of time layers (every gate, reset, measurement or feedback is one layer), as in noisy()."""
    time, layers = defaultdict(int), 0
    for line in lines:
        tokens = line.split()
        if not tokens or tokens[0].startswith("#") or tokens[0] == "TICK":
            continue
        qs = [int(t) for t in tokens[1:] if t.isdigit()]
        two = tokens[0] in ("CX", "CNOT", "CY", "CZ", "SWAP") and not any("rec[" in t for t in tokens)
        for group in (zip(qs[::2], qs[1::2]) if two else ((q,) for q in qs)):
            layer = max(time[q] for q in group) + 1
            for q in group:
                time[q] = layer
            layers = max(layers, layer)
    return layers


def load_code(name):
    """Code tables and LUT decoder of the repo checker; enc = logical qubit after DEC."""
    code = importlib.import_module(CODE_MODULES[name])
    code.enc = getattr(code, "ENC", 0)
    code.anc = list(getattr(code, "ANC", [q for q in range(code.N_DATA) if q != code.enc]))
    return code


def read_circuit(path):
    return [l for l in Path(path).read_text().splitlines() if l.strip() and not l.startswith("#")]


def reset_unreset(lines):
    """Prepend a reset on every qubit whose first operation is not a reset (init error everywhere)."""
    first = {}
    for line in lines:
        tokens = line.split()
        for t in tokens[1:]:
            if t.isdigit():
                first.setdefault(int(t), tokens[0])
    qubits = sorted(q for q, op in first.items() if op != "R")
    return (["R " + " ".join(map(str, qubits))] if qubits else []) + lines


# ---------------------------------------------------------------------------
# explicit faults: the noisy text is split into an ideal template + independent fault sites
# ---------------------------------------------------------------------------
_NOISE = ("DEPOLARIZE1(", "DEPOLARIZE2(", "Z_ERROR(", "X_ERROR(", "M(")


def fault_sites(noisy_lines):
    template, sites = [], []
    for line in noisy_lines:
        s = line.strip()
        if not s.startswith(_NOISE):
            template.append(line)
            continue
        kind, rest = s.split("(", 1)
        probability, qubits = float(rest.split(")")[0]), rest.split(")", 1)[1].split()
        if kind == "M":
            for qubit in qubits:
                template.append("M " + qubit)
                sites.append((len(template), kind, (qubit,), probability))
        elif kind == "DEPOLARIZE2":
            for i in range(0, len(qubits), 2):
                sites.append((len(template), kind, (qubits[i], qubits[i + 1]), probability))
        else:
            for qubit in qubits:
                sites.append((len(template), kind, (qubit,), probability))
    return template, sites


def sample_configurations(sites, shots, rng):
    """Group `shots` independent noise realisations by their (site, Pauli) fault configuration."""
    events = defaultdict(list)
    for index, (_, kind, _, probability) in enumerate(sites):
        hits = rng.binomial(shots, probability)
        if not hits:
            continue
        choices = (rng.integers(3, size=hits) if kind == "DEPOLARIZE1" else
                   rng.integers(15, size=hits) if kind == "DEPOLARIZE2" else
                   np.zeros(hits, int))
        for shot, choice in zip(rng.choice(shots, hits, replace=False), choices):
            events[int(shot)].append((index, int(choice)))
    counts = defaultdict(int)
    for faults in events.values():
        counts[tuple(faults)] += 1
    counts[()] += shots - len(events)
    return counts


def fault_lines(site, choice):
    _, kind, qubits, _ = site
    if kind == "DEPOLARIZE1":
        return ["%s %s" % (PAULIS_1[choice], qubits[0])]
    if kind == "DEPOLARIZE2":
        return ["%s %s" % (p, q) for p, q in zip(PAULIS_2[choice], qubits) if p != "I"]
    return ["%s %s" % (kind[0], qubits[0])]


def with_faults(template, sites, faults):
    inserts = defaultdict(list)
    for index, choice in faults:
        position, kind, qubits = sites[index][:3]
        if kind == "M":
            # readout flip = X before and after M; feed-forward sees the flipped bit
            inserts[position - 1].append("X " + qubits[0])
            inserts[position].append("X " + qubits[0])
        else:
            inserts[position].extend(fault_lines(sites[index], choice))
    lines = []
    for position, line in enumerate(template):
        lines.extend(inserts.get(position, ()))
        lines.append(line)
    lines.extend(inserts.get(len(template), ()))
    return lines


# ---------------------------------------------------------------------------
# acceptance (noiseless affine span of the flags) and LUT decoding
# ---------------------------------------------------------------------------
def reference_flags(prep):
    """Number of flag measurements and the noiseless affine span (offset, GF(2) basis)."""
    from ft_check_17_1_5 import _gf2_basis
    nflags = sum(len(l.split()) - 1 for l in prep if l.split()[:1] == ["M"])
    rows = np.asarray(symft.Circuit("\n".join(prep)).sample(shots=2000, seed=7), np.uint8)
    m0 = rows[0]
    return nflags, (m0, _gf2_basis(rows ^ m0))


def accepted_rows(flags, reference):
    m0, basis = reference
    residual = flags ^ m0
    for pivot, row in basis:
        residual[residual[:, pivot].astype(bool)] ^= row
    return ~residual.any(axis=1)


def decode_table(syndromes, code):
    """Index into CORRECTIONS of the LUT correction for each syndrome row (columns = code.anc)."""
    keys, inverse = np.unique(syndromes, axis=0, return_inverse=True)
    choice = np.array([
        CORRECTIONS.index(code.decode({q: int(b) for q, b in zip(code.anc, key)}))
        for key in keys
    ])
    return choice[inverse.reshape(-1)]


def clopper_pearson(k, n):
    from scipy.stats import beta
    return [float(beta.ppf(0.025, k, n - k + 1)) if k else 0.0,
            float(beta.isf(0.025, k + 1, n - k)) if k < n else 1.0]
