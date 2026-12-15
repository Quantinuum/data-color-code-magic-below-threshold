# Windowed decoder replay of the hardware SU(2) mirror (T-sequence) runs

The completed hardware SU(2) mirror shots (Steane, 4.8.8 d5, 6.6.6 d5) are re-decoded offline. Each
shot's recorded decoder calls are replayed through four decoders that see only the latest *W*
measured blocks, each decision is compared with the one the online Bootstrap decoder made on
hardware, and every decode call is timed. The agreement table of the paper (Suppl. Table 7) is
derived from these files in `README_paper_table.md` and checked in `tables.ipynb`.

## Files

Each file stem `{code}_window{W}_{decoder}_replay_timing` has a JSON summary and a per-shot CSV.
`{decoder}` is `pecos_frontier_nodm_zc` (Frontier), `tesseract`, `bp_osd` or `relay_bp` (Relay-BP). For the 6.6.6
code, the Frontier files are `color666d5_window4_pecos_frontier_nodm_zc_replay_timing_20261203`, a replay of every
completed shot at 40, 80 and 160 T with 8 concurrent processes that gives both the agreement counts and the decoding
times, `..._20261207`, the same replay of every completed shot at 320 T (and of older 640-T downloads), and
`..._640T_20261214` and `..._1000T_20261214`, the same replay of the completed shots at 640 and 1000 T
(Fig. 4b and Suppl. Table 7 of the paper).

| File | SHA-256 |
|---|---|
| `steane_window3_pecos_frontier_nodm_zc_replay_timing.json` | `1db232c1d9115e52259fc1a35d7b0331c93ae9f350b22b8e7a56b82220dd7ea5` |
| `steane_window3_pecos_frontier_nodm_zc_replay_timing.csv` | `70529b73502cce8f627aba65d06329f9594b7f1f2aaea95be58a85b5f318ba42` |
| `steane_window3_tesseract_replay_timing.json` | `9578f45da18956abf7e5d574844ca64703379ac03f172f53a07e9e05a941a8ed` |
| `steane_window3_tesseract_replay_timing.csv` | `cc88843b10065e2215c437cbb0a77dfc18f10b1826ab4706788e1821749dfc45` |
| `steane_window3_bp_osd_replay_timing.json` | `0593da4b1ea861206532ab3ca5e9c07ed387cbde50aaadccd29c0ceec9a898d3` |
| `steane_window3_bp_osd_replay_timing.csv` | `b5eebf1fd7e05c930faaa1f6cca7362fdc577f0814e147763805f9df48bd2e24` |
| `steane_window3_relay_bp_replay_timing.json` | `6ced191be3ba2bf31ff27d2c1af0c198d8b6d85ac7c44c38cba08e2dd67b313b` |
| `steane_window3_relay_bp_replay_timing.csv` | `00b7e734494a7824bac9c4c7b1bffd2f1d48dd269c8c5aacde5ac65795c0bf6a` |
| `color488d5_window4_pecos_frontier_nodm_zc_replay_timing.json` | `ece38252abccfff0db3e783226d4649ab70334df299fc30e98307db2cf2a6db4` |
| `color488d5_window4_pecos_frontier_nodm_zc_replay_timing.csv` | `43f6a331ee5402ee146bfb9f9c19ca2a88a8df3719703e51b7714eff0e391912` |
| `color488d5_window4_tesseract_replay_timing.json` | `06affa6fcc69ef030b8694afee796c0159845744f1cf391a7b99aa8fec0222dd` |
| `color488d5_window4_tesseract_replay_timing.csv` | `68224d9daa941264b4f6f8a05030415a45a4136840d7d5a0e666c57051bda73b` |
| `color488d5_window4_bp_osd_replay_timing.json` | `7accfaca52e60d971d3458cdea422a247b91b670a0da53f4ef1130ab5711277c` |
| `color488d5_window4_bp_osd_replay_timing.csv` | `3a645578ea27ea6e32cc85951115f11ab629661f575ad417e18fa8afe9694dab` |
| `color488d5_window4_relay_bp_replay_timing.json` | `6e32e21ddfafa44dc2a532080e454f94ed55fd64b8daa13da0dc045279d38f02` |
| `color488d5_window4_relay_bp_replay_timing.csv` | `00a70d950da0e742ad3380c9c3ed86efc2d902977ece84d8f4c095568e5a9a9d` |
| `color666d5_window4_tesseract_replay_timing.json` | `91de0fe875a0afc2e13086dbe22c842e562fe9e24bb3bfc3329f1e3b67f170dd` |
| `color666d5_window4_tesseract_replay_timing.csv` | `69beb44472253fa80e8a27e7db047933e428ccd0dd4cd74953ce18a11ad2d8fc` |
| `color666d5_window4_bp_osd_replay_timing.json` | `f7271620dd994c0b7797621906dce3741083e54820f62414db881ad4d4054ddb` |
| `color666d5_window4_bp_osd_replay_timing.csv` | `fddb80700af424c6117517880beda10c711c5ea0f2c543ae2c0eb8bd174721b6` |
| `color666d5_window4_relay_bp_replay_timing.json` | `78760df491c441a32127849d257ab8c413961d37b67389f22566f11cdafcf8b5` |
| `color666d5_window4_relay_bp_replay_timing.csv` | `7c6e651c55591f7c1afd274d67fe56cfee2b7cd03bd2b8d58c6d7ecebb55dd2d` |
| `color666d5_window4_pecos_frontier_nodm_zc_replay_timing_20261203.json` | `a32c9097f346f0c52b8f06186d6753e20287818cda85d769817dfb47a7c522fa` |
| `color666d5_window4_pecos_frontier_nodm_zc_replay_timing_20261203.csv` | `1afe515533508492225c283b5dcddb5098e275c72b37cb716aaf858a7e5c4388` |
| `color666d5_window4_pecos_frontier_nodm_zc_replay_timing_20261207.json` | `f1c9e5869ea84ec9304361d1829be94c33a2dd6806898aecdfbaf8c3c39ddd5b` |
| `color666d5_window4_pecos_frontier_nodm_zc_replay_timing_20261207.csv` | `2d945e4f56e7ee1b08be7d15b5d6de367cdd243cdf9044decdb4f9a6e3624b27` |
| `color666d5_window4_pecos_frontier_nodm_zc_replay_timing_640T_20261214.json` | `225b2cbc9e6eddd0cc6af03eba9e247301c2369b4ddb107501378128e3d4316d` |
| `color666d5_window4_pecos_frontier_nodm_zc_replay_timing_640T_20261214.csv` | `2c0fd1b913a9c700f50a0bb151d8caa19858c989d03a1d72c780adb43e0c2e2a` |
| `color666d5_window4_pecos_frontier_nodm_zc_replay_timing_1000T_20261214.json` | `0e04dae4e722d7197f724ceb9c147dfa3757fc603933e7e8607bb2e50118e8a5` |
| `color666d5_window4_pecos_frontier_nodm_zc_replay_timing_1000T_20261214.csv` | `bae9293d625db1f3f891cdd1aba816201ecfa8da7464e517a5d5d0b09f48732c` |

**CSV**, one row per shot: `code`, `n_t` (number of T injections), `file` (input download) and
`shot` (index among that download's completed shots), `decoder`, `online_error` (1 if the online
run ended with a logical error), `category` (`agree`, `final only` or `earlier`, below),
`replayed_error` (the outcome implied by the replay, empty for `earlier`), `decode_calls`,
`decode_ms_total`, `decode_ms_per_t` (= `decode_ms_total` / `n_t`), `decode_ms_call_mean` and
`decode_ms_call_max`.

**JSON**: the DEM, decoder, timing definition and environment, and per number of T injections
(`results.n_t_<T>`) the inputs with their SHA-256, the completed shots, online errors, the Bootstrap
replay check, and per decoder its settings (`decoder_spec`), the shot categories, error bounds,
quantiles of the time per call, per shot and per T, and the sizes of the window models.
The per-call time arrays named in `per_call_times_file` are not included.

## Method

- **Replay:** each shot's online decode calls are reconstructed from its recorded diagnostics. Each
  call (one per teleportation, of the stabilizer-state blocks and of the T injections, plus the
  final read-out; T + 3 calls per Steane shot and T + 4 at distance 5) is decoded on the syndromes
  of its latest *W* measured blocks, using the window detector error model
  `guppy_qec.dems.get_t_sequence_dem(code, s_gate_schedule, num_leading_blocks)` with default
  error rates. One decoder is built per distinct window model.
- **Window** *W* (`window_size_blocks`): Steane 3 blocks, 4.8.8 d5 and 6.6.6 d5 4 blocks. The window
  models have at most 9 detectors and 175 error mechanisms (Steane, 16 models), 32 and 1,275
  (4.8.8, 25 models), and 36 and 1,577 (6.6.6, 25 models).
- **Check:** the same calls replayed through the online Bootstrap decoder reproduce every online
  decision on every shot of every file (`bootstrap_replay_agree` equals `completed_shots`).
- **Shot categories** (the replay follows the recorded execution branch):
  - `agree`: every logical flip equals the online decoder's, so the outcome is the recorded one;
  - `final only`: only the final read-out flip differs, so the outcome is the recorded one flipped;
  - `earlier`: an earlier flip differs, which would have changed the S corrections applied, so the
    outcome is not determined. The error bounds `errors_low` / `errors_high` count these shots as
    all correct / all wrong.

## Decoders

- **Frontier** (`pecos_frontier_k512_committee`): the native Rust PECOS `FrontierCommittee`, run
  through a locally built PECOS example program `batch_full_dem` (path in `environment.binary`,
  PECOS branch in `decoder_spec.pecos_revision`) on the flattened window models. Settings:
  K = 512, Δ = 10⁹, score α = 0.8, `LogSumExpFloat` metric with integer scale 1024, no merging of
  indistinguishable candidates, no BP scoring, Rust mode `no_dropped_mass_zero_cache`, and a
  committee of two scans, one in deadline column order and one in its reverse.
- **Tesseract, BP-OSD, Relay-BP** (`tesseract`, `bp_osd`, `relay_bp`): qldpc 0.4.1 decoders with default
  arguments (`qldpc.decoders.<name>(...).build_observable_decoder`, called through
  `guppy_qec.decoders.decode_t_sequence_windows`); the Tesseract and BP-OSD backends are tesseract-decoder
  0.1.1.dev20260910235247 and ldpc 2.4.1.

**Timing.** Wall-clock time of each decode call: `time.perf_counter_ns` around
`decode_observables` for the qldpc decoders, Rust `std::time::Instant` around each committee decode
for Frontier. Building window models and decoders is excluded, and each built decoder (qldpc) or
Rust process (Frontier) gets one untimed warm-up decode. The Tesseract and BP-OSD Steane runs used one
process; their distance-5 runs used 10 concurrent processes (chunks of 10 shots for 4.8.8 and 25 for
6.6.6; 8 processes for the 6.6.6 shots added on 24 November). The Relay-BP runs used 8 concurrent
processes with chunks of 25 shots (10 for the 6.6.6 shots added from 30 November), and the Frontier runs
10 concurrent processes (8 for 6.6.6; chunks of 1,000 calls), so their times include contention. All runs used
Python 3.13.14 on an arm64 macOS machine. These are offline replay times, not controller latency.

## Inputs

The `file` names are those of the original hardware downloads; the same shots are in the redacted
exports `../mirror_hardware/{steane,488,666}_t_n_<T>_escalation_cap_1.json.gz`, and the recorded
input SHA-256 is that of the original download.

| Code | T | Input download(s) | Completed shots | Online errors |
|---|---|---|---|---|
| Steane | 40 | `steane_t_n_40_escalation_cap_1.json` | 1,996 | 33 |
| Steane | 80 | `steane_t_n_80_escalation_cap_1.json` | 999 | 34 |
| Steane | 160 | `steane_t_n_160_escalation_cap_1.json` | 497 | 31 |
| 4.8.8 d5 | 40 | `color_488_d5_t_n_40_escalation_cap_1_shots500_20261023.json` (483) + `..._shots1500_20261026.json` (1,475) | 1,958 | 17 |
| 4.8.8 d5 | 80 | `color_488_d5_t_n_80_escalation_cap_1_shots1000_20261026.json` | 963 | 20 |
| 4.8.8 d5 | 160 | `color_488_d5_t_n_160_escalation_cap_1_shots500_20261105.json` | 466 | 15 |
| 6.6.6 d5 | 40 | `color_666_d5_t_n_40_escalation_cap_1_shots2000_20261110_PARTIAL_20261122T2348Z.json` (1,597) + `color_666_d5_t_n_40_escalation_cap_1_shots393_20261122.json` (386) | 1,983 | 19 |
| 6.6.6 d5 | 80 | `color_666_d5_t_n_80_escalation_cap_1_shots1000_20261116.json` | 979 | 22 |
| 6.6.6 d5 | 160 | `color_666_d5_t_n_160_escalation_cap_1_shots500_20261120_PARTIAL_20261121T2125Z.json` (13) + `..._shots485_20261121_PARTIAL_20261122T2356Z.json` (38) + `..._shots444_20261122.json` (413) | 464 | 21 |
| 6.6.6 d5 | 320 | `color_666_d5_t_n_320_escalation_cap_1_shots250_20261125.json` | 240 | 23 |
| 6.6.6 d5 | 640 | `color_666_d5_t_n_640_escalation_cap_1_shots125_20261126_PARTIAL_20261214T0045Z.json` (110) + `..._shots36_20261207_PARTIAL_20261211T1337Z.json` (16) + `..._shots9_20261212.json` (8) + `..._shots6_20261214.json` (4) | 138 | 34 |
| 6.6.6 d5 | 1000 | `color_666_d5_t_n_1000_escalation_cap_1_shots80_20261209.json` (60) + `..._shots20_20261212.json` (19) | 79 | 24 |

Every decoder covers every completed shot of these downloads. At 40, 80, 160 and 320 T they are the
shots of the exports in `../mirror_hardware/`; at 640 and 1000 T they are all 138 and all 79
complete shots of the shipped exports. The
Frontier files ending `_20261203` and `_20261207` also hold older downloads of the 320- and 640-T
jobs, which are not used. The tables below cover 40, 80 and 160 T; `README_paper_table.md` gives the
6.6.6 counts at every length and the pooled Supplementary Table 7 of the paper.

## Agreement with the online decoder and logical errors

Errors are low–high bounds from the `earlier` shots (a single number when there are none).

| Code | T | Decoder | Shots | Online errors | Agree | Final only | Earlier | Errors |
|---|---|---|---|---|---|---|---|---|
| Steane | 40 | Frontier | 1,996 | 33 | 1,996 | 0 | 0 | 33 |
| Steane | 40 | Tesseract | 1,996 | 33 | 1,996 | 0 | 0 | 33 |
| Steane | 40 | BP-OSD | 1,996 | 33 | 1,773 | 1 | 222 | 25–247 |
| Steane | 40 | Relay-BP | 1,996 | 33 | 1,761 | 1 | 234 | 22–256 |
| Steane | 80 | Frontier | 999 | 34 | 999 | 0 | 0 | 34 |
| Steane | 80 | Tesseract | 999 | 34 | 995 | 0 | 4 | 33–37 |
| Steane | 80 | BP-OSD | 999 | 34 | 786 | 0 | 213 | 22–235 |
| Steane | 80 | Relay-BP | 999 | 34 | 773 | 0 | 226 | 17–243 |
| Steane | 160 | Frontier | 497 | 31 | 497 | 0 | 0 | 31 |
| Steane | 160 | Tesseract | 497 | 31 | 495 | 0 | 2 | 31–33 |
| Steane | 160 | BP-OSD | 497 | 31 | 300 | 0 | 197 | 13–210 |
| Steane | 160 | Relay-BP | 497 | 31 | 288 | 0 | 209 | 8–217 |
| 4.8.8 d5 | 40 | Frontier | 1,958 | 17 | 1,939 | 1 | 18 | 14–32 |
| 4.8.8 d5 | 40 | Tesseract | 1,958 | 17 | 1,942 | 1 | 15 | 13–28 |
| 4.8.8 d5 | 40 | BP-OSD | 1,958 | 17 | 1,860 | 0 | 98 | 10–108 |
| 4.8.8 d5 | 40 | Relay-BP | 1,958 | 17 | 1,803 | 0 | 155 | 9–164 |
| 4.8.8 d5 | 80 | Frontier | 963 | 20 | 947 | 0 | 16 | 16–32 |
| 4.8.8 d5 | 80 | Tesseract | 963 | 20 | 941 | 0 | 22 | 13–35 |
| 4.8.8 d5 | 80 | BP-OSD | 963 | 20 | 867 | 0 | 96 | 8–104 |
| 4.8.8 d5 | 80 | Relay-BP | 963 | 20 | 804 | 1 | 158 | 9–167 |
| 4.8.8 d5 | 160 | Frontier | 466 | 15 | 446 | 0 | 20 | 9–29 |
| 4.8.8 d5 | 160 | Tesseract | 466 | 15 | 451 | 0 | 15 | 11–26 |
| 4.8.8 d5 | 160 | BP-OSD | 466 | 15 | 376 | 0 | 90 | 8–98 |
| 4.8.8 d5 | 160 | Relay-BP | 466 | 15 | 342 | 0 | 124 | 8–132 |
| 6.6.6 d5 | 40 | Frontier | 1,983 | 19 | 1,964 | 0 | 19 | 12–31 |
| 6.6.6 d5 | 40 | Tesseract | 1,983 | 19 | 1,965 | 0 | 18 | 12–30 |
| 6.6.6 d5 | 40 | BP-OSD | 1,983 | 19 | 1,891 | 3 | 89 | 11–100 |
| 6.6.6 d5 | 40 | Relay-BP | 1,983 | 19 | 1,867 | 2 | 114 | 12–126 |
| 6.6.6 d5 | 80 | Frontier | 979 | 22 | 960 | 1 | 18 | 17–35 |
| 6.6.6 d5 | 80 | Tesseract | 979 | 22 | 963 | 1 | 15 | 18–33 |
| 6.6.6 d5 | 80 | BP-OSD | 979 | 22 | 861 | 1 | 117 | 9–126 |
| 6.6.6 d5 | 80 | Relay-BP | 979 | 22 | 853 | 0 | 126 | 12–138 |
| 6.6.6 d5 | 160 | Frontier | 464 | 21 | 442 | 0 | 22 | 16–38 |
| 6.6.6 d5 | 160 | Tesseract | 464 | 21 | 443 | 0 | 21 | 15–36 |
| 6.6.6 d5 | 160 | BP-OSD | 464 | 21 | 378 | 0 | 86 | 10–96 |
| 6.6.6 d5 | 160 | Relay-BP | 464 | 21 | 344 | 0 | 120 | 6–126 |

## Decoding time

Per decode call and per T (per-shot total ÷ T), ms. More than half of the Frontier calls take
under 1 µs.

| Code | T | Decoder | Calls | Call median | Call mean | Call p95 | Call max | Per T median | Per T p95 |
|---|---|---|---|---|---|---|---|---|---|
| Steane | 40 | Frontier | 85,828 | <0.001 | 0.224 | 2.83 | 9.80 | 0.216 | 0.709 |
| Steane | 40 | Tesseract | 85,828 | 0.00229 | 0.0530 | 0.604 | 2.46 | 0.0520 | 0.161 |
| Steane | 40 | BP-OSD | 85,828 | 0.0192 | 0.0353 | 0.0418 | 2.12 | 0.0228 | 0.108 |
| Steane | 40 | Relay-BP | 85,828 | 0.00571 | 0.00633 | 0.00829 | 0.514 | 0.00614 | 0.00980 |
| Steane | 80 | Frontier | 82,917 | <0.001 | 0.232 | 2.84 | 12.0 | 0.220 | 0.553 |
| Steane | 80 | Tesseract | 82,917 | 0.00221 | 0.0539 | 0.602 | 2.65 | 0.0515 | 0.130 |
| Steane | 80 | BP-OSD | 82,917 | 0.0192 | 0.0346 | 0.0418 | 1.95 | 0.0227 | 0.0868 |
| Steane | 80 | Relay-BP | 82,917 | 0.00567 | 0.00629 | 0.00779 | 0.485 | 0.00600 | 0.00876 |
| Steane | 160 | Frontier | 81,011 | <0.001 | 0.260 | 2.88 | 5.84 | 0.260 | 0.478 |
| Steane | 160 | Tesseract | 81,011 | 0.00225 | 0.0585 | 0.601 | 2.72 | 0.0578 | 0.106 |
| Steane | 160 | BP-OSD | 81,011 | 0.0190 | 0.0384 | 0.0419 | 2.47 | 0.0401 | 0.0801 |
| Steane | 160 | Relay-BP | 81,011 | 0.00567 | 0.00653 | 0.00856 | 0.611 | 0.00629 | 0.00866 |
| 4.8.8 d5 | 40 | Frontier | 86,152 | <0.001 | 23.7 | 67.5 | 158 | 26.1 | 43.4 |
| 4.8.8 d5 | 40 | Tesseract | 86,152 | 0.00308 | 6.79 | 19.0 | 3,460 | 4.97 | 24.2 |
| 4.8.8 d5 | 40 | BP-OSD | 86,152 | 0.0260 | 8.39 | 130 | 191 | 7.11 | 27.6 |
| 4.8.8 d5 | 40 | Relay-BP | 86,152 | 0.0444 | 0.349 | 1.51 | 540 | 0.212 | 0.918 |
| 4.8.8 d5 | 80 | Frontier | 80,892 | <0.001 | 22.6 | 62.9 | 136 | 23.6 | 35.0 |
| 4.8.8 d5 | 80 | Tesseract | 80,892 | 0.00296 | 7.16 | 18.5 | 4,960 | 4.93 | 22.1 |
| 4.8.8 d5 | 80 | BP-OSD | 80,892 | 0.0252 | 8.72 | 130 | 174 | 8.30 | 21.5 |
| 4.8.8 d5 | 80 | Relay-BP | 80,892 | 0.0448 | 0.397 | 1.94 | 557 | 0.256 | 0.830 |
| 4.8.8 d5 | 160 | Frontier | 76,424 | <0.001 | 23.7 | 67.1 | 151 | 24.2 | 33.1 |
| 4.8.8 d5 | 160 | Tesseract | 76,424 | 0.00296 | 6.88 | 17.9 | 6,240 | 5.08 | 18.2 |
| 4.8.8 d5 | 160 | BP-OSD | 76,424 | 0.0247 | 8.60 | 130 | 268 | 8.32 | 16.9 |
| 4.8.8 d5 | 160 | Relay-BP | 76,424 | 0.0450 | 0.442 | 2.06 | 540 | 0.284 | 1.01 |
| 6.6.6 d5 | 40 | Frontier | 87,252 | <0.001 | 29.9 | 72.7 | 99.0 | 32.4 | 52.1 |
| 6.6.6 d5 | 40 | Tesseract | 87,252 | 0.00396 | 12.7 | 30.6 | 8,440 | 8.40 | 46.0 |
| 6.6.6 d5 | 40 | BP-OSD | 87,252 | 0.0282 | 16.1 | 214 | 309 | 15.6 | 49.1 |
| 6.6.6 d5 | 40 | Relay-BP | 87,252 | 0.0580 | 0.756 | 3.11 | 706 | 0.319 | 1.68 |
| 6.6.6 d5 | 80 | Frontier | 82,236 | <0.001 | 31.9 | 72.6 | 93.4 | 33.2 | 47.6 |
| 6.6.6 d5 | 80 | Tesseract | 82,236 | 0.00387 | 13.4 | 30.8 | 6,970 | 8.96 | 44.4 |
| 6.6.6 d5 | 80 | BP-OSD | 82,236 | 0.0284 | 17.7 | 214 | 269 | 16.9 | 40.9 |
| 6.6.6 d5 | 80 | Relay-BP | 82,236 | 0.0587 | 0.752 | 3.24 | 722 | 0.415 | 1.52 |
| 6.6.6 d5 | 160 | Frontier | 76,096 | <0.001 | 33.1 | 73.9 | 198 | 33.8 | 46.4 |
| 6.6.6 d5 | 160 | Tesseract | 76,096 | 0.00408 | 15.9 | 32.9 | 17,700 | 10.9 | 44.2 |
| 6.6.6 d5 | 160 | BP-OSD | 76,096 | 0.0293 | 19.2 | 214 | 675 | 18.8 | 37.5 |
| 6.6.6 d5 | 160 | Relay-BP | 76,096 | 0.0580 | 0.787 | 3.33 | 750 | 0.482 | 3.59 |

The call p95 is the typical upper end of a single call. At distance 5 the call max is at most 3.2 times
the p95 for Frontier and BP-OSD, whereas Tesseract and Relay-BP have long tails: 3% (4.8.8) and 9% (6.6.6)
of the Tesseract shots contain a call over 1 s, and the slowest Relay-BP calls, 0.54 to 0.75 s, are 220 to
360 times its p95.
