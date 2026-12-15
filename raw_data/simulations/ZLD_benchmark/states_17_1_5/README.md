# [[17,1,5]] |T>_L state-preparation circuits — performance hierarchy

Every file here is the exact circuit that was simulated: it is a copy of `../circuits/state/<case>.tsim`, including its provenance header and any benchmark reset fix.

## Ranking (state benchmark, initialisation error on every qubit)

The ranking is by logical infidelity 1−F under the **device-inspired model** (`--noise ali`, result files tagged `_ali`). Each row also gives the result under the **agent model**, which is the model the swarm circuits were optimised against. Brackets are 95% Clopper–Pearson intervals.

| Rank | File | Benchmark case | Device 1−F [95% CI] | Device discard | Agent 1−F [95% CI] | Agent discard |
|---:|---|---|---|---:|---|---:|
| 1 | `researcher10.tsim` | `researcher10_1715` | **2.58e-6** [2.14, 3.09]e-6 | 27.9% | 7.78e-7 [5.56, 10.6]e-7 | 19.7% |
| 2 | `researcher21.tsim` | `researcher21_1715` | 2.81e-6 [2.36, 3.32]e-6 | 23.8% | 8.49e-7 [6.19, 11.4]e-7 | 17.2% |
| 3 | `circuit_best_reset.tsim` | `circuitbest_1715_reset` | 2.99e-6 [2.54, 3.50]e-6 | **19.0%** | 8.39e-7 [6.14, 11.2]e-7 | **14.3%** |
| 4 | `researcher113_reset.tsim` | `researcher113_1715_reset` | 3.02e-6 [2.57, 3.54]e-6 | 19.9% | 9.53e-7 [7.12, 12.5]e-7 | 14.75% |
| 5 | `researcher104_reset.tsim` | `researcher104_1715_reset` | 3.56e-6 [3.06, 4.12]e-6 | 20.6% | 9.59e-7 [7.16, 12.6]e-7 | 15.3% |
| 6 | `researcher48_reset.tsim` | `researcher48_1715_reset` | 3.98e-6 [3.45, 4.58]e-6 | 21.9% | 8.77e-7 [6.45, 11.7]e-7 | 16.3% |
| 7 | `round14_searcher2.tsim` | `round14_1715_s2` | 6.12e-6 [5.42, 6.89]e-6 | 29.5% | 1.31e-6 [1.02, 1.66]e-6 | 19.1% |
| 8 | `round14_searcher5.tsim` | `round14_1715_s5` | 1.19e-5 [1.09, 1.30]e-5 | 36.7% | 1.89e-6 [1.52, 2.31]e-6 | 23.1% |
| 9 | `branch_cover_09.tsim` | `front_1715_09` | 1.21e-5 [1.11, 1.30]e-5 | 38.3% | 1.76e-6 [1.41, 2.17]e-6 | 23.6% |
| 10 | `zld_2r2.tsim` | `zld_1715_2r2` | 1.67e-5 [1.39, 1.99]e-5 | 61.7% | 1.23e-6 [0.69, 2.02]e-6 | 38.9% |
| 11 | `zld_1r1.tsim` | `zld_1715_1r1` | 2.67e-5 [2.40, 2.97]e-5 | 35.6% | 5.15e-6 [4.54, 5.82]e-6 | 22.3% |
| 12 | `branch_cover_02.tsim` | `front_1715_02` | 3.00e-5 [2.83, 3.17]e-5 | 35.1% | 2.72e-6 [2.28, 3.22]e-6 | 21.9% |

Reference, Steane [[7,1,3]]: 1.17e-4 at 5.4% discard (device-inspired); 3.62e-5 at 3.7% discard (agent).

### Reading the hierarchy
- **Top tier (ranks 1–4):** the 95% intervals overlap, so these four are statistically tied on fidelity. They differ in discard.
  - `circuit_best_reset` is the **recommended [[17,1,5]] circuit**: the same fidelity as the others, the lowest discard of any [[17,1,5]] circuit under both models (19.0% device-inspired, 14.3% agent), and the fewest qubits and CX (35 qubits, 140 CX).
  - `researcher113_reset` is a close second: about 1 point more discard under the device-inspired model.
  - `researcher10` has the best point estimate, but discards about 9 points more.
- **Second tier (ranks 5–6):** `researcher104_reset` and `researcher48_reset` are about 1.2–1.5× behind the top tier, at similar discard.
- **Third tier (ranks 7–9):** the round-14 searchers and branch cover 09. `round14_searcher5` and `branch_cover_09` are statistically tied.
- **Bottom tier (ranks 10–12):** the ZLD constructions and branch cover 02. `zld_2r2` has good agent-model fidelity, but under the device-inspired model it discards 62% of shots.

### Best per family
| Family | Best | Why |
|---|---|---|
| Swarm researcher | `circuit_best_reset` (trade-off) / `researcher10` (fidelity) | Top tier; lowest discard |
| Round-14 searcher | `round14_searcher2` | About 2× better than searcher 5, with 7 points less discard |
| Branch cover | `branch_cover_09` | About 2.5× better than 02 under the device-inspired model |
| ZLD | `zld_2r2` (fidelity) / `zld_1r1` (discard) | 2r2 is 1.6× better but discards 26 points more |

### Robustness to the noise model
How much each circuit's infidelity grows when moving from the agent model to the device-inspired model:
- **Swarm researcher circuits:** 3.2–4.5×.
- **Round-14 searchers:** 4.7–6.3×.
- **Branch-cover circuits:** 7–11×. They are the largest circuits (53–59 qubits, no ancilla reuse) and are hit hardest by the device-inspired model's leakage and gap² coherent idling.
- **`zld_2r2`:** about 14×, the deepest circuit here (depth 75).

## Circuit size

Depth is the number of noise-model layers, with initialisation resets added on every qubit.

| File | Qubits | CX | CZ | T + T_DAG | Measurements | Depth |
|---|---:|---:|---:|---:|---:|---:|
| `researcher10.tsim` | 51 | 179 | 0 | 35 | 34 | 30 |
| `researcher21.tsim` | 45 | 159 | 0 | 35 | 28 | 29 |
| `circuit_best_reset.tsim` | 35 | 140 | 0 | 35 | 22 | 27 |
| `researcher113_reset.tsim` | 36 | 143 | 0 | 35 | 23 | 27 |
| `researcher104_reset.tsim` | 36 | 145 | 0 | 35 | 23 | 28 |
| `researcher48_reset.tsim` | 40 | 155 | 0 | 35 | 26 | 28 |
| `round14_searcher2.tsim` | 47 | 154 | 0 | 35 | 30 | 32 |
| `round14_searcher5.tsim` | 59 | 180 | 0 | 35 | 42 | 36 |
| `branch_cover_09.tsim` | 59 | 182 | 0 | 35 | 42 | 38 |
| `zld_2r2.tsim` | 35 | 281 | 16 | 69 | 80 | 75 |
| `zld_1r1.tsim` | 35 | 154 | 8 | 35 | 40 | 41 |
| `branch_cover_02.tsim` | 53 | 180 | 0 | 35 | 36 | 39 |

## Sources

Source paths refer to the search output folders, which are not included.

| File | Source | Benchmark edit |
|---|---|---|
| `researcher10.tsim` | `New_states/circuit.tsim` | — |
| `researcher21.tsim` | `New_states/run2.best.tsim` | — |
| `circuit_best_reset.tsim` | `New_states/circuit_best.tsim` | `R 18`, `R 17`, `R 20`, `R 23`, `R 22` inserted before reuse after measurement |
| `researcher113_reset.tsim` | `New_states/run2.best_17_1_5.tsim` (researcher-113) | `R 19`, `R 23`, `R 17`, `R 20` inserted before reuse after measurement |
| `researcher104_reset.tsim` | `New_states/run2.best 1.tsim` (researcher-104; byte-identical to `New_states/runnew_best_17_1_5.tsim`) | `R 19`, `R 23`, `R 17`, `R 20` inserted before reuse after measurement |
| `researcher48_reset.tsim` | `New_states/10-05-run2.best.tsim` | `R 18`, `R 20`, `R 21` inserted before reuse after measurement |
| `round14_searcher2.tsim` | `New_states/round_14_searcher_2.t_state.tsim` (searcher 4 is byte-identical) | — |
| `round14_searcher5.tsim` | `New_states/round_14_searcher_5.t_state.tsim` | — |
| `branch_cover_09.tsim` | `New_states/FRONT-09__tag-fxnv_p_a0_i0_f3k_g15_w3_s5_exact_circuit.tsim` | — |
| `branch_cover_02.tsim` | `New_states/FRONT-02__tag-fxnv_p_a6_i4_f3k_g15_w3_s5_exact_circuit.tsim` | — |
| `zld_2r2.tsim` | `ft_check_17_1_5_2r2.prep_lines('T')` | — |
| `zld_1r1.tsim` | `ft_check_17_1_5.prep_lines('T')` | — |

The reset edits matter because the hardware needs a reset before a measured qubit is reused. Each inserted `R` pays the initialisation error. All edited circuits pass the noiseless check: 100% acceptance and 0 failures.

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
- **Shots:** 64M per case per model, except: `zld_2r2` (20M both models), `zld_1r1` (20M device-inspired), and `branch_cover_09` (84M device-inspired).
- **Results:** `../results/state/` (agent) and `../results/state_ali/` (device-inspired).

To reproduce, run from `ZLD_benchmark/`:
```bash
PY=python
$PY state.py <case> --noise ali --shots 64000000 --seed <seed> --out results/state_ali/<case>_allinit_ali_N64000000_seed<seed>.json
```
Every case in the table is registered in `CASES` in `state.py`.

## Caveats
- **Perfect final decoder:** 1−F is measured after an ideal decoder. Without the lookup-table correction, the accepted states are at 3.6–8.6% error (device-inspired model). The ranking therefore assumes a noiseless next QEC round.
- **Not all circuits proven distance 5:** the swarm-circuit headers report a nonzero two-fault contribution. That is negligible at these noise rates, but means slower improvement at much lower p.
- **Wide interval for `zld_2r2`:** its agent-model result rests on only 15 failures.
