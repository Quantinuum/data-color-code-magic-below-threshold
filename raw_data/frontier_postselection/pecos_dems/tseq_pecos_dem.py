"""Per-shot PECOS detector error models for the SU(2) mirror T-sequence hardware shots of any code.

This generalizes the Steane kit (``qec_decoders.steane.t_sequence_dem``) to every self-dual CSS
code. The T-sequence control flow, the PECOS ``TickCircuit``, the merging of PECOS contributions and
all checks are the kit's. The code constants and the accepted ``|0>`` and ``|T>``-proxy preparations
are recorded from the code's guppy source at the revision a job ran (``program_circuits``), instead
of the kit's hand-written Steane circuits; for Steane the two agree gate for gate.

Model:

- each repeat-until-success preparation is its first, accepted attempt, whose verification
  measurements are detectors that read 0;
- each ``|T>`` preparation is its Clifford proxy (same gates, non-Clifford angles doubled, T -> S);
- the S-dagger and Pauli corrections are placed where the shot's recorded decisions put them.

Noise is the memory ``verified_once`` PECOS model: ``p1``, ``p2``, ``p_meas`` and ``p_prep``, plus
``p_idle_z_linear_rate`` on duration-1 idles inserted after every two-qubit gate once traced idles
are stripped. As in the kit, S, S-dagger and Z are noiseless (Helios applies them as frame changes).
"""

from __future__ import annotations

import collections
import heapq
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from program_circuits import Program
from qec_decoders.steane import t_sequence_dem as kit

MEMORY_NOISE = {
    "p1": 2.5e-5,
    "p2": 8e-4,
    "p_meas": 8e-4,
    "p_prep": 8e-4,
    "p_idle_z_linear_rate": 1.89e-4,
    "idle_after_2q_duration": 1.0,
}
DATASET_NAME = re.compile(r"(steane|488|666)_t_n_(\d+)_escalation_cap_(\d+)")
CODE_PACKAGES = {"steane": "steane", "488": "color_488_d5", "666": "color_666_d5"}


@dataclass(frozen=True)
class ShotCircuit(kit.ShotCircuit):
    #: Logical stabilizers of the fresh ``|0>`` and ``|+>`` blocks: (after op index, Pauli, qubits).
    gauges: tuple[tuple[int, str, tuple[int, ...]], ...]


def dataset_parameters(path: Path) -> tuple[str, int, int]:
    """Return ``(code package, num_t, escalation_cap)`` from a hardware file name."""
    match = DATASET_NAME.search(path.stem)
    if match is None:
        raise ValueError(f"cannot read code, num_t and escalation cap from {path.name}")
    return CODE_PACKAGES[match[1]], int(match[2]), int(match[3])


def load_shots(path: Path) -> tuple[list[tuple[int, kit.Shot]], list[tuple[int, int]]]:
    """Completed ``(job item, shot)`` pairs of a Nexus export, and the aborted ``(job item, shot id)``."""
    shots, aborted = [], []
    for item in json.loads(path.read_text())["items"]:
        job_item = int(item["job_item_integer_id"])
        for record in item["response"]["data"]["attributes"]["results"]:
            tags: dict[str, list[Any]] = collections.defaultdict(list)
            for tag, value in record:
                tags[tag].append(value)
            if "outcome" not in tags:
                aborted.append((job_item, int(tags["shot_id"][0])))
            else:
                shots.append((job_item, kit.parse_shot(tags)))
    if len({(item, shot.shot_id) for item, shot in shots}) != len(shots):
        raise ValueError(f"{path.name}: repeated (job item, shot id)")
    return shots, aborted


def build_shot_circuit(shot: kit.Shot, program: Program) -> ShotCircuit:
    """The shot's physical circuit, following the kit's ``build_shot_circuit`` step for step."""
    b = _Builder(program)
    data = b.prepare_zero()
    if shot.initial_state_is_1:
        b.logical_pauli("X", data)
    if shot.initial_basis_is_x:
        b.transversal("H", data)

    index = 0
    for warmup_phase, daggers in (
        ("forward_warmup", shot.dagger_forward),
        ("backward_warmup", shot.dagger_backward),
    ):
        warmups = sum(round_.phase == warmup_phase for round_ in shot.rounds)
        if warmups % 2:
            b.transversal("H", data)
        prev_prev = prev = pending = False
        for step in range(warmups + len(daggers)):
            round_ = shot.rounds[index]
            injection = step >= warmups
            if injection != (round_.phase in ("forward", "backward")):
                raise ValueError(f"shot {shot.shot_id}: round {index} is {round_.phase}")
            new = b.prepare_t_proxy() if injection else b.prepare_plus()
            for pair in zip(new, data, strict=True):
                b.gate("CZ", *pair)
            if injection and pending:
                b.logical_s_dagger(data, index)
            b.transversal("H", data)
            b.read_block(b.measure(data), index)

            outcome = bool(kit.parity(round_.word & program.logical) ^ round_.flip) ^ prev_prev
            if injection:
                pending = outcome != daggers[step - warmups]
            prev_prev, prev = prev, outcome
            data = new
            index += 1
        if prev_prev:
            b.logical_pauli("Z", data)
        if pending:
            b.logical_s_dagger(data, index)
        if prev:
            b.logical_pauli("X", data)
        b.transversal("H", data)

    if shot.initial_basis_is_x:
        b.transversal("H", data)
    if shot.rounds[index].phase != "final" or index != len(shot.rounds) - 1:
        raise ValueError(f"shot {shot.shot_id}: final read-out is not the last round")
    b.read_block(b.measure(data), index)
    return ShotCircuit(
        ops=tuple(b.ops),
        num_measurements=b.num_measurements,
        detectors=tuple(b.detectors),
        detector_sources=tuple(b.detector_sources),
        detector_blocks=tuple(b.detector_blocks),
        observables=tuple(b.observables),
        s_dagger_blocks=tuple(b.s_dagger_blocks),
        gauges=tuple(b.gauges),
    )


def replayed_outcome(shot: kit.Shot, program: Program) -> int:
    """The shot's mirror outcome recomputed from its final read-out and live flip."""
    final = shot.rounds[-1]
    decoded = kit.parity(final.word & program.logical) ^ final.flip
    return int(bool(decoded) != shot.initial_state_is_1)


def detection_events(shot: kit.Shot, circuit: ShotCircuit, program: Program) -> tuple[int, ...]:
    """Indices of the fired detectors; accepted verification measurements always read 0."""
    fired = []
    for detector, source in enumerate(circuit.detector_sources):
        if source is not None:
            round_index, row = source
            if kit.parity(shot.rounds[round_index].word & program.checks[row]):
                fired.append(detector)
    return tuple(fired)


def build_pecos_dem(circuit: ShotCircuit, noise: dict[str, float]) -> Any:
    """PECOS DEM of ``circuit`` with the memory idle convention; S, S-dagger and Z are noiseless."""
    from pecos_rslib.qec import DetectorErrorModel

    tick_circuit = kit.to_pecos_tick_circuit(circuit)
    idle = {}
    if noise["p_idle_z_linear_rate"] > 0:
        tick_circuit.strip_idles()
        tick_circuit.insert_idle_after_two_qubit_gates(noise["idle_after_2q_duration"])
        idle["p_idle_z_linear_rate"] = noise["p_idle_z_linear_rate"]
    return DetectorErrorModel.from_circuit(
        tick_circuit,
        p1=noise["p1"],
        p2=noise["p2"],
        p_meas=noise["p_meas"],
        p_prep=noise["p_prep"],
        p1_gate_rates=dict.fromkeys(kit.PECOS_VIRTUAL_GATES, 0.0),
        **idle,
    )


def gauge_masks(circuit: ShotCircuit) -> list[int]:
    """Observable flips caused by each fresh-block logical stabilizer (a physically trivial fault)."""
    import numpy as np
    import stim

    by_op = collections.defaultdict(list)
    for lane, (op_index, pauli, qubits) in enumerate(circuit.gauges):
        by_op[op_index].append((lane, pauli, qubits))
    num_qubits = 1 + max(q for _, targets in circuit.ops for q in targets)
    sim = stim.FlipSimulator(
        batch_size=max(1, len(circuit.gauges)),
        num_qubits=num_qubits,
        disable_stabilizer_randomization=True,
    )
    for op_index, (name, targets) in enumerate(circuit.ops):
        sim.do(stim.CircuitInstruction(name, list(targets)))
        for lane, pauli, qubits in by_op.get(op_index, ()):
            for qubit in qubits:
                sim.set_pauli_flip(pauli, qubit_index=qubit, instance_index=lane)
    flips = sim.get_measurement_flips(bit_packed=False)
    masks = []
    for lane in range(len(circuit.gauges)):
        if any(np.logical_xor.reduce(flips[list(r), lane]) for r in circuit.detectors):
            raise AssertionError("a fresh-block logical stabilizer fired a detector")
        masks.append(
            sum(
                1 << index
                for index, records in enumerate(circuit.observables)
                if np.logical_xor.reduce(flips[list(records), lane])
            )
        )
    return masks


class _Builder:
    """The kit's circuit builder, with qubit allocation and preparations from ``Program``."""

    def __init__(self, program: Program) -> None:
        self.program = program
        self.ops: list[kit.Op] = []
        self.num_measurements = 0
        self.detectors: list[tuple[int, ...]] = []
        self.detector_sources: list[tuple[int, int] | None] = []
        self.detector_blocks: list[int] = []
        self.observables: list[tuple[int, ...]] = []
        self.s_dagger_blocks: list[bool] = []
        self.gauges: list[tuple[int, str, tuple[int, ...]]] = []
        self.recorded_measurements: list[int] = []
        self._free: list[int] = []
        self._next_qubit = 0
        self.live = _LiveQubits(self._free)

    # Interface used by program_circuits while it records a preparation.

    def alloc(self, n: int) -> list[int]:
        qubits = []
        for _ in range(n):
            if self._free:
                qubits.append(heapq.heappop(self._free))
            else:
                qubits.append(self._next_qubit)
                self._next_qubit += 1
        self.gate("R", *qubits)
        self.live.update(qubits)
        return qubits

    def g1(self, name: str, qubit: int) -> None:
        self.gate(name, qubit)

    def g2(self, name: str, a: int, b: int) -> None:
        self.gate(name, a, b)

    def measure(self, qubits: list[int] | tuple[int, ...]) -> tuple[int, ...]:
        self.gate("M", *qubits)
        start = self.num_measurements
        self.num_measurements += len(qubits)
        for qubit in qubits:
            self.live.discard(qubit)
        return tuple(range(start, self.num_measurements))

    # The kit's logical operations.

    def gate(self, name: str, *targets: int) -> None:
        self.ops.append((name, tuple(targets)))

    def transversal(self, name: str, block: list[int]) -> None:
        self.gate(name, *block)

    def verification_detectors(self, records: list[int]) -> None:
        for record in records:
            self.detectors.append((record,))
            self.detector_sources.append(None)
            self.detector_blocks.append(len(self.s_dagger_blocks))

    def read_block(self, records: tuple[int, ...], round_index: int) -> None:
        length = self.program.block_length
        for row, check in enumerate(self.program.checks):
            self.detectors.append(tuple(records[q] for q in range(length) if check >> q & 1))
            self.detector_sources.append((round_index, row))
            self.detector_blocks.append(round_index)
        logical = self.program.logical
        self.observables.append(tuple(records[q] for q in range(length) if logical >> q & 1))

    def _logical_qubits(self, block: list[int], mask: int) -> tuple[int, ...]:
        return tuple(block[q] for q in range(self.program.block_length) if mask >> q & 1)

    def _prepare(self, record) -> list[int]:
        data = self.alloc(self.program.block_length)
        self.verification_detectors(record(self, data))
        self.s_dagger_blocks.append(False)
        return data

    def prepare_zero(self) -> list[int]:
        data = self._prepare(self.program.prepare_z)
        self.gauges.append((len(self.ops) - 1, "Z", self._logical_qubits(data, self.program.logical)))
        return data

    def prepare_plus(self) -> list[int]:
        data = self._prepare(self.program.prepare_z)
        self.transversal("H", data)
        self.gauges.append((len(self.ops) - 1, "X", self._logical_qubits(data, self.program.logical)))
        return data

    def prepare_t_proxy(self) -> list[int]:
        return self._prepare(self.program.prepare_t_proxy)

    def logical_pauli(self, name: str, block: list[int]) -> None:
        self.gate(name, *self._logical_qubits(block, self.program.logical))

    def logical_s_dagger(self, block: list[int], block_index: int) -> None:
        self.transversal("S_DAG", block)
        self.gate("Z", *self._logical_qubits(block, self.program.s_signature))
        self.s_dagger_blocks[block_index] = True


class _LiveQubits(set):
    """Live qubits; a measured or discarded qubit is returned to the free pool for reuse."""

    def __init__(self, free: list[int]) -> None:
        super().__init__()
        self._free = free

    def discard(self, qubit: int) -> None:
        if qubit in self:
            super().discard(qubit)
            heapq.heappush(self._free, qubit)
