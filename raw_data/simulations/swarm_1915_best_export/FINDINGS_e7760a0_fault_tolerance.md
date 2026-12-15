# Fault-tolerance findings for `circuit_e7760a0_reset_enforced.tsim`

The [[19,1,5]] $|T_L\rangle$ preparation circuit from search agent `researcher-199` (circuit identifier `e7760a0`)
was tested in two ways: how its logical error rate (LER) scales with the physical error rate, and which one- and two-fault
combinations defeat it. Circuit, noise model and scoring are described in `README_e7760a0_reset_enforced.md`.

## Summary

- LER scales as $p^{2.97 \pm 0.08}$ between $p = 10^{-4}$ and $10^{-3}$, consistent with a dominant three-fault
  failure mechanism.
- No single fault causes an accepted logical failure.
- 64 of about 2.9 million fault pairs do. They add a small $p^2$ term, $c_2 \approx 0.020$: about 5% of the LER
  at $p = 8\times10^{-4}$ and about a third at $p = 10^{-4}$. The circuit is therefore not strictly
  fault-distance 3.
- All bad pairs start with an X-type error on the stage-1 Steane block. The single stage-1 stabilizer check
  measures an X stabilizer, which detects Z errors, not X errors.

## 1. Scaling with the physical error rate

**Method.** Every rate of the noise model (two-qubit, one-qubit, reset, measurement, idle) is multiplied by a common
factor; $p$ denotes the resulting two-qubit depolarizing rate, so $p = 8\times10^{-4}$ is the reference model.
The evaluator, acceptance rule and decoder are unchanged. The scaling script and its raw output are not included.

| $p$ | $p_{acc}$ | LER | Failures | Shots per readout variant |
|---:|---:|---:|---:|---:|
| 1e-4 | 0.98112 | 5.91e-10 ± 1.1e-10 | 29 | 50B |
| 5e-4 | 0.90909 | 6.19e-8 ± 4.1e-9 | 225 | 4B |
| 8e-4 | 0.85857 | 2.62e-7 ± 1.4e-8 | 337 | 1.5B (500M seed 0 + 1B seed 1) |
| 1e-3 | 0.82646 | 5.09e-7 ± 2.5e-8 | 421 | 1B |

**Fits** to the failure counts with Poisson errors (plot: `pscan_researcher199_1915_e7760a0_reset_scaled.png`):

| Model | Parameters | Deviance / dof |
|---|---|---:|
| $A\,p^{s}$ | $A = 420 \pm 230$, $s = 2.97 \pm 0.08$ | 0.64 / 2 |
| $c_2\,p^2$ | $c_2 = 0.195 \pm 0.008$ | 509 / 3 |
| $c_3\,p^3$ | $c_3 = 508 \pm 16$ | 0.80 / 3 |
| $c_2\,p^2 + c_3\,p^3$ | $c_2 = 0.008 \pm 0.012$, $c_3 = 497 \pm 24$ | 0.36 / 2 |

A pure $p^3$ law fits all four points and a pure $p^2$ law is ruled out. Sampling alone cannot exclude a small
$p^2$ term: the combined fit bounds it at roughly $c_2 \lesssim 0.03$.

## 2. Exhaustive one- and two-fault enumeration

**Method.** The fault locations are those of the noise model: any non-identity Pauli after a two-qubit gate (15),
X, Y or Z after a one-qubit gate (3), X after a reset, a flipped measurement, and Z in each idle window. That
gives 2412 single faults and about 2.9 million pairs. Each fault set is inserted as explicit Pauli gates into the
real Clifford+T circuit, which is then sampled noiselessly by SymFT (512 shots per readout variant) with the
evaluator's acceptance rule, inverse encoder, readout and lookup-table decoder. A fault set is bad if any
accepted shot is a logical failure. The run takes about 4 minutes on 90 cores. The enumeration script and its
full list of bad pairs are not included.

**Validation.** A logical Z or X injected on the output is accepted and fails; a weight-2 error on the output is
corrected; a weight-3 error fails; 89% of single faults are rejected outright.

**Results.**

- **Single faults:** 0 of 2412 bad.
- **Fault pairs:** 64 bad. Each bad pair is accepted in about 25% of shots, and its contribution to the LER
  corresponds to a failure in roughly 5–15% of the times it occurs. The outcome is probabilistic because the
  errors pass through T gates.

## 3. The two-fault mechanism

| | Locations involved |
|---|---|
| First fault | X-type error on the Steane block from the stage-1 encoder or ancilla-4 check (CX #13, #16, #17, #20, #21, #23, #24, #25), or an early W-check CX (#46, #51); 60 of 64 pairs start in the encoder |
| Second fault | Another X-type error on the block from a W-check CX (#49, #53, #55, #56), the transversal T_DAG layer (T_DAG on qubits 9, 25, 32), or an early growth CX (#79, #85, #97, #112, #116) |

Gate numbers refer to positions in the evaluator's gate list (with first-use resets inserted).

Interpretation: the Steane block is distance 3, so two X errors on it can combine into an error that the later
checks either miss or decode to the wrong logical class. Stage 1 has one stabilizer check, on ancilla 4, and it
measures the X stabilizer on {9, 22, 24, 32}, which detects Z errors only. The W checks are sensitive to the
logical state, not to every X error on the block. X errors from the encoder are therefore caught only by the
final syndrome round, after the growth has mapped them onto the larger code, where some pairs become
indistinguishable from a correctable error of the wrong class.

## 4. Size of the effect

Weighting each bad pair by the probability of its two faults, by its acceptance and by its failure fraction gives

$$c_2 \approx 0.020, \qquad \mathrm{LER}_{2\text{-fault}} \approx c_2\,p^2 .$$

| $p$ | Two-fault LER | Share of total LER |
|---:|---:|---:|
| 1e-4 | 2.0e-10 | about 1/3 |
| 8e-4 | 1.25e-8 | about 5% |

This agrees with the fitted $c_2 = 0.008 \pm 0.012$ within errors. The $p^2$ term overtakes the $p^3$ term only
below $p \approx c_2 / c_3 \approx 4\times10^{-5}$, which is why the scan from $10^{-4}$ to $10^{-3}$ looks cubic.

## 5. What this implies

- At the reference noise ($p = 8\times10^{-4}$) the two-fault mechanism is not what keeps the LER above 1e-7; the
  three-fault terms dominate (about 95%).
- At lower noise the two-fault term becomes a growing share and eventually dominates, so the circuit does not
  reach the full $p^3$ suppression expected of a distance-5 preparation.
- A likely fix, not yet tested, is a Z-type check on the Steane block in stage 1 (for example a Z-stabilizer
  measurement next to the existing X-stabilizer check on ancilla 4), so that the first X fault is detected. It
  would cost some acceptance and depth.

## Limits

- 512 noiseless shots per readout variant could miss pairs that fail in under about 1% of their occurrences.
- Fault triples were not enumerated; the three-fault terms are characterized only by the scaling fit.
- All results use the evaluator's idealized schedule, noise model and noiseless decoding (see the circuit README).

## Files

| File | Content |
|---|---|
| `circuit_e7760a0_reset_enforced.tsim` | The circuit |
| `README_e7760a0_reset_enforced.md` | Circuit, noise model and scoring |
| `pscan_researcher199_1915_e7760a0_reset_scaled.png` / `.pdf` | Scaling plot with fits |

The scaling and fault-enumeration scripts and their raw outputs are not included; the tables above are their
results.
