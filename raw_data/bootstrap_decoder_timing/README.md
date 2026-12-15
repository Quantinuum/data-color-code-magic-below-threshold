# Bootstrap decoder timing on hardware T-mirror traces

**Date:** 2026-11-16 (`results/`), 2026-12-03 (6.6.6 rerun, `results_666/`) 2026-12-07 (6.6.6 at 320 and 640 T, `results_666_320_640/`) and 2026-12-14 (6.6.6 at 640 and 1000 T, `results_666_640/` and `results_666_1000/`).
**Machine:** Apple M3 Max, 16 physical cores, 64 GiB RAM, arm64, macOS 27.2.1.
**Decoder:** the actual compiled Guppy Bootstrap decoder, escalation cap 1, LLVM optimization level O2, one native process.

## Summary

On 16 Nov, seven saved hardware T-mirror exports were replayed locally: **7,705 shots**, including **7,583 completed shots**, with **529,866 recorded decoder calls**.
After one full warm-up pass, each call was measured three times, producing **1,589,598 timing samples**.
There were **390 ambiguous decoder calls**.
Every replayed logical flip, erasure, and all four decoder flags matched the hardware recording, with **zero output mismatches**.

On 3 Dec, the 6.6.6 exports at 40, 80 and 160 T were replayed in full with the same runner on the same machine (guppylang 1.1.2 and selene-sim 0.3.4 instead of 1.1.1 and 0.3.2): **3,500 shots**, including **3,426 completed shots**, with **249,871 recorded decoder calls**, **749,613 timing samples** and **386 ambiguous decoder calls**, again with **zero output mismatches**.
These results, in `results_666/`, are the 6.6.6 decoding times of the paper; the 6.6.6 40 T dataset in `results/` is an earlier 705-shot snapshot of the same export.

On 7 Dec, the 6.6.6 exports at 320 and 640 T (the complete 320 T job, as shipped in `../mirror_hardware/`, and both 640 T jobs as downloaded on 6 and 7 Dec, the first 58 shots of the shipped 640 T export) were replayed with the same runner and package versions on the same machine, running on battery power: **308 shots**, including **293 completed shots**, with **114,951 recorded decoder calls**, **344,853 timing samples** and **215 ambiguous decoder calls**, again with **zero output mismatches**.
These results, in `results_666_320_640/`, are the decoding times of the 320-gate shots in Fig. 4b of the paper; its 640 T dataset is superseded by the run of 14 Dec.

On 14 Dec, the 6.6.6 exports at 640 and 1000 T (all 150 shots of the shipped 640 T export and all 100 of its shots at 1000 T) were replayed with the same runner on the same machine, one export per run: **250 shots**, including **217 completed shots**, with **180,506 recorded decoder calls**, **541,518 timing samples** and **344 ambiguous decoder calls**, again with **zero output mismatches**.
These results, in `results_666_640/` and `results_666_1000/`, are the decoding times of the 640- and 1000-gate shots in Fig. 4b of the paper. They ship without the per-decode file `decodes.csv.gz`.

These are timings of the compiled decoder executing on the Mac, **not Python-reference timings or timings measured on the hardware controller**.

## Timing results

| Code | T injections per shot | Shots (completed) | Recorded decodes | Median per decode (us) | P99 per decode (us) | Maximum single decode (ms) | Median decoding per completed shot (ms) | Ambiguous decodes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Steane [[7,1,3]] | 40 | 2,000 (1,996) | 85,915 | 13.917 | 18.208 | 0.217625 | 0.584791 | 31 |
| Steane [[7,1,3]] | 80 | 1,000 (999) | 82,972 | 13.916 | 18.916 | 5.667334 | 1.134000 | 32 |
| Steane [[7,1,3]] | 160 | 500 (497) | 81,338 | 13.916 | 19.084 | 1.717083 | 2.238170 | 43 |
| 4.8.8 color [[17,1,5]] | 40 | 2,000 (1,958) | 87,065 | 15.416 | 47.667 | 5.879584 | 0.699602 | 82 |
| 4.8.8 color [[17,1,5]] | 80 | 1,000 (963) | 82,376 | 15.333 | 51.500 | 8.953750 | 1.361423 | 101 |
| 4.8.8 color [[17,1,5]] | 160 | 500 (466) | 79,192 | 15.375 | 51.218 | 6.486375 | 2.696437 | 74 |
| 6.6.6 color [[19,1,5]] | 40 | 2,000 (1,983) | 87,677 | 15.291 | 68.583 | 7.007708 | 0.704589 | 117 |
| 6.6.6 color [[19,1,5]] | 80 | 1,000 (979) | 83,142 | 15.458 | 76.719 | 6.635125 | 1.416215 | 116 |
| 6.6.6 color [[19,1,5]] | 160 | 500 (464) | 79,052 | 15.416 | 318.208 | 22.608209 | 3.562915 | 153 |
| 6.6.6 color [[19,1,5]] | 320 | 250 (240) | 79,599 | 15.542 | 235.138 | 6.593042 | 8.127320 | 131 |
| 6.6.6 color [[19,1,5]] | 640 | 150 (138) | 91,837 | 13.750 | 440.267 | 7.076959 | 17.686997 | 161 |
| 6.6.6 color [[19,1,5]] | 1000 | 100 (79) | 88,669 | 15.500 | 651.498 | 6.886584 | 31.382603 | 183 |

`us` denotes microseconds and `ms` denotes milliseconds.
The 6.6.6 rows are from the 3 Dec rerun at 40, 80 and 160 T, the 7 Dec rerun at 320 T and the 14 Dec runs at 640 and 1000 T; the 7 Dec rerun of 58 (53) shots at 640 T gave 35,352 decodes, 15.500 us median, 520.723 us P99, 6.640916 ms maximum, 18.861806 ms per completed shot and 84 ambiguous decodes; the 705-shot 6.6.6 40 T snapshot of 16 Nov gave 705 (704) shots, 31,008 decodes, 15.333 us median, 58.013 us P99, 6.155958 ms maximum, 0.706000 ms per completed shot and 27 ambiguous decodes.
Decode statistics pool all three measured repetitions, including recorded prefixes of aborted hardware shots.
The maximum is the largest **single observed decode interval**, not a per-shot sum or a guaranteed worst-case bound.
For the completed-shot column, decode intervals are summed within each repetition, the median sum is taken for each shot, and then the median across completed shots is reported.
No shot totals are estimated by dividing the overall runtime by the number of shots.

![Per-decode latency and complete-shot summed decoding time](results/timings.png)

## Ambiguity and escalation

Ambiguity is identified by `FLAG_ESCALATION_DISAGREED=1`, meaning the escalated search admitted explanations implying both logical flips.
It is **not** synonymous with escalation, erasure, or no-explanation fallback.

| Code | T injections | Ambiguous-decode median (us) | Rescued-escalation median (us) |
|---|---:|---:|---:|
| Steane | 40 | 39.042 | No observed rescues |
| Steane | 80 | 42.563 | No observed rescues |
| Steane | 160 | 39.833 | No observed rescues |
| 4.8.8 d5 | 40 | 178.959 | 966.834 |
| 4.8.8 d5 | 80 | 194.541 | 936.917 |
| 4.8.8 d5 | 160 | 190.250 | 888.292 |
| 6.6.6 d5 | 40 | 195.875 | 1,024.938 |
| 6.6.6 d5 | 80 | 191.334 | 974.583 |
| 6.6.6 d5 | 160 | 211.000 | 1,095.458 |
| 6.6.6 d5 | 320 | 199.542 | 1,082.875 |
| 6.6.6 d5 | 640 (7 Dec rerun) | 209.521 | 1,037.375 |

The saved `route` distinguishes `in_budget`, `escalated_rescue`, `ambiguous_fallback`, and `no_explanation_fallback`.
The four original flags and their recorded online values are retained for every call.
The additional `ambiguity_involved` field also includes `FLAG_ERASURE_CHANGED` values 1 or 3, indicating an ambiguous counterfactual explanation set before inner-table refusals.

## What was timed

Recorded `decode` and `update` calls were reconstructed using the repository's existing SU(2) mirror helper.
The existing Guppy decoder was compiled without changing its source.
Reserved output markers around each decode in a local wrapper were replaced by macOS `clock_gettime_nsec_np(CLOCK_MONOTONIC_RAW)` reads in the generated LLVM.
Other generated decoder instructions were left unchanged.
The classical replay ran in a local zero-qubit Selene process; no quantum circuit was simulated and no hardware job was submitted.
Each hardware shot uses a separate native program invocation within the process, resetting native stack and decoder state at shot boundaries.

**Included in a per-decode measurement:** the compiled `decoder.decode` interval and clock instrumentation overhead.
**Excluded:** compilation, trace reconstruction, syndrome/input lookup before the start marker, separate `update` calls, and output logging after the stop marker.
The pure per-shot decoding time is the sum of those decode intervals.
The separate `elapsed_ns` fields include initialization, updates, input loading, timers, loop operations, and output logging, and must not be interpreted as pure decode time.

An empty clock-pair calibration had a median of 0 ns and P95 of 42 ns.
The zero median means adjacent reads can land on the same clock tick, **not** that measurement is free or nanosecond-accurate.
Calibration values were not subtracted from the samples.

## Contents and data schema

- [Detailed timing report](results/report.md): complete distributions and decoding-path breakdowns.
- [Aggregate results](results/summary.json): full-precision values underlying both reports.
- [Environment](results/environment.json): machine, package versions, revision, and normalized source hashes.
- [Verification record](results/verification.json): independent checks and hashes of the measured data files.
- [Clock calibration](results/clock_calibration.json): empty clock-pair distribution.
- [Timing method and schema](METHOD.md): more detail about the runner and flags.
- [Current runner](scripts/benchmark_replay.py) and [harness tests](scripts/benchmark_replay_test.py).
- [Exact measured runner](results/benchmark_replay_measured.py): archived source used for these results.
- [6.6.6 rerun of 3 Dec](results_666/): its datasets, [environment](results_666/environment.json) and [clock calibration](results_666/clock_calibration.json).
- [6.6.6 rerun of 7 Dec at 320 and 640 T](results_666_320_640/): its datasets, [environment](results_666_320_640/environment.json) and [clock calibration](results_666_320_640/clock_calibration.json).
- [6.6.6 run of 14 Dec at 640 T](results_666_640/): its dataset, [environment](results_666_640/environment.json) and [clock calibration](results_666_640/clock_calibration.json).
- [6.6.6 run of 14 Dec at 1000 T](results_666_1000/): its dataset, [environment](results_666_1000/environment.json) and [clock calibration](results_666_1000/clock_calibration.json).
- [Package manifest](MANIFEST.sha256): hashes of every packaged file except the manifest itself.

Each dataset has its own directory below `results/`, `results_666/`, `results_666_320_640/`, `results_666_640/` or `results_666_1000/`, named after the source export.
Inside it:

| File | Meaning |
|---|---|
| `decodes.csv.gz` | One row per recorded decode, timing summary over three repetitions, syndrome, mirror phase, flags, and online agreement. |
| `shots.csv` | One row per shot, completion state, ambiguity/escalation counts, and summed decode-time statistics. |
| `raw_shot_samples.csv` | Every repetition's summed decode nanoseconds, elapsed nanoseconds, and initialization nanoseconds. |
| `summary.json` | Dataset-level timing distributions and decoding-path splits. |
| `input.json` | Input filename, SHA-256, code, T count, escalation cap, and completeness counts. |

All timing CSV values are in **nanoseconds**, except fields explicitly named otherwise.
For a shot containing ambiguity, use `num_ambiguous_decodes > 0` in `shots.csv`.
Export items can reuse hardware `shot_id`; use dataset plus `shot_index`, or the stored item/result/row identifiers, for unique identity.
CSV files contain derived syndromes, decoder outputs, and shot/result identifiers.

## Validation and limitations

The harness tests in `scripts/benchmark_replay_test.py` include a comparison against the standard Guppy replay.
An independent verifier reread every saved raw timing and checked counts, per-decode medians, per-shot sums, ambiguity counts, output agreement, and file hashes; all seven datasets passed.
For the 3 Dec rerun, the six harness tests pass with guppylang 1.1.2 and selene-sim 0.3.4.
The exact measured runner's SHA-256 matches the recorded provenance.
No original hardware export or repository source was modified.

These are **instrumented wall-clock observations**, not hard real-time guarantees or hardware-controller deadlines.
OS scheduling, thermal state, CPU frequency, cache state, timer calls, and logging between decodes can affect observed latency.
No CPU affinity or real-time scheduling was used.
In particular, large observed maxima can include OS interruptions and should not be treated as algorithmic worst-case execution times.
Hardware feed-forward, communications, quantum operations, preparation retries, and device scheduling are not included.

This package excludes the generated executables/LLVM/HUGR build artifacts, the per-decode repetition files `raw_decode_samples.csv.gz`, and personal absolute filesystem paths from JSON metadata.
The input exports, with account and job identifiers redacted, are in [`../mirror_hardware/`](../mirror_hardware/).
For the six Steane and 4.8.8 datasets, the three datasets of `results_666/` and the 320 T dataset of `results_666_320_640/`, the `sha256` in each `input.json` is the original-JSON hash listed in [`../mirror_hardware/REDACTION.md`](../mirror_hardware/REDACTION.md); the 640 T dataset of `results_666_320_640/` records the hash of the 6 and 7 Dec downloads, and the datasets of `results_666_640/` and `results_666_1000/` the hashes of the 11 to 14 Dec downloads, all given in the same file.
The 6.6.6 40 T dataset in `results/` is a 705-shot snapshot: the first 705 shots of the first job item of `../mirror_hardware/666_t_n_40_escalation_cap_1.json.gz`, which holds 2,000 shots in total. `results_666/` replays every shot of the 6.6.6 exports at 40, 80 and 160 T, and `results_666_320_640/` every shot of the 320 T export and the 58 shots of the 6 and 7 Dec 640 T downloads, and `results_666_640/` and `results_666_1000/` every shot of the 640 and 1000 T exports.

Rerunning the benchmark needs macOS and the guppy-qec package with `guppylang`, `selene-sim` and `selene-hugr-qis-compiler`, which are not bundled or listed in `requirements.txt`.
By default the runner reads all twelve `*.json.gz` exports in `../mirror_hardware/` and records in each `input.json` the redacted-JSON `sha256` listed in [`../mirror_hardware/REDACTION.md`](../mirror_hardware/REDACTION.md); `--files` selects exports, `--input-dir` points to another folder, and `--output` names a new output directory.
The shipped Steane and 4.8.8 results correspond to `--files` with those six exports; the 6.6.6 40 T result corresponds to `--files 666_t_n_40_escalation_cap_1.json.gz --max-shots 705` (the same shots; the recorded `sha256` differs), and the 3 Dec 6.6.6 results to `--files 666_t_n_40_escalation_cap_1.json.gz 666_t_n_80_escalation_cap_1.json.gz 666_t_n_160_escalation_cap_1.json.gz`.