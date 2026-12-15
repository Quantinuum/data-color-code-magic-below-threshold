"""Per-shot circuits for the Steane SU(2) mirror T-sequence hardware experiment.

A shot's circuit is fixed once its real-time decisions are known. Each recorded decoder flip sets
the logical outcome of its round; the outcomes set every feedforward S-dagger and the Pauli
corrections at the end of each sequence, and those are the only data-dependent gates.
``build_shot_circuit`` replays that classical control on a recorded shot and returns the physical
gate list, with one detector per verification ancilla and per measured stabilizer, and one
observable per round: the logical read-out of the block measured in that round.

Two approximations make the circuit Clifford:

- every repeat-until-success preparation is its first, accepted attempt, so each verification
  ancilla is a detector whose recorded value is 0;
- each ``|T>`` preparation is its Clifford proxy, the same flagged circuit with the non-Clifford
  angles doubled (``RZZ(pi/4) -> RZZ(pi/2)``, ``RY(pi/4) -> RY(pi/2)``).

Observables are not deterministic (each teleportation outcome is uniformly random); a DEM only
needs which faults flip them, which is well defined for a Clifford circuit.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

BLOCK_LENGTH = 7
#: Stabilizer supports, bit q = qubit q. The code is self-dual: X and Z checks share supports.
CHECKS = (0b1111000, 0b1100110, 0b1010101)
#: Support of the logical X and Z operators.
LOGICAL = 0b0000111
#: Qubits that take a Z after the transversal S-dagger, so that it acts as the logical S-dagger.
S_SIGNATURE = 0b0110100
#: Weight-3 representative of logical Z checked by the |0> preparation's verification ancilla.
ZERO_VERIFICATION = (0, 5, 6)

PHASES = ("forward_warmup", "forward", "backward_warmup", "backward", "final")
DATASET_NAME = re.compile(r"steane_t_n_(\d+)_escalation_cap_(\d+)")

ONE_QUBIT = frozenset({"R", "H", "S", "S_DAG", "X", "Z", "SQRT_Y", "SQRT_Y_DAG", "M"})
TWO_QUBIT = frozenset({"CX", "CZ", "SQRT_ZZ"})
#: Diagonal single-qubit gates; Helios applies them as virtual frame changes.
VIRTUAL = frozenset({"S", "S_DAG", "Z"})

_DATA_SLOTS = (tuple(range(0, 7)), tuple(range(7, 14)))
_ANCILLAS = tuple(range(14, 19))
NUM_QUBITS = 19

Op = tuple[str, tuple[int, ...]]


@dataclass(frozen=True)
class Round:
    phase: str
    injection: int | None
    word: int
    flip: int
    erasure: int
    flags: tuple[int, ...]
    rus_retries: int | None


@dataclass(frozen=True)
class Shot:
    shot_id: int
    outcome: int
    initial_state_is_1: bool
    initial_basis_is_x: bool
    dagger_forward: tuple[bool, ...]
    rounds: tuple[Round, ...]

    @property
    def dagger_backward(self) -> tuple[bool, ...]:
        return tuple(not flag for flag in reversed(self.dagger_forward))


@dataclass(frozen=True)
class ShotCircuit:
    ops: tuple[Op, ...]
    num_measurements: int
    #: Measurement-record indices XORed by each detector, in time order.
    detectors: tuple[tuple[int, ...], ...]
    #: ``(round, check row)`` for a stabilizer detector; ``None`` for a verification ancilla.
    detector_sources: tuple[tuple[int, int] | None, ...]
    #: Block each detector checks; block ``r`` is the one measured in round ``r``.
    detector_blocks: tuple[int, ...]
    #: Measurement-record indices of each round's logical read-out.
    observables: tuple[tuple[int, ...], ...]
    #: Whether a logical S-dagger was applied, per block, as executed on hardware.
    s_dagger_blocks: tuple[bool, ...]


def dataset_parameters(path: Path) -> tuple[int, int]:
    """Return ``(num_t, escalation_cap)`` from a hardware file name."""
    match = DATASET_NAME.search(path.stem)
    if match is None:
        raise ValueError(f"cannot read num_t and escalation cap from {path.name}")
    return int(match[1]), int(match[2])


def load_shots(path: Path) -> tuple[list[Shot], list[int]]:
    """Parse ``[tag, value]`` records; shots without an ``outcome`` are returned as aborted ids."""
    shots: list[Shot] = []
    aborted: list[int] = []
    for record in json.loads(path.read_text()):
        tags: dict[str, list[Any]] = {}
        for tag, value in record:
            tags.setdefault(tag, []).append(value)
        if "outcome" not in tags:
            aborted.append(int(tags["shot_id"][0]))
            continue
        shots.append(parse_shot(tags))
    return shots, aborted


def parse_shot(tags: dict[str, list[Any]]) -> Shot:
    shot_id = int(tags["shot_id"][0])
    forward = tuple(bool(bit) for bit in tags["dagger_flags_forward"][0])
    rotations = len(forward)
    words = tags["measurements"]
    count = len(words)
    warmup = count - 2 * rotations - 2
    # The first retry count belongs to the initial |0> preparation; the final read-out has none.
    retries = tags["rus_retries"][1:]
    if warmup < 0 or len(retries) != count - 1:
        raise ValueError(f"shot {shot_id}: unexpected record layout")
    layout = (
        [("forward_warmup", None)] * warmup
        + [("forward", index) for index in range(rotations)]
        + [("backward_warmup", None)]
        + [("backward", index) for index in range(rotations)]
        + [("final", None)]
    )
    rounds = []
    for index, (phase, injection) in enumerate(layout):
        if bool(tags["measurement_basis_is_x"][index]) != (phase != "final"):
            raise ValueError(f"shot {shot_id}: unexpected basis at round {index}")
        rounds.append(
            Round(
                phase=phase,
                injection=injection,
                word=int(words[index]),
                flip=int(tags["decoder_flips"][index]) & 1,
                erasure=int(tags["decoder_erasures"][index]) & 1,
                flags=tuple(int(flag) for flag in tags["decoder_flags"][index]),
                rus_retries=int(retries[index]) if index < len(retries) else None,
            )
        )
    return Shot(
        shot_id=shot_id,
        outcome=int(tags["outcome"][0]),
        initial_state_is_1=bool(tags["initial_state_is_1"][0]),
        initial_basis_is_x=bool(tags["initial_basis_is_x"][0]),
        dagger_forward=forward,
        rounds=tuple(rounds),
    )


def parity(word: int) -> int:
    return int(word).bit_count() & 1


def support(word: int) -> tuple[int, ...]:
    return tuple(qubit for qubit in range(BLOCK_LENGTH) if word >> qubit & 1)


class _Builder:
    def __init__(self) -> None:
        self.ops: list[Op] = []
        self.num_measurements = 0
        self.detectors: list[tuple[int, ...]] = []
        self.detector_sources: list[tuple[int, int] | None] = []
        self.detector_blocks: list[int] = []
        self.observables: list[tuple[int, ...]] = []
        self.s_dagger_blocks: list[bool] = []

    def gate(self, name: str, *targets: int) -> None:
        self.ops.append((name, tuple(targets)))

    def transversal(self, name: str, block: Sequence[int]) -> None:
        self.gate(name, *block)

    def measure(self, qubits: Sequence[int]) -> tuple[int, ...]:
        self.gate("M", *qubits)
        start = self.num_measurements
        self.num_measurements += len(qubits)
        return tuple(range(start, self.num_measurements))

    def verification_detectors(self, records: Iterable[int]) -> None:
        for record in records:
            self.detectors.append((record,))
            self.detector_sources.append(None)
            self.detector_blocks.append(len(self.s_dagger_blocks))

    def read_block(self, records: Sequence[int], round_index: int) -> None:
        for row, check in enumerate(CHECKS):
            self.detectors.append(tuple(records[qubit] for qubit in support(check)))
            self.detector_sources.append((round_index, row))
            self.detector_blocks.append(round_index)
        self.observables.append(tuple(records[qubit] for qubit in support(LOGICAL)))

    def prepare_zero(self, data: Sequence[int], ancilla: int) -> None:
        """Non-fault-tolerant encoder, then one ancilla checking a weight-3 logical Z."""
        d = data
        self.transversal("R", d)
        for qubit in (1, 2, 3):
            self.gate("H", d[qubit])
        for control, target in ((1, 0), (3, 5), (2, 6), (1, 4), (2, 0), (3, 6), (1, 5), (6, 4)):
            self.gate("CX", d[control], d[target])
        self.gate("R", ancilla)
        for qubit in ZERO_VERIFICATION:
            self.gate("CX", d[qubit], ancilla)
        self.verification_detectors(self.measure((ancilla,)))
        self.s_dagger_blocks.append(False)

    def prepare_plus(self, data: Sequence[int], ancilla: int) -> None:
        self.prepare_zero(data, ancilla)
        self.transversal("H", data)

    def _controlled_h_proxy(self, control: int, target: int) -> None:
        self.gate("SQRT_Y_DAG", target)
        self.gate("CZ", control, target)
        self.gate("SQRT_Y", target)

    def _phase_conjugated_controlled_h(self, control: int, target: int) -> None:
        self.gate("S_DAG", target)
        self._controlled_h_proxy(control, target)
        self.gate("S", target)
        self.gate("H", target)

    def prepare_t_proxy(self, data: Sequence[int], ancillas: Sequence[int]) -> None:
        """Clifford proxy of the flagged |T> preparation, with its five checked ancillas."""
        d, a = data, ancillas
        self.transversal("R", d)
        self.transversal("R", a)
        for qubit in (d[3], d[1], d[2], a[0]):
            self.gate("H", qubit)
        # Time 1-3
        self.gate("CX", d[3], d[5])
        self.gate("CX", d[1], d[0])
        self.gate("CX", a[0], d[6])
        self.gate("CX", d[2], d[6])
        self.gate("CX", d[1], d[4])
        self.gate("CX", d[2], d[0])
        self.gate("CX", d[3], d[6])
        self.gate("CX", d[1], d[5])
        self.gate("H", a[1])
        self.gate("CX", a[1], a[2])
        # Time 4
        self.gate("S_DAG", d[3])
        self.gate("S_DAG", d[5])
        self.gate("H", d[1])
        self.gate("H", d[6])
        self.gate("SQRT_ZZ", d[1], d[6])
        self.gate("H", d[1])
        self.gate("H", d[6])
        self._controlled_h_proxy(a[1], d[3])
        self._controlled_h_proxy(a[2], d[5])
        self.gate("S", d[3])
        self.gate("H", d[3])
        self.gate("S", d[5])
        self.gate("H", d[5])
        # Time 5
        self.gate("S_DAG", d[0])
        self.gate("S_DAG", d[2])
        self.gate("CX", a[0], d[6])
        self.gate("CX", d[3], a[3])
        self._controlled_h_proxy(a[1], d[0])
        self._controlled_h_proxy(a[2], d[2])
        self.gate("H", a[0])
        self.gate("S", d[0])
        self.gate("H", d[0])
        self.gate("S", d[2])
        self.gate("H", d[2])
        # Time 6
        self.gate("S_DAG", d[1])
        self.gate("CX", d[6], d[4])
        self._controlled_h_proxy(a[1], d[1])
        self.gate("S", d[1])
        self.gate("H", d[1])
        self.gate("H", a[4])
        self.gate("CX", a[4], d[2])
        # Time 7
        self.gate("S_DAG", d[4])
        self.gate("S_DAG", d[6])
        self.gate("CX", d[2], a[3])
        self.gate("CX", a[4], d[3])
        self._controlled_h_proxy(a[1], d[4])
        self._controlled_h_proxy(a[2], d[6])
        self.gate("S", d[4])
        self.gate("H", d[4])
        self.gate("S", d[6])
        self.gate("H", d[6])
        # Time 8-9
        self.gate("CX", a[1], a[2])
        self.gate("CX", d[1], a[3])
        self.gate("CX", a[4], d[4])
        self.gate("H", a[1])
        self.gate("CX", d[4], a[3])
        self.gate("CX", a[4], d[1])
        self.gate("H", a[4])
        self.verification_detectors(self.measure(a))
        self.s_dagger_blocks.append(False)

    def logical_pauli(self, name: str, block: Sequence[int]) -> None:
        self.gate(name, *(block[qubit] for qubit in support(LOGICAL)))

    def logical_s_dagger(self, block: Sequence[int], block_index: int) -> None:
        self.transversal("S_DAG", block)
        self.gate("Z", *(block[qubit] for qubit in support(S_SIGNATURE)))
        self.s_dagger_blocks[block_index] = True


def build_shot_circuit(shot: Shot) -> ShotCircuit:
    """Return the shot's physical circuit with every feedforward gate as executed on hardware."""
    builder = _Builder()
    data = _DATA_SLOTS[0]
    builder.prepare_zero(data, _ANCILLAS[0])
    if shot.initial_state_is_1:
        builder.logical_pauli("X", data)
    if shot.initial_basis_is_x:
        builder.transversal("H", data)

    index = 0
    for warmup_phase, daggers in (
        ("forward_warmup", shot.dagger_forward),
        ("backward_warmup", shot.dagger_backward),
    ):
        warmups = sum(round_.phase == warmup_phase for round_ in shot.rounds)
        # An odd warm-up count gets a leading H so the warm-up's H gates cancel.
        if warmups % 2:
            builder.transversal("H", data)
        prev_prev = prev = pending = False
        for step in range(warmups + len(daggers)):
            round_ = shot.rounds[index]
            injection = step >= warmups
            if injection != (round_.phase in ("forward", "backward")):
                raise ValueError(f"shot {shot.shot_id}: round {index} is {round_.phase}")
            new = _DATA_SLOTS[(index + 1) % 2]
            if injection:
                builder.prepare_t_proxy(new, _ANCILLAS)
            else:
                builder.prepare_plus(new, _ANCILLAS[0])
            for pair in zip(new, data, strict=True):
                builder.gate("CZ", *pair)
            if injection and pending:
                builder.logical_s_dagger(data, index)
            builder.transversal("H", data)
            builder.read_block(builder.measure(data), index)

            outcome = bool(parity(round_.word & LOGICAL) ^ round_.flip) ^ prev_prev
            if injection:
                pending = outcome != daggers[step - warmups]
            prev_prev, prev = prev, outcome
            data = new
            index += 1
        if prev_prev:
            builder.logical_pauli("Z", data)
        if pending:
            builder.logical_s_dagger(data, index)
        if prev:
            builder.logical_pauli("X", data)
        builder.transversal("H", data)

    if shot.initial_basis_is_x:
        builder.transversal("H", data)
    if shot.rounds[index].phase != "final" or index != len(shot.rounds) - 1:
        raise ValueError(f"shot {shot.shot_id}: final read-out is not the last round")
    builder.read_block(builder.measure(data), index)
    return ShotCircuit(
        ops=tuple(builder.ops),
        num_measurements=builder.num_measurements,
        detectors=tuple(builder.detectors),
        detector_sources=tuple(builder.detector_sources),
        detector_blocks=tuple(builder.detector_blocks),
        observables=tuple(builder.observables),
        s_dagger_blocks=tuple(builder.s_dagger_blocks),
    )


def detection_events(shot: Shot, circuit: ShotCircuit) -> tuple[int, ...]:
    """Indices of the detectors that fired; accepted verification ancillas always read 0."""
    fired = []
    for detector, source in enumerate(circuit.detector_sources):
        if source is None:
            continue
        round_index, row = source
        if parity(shot.rounds[round_index].word & CHECKS[row]):
            fired.append(detector)
    return tuple(fired)


def recorded_flips(shot: Shot) -> tuple[int, ...]:
    """The real-time decoder's logical flip for every round, indexed like the observables."""
    return tuple(round_.flip for round_ in shot.rounds)


def to_stim_circuit(circuit: ShotCircuit, noise: dict[str, float] | None = None) -> Any:
    """Stim rendering, for determinism checks and cross-validating the PECOS DEM.

    With ``noise``, places the same Pauli channels assumed for PECOS: ``p_prep`` X flips after
    resets, ``p1`` depolarizing after non-virtual one-qubit gates, ``p2`` after two-qubit gates and
    ``p_meas`` X flips before measurements.
    """
    import stim

    out = stim.Circuit()
    for name, targets in circuit.ops:
        if noise and name == "M" and noise["p_meas"]:
            out.append("X_ERROR", targets, noise["p_meas"])
        out.append(name, targets)
        if not noise:
            continue
        if name == "R" and noise["p_prep"]:
            out.append("X_ERROR", targets, noise["p_prep"])
        elif name in TWO_QUBIT and noise["p2"]:
            out.append("DEPOLARIZE2", targets, noise["p2"])
        elif name in ONE_QUBIT - VIRTUAL - {"R", "M"} and noise["p1"]:
            out.append("DEPOLARIZE1", targets, noise["p1"])
    total = circuit.num_measurements
    for records in circuit.detectors:
        out.append("DETECTOR", [stim.target_rec(record - total) for record in records])
    for index, records in enumerate(circuit.observables):
        out.append(
            "OBSERVABLE_INCLUDE", [stim.target_rec(record - total) for record in records], index
        )
    return out


_PECOS_METHODS = {
    "R": "pz",
    "H": "h",
    "S": "sz",
    "S_DAG": "szdg",
    "X": "x",
    "Z": "z",
    "SQRT_Y": "sy",
    "SQRT_Y_DAG": "sydg",
    "CX": "cx",
    "CZ": "cz",
    "SQRT_ZZ": "szz",
    "M": "mz",
}
#: PECOS gate-type names of the virtual gates, for ``p1_gate_rates``.
PECOS_VIRTUAL_GATES = ("SZ", "SZdg", "Z")


def to_pecos_tick_circuit(circuit: ShotCircuit) -> Any:
    """PECOS ``TickCircuit`` with one tick per gate and the circuit's detectors and observables."""
    from pecos_rslib import quantum

    tick_circuit = quantum.TickCircuit()
    num_measured = 0
    for name, targets in circuit.ops:
        method = getattr(tick_circuit.tick(), _PECOS_METHODS[name])
        if name in TWO_QUBIT:
            method([(targets[0], targets[1])])
        elif name == "M":
            num_measured += len(method(list(targets)))
        else:
            method(list(targets))
    if num_measured != circuit.num_measurements:
        raise AssertionError("measurement count mismatch")
    # The DEM builder reads record-offset metadata, not handle annotations.
    total = circuit.num_measurements
    for index, records in enumerate(circuit.detectors):
        tick_circuit.add_detector([record - total for record in records], detector_id=index)
    for index, records in enumerate(circuit.observables):
        tick_circuit.add_observable([record - total for record in records], observable_id=index)
    return tick_circuit


def build_pecos_dem(circuit: ShotCircuit, noise: dict[str, float]) -> Any:
    """PECOS detector error model of ``circuit``; virtual (diagonal) gates are noiseless."""
    from pecos_rslib.qec import DetectorErrorModel

    return DetectorErrorModel.from_circuit(
        to_pecos_tick_circuit(circuit),
        p1=noise["p1"],
        p2=noise["p2"],
        p_meas=noise["p_meas"],
        p_prep=noise["p_prep"],
        p1_gate_rates=dict.fromkeys(PECOS_VIRTUAL_GATES, 0.0),
    )


def merged_mechanisms(dem: Any) -> dict[tuple[tuple[int, ...], tuple[int, ...]], float]:
    """XOR-merge PECOS's per-fault contributions by ``(detectors, observables)`` effect.

    This is how PECOS's own ``to_string`` merges them, but at full precision: ``to_string`` prints
    six decimals, which keeps only one or two significant digits of the smallest mechanisms.
    """
    merged: dict[tuple[tuple[int, ...], tuple[int, ...]], float] = {}
    for record in dem.contribution_render_records():
        if record["tracked_paulis"]:
            raise ValueError("unexpected tracked-Pauli contribution")
        key = (tuple(sorted(record["detectors"])), tuple(sorted(record["observables"])))
        if not key[0] and not key[1]:
            continue
        p = float(record["probability"])
        q = merged.get(key, 0.0)
        merged[key] = q * (1 - p) + p * (1 - q)
    return merged


def dem_text(
    mechanisms: dict[tuple[tuple[int, ...], tuple[int, ...]], float],
    num_detectors: int,
    num_observables: int,
) -> str:
    """Stim-format DEM text with every detector and observable declared, in a stable order."""
    lines = [f"detector D{index}" for index in range(num_detectors)]
    lines += [f"logical_observable L{index}" for index in range(num_observables)]
    for (detectors, observables), probability in sorted(mechanisms.items()):
        targets = [f"D{index}" for index in detectors] + [f"L{index}" for index in observables]
        lines.append(f"error({probability!r}) {' '.join(targets)}")
    return "\n".join(lines) + "\n"


def check_against_pecos_text(
    mechanisms: dict[tuple[tuple[int, ...], tuple[int, ...]], float], pecos_text: str
) -> float:
    """Largest absolute gap to PECOS's rounded ``to_string``; mechanism sets must match exactly."""
    rounded: dict[tuple[tuple[int, ...], tuple[int, ...]], float] = {}
    for line in pecos_text.splitlines():
        if not line.startswith("error("):
            continue
        head, _, rest = line.partition(")")
        targets = rest.split()
        key = (
            tuple(sorted(int(t[1:]) for t in targets if t.startswith("D"))),
            tuple(sorted(int(t[1:]) for t in targets if t.startswith("L"))),
        )
        rounded[key] = float(head[len("error(") :])
    if set(rounded) != set(mechanisms):
        raise AssertionError("merged mechanisms differ from PECOS's DEM text")
    return max((abs(rounded[key] - mechanisms[key]) for key in mechanisms), default=0.0)
