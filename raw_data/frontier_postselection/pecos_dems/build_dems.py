"""Build one PECOS detector error model per SU(2) mirror T-sequence hardware shot.

Run with the kit's PECOS environment, for one or more Nexus exports::

    PYTHONPATH=pecos_t_sequence_dem_kit/src pecos_t_sequence_dem_kit/.venv/bin/python \\
        build_dems.py ../incoming/dec10/steane_t_n_40_escalation_cap_1.json --output-root dems

Writes ``<output-root>/<dataset>/``:

- ``manifest.json``: input hash, code revision, noise, model, package versions and counts
- ``layout.json``: what each detector and observable is (shared by every shot)
- ``shots.jsonl``: per shot, its DEM file and hash, detection events, recorded flips and checks
- ``dems/shot_<job item>_<shot id>.dem.gz``: the shot's DEM, one observable per round
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import importlib.metadata
import json
import os
import resource
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

import tseq_pecos_dem as t
from program_circuits import Program
from qec_decoders.steane import t_sequence_dem as kit

HERE = Path(__file__).resolve().parent
#: guppy_qec revision each mirror job was built from (space-time resources README on
#: ``teleportation_memory_experiment``, 80514d9d). The 6.6.6 preparations are identical at every
#: candidate revision (``guppy_T_state_666``, 309d8857, e765986f, 2aef8d0b).
REVISIONS = {
    "steane_t_n_40_escalation_cap_1": "64da310e",
    "steane_t_n_80_escalation_cap_1": "64da310e",
    "steane_t_n_160_escalation_cap_1": "64da310e",
    "488_t_n_40_escalation_cap_1": "d623ae59p",
    "488_t_n_80_escalation_cap_1": "d623ae59p",
    "488_t_n_160_escalation_cap_1": "d623ae59",
    "666_t_n_40_escalation_cap_1": "2aef8d0b",
    "666_t_n_80_escalation_cap_1": "2aef8d0b",
    "666_t_n_160_escalation_cap_1": "2aef8d0b",
    "666_t_n_320_escalation_cap_1": "2aef8d0b",
    "666_t_n_640_escalation_cap_1": "2aef8d0b",
}
DETERMINISM_SAMPLES = 64
_PROGRAMS: dict[tuple[str, str], Program] = {}


def main() -> None:
    args = _parse_args()
    noise = {name: float(getattr(args, name)) for name in t.MEMORY_NOISE}
    # A fresh process per shot keeps each worker's memory at one shot's peak, and a worker that
    # dies (for example, killed by memory_guard.py) stops the build instead of stalling it.
    with ProcessPoolExecutor(args.workers, max_tasks_per_child=1) as pool:
        for path in args.hardware:
            _build_dataset(path, args, noise, pool)


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("hardware", type=Path, nargs="+", help="Nexus job exports")
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--revision", help="override the guppy_qec revision under sources/")
    for name, value in t.MEMORY_NOISE.items():
        parser.add_argument(f"--{name.replace('_', '-')}", type=float, default=value)
    parser.add_argument("--workers", type=int, default=32)
    parser.add_argument("--limit", type=int, help="only the first N shots (testing)")
    return parser.parse_args()


def _build_dataset(path: Path, args: argparse.Namespace, noise: dict, pool) -> None:
    code, num_t, cap = t.dataset_parameters(path)
    revision = args.revision or REVISIONS[path.stem]
    shots, aborted = t.load_shots(path)
    if args.limit is not None:
        shots = shots[: args.limit]
    dataset_dir = args.output_root / path.stem
    dem_dir = dataset_dir / "dems"
    dem_dir.mkdir(parents=True, exist_ok=True)
    partial = dataset_dir / "shots.partial.jsonl"
    records = {(r["job_item"], r["shot_id"]): r for r in _load_saved(partial)}
    todo = [(item, shot) for item, shot in shots if (item, shot.shot_id) not in records]
    print(
        f"{path.stem}: {code} @ {revision}, {len(shots)} shots ({len(aborted)} aborted), "
        f"{len(records)} already built",
        flush=True,
    )
    started = time.perf_counter()
    tasks = [(item, shot, code, revision, noise, str(dem_dir)) for item, shot in todo]
    with partial.open("a") as handle:
        futures = [pool.submit(_build, task) for task in tasks]
        for done, future in enumerate(as_completed(futures), 1):
            record = future.result()
            handle.write(json.dumps(record) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
            records[(record["job_item"], record["shot_id"])] = record
            if done % 50 == 0 or done == len(tasks):
                print(f"  {done}/{len(tasks)} ({time.perf_counter() - started:.0f}s)", flush=True)
    ordered = [records[(item, shot.shot_id)] for item, shot in shots]
    layouts = {record.pop("_layout") for record in ordered}
    if len(layouts) != 1:
        raise AssertionError(f"{path.stem}: detector/observable layout differs by shot")
    (dataset_dir / "layout.json").write_text(layouts.pop() + "\n")
    with (dataset_dir / "shots.jsonl").open("w") as handle:
        for record in ordered:
            handle.write(json.dumps(record) + "\n")
    partial.unlink()
    mechanisms = [record["num_mechanisms"] for record in ordered]
    manifest = {
        "artifact": "su2_mirror_t_sequence_pecos_per_shot_dems",
        "generated_at": datetime.now(UTC).isoformat(),
        "command": " ".join(sys.argv),
        "input": {"path": str(path.resolve()), "sha256": _sha256(path)},
        "code": code,
        "guppy_qec_revision": revision,
        "num_t": num_t,
        "recorded_escalation_cap": cap,
        "shots": len(ordered),
        "aborted_shots": aborted,
        "noise": {
            **noise,
            "profile": "memory verified_once PECOS model",
            "placement": {
                "p_prep": "X flip after every reset",
                "p1": "1-qubit depolarizing after every non-virtual 1-qubit gate",
                "p2": "2-qubit depolarizing after CX, CZ, SQRT_ZZ",
                "p_meas": "classical flip of every measurement",
                "idle": "traced idles stripped, then a duration-1 idle on both operands after "
                "every two-qubit gate, with Z probability p_idle_z_linear_rate per unit time",
                "virtual": "S, S_DAG and Z are noiseless (Helios virtual RZ), as in the kit",
            },
        },
        "model": [
            "Each repeat-until-success preparation is its first, accepted attempt: verification "
            "measurements are detectors that read 0.",
            "Each |T> preparation is its Clifford proxy (same gates, non-Clifford angles doubled).",
            "Preparations are recorded from guppy_qec at the job's revision; the T-sequence logic, "
            "PECOS call and mechanism merging are the Steane kit's (qec-window-decoders a2ec412).",
            "Gates follow the logical program (one tick per gate); native-gate decompositions "
            "are not modelled.",
        ],
        "checks": [
            "every detector reads 0 in the noiseless circuit and never fires in "
            f"{DETERMINISM_SAMPLES} noiseless samples",
            "merged mechanisms match PECOS's own DEM text",
            "replay_ok: the recorded outcome is reproduced from the final read-out and live flip",
        ],
        "packages": {name: _version(name) for name in ("pecos-rslib", "stim", "numpy")},
        "num_detectors": ordered[0]["num_detectors"],
        "num_observables": ordered[0]["num_observables"],
        "mechanisms_min_max": [min(mechanisms), max(mechanisms)],
        "max_pecos_rounding_gap": max(record["pecos_rounding_gap"] for record in ordered),
        "replay_failures": sum(not record["replay_ok"] for record in ordered),
        "dem_seconds_total": sum(record["seconds"] for record in ordered),
    }
    (dataset_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"Saved {dataset_dir} ({manifest['replay_failures']} replay failures)", flush=True)


def _load_saved(path: Path) -> list[dict[str, Any]]:
    """Records saved by earlier runs; the file is rewritten without any line a crash cut short."""
    records = []
    if path.exists():
        for line in path.read_text().splitlines():
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                continue
        temporary = path.with_suffix(".tmp")
        temporary.write_text("".join(json.dumps(record) + "\n" for record in records))
        temporary.replace(path)
    return records


def _build(task: tuple) -> dict[str, Any]:
    job_item, shot, code, revision, noise, dem_dir = task
    started = time.perf_counter()
    program = _program(code, revision)
    circuit = t.build_shot_circuit(shot, program)
    _check_deterministic(circuit)
    dem = t.build_pecos_dem(circuit, noise)
    mechanisms = kit.merged_mechanisms(dem)
    rounding_gap = kit.check_against_pecos_text(mechanisms, dem.to_string())
    text = kit.dem_text(mechanisms, len(circuit.detectors), len(circuit.observables)).encode()
    path = Path(dem_dir) / f"shot_{job_item}_{shot.shot_id:05d}.dem.gz"
    path.write_bytes(gzip.compress(text, mtime=0))
    return {
        "job_item": job_item,
        "shot_id": shot.shot_id,
        "outcome": shot.outcome,
        "initial_state_is_1": int(shot.initial_state_is_1),
        "initial_basis_is_x": int(shot.initial_basis_is_x),
        "dem": f"dems/{path.name}",
        "dem_sha256": hashlib.sha256(text).hexdigest(),
        "num_detectors": len(circuit.detectors),
        "num_observables": len(circuit.observables),
        "num_mechanisms": len(mechanisms),
        "detection_events": list(t.detection_events(shot, circuit, program)),
        "recorded_flips": "".join(str(round_.flip) for round_ in shot.rounds),
        "erased_rounds": [i for i, round_ in enumerate(shot.rounds) if round_.erasure],
        "s_dagger_blocks": "".join(str(int(flag)) for flag in circuit.s_dagger_blocks),
        "rus_retries": sum(r.rus_retries or 0 for r in shot.rounds),
        "replay_ok": t.replayed_outcome(shot, program) == shot.outcome,
        "gauge_masks": [format(mask, "x") for mask in t.gauge_masks(circuit)],
        "pecos_rounding_gap": rounding_gap,
        "seconds": time.perf_counter() - started,
        "peak_rss_gb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6,
        "_layout": json.dumps(_layout(shot, circuit), sort_keys=True),
    }


def _program(code: str, revision: str) -> Program:
    key = (code, revision)
    if key not in _PROGRAMS:
        _PROGRAMS[key] = Program(code, HERE / "sources" / revision)
    return _PROGRAMS[key]


def _check_deterministic(circuit: t.ShotCircuit) -> None:
    """Every detector must be deterministic and read 0 in the noiseless circuit."""
    stim_circuit = kit.to_stim_circuit(circuit)
    reference = stim_circuit.reference_sample()
    for records in circuit.detectors:
        if np.bitwise_xor.reduce(reference[list(records)]):
            raise AssertionError("a detector's noiseless value is 1")
    if stim_circuit.compile_detector_sampler().sample(DETERMINISM_SAMPLES).any():
        raise AssertionError("a detector is not deterministic")


def _layout(shot: kit.Shot, circuit: t.ShotCircuit) -> dict[str, Any]:
    detectors = []
    for block, source in zip(circuit.detector_blocks, circuit.detector_sources, strict=True):
        if source is None:
            detectors.append({"kind": "verification", "block": block})
        else:
            detectors.append({"kind": "check", "block": block, "round": source[0], "row": source[1]})
    observables = [
        {
            "round": index,
            "phase": round_.phase,
            "injection": round_.injection,
            "basis": "Z" if round_.phase == "final" else "X",
        }
        for index, round_ in enumerate(shot.rounds)
    ]
    return {"detectors": detectors, "observables": observables}


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _version(name: str) -> str:
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return "not installed"


if __name__ == "__main__":
    main()
