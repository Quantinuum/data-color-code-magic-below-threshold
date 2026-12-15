# Native Bootstrap replay timing

Machine: Apple M3 Max; macOS 27.2.1; one native process.

The benchmark calls the existing Guppy Bootstrap decoder, compiled at LLVM O2.
It does not time the Python reference or hardware feed-forward latency.
No quantum circuit is simulated: only recorded classical decoder calls are replayed.
Native monotonic clock reads bracket each decode; compilation, trace reconstruction, input lookup, updates, and result logging are outside that interval.
One full unreported warm-up pass precedes the measured passes.
Clock-pair overhead is reported, not subtracted.
Empty clock-pair median: 0.0 ns.
Empty clock-pair P95 is 42 ns; a zero median means consecutive reads can land on the same clock tick, not that timing is free.
The saved nanosecond unit is not a claim of nanosecond clock resolution.
Each hardware shot uses a separate native program invocation within the same process, resetting native stack state between shots.

Per-shot decode time is the sum of its measured decode intervals.
The separate elapsed field includes decoder initialization, updates, input lookup, clock reads, loop operations and result logging, but excludes compilation.
Output CSVs use nanoseconds; the tables below use microseconds and milliseconds.

## All recorded decodes, including aborted prefixes

| Dataset | Shots (complete) | Decodes | Median us | Mean us | P95 us | P99 us | Max us | Complete-shot median ms | Ambiguous decodes | Output mismatches |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 488, T=160 | 500 (466) | 79192 | 15.375 | 20.227 | 23.833 | 51.218 | 6486.375 | 2.696 | 74 | 0 |
| 488, T=40 | 2000 (1958) | 87065 | 15.416 | 20.306 | 21.084 | 47.667 | 5879.584 | 0.700 | 82 | 0 |
| 488, T=80 | 1000 (963) | 82376 | 15.333 | 20.961 | 23.250 | 51.500 | 8953.750 | 1.361 | 101 | 0 |
| 666, T=40 | 705 (704) | 31008 | 15.333 | 23.136 | 25.333 | 58.013 | 6155.958 | 0.706 | 27 | 0 |
| steane, T=160 | 500 (497) | 81338 | 13.916 | 13.558 | 15.333 | 19.084 | 1717.083 | 2.238 | 43 | 0 |
| steane, T=40 | 2000 (1996) | 85915 | 13.917 | 13.590 | 15.084 | 18.208 | 217.625 | 0.585 | 31 | 0 |
| steane, T=80 | 1000 (999) | 82972 | 13.916 | 13.677 | 15.417 | 18.916 | 5667.334 | 1.134 | 32 | 0 |

Decode percentiles pool the repeated samples; shot percentiles use each shot's median sum over repetitions, and only completed shots enter the complete-shot table.
Aborted prefixes remain in the per-decode and per-shot CSVs.

## Decoding path and ambiguity

Ambiguous means FLAG_ESCALATION_DISAGREED=1: the escalated search admitted both flips.
It is not the same as escalation or erasure.
The additional ambiguity_involved field also includes FLAG_ERASURE_CHANGED in {1,3}, where the counterfactual explanation set was ambiguous before inner-table refusals.
All four original flags and their online values are saved for every decode.

| Dataset | Path | Decodes | Median us | P95 us | P99 us |
|---|---|---:|---:|---:|---:|
| 488, T=160 | ambiguous_fallback | 74 | 190.250 | 652.430 | 4354.620 |
| 488, T=160 | escalated_rescue | 281 | 888.292 | 2339.950 | 5651.037 |
| 488, T=160 | in_budget | 78827 | 15.375 | 22.208 | 42.667 |
| 488, T=160 | no_explanation_fallback | 10 | 351.959 | 969.357 | 983.134 |
| 488, T=40 | ambiguous_fallback | 82 | 178.959 | 708.770 | 4225.488 |
| 488, T=40 | escalated_rescue | 319 | 966.834 | 2061.058 | 3057.804 |
| 488, T=40 | in_budget | 86656 | 15.416 | 19.791 | 41.764 |
| 488, T=40 | no_explanation_fallback | 8 | 345.021 | 1249.658 | 1284.640 |
| 488, T=80 | ambiguous_fallback | 101 | 194.541 | 4034.830 | 4278.206 |
| 488, T=80 | escalated_rescue | 327 | 936.917 | 2150.208 | 4896.867 |
| 488, T=80 | in_budget | 81939 | 15.333 | 21.458 | 42.125 |
| 488, T=80 | no_explanation_fallback | 9 | 375.750 | 483.308 | 507.439 |
| 666, T=40 | ambiguous_fallback | 27 | 209.417 | 710.291 | 4898.941 |
| 666, T=40 | escalated_rescue | 166 | 1032.417 | 2705.373 | 5517.372 |
| 666, T=40 | in_budget | 30813 | 15.333 | 22.875 | 42.917 |
| 666, T=40 | no_explanation_fallback | 2 | 959.979 | 1228.438 | 1242.921 |
| steane, T=160 | ambiguous_fallback | 43 | 39.833 | 51.292 | 58.019 |
| steane, T=160 | in_budget | 81295 | 13.916 | 15.292 | 18.833 |
| steane, T=40 | ambiguous_fallback | 31 | 39.042 | 48.375 | 51.882 |
| steane, T=40 | in_budget | 85884 | 13.917 | 15.083 | 18.167 |
| steane, T=80 | ambiguous_fallback | 32 | 42.563 | 50.844 | 52.519 |
| steane, T=80 | in_budget | 82940 | 13.916 | 15.416 | 18.833 |

## Files

Each dataset directory contains decodes.csv.gz (one row per decode), shots.csv (one row per shot) and raw_shot_samples.csv (all repetitions of each shot's summed decode time).
The per-decode repetition files raw_decode_samples.csv.gz and the build artifacts are not included in this package.
Input hashes, source hashes, package versions, clock calibration, and compilation/process times are saved separately.
Export row and result ID disambiguate repeated shot IDs across combined jobs.
An independent verifier reread every raw timing CSV and checked per-decode medians, per-shot sums, counts, flags, and output agreement; all seven datasets passed.
The checks and output hashes are saved in verification.json.
The exact measured runner is archived as benchmark_replay_measured.py; its hash matches the environment record.

## Limits

These are local instrumented wall-clock latencies, not hardware-controller deadlines or real-time guarantees.
OS scheduling, thermal state, CPU frequency, cache state, timer calls, and instrumentation can affect them; no CPU affinity or real-time scheduling is used.
Ambiguous and escalated cases can have much longer tails than ordinary decodes.
Different source versions or decoder tables may differ from historical hardware outputs; such differences are counted and saved rather than assumed away.
