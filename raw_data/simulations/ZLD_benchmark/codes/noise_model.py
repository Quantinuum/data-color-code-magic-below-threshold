#!/usr/bin/env python3
"""
Custom circuit-level noise model (idling-aware), ported to operate on **symft text**.

This is the reference circuit-level noise model (CustomErrorModel + the abstract-circuit
idling machinery), adapted so it works with symft:

  * The circuit is represented as symft/stim TEXT (not a stim.Circuit), because the
    exact-mode circuits contain T / T_DAG / SQRT_Y gates that stim cannot hold.
  * `partition_circ` and `add_idling_gates` are reused VERBATIM (pure Python).
  * The two stim-I/O functions are replaced by text-based versions:
        symft_text_to_abstract(text)         (was stim_circuit_to_abstract_circuit)
        abstract_to_symft_text(abs, em)       (was abstract_circuit_to_noisy_stim_circuit)
    and the latter additionally supports T / T_DAG / SQRT_Y / SQRT_Y_DAG as 1q gates
    (DEPOLARIZE1 @ p_1q), which the original raised on.

Noise placement (unchanged from the original model):
    1q gate            -> DEPOLARIZE1(p_1q)   after
    2q gate            -> DEPOLARIZE2(p_2q)   after
    R / RZ (reset)     -> X_ERROR(p_init)     after
    M / MZ (measure)   -> M(p_meas)           (measurement flip probability)
    IDLE(d)            -> Z_ERROR(min(.5, d*p_linear_mem))          (linear memory)
                       [+ Z_ERROR(d^2*p_coherent_mem), DEPOLARIZE1(d*p_leakage)]
    DETECTOR / OBSERVABLE_INCLUDE : passed through (annotations, pinned in idling pass)

Idle time `d` for a gate on qubit q = number of empty depth-1 slices on q until its
next gate (via ASAP+postpone circuit partitioning).

Usage:
    from noise_model import CustomErrorModel, add_noise
    em = CustomErrorModel(p_1q=2.5e-5, p_2q=8e-4, p_meas=8e-4, p_init=8e-4,
                          p_linear_mem=6.3e-3 * 0.03)
    noisy_text = add_noise(ideal_text, em)
"""

import os
import re


# ============================================================================
# Error model + abstract gate  (verbatim from the reference model)
# ============================================================================

class CustomErrorModel:
    """Note: errors in the error model are probabilities, not infidelities."""

    def __init__(self, *, p_1q: float = 0.0, p_2q: float = 0.0, p_meas: float = 0.0,
                 p_init: float = 0.0, p_linear_mem: float = 0.0,
                 p_coherent_mem: float = 0.0, p_leakage: float = 0.0):
        self.p_1q = p_1q
        self.p_2q = p_2q
        self.p_meas = p_meas
        self.p_init = p_init
        self.p_linear_mem = p_linear_mem
        self.p_coherent_mem = p_coherent_mem
        self.p_leakage = p_leakage


class QGate:
    """A class to represent gates."""

    def __init__(self, name: str, targets: list, tag: str = '', arg=None,
                 classical_reg: list = None):
        self.name = name
        self.targets = targets
        self.tag = tag
        self.arg = arg
        self.classical_reg = classical_reg


# ============================================================================
# Gate sets recognised by the text I/O
# ============================================================================

ONE_Q = {"X", "Y", "Z", "S", "S_DAG", "H", "T", "T_DAG",
         "SQRT_X", "SQRT_X_DAG", "SQRT_Y", "SQRT_Y_DAG", "H_YZ"}
TWO_Q = {"CX", "CNOT", "CY", "CZ", "SWAP"}
RESET = {"R", "RZ", "RX"}
MEAS = {"M", "MZ", "MX"}
# Comment line that keeps the gates on the next line at their earliest time step.
PIN_MARKER = "#@pin"
_REC = re.compile(r"rec\[(-?\d+)\]")


# ============================================================================
# Text  <->  abstract circuit  (replace the stim-I/O functions)
# ============================================================================

def symft_text_to_abstract(text: str) -> list:
    """Parse text like _parse_text, tagging gates on the line after PIN_MARKER as pinned."""
    abst = []
    pin_next = False
    for line in text.splitlines():
        if line.strip() == PIN_MARKER:
            pin_next = True
            continue
        gates = _parse_text(line)
        if pin_next and gates:
            for gate in gates:
                gate.tag = "pin"
            pin_next = False
        abst.extend(gates)
    return abst


def _parse_text(text: str) -> list:
    """Parse symft/stim circuit TEXT into a list of QGate. TICKs and comments are
    dropped (idling is recomputed from the gate structure). Multi-target gates are
    split into single QGates. DETECTOR/OBSERVABLE targets keep their rec offsets."""
    abst = []
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith("#") or s == "TICK":
            continue
        parts = s.split()
        name = parts[0]
        if name == "DETECTOR":
            recs = [int(_REC.match(t).group(1)) for t in parts[1:] if _REC.match(t)]
            abst.append(QGate("DETECTOR", recs))
        elif name.startswith("OBSERVABLE_INCLUDE"):
            obs = int(re.match(r"OBSERVABLE_INCLUDE\((\d+)\)", name).group(1))
            recs = [int(_REC.match(t).group(1)) for t in parts[1:] if _REC.match(t)]
            abst.append(QGate("OBSERVABLE_INCLUDE", recs, arg=[obs]))
        elif name in TWO_Q and any(t.startswith("rec[") for t in parts[1:]):
            # classically-controlled Pauli (e.g. "CX rec[-3] 8"): a software Pauli-frame
            # correction. Re-emit verbatim (noiseless); register the physical qubit(s) for
            # idling. rec[] offsets are preserved because noise ops add no measurements.
            qs = [int(t) for t in parts[1:] if not t.startswith("rec[")]
            abst.append(QGate("CFEEDBACK", qs, arg=s))
        elif name == "MPP" or name.startswith("MPP("):
            # joint-parity measurement(s): each parts[i] is a Pauli product like X0*X2*X4.
            # One QGate per product; targets = the qubits it touches (for idling); the raw
            # product string is stored in .arg so it can be re-emitted verbatim.
            for prod in parts[1:]:
                qs = [int(m.group(1)) for m in
                      (re.match(r"[XYZ](\d+)", tt) for tt in prod.split("*")) if m]
                abst.append(QGate("MPP", qs, arg=prod))
        elif name in TWO_Q:
            qs = [int(t) for t in parts[1:]]
            for i in range(0, len(qs), 2):
                abst.append(QGate(name, [qs[i], qs[i + 1]]))
        else:  # 1q gate / reset / measurement — split targets
            qs = [int(t) for t in parts[1:]]
            for q in qs:
                abst.append(QGate(name, [q]))
    return abst


def abstract_to_symft_text(abs_circ: list, em: CustomErrorModel = None) -> str:
    """Build noisy symft TEXT from an abstract circuit + error model."""
    if em is None:
        em = CustomErrorModel()
    out = []
    for g in abs_circ:
        tg = " ".join(str(t) for t in g.targets)
        if g.name in ONE_Q:
            out.append(f"{g.name} {tg}")
            if em.p_1q > 0:
                out.append(f"DEPOLARIZE1({em.p_1q}) {tg}")
        elif g.name in TWO_Q:
            out.append(f"{g.name} {tg}")
            if em.p_2q > 0:
                out.append(f"DEPOLARIZE2({em.p_2q}) {tg}")
        elif g.name in RESET:
            out.append(f"{g.name} {tg}")
            if em.p_init > 0:
                out.append(f"X_ERROR({em.p_init}) {tg}")
        elif g.name in MEAS:
            if em.p_meas > 0:
                out.append(f"{g.name}({em.p_meas}) {tg}")
            else:
                out.append(f"{g.name} {tg}")
        elif g.name == "MPP":
            # re-emit the joint-parity measurement (arg holds the Pauli product);
            # apply the same measurement-flip probability as ordinary readout.
            if em.p_meas > 0:
                out.append(f"MPP({em.p_meas}) {g.arg}")
            else:
                out.append(f"MPP {g.arg}")
        elif g.name == "CFEEDBACK":
            out.append(g.arg)   # verbatim; classical Pauli-frame update is noiseless
        elif g.name == "IDLE":
            d = g.arg
            if d and d > 0:
                if em.p_linear_mem > 0:
                    out.append(f"Z_ERROR({min(0.5, d * em.p_linear_mem)}) {tg}")
                if em.p_coherent_mem > 0:
                    out.append(f"Z_ERROR({min(0.5, (d ** 2) * em.p_coherent_mem)}) {tg}")
                if em.p_leakage > 0:
                    out.append(f"DEPOLARIZE1({min(0.5, d * em.p_leakage)}) {tg}")
        elif g.name == "DETECTOR":
            out.append("DETECTOR " + " ".join(f"rec[{i}]" for i in g.targets))
        elif g.name == "OBSERVABLE_INCLUDE":
            out.append(f"OBSERVABLE_INCLUDE({int(g.arg[0])}) "
                       + " ".join(f"rec[{i}]" for i in g.targets))
        else:
            raise ValueError(f"gate {g.name} is not supported in the abstract circuit")
    return "\n".join(out)


# Nominal Helios operating point (from the reference apply_noise).

HELIOS_NOMINAL = dict(p_1q=2.5e-5, p_2q=8e-4,
                      p_meas=float(os.environ.get("FT_HELIOS_P_MEAS", "8e-4")), p_init=8e-4,
                      p_linear_mem=6.3e-3 * 0.03)


def helios_em(scale: float = 1.0) -> CustomErrorModel:
    """CustomErrorModel at the nominal Helios rates times `scale` (scale=1 = device)."""
    return CustomErrorModel(**{k: v * scale for k, v in HELIOS_NOMINAL.items()})


def em_from_p(p: float) -> CustomErrorModel:
    """CustomErrorModel parameterized by the physical **2q gate error** p (like the
    kt_17_1_5 convention where 2q=p).  p == p_2q; the other rates keep their Helios
    ratios to p_2q, so the whole operating point scales with p:

        p_2q = p            p_1q  = p * 0.03125     p_meas = p * 0.00125
        p_init = p          p_linear_mem = p * 0.23625

    e.g. p=1e-3 is ~1.25x the nominal Helios device point; p=1e-2 is ~12.5x.
    """
    return helios_em(p / HELIOS_NOMINAL["p_2q"])


SI1000_P_NOMINAL = 8e-4   # 2Q gate error at scale=1 (matches Helios nominal p_2q)

_SI1000_TWO_Q = {"CX", "CZ", "CNOT", "SWAP"}
_SI1000_ONE_Q = {"H", "H_YZ", "S", "S_DAG", "T", "T_DAG", "SQRT_Y", "SQRT_X",
                 "SQRT_X_DAG", "SQRT_Y_DAG", "X", "Y", "Z"}


def add_si1000_noise(circuit_text: str, p: float, skip_injection: bool = True,
                     num_qubits: int = None) -> str:
    """SI1000 noise model: p for 2Q gates, p/10 for 1Q / idle / reset / meas.

    If num_qubits is None it is auto-detected from the max qubit index in the
    circuit (used to broadcast the per-tick idle DEPOLARIZE1 over all qubits).
    """
    lines = circuit_text.splitlines()

    if num_qubits is None:
        max_q = -1
        for line in lines:
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            parts = s.split()
            if parts[0] in ("TICK", "DETECTOR") or parts[0].startswith("OBSERVABLE_INCLUDE"):
                continue
            for t in parts[1:]:
                if not t.startswith("rec[") and t.lstrip("-").isdigit():
                    max_q = max(max_q, int(t))
        num_qubits = max_q + 1

    noisy = []
    past_first_tick = False

    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            noisy.append(line)
            continue
        parts = stripped.split()
        gate = parts[0]

        if gate == "TICK":
            if past_first_tick or not skip_injection:
                noisy.append(f"DEPOLARIZE1({p / 10}) " +
                             " ".join(str(q) for q in range(num_qubits)))
            noisy.append(line)
            past_first_tick = True
            continue

        if not past_first_tick and skip_injection:
            noisy.append(line)
            continue

        if gate == "DETECTOR" or gate.startswith("OBSERVABLE_INCLUDE"):
            noisy.append(line)
        elif gate in ("R", "RX"):
            noisy.append(line)
            targets = [t for t in parts[1:] if not t.startswith("rec[")]
            if targets:
                noisy.append(f"X_ERROR({p / 10}) " + " ".join(targets))
        elif gate == "M":
            targets = [t for t in parts[1:] if not t.startswith("rec[")]
            if targets:
                noisy.append(f"X_ERROR({p / 10}) " + " ".join(targets))
            noisy.append(line)
        elif gate in _SI1000_TWO_Q:
            noisy.append(line)
            # classically-controlled Pauli (e.g. "CX rec[-3] 8"): a software Pauli-frame
            # update, not a physical 2Q gate -> emit verbatim, no DEPOLARIZE2.
            if any(t.startswith("rec[") for t in parts[1:]):
                continue
            targets = parts[1:]
            for i in range(0, len(targets) - 1, 2):
                noisy.append(f"DEPOLARIZE2({p}) {targets[i]} {targets[i + 1]}")
        elif gate in _SI1000_ONE_Q:
            noisy.append(line)
            targets = [t for t in parts[1:] if not t.startswith("rec[")]
            if targets:
                noisy.append(f"DEPOLARIZE1({p / 10}) " + " ".join(targets))
        elif gate == "I":
            noisy.append(line)
            targets = [t for t in parts[1:] if not t.startswith("rec[")]
            if targets:
                noisy.append(f"DEPOLARIZE1({p / 10}) " + " ".join(targets))
        else:
            noisy.append(line)

    return "\n".join(noisy)


def _add_noise_full(text: str, em: CustomErrorModel = None) -> str:
    abst = symft_text_to_abstract(text)
    abst = add_idling_gates(abst)
    return abstract_to_symft_text(abst, em)


def add_noise_fast(text: str, em: CustomErrorModel = None) -> str:
    """Add the same idling-aware noise as ``add_noise`` using the fast scheduler."""
    abst = symft_text_to_abstract(text)
    abst = add_idling_gates_fast(abst)
    return abstract_to_symft_text(abst, em)


def add_noise(text: str, em: CustomErrorModel = None, skip_injection: bool = False) -> str:
    """Ideal symft text -> noisy symft text (idling-aware).

    If skip_injection, everything up to and including the first TICK (the injection /
    encoder region, which has no measurements) is emitted verbatim/noiseless and only
    the rest is noised -- matching the 'cultivation only' convention. Detector rec[]
    indices are unaffected because the encoder contains no measurements.
    """
    if skip_injection:
        lines = text.splitlines()
        it = next((i for i, l in enumerate(lines) if l.strip() == "TICK"), None)
        if it is not None:
            head = "\n".join(lines[:it + 1])
            tail = "\n".join(lines[it + 1:])
            return head + "\n" + _add_noise_full(tail, em)
    return _add_noise_full(text, em)


# ============================================================================
# Idling + partitioning  (verbatim from the reference model)
# ============================================================================

def add_idling_gates(circ: list, annotations: list = ['DETECTOR', 'OBSERVABLE_INCLUDE', 'HERALDED_ERASE']):
    '''given a circuit as a list of QGates, return a circuit which adds IDLE gates with arg equal to how many
    depth-1 are there between two consecutive gates on each qubit (or untill the end of the circuit if it's the last gate).
    In a fully dense circuit, there are 1 depth-1 idling between each 2-qubit gate.
    It ignores any gate whose name is included in the annotations argument when calculating idling times between
    consecutive gates'''

    new_circ = [[] for _ in range(len(circ))]
    circ_w_indexed_tags = [QGate(g.name, g.targets, g.tag + f'__{t}', g.arg, g.classical_reg) for t, g in enumerate(circ)]

    for g in circ_w_indexed_tags[::-1]:
        if g.name in annotations:
            t = int(g.tag.split('__')[-1])
            original_tag = g.tag[:g.tag.rfind('__')]
            new_circ[t].append(QGate(g.name, g.targets, original_tag, g.arg, g.classical_reg))
            del circ_w_indexed_tags[t]

    circ_partitioned = partition_circ(circ_w_indexed_tags)

    # remove identity gates from slices (they have served their purpose in shaping circuit slices)
    circ_partitioned = [[g for g in part if g.name != 'I'] for part in circ_partitioned]

    for d, part in enumerate(circ_partitioned):
        for g in part:
            t = int(g.tag.split('__')[-1])
            original_tag = g.tag[:g.tag.rfind('__')]
            new_circ[t].append(QGate(g.name, g.targets, original_tag, g.arg, g.classical_reg))
            for q in g.targets:
                dd = d + 1
                while dd < len(circ_partitioned):
                    if q not in [i for g in circ_partitioned[dd] for i in g.targets]:
                        dd += 1
                    else:
                        break

                new_circ[t].append(QGate('IDLE', [q], '', dd - d - 1))
    return [g for gs in new_circ for g in gs]


def add_idling_gates_fast(
    circ: list,
    annotations: list = ['DETECTOR', 'OBSERVABLE_INCLUDE', 'HERALDED_ERASE'],
):
    """Equivalent idle insertion using dependency levels instead of repeated scans."""
    scheduled = [g for g in circ if g.name not in annotations]
    if not scheduled:
        return list(circ)

    earliest = []
    last_layer = {}
    for gate in scheduled:
        layer = max((last_layer.get(qubit, -1) + 1 for qubit in gate.targets), default=0)
        earliest.append(layer)
        for qubit in gate.targets:
            last_layer[qubit] = layer
    depth = max(earliest) + 1

    layers = earliest.copy()
    next_layer = {}
    for index in range(len(scheduled) - 1, -1, -1):
        gate = scheduled[index]
        if gate.name not in ('M', 'MPP') and gate.tag != 'pin':
            latest = min(
                (next_layer.get(qubit, depth) - 1 for qubit in gate.targets),
                default=depth - 1,
            )
            layers[index] = max(earliest[index], latest)
        for qubit in gate.targets:
            next_layer[qubit] = layers[index]

    next_use = {}
    idle_after = [[] for _ in scheduled]
    for index in range(len(scheduled) - 1, -1, -1):
        gate = scheduled[index]
        for qubit in gate.targets:
            idle_after[index].append(
                (qubit, next_use.get(qubit, depth) - layers[index] - 1)
            )
            next_use[qubit] = layers[index]

    result = []
    scheduled_index = 0
    for gate in circ:
        result.append(gate)
        if gate.name in annotations:
            continue
        for qubit, idle in idle_after[scheduled_index]:
            result.append(QGate('IDLE', [qubit], '', idle))
        scheduled_index += 1
    return result


def partition_circ(C: list):
    '''
    given a circuit as an array of instructions
    C=[(gate_name_1: str,gate_support_1: List[int]),(gate_name_2: str,gate_support_2: List[int]), ...]
    return C_partitioned = [C_1,C_2,...] such that each C_i is a subset of C, all gates in C_i can be applied simultaneously,
    and applying C1 then C2 then C3 etc will result in the same cirucit as C. For example the depth of C = len(C_partitioned).
    this is a naive implimentation and is not necessarily optimal. It first pushes back everything so every gate is applied as soon as possible.
    then it push forward everything except measurements to happen as late as possible (helps with memory error. e.g. better to reset a qubit as late as possible)
    '''
    CC = C.copy()

    C_partitioned = []
    while CC:
        partition = []
        engaged_qubits = set()

        idx = 0
        while idx < len(CC):
            gate = CC[idx]
            if not (engaged_qubits & set(gate.targets)):
                partition.append(gate)
                engaged_qubits.update(gate.targets)
                del CC[idx]
            else:
                engaged_qubits.update(gate.targets)
                idx += 1

        C_partitioned.append(partition)

    depth = len(C_partitioned)

    # postpone everything except measurements to as late as possible
    for i in range(depth - 2, -1, -1):
        idx = 0
        while idx < len(C_partitioned[i]):
            gate = C_partitioned[i][idx]
            if gate.name in ('M', 'MPP'):
                idx += 1
                continue
            # at the end of the while loop, j would be the index of the latest depth
            # that this gate can be pushed to.
            j = i
            while j < depth - 1:
                if any([q in gate1.targets for q in gate.targets for gate1 in C_partitioned[j + 1]]):
                    break
                j += 1
            if j == i:
                idx += 1
            else:
                del C_partitioned[i][idx]
                C_partitioned[j].append(gate)

    return C_partitioned
