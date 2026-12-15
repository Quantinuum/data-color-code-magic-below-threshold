# Hardware SU(2) mirror (T-gate) results: post-processing

The twelve exports in this folder hold the Helios-1 runs of the SU(2) H–T mirror circuits with
N_T = 40, 80 and 160 T gates for the Steane code, the 4.8.8 colour code at distance 5 ("488 d5")
and the 6.6.6 colour code at distance 5 ("666 d5"), and with N_T = 320, 640 and 1000 for 666 d5. Every job ran
the Bootstrap decoder online with escalation cap 1 and a repeat-until-success (RUS) limit of 3
T-state preparation attempts for Steane and 5 at distance 5 (6 for the 666 d5 320 T, 640 T and 1000 T jobs). This file describes how the counts and rates below are obtained
from the exports.

## Export format

`{code}_t_n_{N_T}_escalation_cap_1.json.gz` holds every job of one code and T count. The 488 d5 and
666 d5 files contain `jobs` (one job record per job: name, status, timestamps, backend), `sources`
(the downloaded file of each job, whether it was a partial download, and the download time),
`combined_utc` and the concatenated `items`; the Steane files contain `job` and `items`, and the
Steane 160 T file also `source_jobs` (its four 125-shot jobs, merged into one item). Each item is
one result (`result_id`, `job_item_integer_id`) whose shot records are in
`response.data.attributes.results`, with every raw per-shot tag kept, including repeated per-round tags and unfinished shots. Each job enters with one
download only; cumulative partial downloads are not added together. `REDACTION.md` lists what was
removed from the job-service records before publication.

A shot is *completed* when it emits `outcome`; `outcome == 1` is a logical error. An *incomplete*
shot is a recorded execution without `outcome`; incomplete shots are excluded from every rate.
No other burst, time, retry or shot exclusions are applied. Shot IDs count from 0 within each
job item.

## Jobs

Job names are `mirror_{steane,color_488_d5,color_666_d5}_bootstrap_esc1_t_direct_…`; the table
gives the rest. The last column gives the job status and, where recorded, the download time (UTC).

| Export | Job (`…`) | Job item | Recorded | Completed | Incomplete | Status (download) |
|---|---|---|---|---|---|---|
| Steane, 40 T | `nt40_rus3_shots2000_seed0` | 4988479 | 2000 | 1996 | 4 | completed |
| Steane, 80 T | `nt80_rus3_shots1000_seed0` | 4988480 | 1000 | 999 | 1 | completed |
| Steane, 160 T | four `nt160_rus3_shots125_seed0_…` jobs | 5007916 | 500 | 497 | 3 | completed |
| 488 d5, 40 T | `nt40_rus5_shots500_seed0_20261023114810` | 5102512 | 500 | 483 | 17 | completed |
| 488 d5, 40 T | `nt40_rus5_shots1500_seed0_20261026084133` | 5107368 | 1500 | 1475 | 25 | completed (2026-11-08 14:59) |
| 488 d5, 80 T | `nt80_rus5_shots1000_seed0_20261026084308` | 5107382 | 1000 | 963 | 37 | completed (2026-10-31 09:28) |
| 488 d5, 160 T | `nt160_rus5_shots500_seed0_20261105185306` | 5156110 | 500 | 466 | 34 | completed (2026-11-15 12:53) |
| 666 d5, 40 T | `nt40_rus5_shots2000_seed0_20261110154751` | 5176805 | 1607 | 1597 | 10 | stopped with an execution error (2026-11-22 23:48) |
| 666 d5, 40 T | `nt40_rus5_shots393_seed0_20261122190327` | 5228010 | 393 | 386 | 7 | completed (2026-11-25 11:43) |
| 666 d5, 80 T | `nt80_rus5_shots1000_seed0_20261116141320` | 5208015 | 1000 | 979 | 21 | completed (2026-11-25 12:38) |
| 666 d5, 160 T | `nt160_rus5_shots500_seed0_20261120141330` | 5224099 | 15 | 13 | 2 | stopped with an execution error (2026-11-21 21:25) |
| 666 d5, 160 T | `nt160_rus5_shots485_seed0_20261121163556` | 5225354 | 41 | 38 | 3 | stopped with an execution error (2026-11-22 23:56) |
| 666 d5, 160 T | `nt160_rus5_shots444_seed0_20261122190035` | 5227979 | 444 | 413 | 31 | completed (2026-12-01 14:47) |
| 666 d5, 320 T | `nt320_rus6_shots250_seed0_20261125065832` | 5236830 | 250 | 240 | 10 | completed (2026-12-07 10:51) |
| 666 d5, 640 T | `nt640_rus6_shots125_seed0_20261126072500` | 5254680 | 119 | 110 | 9 | partial (2026-12-14 00:45) |
| 666 d5, 640 T | `nt640_rus6_shots36_seed0_20261207055415` | 5278569 | 16 | 16 | 0 | cancelled (2026-12-11 13:37) |
| 666 d5, 640 T | `nt640_rus6_shots9_seed0_20261212181849` | 5320737 | 9 | 8 | 1 | completed (2026-12-13 11:24) |
| 666 d5, 640 T | `nt640_rus6_shots6_seed0_20261214054025` | 5322807 | 6 | 4 | 2 | completed (2026-12-14 11:36) |
| 666 d5, 1000 T | `nt1000_rus6_shots80_seed0_20261209142153` | 5298326 | 80 | 60 | 20 | completed (2026-12-12 23:15) |
| 666 d5, 1000 T | `nt1000_rus6_shots20_seed0_20261212231245` | 5320816 | 20 | 19 | 1 | completed (2026-12-14 10:43) |

Three 666 d5 jobs ended with "Execution Error (code: 2000)": the first 160 T job at 2026-11-21
20:22 UTC, the second at 2026-11-22 13:22 UTC and the first 40 T job at 2026-11-22 13:58 UTC,
within about 18 hours of each other. The job service gives no detail beyond the error code. The
second 40 T job and the second and third 160 T jobs were submitted to run the shots that the
earlier jobs did not. The second 640 T job was submitted to add shots to the first, which was still
running, and repeats its circuits from its first shot; it was cancelled after 16 shots. The third and fourth 640 T jobs and the second 1000 T job likewise repeat the circuits of the first job of their length from its first shot. "Partial" means the job had not finished when
it was downloaded.

## Results

All uncertainties are 1σ. Per-T rates are in units of 10⁻⁴.

| Code / T | Errors / completed | Fidelity | Error/T | Erasure PS: errors / kept | Fidelity, PS | Error/T, PS | Erased / completed | Erasure rate/T |
|---|---|---|---|---|---|---|---|---|
| Steane, 40 T | 33 / 1996 | 98.35% ± 0.29% | 4.13 ± 0.71 | 24 / 1972 | 98.78% ± 0.25% | 3.04 ± 0.62 | 24 / 1996 | 3.01 ± 0.61 |
| Steane, 80 T | 34 / 999 | 96.60% ± 0.57% | 4.25 ± 0.72 | 22 / 972 | 97.74% ± 0.48% | 2.83 ± 0.60 | 27 / 999 | 3.38 ± 0.64 |
| Steane, 160 T | 31 / 497 | 93.76% ± 1.08% | 3.90 ± 0.68 | 16 / 462 | 96.54% ± 0.85% | 2.16 ± 0.53 | 35 / 497 | 4.40 ± 0.72 |
| 488 d5, 40 T | 17 / 1958 | 99.13% ± 0.21% | 2.17 ± 0.52 | 11 / 1885 | 99.42% ± 0.18% | 1.46 ± 0.44 | 73 / 1958 | 9.32 ± 1.07 |
| 488 d5, 80 T | 20 / 963 | 97.92% ± 0.46% | 2.60 ± 0.57 | 10 / 877 | 98.86% ± 0.36% | 1.43 ± 0.45 | 86 / 963 | 11.16 ± 1.15 |
| 488 d5, 160 T | 15 / 466 | 96.78% ± 0.82% | 2.01 ± 0.51 | 7 / 401 | 98.25% ± 0.65% | 1.09 ± 0.41 | 65 / 466 | 8.72 ± 1.00 |
| 666 d5, 40 T | 19 / 1983 | 99.04% ± 0.22% | 2.40 ± 0.55 | 10 / 1882 | 99.47% ± 0.17% | 1.33 ± 0.42 | 101 / 1983 | 12.73 ± 1.23 |
| 666 d5, 80 T | 22 / 979 | 97.75% ± 0.47% | 2.81 ± 0.59 | 14 / 870 | 98.39% ± 0.43% | 2.01 ± 0.53 | 109 / 979 | 13.92 ± 1.26 |
| 666 d5, 160 T | 21 / 464 | 95.47% ± 0.97% | 2.83 ± 0.60 | 7 / 349 | 97.99% ± 0.75% | 1.25 ± 0.47 | 115 / 464 | 15.49 ± 1.25 |
| 666 d5, 320 T | 23 / 240 | 90.42% ± 1.90% | 2.99 ± 0.59 | 7 / 147 | 95.24% ± 1.76% | 1.49 ± 0.55 | 93 / 240 | 12.11 ± 0.98 |
| 666 d5, 640 T | 34 / 138 | 75.36% ± 3.67% | 3.85 ± 0.57 | 7 / 49 | 85.71% ± 5.00% | 2.23 ± 0.78 | 89 / 138 | 10.08 ± 0.64 |
| 666 d5, 1000 T | 24 / 79 | 69.62% ± 5.17% | 3.04 ± 0.52 | 3 / 14 | 78.57% ± 10.97% | 2.14 ± 1.10 | 65 / 79 | 8.23 ± 0.43 |

Pooled over the total T exposure (completed shots × T count), the error counts are:
Steane 98 errors over 239,280 T (62 over 230,560 T with PS); 488 d5 52 over 229,920 T (28 over
209,720 T); 666 d5 143 over 476,000 T (48 over 293,120 T) at all six T counts, and 62 over 231,880 T (31 over
200,720 T) at 40, 80 and 160 T. Over 40 and 80 T only: Steane 67 over
159,760 T (46 over 156,640 T); 488 d5 37 over 155,360 T (21 over 145,560 T).

Basis of the logical errors (`initial_basis_is_x`), X / Z: Steane 18 / 15, 19 / 15 and 15 / 16 at
40, 80 and 160 T; 488 d5 9 / 8, 8 / 12 and 6 / 9; 666 d5 11 / 8, 11 / 11, 9 / 12, 9 / 14, 21 / 13 and 17 / 7 at 40, 80, 160, 320, 640 and 1000 T.

The 488 d5 code has about 3.1–3.3 times the erasure rate per T of Steane at 40 and 80 T, while its
logical error per T is about 1.6–2.1 times lower (depending on T count and post-selection).
Entanglement fidelity per T for 488 d5 is 0.99967 (40 T) and 0.99961 (80 T) without PS, and
0.99978 and 0.99979 with PS; for Steane it is 0.99936–0.99958 at 40 and 80 T, and 0.99942
(0.99968 with PS) at 160 T.

## Suppression factor Λ

Λ is the Steane error per T divided by the colour code's error per T, pooled over the same T counts.
The paper instead fits the mirror decay F = 1/2 + A (1 − 4ε_T/3)^N_T (Methods; recomputed in `../../tables.ipynb`),
which gives Λ = 1.84 (488 d5) and 1.55 (666 d5) at 40, 80 and 160 T, and 1.27 for 666 d5 at 40–1000 T.

| Colour code | T counts | PS | Λ | 68% interval | 95% interval | p (Λ > 1) |
|---|---|---|---|---|---|---|
| 488 d5 | 40 | none | 1.90 | 1.36–2.69 | 1.03–3.65 | 0.019 |
| 488 d5 | 80 | none | 1.64 | 1.19–2.26 | 0.92–3.00 | 0.05 |
| 488 d5 | 160 | none | 1.94 | 1.35–2.79 | 1.02–3.86 | 0.022 (2.0σ) |
| 488 d5 | 160 | erasure | 1.98 | 1.16–3.47 | 0.77–5.70 | 0.09 (1.3σ) |
| 488 d5 | 40, 80 | none | **1.76** | 1.41–2.21 | 1.16–2.71 | 0.0033 (2.7σ) |
| 488 d5 | 40, 80 | erasure | **2.04** | 1.52–2.74 | 1.19–3.59 | 0.0039 (2.7σ) |
| 488 d5 | 40, 80, 160 | none | **1.81** | 1.51–2.18 | 1.28–2.59 | 0.0003 (3.5σ) |
| 488 d5 | 40, 80, 160 | erasure | **2.01** | 1.57–2.59 | 1.27–3.27 | 0.0011 (3.1σ) |
| 666 d5 | 40 | none | 1.73 | 1.24–2.40 | 0.95–3.21 | 0.037 |
| 666 d5 | 40 | erasure | 2.29 | 1.48–3.60 | 1.06–5.37 | 0.017 |
| 666 d5 | 80 | none | 1.51 | 1.11–2.07 | 0.86–2.72 | 0.081 |
| 666 d5 | 80 | erasure | 1.41 | 0.95–2.10 | 0.69–2.97 | 0.20 |
| 666 d5 | 160 | none | 1.38 | 1.00–1.90 | 0.77–2.52 | 0.16 |
| 666 d5 | 160 | erasure | 1.73 | 1.00–3.03 | 0.67–4.96 | 0.16 |
| 666 d5 | 40, 80, 160 | none | **1.53** | 1.29–1.83 | 1.10–2.14 | 0.0050 (2.6σ) |
| 666 d5 | 40, 80, 160 | erasure | **1.74** | 1.37–2.22 | 1.11–2.77 | 0.0067 (2.5σ) |
| 666 d5 | 40–1000 | none | **1.36** | 1.19–1.57 | 1.04–1.78 | 0.011 (2.3σ) |
| 666 d5 | 40–1000 | erasure | **1.64** | 1.33–2.03 | 1.11–2.45 | 0.0062 (2.5σ) |

The 488 d5 PS values rest on 21 (40 and 80 T) and 28 (all lengths) errors, and the 666 d5 PS values
on 31 (40, 80 and 160 T) and 48 (40–1000 T). The 666 d5 320 T, 640 T and 1000 T jobs have no Steane or 488 d5 counterpart and no Λ of
their own; the 40–1000 T rows compare all 666 d5 lengths with Steane at 40, 80 and 160 T. The intervals assume a constant per-T rate and do not account for calibration differences,
temporal drift, or repeated monitoring and optional stopping.

## Per-job notes

**488 d5, 40 T.** The two completed jobs are pooled. The 1500-shot job alone has 13 logical errors
in 1475 completed shots (fidelity 99.12% ± 0.24%, error/T (2.20 ± 0.61) × 10⁻⁴); 55 completed
shots are erased, and PS keeps 1420 shots with 9 errors (99.37% ± 0.21%, (1.58 ± 0.53) × 10⁻⁴).

**488 d5, 160 T.** The 15 logical errors (6 X, 9 Z inputs) are at shot IDs 38, 46, 68, 123, 146,
168, 203, 250, 299, 322, 340, 388, 428, 444 and 456. Eight are erased; the seven unerased errors
(123 and 168, X; 299, 322, 388, 428 and 456, Z) survive PS.

**666 d5, 40 T.** The first job has 15 logical errors in 1597 completed shots: 33 (X input, not
erased), 210 (Z, erased), 215 (X, not erased), 312 (X, erased), 427 (X, erased), 744 (X, erased),
780 (Z, not erased), 915 (X, not erased), 1083 (Z, not erased), 1087 (Z, erased), 1235 (Z,
erased), 1244 (Z, not erased), 1266 (X, erased), 1352 (Z, not erased) and 1529 (X, not erased).
67 completed shots are erased, leaving 8 errors in 1530 kept shots. On its own the job has
fidelity 99.06% ± 0.24% and error/T (2.35 ± 0.60) × 10⁻⁴ ((1.31 ± 0.46) × 10⁻⁴ with PS), and
Λ = 1.76 (68%: 1.24–2.52; 95%: 0.93–3.49; p = 0.044) without PS and 2.33 (68%: 1.44–3.82; 95%:
1.01–5.99; p = 0.023) with PS. Its closest pair of errors, shots 1083 and 1087, is 4 completed
shots apart; 15 errors placed at random among 1597 shots give a pair this close about 42% of the
time. The second job has 4 logical errors in 386 completed shots, shots 23 (X, erased), 65 (Z, not
erased), 287 (X, erased) and 369 (X, not erased), and erases 34 of 386 completed shots, about 2.1 times
the rate of the first job (67 of 1597; Fisher exact p = 0.0007).

**666 d5, 80 T.** The 22 logical errors are at shots 49 (Z, erased), 147 (Z), 167 (Z), 196 (X,
erased), 201 (X), 235 (X), 297 (Z), 358 (X), 446 (Z, erased), 457 (Z), 522 (X), 529 (X), 626 (X,
erased), 638 (X, erased), 646 (X, erased), 686 (Z), 699 (Z), 833 (Z), 844 (Z), 897 (X), 922 (X,
erased) and 928 (Z, erased). 109 completed shots are erased, leaving 14 errors in 870 kept shots.

**666 d5, 160 T.** The 21 logical errors are all in the third job, at shots 18 (Z), 67 (X, erased),
69 (Z, erased), 85 (X, erased), 87 (X), 159 (X, erased), 202 (Z, erased), 203 (X, erased), 224 (Z,
erased), 232 (Z, erased), 288 (Z, erased), 316 (X), 337 (Z), 340 (X, erased), 362 (Z), 377 (X, erased),
382 (Z, erased), 398 (Z, erased), 423 (X), 429 (Z, erased) and 437 (Z). Erased shots: 6
and 7 (first job); 3, 10, 11, 15, 22, 26, 31, 38 and 40 (second); 0, 15, 20, 24, 33, 34, 35, 36, 37, 43,
44, 47, 54, 59, 60, 64, 67, 68, 69, 73, 76, 80, 85, 90, 93, 95, 105, 106, 116, 125, 129, 130, 142, 143,
145, 148, 152, 154, 157, 159, 160, 161, 165, 178, 184, 187, 190, 199, 201, 202, 203, 205, 207, 211,
212, 213, 216, 224, 225, 232, 238, 239, 240, 242, 244, 245, 248, 251, 265, 267, 268, 278, 280, 285,
288, 290, 304, 305, 306, 311, 319, 330, 331, 340, 353, 361, 368, 373, 376, 377, 382, 384, 385, 387,
393, 398, 399, 403, 408, 412, 414, 427, 429 and 435 (third). The 115 erased shots leave 7 errors in
349 kept shots.

**666 d5, 320 T.** The job allows 6 T-state preparation attempts. Its 23 logical errors are at shots
1, 22, 66, 104, 133 and 231 (Z), 81 (X), 14, 75, 80, 94, 121, 134, 135 and 214 (X, erased) and 38,
51, 63, 105, 125, 158, 183 and 196 (Z, erased); 93 completed shots are erased (4, 5, 6, 7, 9, 11, 14,
18, 23, 28, 29, 30, 32, 34, 37, 38, 39, 40, 46, 48, 50, 51, 52, 53, 54, 57, 63, 64, 65, 72, 73, 75, 76,
77, 80, 93, 94, 95, 96, 97, 100, 102, 105, 114, 115, 119, 120, 121, 122, 123, 125, 126, 130, 131, 134,
135, 140, 143, 148, 150, 152, 154, 155, 158, 161, 164, 165, 171, 174, 175, 178, 179, 180, 183, 186,
187, 189, 191, 194, 196, 200, 202, 203, 206, 209, 214, 215, 225, 229, 233, 246, 247 and 248), leaving
7 errors in 147 kept shots. Shots 2, 42, 118, 128, 129, 145, 163, 167, 182 and 242 are incomplete.

**666 d5, 640 T.** The four jobs allow 6 T-state preparation attempts. The first is still running and
has 28 logical errors, at shots 6, 26, 30, 45, 48, 52, 53, 59, 68, 79, 83, 112 and 118 (X, erased), 47, 94, 96
and 106 (X), 17, 19, 36, 44, 69, 71, 81, 100 and 114 (Z, erased) and 49 and 63 (Z); 72 of its 110 completed
shots are erased (0, 2, 3, 5, 6, 8, 9, 10, 11, 13, 15, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 30, 32,
33, 36, 38, 41, 42, 43, 44, 45, 46, 48, 51, 52, 53, 54, 55, 58, 59, 60, 64, 65, 67, 68, 69, 70, 71, 73, 75, 77,
79, 80, 81, 83, 84, 85, 86, 88, 89, 100, 101, 102, 103, 110, 111, 112, 114, 116 and 118), and shots 1, 37, 39,
40, 50, 74, 76, 82 and 98 are incomplete.
The second was cancelled after 16 shots; it has 3 logical errors, at shots 0 and 6 (X, erased) and 10 (Z),
and erases shots 0, 1, 4, 5, 6, 8, 9, 13 and 15 of its 16 completed shots. The third is complete; it has
1 logical error, at shot 8 (Z, erased), erases shots 4, 6, 7 and 8 of its 8 completed shots, and shot 1 is
incomplete. The fourth is complete; it has 2 logical errors, at shots 0 and 1 (X, erased), erases shots 0, 1, 2
and 3 of its 4 completed shots, and shots 4 and 5 are incomplete. Together, the 89 erased shots leave 7 errors in
49 kept shots.

**666 d5, 1000 T.** Both jobs allow 6 T-state preparation attempts. The first is complete; its 20 logical
errors are at shots 18, 22, 25, 32, 40, 45, 48, 70, 71 and 78 (X, erased), 3, 19 and 37 (X) and 12, 13, 28,
31, 57, 67 and 77 (Z, erased); 50 of its 60 completed shots are erased (4, 6, 9, 11, 12, 13, 14, 15, 16, 18,
22, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 38, 39, 40, 43, 45, 47, 48, 51, 52, 53, 54, 55, 56, 57, 58, 59,
60, 62, 63, 67, 68, 69, 70, 71, 73, 74, 77, 78 and 79), and shots 0, 1, 5, 7, 8, 10, 21, 23, 34, 35, 36,
42, 44, 46, 49, 50, 61, 65, 66 and 76 are incomplete. The second is complete; it has 4 logical errors,
at shots 7, 11, 14 and 19 (X, erased), erases shots 0, 2, 3, 4, 7, 8, 9, 10, 11, 13, 14, 15, 16, 17 and 19 of its
19 completed shots, and shot 12 is incomplete. Together, the 65 erased shots leave 3 errors in 14 kept shots.

## Runs not in the exports

- A 100-shot 488 d5 80 T commissioning run, taken while the machine was being brought up, is
  excluded. It is not shipped; its aggregate counts are 4 logical errors in 94 completed shots
  (fidelity 95.74%, error/T (5.32 ± 2.60) × 10⁻⁴) and 3 errors in 82 kept shots with PS
  ((4.57 ± 2.59) × 10⁻⁴). Including it in the 488 d5 40 and 80 T pool gives Λ = 1.67 (68%:
  1.34–2.07; 95%: 1.11–2.52; p = 0.0060, 2.5σ) without PS and 1.86 (68%: 1.41–2.47; 95%:
  1.11–3.19; p = 0.0081, 2.4σ) with PS.
- Earlier 488 d5 40 T and 80 T jobs from 12 October 2026 stopped partway because of hardware
  degradation (21 of 2000 and 12 of 1000 shots completed) and are not used.
- A 20-shot 488 d5 160 T pilot submitted on 2026-11-03 was terminated, returning one partial shot
  and no logical outcome.

## Definitions

- Error per T: r = (1 − F) / N_T, where F is the fraction of completed shots without a logical
  error. One-sigma error: √(p(1 − p)/n) / N_T, with p = 1 − F over n shots.
- Entanglement fidelity per T: 1 − 1.5 r.
- Erasure post-selection (PS): discard every shot in which the decoder flagged an erasure
  (`decoder_erasures`) in any round.
- Erasure rate per T: q / N_T, where q is the fraction of completed shots with at least one
  erasure (the shots that PS discards). Each erased shot counts once, however many rounds flagged
  an erasure. One-sigma error: √(q(1 − q)/n) / N_T.
- Λ: Steane errors per T over colour-code errors per T, each pooled over the total T exposure of
  the T counts compared. Conditional on the total number of errors, the Steane count is binomial;
  the intervals are the exact (Clopper–Pearson) intervals of that binomial mapped to Λ, and the
  p-value is the one-sided test of Λ > 1.

## Shot duration and preparation retries

Per-shot durations are in `per_shot_timing_T_mirror.json`: the direct `SHOTTIME_NS / 10⁹` of every
recorded shot (not wall-clock acquisition times). Median completed-shot durations, pooled over the
jobs of each export:

| Code | 40 T | 80 T | 160 T |
|---|---|---|---|
| Steane | 4.01 s | 7.97 s | 15.96 s |
| 488 d5 | 16.29 s | 31.94 s | 62.67 s |
| 666 d5 | 14.52 s | 28.53 s | 56.85 s |

Duration roughly doubles with each doubling of the T count; the 488 d5 median time per T gate is 0.407 s, 0.399 s and
0.392 s at 40, 80 and 160 T. A 488 d5 shot takes about four times as long as a Steane shot, and a
666 d5 shot about 9–11% less than a 488 d5 shot at the same T count. The 666 d5 320 T, 640 T
and 1000 T jobs have medians of 111.93 s, 224.22 s and 353.79 s.

Mean T-state preparation retries (`rus_retries`, summed over the N_T + 3 preparations of a Steane
shot or the N_T + 4 of a distance-5 shot), per completed shot and per preparation:

| Code / T | Per shot | Per preparation |
|---|---|---|
| Steane, 40 / 80 / 160 T | 1.18 / 2.41 / 5.09 | 0.028 / 0.029 / 0.031 |
| 488 d5, 40 T (500- / 1500-shot job) | 11.01 / 9.89 | 0.250 / 0.225 |
| 488 d5, 80 / 160 T | 19.64 / 36.98 | 0.234 / 0.226 |
| 666 d5, 40 T (first / second job) | 8.93 / 9.65 | 0.203 / 0.219 |
| 666 d5, 80 / 160 T | 19.14 / 39.77 | 0.228 / 0.243 |
| 666 d5, 320 T | 75.50 | 0.233 |
| 666 d5, 640 T (first / second / third / fourth job) | 152.64 / 149.44 / 141.88 / 164.25 | 0.237 / 0.232 / 0.220 / 0.255 |
| 666 d5, 1000 T (first / second job) | 255.30 / 235.00 | 0.254 / 0.234 |

## Reproducing

The counts above follow from the exports with `fields` from `common.py` (see the mirror example in
the top-level `README.md`), the erasure flag being any nonzero `decoder_erasures` of a shot. Replays
of the recorded shots through the Frontier, Tesseract, BP-OSD and Relay-BP decoders are in
`../mirror_decoder_replay/`, and a timing replay of the Bootstrap decoder is in
`../bootstrap_decoder_timing/`.
