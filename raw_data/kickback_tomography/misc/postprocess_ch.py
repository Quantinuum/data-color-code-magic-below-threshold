"""Postprocessing for CH/CX-based kickback tomography (2-round and 3-round).

Each cultivation block emits 4 bits [m0_r1, m1_r1, m0_r2, m1_r2]:
  - m1_r1, m1_r2 → Bell-pair flags
  - m0_r1, m0_r2 → kickback bits (X_L / H_L) measured via the two Bell pairs

Post-selection (discard the shot if any of these fires):
  1. Prep flags fire (any of the 5 prep ancilla bits = 1, including the prep H
     observable — we keep only the prep-success direction)
  2. QEC syndromes (syn1, syn2, ...) ≠ 0
  3. Cult Bell-pair flags m1 ≠ 0 in any cult block
  4. FT-agreement broken in any cult block (m0_r1 ≠ m0_r2)
  5. Inter-cult inconsistency (cult1.m0 ≠ cult2.m0 [≠ cult3.m0])
  6. Data syndrome (PARITY_CHECK @ data) ≠ 0

Among accepted shots, the cult m0 value is consistent across all cult blocks. Then:
  - cult m0 = 0 → success
  - cult m0 = 1 → logical error (state was prep H_L = +1 at prep, but cult Bell
       measurements consistently report H_L = −1; an undetected logical flip
       happened between prep and the first cult)

Metrics:
  - acceptance_rate    = #accepted / #total
  - logical_error_rate = #(accepted ∧ cult m0 = 1) / #accepted
  - fidelity           = 1 − logical_error_rate

Usage:
    from postprocess_ch import analyze_2round, analyze_3round, save_results
"""

import json

import numpy as np

# Steane [[7,1,3]] parity check matrix
PARITY_CHECK = np.array(
    [
        [0, 0, 0, 1, 1, 1, 1],
        [0, 1, 1, 0, 0, 1, 1],
        [1, 0, 1, 0, 1, 0, 1],
    ],
    dtype=np.uint8,
)

# Logical Z: Z₀Z₁Z₂
LOGICAL_Z = np.array([1, 1, 1, 0, 0, 0, 0], dtype=np.uint8)


def _to_bits(val) -> np.ndarray:
    """Convert a result field to a flat numpy uint8 array."""
    if isinstance(val, np.ndarray):
        return val.flatten().astype(np.uint8)
    if isinstance(val, (list, tuple)):
        arr = np.array(val, dtype=np.uint8)
        return arr.flatten()
    return np.array([int(val)], dtype=np.uint8)


def data_syndrome(data_bits: np.ndarray) -> np.ndarray:
    """Compute Z-syndrome from 7 data measurement bits."""
    return (PARITY_CHECK @ data_bits) % 2


def logical_z(data_bits: np.ndarray) -> int:
    """Compute logical Z measurement: Z_L = data[0] ⊕ data[1] ⊕ data[2]."""
    return int((LOGICAL_Z @ data_bits) % 2)


def _cult_detector_ok(cult_arr: np.ndarray) -> np.ndarray:
    """Cultivation detector mask (post-selection only — does NOT include the observable).

    Input: (N, 4) array with columns [m0_r1, m1_r1, m0_r2, m1_r2].

    Detectors:
      - m1_r1 = 0 (Bell flag round 1)
      - m1_r2 = 0 (Bell flag round 2)
      - m0_r1 = m0_r2 (FT agreement)

    m0 itself is the *logical observable* (X_L for Clifford / H_L for CH cult), not a
    detector; including it in post-selection would discard every logical-error event.
    """
    return (cult_arr[:, 1] == 0) & (cult_arr[:, 3] == 0) & (cult_arr[:, 0] == cult_arr[:, 2])


def _cult_observable(cult_arr: np.ndarray) -> np.ndarray:
    """Cultivation observable contribution per shot: m0_r2 (second-round kickback bit).

    Matches OBSERVABLE_INCLUDE(0) rec[-2] in the stim reference (steane_kt_interleaved.py).
    Across multiple cult blocks the per-block contributions XOR together to form the
    full logical observable.
    """
    return cult_arr[:, 2]


def analyze_3round(shots: list[dict], label: str = "") -> dict:
    """Analyze 3-round CH/CX kickback tomography results.

    Expected keys per shot: prep(2), syn0(6), cult1(4), syn1(6),
    cult2(4), syn2(6), cult3(4), syn3(6), data(7)
    """
    total = len(shots)
    if total == 0:
        return {"label": label, "total_shots": 0}

    # Parse all shots into arrays
    prep_arr = np.array([_to_bits(s["prep"]) for s in shots])
    syn0_arr = np.array([_to_bits(s["syn0"]) for s in shots])
    syn1_arr = np.array([_to_bits(s["syn1"]) for s in shots])
    syn2_arr = np.array([_to_bits(s["syn2"]) for s in shots])
    syn3_arr = np.array([_to_bits(s["syn3"]) for s in shots])
    cult1_arr = np.array([_to_bits(s["cult1"]) for s in shots])
    cult2_arr = np.array([_to_bits(s["cult2"]) for s in shots])
    cult3_arr = np.array([_to_bits(s["cult3"]) for s in shots])
    data_arr = np.array([_to_bits(s["data"]) for s in shots])

    # Prep flags = 0
    prep_ok = np.all(prep_arr == 0, axis=1)

    # QEC syndromes = 0
    syn_ok = (
        np.all(syn0_arr == 0, axis=1)
        & np.all(syn1_arr == 0, axis=1)
        & np.all(syn2_arr == 0, axis=1)
        & np.all(syn3_arr == 0, axis=1)
    )

    # Within-cult detectors: Bell flags = 0 and FT agreement
    cult_det_ok = (
        _cult_detector_ok(cult1_arr) & _cult_detector_ok(cult2_arr) & _cult_detector_ok(cult3_arr)
    )

    # Inter-cult consistency: all cult m0 values must agree
    inter_cult_ok = (cult1_arr[:, 2] == cult2_arr[:, 2]) & (cult2_arr[:, 2] == cult3_arr[:, 2])

    # Data syndrome = 0
    data_syn = np.array([data_syndrome(d) for d in data_arr])
    data_syn_ok = np.all(data_syn == 0, axis=1)

    # Progressive post-selection masks
    mask_prep_syn = prep_ok & syn_ok
    mask_prep_syn_cult = prep_ok & syn_ok & cult_det_ok & inter_cult_ok
    mask_accepted = mask_prep_syn_cult & data_syn_ok

    n_state_prep = int(np.sum(prep_ok))
    n_prep_syn = int(np.sum(mask_prep_syn))
    n_accepted = int(np.sum(mask_accepted))
    acceptance_rate = n_accepted / total
    discard_rate = 1.0 - acceptance_rate

    # Logical observable per accepted shot: cult m0 (consistent across blocks).
    obs = cult1_arr[:, 2]
    n_correct = int(np.sum(mask_accepted & (obs == 0)))
    n_errors = int(np.sum(mask_accepted & (obs == 1)))
    fidelity = n_correct / n_accepted if n_accepted > 0 else float("nan")
    logical_error_rate = n_errors / n_accepted if n_accepted > 0 else float("nan")

    # Cult-detector failure rate: among prep+syn accepted, fraction failing cult detectors.
    n_cult_fail = n_prep_syn - int(np.sum(mask_prep_syn & cult_det_ok))
    cult_fail_rate = n_cult_fail / n_prep_syn if n_prep_syn > 0 else float("nan")

    stats = {
        "label": label,
        "total_shots": total,
        "accepted": n_accepted,
        "discard_rate": discard_rate,
        "acceptance_rate": acceptance_rate,
        "correct": n_correct,
        "errors": n_errors,
        "fidelity": fidelity,
        "logical_error_rate": logical_error_rate,
        "cult_detector_failure_rate": cult_fail_rate,
        "progressive": {
            "state_prep": n_state_prep,
            "prep+syn": n_prep_syn,
            "prep+syn+cult": int(np.sum(mask_prep_syn_cult)),
            "all": n_accepted,
        },
    }

    _print_results(stats, "3-Round")
    return stats


def analyze_2round(shots: list[dict], label: str = "") -> dict:
    """Analyze 2-round CH/CX kickback tomography results.

    Expected keys per shot: prep(5), cult1(4), syn1(6), cult2(4), syn2(6), data(7)
    """
    total = len(shots)
    if total == 0:
        return {"label": label, "total_shots": 0}

    # Parse all shots into arrays
    prep_arr = np.array([_to_bits(s["prep"]) for s in shots])
    cult1_arr = np.array([_to_bits(s["cult1"]) for s in shots])
    syn1_arr = np.array([_to_bits(s["syn1"]) for s in shots])
    cult2_arr = np.array([_to_bits(s["cult2"]) for s in shots])
    syn2_arr = np.array([_to_bits(s["syn2"]) for s in shots])
    data_arr = np.array([_to_bits(s["data"]) for s in shots])

    # Prep flags = 0
    prep_ok = np.all(prep_arr == 0, axis=1)

    # QEC syndromes = 0
    syn_ok = np.all(syn1_arr == 0, axis=1) & np.all(syn2_arr == 0, axis=1)

    # Within-cult detectors: Bell flags = 0 and FT agreement (m0_r1 = m0_r2)
    cult_det_ok = _cult_detector_ok(cult1_arr) & _cult_detector_ok(cult2_arr)

    # Inter-cult consistency: cult1.m0 must equal cult2.m0 (Bell measurements consistent
    # across blocks). Mixed values → discard.
    inter_cult_ok = cult1_arr[:, 2] == cult2_arr[:, 2]

    # Data syndrome = 0
    data_syn = np.array([data_syndrome(d) for d in data_arr])
    data_syn_ok = np.all(data_syn == 0, axis=1)

    # Progressive post-selection masks
    mask_prep_syn = prep_ok & syn_ok
    mask_prep_syn_cult = prep_ok & syn_ok & cult_det_ok & inter_cult_ok
    mask_accepted = mask_prep_syn_cult & data_syn_ok

    n_state_prep = int(np.sum(prep_ok))
    n_prep_syn = int(np.sum(mask_prep_syn))
    n_accepted = int(np.sum(mask_accepted))
    acceptance_rate = n_accepted / total
    discard_rate = 1.0 - acceptance_rate

    # Logical observable per accepted shot: cult m0 (consistent across blocks → use
    # cult1.m0_r2). prep[1] = 0 is enforced by the prep detector, so the success vs
    # logical-error split is just whether cult m0 read 0 or 1.
    obs = cult1_arr[:, 2]
    n_correct = int(np.sum(mask_accepted & (obs == 0)))
    n_errors = int(np.sum(mask_accepted & (obs == 1)))
    fidelity = n_correct / n_accepted if n_accepted > 0 else float("nan")
    logical_error_rate = n_errors / n_accepted if n_accepted > 0 else float("nan")

    # Cult-detector failure rate: among prep+syn accepted, fraction failing cult detectors.
    n_cult_fail = n_prep_syn - int(np.sum(mask_prep_syn & cult_det_ok))
    cult_fail_rate = n_cult_fail / n_prep_syn if n_prep_syn > 0 else float("nan")

    stats = {
        "label": label,
        "total_shots": total,
        "accepted": n_accepted,
        "discard_rate": discard_rate,
        "acceptance_rate": acceptance_rate,
        "correct": n_correct,
        "errors": n_errors,
        "fidelity": fidelity,
        "logical_error_rate": logical_error_rate,
        "cult_detector_failure_rate": cult_fail_rate,
        "progressive": {
            "state_prep": n_state_prep,
            "prep+syn": n_prep_syn,
            "prep+syn+cult": int(np.sum(mask_prep_syn_cult)),
            "all": n_accepted,
        },
    }

    _print_results(stats, "2-Round")
    return stats


def _print_results(stats: dict, circuit_type: str) -> None:
    """Print results summary."""
    label = stats.get("label", "")
    print(f"\n{'=' * 60}")
    print(f"  {circuit_type} CH/CX Kickback Tomography: {label}")
    print(f"{'=' * 60}")
    print(f"  Total shots:          {stats['total_shots']}")
    print(
        f"  Acceptance rate:      {stats['acceptance_rate']:.4f}  ({stats['accepted']}/{stats['total_shots']})"
    )
    print(f"  Discard rate:         {stats['discard_rate']:.4f}")
    print(
        f"  Fidelity (obs=0|acc): {stats['fidelity']:.4f}  ({stats['correct']} correct, {stats['errors']} errors)"
    )
    print(f"  Logical error rate:   {stats['logical_error_rate']:.2e}")
    print("\n  Progressive post-selection:")
    for level, count in stats["progressive"].items():
        print(f"    {level}: {count} ({100 * count / stats['total_shots']:.1f}%)")
    print("\n  Cult-detector failure rate (Bell flags / FT-agreement, among prep+syn):")
    print(f"    {stats['cult_detector_failure_rate']:.2e}")
    print()


def save_results(stats: dict, path: str) -> None:
    """Save results dictionary to JSON."""

    def _convert(v):
        if isinstance(v, dict):
            return {k: _convert(vv) for k, vv in v.items()}
        if isinstance(v, (np.floating, np.float64)):
            return float(v)
        if isinstance(v, (np.integer, np.int64)):
            return int(v)
        return v

    with open(path, "w") as f:
        json.dump(_convert(stats), f, indent=2)
    print(f"Saved results to {path}")
