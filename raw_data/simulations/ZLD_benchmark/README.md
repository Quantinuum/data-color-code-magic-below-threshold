# ZLD magic-state benchmark: [[17,1,5]], [[19,1,5]] and Steane

This folder holds everything needed to reproduce our numbers for four ZLD |T>_L preparations and the Steane reference:

- **State:** the discard rate and |T>_L infidelity of each preparation circuit.
- **Gate:** the error of a single logical T gate done by teleportation, with each circuit as the T-state resource.

All numbers use one noise model and the same per-shot scoring.

For the practical Quantinuum hardware audit, including scheduler loopholes, benchmark scope, and
the best-supported circuits, see [Quantinuum hardware audit](#quantinuum-hardware-audit-of-the-zld-t-state-benchmark) below.

## Layout

```
ZLD_benchmark/
  README.md        this file: benchmark, sequential-gate details, hardware audit
  common.py        noise insertion, explicit per-shot fault sampling, acceptance, LUT decoding
  state.py         state benchmark  (discard rate, |T>_L infidelity)
  gate.py          gate benchmark   (single T by teleportation, x1, native |+>_L input)
  summarize.py     pools results/state and results/gate and prints the tables below (with Lambda)
  plot_results.py  plots/infidelity.{pdf,png}: state and gate error per method, 95% CI error bars
                   (needs matplotlib)
  make_table.py    plots/results_table.{tex,pdf}: state vs sequential-gate table (needs pdflatex)
  fit_pscan.py     fits and plots of an error-rate sweep (SCALING_1715_OPTIMAL.md; plots/pscan_*)
  fault_pairs.py   enumeration of every single fault and fault pair (results/faults/)
  fault_order.py   fewest faults giving an accepted failure (results/fault_order_*.json)
  exhaustive_pairs.py  exhaustive fault-pair check on top of fault_order.py (results/pairs_*.json)
  stabilizer_readout.py  what each measurement of the final Clifford section of a [[19,1,5]] circuit measures
  plot_growth.py   plots/growth*.{pdf,png}: d = 3 -> 5 growth of the [[19,1,5]] code (needs stim, networkx)
  make_1915_circuits.py  builds the [[19,1,5]] ZLD circuits (TPP expansion, ideal SWAP relabelling)
  make_cultivation_circuits.py  exports the repo cultivation circuits (needs the Color-code repo)
  lift_proxy_1915.py  lifts a searcher-edited Clifford proxy (T -> S) of zld_1915_1r1_swap back to Clifford+T
  make_quantinuum_parallel.py  Quantinuum's Hom-code protocol with our parallel verification stage
  codes/           code tables, inverse encoders (DEC) and LUT decoders + the noise model
                   (copies of Color-code-T-state-verification/{ft_check_17_1_5, ft_check_19_1_5,
                   ft_check_steane, noise_model}.py)
  circuits/state/  the |T>_L preparation circuits, one per case (SymFT text)
  circuits/input/  Guppy fault-tolerant |0>_L preparations, used to build the native |+>_L inputs
  results/state/   one JSON per state run (seed), standard noise model
  results/gate/    one JSON per gate run, standard noise model
  results/state_ali/, results/gate_ali/  the same with the device-inspired model (`--noise ali`)
  results/state_pscan/  error-rate sweep (`--noise standard`) of researcher167_1715_reset
  results/state_pscan_scaled/  error-rate sweeps (`--noise scaled`) of researcher167_1715_reset and
                   variant_1715_reset; see SCALING_1715_OPTIMAL.md
  results/faults/  fault-pair enumerations of researcher167_1715_reset and variant_1715_reset
  results/fault_order_*.json, results/pairs_optimal_1915_reset.json  fault_order.py / exhaustive_pairs.py output
  states_17_1_5/, states_19_1_5/  copies of selected circuits/state/ files under descriptive names,
                   each with a README ranking them under the standard and device-inspired models
  plots/           figures written by the scripts above
  logs_*.txt       raw console output of the production and fault-enumeration runs
  SCALING_1715_OPTIMAL.md  p^2 vs p^3 scaling and fault pairs of the optimized [[17,1,5]] circuits
  SWARM_RESET_ISSUE.md     reset and idle loopholes of the circuit-search evaluator, and their fix
```
## How to run

The Python environment needs symft, numpy and scipy.

```bash
PY=python
# state: 20M shots, initialisation error on every qubit (default), p = 8e-4
$PY state.py zld_1915_2r2 --shots 20000000 --seed 20261104 --out results/state/zld_1915_2r2_allinit_N20000000_seed20261104.json
# gate: single T, native |+>_L input
$PY gate.py zld_1915_2r2 --shots 810000 --batch 3000 --seed 20261504 --out results/gate/gate_zld_1915_2r2_N810000_seed20261504.json
# tables
$PY summarize.py
```

`state.py` and `gate.py` hold identical `CASES` dicts, which register every case with results in `results/state/` or `results/gate/`. The `--noise` options are `standard` (default), `ali` and `scaled`. Each run of a script is split into batches with independent seeds, spread over `--workers` processes (default 90). Runs with different `--seed` values are independent, and `summarize.py` pools them.

Some shipped results were produced by earlier versions of these scripts (see Provenance below), and the two `optimal_1915_noframe_withR6M6` files ran an earlier `optimal_1915_noframe.tsim` that still had its `R 6; M 6` reset check. `circuits/state/` also holds circuits without results: `variant_1715.tsim` (as supplied, without resets), `new_one_1915.tsim` and `new_one_1915_noframe.tsim` (the herald-free search circuit `../swarm_1915_best_export/circuit_7fbf10b.tsim`, with and without its cancelling Clifford layers), and `round14_1715_s4.tsim` (searcher 4's circuit, with the same gate list as `round14_1715_s2.tsim`).

## Cases

| Case | Code | Circuit | Source |
|---|---|---|---|
| `steane` | [[7,1,3]] | `circuits/state/steane.tsim` | `ft_check_steane.PREP_LINES` |
| `zld_1715_1r1` | [[17,1,5]] | `circuits/state/zld_1715_1r1.tsim` | `ft_check_17_1_5.prep_lines('T')` |
| `zld_1715_2r2` | [[17,1,5]] | `circuits/state/zld_1715_2r2.tsim` | `ft_check_17_1_5_2r2.prep_lines('T')` |
| `zld_1915_1r1` | [[19,1,5]] 6.6.6 | `circuits/state/zld_1915_1r1.tsim` | `t_state_1915_1r1_superdense_ft.tsim`, TPP gadgets expanded to Clifford+T |
| `zld_1915_2r2` | [[19,1,5]] 6.6.6 | `circuits/state/zld_1915_2r2.tsim` | `t_state_1915_2r2_superdense_ft.tsim`, TPP gadgets expanded to Clifford+T |
| `zld_1915_1r1_swap` | [[19,1,5]] 6.6.6 | `circuits/state/zld_1915_1r1_swap.tsim` | `t_state_1915_1r1_superdense_ft_balanced_swap.tsim`: symmetric balanced role exchange, 18 SWAPs |
| `zld_1915_2r2_swap` | [[19,1,5]] 6.6.6 | `circuits/state/zld_1915_2r2_swap.tsim` | `t_state_1915_2r2_superdense_ft_balanced_swap.tsim`: symmetric balanced role exchange, 36 SWAPs |
| `front_1715_02` | [[17,1,5]] | `circuits/state/front_1715_02.tsim` | `New_states/FRONT-02__tag-fxnv_p_a6_i4_f3k_g15_w3_s5_exact_circuit.tsim` |
| `front_1715_09` | [[17,1,5]] | `circuits/state/front_1715_09.tsim` | `New_states/FRONT-09__tag-fxnv_p_a0_i0_f3k_g15_w3_s5_exact_circuit.tsim` |
| `round14_1715_s2` | [[17,1,5]] | `circuits/state/round14_1715_s2.tsim` | `New_states/round_14_searcher_2.t_state.tsim` (`round_14_searcher_4` is byte-identical) |
| `round14_1715_s5` | [[17,1,5]] | `circuits/state/round14_1715_s5.tsim` | `New_states/round_14_searcher_5.t_state.tsim` |
| `researcher10_1715` | [[17,1,5]] | `circuits/state/researcher10_1715.tsim` | `New_states/circuit.tsim` |
| `researcher21_1715` | [[17,1,5]] | `circuits/state/researcher21_1715.tsim` | `New_states/run2.best.tsim` |
| `researcher48_1715_reset` | [[17,1,5]] | `circuits/state/researcher48_1715_reset.tsim` | `New_states/10-05-run2.best.tsim` with `R 18`, `R 20`, `R 21` inserted before each reuse after measurement (the source reuses them without a reset; the hardware needs one) |
| `researcher104_1715_reset` | [[17,1,5]] | `circuits/state/researcher104_1715_reset.tsim` | `New_states/run2.best 1.tsim` (run 2, researcher-104) with `R 19`, `R 23`, `R 17`, `R 20` inserted before each reuse after measurement |
| `researcher113_1715_reset` | [[17,1,5]] | `circuits/state/researcher113_1715_reset.tsim` | `New_states/run2.best_17_1_5.tsim` (run 2, researcher-113) with `R 19`, `R 23`, `R 17`, `R 20` inserted before each reuse after measurement |
| `researcher167_1715_reset` | [[17,1,5]] | `circuits/state/researcher167_1715_reset.tsim` | `New_states/optimal_state_17_1_5.tsim` (researcher-167) with `R 18`, `R 17`, `R 20`, `R 23`, `R 22` inserted before each reuse after measurement |
| `variant_1715_reset` | [[17,1,5]] | `circuits/state/variant_1715_reset.tsim` | `circuits/state/variant_1715.tsim`, a close variant of researcher167 (see `SCALING_1715_OPTIMAL.md`), with a reset before every reuse after measurement; the 4.8.8 circuit run on hardware |
| `circuitbest_1715_reset` | [[17,1,5]] | `circuits/state/circuitbest_1715_reset.tsim` | `New_states/circuit_best.tsim` with `R 18`, `R 17`, `R 20`, `R 23`, `R 22` inserted before each reuse after measurement |
| `quantinuum_1715` | [[17,1,5]] (Hom code) | `circuits/state/quantinuum_1715.tsim` | `Quantinuum/noiseless_state_prep.clifft`: Steane-code magic state teleported into the 17-qubit Hom code by homomorphic CNOTs, then flagged checks. DETECTOR lines dropped (they span exactly the 34 parities of the affine-span acceptance); wires 0-16 relabelled into the `ft_check_17_1_5` frame with `wire_to_488 = [5,8,12,15,9,11,13,10,3,14,7,16,1,4,0,2,6]` (Hom stabilisers and logicals from `Quantinuum/17_1_5_Hom.json` map exactly onto ours) |
| `quantinuum_1715_parallel` | [[17,1,5]] (Hom code) | `circuits/state/quantinuum_1715_parallel.tsim` | `make_quantinuum_parallel.py`: Quantinuum's circuit up to the X_L feed-forward, then our verification (two 2-member-cat logical checks in one T sandwich; bare-ancilla weight-4 X checks A, B, D, F and Z checks B, F; 2-member-cat weight-8 X checks E, G), depth-searched. Hom-labelled copy with DETECTORs: `Quantinuum/noiseless_state_prep_parallel.clifft` |
| `front_1915_01` | [[19,1,5]] 6.6.6 | `circuits/state/front_1915_01.tsim` | `New_states_19_1_5/FRONT-01__tag-p1full_nv_pr_a0_i0_f3k_g15_w4_exact_circuit.tsim` |
| `round12_1915_s3` | [[19,1,5]] 6.6.6 | `circuits/state/round12_1915_s3.tsim` | `lift_proxy_1915.py New_states_19_1_5/round_12_searcher_3.tsim` (Clifford proxy); the same output replaces `New_states_19_1_5/round_12_searcher_3.t_state.tsim`, whose earlier line-diff conversion restored only 6 of 39 T gates |
| `researcher11_1915` | [[19,1,5]] 6.6.6 | `circuits/state/researcher11_1915.tsim` | `New_states_19_1_5/circuit_new.tsim` |
| `strict_1915` | [[19,1,5]] 6.6.6 | `circuits/state/strict_1915.tsim` | `New_states_19_1_5/circuit_new_strict.tsim` (10-06 17:50 version) |
| `search1013b_1915` | [[19,1,5]] 6.6.6 | `circuits/state/search1013b_1915.tsim` | `New_states_19_1_5/search1915-20261013b.bestfile.tsim`, its one `TPP Z0*Z9` expanded as `CX 0 9; T 9; CX 0 9` |
| `researcher199_1915_reset` | [[19,1,5]] 6.6.6 | `circuits/state/researcher199_1915_reset.tsim` | `../swarm_1915_best_export/circuit_e7760a0_reset_enforced.tsim` (same gates); the 6.6.6 circuit run on hardware. Its state numbers are in `../swarm_1915_best_export/`; only its gate run is here |
| `optimal_1915_reset` | [[19,1,5]] 6.6.6 | `circuits/state/optimal_1915_reset.tsim` | `New_states_19_1_5/optimal_circuit.tsim` (Candidate 2 in `SWARM_RESET_ISSUE.md`; same gates as `../swarm_1915_best_export/circuit.tsim`) with a reset inserted before each reuse after measurement |
| `optimal_1915_clean` | [[19,1,5]] 6.6.6 | `circuits/state/optimal_1915_clean.tsim` | the same source with its 38 `R q; M q` herald pairs removed and `R` inserted before reuse on qubits 0, 4, 6 |
| `optimal_1915_noframe` | [[19,1,5]] 6.6.6 | `circuits/state/optimal_1915_noframe.tsim` | `optimal_1915_clean` without its cancelling pair of logical-Clifford layers (95 gates) and its leftover `R 6; M 6` |
| `cult_1715` | [[17,1,5]] | `circuits/state/cult_1715.tsim` | `ft_check_cultivation_17_1_5.make_circuit('T')` |
| `cult_1715_swap` | [[17,1,5]] | `circuits/state/cult_1715_swap.tsim` | `ft_check_cultivation_17_1_5_swap.make_circuit('T')`: balanced role exchange |
| `cult_1715_cat` | [[17,1,5]] | `circuits/state/cult_1715_cat.tsim` | `ft_check_cultivation_17_1_5_cat.make_circuit('T')`: cat-state T check |
| `cult_1915` | [[19,1,5]] 6.6.6 | `circuits/state/cult_1915.tsim` | `ft_check_cultivation_19_1_5.make_circuit('T')`: 3 superdense rounds + 3 cat T checks |
| `cult_1915_balanced_rotating` | [[19,1,5]] 6.6.6 | `circuits/state/cult_1915_balanced_rotating.tsim` | `ft_check_cultivation_19_1_5_balanced_rotating.make_circuit('T')` |

The FRONT circuits are the best of the FRONT sets we tried. They contain no resets, so every qubit gets its initialisation error from the added reset.

`make_cultivation_circuits.py` exports the cultivation circuits from the repo's `ft_check_cultivation_*` modules. It drops their DETECTOR lines, because their detector set spans exactly the noiseless affine span used for acceptance here. It resolves the role-exchange SWAPs that the repo treats as ideal (VSWAP) as relabellings. The physical fold SWAP in `cult_1715`/`cult_1715_swap` is kept and noisy. [[17,1,5]] circuits are mapped from the grow/spec frame to the `ft_check_17_1_5` frame. The repo's own cultivation runs use readout error p (8e-4); here they use the same 1e-6 as every other case.

The sources are in the Color-code-T-state-verification repository, which is not included. The `New_states/` and `New_states_19_1_5/` source folders of the search circuits are not included either; their circuits ship as `circuits/state/<case>.tsim`.

The two [[19,1,5]] circuits are the "new explicit 1r1/2r2 superdense FT" circuits, as named in the repo's result metadata.

`make_1915_circuits.py` builds all four [[19,1,5]] ZLD circuits from the repo sources. It rebuilds the plain versions exactly.

In the `_swap` versions, a data qubit and an ancilla exchange roles in every superdense round, so each ancilla does half of the X-type and half of the Z-type interactions. Each SWAP is an ideal controller relabelling: the later operations are renamed, so the SWAP has no gate or idle noise. The source implementation (not included) also passed these SWAPs through without noise. With each SWAP prepared as an ideal gate, the original circuits give the same noiseless |T>_L.

As a result, the 1r1 swap version has 138 two-qubit gates and 2q depth 27, against 156 and 32 for the plain version. For 2r2 the figures are 245 and 47, against 281 and 57. The TPP expansions are exact:
- `TPP Za*Zb` becomes `CX a b; T b; CX a b`, which is exp(-iπ/8 ZZ).
- `TPP Yq` becomes `S_DAG; H; T; H; S`, which is exp(-iπ/8 Y).
- The `_DAG` forms use `T_DAG` instead of `T`.

The input circuits in `circuits/input/` are Guppy-QEC fault-tolerant |0>_L preparations. Each is accepted only when all of its measurements are 0.
- **[[17,1,5]] and Steane:** taken from `standalone_zld_steane_benchmark/ft_plus_*_guppy.tsim` (not included) with the final transversal H removed.
- **[[19,1,5]]:** taken from `guppy_qec/color_666_d5/spam.py::run_prepare_z_verified_once` (not included), using 13 ancillas mapped to qubits 19..31.

## Benchmarking a new |T>_L circuit (step by step)

This is the exact procedure used for the round 14 and researcher circuits. `New_states/` stands for the folder holding the candidate circuits. Run everything from `ZLD_benchmark/`.

1. **Check for duplicates.** `md5sum New_states/*.tsim` (and against `circuits/state/*.tsim`); identical files give identical results.
2. **Copy the circuit** into `circuits/state/<case>.tsim` with a one-line provenance header, leaving the gates untouched:
   ```bash
   { echo "# <file> from New_states/<file>"; cat New_states/<file>; } > circuits/state/<case>.tsim
   ```
   Data qubits must be 0..16 in the `ft_check_17_1_5` frame for [[17,1,5]] (0..18 for [[19,1,5]]); ancillas are any labels above that.
3. **Check for qubit reuse.** If a qubit is measured and then used again without an `R`, insert `R q` just before its first reuse (the hardware needs a reset; the noise model adds the 8e-4 init error only at an `R` or at first use). Benchmark only the version with resets.
4. **Register the case** with the same entry in four places:
   - `CASES` in `state.py` and in `gate.py`: `"<case>": ("1715", "state/<case>.tsim"),`
   - `ORDER` in `summarize.py`.
   - the code's group in `GROUPS` in `plot_results.py`: `("<label>", "<case>", "<marker>")`.
5. **Noiseless check** (must give accepted = shots and 0 failures):
   ```bash
   $PY state.py <case> --p 0 --shots 100000 --seed 1 --workers 16
   ```
6. **Production runs** (the seeds below are the ones used for every circuit added in Oct 2026; run them one case at a time, since each uses ~90 cores):
   ```bash
   $PY gate.py  <case> --shots 1000000  --schedule sequential --seed 20262203 --out results/gate/gate_<case>_sequential_N1000000_seed20262203.json
   $PY state.py <case> --shots 64000000 --seed 20262201 --out results/state/<case>_allinit_N64000000_seed20262201.json
   ```
   A gate run takes about 2–3 minutes and a state run about 10 minutes. Only the `sequential` gate schedule is used for these circuits.
7. **Tables and figure:**
   ```bash
   $PY summarize.py   # Lambda is relative to Steane under the same condition
   python plot_results.py   # writes plots/infidelity.{pdf,png}
   ```
   The plot's gate panel uses only `sequential` runs (`GATE_SCHEDULE`). Circuits without an entry in `CLIFFORD_PROXY` get no proxy point.

## Noise model (p = 8e-4)

| Location | Channel |
|---|---|
| every 2-qubit gate (CX, CZ, SWAP) | DEPOLARIZE2(p) |
| every 1-qubit gate (H, S, S_DAG, T, T_DAG, X, ...) | DEPOLARIZE1(2.5e-5) |
| reset R | X_ERROR(8e-4) |
| measurement | readout flip 1.25e-3 · p = 1e-6 |
| idle | Z_ERROR(1.89e-4 per idle layer), dephasing only |
| rec-controlled Pauli feedback | noiseless |

`common.noisy` calls `noise_model.add_noise_fast`, the same function the repo's `ft_check_17_1_5.helios_prep` uses.

Scheduling is ASAP with postponement. Each gate is first placed as early as possible. Then resets, single-qubit gates and other gates that have slack are pushed as late as possible, just before the next operation that needs them. Qubits become live at their first operation.

By default `state.py` prepends a reset on every qubit whose first operation is not a reset. This means every qubit carries initialisation error, and no reset is counted twice. Because of the postponement, the added reset sits just before the qubit's first use, so it adds almost no idle time. `--as-built` turns the extra resets off.

## Method

### Explicit faults

The noise is never sampled inside the simulator. `fault_sites` splits the noisy circuit into an ideal template and a list of independent fault sites.

For each batch, `sample_configurations` draws which shots get which Pauli fault at each site:
- DEPOLARIZE1: X, Y or Z with p/3 each.
- DEPOLARIZE2: each of the 15 non-identity Paulis with p/15.
- X_ERROR and Z_ERROR: the listed probability.
- Readout flip: inserted as X before and after the M, so any feedback sees the flipped bit.

Shots with the same fault configuration are grouped and simulated together.

### State (`state.py`)

1. Run the noisy preparation.
2. **Accept** if the measurement record lies in the noiseless affine span of all preparation measurements. This is the repo's `_ft_ok` rule.
3. Apply the ideal inverse encoder DEC and measure the syndrome qubits `code.anc`.
4. Apply the **LUT correction** X/Z on the logical qubit `code.enc`, chosen from that ideal syndrome.
5. Read out with T_DAG; H; M. An outcome of 0 means ideal |T>_L.

**Infidelity** is failures divided by accepted shots. **Discard** is 1 minus accepted shots divided by all shots.

T gates make the readout outcome random, so the correction cannot be applied after sampling. Instead, every fault configuration is simulated four times with the same seed, once per correction I, X, Z, XZ. Each shot is scored on the copy whose correction matches its own decoded syndrome.

Sometimes the copies' measurement records disagree, because the simulator consumed its random numbers differently. In that case a fallback scores, from each copy, only the shots whose own decoded correction equals that copy's correction. This is unbiased, and it is used for well under 1% of shots.

The 95% intervals are Clopper-Pearson.

### Gate (`gate.py`): single T by teleportation, x1

Block A is the input and block B is the resource, each with n data qubits. Scratch ancillas start at qubit 2n and are shared by both preparations.

```
native FT |+>_L on A ; ZLD |T>_L on B           (noisy; the resource is reset everywhere first)
TICK ; transversal CX(B -> A)                    (noisy)
measure A in Z (noisy readout) ; decode logical Z with the code's LUT -> m
if m = 1 : transversal X, then logical S on B    (noisy)
ideal DEC on B ; LUT correction ; T_DAG ; H ; M  (0 = T|+>_L, the gate succeeded)
```

- **Native |+>_L input:** the Guppy |0>_L preparation is conjugated by H on every qubit, H^n C H^n. Resets become R;H and measurements become H;M, CX directions are reversed, and adjacent H gates cancel. The input therefore *starts* in |+>, with no transversal H layer in front of the teleportation.
- **Logical S:** S on every qubit, except S_DAG on qubit 8 for [[19,1,5]] and S_DAG on all qubits for Steane. All three patterns were checked to be exact, with zero residual syndrome.
- **Discard:** a shot is discarded if the input or the resource flags fail the affine-span test.
- **Scoring:** every fault configuration is simulated as 8 same-seed copies (2 branches × 4 corrections). Each copy keeps only the shots whose own decoded branch and correction match it.
- **Waiting input:** by default the input and resource share scratch ancillas, so the resource preparation waits for the input's ancillas. Meanwhile the input waits while the resource is prepared. While waiting it is in |+>_L, where Z idling is harmful, and the transversal CX copies those Z errors onto the output. `--schedule` changes when the two preparations run; see the results below.
- **Old input, for comparison only:** `--input zero_then_h` reproduces the old benchmark input, a |0>_L preparation followed by a transversal H. The scheduler postpones that H until just before the teleportation, so the input waits as |0>_L and is immune to Z idling. That makes the result optimistic: for [[17,1,5]] 1r1 it gives 1.5e-5 instead of 2.5e-4, and for Steane 1.35e-4 instead of 1.21e-3.

## Results (p = 8e-4; output of `summarize.py`)

Λ = (Steane error under the same condition) / (case error). For example, the state Λ is 3.617e-5 (both Steane seeds pooled, as in `figure_data/t_simulation_results.json` and the paper) divided by the case infidelity. The tables below are selected rows of the `summarize.py` output, which also lists every other case in `results/state/` and `results/gate/`.

### State, initialisation error on every qubit

| Case | Shots | Accepted | Failures | Infidelity | 95% CI | Discard | Λ |
|---|---:|---:|---:|---:|---|---:|---:|
| steane | 40M (2 seeds) | 38,509,371 | 1,393 | 3.617e-5 | [3.43, 3.81]e-5 | 3.73% | 1 |
| zld_1715_1r1 | 64M | 49,735,657 | 256 | 5.147e-6 | [4.54, 5.82]e-6 | 22.29% | 7.0 |
| zld_1715_2r2 | 20M | 12,229,710 | 15 | 1.227e-6 | [0.69, 2.02]e-6 | 38.85% | 29.5 |
| zld_1915_1r1 | 40M (2 seeds) | 31,462,719 | 148 | 4.704e-6 | [3.98, 5.53]e-6 | 21.34% | 7.7 |
| zld_1915_2r2 | 40M (2 seeds) | 26,033,026 | 9 | 3.457e-7 | [1.58, 6.56]e-7 | 34.92% | 104.6 |
| zld_1915_1r1_swap | 20M | 16,224,022 | 73 | 4.500e-6 | [3.53, 5.66]e-6 | 18.88% | 8.0 |
| zld_1915_2r2_swap | 100M (2 seeds) | 68,977,691 | 15 | 2.175e-7 | [1.22, 3.59]e-7 | 31.02% | 166.3 |
| front_1715_02 | 64M | 49,958,628 | 136 | 2.722e-6 | [2.28, 3.22]e-6 | 21.94% | 13.3 |
| front_1715_09 | 64M | 48,917,942 | 86 | 1.758e-6 | [1.41, 2.17]e-6 | 23.57% | 20.6 |
| front_1915_01 | 20M | 14,425,381 | 49 | 3.397e-6 | [2.51, 4.49]e-6 | 27.87% | 10.6 |
| cult_1715 | 20M | 12,931,758 | 45 | 3.480e-6 | [2.54, 4.66]e-6 | 35.34% | 10.4 |
| cult_1715_swap | 20M | 13,277,865 | 28 | 2.109e-6 | [1.40, 3.05]e-6 | 33.61% | 17.2 |
| cult_1715_cat | 20M | 14,012,070 | 60 | 4.282e-6 | [3.27, 5.51]e-6 | 29.94% | 8.4 |
| cult_1915 | 20M | 9,590,222 | 211 | 2.200e-5 | [1.91, 2.52]e-5 | 52.05% | 1.6 |
| cult_1915_balanced_rotating | 100M (2 seeds) | 52,599,868 | 28 | 5.323e-7 | [3.54, 7.69]e-7 | 47.40% | 68.0 |

Runs with only the circuit's own resets (`--as-built`):

| Case | Infidelity | Discard |
|---|---:|---:|
| steane | 2.913e-5 | 3.19% |
| zld_1715_1r1 | 4.599e-6 | 21.17% |

The Steane state run with seed 20260931 used `round_3_searcher_1.tsim`. That is `circuits/state/steane.tsim` without its `R 7 8 9 10 11` line, so the two are identical once every qubit is reset.

### Gate: single T, x1, native |+>_L input

| Case | Shots | Accepted | Failures | Gate error | 95% CI | Discard | Λ |
|---|---:|---:|---:|---:|---|---:|---:|
| steane | 2M | 1,909,561 | 2,316 | 1.213e-3 | [1.16, 1.26]e-3 | 4.52% | 1 |
| zld_1715_1r1 | 360k | 263,373 | 66 | 2.506e-4 | [1.94, 3.19]e-4 | 26.84% | 4.8 |
| zld_1715_2r2 | 180k | 102,935 | 123 | 1.195e-3 | [0.99, 1.43]e-3 | 42.81% | 1.0 |
| zld_1915_1r1 | 180k | 130,242 | 20 | 1.540e-4 | [0.94, 2.38]e-4 | 27.64% | 7.9 |
| zld_1915_2r2 | 1.19M (3 seeds) | 711,641 | 556 | 7.813e-4 | [7.18, 8.49]e-4 | 40.20% | 1.6 |
| zld_1915_1r1_swap | 1M | 736,489 | 267 | 3.621e-4 | [3.20, 4.08]e-4 | 26.35% | 3.3 |
| zld_1915_2r2_swap | 1M | 635,519 | 347 | 5.460e-4 | [4.90, 6.07]e-4 | 36.45% | 2.2 |
| front_1715_02 | 1M | 719,456 | 242 | 3.364e-4 | [2.95, 3.82]e-4 | 28.05% | 3.6 |
| front_1715_09 | 1M | 702,056 | 196 | 2.792e-4 | [2.41, 3.21]e-4 | 29.79% | 4.3 |
| front_1915_01 | 1M | 659,810 | 509 | 7.714e-4 | [7.06, 8.41]e-4 | 34.02% | 1.6 |
| cult_1715_swap | 1M | 622,528 | 513 | 8.241e-4 | [7.54, 8.99]e-4 | 37.75% | 1.5 |
| cult_1915_balanced_rotating | 1M | 480,835 | 1,098 | 2.284e-3 | [2.15, 2.42]e-3 | 51.92% | 0.53 |

#### `--schedule`: when the input and resource are prepared

| Schedule | Ancillas | Timing | How the noise is applied |
|---|---|---|---|
| `shared_ancillas` (default) | shared | both start at t = 0; resource steps on shared ancillas wait for the input's | joint `noisy()` |
| `parallel` | separate | both start at t = 0 | joint `noisy()` |
| `sequential` | shared | the \|T>_L preparation starts only after the \|+>_L preparation is done | each preparation noised on its own; the finished \|+>_L gets `Z_ERROR(depth(resource) × 1.89e-4)` while it waits |
| `aligned` | separate | the shorter preparation starts late so both finish together | each preparation noised on its own, with no waiting |

`common.depth` reproduces the noise model's layer count: 41, 49 and 81 for zld_1715_1r1, zld_1915_1r1 and zld_1915_2r2 with initialisation resets. Λ is still relative to the shared-ancilla Steane gate.

| Case | Schedule | Qubits | Input idle-Z | Shots | Accepted | Failures | Gate error | 95% CI | Discard | Λ |
|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|
| zld_1715_1r1 | shared_ancillas | 52 | 0.138 | 360k | 263,373 | 66 | 2.506e-4 | [1.94, 3.19]e-4 | 26.84% | 4.8 |
| zld_1715_1r1 | parallel | 61 | 0.106 | 1M | 727,315 | 122 | 1.677e-4 | [1.39, 2.00]e-4 | 27.27% | 7.2 |
| zld_1915_1r1_swap | shared_ancillas | 56 | 0.192 | 1M | 736,489 | 267 | 3.621e-4 | [3.20, 4.08]e-4 | 26.35% | 3.3 |
| zld_1915_1r1_swap | sequential | 56 | 0.196 | 1M | 741,425 | 259 | 3.491e-4 | [3.08, 3.94]e-4 | 25.86% | 3.5 |
| zld_1915_1r1_swap | parallel | 69 | 0.127 | 1M | 741,127 | 89 | 1.201e-4 | [0.96, 1.48]e-4 | 25.89% | 10.1 |
| zld_1915_1r1_swap | aligned | 69 | 0.038 | 1M | 741,665 | 7 | 9.437e-6 | [0.38, 1.94]e-5 | 25.83% | 128 |

Reading the results:
- **State:** among these cases zld_1915_2r2_swap gives the best |T>_L, at Λ ≈ 166 with 31.0% discard.
- **Gate:** the order changes. The input waits idle in |+>_L while the resource is prepared, picking up Z dephasing:

  | Case | Expected Z errors on the input while waiting |
  |---|---:|
  | steane | 0.04 |
  | 1r1 resources | about 0.14 |
  | 2r2 resources | about 0.25 |

  Those errors dominate the gate error, so the 1r1 resources give the best gates.
- **Steane breakdown:** removing only the input's idle Z lowers the Steane gate error from 1.21e-3 to 1.22e-4. Preparing the resource first, so the input is made just in time, gives 3.59e-4.

Provenance:
- **State JSONs:** the files with a `source` field (Steane, the ZLD, FRONT and cultivation cases) were produced by an earlier script, `evaluate_front_1715.py` (not included), and the field names its output file. `state.py` is the same algorithm in consolidated form.
- **Gate JSONs:** the three `seed 7/9` runs (zld_1715_1r1, zld_1715_2r2, zld_1915_1r1) were produced by `gate.py`. They reproduce the original `single_t_x1.py` runs (not included) exactly with the same seeds (66, 123 and 20 failures). The Steane and zld_1915_2r2 gate files come from `single_t_x1.py`, which is the same algorithm. The three FRONT gate runs were produced by `gate.py`, and so were the two `_swap` state and gate runs.

### New [[17,1,5]] circuits (Oct 2026): state and sequential gate

State: 64M shots, initialisation error on every qubit. Gate: single T, native |+>_L input, `sequential` schedule, 1M shots. Λ is relative to Steane under the same condition (state 3.617e-5 pooled over 2 seeds; sequential gate 1.298e-3). Branch cover 09 is included for reference.

| Case | Qubits | CX | M | 2q depth | State 1−F | 95% CI | State discard | State Λ | Gate error | 95% CI | Gate discard | Gate Λ |
|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---|---:|---:|
| `front_1715_09` | 59 | 182 | 42 | 31 | 1.758e-6 | [1.41, 2.17]e-6 | 23.57% | 20.6 | 3.547e-4 | [3.12, 4.01]e-4 | 28.40% | 3.7 |
| `round14_1715_s2` | 47 | 154 | 30 | 25 | 1.313e-6 | [1.02, 1.66]e-6 | 19.06% | 27.6 | 2.280e-4 | [1.95, 2.65]e-4 | 24.12% | 5.7 |
| `round14_1715_s5` | 59 | 180 | 42 | 29 | 1.889e-6 | [1.52, 2.31]e-6 | 23.06% | 19.2 | 2.941e-4 | [2.56, 3.36]e-4 | 27.91% | 4.4 |
| `researcher10_1715` | 51 | 179 | 34 | 24 | 7.784e-7 | [5.56, 10.6]e-7 | 19.70% | 46.5 | 1.994e-4 | [1.69, 2.34]e-4 | 24.77% | 6.5 |
| `researcher21_1715` | 45 | 159 | 28 | 22 | 8.492e-7 | [6.19, 11.4]e-7 | 17.20% | 42.6 | 1.907e-4 | [1.61, 2.24]e-4 | 22.39% | 6.8 |
| `researcher48_1715_reset` | 40 | 155 | 26 | 21 | 8.774e-7 | [6.45, 11.7]e-7 | 16.30% | 41.2 | 1.937e-4 | [1.64, 2.27]e-4 | 21.53% | 6.7 |
| `researcher104_1715_reset` | 36 | 145 | 23 | 23 | 9.593e-7 | [7.16, 12.6]e-7 | 15.30% | 37.7 | 2.041e-4 | [1.74, 2.38]e-4 | 20.63% | 6.4 |
| `researcher113_1715_reset` | 36 | 143 | 23 | 21 | 9.530e-7 | [7.12, 12.5]e-7 | 14.75% | 38.0 | 1.714e-4 | [1.44, 2.03]e-4 | 20.09% | 7.6 |
| `quantinuum_1715` | 55 | 165 (+15 feed-forward) | 38 | 47 | 8.612e-6 | [7.81, 9.48]e-6 | 24.16% | 4.2 | 1.049e-3 | [0.975, 1.13]e-3 | 28.87% | 1.2 |
| `quantinuum_1715_parallel` | 46 | 162 (+15 feed-forward) | 29 | 28 | 7.639e-6 | [6.90, 8.43]e-6 | 19.20% | 4.7 | 3.114e-4 | [2.73, 3.54]e-4 | 24.21% | 4.2 |

The gate's input discard is 6.23% for every case; the rest is the resource's own discard, which matches the state discard.

[[19,1,5]] `round12_1915_s3` (same protocol; baseline `zld_1915_1r1_swap` for reference):

| Case | 2q depth | Full depth | State 1−F | 95% CI | State discard | State Λ | Gate error | 95% CI | Gate discard | Gate Λ |
|---|---:|---:|---:|---|---:|---:|---:|---|---:|---:|
| `zld_1915_1r1_swap` | 27 | 44 | 4.500e-6 | [3.53, 5.66]e-6 | 18.88% | 8.0 | 3.491e-4 | [3.08, 3.94]e-4 | 25.86% | 3.7 |
| `round12_1915_s3` | 22 | 34 | 3.946e-6 | [3.43, 4.51]e-6 | 15.66% | 9.2 | 2.024e-4 | [1.72, 2.37]e-4 | 22.91% | 6.4 |
| `researcher11_1915` | 22 | 33 | 4.216e-6 | [3.69, 4.79]e-6 | 13.27% | 8.6 | 1.779e-4 | [1.50, 2.10]e-4 | 20.75% | 7.3 |
| `strict_1915` | 23 | 32 | 7.133e-7 | [5.07, 9.75]e-7 | 14.57% | 50.7 | 1.487e-4 | [1.23, 1.78]e-4 | 21.97% | 8.7 |

`researcher11_1915` is `New_states_19_1_5/circuit_new.tsim` (swarm 1915 run 3, researcher-11): round12_1915_s3 with the flag on qubit 16 removed, a 22-CX encoder, and only Z_aZ_b read out on ancilla pairs (19,20), (25,26), (27,28), (29,30) (112 CX, 20 M).

`strict_1915` is `New_states_19_1_5/circuit_new_strict.tsim` (10-06 17:50 version; 129 CX, 19 CZ, 20 M): a commuting-swap reordering annealed to minimise fault pairs in which one Clifford-tail fault forges the verification signature of an upstream error, which is then accepted and miscorrected by the lookup decoder.

Structure notes:
- **round14_1715_s2** is `front_1715_09` with 12 ancillas removed: 7 mid-encoder checks (23, 24, 25, 30, 32, 37, 39), the data couplings of 28, and 5 duplicate final-check readouts (44, 45, 53, 55, 58). The encoder, the 35 T gates and the main final check are unchanged. Like 09, its final check covers all 8 X-type stabilizer generators but only 6 of the 8 Z-type ones; nobody has run a fault-by-fault distance-5 check of this.
- **researcher10_1715** adds a second logical-H check to s2: two independent 3-qubit cats, {17, 18, 19} and {60, 61, 62}, both acting inside the same T_DAG…T sandwich on each data qubit, so the T count stays 35.
- **researcher21_1715** and **researcher48_1715_reset** refine researcher 10 (2-member cats, redundant X-checks removed, single-ancilla weight-4 gadgets, idle-minimising reorder); see the comment headers of their circuit files. The baseline figures in those headers (LER 7.7e-7, p_acc 0.803) match `researcher10_1715` here, so their evaluator agrees with this benchmark.

## Validation

- **No hidden noise.** For every circuit used, every noise channel is converted into explicit fault sites, so no native noise is left in the simulated circuit. The site probabilities sum exactly to the noisy circuit's.
- **Fault sampling is correct.** Simulated hit rates match within ±1.3σ, and the Pauli choices are uniform (χ² p = 0.33 and 0.20).
- **Readout flips are equivalent.** The X;M;X flip gives the same outcome distribution as the simulator's own noisy measurement.
- **Acceptance reference is complete.** The noiseless reference from 2,000 samples spans the same space as one from 50,000 samples.
- **Independent cross-check.** A Clifford proxy of zld_1715_1r1 at p = 4e-3 was scored two ways:

  | Method | Failures | Accepted | Error | Discard |
  |---|---:|---:|---:|---:|
  | This code | 364 | 1,138,092 | 3.198e-4 | 71.55% |
  | Simulator's own noise sampling | 727 | 2,278,636 | 3.191e-4 | 71.52% |

- **Noiseless checks.** Every case, state and gate, gives 100% acceptance and 0 failures with the noise off. A deliberately wrong logical S (S_DAG instead of S) makes about 50% of the gate shots fail, as it should.
- **Native |+>_L inputs are correct.** For all three codes they are exact H-conjugates of the Guppy circuits, with clean flags and syndrome.
- **Native |+>_L inputs are fault-tolerant.** Every single fault at every real noise site was tried. None that passes the input's checks causes a logical error.
- **The [[19,1,5]] Guppy parse is exact.** It matches the Guppy source `spam.py` line by line: 25 H, 76 CX, 13 measurements.
- **The circuits match their sources.** All four ZLD circuits regenerate from their repo sources with identical gates. The TPP expansions were checked against the exact unitaries.

## Notes

- `codes/ft_check_19_1_5.py` and the repo's `ft_check_19_1_5_2r2.py` (not included) embed an older PREP_TSIM. It assigns data qubits to ancillas differently from the circuits used here.
- Old [[19,1,5]] numbers (for example 2.9e-5 at 38% discard) came from the repo's older `ft_check_19_1_5.helios_prep` noise model and a first-shot-of-8 scoring rule. That model uses depolarising idle noise of p/10 per step and 1-qubit noise of p/100. It is not used here.
- Magic State Labs [[19,1,5]] is not included. Its published 3.709e-6 at 34.10% discard uses its own noise model and acceptance rule.
- Some counts are small: 9 failures for zld_1915_2r2 state, 15 for zld_1715_2r2 state, and 20 for zld_1915_1r1 gate. Their Λ values carry wide intervals.

---

## Single logical T gate, sequential schedule: input first, then T state

This document describes one setting of the gate benchmark: `gate.py --schedule sequential`.

- The |+>_L input is prepared first.
- The |T>_L resource preparation starts only after the input is finished.
- While the resource is being prepared, the finished input idles in |+>_L.
- Then the T gate is applied to the input by teleportation, x1.

It covers the whole pipeline, every circuit that goes into it, the noise, the scoring, and how to run it. The general benchmark, including the state results and the other schedules, is described in the sections above.

### 1. What is simulated

One logical T gate is applied to a logical |+> by gate teleportation. The result is compared against the ideal T|+>_L.

```
layer:  1 ... d_in       | d_in+1 ... d_in+d_res              | +1          | +1          | +2 (only if m = 1)
A:      native |+>_L     | waits in |+>_L                      | CX target   | M, Z basis  |
        (FT, checked)    | Z_ERROR(d_res * 1.89e-4) per qubit  |             | -> m        |
B:      not started      | |T>_L preparation (checked)         | CX control  |             | X^n ; S^n (logical S X)
scratch: input ancillas  | the resource reuses the same labels |             |             |
```

- **Block A** is the input. It holds the fault-tolerant native |+>_L, built from the Guppy |0>_L preparation (Section 5.1).
- **Block B** is the resource. It holds one of the 12 |T>_L preparation circuits (Section 5.3).
- **Timing:** the |T>_L preparation starts only after the |+>_L preparation has finished. A therefore waits for all d_res layers of the resource preparation, where d_res is the resource's depth.
- **Teleportation:** a transversal CX(B → A), then a Z-basis measurement of A, then a decode of logical Z to get m. If m = 1, logical S X is applied to B.
- **Check:** B should then be T|+>_L. It is checked with an ideal inverse encoder, a LUT correction, and a T_DAG, H, M readout.

### 2. Pipeline, step by step

Everything below happens inside [gate.py](gate.py) (`Protocol`, `task`, `main`), using the helpers in [common.py](common.py).

1. **Input circuit.**
   - `read_circuit("circuits/input/zero_<code>_guppy.tsim")` reads the Guppy FT |0>_L.
   - `x_basis_version()` conjugates it with H on every qubit, H^n C H^n:
     - `R` becomes `R; H`.
     - `M` becomes `H; M`.
     - `CX a b` becomes `CX b a`.
     - Adjacent H pairs cancel.
   - The result starts in |+> and has no transversal H layer.
   - `move(plus, n, 0, 2n)` puts the data on qubits 0..n-1 and the ancillas on 2n, 2n+1, ...
2. **Resource circuit.**
   - `read_circuit("circuits/state/<case>.tsim")`, then `move(…, n, n, 2n)` puts the data on n..2n-1 and the ancillas from 2n. These are the same labels the input's ancillas used, because the input is finished by then.
   - `reset_unreset()` prepends `R` on every qubit whose first operation is not a reset. Every qubit therefore carries initialisation error, as in the state benchmark.
3. **Teleportation layer:** `CX n+q q` for q = 0..n-1, meaning control B, target A.
4. **Noise for the sequential schedule** (`Protocol.__init__`):
   ```
   noisy(input)                                  # A + input ancillas, scheduled on their own
   Z_ERROR(depth(resource) * 1.89e-4) on A[0..n-1]  # A waits in |+>_L while B is prepared
   noisy(resource)                               # B + resource ancillas, scheduled on their own
   noisy(teleport)                               # one layer of n CX
   X_ERROR(1e-6) A[q] ; M A[q]   for each q      # readout of A
   ```
   - `noisy()` is the repo's `noise_model.add_noise_fast`.
   - `depth()` counts ASAP layers in the same way as the noise model (Section 4).
5. **Explicit faults.**
   - `fault_sites()` splits the noisy text into an ideal template and a list of independent fault sites.
   - The feed-forward `X^n ; S^n` (with S_DAG on the qubits listed in Section 5.2) is noised separately and has its own sites.
   - `sample_configurations()` draws, for a batch of shots, which shots get which Pauli at which site. Shots with the same configuration are simulated together.
6. **Eight same-seed copies per configuration** (`assemble`, `evaluate`), one for each branch m ∈ {0, 1} and each correction ∈ {I, X, Z, XZ}:
   ```
   template with faults
   [m = 1 copies only] feed-forward with faults
   ideal DEC on B ; X/Z correction on B[enc] ; T_DAG B[enc] ; H B[enc] ; M B[enc] ; M B[anc...]
   ```
7. **Scoring each shot.**
   - **Acceptance:** all input and resource measurements, `nflags` = input flags + resource flags, must lie in the noiseless affine span. That span is computed from 2,000 noiseless samples of `input + resource` (`reference_flags`, `accepted_rows`).
   - **Branch:** m is the LUT-decoded logical Z of A's n readout bits (`branch_of`).
   - **Correction:** the LUT correction chosen from B's ideal syndrome (`decode_table`).
   - **Which copy scores the shot:** a shot is scored on the copy whose (branch, correction) equals its own decoded (m, correction).
   - **Failure:** the last readout bit is 1, i.e. B ≠ T|+>_L.
   - **Why it is unbiased:** every copy scores only shots that are self-consistent within that copy, so the estimate is unbiased even when the simulator draws random numbers differently between copies.
8. **Output.**
   - **gate error** = failures / scored shots, with a Clopper-Pearson 95% interval.
   - **discard** = 1 − accepted / shots.
   - **input discard** and **resource discard** are the same acceptance test applied only to the input's flags or only to the resource's flags, using the same shots.

### 3. Qubit layout

| Code | n | A (input data) | B (resource data) | Input ancillas | Resource ancillas | Distinct labels in the gate |
|---|---:|---|---|---|---|---:|
| Steane [[7,1,3]] | 7 | 0–6 | 7–13 | 14 | 14–18 | 19 |
| [[17,1,5]] | 17 | 0–16 | 17–33 | 34–42 | 34–(33+anc) | 2n + max(9, anc) |
| [[19,1,5]] 6.6.6 | 19 | 0–18 | 19–37 | 38–50 | 38–(37+anc) | 2n + max(13, anc) |

`move()` maps a data qubit q to `offset + q` and any other qubit q ≥ n to `2n + (q − n)`. Section 5.5 lists the per-case totals.

### 4. Noise model (p = 8e-4)

| Location | Channel | Per-site probability |
|---|---|---|
| every 2-qubit gate (CX, CZ, SWAP) | DEPOLARIZE2(p) | 8e-4 |
| every 1-qubit gate (H, S, S_DAG, SQRT_X, T, T_DAG, X, …) | DEPOLARIZE1 | 2.5e-5 |
| reset R | X_ERROR | 8e-4 |
| measurement | readout flip (X before and after M) | 1.25e-3 · p = 1e-6 |
| idle, per layer | Z_ERROR (dephasing only) | 1.89e-4 |
| A waiting for B (sequential only) | Z_ERROR, one lumped channel per A qubit | d_res · 1.89e-4 |
| feed-forward X^n ; S^n | DEPOLARIZE1 | 2.5e-5 |

Each `noisy()` call schedules its own circuit as ASAP with postponement:
- Every gate, reset or measurement is one layer.
- Resets and gates with slack are moved as late as possible.
- A qubit is live from its first operation to the end of that call's circuit.

So in the sequential schedule:
- **Input:** the input's own idling is included in `noisy(input)`. Its data idle until the input's last check is done.
- **Resource:** the resource is noised exactly as in the state benchmark (same circuit, same call). Its discard therefore matches the state discard, as checked in Section 8.
- **The wait:** the input's waiting for the resource is one `Z_ERROR(d_res · 1.89e-4)` on each A data qubit.
  - Doing the wait as d_res separate layers would give (1 − (1 − 2·1.89e-4)^d_res)/2.
  - The lumped linear value is slightly higher, by at most 1.8% relative (at d_res = 97). It is therefore slightly pessimistic.
  - The input ancillas are already measured and play no part in the wait.
- **What is not modelled as idle time:**
  - B waiting while A is measured and m is decoded.
  - The classical latency before the feed-forward.

### 5. Circuits

#### 5.1 Input: native fault-tolerant |+>_L (block A)

| Code | Source of the |0>_L circuit (not included) | Qubits (data + anc) | R | H | CX | M (flags) | 2q depth | Depth d_in |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Steane | `standalone_zld_steane_benchmark/ft_plus_steane_guppy.tsim`, final transversal H removed | 8 (7 + 1) | 8 | 6 | 11 | 1 | 5 | 9 |
| [[17,1,5]] | `standalone_zld_steane_benchmark/ft_plus_17_1_5_guppy.tsim`, final transversal H removed | 26 (17 + 9) | 26 | 19 | 53 | 9 | 13 | 17 |
| [[19,1,5]] | `guppy_qec/color_666_d5/spam.py::run_prepare_z_verified_once`, ancilla i → 19 + i | 32 (19 + 13) | 32 | 20 | 76 | 13 | 15 | 19 |

Expected number of faults per shot, i.e. the sum of the site probabilities:

| Code | 2q | 1q | Init | Idle | Readout | Total |
|---|---:|---:|---:|---:|---:|---:|
| Steane | 0.0088 | 0.0002 | 0.0064 | 0.0051 | 1e-6 | 0.020 |
| [[17,1,5]] | 0.0424 | 0.0005 | 0.0208 | 0.0423 | 9e-6 | 0.106 |
| [[19,1,5]] | 0.0608 | 0.0005 | 0.0256 | 0.0541 | 1.3e-5 | 0.141 |

Every flag is deterministic in the noiseless circuit.
- **Fault tolerance:** every single fault at every noise site was tried, and none that passes the checks causes a logical error.
- **Correctness:** each circuit is the exact H-conjugate of its Guppy source.

The listings below are in the circuit's own labels (data 0..n−1, ancillas from n). In the gate they are moved with `move(…, n, 0, 2n)`. Consecutive identical operations are joined on one line; CX targets are read in pairs.

<details><summary>Steane native |+>_L (20 operations)</summary>

```
R 0 1 2 3 4 5 6 7
H 0
CX 0 1
H 5
CX 5 3
H 6
CX 6 2
H 4
CX 4 1 0 2 6 3 5 1 4 6
H 7
CX 7 0 7 5 7 6
H 7
M 7
```
</details>

<details><summary>[[17,1,5]] native |+>_L (83 operations)</summary>

```
R 0 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20 21 22 23 24 25
H 23
CX 23 17
H 18
CX 18 20
H 19
CX 19 21
H 11
CX 11 8
H 3
CX 3 12
H 7
CX 7 14
H 6
CX 6 16
H 10
CX 10 13
H 9
CX 9 12 11 4
H 15
CX 15 3
H 0
CX 0 16 14 2
H 24
CX 24 0 7 12 11 5 3 6
H 1
CX 1 9 4 13 10 15 16 2 5 25 4 25
H 22
CX 22 12 24 15 18 3 19 10 13 17 6 14 0 7 9 11 22 1 15 8 12 5 24 3 18 7 16 17 1 4 19 8 18 16
H 22
M 22
H 24
M 24
CX 19 5 1 17 19 1 14 17 18 14 15 17 18 20 0 17
H 18
M 18
CX 11 17
M 20
CX 19 11 12 17 23 17 19 21
M 17
H 19
M 19 21
H 23
M 23 25
```
</details>

<details><summary>[[19,1,5]] native |+>_L (110 operations)</summary>

```
R 0 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20 21 22 23 24 25 26 27 28 29 30 31
H 24
CX 24 27
H 23
CX 23 28
H 22
CX 22 29
H 25
CX 25 30
H 8
CX 8 11
H 10
CX 10 4
H 13
CX 13 12
H 14
CX 14 16
H 2
CX 2 1
H 3
CX 3 0
H 18
CX 18 7
H 17
CX 17 8
H 9
CX 9 10
H 15
CX 15 4 7 16 3 5 18 0 13 11
H 26
CX 26 17 8 19 16 20 10 6 15 12 2 3 4 1 26 11 14 17 24 2 7 19 8 9 15 21 13 6 23 14 17 18 22 15 5 19 11 7 3 21 8 0
H 26
M 26
CX 8 31 22 18 23 3 7 20 1 5 6 21 0 4 24 18 25 3 22 6 23 7 13 20 0 19 24 31 24 4 25 1 8 20 9 13
M 19
CX 25 0 22 9 17 20 8 21 25 9 22 17 5 21
M 20
CX 22 29 23 17 13 21
H 22
M 22
CX 24 17 23 5 25 13
M 21
CX 24 27 23 28 25 30 24 8
H 23
M 23
H 25
M 25
CX 8 31 24 5
H 24
M 24 27 28 29 30 31
```
</details>

#### 5.2 Teleportation, readout, feed-forward and final check

| Code | Teleport (noisy) | Readout of A | Feed-forward if m = 1 (noisy) | Logical S pattern | Final check on B (ideal) |
|---|---|---|---|---|---|
| Steane | `CX 7+q q`, q = 0..6 | `X_ERROR(1e-6) q ; M q` | `X` on 7..13, then `S_DAG` on 7..13 | S_DAG on all 7 | DEC (11 CX, 3 H); enc = 0; syndrome qubits 1..6 |
| [[17,1,5]] | `CX 17+q q`, q = 0..16 | same, 17 qubits | `X` on 17..33, then `S` on 17..33 | S on all 17 | DEC (25 CX, 8 H); enc = 0; syndrome qubits 1..16 |
| [[19,1,5]] | `CX 19+q q`, q = 0..18 | same, 19 qubits | `X` on 19..37, then `S` on 19..37, except `S_DAG` on 27 (= B[8]) | S on all, S_DAG on qubit 8 | DEC (30 CX, 9 H); enc = 3; syndrome qubits = the other 18 |

- **Decoding the branch m:** A's n readout bits give the code's syndrome, using the parity checks of [codes/ft_check_17_1_5.py](codes/ft_check_17_1_5.py), [codes/ft_check_19_1_5.py](codes/ft_check_19_1_5.py) and [codes/ft_check_steane.py](codes/ft_check_steane.py). m is the parity on the logical support, XOR the LUT flip for that syndrome.
- **Parity checks and logical supports:**

  | Code | Checks (weights) | Logical support |
  |---|---|---|
  | Steane | 3 (4, 4, 4) | {0, 1, 2} |
  | [[17,1,5]] | 8 (seven of weight 4, one of weight 8) | {0, 1, 2, 4, 6} |
  | [[19,1,5]] | 9 (six of weight 4, three of weight 6) | {0, 1, 3, 6, 10} |

- **Final check:** B is passed through the ideal inverse encoder DEC, and the syndrome qubits are measured. The code's LUT gives an (X, Z) correction on `enc`. A success is a readout of 0 after `T_DAG; H; M` on `enc`.
- **Exactness:** the three logical-S patterns are exact, with zero residual syndrome. A deliberately wrong S makes about 50% of the shots fail.

#### 5.3 Resource circuits (block B)

All counts are after `reset_unreset`, so R includes the added initialisation resets.
- **Labels:** the number of distinct qubits.
- **Peak live:** the most qubits alive at once. A qubit counts as alive from its first non-reset operation until a measurement that is followed by a reset or by nothing.
- **Depth d_res:** the number of ASAP layers as counted by the noise model, which is also the wait in layers.

| Case | Name | Code | Labels (data + anc) | Peak live | R | M (flags) | 2q gates (CX / CZ / SWAP) | T + T_DAG | Other 1q | 2q depth | Depth d_res | Wait Z per A qubit | Wait Z summed over A |
|---|---|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|
| `steane` | Steane | [[7,1,3]] | 12 (7 + 5) | 11 | 12 | 5 | 29 (22 / 7 / 0) | 15 | 83 | 10 | 29 | 5.48e-3 | 0.038 |
| `zld_1715_1r1` | ZLD 1r1 | [[17,1,5]] | 35 (17 + 18) | 35 | 60 | 40 | 162 (154 / 8 / 0) | 35 | 43 | 29 | 41 | 7.75e-3 | 0.132 |
| `zld_1715_2r2` | ZLD 2r2 | [[17,1,5]] | 35 (17 + 18) | 35 | 103 | 80 | 297 (281 / 16 / 0) | 69 | 77 | 54 | 75 | 1.42e-2 | 0.241 |
| `front_1715_02` | Branch cover 02 | [[17,1,5]] | 53 (17 + 36) | 46 | 53 | 36 | 180 (180 / 0 / 0) | 35 | 49 | 32 | 39 | 7.37e-3 | 0.125 |
| `front_1715_09` | Branch cover 09 | [[17,1,5]] | 59 (17 + 42) | 55 | 59 | 42 | 182 (182 / 0 / 0) | 35 | 47 | 31 | 38 | 7.18e-3 | 0.122 |
| `cult_1715_swap` | Cultivation | [[17,1,5]] | 51 (17 + 34) | 51 | 76 | 59 | 265 (257 / 7 / 1) | 49 | 160 | 47 | 76 | 1.44e-2 | 0.244 |
| `zld_1915_1r1` | ZLD 1r1 | [[19,1,5]] | 37 (19 + 18) | 37 | 42 | 21 | 156 (137 / 19 / 0) | 39 | 296 | 32 | 49 | 9.26e-3 | 0.176 |
| `zld_1915_1r1_swap` | ZLD 1r1 balanced swap | [[19,1,5]] | 37 (19 + 18) | 37 | 42 | 21 | 138 (119 / 19 / 0) | 39 | 296 | 27 | 44 | 8.32e-3 | 0.158 |
| `zld_1915_2r2` | ZLD 2r2 | [[19,1,5]] | 37 (19 + 18) | 37 | 65 | 42 | 281 (243 / 38 / 0) | 77 | 468 | 57 | 81 | 1.53e-2 | 0.291 |
| `zld_1915_2r2_swap` | ZLD 2r2 balanced swap | [[19,1,5]] | 37 (19 + 18) | 37 | 65 | 42 | 245 (207 / 38 / 0) | 77 | 468 | 47 | 73 | 1.38e-2 | 0.262 |
| `front_1915_01` | Branch cover 01 | [[19,1,5]] | 66 (19 + 47) | 52 | 66 | 47 | 214 (195 / 19 / 0) | 39 | 326 | 39 | 59 | 1.12e-2 | 0.212 |
| `cult_1915_balanced_rotating` | Cultivation | [[19,1,5]] | 41 (19 + 22) | 40 | 115 | 90 | 423 (423 / 0 / 0) | 39 | 120 | 67 | 97 | 1.83e-2 | 0.348 |

Expected number of faults per shot in each resource preparation:

| Case | 2q | 1q | Init | Idle | Readout | Total |
|---|---:|---:|---:|---:|---:|---:|
| `steane` | 0.0232 | 0.0024 | 0.0096 | 0.0187 | 5e-6 | 0.054 |
| `zld_1715_1r1` | 0.1296 | 0.0020 | 0.0480 | 0.1280 | 4e-5 | 0.308 |
| `zld_1715_2r2` | 0.2376 | 0.0037 | 0.0824 | 0.2733 | 8e-5 | 0.597 |
| `front_1715_02` | 0.1440 | 0.0021 | 0.0424 | 0.1588 | 4e-5 | 0.347 |
| `front_1715_09` | 0.1456 | 0.0021 | 0.0472 | 0.1695 | 4e-5 | 0.364 |
| `cult_1715_swap` | 0.2120 | 0.0052 | 0.0608 | 0.2748 | 6e-5 | 0.553 |
| `zld_1915_1r1` | 0.1248 | 0.0084 | 0.0336 | 0.1064 | 2e-5 | 0.273 |
| `zld_1915_1r1_swap` | 0.1104 | 0.0084 | 0.0336 | 0.0862 | 2e-5 | 0.239 |
| `zld_1915_2r2` | 0.2248 | 0.0136 | 0.0520 | 0.2349 | 4e-5 | 0.525 |
| `zld_1915_2r2_swap` | 0.1960 | 0.0136 | 0.0520 | 0.2005 | 4e-5 | 0.462 |
| `front_1915_01` | 0.1712 | 0.0091 | 0.0528 | 0.2848 | 5e-5 | 0.518 |
| `cult_1915_balanced_rotating` | 0.3384 | 0.0040 | 0.0920 | 0.3253 | 9e-5 | 0.760 |

Sources (in the Color-code-T-state-verification repository unless a folder is given; neither is included):

| Case | Source | Built by |
|---|---|---|
| `steane` | `ft_check_steane.PREP_LINES` | copied |
| `zld_1715_1r1` | `ft_check_17_1_5.prep_lines('T')` | copied |
| `zld_1715_2r2` | `ft_check_17_1_5_2r2.prep_lines('T')` | copied |
| `zld_1915_1r1` | `t_state_1915_1r1_superdense_ft.tsim` | [make_1915_circuits.py](make_1915_circuits.py): TPP gadgets expanded to Clifford+T |
| `zld_1915_2r2` | `t_state_1915_2r2_superdense_ft.tsim` | [make_1915_circuits.py](make_1915_circuits.py) |
| `zld_1915_1r1_swap` | `t_state_1915_1r1_superdense_ft_balanced_swap.tsim` | [make_1915_circuits.py](make_1915_circuits.py): 18 role-exchange SWAPs resolved as ideal relabellings |
| `zld_1915_2r2_swap` | `t_state_1915_2r2_superdense_ft_balanced_swap.tsim` | [make_1915_circuits.py](make_1915_circuits.py): 36 role-exchange SWAPs resolved as ideal relabellings |
| `front_1715_02` | `New_states/FRONT-02__tag-fxnv_p_a6_i4_f3k_g15_w3_s5_exact_circuit.tsim` | copied (no resets in the source) |
| `front_1715_09` | `New_states/FRONT-09__tag-fxnv_p_a0_i0_f3k_g15_w3_s5_exact_circuit.tsim` | copied (no resets in the source) |
| `front_1915_01` | `New_states_19_1_5/FRONT-01__tag-p1full_nv_pr_a0_i0_f3k_g15_w4_exact_circuit.tsim` | copied (no resets in the source) |
| `cult_1715_swap` | `ft_check_cultivation_17_1_5_swap.make_circuit('T')` | [make_cultivation_circuits.py](make_cultivation_circuits.py): virtual SWAPs resolved as relabellings; the one physical fold SWAP is kept and noisy; spec → standard frame |
| `cult_1915_balanced_rotating` | `ft_check_cultivation_19_1_5_balanced_rotating.make_circuit('T')` | [make_cultivation_circuits.py](make_cultivation_circuits.py): virtual SWAPs resolved as relabellings |

TPP expansions used for [[19,1,5]]:
- `TPP Za*Zb` becomes `CX a b; T b; CX a b`, which is exp(−iπ/8 ZZ).
- `TPP Yq` becomes `S_DAG; H; T; H; S`, which is exp(−iπ/8 Y).
- The `_DAG` forms use `T_DAG`.

#### 5.4 Structure of the resource circuits

The circuit files mark their sections with `TICK`. The counts below are per section, before the added initialisation resets.

**[[17,1,5]] ZLD 1r1** ([circuits/state/zld_1715_1r1.tsim](circuits/state/zld_1715_1r1.tsim); data 0–16, ancillas 17–34)

| Section | Content | 2q | T + T_DAG | Other 1q | R | M |
|---|---|---:|---:|---:|---:|---:|
| 1. Encoder | Non-FT Clifford+T encoder of \|T>_L. The single T is `CX 4 6; T 6; CX 4 6` inside the CX network | 27 | 1 | 9 | 0 | 0 |
| 2. Logical check | 3-qubit cat (17, 18, 19) verified by flag 20. Each data qubit gets `T_DAG q; CX c q; T q` (controls: 17 → 0–5, 18 → 6–11, 19 → 12–16). Then the cat is unfolded and measured: 20, 18, 19, then 17 in the X basis | 23 | 34 | 2 | 7 | 4 |
| 3. Z stabilizer round | 7 flagged ancilla pairs (17/18 … 29/30) for the seven weight-4 checks (CX data → ancilla), plus a 4-qubit cat (31–34) with 8 CZ for the weight-8 check | 56 | 0 | 16 | 18 | 18 |
| 4. X stabilizer round | The same layout with ancillas in \|+> (CX ancilla → data, and CX from the cat) | 56 | 0 | 16 | 18 | 18 |

**[[17,1,5]] ZLD 2r2** ([circuits/state/zld_1715_2r2.tsim](circuits/state/zld_1715_2r2.tsim)): the encoder, followed by sections 2–4 above done twice. That gives 2 logical checks and 4 stabilizer half-rounds: 7 sections and 80 flags.

**[[19,1,5]] ZLD 1r1** ([circuits/state/zld_1915_1r1.tsim](circuits/state/zld_1915_1r1.tsim); data 0–18, ancillas 19–36)

| Section | Content | 2q | T + T_DAG | Other 1q | R | M |
|---|---|---:|---:|---:|---:|---:|
| 1. Encoder | Non-FT Clifford+T encoder. The single T is `CX 2 9; T 9; CX 2 9` | 31 | 1 | 10 | 0 | 0 |
| 2. Logical check | Frame change (X, H and S_DAG on every data qubit, S on 8). A 2-qubit cat (19, 20) verified by flag 21. Each data qubit gets `S_DAG H T_DAG H S; CZ c q; S_DAG H T H S`, i.e. CZ conjugated by the TPP-Y gadget. Then the cat is unfolded and 21, 20, 19 are measured | 23 | 38 | 211 | 5 | 3 |
| 3. Superdense round: pair preparation | 9 ancilla pairs (19–36): `R`, `H`, `CX` | 9 | 0 | 9 | 18 | 0 |
| 4. Superdense round: Z part | `CX data → pair` for the 9 plaquettes (six of weight 4, three of weight 6) | 42 | 0 | 0 | 0 | 0 |
| 5. Superdense round: X part | `CX pair → data` for the same plaquettes | 42 | 0 | 0 | 0 | 0 |
| 6. Superdense round: readout | Pair unfold (`CX`, `H`), 18 measurements, frame undo | 9 | 0 | 66 | 0 | 18 |

**[[19,1,5]] ZLD 1r1 balanced swap** ([circuits/state/zld_1915_1r1_swap.tsim](circuits/state/zld_1915_1r1_swap.tsim)): the same six sections, except:
- In each superdense round, a data qubit and an ancilla exchange roles, so each ancilla does half of the X-type and half of the Z-type interactions.
- The 18 role-exchange SWAPs are ideal relabellings: later operations are renamed, with no gate and no idle noise.
- This removes 18 of the 42 CX in the Z part (section 4: 42 → 24). The totals become 138 two-qubit gates, 2q depth 27 and d_res = 44, against 156, 32 and 49 for the plain version.
- Because of the relabelling, the encoder and the logical check act on relabelled positions (for example `T_DAG 19 … T 36 …`). The final data are back on 0–18.

**[[19,1,5]] ZLD 2r2** and **2r2 balanced swap** ([zld_1915_2r2.tsim](circuits/state/zld_1915_2r2.tsim), [zld_1915_2r2_swap.tsim](circuits/state/zld_1915_2r2_swap.tsim)): the encoder, followed by (logical check + superdense round) twice. That is 11 sections and 42 flags.
- In the second check the frame change is shorter: 154 instead of 211 other 1q gates.
- The swap version replaces 2 × 18 role-exchange SWAPs with relabellings: 42 → 24 CX in each round's Z part.

**Steane** ([circuits/state/steane.tsim](circuits/state/steane.tsim)): one section from `ft_check_steane.PREP_LINES`. It has 7 data qubits and 5 helper qubits (7–11): 29 two-qubit gates, 15 T/T_DAG, and 5 flags.

**Branch cover** circuits:
- [front_1715_02.tsim](circuits/state/front_1715_02.tsim), [front_1715_09.tsim](circuits/state/front_1715_09.tsim), [front_1915_01.tsim](circuits/state/front_1915_01.tsim).
- Each is one section exported from QASM, with the data reordered to the parity-check-matrix convention.
- There are no resets, and no ancilla is reused.
- The T-count is 35 for [[17,1,5]] and 39 for [[19,1,5]].

**Cultivation, [[17,1,5]]** ([cult_1715_swap.tsim](circuits/state/cult_1715_swap.tsim)): 7 sections.

| Section | 2q | T + T_DAG | Other 1q | R | M |
|---|---:|---:|---:|---:|---:|
| 1 | 36 | 15 | 90 | 19 | 5 |
| 2 | 8 | 0 | 0 | 0 | 0 |
| 3 | 8 | 0 | 0 | 0 | 0 |
| 4 | 2 | 0 | 2 | 0 | 4 |
| 5 (includes the one physical SWAP, `SWAP 54 42`) | 67 | 34 | 36 | 18 | 18 |
| 6 | 72 | 0 | 16 | 16 | 16 |
| 7 | 72 | 0 | 16 | 16 | 16 |

**Cultivation, [[19,1,5]]** ([cult_1915_balanced_rotating.tsim](circuits/state/cult_1915_balanced_rotating.tsim)): 31 sections.

| Sections | Content | 2q | T + T_DAG | M |
|---|---|---:|---:|---:|
| 1–4 | Preparation | 97 | 1 | 16 |
| 5–19 | Section 5: 19 resets and 19 T_DAG. Sections 6–19: CX layers (19, 5, 5, 3, 2, 2, 1, 1, 2, 2, 3, 5, 5, 19). One measurement in section 12. Section 19 also has 19 T and 19 measurements | 74 | 38 | 20 |
| 20–23, 24–27, 28–31 | Three superdense stabilizer rounds with rotating role exchange | 84, 84, 84 | 0 | 18 each |

For the meaning of each cultivation section, see the source modules listed in Section 5.3.

#### 5.5 The whole gate circuit, sequential

- **Peak live** = max(peak of input, n + peak of resource). A stays live while B is prepared, and the input ancillas are released before B starts.
- **Layers** = d_in + d_res + 1 (teleport) + 1 (readout), plus 2 more for the feed-forward when m = 1.
- **Expected faults** sum the input, the wait, the resource, the teleport CX and the readout. The feed-forward adds 2n · 2.5e-5 when m = 1.

| Case | Distinct labels | Peak live | Flags (input + resource) | Layers | Expected faults per shot (input + wait + resource + teleport) |
|---|---:|---:|---|---:|---|
| `steane` | 19 | 18 | 6 (1 + 5) | 9 + 29 + 2 = 40 | 0.020 + 0.038 + 0.054 + 0.006 = 0.118 |
| `zld_1715_1r1` | 52 | 52 | 49 (9 + 40) | 17 + 41 + 2 = 60 | 0.106 + 0.132 + 0.308 + 0.014 = 0.559 |
| `zld_1715_2r2` | 52 | 52 | 89 (9 + 80) | 17 + 75 + 2 = 94 | 0.106 + 0.241 + 0.597 + 0.014 = 0.958 |
| `front_1715_02` | 70 | 63 | 45 (9 + 36) | 17 + 39 + 2 = 58 | 0.106 + 0.125 + 0.347 + 0.014 = 0.592 |
| `front_1715_09` | 76 | 72 | 51 (9 + 42) | 17 + 38 + 2 = 57 | 0.106 + 0.122 + 0.364 + 0.014 = 0.606 |
| `cult_1715_swap` | 72 | 68 | 68 (9 + 59) | 17 + 76 + 2 = 95 | 0.106 + 0.244 + 0.553 + 0.014 = 0.917 |
| `zld_1915_1r1` | 56 | 56 | 34 (13 + 21) | 19 + 49 + 2 = 70 | 0.141 + 0.176 + 0.273 + 0.015 = 0.605 |
| `zld_1915_1r1_swap` | 56 | 56 | 34 (13 + 21) | 19 + 44 + 2 = 65 | 0.141 + 0.158 + 0.239 + 0.015 = 0.553 |
| `zld_1915_2r2` | 56 | 56 | 55 (13 + 42) | 19 + 81 + 2 = 102 | 0.141 + 0.291 + 0.525 + 0.015 = 0.972 |
| `zld_1915_2r2_swap` | 56 | 56 | 55 (13 + 42) | 19 + 73 + 2 = 94 | 0.141 + 0.262 + 0.462 + 0.015 = 0.880 |
| `front_1915_01` | 85 | 71 | 60 (13 + 47) | 19 + 59 + 2 = 80 | 0.141 + 0.212 + 0.518 + 0.015 = 0.886 |
| `cult_1915_balanced_rotating` | 60 | 59 | 103 (13 + 90) | 19 + 97 + 2 = 118 | 0.141 + 0.348 + 0.760 + 0.015 = 1.265 |

To print the exact noisy circuit that is simulated (run from `ZLD_benchmark/` with the symft Python):

```python
import common as c, gate
p, case = 8e-4, "zld_1915_1r1_swap"
pr = gate.Protocol(case, p, schedule="sequential")
n = pr.n
wait = c.depth(pr.resource) * c.P_IDLE_Z_PER_LAYER
teleport = ["CX %d %d" % (n + q, q) for q in range(n)]
print("\n".join(c.noisy(pr.input, p)
                + ["Z_ERROR(%r) %s" % (wait, " ".join(map(str, range(n))))]
                + c.noisy(pr.resource, p) + c.noisy(teleport, p)))
print(len(pr.sites), "fault sites;", pr.nflags, "flags;", pr.n_input_flags, "input flags")
```

### 6. How to run

```bash
cd ZLD_benchmark
PY=python      # symft 0.1.1, numpy, scipy
$PY gate.py zld_1915_1r1_swap --schedule sequential --shots 1000000 --batch 3000 \
    --seed 20262001 --out results/gate/gate_zld_1915_1r1_swap_sequential_N1000000_seed20262001.json
```

- The shots are split into batches of `--batch` with independent seeds, spread over `--workers` processes (default 90).
- The same seed and batch size reproduce the result exactly.
- Runs with different seeds are independent and can be pooled.

Output JSON fields:

| Field | Meaning |
|---|---|
| `case`, `code`, `resource` | which case and circuit |
| `input` | `native_plus` |
| `schedule` | `sequential` |
| `p`, `noise` | noise parameters |
| `seed`, `shots` | run settings |
| `accepted`, `discard_rate` | joint acceptance |
| `input_discard_rate` | the input's flags alone |
| `resource_discard_rate` | the resource's flags alone |
| `scored_shots`, `logical_failures`, `logical_error_rate`, `interval95` | the gate error and its 95% Clopper-Pearson interval |
| `seconds` | wall time |

### 7. Results (p = 8e-4, native |+>_L, sequential)

| Case | Shots | Scored | Failures | Gate error | 95% CI | Discard | Input discard | Resource discard | State discard (state run) |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|
| `steane` | 1M | 955,192 | 1,240 | 1.298e-3 | [1.23, 1.37]e-3 | 4.48% | 0.81% | 3.70% | 3.73% |
| `zld_1715_1r1` | 1M | 727,958 | 343 | 4.712e-4 | [4.23, 5.24]e-4 | 27.20% | 6.32% | 22.30% | 22.29% |
| `zld_1715_2r2` | 1M | 572,938 | 958 | 1.672e-3 | [1.57, 1.78]e-3 | 42.71% | 6.30% | 38.86% | 38.85% |
| `front_1715_02` | 1M | 731,705 | 372 | 5.084e-4 | [4.58, 5.63]e-4 | 26.83% | 6.31% | 21.91% | 21.94% |
| `front_1715_09` | 1M | 716,006 | 254 | 3.547e-4 | [3.12, 4.01]e-4 | 28.40% | 6.30% | 23.58% | 23.57% |
| `cult_1715_swap` | 1M | 622,617 | 949 | 1.524e-3 | [1.43, 1.62]e-3 | 37.74% | 6.29% | 33.56% | 33.61% |
| `zld_1915_1r1` | 1M | 718,718 | 326 | 4.536e-4 | [4.06, 5.06]e-4 | 28.17% | 8.65% | 21.36% | 21.34% |
| `zld_1915_1r1_swap` | 1M | 741,811 | 259 | 3.491e-4 | [3.08, 3.94]e-4 | 25.86% | 8.61% | 18.86% | 18.88% |
| `zld_1915_2r2` | 1M | 593,971 | 915 | 1.540e-3 | [1.44, 1.64]e-3 | 40.60% | 8.62% | 34.99% | 34.92% |
| `zld_1915_2r2_swap` | 1M | 630,345 | 654 | 1.038e-3 | [0.96, 1.12]e-3 | 36.97% | 8.60% | 31.02% | 31.02% |
| `front_1915_01` | 1M | 658,303 | 589 | 8.947e-4 | [8.24, 9.70]e-4 | 34.17% | 8.65% | 27.93% | 27.87% |
| `cult_1915_balanced_rotating` | 1M | 480,147 | 1,135 | 2.364e-3 | [2.23, 2.51]e-3 | 51.99% | 8.64% | 47.43% | 47.42% |

All files: `results/gate/gate_<case>_sequential_N1000000_seed*.json`.

Here Λ is the sequential Steane gate error (1.298e-3) divided by the case's sequential gate error. The range combines the two 95% intervals conservatively.

| Case | Λ | Range |
|---|---:|---|
| `zld_1715_1r1` | 2.8 | [2.3, 3.2] |
| `zld_1715_2r2` | 0.8 | [0.7, 0.9] |
| `front_1715_02` | 2.6 | [2.2, 3.0] |
| `front_1715_09` | 3.7 | [3.1, 4.4] |
| `cult_1715_swap` | 0.9 | [0.8, 1.0] |
| `zld_1915_1r1` | 2.9 | [2.4, 3.4] |
| `zld_1915_1r1_swap` | 3.7 | [3.1, 4.5] |
| `zld_1915_2r2` | 0.8 | [0.7, 1.0] |
| `zld_1915_2r2_swap` | 1.25 | [1.1, 1.4] |
| `front_1915_01` | 1.45 | [1.3, 1.7] |
| `cult_1915_balanced_rotating` | 0.55 | [0.49, 0.61] |

**Discard.** The resource discard equals the state-run discard to within 0.05 percentage points. The gate discard is exactly what combining the input checks with the resource checks predicts: 1 − (1 − input)(1 − resource).

**Sequential against the original schedule.** The original schedule is the default `shared_ancillas`: one joint `noisy()` call over input + resource, with shared ancillas.
- **Idle Z on A:** the sum of the `Z_ERROR` probabilities on the input data qubits A until the teleport, taken from the noise model.
- **Fitted power:** the exponent k for which (idle-Z ratio)^k equals the gate-error ratio.

| Case | Gate error, original | Gate error, sequential | Ratio | Idle Z on A, original → sequential | Idle-Z ratio | Fitted power |
|---|---:|---:|---:|---|---:|---:|
| `steane` (d = 3) | 1.213e-3 | 1.298e-3 | 1.07 | 0.042 → 0.043 | 1.03 | ≈ 2 |
| `zld_1715_1r1` | 2.506e-4 (66 fails) | 4.712e-4 | 1.88 | 0.138 → 0.164 | 1.19 | ≈ 3.6 |
| `zld_1715_2r2` | 1.195e-3 (123 fails) | 1.672e-3 | 1.40 | 0.247 → 0.273 | 1.10 | ≈ 3.5 |
| `front_1715_02` | 3.364e-4 | 5.084e-4 | 1.51 | 0.144 → 0.157 | 1.09 | ≈ 4.8 |
| `front_1715_09` | 2.792e-4 | 3.547e-4 | 1.27 | 0.141 → 0.154 | 1.09 | ≈ 2.8 |
| `cult_1715_swap` | 8.241e-4 | 1.524e-3 | 1.85 | 0.218 → 0.276 | 1.26 | ≈ 2.7 |
| `zld_1915_1r1` | 1.540e-4 (20 fails) | 4.536e-4 | 2.95 | 0.145 → 0.214 | 1.47 | ≈ 2.8 |
| `zld_1915_1r1_swap` | 3.621e-4 | 3.491e-4 | 0.96 | 0.192 → 0.196 | 1.02 | (equal) |
| `zld_1915_2r2` | 7.813e-4 | 1.540e-3 | 1.97 | 0.260 → 0.328 | 1.26 | ≈ 2.9 |
| `zld_1915_2r2_swap` | 5.460e-4 | 1.038e-3 | 1.90 | 0.232 → 0.300 | 1.29 | ≈ 2.5 |
| `front_1915_01` | 7.714e-4 | 8.947e-4 | 1.16 | 0.232 → 0.249 | 1.07 | ≈ 2.1 |
| `cult_1915_balanced_rotating` | 2.284e-3 | 2.364e-3 | 1.04 | 0.382 → 0.386 | 1.01 | (equal) |

The sequential schedule is never better than the original. It is worse wherever the input has to wait longer.
- **How the original schedule shortens the wait:** in the shared schedule, the scheduler starts any part of the resource that needs no shared ancilla while the input is still being prepared. That is the encoder, which runs on B's data qubits only. In the sequential schedule nothing overlaps, so A waits through the encoder as well.
- **Why the swap case is unchanged:** in `zld_1915_1r1_swap` the role-exchange relabelling puts the encoder on ancilla labels. So even in the original schedule the resource cannot start before the input's ancillas are free, and A's wait is the same in both schedules (0.192 vs 0.196). The same holds for `cult_1915_balanced_rotating` (0.382 vs 0.386), whose first section also uses ancillas.
- **Why the error moves more than the idle Z:** a Z error on A is copied to B by the teleport CX, and the final LUT corrects it unless about (d + 1)/2 of them occur: 3 for the distance-5 codes, 2 for Steane. The gate error therefore grows roughly as the cube of A's idle Z (the square for Steane). A 10–50% longer wait costs 1.3–3× in gate error. The fitted powers scatter around 3 because the original-schedule counts are small for several cases (20–123 failures).

### 8. Checks of this pipeline

- **Noiseless:** with p = 0, all 12 cases accept 100% of the shots and give 0 failures. The input-only and resource-only acceptance are also 100%.
- **Measurement order:** for every case, the measurement order of the noisy sequential template equals that of `input + resource`. The flag columns and the noiseless reference therefore line up.
- **Depth:** `common.depth` gives the same layer count as the noise model: 41, 49 and 81 for zld_1715_1r1, zld_1915_1r1 and zld_1915_2r2 with initialisation resets.
- **Resource noise equals the state benchmark:** in the gate, the resource's own discard matches the state run within 0.1 percentage points. Examples: 22.36% vs 22.29% (zld_1715_1r1), 18.86% vs 18.88% (zld_1915_1r1_swap), 3.74% vs 3.73% (Steane). The extra discard of the gate comes from the input's own checks: about 0.8% (Steane), 6.3% ([[17,1,5]]) and 8.6% ([[19,1,5]]). These numbers were measured in the `aligned` runs, which noise the input and the resource exactly as `sequential` does.
- **Reproducible:** rerunning with the same seed and batch size gives identical counts.
- **Fault sampling, readout flips and the acceptance reference** were validated as described in [Validation](#validation).

---

## Quantinuum hardware audit of the ZLD T-state benchmark

This note audits the benchmark as a practical Quantinuum-oriented comparison, with particular
attention to idle dephasing and to ways a circuit search can improve the score without improving
the hardware protocol. It was checked independently along three paths: noise and scheduling,
state/gate scoring, and case/result provenance. The conclusions below were then verified against
the implementation and saved result JSONs.

### Executive conclusion

The **state benchmark is a genuine conditional logical-state fidelity benchmark** under its stated
stochastic Pauli model. It prepares a noisy resource, postselects on its checks, performs ideal
logical recovery for diagnosis, and measures the projector onto the target logical T state. The
ideal decoder and final `T_DAG; H; M` are intentional analysis operations; they are not missing
noise from the advertised preparation circuit.

The **gate benchmark is also internally meaningful**, but its reported "gate error" is the output
state error for one experiment, `T|+>_L`, not average gate infidelity, entanglement infidelity, or a
diamond-norm error. It correctly includes noisy input preparation, resource preparation,
teleportation, readout, and the physical feed-forward branch. It should be described as a
single-input logical-T benchmark.

For a practical hardware choice, `strict_1915` is the strongest result currently in this folder. It
has the best measured sequential-gate error, low discard, a short resource schedule, 116 gate
failures instead of a single-digit outlier count, and no `rec[]` scheduling exposure. The apparent
state winner, `zld_1915_2r2_swap`, has 15 observed failures in 100M shots, 31% discard, a much longer
schedule, and relies on ideal role relabelling. It is not the best-supported hardware winner.

There is one verified implementation defect relevant to Quantinuum circuits: **the idle scheduler
does not impose measurement-record dependencies on `rec[]`-controlled operations**. For
`quantinuum_1715_parallel`, the benchmark uses depth 36 while a dependency-respecting schedule
needs at least 40 layers. In the sequential gate benchmark this omits four input-wait layers, or
`4 * 1.89e-4 = 7.56e-4` Z-flip probability per physical input qubit, before logical suppression.
The same defect changes idle placement inside the resource. Results for this case and the affected
cultivation cases should be regenerated after fixing the scheduler.

### What is actually modeled

At the default point (`p = 8e-4`, `--noise standard`), the model in `common.py` applies:

| Location | Channel |
|---|---|
| two-qubit gate | `DEPOLARIZE2(8e-4)` |
| one-qubit gate, including physical T | `DEPOLARIZE1(2.5e-5)` |
| reset | `X_ERROR(8e-4)` |
| measurement | outcome flip with probability `1e-6` |
| one idle layer | `Z_ERROR(1.89e-4)` |

The supplied rates are treated as the calibrated operating point. This audit does not replace them
with public device data. The important question is whether the circuit-to-location mapping preserves
the hardware meaning of those rates.

All operations have unit duration in the scheduler. Gates are placed ASAP and then operations with
slack are postponed. A qubit becomes live at its first operation. `state.py` adds just-in-time resets
to qubits without an explicit first reset, unless `--as-built` is used.

The `ali` option (the device-inspired model) is a separate fixed sensitivity model. It is not evidence that the supplied
standard rates are wrong: it simultaneously changes gate, measurement, reset, linear-memory,
coherent-memory, and leakage terms, and ignores the value of `--p` except for turning noise on.

### Best-supported results

#### State preparation

| Case | Conditional infidelity | 95% interval | Failures | Discard | Hardware reading |
|---|---:|---:|---:|---:|---|
| `zld_1915_2r2_swap` | 2.175e-7 pooled | [1.217, 3.587]e-7 | 15 | 31.02% | Best point estimate; topology-dependent |
| `zld_1915_2r2` | 3.457e-7 pooled | [1.58, 6.56]e-7 | 9 | 34.92% | Strong state, but deep and high-discard |
| `cult_1915_balanced_rotating` | 5.323e-7 pooled | [3.54, 7.69]e-7 | 28 | 47.40% | High discard and affected by `rec[]` timing |
| `strict_1915` | 7.133e-7 | [5.07, 9.75]e-7 | 39 | 14.57% | Best robust yield/fidelity/depth compromise |
| `researcher10_1715` | 7.784e-7 | [5.56, 10.6]e-7 | 40 | 19.70% | Best robust [[17,1,5]] state point |

The first three point estimates are not statistically ordered: their intervals overlap and each has
only 2-9 failures. Ranking by conditional infidelity alone also ignores the cost of discarded shots.

#### Sequential logical-T experiment

| Case | `T|+>_L` output error | 95% interval | Failures | Discard | Resource depth |
|---|---:|---:|---:|---:|---:|
| `strict_1915` | 1.487e-4 | [1.23, 1.78]e-4 | 116 | 21.97% | 32 |
| `researcher113_1715_reset` | 1.714e-4 | [1.44, 2.03]e-4 | 137 | 20.09% | 27 |
| `researcher11_1915` | 1.779e-4 | [1.50, 2.10]e-4 | 141 | 20.75% | 33 |
| `researcher21_1715` | 1.907e-4 | [1.61, 2.24]e-4 | 148 | 22.39% | 28 |
| `researcher48_1715_reset` | 1.937e-4 | [1.64, 2.27]e-4 | 152 | 21.53% | 27 |

These intervals overlap, so the data supports a leading group more strongly than a strict ordering.
`strict_1915` is the point-estimate leader; `researcher113_1715_reset` is attractive when fewer
qubits and four fewer idle layers are operationally important.

The ordering differs from the state table for a real reason. In the sequential protocol, an already
prepared `|+>_L` waits for the entire resource depth. A deeper 2r2 circuit can make a purer resource
but a worse gate. This is a genuine consequence of the stated schedule, not an estimator failure.

### Verified implementation issue: non-causal feedback scheduling

`codes/noise_model.py::_parse_text` converts a record-controlled gate such as
`CX rec[-1] 1` into `CFEEDBACK` containing only the physical target. The scheduler in
`add_idling_gates_fast` computes dependencies only from `gate.targets`; it never links that gate to
the measurement addressed by `rec[-1]`. `common.depth` has the same limitation.

The simulator still executes the instructions in textual order, so the logical circuit is not
changed. The error is specifically in time and idle-noise accounting: feedback can be assigned to a
layer before the record it consumes exists.

Measured with the registered circuits and all-initialisation resets:

| Case | Current depth | Minimum measurement-causal depth | Difference |
|---|---:|---:|---:|
| `quantinuum_1715_parallel` | 36 | 40 | +4 |
| `cult_1715` | 82 | 83 | +1 |
| `cult_1715_swap` | 76 | 79 | +3 |
| `cult_1915_balanced_rotating` | 97 | 102 | +5 |

`quantinuum_1715` and some other cultivation circuits happen to have no global-depth difference,
but their internal idle placement can still be wrong. A zero depth delta is therefore not proof of
correct per-qubit exposure.

Required fix: retain each `rec[]` offset as a scheduler dependency, schedule feedback no earlier than
the referenced measurement plus the chosen classical latency, and use that same causal scheduler in
`common.depth`. Add an explicit configurable latency in layers; zero latency still requires the
measurement to exist first.

### Practical hardware caveats and search incentives

#### 1. One abstract layer is not one calibrated time interval

Reset, one-qubit gates, entangling gates, and measurement each cost one layer. On hardware their
durations differ, often substantially. Because idle Z is the dominant concern, errors should be
computed from elapsed time, not instruction count. A searcher can currently favor schedules with
more slow measurements or resets if they reduce abstract depth.

Recommended benchmark: assign calibrated durations to every operation, include measurement/reset
and classical-control latency, and integrate the idle channel over each qubit's wall-clock gaps.

#### 2. Classical latency is omitted

The gate resource incurs no idle noise while block A is measured, decoded, and its branch is made
available. The preparation circuits' virtual Pauli feedback is also noiseless and has no explicit
latency. A Pauli-frame update need not have gate error, but later non-Clifford operations still have
to wait for or correctly propagate that frame.

Recommended benchmark: report zero-latency and calibrated-latency results separately. Keep virtual
Pauli updates noiseless, but preserve their causal timing.

#### 3. Idle noise is independent stochastic Z

The standard model applies independent `Z_ERROR` locations. It does not represent shot-correlated
frequency drift, correlated dephasing across ions, coherent phase accumulation, leakage, motional
heating, or crosstalk. This is acceptable if the internal `1.89e-4` number is already the effective
per-layer stochastic channel for the intended compilation and timescale. Otherwise a circuit search
can overfit to randomized independent errors and miss coherent accumulation or common-mode faults.

Recommended validation: preserve the supplied standard model as the headline point, then run
separate sensitivity sweeps for coherent and correlated Z components. Do not label the `ali` model
as a one-variable cross-check because it changes many parameters at once.

#### 4. The sequential wait uses a linear lumped channel

For standard noise, `gate.py` applies one channel with probability `d * p_idle` to each input qubit.
For `d` independent Z flips the exact odd-parity probability is

`p_odd = (1 - (1 - 2*p_idle)^d) / 2`.

The current value is slightly larger, by at most about 1.8% relatively for the depths documented in
this repository, so this approximation is mildly pessimistic rather than exploitable optimism. For
the coherent `ali` model, `noisy_then_wait` correctly keeps the wait as one gap so the quadratic term
uses the full duration.

#### 5. Conditional fidelity can be optimized by discarding more

The primary ranking uses failures divided by accepted shots. A searcher can improve this number by
adding checks that reject more runs. The table reports discard, but Lambda does not price retries,
qubit count, duration, or state-factory throughput. The 2r2 and cultivation examples show why this
matters.

Recommended headline metrics: report conditional error, acceptance, expected attempts
`1 / acceptance`, qubit-time per accepted state, and logical errors per delivered state. Apply an
acceptance floor or compare a Pareto frontier instead of selecting one minimum infidelity.

#### 6. Ideal role relabelling is a topology assumption

The `_swap` and some cultivation constructions resolve role-exchange SWAPs by renaming later wires.
This is valid only when it means a controller/frame relabelling and the subsequent interactions are
native on the same physical ions. It is not valid if the target hardware/compiler must physically
move quantum states, shuttle ions, or synthesize SWAP gates. These cases should remain in a separate
"virtual role permutation" category until compiled hardware schedules confirm the assumption.

#### 7. Just-in-time reset is assumed

The scheduler postpones added resets to just before first use, almost eliminating pre-use idle. This
is reasonable if reset can be issued independently at that time. A platform-level schedule may
instead initialize a zone or register together, or incur reset/cooling latency that affects nearby
ions. Candidate circuits with many late-start ancillas benefit most from this assumption.

#### 8. Connectivity and concurrent-gate effects are abstracted away

Any disjoint gates can share a layer. The model has no transport, interaction-zone capacity,
spectator errors, concurrency limits, or dependence of gate quality on ion pair and chain
configuration. A depth-optimized circuit can exploit parallel operations that a concrete Quantinuum
compiler serializes. Hardware claims need a compiled schedule, not only the logical wire schedule.

#### 9. `--p` is not a full noise-scale parameter

In the standard model, changing `--p` changes the two-qubit and measurement rates, while one-qubit,
initialisation, and idle rates stay fixed. This is fine for a two-qubit-error sweep but not a uniform
physical-noise threshold curve. The JSON records the actual rates, which prevents silent ambiguity.

### Are the state and gate scores genuine?

#### State score

Yes, with a precise interpretation: it is the infidelity of the **accepted logical state after ideal
recovery** under the modeled preparation faults. The final ideal inverse encoder, LUT correction,
and magic-basis measurement implement diagnosis. Adding hardware noise to these operations would
measure a different quantity: preparation plus a particular destructive verification circuit.

Acceptance is membership in the noiseless affine span of preparation outcomes. This matches the
repository's detector rule for the circuits checked so far, and the documented 2,000-sample span was
cross-checked against 50,000 samples. For new search-generated circuits, acceptance should still be
verified against explicit detector equations or an exact support calculation. An affine hull can be
too permissive if the noiseless support has nonlinear constraints.

The four correction copies in `state.py` are a Monte Carlo method for applying a syndrome-dependent
ideal recovery around non-Clifford simulation. They are not four physical circuits from which the
best result is selected. Each copy retains only shots whose decoded correction matches that copy.
For `strict_1915`, `fallback_shots` is zero. For `quantinuum_1715_parallel`, it is 18,367 of 64M
(0.029%); this should continue to be recorded and monitored, but it is not evidence of best-copy
selection.

#### Gate score

The protocol is a valid noisy teleportation experiment and its branch-dependent physical `X` and
logical `S` operations are noised. The output is diagnosed ideally for the same reason as in the
state benchmark. However, one input state cannot characterize a gate channel. Errors that are weak
or invisible on `|+>_L` may matter on other states or on an entangled input.

Recommended naming: `logical T on |+> output error`. For a genuine gate-fidelity claim, add at least
a logical process/entanglement-fidelity benchmark or a tomographically complete set of logical input
states, while retaining the present experiment as the application-relevant test.

The gate result is conditional on both input and resource acceptance. `scored_shots` can differ
slightly from `accepted` because branch/correction copies are sampled independently. This is visible
in some JSONs and should be included whenever results are pooled. The current code correctly divides
failures by `scored_shots`.

### Claims checked and rejected

Several plausible-looking audit claims are not supported by the implementation:

- **"The Quantinuum prefix is noiseless."** False. The source filename contains `noiseless`, but
  `state.py` and `gate.py` pass the entire imported resource through `c.noisy(...)`. The generator
  keeps the ideal prefix structurally; it does not exempt it from benchmark noise.
- **"The ideal DEC/tail hides preparation failures."** False for the stated metric. Those operations
  are the ideal diagnostic recovery and projector. They would be a problem only if the result were
  presented as fidelity after physically executing that decoder on hardware.
- **"The four correction copies choose the best outcome."** False. Copies are selected by the
  syndrome-prescribed correction, not by their final success bit.
- **"The lumped sequential wait is optimistic."** False for independent stochastic Z. `d*p` is
  slightly larger than the exact odd-parity probability and is therefore slightly pessimistic.
- **"The standard model must include the `ali` coherent/leakage rates."** Not established. The specified
  standard parameters are the benchmark premise; `ali` is a different multi-parameter
  scenario, useful for sensitivity analysis rather than as a correction.

### Required actions before a hardware-performance claim

1. Fix `rec[]` scheduler causality and rerun all affected state and gate cases.
2. Add calibrated operation durations and explicit measurement/decode/feed-forward latency.
3. Report throughput-aware metrics and a fidelity/acceptance/qubit-time Pareto frontier.
4. Separate virtual-role-permutation cases from cases requiring physical movement or SWAPs.
5. Validate the leading circuits on a compiler-produced Quantinuum schedule with concurrency and
   transport constraints.
6. Keep the state result labeled as conditional post-recovery state fidelity and rename the gate
   result to make its single logical input explicit.
7. Add correlated/coherent idle sensitivity runs while preserving the internally calibrated
   stochastic-Z model as the reference point.

Until items 1 and 2 are done, the comparison is strong as a **logical circuit study under an
abstract calibrated noise model**, but not yet a complete prediction of delivered Quantinuum
hardware fidelity or throughput.
