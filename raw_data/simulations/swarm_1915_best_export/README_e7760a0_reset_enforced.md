# [[19,1,5]] logical T-state preparation: `circuit_e7760a0_reset_enforced.tsim`

A postselected Clifford+T circuit that prepares $|T_L\rangle = T_L|{+_L}\rangle$ on the [[19,1,5]] 6.6.6 color
code (data qubits 0–18). It is the best circuit from a 200-agent search whose evaluator enforces noisy resets
and honest idle accounting (search agent `researcher-199`, circuit identifier `e7760a0`). This is the 6.6.6
circuit run on hardware; `ZLD_benchmark/circuits/state/researcher199_1915_reset.tsim` has the same gates.

SHA-256: `aab723d7a78f0e5eb155d874ed23fa0f6a65ccaee9c913b42defd6961f8e47d9`

## Results

| Quantity | Value |
|---|---|
| Acceptance $p_{acc}$ | 0.85857 |
| LER, seed 0, 500M shots per readout variant | 2.725e-7 |
| LER, seed 1, 1B shots per readout variant | 2.562e-7 |

The target was $p_{acc} > 0.85$ and LER < 1e-7. The circuit meets the acceptance target but not the LER
target (about 2.6× too high). These numbers come from the search agent's runs; they have not been
reproduced independently. Because the search kept the best of many noisy LER estimates, an independent
estimate is more likely to come out higher than lower.

## Resources

| | |
|---|---|
| Qubits | 37 (data 0–18, ancillas/registers 19–36) |
| Two-qubit gates | 143 CX, 0 CZ |
| T / T_DAG | 8 / 7 |
| Other one-qubit gates | 30 H |
| Resets | 38 (every qubit at first use, plus qubit 4 reused after its measurement) |
| Measurements | 19 (Z basis; an `H` before `M` gives an X-basis measurement) |
| Depth | 17 two-qubit layers; 24 layers in the evaluator's schedule |

All resets are written out explicitly. There is no classical feedback and no one-qubit gate after the last
two-qubit gate on any qubit: data qubits end on a CX, registers end on a measurement.

## Structure

**Stage 1a: T injection and Steane encoding (13 CX, 1 measurement).**
Qubit 30 is prepared as a physical $|T\rangle = TH|0\rangle$. A 9-CX encoder spreads it into a Steane [[7,1,3]]
block on qubits {9, 22, 24, 25, 26, 30, 32}; this encoder alone is not fault-tolerant. Ancilla 4 measures the
X stabilizer on {9, 22, 24, 32} (H, 4 CX, H, M) to catch encoder faults.

**Stage 1b: double logical-W check, split across Bell pairs (16 CX, 14 T/T_DAG).**
Transversal T, then two Bell pairs (34, 21) and (36, 23) each acting as a two-qubit cat that applies a
controlled X to all 7 block qubits, then transversal T_DAG:

| Bell pair | First half controls | Second half controls |
|---|---|---|
| (34, 21) | 34 → {22, 24, 25, 32} | 21 → {9, 26, 30} |
| (36, 23) | 36 → {25, 26, 30, 32} | 23 → {9, 22, 24} |

The net effect is two checks of the logical Clifford $W = TXT^\dagger$, whose +1 eigenstate is $|T_L\rangle$.
It is a controlled-W check, not a transversal logical T. Splitting each check across a Bell pair makes the
check block 4 layers deep instead of 7.

**Deferred W readout.** The four Bell-pair qubits are never measured on their own. They become qubits of the
[[19,1,5]] block in stage 2, and their W-check results appear in parities of the final register measurements.
This saves resets and measurements.

**Stage 2: growth and transfer round (114 CX, 18 measurements).**
The Steane block plus 12 more qubits (the 4 Bell-pair qubits, |+⟩ qubits 20, 28, 29, 31 and fresh |0⟩
qubits) form the [[19,1,5]] block on {9, 19–36}. The output qubits 0–18 except 9 are reset, nine in |+⟩
(0, 1, 5, 8, 11, 12, 13, 16, 18) and nine in |0⟩. CXs between registers and output qubits move the block onto
0–18 while measuring every stabilizer once; qubit 9 stays in place. The 18 registers are then measured, 9 in
the X basis (19, 21, …, 35) and 9 in the Z basis.

**Postselection and decoding.** A shot is accepted only if all 19 outcomes satisfy every parity that is fixed
without noise. The remaining Pauli frame is corrected offline by the [[19,1,5]] lookup-table decoder.

## Noise model used for the numbers

SymFT sampling of the real Clifford+T circuit (T gates are simulated exactly, not replaced by Cliffords).
This is a custom circuit-level model, not uniform depolarizing or SI1000, and it has no single parameter p.

| Location | Channel | Rate |
|---|---|---|
| Two-qubit gate | `DEPOLARIZE2` after the gate | 8e-4 |
| One-qubit gate (including T, T_DAG) | `DEPOLARIZE1` after the gate, plus `Z_ERROR` | 2.5e-5 and 1.89e-4 |
| Reset | `X_ERROR` after `R` | 8e-4 |
| Measurement | outcome flip | 1e-6 |
| Idle | `Z_ERROR(d · 1.89e-4)` over d idle layers, capped at 0.5 | 1.89e-4 per layer |

Layers come from an as-soon-as-possible schedule in which every operation except measurements is then pushed
as late as possible. A qubit idles over the empty layers between its operations and after its last operation
until the end of the circuit.

The evaluator also enforces these rules, which close loopholes found in an earlier search:

- a noisy reset before every qubit's first use, data included, and before any reuse after a measurement;
- a measurement of a qubit with no two-qubit gate since its reset is rejected (no `R q; M q` heralds);
- one-qubit gates carry idle dephasing, so they cannot replace idle noise;
- the circuit must end on measurements, with no trailing one-qubit frame layers.

## Scoring

The evaluator appends, without noise, the inverse [[19,1,5]] encoder, a T-basis logical readout and the
lookup-table decoder. Two circuits are sampled, differing only in whether the readout uses T or T_DAG. With N
shots per variant, A accepted shots and F logical failures:

$$p_{acc} = \frac{A}{2N}, \qquad \mathrm{LER} = \frac{2F}{A}.$$

The inverse encoder, readout and decoder are not part of the circuit file.

## Caveats

- **LER target not met.** Both seeds give about 2.6e-7 against the 1e-7 target.
- **Idealized schedule.** The evaluator assumes all-to-all connectivity, no qubit transport, equal gate
  durations and unlimited parallel gates (up to 16 CX in one layer). On hardware with few gate zones the real
  schedule is longer, so idle dephasing and LER would be higher.
- **Optimistic noise.** Idle noise is Z-only; measurement error is 1e-6; there is no leakage, crosstalk or
  correlated noise.
- **Ideal decoding.** LER is measured after a noiseless inverse encoder and decoder. The prepared state still
  carries correctable errors that the next error-correction round must handle.
- **Not fault-distance 3.** Exhaustive enumeration (below) finds no bad single faults but 64 bad fault pairs, all
  starting with an X-type fault in the stage-1 encoder. They add a small $p^2$ term to the LER.
- **W-check result known only at the end.** With deferred readout, a failed W check cannot stop a shot early.

## Scaling with the physical error rate

All rates of the noise model above are multiplied by a common factor, with $p$ the two-qubit depolarizing rate
($p = 8\times10^{-4}$ is the model above). Same evaluator, postselection and decoder; seed 0.

| $p$ | $p_{acc}$ | LER | Failures | Shots per readout variant |
|---:|---:|---:|---:|---:|
| 1e-4 | 0.98112 | 5.91e-10 ± 1.1e-10 | 29 | 50B |
| 5e-4 | 0.90909 | 6.19e-8 ± 4.1e-9 | 225 | 4B |
| 8e-4 | 0.85857 | 2.62e-7 ± 1.4e-8 | 337 | 1.5B (swarm runs: 500M seed 0 + 1B seed 1) |
| 1e-3 | 0.82646 | 5.09e-7 ± 2.5e-8 | 421 | 1B |

Fits to the failure counts with Poisson errors (plot: `pscan_researcher199_1915_e7760a0_reset_scaled.png`):

| Model | Parameters | Deviance / dof |
|---|---|---:|
| $A\,p^{s}$ | $A = 420 \pm 230$, $s = 2.97 \pm 0.08$ | 0.64 / 2 |
| $c_2\,p^2$ | $c_2 = 0.195 \pm 0.008$ | 509 / 3 |
| $c_3\,p^3$ | $c_3 = 508 \pm 16$ | 0.80 / 3 |
| $c_2\,p^2 + c_3\,p^3$ | $c_2 = 0.008 \pm 0.012$, $c_3 = 497 \pm 24$ | 0.36 / 2 |

A pure $p^3$ law fits all four points; a pure $p^2$ law is ruled out, and the fitted $p^2$ term is consistent
with zero. The fault enumeration below shows the $p^2$ term is small but not zero.

## Fault enumeration

Every single fault and every pair of faults of the noise model (2412 locations, about 2.9M pairs) was injected as
explicit Paulis into the real Clifford+T circuit and sampled noiselessly with the evaluator's acceptance rule,
decoder and both readout variants (512 shots each). The enumeration script and its full output are not included;
see `FINDINGS_e7760a0_fault_tolerance.md` for the method and results.

- **Single faults:** none of 2412 is accepted with a logical failure.
- **Fault pairs:** 64 are bad. Each pair is accepted in about 25% of shots and then fails in 20–57%, so it causes
  a failure in roughly 5–15% of the times it occurs (the T gates make the outcome probabilistic).
- **Mechanism:** the first fault is always an X-type error on the Steane block from the stage-1 encoder or the
  ancilla-4 check (CX #13–#25) or an early W-check CX. The second is a further X-type error on the block from a
  W-check CX, the transversal T_DAG layer, or an early growth CX (#79–#116). The single X-stabilizer check in
  stage 1 detects Z errors, not these X-type errors.
- **Size:** together the pairs add $c_2 \approx 0.020$, i.e. 1.25e-8 at $p = 8\times10^{-4}$ (about 5% of the
  LER) and 2.0e-10 at $p = 10^{-4}$ (about a third). This agrees with the fitted $c_2 = 0.008 \pm 0.012$. The
  $p^2$ term overtakes the $p^3$ term only below $p \approx c_2/c_3 \approx 4\times10^{-5}$.
- **Limits:** pairs that fail in under about 1% of their occurrences could be missed with 512 shots; triples
  were not enumerated.

## What limits the LER

Exact simulations by the search agents attribute the LER to two parts:

- **Transfer round, about 1.1e-7 at minimum** even with a noiseless stage 1. The main term is three Z errors
  landing on data qubits after their last check. Only 9 registers are measured in the X basis, so only 9 data
  qubits can have the shortest unchecked tail.
- **Stage 1, about 7e-8**, mostly from faults on the W-check CXs.

## Files

| File | Content |
|---|---|
| `circuit_e7760a0_reset_enforced.tsim` | The circuit described above, the one run on hardware |
| `FINDINGS_e7760a0_fault_tolerance.md` | Error-rate scaling and one- and two-fault enumeration of this circuit |
| `pscan_researcher199_1915_e7760a0_reset_scaled.png` / `.pdf` | Scaling plot with fits |
| `circuit.tsim` | Earlier search circuit `86df62c` (header: p_acc 0.85289, LER 7.269e-8, 500M shots per readout variant). It was scored by an evaluator without the reset rules above and uses 39 `R q; M q` heralds. It is the source of `ZLD_benchmark/circuits/state/optimal_1915_*.tsim`; see `ZLD_benchmark/SWARM_RESET_ISSUE.md` |
| `circuit_7fbf10b.tsim` | Herald-free search circuit `7fbf10b` (header: p_acc 0.85552, LER 3.156e-7, 200M shots per readout variant). Same gates as `ZLD_benchmark/circuits/state/new_one_1915.tsim` |

The `.tsim` headers quote the search's own SymFT results. Each file contains only the preparation; the ideal
inverse encoder and the scoring measurements are added by the evaluator.
