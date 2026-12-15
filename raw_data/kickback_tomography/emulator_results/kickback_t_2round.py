"""Kickback tomography: Steane [[7,1,3]] T-state 2-round CH cultivation.

New Circuit Prep (π/2, all ancilla bits) → [CH-cult → QEC] × 2 → measure Z.
All measurement outcomes reported as raw bit strings for classical postprocessing.
This is the program behind the Bitstrings/ files here and in ../hardware_results/;
compiling it needs guppylang and the guppy_qec package, neither of which is shipped
or listed in requirements.txt.
"""

from guppylang import guppy
from guppylang.std import angles, quantum
from guppylang.std.builtins import array, result

from guppy_qec import custom
from guppy_qec.steane import CodeBlock, get_uninitialized_qubit, measure_stabilizers_interleaved


@guppy
def _ch_cult_full(qubit: CodeBlock) -> array[bool, 4]:
    """Double CH measurement via Bell pair. Returns all 4 measurement bits."""
    # Round 1
    b0 = quantum.qubit()
    b1 = quantum.qubit()
    quantum.h(b0)
    quantum.cx(b0, b1)
    quantum.ch(b0, qubit.data[3])
    quantum.ch(b1, qubit.data[5])
    quantum.ch(b0, qubit.data[0])
    quantum.ch(b1, qubit.data[2])
    quantum.ch(b0, qubit.data[1])
    quantum.ch(b1, qubit.data[6])
    quantum.ch(b0, qubit.data[4])
    quantum.cx(b0, b1)
    quantum.h(b0)
    m0 = quantum.measure(b0)
    m1 = quantum.measure(b1)

    # Round 2
    b0 = quantum.qubit()
    b1 = quantum.qubit()
    quantum.h(b0)
    quantum.cx(b0, b1)
    quantum.ch(b0, qubit.data[3])
    quantum.ch(b1, qubit.data[5])
    quantum.ch(b0, qubit.data[0])
    quantum.ch(b1, qubit.data[2])
    quantum.ch(b0, qubit.data[1])
    quantum.ch(b1, qubit.data[6])
    quantum.ch(b0, qubit.data[4])
    quantum.cx(b0, b1)
    quantum.h(b0)
    m2 = quantum.measure(b0)
    m3 = quantum.measure(b1)

    return array(m0, m1, m2, m3)


@guppy
def _new_circuit_prep_t(qubit: CodeBlock) -> array[bool, 5]:
    """Quantinuum new circuit prep (π/4). Returns all 5 ancilla bits.

    Ancilla roles:
      [0]: CX flag on data[6]
      [1],[2]: CH Bell pair (measures H eigenvalue)
      [3]: Z₁Z₂Z₃Z₄ stabilizer
      [4]: X₁X₂X₃X₄ stabilizer
    """
    ancilla = array(
        quantum.qubit(),
        quantum.qubit(),
        quantum.qubit(),
        quantum.qubit(),
        quantum.qubit(),
    )
    quantum.h(qubit.data[3])
    quantum.h(qubit.data[1])
    quantum.h(qubit.data[2])
    quantum.h(ancilla[0])

    # Time 1
    quantum.cx(qubit.data[3], qubit.data[5])
    quantum.cx(qubit.data[1], qubit.data[0])
    quantum.cx(ancilla[0], qubit.data[6])

    # Time 2
    quantum.cx(qubit.data[2], qubit.data[6])
    quantum.cx(qubit.data[1], qubit.data[4])

    # Time 3
    quantum.cx(qubit.data[2], qubit.data[0])
    quantum.cx(qubit.data[3], qubit.data[6])
    quantum.cx(qubit.data[1], qubit.data[5])
    quantum.h(ancilla[1])
    quantum.cx(ancilla[1], ancilla[2])

    # Time 4
    quantum.sdg(qubit.data[3])
    quantum.sdg(qubit.data[5])
    custom.rxx(qubit.data[6], qubit.data[1], angles.pi / 4)
    quantum.ch(ancilla[1], qubit.data[3])
    quantum.ch(ancilla[2], qubit.data[5])

    # Time 5
    quantum.sdg(qubit.data[0])
    quantum.sdg(qubit.data[2])
    quantum.cx(ancilla[0], qubit.data[6])
    quantum.cx(qubit.data[3], ancilla[3])
    quantum.ch(ancilla[1], qubit.data[0])
    quantum.ch(ancilla[2], qubit.data[2])
    quantum.h(ancilla[0])

    # Time 6
    quantum.sdg(qubit.data[1])
    quantum.cx(qubit.data[6], qubit.data[4])
    quantum.ch(ancilla[1], qubit.data[1])
    quantum.h(ancilla[4])
    quantum.cx(ancilla[4], qubit.data[2])

    # Time 7
    quantum.sdg(qubit.data[4])
    quantum.sdg(qubit.data[6])
    quantum.cx(qubit.data[2], ancilla[3])
    quantum.cx(ancilla[4], qubit.data[3])
    quantum.ch(ancilla[1], qubit.data[4])
    quantum.ch(ancilla[2], qubit.data[6])

    # Time 8
    quantum.cx(ancilla[1], ancilla[2])
    quantum.cx(qubit.data[1], ancilla[3])
    quantum.cx(ancilla[4], qubit.data[4])
    quantum.h(ancilla[1])

    # Time 9
    quantum.cx(qubit.data[4], ancilla[3])
    quantum.cx(ancilla[4], qubit.data[1])
    quantum.h(ancilla[4])

    outcomes = quantum.measure_array(ancilla)
    return outcomes


@guppy
def kickback_t_2round() -> None:
    """New Circuit Prep → [CH-cult → QEC] × 2 → measure Z. All raw bits."""
    qubit = get_uninitialized_qubit()
    prep = _new_circuit_prep_t(qubit)

    cult1 = _ch_cult_full(qubit)
    syn1 = measure_stabilizers_interleaved(qubit)
    cult2 = _ch_cult_full(qubit)
    syn2 = measure_stabilizers_interleaved(qubit)

    data_meas = quantum.measure_array(qubit.data)

    result("prep", prep)
    result("cult1", cult1)
    result("syn1", syn1)
    result("cult2", cult2)
    result("syn2", syn2)
    result("data", data_meas)


def get_program():
    """Compile and return the HUGR program."""
    return kickback_t_2round.compile()
