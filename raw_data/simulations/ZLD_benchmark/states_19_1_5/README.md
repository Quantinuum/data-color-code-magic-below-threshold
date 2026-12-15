# [[19,1,5]] |T>_L state-preparation circuits — performance hierarchy

Every file here is the exact circuit that was simulated: it is a copy of `../circuits/state/<case>.tsim`, including its provenance header.

## Ranking (state benchmark, initialisation error on every qubit)

The ranking is by logical infidelity 1−F under the **device-inspired model** (`--noise ali`, result files tagged `_ali`). Each row also gives the result under the **agent model**, which is the model the swarm circuits were optimised against. Brackets are 95% Clopper–Pearson intervals.

| Rank | File | Benchmark case | Device 1−F [95% CI] | Device discard | Agent 1−F [95% CI] | Agent discard |
|---:|---|---|---|---:|---|---:|
| 1 | `zld_2r2_swap.tsim` | `zld_1915_2r2_swap` | 1.21e-6 [0.62, 2.11]e-6 | 50.3% | 1.45e-7 [0.18, 5.24]e-7 | 31.0% |
| 2 | `zld_2r2.tsim` | `zld_1915_2r2` | 1.23e-6 [0.62, 2.21]e-6 | 55.4% | 3.46e-7 [1.58, 6.56]e-7 | 34.9% |
| 3 | `circuit_new_strict.tsim` | `strict_1915` | **1.32e-6** [1.03, 1.67]e-6 | **18.3%** | 7.13e-7 [5.07, 9.75]e-7 | 14.6% |
| 4 | `circuit_new.tsim` | `researcher11_1915` | 6.41e-6 [5.75, 7.13]e-6 | **16.9%** | 4.22e-6 [3.69, 4.79]e-6 | **13.3%** |
| 5 | `round12_searcher3.tsim` | `round12_1915_s3` | 9.25e-6 [8.42, 10.1]e-6 | 21.2% | 3.95e-6 [3.43, 4.51]e-6 | 15.7% |
| 6 | `zld_1r1_swap.tsim` | `zld_1915_1r1_swap` | 1.09e-5 [0.92, 1.28]e-5 | 32.3% | 4.50e-6 [3.53, 5.66]e-6 | 18.9% |
| 7 | `zld_1r1.tsim` | `zld_1915_1r1` | 1.23e-5 [1.05, 1.44]e-5 | 35.6% | 4.70e-6 [3.98, 5.53]e-6 | 21.3% |
| 8 | `search1915_20261013b.tsim` | `search1013b_1915` | 1.95e-5 [1.84, 2.07]e-5 | **12.0%** | 4.90e-6 [4.35, 5.50]e-6 | **9.4%** |
| 9 | `branch_cover_01.tsim` | `front_1915_01` | 6.87e-5 [6.38, 7.38]e-5 | 46.2% | 3.40e-6 [2.51, 4.49]e-6 | 27.9% |

Reference, Steane [[7,1,3]]: 1.17e-4 at 5.4% discard (device-inspired); 3.62e-5 at 3.7% discard (agent).

### Reading the hierarchy
- **Top tier (ranks 1–3):** statistically tied on device-inspired-model fidelity, at about 1.2–1.3e-6.
  - `circuit_new_strict` is the **recommended [[19,1,5]] circuit**: it matches the 2r2 constructions while discarding 18% of shots against their 50–55%.
  - It is also the **best circuit across both codes**: about 2× lower infidelity than the best [[17,1,5]] circuit, at slightly lower discard.
  - It is the least sensitive to the noise model: 1.85× worse under the device-inspired model than under the agent model.
  - The 2r2 rows rest on only 11–12 device-inspired failures, and 2 and 9 agent failures, so their intervals are wide.
- **Second tier (ranks 4–5):** `circuit_new` has low discard (16.9% device-inspired, 13.3% agent) at about 5× worse fidelity than `circuit_new_strict`. `round12_searcher3` is the ancestor of both and sits just behind.
- **Third tier (ranks 6–7):** the ZLD 1r1 constructions. The swap variant beats the plain one on both fidelity and discard.
- **Rank 8:** `search1915_20261013b` has the **lowest discard of any circuit tested** (12.0% device-inspired, 9.4% agent), but about 15× worse device-inspired fidelity than `circuit_new_strict`. It measures only 10 parities and leaves some stabilizer sectors entirely to the final decoder, so it is the most model-sensitive swarm circuit (4× worse under the device-inspired model). Use it only when discard matters far more than fidelity.
- **Bottom (rank 9):** `branch_cover_01`. It is 20× worse under the device-inspired model than under the agent model and only 1.7× better than Steane. It is the largest circuit (66 qubits, no ancilla reuse) and is hit hardest by the device-inspired model's leakage and gap² coherent idling.

### Best per family
| Family | Best | Why |
|---|---|---|
| Swarm researcher | `circuit_new_strict` (fidelity) / `search1915_20261013b` (discard) | Top-tier fidelity at 18% discard / lowest discard at 12% |
| ZLD | `zld_2r2_swap` (fidelity) / `zld_1r1_swap` (discard) | Swap variants beat the plain ones in both pairs |
| Branch cover | `branch_cover_01` | Only member |

### Lineage of the swarm circuits
- `round12_searcher3` is the Clifford+T lift of the round-12 proxy.
- `circuit_new` (researcher-11) is `round12_searcher3` with redundant verification removed. That means one flag removed, a 22-CX encoder, four relaxed register readouts and a reordered final stage.
- `circuit_new_strict` is `circuit_new` annealed by commuting reorders to suppress "cross pairs". In a cross pair, one fault in the Clifford tail forges the verification signature of an upstream error, which is then miscorrected by the decoder. The reordering cut agent-model infidelity about 6×, and the gain held under the device-inspired model (about 4.9×).

## Circuit size

Depth is the number of noise-model layers, with initialisation resets added on every qubit.

| File | Qubits | CX | CZ | T + T_DAG | Measurements | Depth |
|---|---:|---:|---:|---:|---:|---:|
| `zld_2r2_swap.tsim` | 37 | 207 | 38 | 77 | 42 | 73 |
| `zld_2r2.tsim` | 37 | 243 | 38 | 77 | 42 | 81 |
| `circuit_new_strict.tsim` | 37 | 129 | 19 | 39 | 20 | 32 |
| `circuit_new.tsim` | 37 | 112 | 19 | 39 | 20 | 33 |
| `round12_searcher3.tsim` | 37 | 119 | 19 | 39 | 21 | 34 |
| `zld_1r1_swap.tsim` | 37 | 119 | 19 | 39 | 21 | 44 |
| `zld_1r1.tsim` | 37 | 137 | 19 | 39 | 21 | 49 |
| `search1915_20261013b.tsim` | 29 | 92 | 0 | 39 | 10 | 22 |
| `branch_cover_01.tsim` | 66 | 195 | 19 | 39 | 47 | 59 |

## Sources

Source paths refer to the search output folders, which are not included.

| File | Source |
|---|---|
| `circuit_new_strict.tsim` | `New_states_19_1_5/circuit_new_strict.tsim` |
| `circuit_new.tsim` | `New_states_19_1_5/circuit_new.tsim` (researcher-11, reset-preserving run 3) |
| `round12_searcher3.tsim` | `New_states_19_1_5/round_12_searcher_3.t_state.tsim` (Clifford+T lift of `round_12_searcher_3.tsim`) |
| `zld_2r2_swap.tsim` | `t_state_1915_2r2_superdense_ft_balanced_swap.tsim` via `../make_1915_circuits.py` (36 role-exchange SWAPs resolved as relabellings) |
| `zld_2r2.tsim` | `t_state_1915_2r2_superdense_ft.tsim` via `../make_1915_circuits.py` |
| `zld_1r1_swap.tsim` | `t_state_1915_1r1_superdense_ft_balanced_swap.tsim` via `../make_1915_circuits.py` (18 role-exchange SWAPs resolved as relabellings) |
| `zld_1r1.tsim` | `t_state_1915_1r1_superdense_ft.tsim` via `../make_1915_circuits.py` |
| `search1915_20261013b.tsim` | `New_states_19_1_5/search1915-20261013b.bestfile.tsim` (its one `TPP Z0*Z9` expanded as `CX 0 9; T 9; CX 0 9`) |
| `branch_cover_01.tsim` | `New_states_19_1_5/FRONT-01__tag-p1full_nv_pr_a0_i0_f3k_g15_w4_exact_circuit.tsim` |

The ZLD sources are in the Color-code-T-state-verification repository (not included). None of these circuits reuses a measured qubit without a reset. All pass the noiseless check: 100% acceptance and 0 failures.

## Method
- **Benchmark:** `../state.py`. Each shot runs the noisy preparation, then accepts only if every flag pattern lies in the noiseless affine span. Accepted shots go through an ideal inverse encoder, a lookup-table correction from the ideal syndrome, then `T_DAG; H; M` on the logical qubit.
- **Agent model** (`--noise standard`):
  - p_2q = 8e-4, p_1q = 2.5e-5, measurement 1e-6, initialisation 8e-4.
  - Idling: Z error of 1.89e-4 per idle layer.
- **Device-inspired model** (`--noise ali`):
  - Built from `pecos_selene.qsystem_model_alpha` with d = 5, n_patch = 6, scale 0.75 and 0.035 per layer.
  - p_2q = 1e-3, p_1q = 3.75e-5, measurement 7.81e-4 (mostly crosstalk), initialisation 5e-4.
  - Idling, per gap of g layers: linear Z error of 7.15e-5·g, coherent Z error of 3.43e-5·g², and leakage modelled as depolarising noise at 2.40e-4·g.
- **Scheduling:** both models use the same ASAP-then-postpone scheduler (`codes/noise_model.py`).
- **Shots:**
  - Swarm circuits: 64M per model.
  - ZLD and branch-cover circuits: 20M under the device-inspired model.
  - Agent model: 20–40M for the ZLD circuits and 20M for `branch_cover_01`.
- **Results:** `../results/state/` (agent) and `../results/state_ali/` (device-inspired).

To reproduce, run from `ZLD_benchmark/`:
```bash
PY=python
$PY state.py <case> --noise ali --shots 64000000 --seed <seed> --out results/state_ali/<case>_allinit_ali_N64000000_seed<seed>.json
```
Every case in the table is registered in `CASES` in `state.py`.

## Caveats
- **Perfect final decoder:** 1−F is measured after an ideal decoder. Without the lookup-table correction, the accepted states are at 1.2–3.6% error (device-inspired model). `branch_cover_01` is the exception, at 12%.
  - The ranking therefore assumes a noiseless next QEC round.
  - `circuit_new` deliberately hands four parities to this noiseless decoder.
- **Wide 2r2 intervals:** the 2r2 results rest on few failures (2–12), so their intervals are wide.
- **Swarm circuits tuned to the agent model:** the swarm circuits were optimised against the agent model. The device-inspired model is the cross-check, and the swarm circuits kept or improved their standing under it.
