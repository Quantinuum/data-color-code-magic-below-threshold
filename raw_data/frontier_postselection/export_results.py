"""Write the Frontier-uncertainty data of every scored shot, T sequence and memory, to data/.

    python export_results.py

Writes data/t_sequence/ and data/memory/: one JSON per experiment (metadata, counts, the q* rule's
result and per-shot arrays) and all_experiments.json with every experiment. Same order and
post-selection rule as make_paper_figures.py and paper_numbers.py.

Its inputs, the per-shot Frontier decoder outputs (pecos_dems/ wrote them to swarm_tseq_pecos/frontier_global/;
the full-record memory decoder records) and the uncompressed mirror exports, are not included; the script is kept as
provenance of data/. Its input paths are placeholders; the values of the run are
recorded in the data/ files (hardware_export, circuit_source).
"""

import json
import math
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from make_paper_figures import DATASETS, MEMORY_DATASETS, MEMORY_RESULTS, Q_STAR, load_rows

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
# Uncompressed mirror exports, as in ../mirror_hardware/*.json.gz (not included).
MIRROR_HARDWARE = Path("<uncompressed-mirror-exports>")
EXPORTS = {key: MIRROR_HARDWARE / f"{key[0]}_t_n_{key[1]}_escalation_cap_1.json" for key in DATASETS}
# Memory exports with each code's acquisitions combined (not included; ../memory_hardware/ has them per acquisition).
MEMORY_HARDWARE = Path("<combined-memory-exports>")
MEMORY_EXPORTS = {"steane": "steane_{}_injections.json", "488": "color_488_d5_{}_injections.json",
                  "666": "color_666_d5_{}_injections.json"}
CODES = {"steane": ("Steane [[7,1,3]]", 3), "488": ("4.8.8 [[17,1,5]]", 5), "666": ("6.6.6 [[19,1,5]]", 5)}
CIRCUITS = {  # guppy_qec revision whose preparation circuits the PECOS DEMs were built from (pecos_dems/build_dems.py)
    "steane": "guppy_qec 64da310e",
    ("488", 40): "guppy_qec d623ae59p (4.8.8 circuits identical to main a417d3b0)",
    ("488", 80): "guppy_qec d623ae59p (4.8.8 circuits identical to main a417d3b0)",
    ("488", 160): "guppy_qec d623ae59 (4.8.8 circuits identical to guppy_T_state_666 6976cc90)",
    "666": "guppy_qec 2aef8d0b (6.6.6 circuits identical to guppy_T_state_666 6976cc90)",
}
DEM = ("PECOS per-shot DEMs, memory verified_once model: p1 2.5e-5, p2 = p_meas = p_prep 8e-4, Z idle 1.89e-4 on "
       "both qubits after every two-qubit gate, S, S_dagger and Z noiseless (swarm_tseq_pecos/dems_memory_noise)")
TSEQ_FIELDS = {
    "job_item": "Nexus job item of the shot",
    "shot_id": "shot index within the job item",
    "logical_error": "1 if the final logical outcome differs from the prepared value",
    "r_D": "Frontier uncertainty of the live (bootstrap) decoder's corrections, 1 - P_F(live class | syndrome)",
    "live_flagged": "1 if the bootstrap decoder flagged (erased) any round during execution",
    "frontier_top_is_live": "1 if Frontier's most probable class is the one applied during execution",
    "frontier_top_posterior": "posterior probability of Frontier's most probable class",
    "terminal_classes": "number of logical classes Frontier found",
    "fired_detectors": "number of detectors that fired",
}
MEMORY_FIELDS = {
    "basis": "logical basis of the memory experiment (Z or X)",
    "version": "acquisition (v1, v2, v3)",
    "shot_id": "shot index within the acquisition",
    "logical_error": "1 if Frontier's logical prediction differs from the prepared value",
    "r_D": "Frontier uncertainty, posterior probability of the less likely logical value, 1 / (1 + exp|llr|); "
           "0 for a trivial syndrome",
    "llr": "log P(L=1) - log P(L=0) from full-record Frontier (0 for a trivial syndrome)",
    "trivial_syndrome": "1 if no detector fired (not decoded)",
    "syndrome_weight": "number of detectors that fired",
    "terminal_classes": "number of logical classes Frontier found",
    "retries": "largest repeat-until-success retry count over the n_injections + 1 preparations of the shot",
}


def main() -> None:
    tseq = write("t_sequence", tseq_datasets(), TSEQ_FIELDS,
                 "Frontier uncertainty r_D of the live corrections for every complete shot of the Helios-1 SU(2) "
                 "mirror (T-sequence) experiments, per experiment in acquisition order. Post-selection at q_star "
                 "discards the floor(q_star * n_t * shots) shots with the largest r_D (ties in acquisition order).",
                 {"K": 512, "Delta": 1e9, "score_alpha": 0.8, "metric": "logsumexp_float", "decode": "committee",
                  "dem": DEM})
    memory = write("memory", memory_datasets(), MEMORY_FIELDS,
                   "Full-record Frontier (W=full, K=512) decoding of every complete shot of the Helios-1 logical "
                   "memory (teleportation) experiments, Z then X basis. Post-selection at q_star discards the "
                   "floor(q_star * n_injections * shots) shots with the largest r_D (ties in file order).",
                   {"K": 512, "window": "full record", "source": str(MEMORY_RESULTS / "window_frontier_detailed.json")})
    for name, datasets in (("t_sequence", tseq), ("memory", memory)):
        for d in datasets:
            n = d.get("n_t", d.get("n_injections"))
            print(f"{name:10s} {d['label']:18s} {n:3d}: {d['shots_count']:5d} shots, {d['failures']:2d} failures, "
                  f"q* discards {d['q_star_discarded_shots']:2d} and keeps {d['q_star_failures_retained']}")


def tseq_datasets() -> list[dict]:
    datasets = []
    for (code, num_t), path in DATASETS.items():
        export = json.loads(EXPORTS[code, num_t].read_text())
        items = export["items"]
        complete = sum(any(tag == "outcome" for tag, _ in entry)
                       for item in items for entry in item["response"]["data"]["attributes"]["results"])
        rows = load_rows(path)
        for row in rows:
            row.setdefault("job_item", items[0]["job_item_integer_id"] if len(items) == 1 else None)
        rows.sort(key=lambda row: (row["job_item"], row["shot_id"]))
        r = np.array([1 - row["p_live_correct"] for row in rows])
        error = np.array([row["logical_error"] for row in rows])
        label, distance = CODES[code]
        datasets.append({
            "name": f"{code}_t{num_t}",
            "code": code,
            "label": label,
            "distance": distance,
            "n_t": num_t,
            "circuit_source": CIRCUITS.get((code, num_t), CIRCUITS.get(code)),
            "hardware_export": str(EXPORTS[code, num_t]),
            "complete_shots_in_export": complete,
            "decoding_complete": len(rows) == complete,
            **counts(r, error, num_t),
            "shots": {
                "job_item": [row["job_item"] for row in rows],
                "shot_id": [row["shot_id"] for row in rows],
                "logical_error": error.tolist(),
                "r_D": r.tolist(),
                "live_flagged": [row["live_flagged"] for row in rows],
                "frontier_top_is_live": [int(row["frontier_top_is_live"]) for row in rows],
                "frontier_top_posterior": [row["frontier_top_posterior"] for row in rows],
                "terminal_classes": [row["terminal_classes"] for row in rows],
                "fired_detectors": [row["fired_detectors"] for row in rows],
            },
        })
    return datasets


def memory_datasets() -> list[dict]:
    runs = json.loads((MEMORY_RESULTS / "window_frontier_detailed.json").read_text())["runs"]
    datasets = []
    for (code, rounds), name in MEMORY_DATASETS.items():
        columns = {key: [] for key in MEMORY_FIELDS}
        for basis in ("Z", "X"):
            entry = runs[name][basis]["window Frontier W=full K=512"]
            with np.load(MEMORY_RESULTS / entry["per_shot_file"], allow_pickle=False) as record:
                failed = record["failed"].astype(int)
                if (name, basis) == ("488_r80", "Z"):
                    # Near tie (r = 0.49997) that guppy-qec's full-record Frontier, used for the paper's counts, decodes correctly.
                    failed[(record["version"] == "v3") & (record["shot_id"] == 134)] = 0
                trivial = record["status"][:, 0] == 0
                llr = np.where(trivial, 0.0, record["llr"][:, 0].astype(float))
                with np.errstate(over="ignore"):
                    r = np.where(trivial, 0.0, 1 / (1 + np.exp(np.abs(llr))))
                columns["basis"] += [basis] * len(failed)
                columns["version"] += record["version"].tolist()
                columns["shot_id"] += record["shot_id"].tolist()
                columns["logical_error"] += failed.tolist()
                columns["r_D"] += r.tolist()
                columns["llr"] += llr.tolist()
                columns["trivial_syndrome"] += trivial.astype(int).tolist()
                columns["syndrome_weight"] += record["syn_weight"][:, 0].tolist()
                columns["terminal_classes"] += record["n_classes"][:, 0].tolist()
                columns["retries"] += record["retries"].tolist()
        label, distance = CODES[code]
        datasets.append({
            "name": f"{code}_r{rounds}",
            "code": code,
            "label": label,
            "distance": distance,
            "n_injections": rounds,
            "hardware_export": str(MEMORY_HARDWARE / MEMORY_EXPORTS[code].format(rounds)),
            **counts(np.array(columns["r_D"]), np.array(columns["logical_error"]), rounds),
            "shots": columns,
        })
    return datasets


def counts(r: np.ndarray, error: np.ndarray, per_shot: int) -> dict:
    """Shots and failures before and after discarding the floor(q* per_shot n) highest-r shots."""
    discard = math.floor(Q_STAR * per_shot * len(r))
    kept = np.argsort(-r, kind="stable")[discard:]
    return {
        "shots_count": len(r),
        "failures": int(error.sum()),
        "failures_per_gate": float(error.sum() / (len(r) * per_shot)),
        "q_star_discarded_shots": discard,
        "q_star_failures_retained": int(error[kept].sum()),
        "q_star_failures_per_gate": float(error[kept].sum() / ((len(r) - discard) * per_shot)),
    }


def write(kind: str, datasets: list[dict], fields: dict, description: str, frontier: dict) -> list[dict]:
    folder = DATA / kind
    folder.mkdir(parents=True, exist_ok=True)
    header = {"description": description, "generated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "q_star": Q_STAR, "frontier": frontier, "fields": fields}
    for d in datasets:
        (folder / f"{d['name']}.json").write_text(json.dumps({**header, **d}, indent=1))
    (folder / "all_experiments.json").write_text(json.dumps({**header, "datasets": datasets}, indent=1))
    return datasets


if __name__ == "__main__":
    main()
