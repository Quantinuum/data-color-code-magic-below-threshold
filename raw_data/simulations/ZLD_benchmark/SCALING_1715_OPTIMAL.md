# Error scaling of the [[17,1,5]] optimal circuit (`researcher167_1715_reset`)

This note asks whether the |T⟩_L infidelity of the [[17,1,5]] 4.8.8 swarm circuit (resets enforced,
`circuits/state/researcher167_1715_reset.tsim`) scales as $p^2$ or $p^3$. It does this in three ways:
two p-sweeps of the state benchmark and an explicit enumeration of fault pairs.

**Result:** $\epsilon \approx 0.50\,p^2 + 1.4\times10^{3}\,p^3$. The circuit is fault tolerant at first order
(no single fault fails) but not at second order (289 fault pairs fail). As $p \to 0$ it scales as
$p^2$. Above $p^* \approx 3.5\times10^{-4}$ the $p^3$ term dominates. At the benchmark point
p = 8e-4, pairs give 31% of the failures and triples 69%.

A close variant of the circuit (section 6) has $\epsilon \approx 0.41\,p^2 + 1.4\times10^3\,p^3$. It is the
same at p = 8e-4 and slightly better below about 3e-4.

All runs use the state benchmark (`state.py`):
- a noisy reset on every qubit at first use;
- acceptance only if the full measurement record lies in the noiseless affine span;
- an ideal inverse encoder and LUT correction, then a logical T check.

The seed is 20262201.

## 1. Sweep with only the 2q rate varied (`--noise standard`)

p sets the 2q depolarizing rate, and the readout flip is p/800. The other rates stay fixed: 1q 2.5e-5,
reset 8e-4, idle Z 1.89e-4 per layer.

| p | Shots | Fails | Infidelity | 95% CI | Acceptance |
|---|---|---|---|---|---|
| 1e-4 | 256M | 79 | 3.30e-7 | [2.6, 4.1]e-7 | 93.6% |
| 5e-4 | 64M | 43 | 7.55e-7 | [5.5, 10.2]e-7 | 89.0% |
| 8e-4 | 64M | 68 | 1.24e-6 | [0.96, 1.57]e-6 | 85.7% |
| 1e-3 | 64M | 64 | 1.20e-6 | [0.92, 1.53]e-6 | 83.6% |

| Model | Fit | Deviance / dof | p-value |
|---|---|---|---|
| $c\,p^2$ | $1.56\,p^2$ | 355 / 3 | ~1e-76 (rejected) |
| $a + c\,p^2$ | $3.4\times10^{-7} + 1.06\,p^2$ | 6.4 / 2 | 0.04 |
| $a + b\,p$ | $2.2\times10^{-7} + 1.08\times10^{-3}\,p$ | 1.6 / 2 | 0.45 |
| $A\,p^s$ | $s = 0.58 \pm 0.07$ | 1.6 / 2 | 0.46 |

The fixed reset, idle and 1q faults set a floor of about 2–3e-7 that does not shrink with p. A
fixed fault paired with one 2q fault gives a term linear in p. This sweep therefore can't show the
fault-tolerance order.

## 2. Sweep with all rates scaled together (`--noise scaled`)

Every rate is multiplied by p / 8e-4. At p = 8e-4 this is identical to the standard model (checked:
the noisy circuits are equal), so the 64M-shot benchmark run is reused for that point.

| p | 2q, reset | 1q | Idle Z per layer | Readout |
|---|---|---|---|---|
| 1e-4 | 1e-4 | 3.1e-6 | 2.4e-5 | 1.25e-7 |
| 5e-4 | 5e-4 | 1.6e-5 | 1.2e-4 | 6.3e-7 |
| 8e-4 | 8e-4 | 2.5e-5 | 1.89e-4 | 1e-6 |
| 1e-3 | 1e-3 | 3.1e-5 | 2.4e-4 | 1.25e-6 |

| p | Shots | Fails | Infidelity | 95% CI | Acceptance |
|---|---|---|---|---|---|
| 1e-4 | 1.024B | 8 | 7.97e-9 | [3.4, 15.7]e-9 | 98.1% |
| 5e-4 | 128M | 30 | 2.58e-7 | [1.74, 3.68]e-7 | 90.8% |
| 8e-4 | 64M | 68 | 1.24e-6 | [0.96, 1.57]e-6 | 85.7% |
| 1e-3 | 64M | 97 | 1.84e-6 | [1.49, 2.24]e-6 | 82.5% |

Fits use least squares with Poisson errors on the counts; quality is the Poisson deviance. The
observed failures are 8, 30, 68, 97.

| Model | Fit | Deviance / dof | p-value | Predicted fails |
|---|---|---|---|---|
| $c_2\,p^2$ | $1.45\,p^2$ | 17.7 / 3 | 0.001 (rejected) | 15, 42, 51, 77 |
| $c_3\,p^3$ | $2.0\times10^3\,p^3$ | 12.9 / 3 | 0.005 (rejected) | 2, 30, 57, 107 |
| $c_2\,p^2 + c_3\,p^3$ | $(0.53 \pm 0.25)\,p^2 + (1.4 \pm 0.35)\times10^3\,p^3$ | 3.1 / 2 | 0.21 | 7, 35, 57, 101 |
| $A\,p^s$ | $s = 2.55 \pm 0.18$ | 4.3 / 2 | 0.12 | 5, 37, 58, 99 |

Pure $p^2$ fails at low p: it predicts 15 failures at 1e-4, where 8 are seen. Pure $p^3$ fails the
other way, predicting 2. Only the mixed form fits.

## 3. Fault enumeration (`fault_pairs.py`)

With every rate scaled by p, the infidelity expands as

$$\epsilon = c_1 p + c_2 p^2 + O(p^3), \qquad c_1 = \sum_i w_i f_i, \qquad c_2 = \sum_{i<j} w_i w_j f_{ij},$$

where:
- $w_i$ is the probability of fault event $i$ divided by p;
- $f$ is P(accepted and logical failure | those faults).

`fault_pairs.py` inserts every single fault and every pair (on different sites) into the noisy
circuit. It runs each configuration through the same acceptance and decoding as `state.py`
(`state.evaluate`), with 32 shots per configuration because the T gates make outcomes random.

| | Count |
|---|---|
| Noisy locations | 361 (140 2q, 91 idle Z, 68 1q, 40 reset, 22 readout) |
| Single fault events | 2,457 |
| Fault pairs | 3,017,196 (190 s on 90 cores) |

| Order | Failing configurations | Coefficient |
|---|---|---|
| 1 | 0 | $c_1 = 0$ |
| 2 | 289 | $c_2 = 0.50$ |

Breakdown of $c_2$:

| Fault types | Share of $c_2$ | Pairs |
|---|---|---|
| 2q + 2q | 0.34 | 230 |
| 2q + idle Z | 0.11 | 5 |
| 2q + reset | 0.04 | 4 |
| 1q + 2q | 0.01 | 47 |

The weight sits mainly on these 2q gates:
- `CX 14 18`, `CX 28 14`, `CX 3 30`, `CX 24 3` and `CX 16 18` in the final stabilizer round;
- `CX 14 6` in the T check.

Typical failing pairs are two Z faults on these links. For example, idle Z on qubit 14 after
`CX 28 14` plus a Z on qubit 30 from `CX 3 30` leaves an undetected weight-3 error that the decoder
gets wrong (f = 1). A few pairs fail only partly: a reset error on qubit 12 with a fault on
`CX 26 1` / `CX 26 4` fails with f ≈ 0.13–0.16, because the T gates make the outcome random.

32 shots per configuration can miss configurations that fail only rarely, so 289 is a lower bound
on the number of failing pairs. The $c_2$ estimate itself is nearly unbiased.

## 4. Combined result

Fixing $c_2 = 0.50$ from the enumeration and fitting only $c_3$ to the scaled sweep:

$$\epsilon = 0.50\,p^2 + (1.41 \pm 0.15)\times10^{3}\,p^3$$

This fits all four points (deviance 3.2 / 3, p-value 0.36). Predicted failures are 6, 35, 57, 101
against 8, 30, 68, 97 observed. It agrees with the free fit of section 2 ($c_2 = 0.53 \pm 0.25$).

- **Order:** second order, $p^2$, as $p \to 0$, because about 290 fault pairs fail.
- **Crossover:** $p^* = c_2 / c_3 \approx 3.5\times10^{-4}$. Above it, three-fault failures dominate,
  which is why the slope near p = 8e-4 looks like 2.5–2.8.
- **At p = 8e-4:** pairs give 31% of failures and triples 69%.
- **To reach true third order:** both kinds of failing pair in section 5 must be removed: the
  final-round pairs (flag or reschedule the last round) and the encoder pairs (limit the spread into
  qubit 6). That would leave $\epsilon \approx 1.4\times10^3\,p^3$.

## 5. Where the failing pairs come from

`fault_pairs.py --metric detected` scores each configuration as if a noiseless extra stabilizer
round followed the circuit and discarded any nonzero syndrome, with no correction. This is the
best any second stabilizer round could do.

| | Failing pairs | $c_2$ |
|---|---|---|
| As is (LUT decoding) | 289 | 0.50 |
| Plus a perfect extra stabilizer round | 95 | 0.092 |

The two kinds of failing pair:

- **Final-round pairs (0.41 of $c_2$).** Two faults in the last checks leave a weight-3 error with no
  syndrome left to measure, and the LUT decoder gets it wrong. A later stabilizer round would see
  these errors. A real (noisy) second round only helps if its own single faults leave at most
  weight-1 errors, so it needs flags or careful scheduling.
- **Encoder pairs (0.09 of $c_2$).** These remain even with a perfect extra round. Traced as Pauli
  flips (they are Z-type, and Z commutes with T):

  | Fault | Measurements flipped | Data error left |
  |---|---|---|
  | A: Z on qubit 6 after `CX 4 6` (encoder) | stabilizer readouts M22, M28, M34; not the cats | Z on {0, 1, 4, 16} |
  | B: Z on qubit 14 during or after the T check (`CX 19 14`, `T 14`, `CX 22 14`) | M22, M28, M34; not the cats | Z on {14} |
  | A + B | none | Z on {0, 1, 4, 14, 16}: weight 5, no syndrome, a logical Z |

  `CX 14 6` faults behave the same way (combined weight 5 or 7). One encoder fault spreads into
  a logical Z times a Z on qubit 14, one qubit away from a logical error. The circuit checks T twice:
  two cats, {17,18} and {19,20}, each covering all 17 data qubits inside one shared
  T_DAG … T sandwich. But the error overlaps the check on 4 qubits, an even number, so both cats
  correctly pass it, and repeating the check would not help. The stabilizers see A alone, but B has
  the same syndrome and cancels it.

  The fix belongs in the encoder: reorder or flag the CNOTs into qubit 6 (`CX 4 6`, `CX 14 6`,
  `CX 2 6`, …) so that no single fault leaves an error one qubit from a logical. Measuring the
  stabilizers before the T check would also catch A while it is alone.

## 6. Variant circuit (`variant_1715`)

`circuits/state/variant_1715.tsim` is a circuit supplied for comparison. It is a close variant of
the researcher167 swarm source (sequence similarity 0.96):

- the same 140 CX, 18 T and 17 T_DAG;
- ancilla 21 is measured (`H 21; M 21`), giving 23 measurements instead of 22;
- ancilla 26 reads X on {1, 4, 9, 11} instead of X on {1, 4, 8, 15};
- six operations are moved: `CX 18 10`, `CX 24 3`, `CX 22 6`, `CX 31 5`, `CX 33 11`, `T 13`.

It also reuses qubits 18, 17, 20, 23 and 22 after measurement without a reset.
`variant_1715_reset.tsim` inserts the resets, the same way `researcher167_1715_reset` was built. The
noiseless check passes (100k/100k accepted, 0 failures).

**Fault enumeration**

| | researcher167 | variant |
|---|---|---|
| Noisy locations / single events | 361 / 2,457 | 365 / 2,461 |
| Failing single faults | 0 | 0 |
| Failing pairs, $c_2$ (LUT) | 289, 0.50 | 248, **0.41** |
| $c_2$ with a perfect extra round | 0.092 | 0.090 |

The changes only touch the final checks: the final-round part of $c_2$ drops from about 0.41 to 0.32.
The encoder pairs of section 5 are unchanged.

**Sweep with all rates scaled** (the 8e-4 point is the 64M-shot benchmark run):

| p | Shots | Fails | Infidelity | 95% CI | Acceptance | researcher167 |
|---|---|---|---|---|---|---|
| 1e-4 | 1.024B | 6 | 5.97e-9 | [2.2, 13.0]e-9 | 98.1% | 7.97e-9 (8 fails) |
| 5e-4 | 128M | 24 | 2.07e-7 | [1.32, 3.07]e-7 | 90.8% | 2.58e-7 (30) |
| 8e-4 | 64M | 67 | 1.22e-6 | [0.95, 1.55]e-6 | 85.6% | 1.24e-6 (68) |
| 1e-3 | 64M | 91 | 1.73e-6 | [1.39, 2.12]e-6 | 82.4% | 1.84e-6 (97) |

Observed failures are 6, 24, 67, 91.

| Model | Fit | Deviance / dof | p-value | Predicted fails |
|---|---|---|---|---|
| $c_2\,p^2$ | $1.26\,p^2$ | 27.7 / 3 | <0.001 (rejected) | 13, 37, 44, 66 |
| $c_3\,p^3$ | $1.9\times10^3\,p^3$ | 10.3 / 3 | 0.016 | 2, 27, 53, 99 |
| $c_2\,p^2 + c_3\,p^3$ | $(0.29 \pm 0.23)\,p^2 + (1.5 \pm 0.3)\times10^3\,p^3$ | 5.7 / 2 | 0.06 | 4, 30, 53, 95 |
| $A\,p^s$ | $s = 2.77 \pm 0.22$ | 7.2 / 2 | 0.03 | 3, 31, 53, 95 |
| $0.41\,p^2 + c_3\,p^3$ ($c_2$ from enumeration) | $c_3 = (1.37 \pm 0.14)\times10^3$ | 5.8 / 3 | 0.12 | 6, 32, 53, 94 |

The fits are somewhat strained mainly because the 8e-4 point sits high (67 observed against 53
predicted, about 1.9σ). The free fit's $c_2 = 0.29 \pm 0.23$ agrees with the enumerated 0.41.

**Side by side** ($c_2$ from enumeration, $c_3$ fitted):

| | $c_2$ | $c_3$ | Crossover $p^*$ | Share of $p^2$ at 8e-4 | Infidelity at 8e-4 |
|---|---|---|---|---|---|
| researcher167 | 0.50 | $(1.41 \pm 0.15)\times10^3$ | 3.5e-4 | 31% | 1.24e-6 |
| variant | 0.41 | $(1.37 \pm 0.14)\times10^3$ | 3.0e-4 | 27% | 1.22e-6 |

The variant is equivalent at the benchmark point: same $c_3$ within error, infidelity and
acceptance equal within error. Its 18% lower $c_2$ shows only below about 3e-4. At 1e-4 it
predicts about 15% lower infidelity, within the error of the 6 and 8 observed failures. Both
circuits share the encoder pairs of section 5.

## 7. Reproduce

Run from `ZLD_benchmark/`.

```bash
PY=python

# one sweep point (repeat for each p; use --noise standard for section 1)
$PY state.py researcher167_1715_reset --p 1e-4 --noise scaled --shots 1024000000 --seed 20262201 \
    --out results/state_pscan_scaled/researcher167_1715_reset_p1e-4_N1024000000.json

# fits + plot (the 8e-4 point is the benchmark run)
python fit_pscan.py results/state_pscan_scaled/researcher167_1715_reset_*.json \
    results/state/researcher167_1715_reset_allinit_N64000000_seed20262201.json

# fault enumeration (--metric detected: perfect extra stabilizer round, section 5)
$PY fault_pairs.py state/researcher167_1715_reset.tsim --code 1715 --shots 32 \
    --out results/faults/researcher167_1715_reset_pairs.json
```

For the variant, replace `researcher167_1715_reset` by `variant_1715_reset` throughout.

## 8. Files

| File | Content |
|---|---|
| `common.py` | `scaled` noise model (`noise_parameters`, `error_model`; `P_REF = 8e-4`) |
| `state.py` | `--noise {standard,ali,scaled}` option |
| `fit_pscan.py` | Fits and plot; chooses the models by noise type |
| `fault_pairs.py` | Single-fault and fault-pair enumeration (`--metric lut` or `detected`) |
| `results/state_pscan/` | Sweep of section 1 |
| `results/state_pscan_scaled/` | Sweeps of sections 2 and 6 |
| `results/faults/researcher167_1715_reset_pairs.json` | All failing single faults and pairs, with f and acceptance |
| `results/faults/researcher167_1715_reset_pairs_detected.json` | Same with a perfect extra round (section 5) |
| `circuits/state/variant_1715.tsim`, `variant_1715_reset.tsim` | Variant as supplied, and with resets |
| `results/state/variant_1715_reset_allinit_N64000000_seed20262201.json` | Variant benchmark run |
| `results/faults/variant_1715_reset_pairs_{lut,detected}.json` | Variant enumeration |
| `plots/pscan_researcher167_1715_reset.{png,pdf}` | Section 1 fits |
| `plots/pscan_researcher167_1715_reset_scaled.{png,pdf}` | Section 2 fits |
| `plots/pscan_variant_1715_reset_scaled.{png,pdf}` | Section 6 fits |
