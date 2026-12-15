"""Run kickback-tomography postprocessing on one or more Bitstrings files (.json or .json.gz).

Usage:
    python postprocessing_kickback_hardware.py                  # all Bitstrings/kickback_t_2round_ch*.json.gz
    python postprocessing_kickback_hardware.py a.json.gz ...    # specific files
    python postprocessing_kickback_hardware.py --verbose ...    # full per-file summaries too
    python postprocessing_kickback_hardware.py --save DIR ...   # write per-file + pooled stats JSONs to DIR

With multiple files a per-file comparison table is printed, followed by a pooled
summary over all shots combined. The circuit type (2-round vs 3-round) is
auto-detected from the shot keys.
"""

import argparse
import contextlib
import gzip
import io
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "misc"))

from postprocess_ch import analyze_2round, analyze_3round, save_results

BITSTRINGS = Path(__file__).resolve().parent / "Bitstrings"
DEFAULT_GLOB = "kickback_t_2round_ch*.json.gz"


def _analyze(shots, label, quiet):
    """Dispatch to the 2-/3-round analyzer; optionally suppress its printout."""
    keys = set(shots[0].keys())
    fn = analyze_3round if ({"syn0", "cult3"} & keys) else analyze_2round
    if quiet:
        with contextlib.redirect_stdout(io.StringIO()):
            return fn(shots, label=label)
    return fn(shots, label=label)


def _cpct(n, total):
    return f"{100 * n / total:.2f}%" if total else "n/a"


def main() -> None:
    ap = argparse.ArgumentParser(
        description="Postprocess kickback-tomography shots from Bitstrings JSON files."
    )
    ap.add_argument(
        "json_paths", nargs="*", help=f"Files to process (default: Bitstrings/{DEFAULT_GLOB})."
    )
    ap.add_argument(
        "--verbose", action="store_true", help="Print the full summary block for every file."
    )
    ap.add_argument(
        "--save",
        metavar="DIR",
        type=Path,
        help="Write per-file and pooled stats to DIR/results_<name>.json.",
    )
    args = ap.parse_args()

    paths = [Path(p) for p in args.json_paths] or sorted(BITSTRINGS.glob(DEFAULT_GLOB))
    if not paths:
        raise SystemExit(f"No files given and none match {BITSTRINGS / DEFAULT_GLOB}")
    if args.save:
        args.save.mkdir(parents=True, exist_ok=True)

    per_file = []  # (name, stats)
    all_shots = []
    keysets = set()
    for path in paths:
        name = path.name.removesuffix(".gz").removesuffix(".json")
        with (gzip.open if path.suffix == ".gz" else open)(path, "rt") as f:
            shots = json.load(f)
        if not shots:
            print(f"  (skipping empty file {path})")
            continue
        stats = _analyze(shots, label=name, quiet=not args.verbose)
        per_file.append((name, stats))
        all_shots.extend(shots)
        keysets.add(frozenset(shots[0].keys()))
        if args.save:
            save_results(stats, str(args.save / f"results_{name}.json"))

    if not per_file:
        raise SystemExit("No non-empty files to process.")

    # Per-file comparison table.
    cols = f"{'sample':<34}{'N':>7}{'state-prep':>12}{'prep+syn':>11}{'+cult':>9}{'accept':>9}{'fid':>8}{'err':>5}"
    print("\n" + cols)
    print("-" * len(cols))
    tot = 0
    for name, s in per_file:
        p, N = s["progressive"], s["total_shots"]
        tot += N
        sp = _cpct(p["state_prep"], N) if "state_prep" in p else "n/a"
        print(
            f"{name:<34}{N:>7}{sp:>12}{_cpct(p['prep+syn'], N):>11}"
            f"{_cpct(p['prep+syn+cult'], N):>9}{_cpct(s['accepted'], N):>9}"
            f"{s['fidelity']:>8.4f}{s['errors']:>5}"
        )
    print("-" * len(cols))
    print(f"{'(files: ' + str(len(per_file)) + ')':<34}{tot:>7}")

    # Pooled summary over all shots combined (only if the files share a schema).
    if len(per_file) > 1:
        if len(keysets) > 1:
            print("\n(mixed circuit types across files -- skipping pooled summary)")
            return
        print("\n" + "#" * 60)
        print("  POOLED over all files")
        print("#" * 60)
        prefix = os.path.commonprefix([name for name, _ in per_file]).rstrip("_") or "pooled"
        pooled = _analyze(all_shots, label=f"{prefix} (pooled, {len(per_file)} files)", quiet=False)
        if args.save:
            save_results(pooled, str(args.save / f"results_{prefix}_pooled.json"))


if __name__ == "__main__":
    main()
