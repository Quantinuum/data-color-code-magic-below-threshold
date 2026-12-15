"""Global Frontier decode of the per-shot PECOS T-sequence DEMs.

Each shot's whole syndrome is decoded at once (no window) by Frontier (``aleverrier/frontier``
5d5a6096) with the committee decode of the memory PECOS run (``frontier_physical_error_count.py``)
and of the earlier stim-DEM T-sequence run (``run_frontier_tseq.py``): ``K = 512``,
``Delta = 1e9``, score alpha 0.8 and the ``logsumexp_float`` metric. From the terminal logical-class
masses it records, per shot:

- ``p_live_correct``: P(live decisions all correct | syndrome), comparing classes modulo the logical
  stabilizers of the fresh ``|0>`` and ``|+>`` blocks (``gauge_masks``), as ``run_frontier_tseq.py``
  does; ``frontier_uncertainty = 1 - p_live_correct``;
- ``p_live_correct_exact``: the same without that quotient;
- ``frontier_top_is_live`` and ``frontier_top_posterior`` for the most likely class.

Frontier's native extension holds at most 64 detector and 8 observable 64-bit limbs. Larger DEMs
use the same Frontier code with only those capacities raised (``FRONTIER_BUILDS``).

Run with an environment that has Frontier's dependencies, for example::

    .../guppy-qec-frontier-ps/.venv/bin/python decode_frontier.py dems_memory_noise/<dataset> \\
        --output-dir frontier_global --workers 64

Writes ``<output-dir>/<dataset>_frontier.jsonl`` (one row per shot; reruns resume) and, once every
shot is decoded, ``<dataset>_sweep.csv`` and ``<dataset>_summary.json``.
"""

from __future__ import annotations

import argparse
import csv
import fcntl
import gzip
import json
import math
import os
import resource
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import stim

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "runner" / "experiments" / "memory"))
import frontier_physical_error_count as fpec  # noqa: E402

K = 512
DELTA = 1e9
#: (detector limbs, observable limbs, checkout); the first that fits a dataset is used.
FRONTIER_BUILDS = (
    (64, 8, HERE.parents[2] / "guppy-qec" / ".venv" / "lib64" / "python3.13" / "site-packages"),
)
#: Larger DEMs use Frontier's binary engine (same posterior, slower) instead of a rebuilt native one.
BINARY_REPO = FRONTIER_BUILDS[0][2]
BUILD_LOCK = Path("/tmp/frontier_binary_build.lock")
#: Discarded shots per T gate at which the summary reports the retained infidelity (as in Fig. 4b).
SUMMARY_DISCARD_PER_T = 2e-4
_API: dict = {}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("datasets", type=Path, nargs="+", help="build_dems.py dataset folders")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=32)
    parser.add_argument("--limit", type=int, help="only the first N shots (testing)")
    parser.add_argument("--shard", default="0/1", help="I/N: only shots I, I+N, ... (no summary)")
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    index, count = map(int, args.shard.split("/"))
    for dataset in args.datasets:
        decode_dataset(dataset, args.output_dir, args.workers, args.limit, index, count)


def decode_dataset(
    dataset: Path, output_dir: Path, workers: int, limit: int | None, index: int = 0, count: int = 1
) -> None:
    manifest = json.loads((dataset / "manifest.json").read_text())
    records = [json.loads(line) for line in (dataset / "shots.jsonl").read_text().splitlines()]
    if limit is not None:
        records = records[:limit]
    records = records[index::count]
    repo = frontier_repo(manifest["num_detectors"], manifest["num_observables"])
    output = output_dir / f"{dataset.name}_frontier.jsonl"
    rows = {(row["job_item"], row["shot_id"]): row for row in _load_saved(output)}
    todo = [r for r in records if (r["job_item"], r["shot_id"]) not in rows]
    print(
        f"{dataset.name}: {len(records)} shots, {len(rows)} already decoded, Frontier {repo}",
        flush=True,
    )
    started = time.perf_counter()
    # A fresh process per shot keeps each worker's memory at one shot's peak.
    with (
        ProcessPoolExecutor(
            workers, initializer=_init, initargs=(str(repo),), max_tasks_per_child=1
        ) as pool,
        output.open("a") as handle,
    ):
        futures = [pool.submit(decode, record, str(dataset / record["dem"])) for record in todo]
        for done, future in enumerate(as_completed(futures), 1):
            row = future.result()
            handle.write(json.dumps(row, allow_nan=False) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
            rows[(row["job_item"], row["shot_id"])] = row
            if done % 50 == 0 or done == len(todo):
                print(f"  {done}/{len(todo)} ({time.perf_counter() - started:.0f}s)", flush=True)
    ordered = [rows[(r["job_item"], r["shot_id"])] for r in records]
    if limit is None and count == 1:
        write_summary(dataset.name, ordered, manifest, repo, output_dir)


def frontier_repo(num_detectors: int, num_observables: int) -> Path:
    for detector_limbs, observable_limbs, repo in FRONTIER_BUILDS:
        if num_detectors <= 64 * detector_limbs and num_observables <= 64 * observable_limbs:
            return repo
    return BINARY_REPO


def _load_saved(path: Path) -> list[dict]:
    """Rows saved by earlier runs; the file is rewritten without any line a crash cut short."""
    rows = []
    if path.exists():
        for line in path.read_text().splitlines():
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
        temporary = path.with_suffix(".tmp")
        temporary.write_text("".join(json.dumps(row, allow_nan=False) + "\n" for row in rows))
        temporary.replace(path)
    return rows


def decode(record: dict, dem_path: str) -> dict:
    api = _API["api"]
    started = time.perf_counter()
    binary = record["num_detectors"] > 64 * FRONTIER_BUILDS[0][0]
    # One binary-engine model build at a time keeps the summed peaks under the memory limit.
    with BUILD_LOCK.open("w") if binary else open(os.devnull) as lock:
        if binary:
            fcntl.flock(lock, fcntl.LOCK_EX)
        dem = stim.DetectorErrorModel(gzip.decompress(Path(dem_path).read_bytes()).decode())
        model = fpec._build_tilted_model(dem, 0.0, api).model
        del dem
    syndrome = sum(1 << detector for detector in record["detection_events"])
    if binary:
        from tools.frontier_decoder import decode_frontier_committee

        result = decode_frontier_committee(
            model,
            syndrome,
            K=K,
            Delta=DELTA,
            score_alpha=fpec.FRONTIER_SCORE_ALPHA,
            metric_mode=fpec.FRONTIER_METRIC_MODE,
            _engine="binary",
        )
        payload = {
            "status": result.status,
            "terminal_log_masses": result.terminal_log_masses,
            "log_evidence": result.log_evidence,
        }
    else:
        backward = api["coerce_model"](model, syndrome_int=syndrome, direction="backward")
        (payload,) = api["decode_committee_many"](
            model,
            backward,
            [syndrome],
            K=K,
            Delta=DELTA,
            score_alpha=fpec.FRONTIER_SCORE_ALPHA,
            metric_mode=fpec.FRONTIER_METRIC_MODE,
            int_metric_scale=fpec.FRONTIER_INT_METRIC_SCALE,
        )
    # Every shot has its own model, which Frontier would otherwise cache by object id in this worker.
    frontier_decoder = sys.modules["tools.frontier_decoder"]
    frontier_decoder._NATIVE_MODEL_CACHE.clear()
    frontier_decoder._NATIVE_COMPATIBILITY_CACHE.clear()
    frontier_decoder._BINARY_COMPATIBILITY_CACHE.clear()

    evidence = float(payload["log_evidence"])
    masses = {int(c): float(m) for c, m in dict(payload["terminal_log_masses"]).items()}
    reduction = gauge_reduction(int(mask, 16) for mask in record["gauge_masks"])
    reduced: dict[int, list[float]] = {}
    for logical_class, mass in masses.items():
        reduced.setdefault(reduce_mask(logical_class, reduction), []).append(mass)
    reduced_masses = {c: _logsumexp(values) for c, values in reduced.items()}
    live = sum(int(flip) << r for r, flip in enumerate(record["recorded_flips"]))
    live_reduced = reduce_mask(live, reduction)
    top = max(reduced_masses, key=reduced_masses.get) if reduced_masses else None
    p_live = _probability(reduced_masses.get(live_reduced, -math.inf), evidence)
    return {
        "job_item": record["job_item"],
        "shot_id": record["shot_id"],
        "logical_error": record["outcome"],
        "replay_ok": record["replay_ok"],
        "status": str(payload["status"]),
        "live_flagged": int(bool(record["erased_rounds"])),
        "p_live_correct": p_live,
        "frontier_uncertainty": 1.0 - p_live,
        "p_live_correct_exact": _probability(masses.get(live, -math.inf), evidence),
        "frontier_top_is_live": top == live_reduced,
        "frontier_top_posterior": (
            _probability(reduced_masses[top], evidence) if top is not None else None
        ),
        "terminal_classes": len(masses),
        "fired_detectors": len(record["detection_events"]),
        "log_evidence": evidence if math.isfinite(evidence) else None,
        "dem_sha256": record["dem_sha256"],
        "seconds": time.perf_counter() - started,
        "peak_rss_gb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6,
    }


def gauge_reduction(vectors) -> list[tuple[int, int]]:
    """Echelon basis ``[(pivot, vector)]`` of the gauge vectors, as in ``tseq_dem.fault_symptoms``."""
    reduction: list[tuple[int, int]] = []
    for vector in vectors:
        vector = reduce_mask(vector, reduction)
        if vector:
            reduction.append((vector.bit_length() - 1, vector))
    return reduction


def reduce_mask(mask: int, reduction: list[tuple[int, int]]) -> int:
    """Canonical representative of ``mask`` modulo the gauge vectors (pivot bits cleared)."""
    for pivot, vector in reduction:
        if mask >> pivot & 1:
            mask ^= vector
    return mask


def write_summary(name: str, rows: list[dict], manifest: dict, repo: Path, output_dir: Path) -> None:
    """Fig. 4b-style post-selection sweep: discard by uncertainty, retained infidelity per T."""
    num_t = int(manifest["num_t"])
    order = sorted(range(len(rows)), key=lambda i: -rows[i]["frontier_uncertainty"])
    total = len(rows)
    total_errors = sum(row["logical_error"] for row in rows)
    points, removed_errors = [], 0
    for discarded in range(total):
        if discarded:
            removed_errors += rows[order[discarded - 1]]["logical_error"]
        kept = total - discarded
        points.append(
            {
                "discarded": discarded,
                "kept": kept,
                "kept_errors": total_errors - removed_errors,
                "discard_rate_per_t": discarded / (total * num_t),
                "infidelity_per_t": (total_errors - removed_errors) / (kept * num_t),
            }
        )
    with (output_dir / f"{name}_sweep.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(points[0]))
        writer.writeheader()
        writer.writerows(points)
    selected = points[int(SUMMARY_DISCARD_PER_T * total * num_t + 1e-9)]
    summary = {
        "dataset": name,
        "code": manifest["code"],
        "num_t": num_t,
        "shots": total,
        "raw_errors": total_errors,
        "raw_infidelity_per_t": total_errors / (total * num_t),
        f"at_{SUMMARY_DISCARD_PER_T:g}_discard_per_t": selected,
        "status_counts": dict(Counter(row["status"] for row in rows)),
        "replay_failures": sum(not row["replay_ok"] for row in rows),
        "frontier_top_is_live": sum(row["frontier_top_is_live"] for row in rows),
        "mean_p_live_correct": sum(row["p_live_correct"] for row in rows) / total,
        "shots_where_gauge_quotient_changes_p_live": sum(
            not math.isclose(row["p_live_correct"], row["p_live_correct_exact"], rel_tol=1e-12)
            for row in rows
        ),
        "frontier": {
            "checkout": str(repo),
            "commit": "5d5a6096",
            "K": K,
            "Delta": DELTA,
            "score_alpha": fpec.FRONTIER_SCORE_ALPHA,
            "metric_mode": fpec.FRONTIER_METRIC_MODE,
            "int_metric_scale": fpec.FRONTIER_INT_METRIC_SCALE,
            "scope": "global: the whole shot's syndrome, no window",
        },
        "dem": {"noise": manifest["noise"], "guppy_qec_revision": manifest["guppy_qec_revision"]},
        "decode_seconds_total": sum(row["seconds"] for row in rows),
    }
    (output_dir / f"{name}_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps({k: v for k, v in summary.items() if k not in ("frontier", "dem")}), flush=True)


def _init(repo: str) -> None:
    os.environ["FRONTIER_NATIVE_BATCH_THREADS"] = "1"
    _API["api"] = fpec._load_frontier(Path(repo))


def _probability(log_mass: float, log_evidence: float) -> float:
    if not (math.isfinite(log_mass) and math.isfinite(log_evidence)):
        return 0.0
    return min(1.0, max(0.0, math.exp(log_mass - log_evidence)))


def _logsumexp(values: list[float]) -> float:
    top = max(values)
    if not math.isfinite(top):
        return top
    return top + math.log(sum(math.exp(v - top) for v in values))


if __name__ == "__main__":
    main()
