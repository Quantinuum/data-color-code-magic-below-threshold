"""Frontier class posteriors of three example 4.8.8 40-T shots, for the explanatory figure.

Writes example_posteriors.json next to this file: per shot, the posterior of every logical class
Frontier found and which class the live decoder applied.

Its inputs, the T-sequence decoder modules (run_frontier_tseq, tseq_dem), the guppy_qec version the
jobs ran (sources/) and the uncompressed 4.8.8 40-T mirror export, are not included; the script is
kept as provenance of example_posteriors.json.
"""

import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import run_frontier_tseq as r
import tseq_dem as m
from run_frontier_tseq import fpec

HERE = Path(__file__).resolve().parent
HARDWARE = HERE.parent / "488_t_n_40_escalation_cap_1.json"
SOURCE = HERE / "sources/guppy_qec"  # guppy_qec version the 4.8.8 40-T jobs ran
FRONTIER = Path(sys.prefix) / "lib64/python3.13/site-packages"
EXAMPLES = {"low": (5102512, 410), "ambiguous": (5102512, 339), "high": (5102512, 363)}


def main() -> None:
    shots = {(s.job_item, s.shot_id): s for s in m.load_shots(HARDWARE)}
    todo = [(name, shots[key]) for name, key in EXAMPLES.items()]
    with ProcessPoolExecutor(len(todo), initializer=r._init, initargs=(FRONTIER, "color_488_d5", SOURCE)) as pool:
        results = dict(zip(EXAMPLES, pool.map(posteriors, [shot for _, shot in todo])))
    (HERE / "example_posteriors.json").write_text(json.dumps(results, indent=1))
    for name, result in results.items():
        print(name, result["shot_id"], "live", result["live_posterior"], "classes", len(result["classes"]))


def posteriors(shot: m.Shot) -> dict:
    api = r._API["api"]
    builder, rounds, _ = m.build(shot, m.Noise(), r._API["program"])
    symptoms, num_detectors, num_observables, reduction = m.fault_symptoms(builder, rounds)
    dem = m.to_dem(symptoms, num_detectors, num_observables)
    syndrome = m.hardware_syndrome(builder, rounds, shot)
    model = fpec._build_tilted_model(dem, 0.0, api).model
    backward = api["coerce_model"](model, syndrome_int=syndrome, direction="backward")
    (payload,) = api["decode_committee_many"](
        model, backward, [syndrome], K=r.K, Delta=1e9, score_alpha=fpec.FRONTIER_SCORE_ALPHA,
        metric_mode=fpec.FRONTIER_METRIC_MODE, int_metric_scale=fpec.FRONTIER_INT_METRIC_SCALE,
    )
    evidence = float(payload["log_evidence"])
    classes = {int(c): math.exp(float(v) - evidence) for c, v in dict(payload["terminal_log_masses"]).items()}
    live = m.live_class(shot, reduction)
    return {
        "job_item": shot.job_item, "shot_id": shot.shot_id, "logical_error": shot.outcome,
        "fired_detectors": syndrome.bit_count(), "live_class": live,
        "live_posterior": classes.get(live, 0.0),
        "classes": sorted(([c, p] for c, p in classes.items()), key=lambda cp: -cp[1]),
    }


if __name__ == "__main__":
    main()
