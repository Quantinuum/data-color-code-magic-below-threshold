"""Time the existing compiled Guppy Bootstrap decoder on saved hardware calls.

Everything is local. No Nexus access, quantum simulation, or hardware submission is performed.
Only the classical decoder executes, in a zero-qubit Selene process. Output clock markers are
replaced in generated LLVM IR; repository decoder bodies are not changed.

By default every raw_data/mirror_hardware/*.json.gz export is read. Requires Python 3.11+, macOS,
and the guppy-qec package with guppylang, selene-sim and selene-hugr-qis-compiler, none of which
are listed in requirements.txt.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import importlib.metadata
import json
import platform
import re
import subprocess
import sys
import time
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from types import ModuleType
from typing import Any

import matplotlib
import numpy as np
from guppylang import guppy
from guppylang.defs import GuppyFunctionDefinition
from guppylang.std.builtins import array, comptime, nat, output
from guppylang.std.qsystem.utils import get_current_shot
from selene_hugr_qis_compiler import compile_to_llvm_ir
from selene_sim import SeleneInstance, Stim, build

import guppy_qec
from guppy_qec import color_488_d5, color_666_d5, steane
from guppy_qec.benchmarking import reconstruct_su2_mirror_traces
from guppy_qec.benchmarking.memory import collate_shot
from guppy_qec.decoders.replay import Decision, Decode, Update

matplotlib.use("Agg")
import matplotlib.pyplot as plt

BASE = Path(__file__).resolve().parent
DEFAULT_INPUT = BASE.parent.parent / "mirror_hardware"
CODES = {"488": color_488_d5, "666": color_666_d5, "steane": steane}
FILE_PATTERN = re.compile(r"(488|666|steane)_t_n_(\d+)_escalation_cap_(\d+)\.json(?:\.gz)?")
FLAG_NAMES = ["escalation_level", "escalation_disagreed", "fallback_erased", "erasure_changed"]


@dataclass
class Shot:
    """One unique export row; shot IDs alone can repeat across combined job items."""

    item_index: int
    result_id: str
    item_row: int
    shot_id: int
    completed: bool
    online_outcome: int | None
    records: list[dict]


def main() -> None:
    """Create an immutable run directory and benchmark every requested export."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--files", nargs="*", help="Names within --input-dir; default: all *.json.gz.")
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--max-shots", type=int, help="Use an export prefix for a pilot run.")
    parser.add_argument("--output", type=Path, help="New directory; existing paths are rejected.")
    args = parser.parse_args()
    if args.repeats < 1 or (args.max_shots is not None and args.max_shots < 1):
        parser.error("--repeats and --max-shots must be positive")
    if sys.platform != "darwin":
        parser.error("The linked clock uses macOS clock_gettime_nsec_np(CLOCK_MONOTONIC_RAW).")
    paths = (
        [args.input_dir / name for name in args.files]
        if args.files
        else sorted(args.input_dir.glob("*.json.gz"))
    )
    if not paths:
        parser.error("No input files found")
    run = args.output or BASE / "runs" / datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    run.mkdir(parents=True, exist_ok=False)
    metadata = collect_metadata(args)
    metadata["run_directory"] = str(run)
    write_json(run / "environment.json", metadata)
    print(f"Run directory: {run}", flush=True)
    calibration = calibrate_clock(run / "clock_calibration")
    write_json(run / "clock_calibration.json", calibration)
    summaries = []
    for path in paths:
        summaries.append(benchmark_file(path, run, args.repeats, args.max_shots))
        write_json(run / "summary.json", {"environment": metadata, "clock": calibration,
                                          "datasets": summaries})
    make_report(run, metadata, calibration, summaries)
    print(f"Finished: {run / 'report.md'}", flush=True)


def load_export(path: Path, max_shots: int | None = None) -> tuple[dict, list[Shot]]:
    """Load complete shots and aborted prefixes without deduplicating repeated shot IDs."""
    match = FILE_PATTERN.fullmatch(path.name)
    if match is None:
        raise ValueError(f"Unrecognized code/T-count/cap filename: {path.name}")
    code_key, num_t_text, cap_text = match.groups()
    code = CODES[code_key]
    num_t = int(num_t_text)
    content = path.read_bytes()
    if path.suffix == ".gz":
        content = gzip.decompress(content)
    document = json.loads(content)
    shots = []
    for item_index, item in enumerate(document["items"]):
        rows = item["response"]["data"]["attributes"]["results"]
        for item_row, row in enumerate(rows):
            if max_shots is not None and len(shots) >= max_shots:
                break
            collated = collate_shot(row)
            flags = collated["dagger_flags_forward"][0]
            if 2 * len(flags) != num_t:
                raise ValueError(f"T count disagrees with dagger array in {path.name}")
            (trace,) = reconstruct_su2_mirror_traces(code, [collated])
            records = []
            pending = 0
            for call in trace.calls:
                if isinstance(call, Decode):
                    index = len(records)
                    online = trace.decisions[index]
                    if len(online.flags) != 4:
                        raise ValueError(f"Expected four Bootstrap flags: {path.name}, shot {index}")
                    records.append({
                        "decode_index": index,
                        "phase": get_phase(index, code.DEFAULT_WARMUP_ROUNDS, len(flags)),
                        "syndrome": sum(int(bit) << r for r, bit in enumerate(call.syndrome)),
                        "s_gate_before": pending,
                        "update_after": -1,
                        "online": online,
                    })
                    pending = 0
                elif isinstance(call, Update):
                    if not records or records[-1]["update_after"] != -1:
                        raise ValueError("An update must follow exactly one decode in this layout")
                    records[-1]["update_after"] = call.message
                    pending = int(bool(call.message))
            completed = "outcome" in collated
            expected = code.DEFAULT_WARMUP_ROUNDS + num_t + 2
            if completed and len(records) != expected:
                raise ValueError(f"Completed shot has {len(records)} decodes, expected {expected}")
            shots.append(Shot(item_index, item["result_id"], item_row, trace.shot_id,
                              completed, int(collated["outcome"][0]) if completed else None,
                              records))
    if not shots or not any(shot.records for shot in shots):
        raise ValueError(f"No decodes to benchmark: {path}")
    metadata = {
        "file": path.name, "sha256": hashlib.sha256(content).hexdigest(),
        "size_bytes": len(content), "code": code_key, "num_t": num_t,
        "escalation_cap": int(cap_text), "shots": len(shots),
        "completed_shots": sum(shot.completed for shot in shots),
        "aborted_shots": sum(not shot.completed for shot in shots),
        "decodes": sum(len(shot.records) for shot in shots),
        "warmup_rounds_forward": code.DEFAULT_WARMUP_ROUNDS,
        "length_counts": dict(Counter(len(shot.records) for shot in shots)),
    }
    return metadata, shots


def get_phase(index: int, warmup: int, rotations: int) -> str:
    """Name the decode's position in the actual mirror layout."""
    if index < warmup:
        return "forward_warmup"
    if index < warmup + rotations:
        return "forward_injection"
    if index == warmup + rotations:
        return "backward_warmup"
    if index < warmup + 2 * rotations + 1:
        return "backward_injection"
    return "final_readout"


def make_program(
    code: ModuleType, cap: int, lengths: list[int], values: list[int], repeats: int
) -> GuppyFunctionDefinition[[], None]:
    """Replay one hardware shot per native invocation, avoiding cumulative native stack growth."""
    factory = code.bootstrap_decoder_factory(escalation_cap=cap)
    offsets = np.cumsum([0] + [2 * length for length in lengths]).tolist()

    @guppy
    def program() -> None:
        native_shot = int(get_current_shot())
        pass_index = native_shot // comptime(len(lengths))
        shot = native_shot % comptime(len(lengths))
        length = comptime(lengths)[shot]
        offset = comptime(offsets)[shot]
        output("replay_repeat", pass_index - 1)
        output("replay_shot", shot)
        output("clock_shot_start", 0)
        decoder = factory()
        output("initialization_ns", 0)
        for index in range(length):
            syndrome = nat(comptime(values)[offset])
            update_after = comptime(values)[offset + 1]
            output("clock_decode_start", 0)
            decision = decoder.decode(syndrome)
            output("decode_ns", 0)
            output("decision", array(int(decision.logical_flips), int(decision.erasures),
                                     decision.flags[0], decision.flags[1],
                                     decision.flags[2], decision.flags[3]))
            if update_after >= 0:
                decoder.update(update_after)
            offset += 2
        output("shot_elapsed_ns", 0)

    return program


def bind_native_functions(llvm: str) -> str:
    """Replace only reserved output-marker calls with native clock operations."""
    definitions = {}
    for symbol, encoded in re.findall(
        r'^(@[^ =]+) = [^\n]*constant \[\d+ x i8\] c"([^"\n]*)"', llvm, re.MULTILINE
    ):
        for tag in ["clock_shot_start", "clock_decode_start", "initialization_ns",
                    "decode_ns", "shot_elapsed_ns"]:
            if encoded.endswith(f"USER:INT:{tag}"):
                definitions[symbol] = tag
    counts = Counter()
    serial = 0

    def replace(match: re.Match[str]) -> str:
        nonlocal serial
        line, symbol = match.group(0), match.group(1)
        if symbol not in definitions:
            return line
        tag = definitions[symbol]
        counts[tag] += 1
        serial += 1
        name = f"native_clock_{serial}"
        scope = "shot" if tag in ("clock_shot_start", "initialization_ns", "shot_elapsed_ns") else "decode"
        prefix = (f"  %{name} = call i64 @clock_gettime_nsec_np(i32 4)\n")
        if tag in ("clock_shot_start", "clock_decode_start"):
            return prefix + f"  store i64 %{name}, ptr @native_{scope}_start, align 8"
        if not line.endswith("i64 0)"):
            raise ValueError(f"Clock marker has unexpected argument: {line}")
        return (prefix
                + f"  %{name}_start = load i64, ptr @native_{scope}_start, align 8\n"
                + f"  %{name}_elapsed = sub i64 %{name}, %{name}_start\n"
                + line.removesuffix("i64 0)") + f"i64 %{name}_elapsed)")

    llvm = re.sub(r"^  (?:tail )?call void @print_int\(ptr(?: nonnull)? (@[^, ]+),[^\n]*$",
                  replace, llvm, flags=re.MULTILINE)
    if not counts["clock_decode_start"] or counts["clock_decode_start"] != counts["decode_ns"]:
        raise ValueError(f"Expected paired decode clock markers: {dict(counts)}")
    if counts["clock_shot_start"] != counts["shot_elapsed_ns"]:
        raise ValueError(f"Expected paired shot clock markers: {dict(counts)}")
    llvm += ("\n@native_shot_start = private global i64 0, align 8\n"
             "@native_decode_start = private global i64 0, align 8\n"
             "declare i64 @clock_gettime_nsec_np(i32)\n")
    return llvm


def calibrate_clock(destination: Path) -> dict:
    """Measure the empty native clock pair separately; never subtract it from saved samples."""
    destination.mkdir()

    @guppy
    def program() -> None:
        for index in range(2100):
            output("clock_decode_start", 0)
            output("decode_ns", 0)

    llvm = compile_to_llvm_ir(program.compile().to_bytes())
    target = destination / "clock.helios.ll"
    target.write_text(bind_native_functions(llvm))
    runner = build(target, build_dir=destination / "native")
    samples = [int(value) for shot in runner.run_shots(Stim(), n_qubits=0)
               for tag, value in shot if tag == "decode_ns"][100:]
    if not samples or min(samples) < 0:
        raise RuntimeError("Native monotonic-clock calibration failed")
    write_json(destination / "samples_ns.json", samples)
    return {"clock": "macOS clock_gettime_nsec_np(CLOCK_MONOTONIC_RAW=4)",
            "empty_pair_ns": get_stats(samples), "warmup_pairs_omitted": 100,
            "subtracted_from_samples": False}


def benchmark_file(path: Path, run: Path, repeats: int, max_shots: int | None) -> dict:
    """Build once, warm up, collect repeats, and save every decode and shot."""
    metadata, shots = load_export(path, max_shots)
    destination = run / path.name.split(".")[0]
    destination.mkdir()
    write_json(destination / "input.json", metadata)
    print(f"{path.name}: {metadata['shots']} shots, {metadata['decodes']} decodes; compiling",
          flush=True)
    values = []
    for shot in shots:
        for record in shot.records:
            values.extend((record["syndrome"], record["update_after"]))
    start = time.perf_counter_ns()
    program = make_program(CODES[metadata["code"]], metadata["escalation_cap"],
                           [len(shot.records) for shot in shots], values, repeats)
    package = program.compile()
    (destination / "replay.hugr").write_bytes(package.to_bytes())
    llvm = compile_to_llvm_ir(package.to_bytes(), opt_level=2)
    (destination / "unbound.helios.ll").write_text(llvm)
    target = destination / "timed.helios.ll"
    target.write_text(bind_native_functions(llvm))
    runner = build(target, build_dir=destination / "native")
    metadata["compile_and_link_ns"] = time.perf_counter_ns() - start
    print(f"{path.name}: native replay, {repeats} measured passes", flush=True)
    samples, decisions, shot_elapsed, initialization, runtime = collect_samples(
        runner, shots, repeats
    )
    metadata["native_process_and_collection_ns"] = runtime
    summary = save_results(destination, metadata, shots, samples, decisions,
                           shot_elapsed, initialization)
    write_json(destination / "summary.json", summary)
    print(f"{path.name}: decode median {summary['decode_us']['median']:.3f} us, "
          f"p99 {summary['decode_us']['p99']:.3f} us; "
          f"ambiguous {summary['ambiguous_decodes']}; "
          f"mismatching decodes {summary['mismatching_decodes']}", flush=True)
    return summary


def collect_samples(
    runner: SeleneInstance, shots: list[Shot], repeats: int, timeout: float = 3600.0
) -> tuple:
    """Read native timing outputs, enforcing exact counts and repeat-stable decisions."""
    starts = np.cumsum([0] + [len(shot.records) for shot in shots])
    total = int(starts[-1])
    samples = np.full((repeats, total), -1, dtype=np.int64)
    decisions = np.full((repeats, total, 6), -1, dtype=np.int64)
    shot_elapsed = np.full((repeats, len(shots)), -1, dtype=np.int64)
    initialization = np.full_like(shot_elapsed, -1)
    current_repeat = current_shot = -1
    warming_up = True
    decode_index = 0
    pending_duration = None
    start = time.perf_counter_ns()
    for native_shot in runner.run_shots(Stim(), n_qubits=0,
                                      n_shots=len(shots) * (repeats + 1), n_processes=1,
                                      timeout=timeout):
        for tag, value in native_shot:
            if tag == "replay_repeat":
                if (not warming_up and current_shot >= 0
                        and decode_index != len(shots[current_shot].records)):
                    raise ValueError("Incomplete native shot output")
                current_repeat = int(value)
                warming_up = current_repeat == -1
                if not warming_up and not 0 <= current_repeat < repeats:
                    raise ValueError("Invalid native repetition")
                current_shot = -1
            elif warming_up:
                continue
            elif tag == "replay_shot":
                if not 0 <= current_repeat < repeats or not 0 <= int(value) < len(shots):
                    raise ValueError("Invalid native repeat or shot index")
                current_shot, decode_index = int(value), 0
            elif tag == "initialization_ns":
                if current_shot < 0 or initialization[current_repeat, current_shot] >= 0:
                    raise ValueError("Unexpected or duplicate initialization output")
                initialization[current_repeat, current_shot] = int(value)
            elif tag == "shot_elapsed_ns":
                if current_shot < 0 or shot_elapsed[current_repeat, current_shot] >= 0:
                    raise ValueError("Unexpected or duplicate shot timing output")
                if decode_index != len(shots[current_shot].records):
                    raise ValueError("Shot timing arrived before all decode decisions")
                shot_elapsed[current_repeat, current_shot] = int(value)
                if (current_shot + 1) % 500 == 0 or current_shot + 1 == len(shots):
                    print(f"  repeat {current_repeat + 1}/{repeats}: "
                          f"{current_shot + 1}/{len(shots)} shots", flush=True)
            elif tag == "decode_ns":
                if current_shot < 0 or pending_duration is not None:
                    raise ValueError("Unexpected timing or two timings without a decision")
                pending_duration = int(value)
            elif tag == "decision":
                if pending_duration is None or len(value) != 6:
                    raise ValueError("Decision without one timing and six output fields")
                position = int(starts[current_shot]) + decode_index
                if position >= starts[current_shot + 1]:
                    raise ValueError("Too many native decode records")
                if samples[current_repeat, position] >= 0:
                    raise ValueError("Duplicate native decode output")
                samples[current_repeat, position] = pending_duration
                decisions[current_repeat, position] = value
                pending_duration = None
                decode_index += 1
            elif tag != "warmup_sink":
                raise ValueError(f"Unexpected native output tag: {tag}")
    runtime = time.perf_counter_ns() - start
    if (pending_duration is not None or np.any(samples < 0) or np.any(shot_elapsed < 0)
            or np.any(initialization < 0)):
        raise ValueError("Missing or negative native timing samples")
    if not np.all(decisions == decisions[0]):
        raise ValueError("Decoder outputs changed across identical repeated traces")
    for shot_index in range(len(shots)):
        decode_sum = samples[:, starts[shot_index]:starts[shot_index + 1]].sum(axis=1)
        if np.any(shot_elapsed[:, shot_index] < decode_sum):
            raise ValueError("Shot elapsed time is smaller than its decode interval sum")
    return samples, decisions[0], shot_elapsed, initialization, runtime


def classify_decision(decision: Decision) -> dict:
    """Distinguish ambiguous fallback from escalation, rescue, and no explanation."""
    level, disagreed, fallback_erased, changed = decision.flags
    if disagreed:
        route = "ambiguous_fallback"
    elif decision.erasures:
        route = "no_explanation_fallback"
    elif level:
        route = "escalated_rescue"
    else:
        route = "in_budget"
    return {
        "route": route, "ambiguous": int(bool(disagreed)),
        "ambiguity_involved": int(bool(disagreed) or changed in (1, 3)),
        "escalation_involved": int(level > 0), "rescued": int(level > 0 and not decision.erasures),
        "fallback_erased": fallback_erased,
    }


def save_results(destination: Path, metadata: dict, shots: list[Shot], samples: np.ndarray,
                 decisions: np.ndarray, shot_elapsed: np.ndarray,
                 initialization: np.ndarray) -> dict:
    """Write compressed raw samples, one summary row per decode, and shot summaries."""
    flat = [(s, shot, record) for s, shot in enumerate(shots) for record in shot.records]
    round_rows, shot_rows = [], []
    routes = []
    mismatches = []
    offset = 0
    for shot_index, shot in enumerate(shots):
        count = len(shot.records)
        subset = samples[:, offset:offset + count]
        shot_classes = []
        for record in shot.records:
            position = offset + record["decode_index"]
            values = list(map(int, decisions[position]))
            replayed = Decision(values[0], values[1], tuple(values[2:]))
            classification = classify_decision(replayed)
            shot_classes.append(classification)
            routes.append(classification["route"])
            online = record["online"]
            mismatch = replayed != online
            row = {
                "shot_index": shot_index, "item_index": shot.item_index,
                "result_id": shot.result_id, "item_row": shot.item_row, "shot_id": shot.shot_id,
                "completed_shot": int(shot.completed), "decode_index": record["decode_index"],
                "phase": record["phase"], "syndrome": record["syndrome"],
                "syndrome_weight": record["syndrome"].bit_count(),
                "s_gate_before": record["s_gate_before"], "update_after": record["update_after"],
                "logical_flip": replayed.logical_flips, "erasure": replayed.erasures,
                **dict(zip(FLAG_NAMES, replayed.flags, strict=True)),
                **classification, "matches_online": int(not mismatch),
                "online_flip": online.logical_flips, "online_erasure": online.erasures,
                **{f"online_{name}": flag for name, flag in zip(FLAG_NAMES, online.flags, strict=True)},
                **{f"decode_ns_{name}": value for name, value in get_stats(samples[:, position]).items()},
            }
            round_rows.append(row)
            if mismatch:
                mismatches.append(row)
        shot_rows.append({
            "shot_index": shot_index, "item_index": shot.item_index,
            "result_id": shot.result_id, "item_row": shot.item_row, "shot_id": shot.shot_id,
            "completed": int(shot.completed), "online_outcome": shot.online_outcome,
            "num_decodes": count,
            "num_ambiguous_decodes": sum(c["ambiguous"] for c in shot_classes),
            "num_ambiguity_involved_decodes": sum(c["ambiguity_involved"] for c in shot_classes),
            "num_escalated_decodes": sum(c["escalation_involved"] for c in shot_classes),
            "num_rescued_decodes": sum(c["rescued"] for c in shot_classes),
            "num_erased_decodes": int(decisions[offset:offset + count, 1].sum()),
            **{f"decode_sum_ns_{name}": value for name, value in get_stats(subset.sum(axis=1)).items()},
            **{f"elapsed_ns_{name}": value for name, value in get_stats(shot_elapsed[:, shot_index]).items()},
            **{f"initialization_ns_{name}": value for name, value in get_stats(initialization[:, shot_index]).items()},
        })
        offset += count
    write_csv(destination / "decodes.csv.gz", round_rows)
    write_csv(destination / "shots.csv", shot_rows)
    if mismatches:
        write_csv(destination / "online_mismatches.csv", mismatches)
    with gzip.open(destination / "raw_decode_samples.csv.gz", "wt", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["repeat", "shot_index", "decode_index", "decode_ns"])
        for repeat, row in enumerate(samples):
            writer.writerows((repeat, s, record["decode_index"], int(duration))
                             for (s, _, record), duration in zip(flat, row, strict=True))
    with (destination / "raw_shot_samples.csv").open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["repeat", "shot_index", "decode_sum_ns", "elapsed_ns", "initialization_ns"])
        for repeat in range(len(samples)):
            position = 0
            for s, shot in enumerate(shots):
                count = len(shot.records)
                writer.writerow([repeat, s, int(samples[repeat, position:position + count].sum()),
                                 int(shot_elapsed[repeat, s]), int(initialization[repeat, s])])
                position += count
    completed = [i for i, shot in enumerate(shots) if shot.completed]
    complete_sums = [row["decode_sum_ns_median"] / 1e6 for row in shot_rows if row["completed"]]
    routes_array = np.array(routes)
    groups = {route: {"decodes": routes.count(route),
                      "decode_us": get_stats(samples[:, routes_array == route] / 1000)}
              for route in sorted(set(routes))}
    ambiguous_shots = [row for row in shot_rows if row["num_ambiguous_decodes"]]
    result = {
        **metadata, "repeats": len(samples), "warmup_shots": len(shots),
        "decode_us": get_stats(samples / 1000),
        "completed_shot_decode_sum_ms": get_stats(complete_sums),
        "completed_shot_elapsed_ms": get_stats(shot_elapsed[:, completed] / 1e6),
        "shot_initialization_us": get_stats(initialization / 1000),
        "ambiguous_decodes": sum(row["ambiguous"] for row in round_rows),
        "ambiguity_involved_decodes": sum(row["ambiguity_involved"] for row in round_rows),
        "ambiguous_shots": len(ambiguous_shots),
        "escalated_decodes": sum(row["escalation_involved"] for row in round_rows),
        "erased_decodes": int(decisions[:, 1].sum()), "mismatching_decodes": len(mismatches),
        "groups": groups,
        "shot_groups_ms": {
            "with_ambiguity": get_stats([r["decode_sum_ns_median"] / 1e6 for r in shot_rows
                                          if r["num_ambiguous_decodes"]]),
            "without_ambiguity": get_stats([r["decode_sum_ns_median"] / 1e6 for r in shot_rows
                                             if not r["num_ambiguous_decodes"]]),
        },
    }
    return result


def get_stats(values: Any) -> dict:
    """Summarize measured values without claiming a confidence interval."""
    values = np.asarray(values, dtype=float).reshape(-1)
    if len(values) == 0:
        return {key: None for key in ["count", "min", "median", "mean", "p95", "p99", "max"]}
    return {"count": len(values), "min": float(values.min()),
            "median": float(np.median(values)), "mean": float(values.mean()),
            "p95": float(np.quantile(values, 0.95)), "p99": float(np.quantile(values, 0.99)),
            "max": float(values.max())}


def collect_metadata(args: argparse.Namespace) -> dict:
    """Record machine, source revision, package versions, and benchmark source hashes."""
    repo = Path(guppy_qec.__file__).resolve().parents[2]

    def command(*parts: str) -> str:
        return subprocess.check_output(parts, cwd=repo, text=True).strip()

    source_files = list((repo / "src/guppy_qec/decoders/bootstrap").glob("*.py"))
    source_files += [repo / "src/guppy_qec/benchmarking/su2_mirror.py", Path(__file__)]
    for code in CODES.values():
        source_files += list((Path(code.__file__).parent / "static").glob("*.py"))
    return {
        "created_utc": datetime.now(UTC).isoformat(),
        "python": sys.version, "python_executable": sys.executable,
        "macos": platform.mac_ver()[0], "architecture": platform.machine(),
        "cpu": command("sysctl", "-n", "machdep.cpu.brand_string"),
        "physical_cores": int(command("sysctl", "-n", "hw.physicalcpu")),
        "memory_bytes": int(command("sysctl", "-n", "hw.memsize")),
        "power_status": command("pmset", "-g", "batt"),
        "repository": str(repo), "git_commit": command("git", "rev-parse", "HEAD"),
        "git_status": command("git", "status", "--short"),
        "packages": {name: importlib.metadata.version(name) for name in
                     ["guppylang", "guppylang-internals", "selene-sim", "selene-hugr-qis-compiler", "qldpc"]},
        "source_sha256": {str(file): hashlib.sha256(file.read_bytes()).hexdigest()
                           for file in sorted(set(source_files))},
        "repeats": args.repeats, "max_shots": args.max_shots,
        "native_processes": 1, "llvm_optimization_level": 2,
        "backend": "unchanged compiled Guppy Bootstrap, local zero-qubit Selene execution",
    }


def write_json(path: Path, value: Any) -> None:
    """Write JSON without allowing NaN or Infinity."""
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def write_csv(path: Path, rows: list[dict]) -> None:
    """Write rows, compressing large per-decode data when requested by the suffix."""
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "wt", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def make_report(run: Path, environment: dict, clock: dict, summaries: list[dict]) -> None:
    """Create a concise report and latency plot; raw CSVs remain authoritative."""
    lines = ["# Native Bootstrap replay timing", "",
             f"Machine: {environment['cpu']}; macOS {environment['macos']}; one native process.",
             f"Repository revision: {environment['git_commit']}.", "",
             "The benchmark calls the existing Guppy Bootstrap decoder, compiled at LLVM O2.",
             "It does not time the Python reference or hardware feed-forward latency.",
             "No quantum circuit is simulated: only recorded classical decoder calls are replayed.",
             ("Native monotonic clock reads bracket each decode; compilation, trace reconstruction, "
              "input lookup, updates, and result logging are outside that interval."),
             "One full unreported warm-up pass precedes the measured passes.",
             "Clock-pair overhead is reported, not subtracted.",
             f"Empty clock-pair median: {clock['empty_pair_ns']['median']:.1f} ns.", "",
             "Per-shot decode time is the sum of its measured decode intervals.",
             ("The separate elapsed field includes decoder initialization, updates, input lookup, "
              "clock reads, loop operations and result logging, but excludes compilation."),
             "Output CSVs use nanoseconds; the tables below use microseconds and milliseconds.", "",
             "## All recorded decodes, including aborted prefixes", "",
             ("| Dataset | Shots (complete) | Decodes | Median us | Mean us | P95 us | P99 us | "
              "Max us | Complete-shot median ms | Ambiguous decodes | Output mismatches |"),
             "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for summary in summaries:
        stat = summary["decode_us"]
        shot_stat = summary["completed_shot_decode_sum_ms"]
        label = f"{summary['code']}, T={summary['num_t']}"
        lines.append(f"| {label} | {summary['shots']} ({summary['completed_shots']}) | "
                     f"{summary['decodes']} | {stat['median']:.3f} | {stat['mean']:.3f} | "
                     f"{stat['p95']:.3f} | {stat['p99']:.3f} | {stat['max']:.3f} | "
                     f"{shot_stat['median']:.3f} | {summary['ambiguous_decodes']} | "
                     f"{summary['mismatching_decodes']} |")
    lines += ["", ("Decode percentiles pool the repeated samples; shot percentiles use each shot's "
                   "median sum over repetitions, and only completed shots enter the complete-shot table."),
              "Aborted prefixes remain in the per-decode and per-shot CSVs.", "",
              "## Decoding path and ambiguity", "",
              "Ambiguous means FLAG_ESCALATION_DISAGREED=1: the escalated search admitted both flips.",
              "It is not the same as escalation or erasure.",
              ("The additional ambiguity_involved field also includes FLAG_ERASURE_CHANGED in {1,3}, "
               "where the counterfactual explanation set was ambiguous before inner-table refusals."),
              "All four original flags and their online values are saved for every decode.", "",
              "| Dataset | Path | Decodes | Median us | P95 us | P99 us |", "|---|---|---:|---:|---:|---:|"]
    for summary in summaries:
        for route, group in summary["groups"].items():
            stat = group["decode_us"]
            lines.append(f"| {summary['code']}, T={summary['num_t']} | {route} | {group['decodes']} | "
                         f"{stat['median']:.3f} | {stat['p95']:.3f} | {stat['p99']:.3f} |")
    lines += ["", "## Files", "",
              ("Each dataset directory contains decodes.csv.gz (one row per decode), shots.csv "
               "(one row per shot), raw_decode_samples.csv.gz and raw_shot_samples.csv (all repetitions)."),
              ("Input hashes, source hashes, package versions, build artifacts, clock calibration, "
               "and compilation/process times are saved separately."),
              "Export row and result ID disambiguate repeated shot IDs across combined jobs.", "",
              "## Limits", "",
              ("These are local instrumented wall-clock latencies, not hardware-controller deadlines "
               "or real-time guarantees."),
              ("OS scheduling, thermal state, CPU frequency, cache state, timer calls, and "
               "instrumentation can affect them; no CPU affinity or real-time scheduling is used."),
              "Ambiguous and escalated cases can have much longer tails than ordinary decodes.",
              ("Different source versions or decoder tables may differ from historical hardware "
               "outputs; such differences are counted and saved rather than assumed away."), ""]
    (run / "report.md").write_text("\n".join(lines))
    labels = [f"{s['code']}\nT={s['num_t']}" for s in summaries]
    positions = np.arange(len(summaries))
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))
    for key, label in [("median", "Median"), ("p95", "P95"), ("p99", "P99")]:
        axes[0].plot(positions, [s["decode_us"][key] for s in summaries], "o-", label=label)
    axes[0].set_ylabel("Time per decode (us)")
    axes[0].set_yscale("log")
    axes[0].legend()
    axes[1].bar(positions, [s["completed_shot_decode_sum_ms"]["median"] for s in summaries])
    axes[1].set_ylabel("Complete-shot median summed decode time (ms)")
    for axis in axes:
        axis.set_xticks(positions, labels)
        axis.grid(axis="y", alpha=0.25)
    fig.suptitle("Compiled Guppy Bootstrap replay on recorded hardware traces")
    fig.tight_layout()
    fig.savefig(run / "timings.png", dpi=180)
    plt.close(fig)


if __name__ == "__main__":
    main()