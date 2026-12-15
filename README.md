# Data and code for "Magic gates below the color code threshold"

This folder accompanies the paper. It holds the raw data of every hardware experiment, the detector error models
with which the logical-memory experiments were decoded, the simulation results, and the code that redraws every
plotted figure and checks the reported numbers against these data. Run the code examples below
from this folder.

| Path | Contents |
|---|---|
| `raw_data/` | Hardware records, detector error models, decoder outputs, execution and decoding times, and simulation results (below) |
| `figure_data/` | Smaller snapshots (JSON) derived from the raw data, from which the figures are drawn |
| `main_figures.ipynb`, `supplementary_figures.ipynb`, `tables.ipynb` | Figures and numbers of the paper, saved with their outputs |
| `common.py` | Code shared by the notebooks |
| `requirements.txt` | Python packages |

The large hardware exports are gzip-compressed: Python reads them directly with `gzip.open`, and `gunzip -k <file>`
restores the JSON export. Absolute paths on the machines where the data were produced, which some provenance fields
and notes record, start with the placeholder `<workspace>/`.

## Licensing

Original code is licensed under the [Apache License 2.0](LICENSES/Apache-2.0.txt).
Original data and documentation are licensed under [CC BY 4.0](LICENSES/CC-BY-4.0.txt).
See [LICENSE.md](LICENSE.md) for notebook content and attribution, and
[Third-party notices](THIRD_PARTY_NOTICES.md) for dependencies and source acknowledgments.

## Hardware experiments

All experiments ran on the Quantinuum Helios-1 trapped-ion processor; the kickback tomography was also run on its
emulator, Helios-1E.

| Experiment | Folder in `raw_data/` | Recorded shots | Complete shots |
|---|---|---|---|
| Logical memory with 40 and 80 teleportations (Fig. 2) | `memory_hardware/` | Steane 4,000; 4.8.8 7,000; 6.6.6 6,650 | 3,994; 6,883; 6,244 |
| SU(2) mirror circuits with 40, 80 and 160 T gates (Figs. 1 and 3), and 320, 640 and 1000 for 6.6.6 | `mirror_hardware/` | Steane 2,000, 1,000, 500; 4.8.8 2,000, 1,000, 500; 6.6.6 2,000, 1,000, 500, 250, 150, 100 | 1,996, 999, 497; 1,958, 963, 466; 1,983, 979, 464, 240, 138, 79 |
| Kickback tomography of the Steane magic state (Fig. 3a) | `kickback_tomography/` | 50,000 on hardware, 500,000 on Helios-1E | 38,929 and 421,222 accepted |

### Shot records

Every shot of the memory and mirror experiments is a list of `[tag, value]` pairs in the order the program emitted
them; a tag emitted several times (once per teleportation, for example) appears several times. Group them by tag:

```python
import gzip, json
from common import fields  # fields(record) -> {tag: [values in emission order]}

memory = [fields(r) for r in json.load(gzip.open("raw_data/memory_hardware/488_d5_new_injection_40.json.gz"))]
export = json.load(gzip.open("raw_data/mirror_hardware/488_t_n_40_escalation_cap_1.json.gz"))
mirror = [fields(r) for item in export["items"] for r in item["response"]["data"]["attributes"]["results"]]
```

A `measurements` value is the bit-packed read-out of one code block: bit i is qubit i, with the qubit labels of
Supplementary Fig. 1. `LATTICE_CODES` in `common.py` lists the faces (stabilizers) and the support of the logical
operators in these labels.

### Logical memory: `raw_data/memory_hardware/`

Files `steane_{r}_injection_dd_new`, `488_d5_new_injection_{r}` and `666_d5_new_injection_{r}` for r = 40 and 80
teleportations, with later acquisitions in the files ending `_v2` (and `_v3` at distance 5). Each file is a list of
shots with the tags

- `shot_id`; `initial_state_is_1` and `initial_basis_is_x`: the input state (|0>, |1>, |+> or |->), chosen at random
  from the shot index;
- `retries`, one per preparation (the initial |0>_L and the stabilizer state of each teleportation, r + 1 in total):
  the number of rejected attempts before the accepted one, at most two;
- `measurements`: one word per teleportation, alternating X-type (even index) and Z-type (odd index) syndrome
  extraction, then the final read-out of the data block (r + 1 words).

A shot is complete when it has r + 1 `retries` and its `measurements`; otherwise a preparation failed in all three
attempts and the shot ended. The records hold no logical outcome: it follows from decoding, below.

### Detector error models of the memory: `raw_data/memory_dems/`

`{steane,color488d5,color666d5}_r{40,80}_memory_{Z,X}_pecos_verified_once.dem` is one Stim detector error model per
code, number of teleportations and input basis, each with a `.dem.json` file of metadata. The models were generated
with PECOS from a circuit-level noise model with fixed rates that were not fitted to the data (field `noise`:
depolarizing errors with probability 2.5e-5 after single-qubit and 8e-4 after two-qubit gates, preparation and
measurement errors 8e-4, and idling Z errors of probability 1.89e-4 per two-qubit-gate duration), and they include
only accepted preparation attempts. Frontier and Tesseract decoded the memory experiments with these models (Fig. 2
and Supplementary Table 1).

`{steane,color488d5,color666d5}_r{40,80}_memory_{Z,X}_device_unaware.dem` are the device-unaware models of
Supplementary Fig. 11, for the same codes, lengths and bases. Each block is prepared without error and then undergoes a
CSS code-capacity channel, in which every single-qubit X, Y or Z error and every two-qubit error X_a Z_b with a != b
occurs independently with probability p = 1e-3, and every physical two-qubit gate between consecutive blocks is
followed by two-qubit depolarizing noise of total probability p2 = 1e-3 (field `noise`). They have no measurement,
idling or single-qubit-gate errors and no verification detectors, and were built with Stim from the noise model of
the T-sequence detector error model of guppy-qec at its default rates. Frontier, with the settings below, decoded every
complete memory shot with them; the failures, and the detection events of the hardware and of both models, are in
`figure_data/memory_device_unaware_dem.json`, and `tables.ipynb` recomputes the detection events from
`memory_hardware/` and the models.

Frontier ([github.com/aleverrier/frontier](https://github.com/aleverrier/frontier), arXiv:2606.20513) used its
forward/backward committee with the pruning parameters K = 512 and Delta = 1e9: at each step it keeps at most the 512
highest-scoring boundary states, and Delta = 1e9 switches off the pruning by score gap. All other options have their
default values. Global Frontier (Fig. 2) decodes the full record of each shot at once; windowed Frontier
(Supplementary Table 1) decodes eight measured blocks at a time and keeps the corrections of the first two.

The detectors are ordered by block, over the r + 1 measured blocks. Each block has V verification detectors followed
by R parity checks (`num_verification_bits_per_block` and `num_stabilizers_per_block`: 1 and 3 for Steane, 9 and 8
for 4.8.8, 13 and 9 for 6.6.6; V = 0 in the device-unaware models). Parity check k of block b is the parity of `measurements` word b over face k, in the
order of `LATTICE_CODES[...]["faces"]`, and has detector index (V + R) b + V + k. The verification detectors are 0,
since every recorded preparation was accepted. The single observable is the logical value: `initial_state_is_1`
plus the parities of the logical support over the blocks listed in `observable_blocks`. A decoder fails on a shot when
its predicted observable differs from this value. This construction reproduces the number of detection events and
the logical value of every complete memory shot used in the original decoding. The example below decodes the 4.8.8
shots with 40 teleportations and Z-basis inputs with Tesseract (`pip install tesseract-decoder`) and finds 1 failure
in 1,976 shots, as in Supplementary Table 1:

```python
import gzip, json
import numpy as np
import stim
from common import LATTICE_CODES, LATTICE_KEYS, fields

code, prefix, rounds, basis = "488", "color488d5", 40, "Z"
stem = f"raw_data/memory_dems/{prefix}_r{rounds}_memory_{basis}_pecos_verified_once"
dem = stim.DetectorErrorModel.from_file(stem + ".dem")
meta = json.load(open(stem + ".dem.json"))
V, R = meta["num_verification_bits_per_block"], meta["num_stabilizers_per_block"]
faces, logical = LATTICE_CODES[LATTICE_KEYS[code]]["faces"], LATTICE_CODES[LATTICE_KEYS[code]]["logical"]


def parity(word, qubits):
    return sum(word >> q & 1 for q in qubits) % 2


shots = []  # (detection events, logical value) of every complete shot with this input basis
for name in ("488_d5_new_injection_40", "488_d5_new_injection_40_v2", "488_d5_new_injection_40_v3"):
    for record in json.load(gzip.open(f"raw_data/memory_hardware/{name}.json.gz")):
        shot = fields(record)
        words = shot["measurements"]
        if len(shot["retries"]) != rounds + 1 or not words:
            continue  # a preparation failed in every attempt
        if ("X" if shot["initial_basis_is_x"][0] else "Z") != basis:
            continue
        events = np.zeros(dem.num_detectors, dtype=bool)
        for block, word in enumerate(words):
            for k, face in enumerate(faces):
                events[(V + R) * block + V + k] = parity(word, face)
        value = shot["initial_state_is_1"][0]
        for block in meta["observable_blocks"]:
            value ^= parity(words[block], logical)
        shots.append((events, value))

from tesseract_decoder import tesseract

decoder = tesseract.TesseractDecoder(tesseract.TesseractConfig(dem=dem))
failures = sum(int(np.ravel(decoder.decode(events))[0]) != value for events, value in shots)
print(len(shots), "shots,", failures, "logical failure(s)")
```

### SU(2) mirror circuits: `raw_data/mirror_hardware/`

`{steane,488,666}_t_n_{N_T}_escalation_cap_1.json.gz` for N_T = 40, 80 and 160 T gates, and `666_t_n_{320,640,1000}_escalation_cap_1.json.gz`, hold the Helios-1 job
exports; the shots are in `items[i]["response"]["data"]["attributes"]["results"]`, with the jobs of one length in
order. The second 4.8.8 job with 40 gates and the later 6.6.6 jobs repeat circuits of the first job of the same
length. The 6.6.6 runs at 320, 640 and 1000 gates allow six T-state preparation attempts.
At the December 14 snapshot the 320-gate job and both 1000-gate jobs had finished. Of the four 640-gate jobs,
the first was still running, the second was cancelled after 16 shots and the last two had finished.
Fig. 1c shows these runs alongside the shorter sequences. The headline fits use 40, 80 and 160 gates, the lengths
measured in all three codes. The paper also reports a separate 6.6.6 fit to all six lengths.

The colour-code exports list their jobs in `jobs` and `sources`; the Steane exports have a `job` key, and the
Steane 160 T export merges four 125-shot jobs into one item, listed in `source_jobs`. The user-account records, the
job, project and program identifiers and the API links of the job service were removed from the exports;
`REDACTION.md` in this folder lists what was removed and the hashes of the original and redacted files.
`README_postprocess.md` describes the post-processing of each job: the jobs table, the post-selection and erasure
rates, the Λ tables and the runs left out. A 100-shot 4.8.8 80 T commissioning run taken during machine bring-up is
excluded and not shipped (4 failures in 94 complete shots). The tags of a shot are

- `shot_id`; `initial_state_is_1` and `initial_basis_is_x`: the input state;
- `dagger_flags_forward`: N_T/2 bits that select T or T† for each gate of the forward half of the random sequence;
  the second half applies its inverse;
- `rus_retries`, one per preparation (N_T + 3 for Steane and N_T + 4 at distance 5: stabilizer states for the first
  two or three and for the middle one, magic states for the T gates): the number of rejected attempts before the
  accepted one, with at most 3 attempts in the Steane code and 5 at distance 5 (6 in the 6.6.6 jobs with 320, 640
  and 1000 gates);
- per teleportation and for the final read-out: `measurement_basis_is_x`, `measurements` (the read-out of the measured
  block), and the outputs of the bootstrap decoder that ran on Helios-1: `decoder_flips` (the correction it applied),
  `decoder_erasures` (1 when it found no unique correction and used the lookup table; such shots are called flagged)
  and `decoder_flags` (its status);
- `outcome`: 1 when the final read-out disagrees with the input state, that is, a logical failure. It is missing when
  a magic-state preparation failed in every attempt.

The logical outcome of each shot was decided by the bootstrap decoder during the run, so the mirror results need no
offline decoding. This code counts the complete shots and failures of every experiment (Supplementary Table 5) and the
infidelity per T gate of each length, from F_mirror = 1/2 + (1/2)(1 - 4 eps_T / 3)^N_T with F_mirror the fraction of
complete shots without failure. The paper's rates fit this decay, with an amplitude A <= 1/2 in place of 1/2, across
the lengths of a code (see `mirror_fit` in `common.py`). The one-sigma intervals hold the fitted amplitudes fixed
and use an increase of 0.5 in the negative log-likelihood. For a suppression ratio, the fit reoptimizes the
distance-5 rate at each ratio. These intervals exclude uncertainty in the amplitudes.

```python
import gzip, json
from common import fields

for code in ("steane", "488", "666"):
    lengths = (40, 80, 160, 320, 640, 1000) if code == "666" else (40, 80, 160)
    for n_t in lengths:
        export = json.load(gzip.open(f"raw_data/mirror_hardware/{code}_t_n_{n_t}_escalation_cap_1.json.gz"))
        shots = [fields(r) for item in export["items"] for r in item["response"]["data"]["attributes"]["results"]]
        complete = [shot for shot in shots if "outcome" in shot]
        failures = sum(shot["outcome"][0] for shot in complete)
        print(f"{code} N_T = {n_t}: {len(shots)} recorded, {len(complete)} complete, {failures} failures, "
              f"eps_T = {0.75 * (1 - (1 - 2 * failures / len(complete)) ** (1 / n_t)):.2e}")
```

### Kickback tomography: `raw_data/kickback_tomography/`

`hardware_results/Bitstrings/` holds five hardware jobs of 10,000 shots and `emulator_results/Bitstrings/` fifty
Helios-1E batches of 10,000 shots. Each shot gives the measured bits of every stage: `prep` (5 bits), `cult1` and
`cult2` (4 each), `syn1` and `syn2` (6 each) and `data` (7, the final read-out). `emulator_results/kickback_t_2round.py`
is the Guppy program of both datasets; running it needs `guppylang` and `guppy_qec`, which are not shipped. The
`job_results/` folders hold per-file result summaries: in `emulator_results/job_results/`,
`results_kickback_t_2round_ch_sample_5_partial.json` is a partial summary of batch 49 (`..._batch_49.json`), and the
two `summary_*.json` files cover batches 0-9 and 10-48. The counts below come from the `Bitstrings/` files.

The analysis code `misc/postprocess_ch.py` applies the acceptance cuts and counts the errors. For the hardware shots
it prints 50,000 shots, 47,971, 40,131 and 39,401 after the successive cuts, and 38,929 accepted shots without error
(Supplementary Table 3):

```python
import gzip, json, sys
from pathlib import Path

sys.path.insert(0, "raw_data/kickback_tomography/misc")
from postprocess_ch import analyze_2round

folder = Path("raw_data/kickback_tomography/hardware_results/Bitstrings")
shots = [shot for path in sorted(folder.glob("*.json.gz")) for shot in json.load(gzip.open(path))]
stats = analyze_2round(shots, label="Helios-1")
```

`python raw_data/kickback_tomography/hardware_results/postprocessing_kickback_hardware.py` does the same from the
command line and prints a per-file table and the pooled counts; given the files of `emulator_results/Bitstrings/` it
finds 421,222 accepted shots of 500,000 with 4 errors, and `--save DIR` writes the per-file and pooled counts to DIR.

### Execution and decoding times (Fig. 4 and Supplementary Tables 7 and 8)

| Path in `raw_data/` | Contents |
|---|---|
| `memory_shot_timing/` | Hardware execution time of every recorded memory shot: `per_shot_timing_memory.json` for the first acquisition of each dataset, and one CSV per later acquisition in `steane/`, `color_488/` and `color_666/`, which also gives the gate counts of each shot |
| `mirror_hardware/per_shot_timing_T_mirror.json` | Hardware execution time of every recorded mirror shot, per job |
| `memory_decoder_timing/` | Windowed Frontier (K = 512, windows of 3 blocks for Steane and 4 at distance 5) on every complete memory shot: prediction and decoding time per teleportation (`rust_frontier_windowed_*_nodm.csv`, run on a laptop), and the streaming Frontier compiled to WebAssembly and run on the Helios-1 control system (`streaming_frontier_wasm_memory_per_shot.csv`: one forward decoder per shot, same windows advanced by two blocks; `wasm_ms_per_teleportation` is the summed execution time of its calls divided by the number of teleportations) |
| `bootstrap_decoder_timing/` | The compiled bootstrap decoder replayed on the recorded decoder calls of every mirror shot at 40, 80 and 160 T, with timing of every call: Steane and 4.8.8 in `results/`, and 6.6.6 in `results_666/`, a rerun on the same laptop (`results/` also holds an earlier replay of the first 705 shots of the 6.6.6 40 T export); the 6.6.6 shots at 320 T in `results_666_320_640/`, a later rerun on the same laptop, and at 640 and 1000 T in `results_666_640/` and `results_666_1000/`, runs of 14 Dec on the same laptop (Fig. 4b). Every replayed output matches the hardware decision. `README.md` and `METHOD.md` there describe the method |
| `mirror_decoder_replay/` | Windowed replay of the complete mirror shots (windows of 3 blocks for Steane and 4 at distance 5) through Frontier (K = 512, forward/backward committee), and through Tesseract, BP-OSD and Relay-BP of `qldpc` with default arguments: a JSON summary and a per-shot CSV per code and decoder |

The decoder replays are offline runs on an arm64 macOS machine, not latencies of the hardware controller. The
replays of `mirror_decoder_replay/` cover every complete shot: Steane 1,996, 999 and 497 at 40, 80 and 160 T, 4.8.8
1,958, 963 and 466, and 6.6.6 1,983, 979 and 464, and also 240 at 320 T, 138 at 640 T and 79 at 1000 T; Supplementary Table 7 pools the 6.6.6 shots over all six lengths. For 6.6.6, the Frontier replay at 40, 80 and 160 T is the file ending `_20261203`, at 320 T the file ending `_20261207` (both also hold older downloads of the longer jobs), and at 640 and 1000 T the files ending `_640T_20261214` and `_1000T_20261214`. `README_paper_table.md` there derives Supplementary Table 7 from
the CSVs; the per-call time arrays named in the JSON files are not shipped. Rerunning the bootstrap replay (`bootstrap_decoder_timing/scripts/`, input
`raw_data/mirror_hardware/*.json.gz`) needs macOS, Python 3.11 or later and `guppy_qec` with `guppylang`,
`selene-sim` and `selene-hugr-qis-compiler`, which are not in `requirements.txt`.

For Supplementary Table 8, the 6.6.6 bootstrap median of 15 µs per individual T-gate decode uses 308,680
decodes from complete shots at 40, 80, 160 and 320 gates. The 640- and 1000-gate exports provide per-shot totals
and timing summaries for the remaining 167,320 T-gate decodes. Those summaries cannot recover the six-length
median of individual decodes. The per-shot timing analysis covers all six lengths, and the reported 6.6.6
maximum decode times are upper bounds.

## Frontier post-selection: `raw_data/frontier_postselection/data/`

For every complete mirror shot (`t_sequence/`) and memory shot (`memory/`), these files give the Frontier uncertainty
`r_D` of the applied correction and the logical outcome; the `fields` entry of each file describes all per-shot
fields. Frontier decodes each mirror shot on its own PECOS detector error model with the noise model of the memory experiments (see `raw_data/frontier_postselection/README.md`). The 6.6.6 jobs at 320, 640 and 1000 T are not scored. Post-selection discards, of the n shots of an experiment, the floor(q_star N_T n) shots with the largest `r_D`
(q_star = 2e-4, ties in acquisition order) and recounts the failures. This code reproduces Supplementary Table 9:

```python
import json, math
import numpy as np

for name in ("steane_t40", "steane_t80", "steane_t160", "488_t40", "488_t80", "488_t160", "666_t40", "666_t80",
             "666_t160"):
    run = json.load(open(f"raw_data/frontier_postselection/data/t_sequence/{name}.json"))
    n_t, r_D = run["n_t"], np.array(run["shots"]["r_D"])
    errors = np.array(run["shots"]["logical_error"])
    discard = math.floor(run["q_star"] * n_t * len(r_D))
    kept = errors[np.argsort(-r_D, kind="stable")][discard:]
    eps = 0.75 * (1 - (1 - 2 * errors.mean()) ** (1 / n_t))
    eps_kept = 0.75 * (1 - (1 - 2 * kept.mean()) ** (1 / n_t))
    print(f"{name}: {len(errors)} shots, {errors.sum()} failures, eps_T = {eps:.2e}; "
          f"post-selected: {len(kept)} shots, {kept.sum()} failures, eps_T = {eps_kept:.2e}")
```

The memory files have the same format, with `n_injections` in place of `n_t`; their per-shot `retries` is the largest
retry count over the shot's `n_injections + 1` preparations. `python raw_data/frontier_postselection/paper_numbers.py`
prints the counts of Supplementary Table 9, a `Lambda_T` from pooled failure counts (the paper's comes from the
decay fit, recomputed in `tables.ipynb`) and the comparison with erasure filtering from
`raw_data/frontier_postselection/data/t_sequence/all_experiments.json`.
The other scripts in `raw_data/frontier_postselection/` record how the files were made; their decoder inputs are not
shipped.

## Simulations: `raw_data/simulations/`

`ZLD_benchmark/` holds the circuits (`circuits/state/*.tsim`, in SymFT text format), the simulation code and one JSON
file per run in `results/` (shots, accepted shots, logical failures, noise rates, seed); its `README.md` describes the
runs. The paper uses `results/state` and `results/gate`, with the validation noise model of the Supplementary
Information; `figure_data/` also stores the counts of `results/state_ali` (device-inspired noise,
`state.py --noise ali`), which `tables.ipynb` recounts but no figure uses. `python summarize.py` in `ZLD_benchmark/`
tabulates every result file. The 4.8.8 magic-state circuit run on hardware is `circuits/state/variant_1715_reset.tsim`.
The 6.6.6 one is `swarm_1915_best_export/circuit_e7760a0_reset_enforced.tsim`, with the same gates as
`circuits/state/researcher199_1915_reset.tsim`; its state-preparation point comes from the error-rate scan in
`swarm_1915_best_export/FINDINGS_e7760a0_fault_tolerance.md` and has no file in `results/state`, while its gate run is
in `results/gate`. Rerunning the simulations needs SymFT (`pip install symft==0.1.1`, Linux x86_64).

## Data snapshots: `figure_data/`

| File | Contents |
|---|---|
| `experimental_rotation_results.json` | Counts of the mirror experiments per code and length (recorded, complete, failures, flagged, erasure-filtered) and of the kickback tomography |
| `memory_decoder_results.json` | Complete shots and logical failures per memory dataset and input basis for each decoder (global and windowed Frontier and Tesseract, per-block lookup table), the window-size sweep and erasure-filtered counts |
| `t_frontier_postselection.json`, `memory_frontier_postselection.json` | Ranks of the failed shots when the shots are sorted by Frontier uncertainty; the figure notebooks rebuild them from `raw_data/frontier_postselection/` |
| `rotation_characterization_results.json` | Kickback tomography counts on hardware and on Helios-1E |
| `rotation_synthesis_results.json` | T count and synthesis error of every synthesized rotation (gridsynth and trasyn) |
| `t_simulation_results.json` | Integer counts of the simulations and the resources of the simulated circuits |

`tables.ipynb` recounts the hardware and simulation counts of these files from `raw_data/`.

## Figures and numbers

| Notebook | Contents |
|---|---|
| `main_figures.ipynb` | Figs. 1c,d, 2, 3 and 4 |
| `supplementary_figures.ipynb` | Supplementary Figs. 1, 2, 7-11, 17, 18 and 20-23 |
| `tables.ipynb` | Recount of the raw data, the mirror decay fit, and comparisons with the main text and Supplementary Tables 1-11 |

```bash
python3.11 -m venv env && env/bin/pip install -r requirements.txt
env/bin/jupyter lab      # open a notebook and run all cells, or run all three without opening them:
env/bin/jupyter nbconvert --to notebook --execute --inplace main_figures.ipynb supplementary_figures.ipynb tables.ipynb
```

The notebooks are saved with their outputs, so they can be read without running them. `tables.ipynb` compares 221
numbers and table rows with the paper at its printed precision and stops with an error if one differs.
