# Frontier-uncertainty post-selection: T sequence and memory

Post-selection on Helios-1 hardware shots using Frontier's posterior uncertainty, for

- **T sequence (SU(2) mirror):** Steane [[7,1,3]], 4.8.8 [[17,1,5]] and 6.6.6 [[19,1,5]], each at
  40/80/160 T, decoded from the mirror exports in `../mirror_hardware/`. Every complete shot of these
  exports is decoded (10,305 shots); the 6.6.6 320-, 640- and 1000-T exports are not analysed.
- **memory:** Steane, 4.8.8 and 6.6.6 at 40/80 injections, every complete shot of the exports in
  `../memory_hardware/` (17,121 shots).

The per-shot results are in [data/](data) (see [Data](#data)); `paper_numbers.py` recomputes the
supplement's numbers from them.

## How post-selection is done

1. **Decode every shot with Frontier** on that shot's detector error model (DEM; for the T sequence a
   PECOS DEM, see [Decoding method](#decoding-method)): committee decode
   with `K = 512`, `Delta = 1e9`, `score_alpha = 0.8`, `metric_mode = logsumexp_float`. Frontier
   returns posterior masses over logical classes given the shot's syndrome.
2. **Score each shot by its uncertainty `u`** (higher = less trustworthy), stored as `r_D`. The
   definition depends on the experiment:

   | Experiment | Uncertainty `u` = `r_D` |
   |---|---|
   | T sequence | `1 - P(all live decisions correct \| syndrome)` |
   | Memory | `1 - max_l P(l \| syndrome)` = `1 / (1 + exp\|llr\|)`, 0 for a trivial syndrome |

   In the T sequence the hardware's real-time ("live") decoder already committed to its corrections,
   which set the feed-forward gates, so the score asks how likely *those* decisions are correct. It is
   not Frontier's own top-class confidence: when Frontier prefers another class (`frontier_top_is_live
   = 0`), `P(live) <= 1/2`, so `u >= 0.5`. In memory, nothing is committed mid-run, so the score
   is the confidence of Frontier's own decision, decoded over the full record.
3. **Discard the highest-`u` shots** within each experiment (one code at one length), then count
   logical errors on the kept shots. The ranking never looks at the outcomes.
   - Rule used in the paper: discard `floor(q* n N)` shots for `n` shots and `N` T gates (or
     injections), `q* = 2x10⁻⁴` per gate (0.8% of shots at N = 40, 1.5-1.6% at 80, 3.0% at 160).
   - Other discard fractions are tabulated below for comparison.
4. **Error per T gate** = errors / (kept shots x N). Shots are in acquisition order (job item, then
   shot id; for memory, Z then X basis in file order), and ties are discarded in that order.

## T sequence results

### Data

| Experiment | Export (`../mirror_hardware/`) | Job items | Complete shots | Failures |
|---|---|---|---:|---:|
| Steane 40 T | `steane_t_n_40_escalation_cap_1.json.gz` | 4988479 | 1996 | 33 |
| Steane 80 T | `steane_t_n_80_escalation_cap_1.json.gz` | 4988480 | 999 | 34 |
| Steane 160 T | `steane_t_n_160_escalation_cap_1.json.gz` | 5007916 | 497 | 31 |
| 4.8.8 40 T | `488_t_n_40_escalation_cap_1.json.gz` | 5102512, 5107368 | 1958 | 17 |
| 4.8.8 80 T | `488_t_n_80_escalation_cap_1.json.gz` | 5107382 | 963 | 20 |
| 4.8.8 160 T | `488_t_n_160_escalation_cap_1.json.gz` | 5156110 | 466 | 15 |
| 6.6.6 40 T | `666_t_n_40_escalation_cap_1.json.gz` | 5176805, 5228010 | 1983 | 19 |
| 6.6.6 80 T | `666_t_n_80_escalation_cap_1.json.gz` | 5208015 | 979 | 22 |
| 6.6.6 160 T | `666_t_n_160_escalation_cap_1.json.gz` | 5224099, 5225354, 5227979 | 464 | 21 |

A shot is complete when it has an `outcome`; aborted shots are skipped. Every complete shot decoded
successfully and its replayed circuit matched the recorded measurements. The 4.8.8 160-T and 6.6.6
exports grew while the decodes ran (4.8.8 160 T: 389 -> 447 -> 453 -> 466; 6.6.6 40 T: 391 -> 582
-> 609 -> 704 -> 968 -> 986 -> 1013 -> 1097 -> 1754 -> 1947 -> 1983; 6.6.6 80 T: 161 -> 176 -> 187
-> 235 -> 634 -> 674 -> 979; 6.6.6 160 T: 64 -> 98 -> 394 -> 464 shots); reruns decode only the new shots.

### Results

Errors left (error per T gate) after discarding the top x% by `u` (`round(x n)` shots):

| Dataset | Shots | Errors (no discard) | 0.5% | 1% | 2% | 5% | q* rule | Discard to 0 errors |
|---|---:|---:|---:|---:|---:|---:|---|---:|
| Steane 40 T | 1996 | 33 (4.13e-4) | 26 (3.27e-4) | 21 (2.66e-4) | 14 (1.79e-4) | 6 (7.91e-5) | 15 shots: 23 (2.90e-4) | 58.5% |
| Steane 80 T | 999 | 34 (4.25e-4) | 31 (3.90e-4) | 26 (3.29e-4) | 22 (2.81e-4) | 14 (1.84e-4) | 15 shots: 23 (2.92e-4) | 58.6% |
| Steane 160 T | 497 | 31 (3.90e-4) | 30 (3.79e-4) | 27 (3.43e-4) | 24 (3.08e-4) | 16 (2.12e-4) | 15 shots: 22 (2.85e-4) | 79.3% |
| **4.8.8 40 T** | 1958 | 17 (2.17e-4) | 10 (1.28e-4) | 5 (6.45e-5) | 3 (3.91e-5) | 2 (2.69e-5) | 15 shots: 8 (1.03e-4) | 8.1% |
| **4.8.8 80 T** | 963 | 20 (2.60e-4) | 16 (2.09e-4) | 12 (1.57e-4) | 8 (1.06e-4) | 2 (2.73e-5) | 15 shots: 12 (1.58e-4) | 20.9% |
| **4.8.8 160 T** | 466 | 15 (2.01e-4) | 15 (2.02e-4) | 14 (1.90e-4) | 10 (1.37e-4) | 5 (7.05e-5) | 14 shots: 7 (9.68e-5) | 30.0% |
| **6.6.6 40 T** | 1983 | 19 (2.40e-4) | 11 (1.39e-4) | 6 (7.64e-5) | 4 (5.15e-5) | 2 (2.65e-5) | 15 shots: 9 (1.14e-4) | 15.2% |
| **6.6.6 80 T** | 979 | 22 (2.81e-4) | 19 (2.44e-4) | 16 (2.06e-4) | 12 (1.56e-4) | 6 (8.06e-5) | 15 shots: 13 (1.69e-4) | 30.6% |
| **6.6.6 160 T** | 464 | 21 (2.83e-4) | 21 (2.84e-4) | 19 (2.59e-4) | 17 (2.34e-4) | 8 (1.13e-4) | 14 shots: 12 (1.67e-4) | 14.4% |

Frontier's top class differs from the live decision on 35 / 32 / 40 Steane shots, 23 / 28 / 19 4.8.8
shots and 23 / 27 / 35 6.6.6 shots (40/80/160 T).

Further numbers (`paper_numbers.py`):

- **Failures concentrate at large `u`.** Over all 10,305 shots, one of the 1,792 with `u < 0.02`
  failed; 139 of the 280 with `u >= 1/2` did.
- **`u` is a ranking, not a calibrated probability.** Summed `u` predicts 91.7 / 84.3 / 85.4 Steane,
  75.3 / 71.8 / 55.9 4.8.8 and 64.5 / 61.1 / 64.3 6.6.6 failures, against 33 / 34 / 31, 17 / 20 / 15
  and 19 / 22 / 21 observed.
- **Suppression factor** `Lambda_T` (pooled Steane over pooled 4.8.8 or 6.6.6 error per T gate,
  one-sigma Clopper-Pearson interval of the binomial conditional on the total count):

  | Comparison | All complete shots | After the q* rule |
  |---|---|---|
  | Steane / 4.8.8, 40+80+160 T | 1.81 +0.37 -0.31 (98/239,280 vs 52/229,920) | 2.42 +0.70 -0.54 (68/235,080 vs 27/225,880) |
  | Steane / 4.8.8, 40+80 T | 1.76 +0.45 -0.35 | 2.24 +0.80 -0.58 |
  | Steane / 6.6.6, 40+80+160 T | 1.53 +0.29 -0.25 (98/239,280 vs 62/231,880) | 1.94 +0.51 -0.40 (68/235,080 vs 34/227,840) |
  | Steane / 6.6.6, 40+80 T | 1.61 +0.39 -0.31 | 2.06 +0.70 -0.52 |

  The paper's suppression factors (Suppl. Section 7) are not these pooled ratios: as for all
  complete shots, they fit the mirror decay to each length's retained shots (Suppl. Table 9), giving
  2.46 +0.65 -0.50 (4.8.8) and 1.96 +0.47 -0.37 (6.6.6) after the q* rule, against 1.84 and 1.55.

- **Ranking by `u` removes more failures than the erasure flags.** Discarding as many shots as
  erasure filtering does (shots with any flagged round) leaves:

  | Dataset | Flagged shots | Failures left: erasure filter | Failures left: top-`u` discard |
  |---|---:|---:|---:|
  | Steane 40 / 80 / 160 T | 24 / 27 / 35 | 24 / 22 / 16 | 18 / 20 / 12 |
  | 4.8.8 40 / 80 / 160 T | 73 / 86 / 65 | 11 / 10 / 7 | 2 / 1 / 1 |
  | 6.6.6 40 / 80 / 160 T | 101 / 109 / 115 | 10 / 14 / 7 | 2 / 1 / 0 |

### Decoding method

Per shot, the executed Clifford circuit is rebuilt from the preparation circuits of the guppy_qec
revision the job ran (`circuit_source` in each file) and the shot's recorded live decisions (and
checked against the recorded measurements), and PECOS builds the shot's DEM. Detectors are the
preparation verification bits and the stabilizer checks of each round; observables are the
per-round logical readouts. Each repeat-until-success preparation is its first, accepted attempt,
and each `|T>` preparation is its Clifford proxy (same gates, non-Clifford angles doubled).

Noise model (all codes): the `verified_once` PECOS model of the memory experiments, `p1 = 2.5e-5`
(depolarizing after every non-virtual one-qubit gate), `p2 = 8e-4` (depolarizing after every
two-qubit gate), `p_meas = 8e-4`, `p_prep = 8e-4`, and Z idle `1.89e-4` on both qubits after every
two-qubit gate; S, S-dagger and Z are noiseless (Helios applies them as frame changes). One tick
per gate; native-gate decompositions are not modelled.

The 4.8.8 and 6.6.6 160-T DEMs have 5,028 and 4,568 detectors, above the native Frontier engine's
limit of 4,096, so they were decoded with Frontier's binary engine, which gives the same posterior.

[pecos_dems/](pecos_dems) holds the scripts that built and decoded the DEMs (`build_dems.py`,
`tseq_pecos_dem.py`, `program_circuits.py`, `decode_frontier.py` and the Steane kit module
`t_sequence_dem.py` they extend), each dataset's DEM manifest (`dem_manifests/`: input hash, code
revision, noise model, checks, package versions and detector counts) and each dataset's Frontier
summary (`frontier_summaries/`). The DEMs themselves (one per shot, about 2 GB) are not included.

An earlier version of this folder used Stim DEMs with idle Z `3.9e-5` on every other live qubit per
two-qubit gate; the PECOS DEMs above replaced them.

## Memory results

Full-record Frontier (`K = 512`) on every complete memory shot. The near-tie 4.8.8 r80 Z shot (v3,
shot 134, `r_D = 0.49997`) counts as no failure, as in the paper. None of the 1,197 shots with a
trivial syndrome failed.

| Experiment | Shots | Errors (per injection) | q* rule: discarded | Errors left (per injection) |
|---|---:|---:|---:|---:|
| Steane r40 | 2000 | 11 (1.38e-4) | 16 | 5 (6.30e-5) |
| Steane r80 | 1994 | 27 (1.69e-4) | 31 | 10 (6.37e-5) |
| 4.8.8 r40 | 3953 | 11 (6.96e-5) | 31 | 2 (1.27e-5) |
| 4.8.8 r80 | 2930 | 20 (8.53e-5) | 46 | 5 (2.17e-5) |
| 6.6.6 r40 | 3591 | 12 (8.35e-5) | 28 | 6 (4.21e-5) |
| 6.6.6 r80 | 2653 | 15 (7.07e-5) | 42 | 4 (1.91e-5) |

Pooled over 40 and 80 injections, as (E40 + E80) / (40 n40 + 80 n80), the error per teleportation
goes from 1.59 to 0.63 (Steane), 0.79 to 0.18 (4.8.8) and 0.76 to 0.28 (6.6.6) x1e-4 at q*.

The memory score uses the full record rather than Frontier look-back windows of 3-5 rounds (shots
scored by `1 - prod_r p_r` or `1 - min_r p_r`, with `p_r` Frontier's confidence in window `r`). On
Steane memory, with the T-sequence circuit builder and noise model (14 errors in Steane r40 under that
DEM), windows ranked the failures much worse: discarding 1% of Steane r40 shots leaves 5 of 14
errors with the full record and 13-14 with windows, and removing every error takes 17.8% of shots
with the full record and 48-57% with windows. A window sees ambiguity at its trailing edge that the next round's detectors resolve, which
is not a risk in a memory run that commits to nothing mid-run.

## Data

[data/](data) holds every scored shot, one JSON per experiment plus `all_experiments.json` (the
same entries in a `datasets` list) in each subfolder:

| Folder | Files |
|---|---|
| `data/t_sequence/` | `{steane,488,666}_t{40,80,160}.json` (10,305 shots) |
| `data/memory/` | `{steane,488,666}_r{40,80}.json` (17,121 shots, Z then X basis) |

Each file has a description, the Frontier settings, field definitions (`fields`), metadata (code,
label, distance, `n_t` or `n_injections`, the hardware export it was decoded from; for the T sequence
also `circuit_source` and the completeness check), counts (`shots_count`, `failures`,
`failures_per_gate`), the q* rule's result (`q_star_discarded_shots`, `q_star_failures_retained`,
`q_star_failures_per_gate`) and `shots`: per-shot arrays of equal length.

- T sequence, in acquisition order: `job_item`, `shot_id`, `logical_error`, `r_D`, `live_flagged`,
  `frontier_top_is_live`, `frontier_top_posterior`, `terminal_classes`, `fired_detectors`.
- Memory: `basis`, `version` (acquisition), `shot_id`, `logical_error`, `r_D`, `llr`,
  `trivial_syndrome`, `syndrome_weight`, `terminal_classes`, `retries` (largest retry count over the
  shot's preparations).

[example_posteriors.json](example_posteriors.json) holds the full Frontier class posteriors of the
three example 4.8.8 40-T shots of the explanatory figure (`low`, `ambiguous`, `high`): per shot,
`job_item`, `shot_id`, `logical_error`, `fired_detectors`, the class the live decoder applied
(`live_class`) and its posterior (`live_posterior`), and every class Frontier found with its
posterior (`classes`, most probable first).

### Reproduce

    python paper_numbers.py    # T-sequence numbers above, from data/t_sequence/

The q* rule for one file:

    import json, math, numpy as np
    d = json.load(open("data/t_sequence/488_t40.json"))  # or data/memory/..., with n_injections
    r, err = np.array(d["shots"]["r_D"]), np.array(d["shots"]["logical_error"])
    discard = math.floor(d["q_star"] * d["n_t"] * len(r))
    kept = err[np.argsort(-r, kind="stable")][discard:]
    print(err.sum(), discard, kept.sum())  # 17 15 8

The other scripts are kept as provenance; their inputs (per-shot decoder outputs and decoder modules)
are not included:

- `export_results.py` wrote `data/` from the per-shot Frontier results.
- `pecos_dems/` built and decoded the T-sequence DEMs (see [Decoding method](#decoding-method)).
- `make_paper_figures.py` drew the supplement's Frontier figures; the top-level `supplementary_figures.ipynb`
  draws them from `data/` and `example_posteriors.json`.
- `decode_examples.py` decoded the three shots of `example_posteriors.json`.

## Caveats

- **T sequence vs. memory scores differ in meaning** (live decisions vs. Frontier's own decision);
  compare discard curves within an experiment type, not raw `u` values across them.
- **Small error counts.** The distance-5 experiments have 15 to 22 errors each, so their discard
  curves are coarse.
- **Model approximations.** Clifford proxy for `|T>`, a uniform circuit-level noise model, and one
  tick per gate (no native scheduling or leakage). Uncertainty is only as calibrated as the DEM:
  summed `u` overestimates the failures by about 2.5-4.4x.
