# Local Bootstrap replay timing

This folder contains a local-only benchmark for the supplied hardware T-mirror exports.
It uses the actual Guppy Bootstrap decoder from the guppy-qec checkout, not a Python rewrite.
No input export or repository source is modified, and no credentials, Nexus calls, hardware submissions, or remote simulators are used.

## Execution and clocks

The Python runner reconstructs each shot's recorded decode/update calls using the repository helper.
It compiles a classical Guppy replay wrapper using the matching code and escalation cap from each filename.
The recorded inputs are compile-time constants, as in the repository's standard replay.
Reserved `output` clock markers bracket the decoder call in the Guppy wrapper.
Only those marker calls are replaced by native clock operations in the generated LLVM file; the generated decoder instructions are left unchanged.
The runner keeps the uninstrumented and instrumented LLVM files, the HUGR package, and the linked executable in its output directory; they are not included in this package.

The clock is macOS `clock_gettime_nsec_np(CLOCK_MONOTONIC_RAW)`.
Only the compiled `decoder.decode` interval lies between the per-decode clock reads.
Trace reconstruction, input lookup, compilation, result logging, and the separate `update` calls are outside that interval.
The wrapper logs each decision after its decode stop-clock read.
Logging and TCP backpressure are excluded from each decode interval, but can change the spacing between decodes and hence cache/frequency state.
The local Selene process has zero qubits and exists solely to execute the native classical program and return its outputs.
Each hardware shot is a separate native program invocation within that process, resetting the native stack and decoder state at shot boundaries.
This measures Mac execution latency, not latency on the hardware controller.

Each dataset has one full unreported warm-up pass and, by default, three full measured repetitions.
The empty clock-pair overhead is measured separately and is not subtracted from the data.
The saved nanosecond unit is not a claim of nanosecond measurement precision.
OS scheduling, thermal state, CPU frequency, caches, loop/buffering instrumentation, and timer overhead affect results.

## Output data

Each run gets a new directory under `runs`; existing output directories are rejected.
The run report and summary include all recorded decoder calls, including prefixes of aborted hardware shots.
Complete-shot comparisons are reported separately because aborted prefixes have fewer calls.
Different export items can repeat `shot_id`, so CSV rows also identify the item, result ID, row, and unique sequential shot index.

Per dataset:

- `raw_decode_samples.csv.gz`: every measured repetition, shot index, decode index, and raw decode nanoseconds (written by the runner, not included in this package).
- `decodes.csv.gz`: one row per recorded decode, timing summary across repetitions, syndrome, mirror phase, update messages, all four replayed/online flags, and output agreement.
- `raw_shot_samples.csv`: each repetition's summed decode nanoseconds, native elapsed nanoseconds, and decoder initialization nanoseconds for each shot.
- `shots.csv`: one row per shot, completion state, ambiguity/escalation counts, and timing summaries.
- `summary.json`: pooled per-decode distributions and decoding-path splits; complete-shot decode-sum distributions use each shot's median over repetitions.
- `online_mismatches.csv`: created only if current decoder outputs differ from the hardware recording.

Per-shot `decode_sum_ns` is the sum of decode intervals only.
Per-shot `elapsed_ns` additionally includes decoder initialization, updates, input loading, timer reads, loop operations, and output logging.
It is a diagnostic end-to-end replay measurement, not pure decoding time.
This distinction avoids disguising compilation or logging time as decoder time.

## Ambiguity

`ambiguous` means `FLAG_ESCALATION_DISAGREED=1`: the escalated search admitted both logical flips.
It is not a synonym for escalation or erasure.
`ambiguity_involved` also includes `FLAG_ERASURE_CHANGED` values 1 or 3, indicating an ambiguous counterfactual set before inner-table refusals.
All four original flags are retained so acceptance rules can be changed later without rerunning the benchmark.
The decoded path is one of `in_budget`, `escalated_rescue`, `ambiguous_fallback`, or `no_explanation_fallback`.

## Reproduction

Run `benchmark_replay.py` in a Python 3.11+ environment with the guppy-qec package, `guppylang`, `selene-sim` and `selene-hugr-qis-compiler` installed; these are not in `requirements.txt`.
The default input directory is `../mirror_hardware/`, and by default every `*.json.gz` export there is measured three times.
`--files` limits the export filenames, `--max-shots` limits each export to a prefix for a pilot, `--repeats` changes repetitions, and `--output` chooses a new output directory.
The environment record saves the exact interpreter, packages, machine, source revision/hashes, and source-data hashes.
The completed run also retains a hash-verified `benchmark_replay_measured.py` copy of the exact runner used for those measurements.
The benchmark test module checks native replay against the repository's standard Guppy replay and tests flag interpretation, input loading, and aggregation.

## Validated compiler route

The measured route uses standard Guppy compile-time trace inputs and substitutes only reserved output-marker calls with clocks after HUGR-to-LLVM compilation.
Passing inputs and clocks through external functions instead produced incorrect outputs or nontermination in validation, for reasons not established, so that route is not used.
The marker route passes independent native-versus-standard replay tests and matches every recorded hardware output field on the complete dataset.
Each shot runs as a separate native invocation because a single long invocation exhausts the native stack.