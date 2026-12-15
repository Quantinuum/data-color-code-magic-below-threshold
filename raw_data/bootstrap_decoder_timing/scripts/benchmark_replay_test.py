"""Focused tests for the local native timing harness, not a decoder reimplementation."""

import gzip
import json
import time
from pathlib import Path

import numpy as np
import pytest
from benchmark_replay import (
    Shot,
    bind_native_functions,
    classify_decision,
    collect_samples,
    get_phase,
    get_stats,
    load_export,
    make_program,
    save_results,
)
from selene_hugr_qis_compiler import compile_to_llvm_ir
from selene_sim import build

from guppy_qec import steane
from guppy_qec.decoders.replay import Decision, Decode, Update, replay_guppy


def test_phase_layout() -> None:
    assert [get_phase(i, 2, 2) for i in range(8)] == [
        "forward_warmup", "forward_warmup", "forward_injection", "forward_injection",
        "backward_warmup", "backward_injection", "backward_injection", "final_readout",
    ]


def test_ambiguity_is_not_just_erasure_or_escalation() -> None:
    ordinary = classify_decision(Decision(0, 0, (0, 0, 0, 0)))
    rescued = classify_decision(Decision(0, 0, (1, 0, 0, 0)))
    ambiguous = classify_decision(Decision(0, 1, (1, 1, 0, 0)))
    empty = classify_decision(Decision(0, 1, (1, 0, 0, 0)))
    narrowed = classify_decision(Decision(0, 0, (1, 0, 0, 1)))
    assert ordinary["route"] == "in_budget"
    assert rescued["route"] == "escalated_rescue" and not rescued["ambiguous"]
    assert ambiguous["ambiguous"] == ambiguous["ambiguity_involved"] == 1
    assert empty["route"] == "no_explanation_fallback" and not empty["ambiguous"]
    assert narrowed["ambiguity_involved"] and not narrowed["ambiguous"]


def test_native_binding_only_replaces_external_declarations() -> None:
    original = (
        '@start = private constant [28 x i8] c"USER:INT:clock_decode_start"\n'
        '@end = private constant [20 x i8] c"USER:INT:decode_ns"\n'
        '  call void @print_int(ptr nonnull @start, i64 27, i64 0)\n'
        '  call void @print_int(ptr nonnull @end, i64 19, i64 0)\n'
        "define i64 @decoder(i64 %v) { ret i64 %v }\n"
    )
    bound = bind_native_functions(original)
    assert "define i64 @decoder(i64 %v) { ret i64 %v }\n" in bound
    assert "call i64 @clock_gettime_nsec_np(i32 4)" in bound
    assert "@native_decode_start = private global i64 0" in bound
    with pytest.raises(ValueError, match="paired decode clock markers"):
        bind_native_functions("")


def test_loader_keeps_repeated_ids_and_aborted_prefixes(tmp_path: Path) -> None:
    pairs = [["shot_id", 7], ["dagger_flags_forward", [0]]]
    for index in range(5):
        pairs += [["measurement_basis_is_x", int(index < 4)], ["measurements", 0],
                  ["decoder_flips", 0], ["decoder_erasures", 0],
                  ["decoder_flags", [0, 0, 0, 0]]]
    pairs += [["outcome", 0]]
    empty = [["shot_id", 8], ["dagger_flags_forward", [0]]]
    document = {"items": [
        {"result_id": "a", "response": {"data": {"attributes": {"results": [pairs, empty]}}}},
        {"result_id": "b", "response": {"data": {"attributes": {"results": [pairs]}}}},
    ]}
    file = tmp_path / "steane_t_n_2_escalation_cap_1.json"
    file.write_text(json.dumps(document))
    metadata, shots = load_export(file)
    assert (metadata["shots"], metadata["completed_shots"], metadata["decodes"]) == (3, 2, 10)
    assert [shot.shot_id for shot in shots] == [7, 8, 7]
    assert [shot.item_index for shot in shots] == [0, 0, 1]
    assert shots[0].records[1]["update_after"] == 0
    assert shots[0].records[3]["update_after"] == 1
    assert shots[0].records[4]["s_gate_before"] == 1
    assert len(load_export(file, 1)[1]) == 1
    gzipped = tmp_path / "steane_t_n_2_escalation_cap_1.json.gz"
    gzipped.write_bytes(gzip.compress(file.read_bytes()))
    gzipped_metadata, gzipped_shots = load_export(gzipped)
    assert gzipped_shots == shots
    assert gzipped_metadata == {**metadata, "file": gzipped.name}


def test_statistics_have_exact_units() -> None:
    stats = get_stats([100, 200, 300])
    assert stats["median"] == stats["mean"] == 200
    assert stats["count"] == 3
    assert get_stats([])["median"] is None
    assert time.CLOCK_MONOTONIC_RAW == 4


def test_native_wrapper_matches_standard_guppy_replay(tmp_path: Path) -> None:
    calls = [
        [Decode((False, False, False)), Decode((True, True, False)), Update(1),
         Decode((True, False, True)), Update(0), Decode((False, False, False))],
        [Decode((True, True, True)), Update(1), Decode((False, True, False))],
        [],
    ]
    oracle = replay_guppy(calls, steane.bootstrap_decoder_factory(escalation_cap=1))
    records_per_shot = [
        [{"syndrome": 0, "update_after": -1}, {"syndrome": 3, "update_after": 1},
         {"syndrome": 5, "update_after": 0}, {"syndrome": 0, "update_after": -1}],
        [{"syndrome": 7, "update_after": 1}, {"syndrome": 2, "update_after": -1}],
        [],
    ]
    shots = []
    for shot_index, records in enumerate(records_per_shot):
        for index, record in enumerate(records):
            record.update(decode_index=index, phase="test", s_gate_before=0,
                          online=oracle[shot_index][index])
        shots.append(Shot(0, "test", shot_index, shot_index, shot_index < 2, 0, records))
    values = []
    for records in records_per_shot:
        for record in records:
            values.extend((record["syndrome"], record["update_after"]))
    program = make_program(steane, 1, [4, 2, 0], values, 2)
    llvm = compile_to_llvm_ir(program.compile().to_bytes())
    target = tmp_path / "test.helios.ll"
    target.write_text(bind_native_functions(llvm))
    runner = build(target, build_dir=tmp_path / "native")
    samples, decisions, elapsed, initialization, runtime = collect_samples(runner, shots, 2, 60.0)
    expected = [[d.logical_flips, d.erasures, *d.flags] for shot in oracle for d in shot]
    assert decisions.tolist() == expected
    assert samples.shape == (2, 6) and np.all(samples > 0)
    assert np.all(elapsed[:, 0] >= samples[:, :4].sum(axis=1))
    assert np.all(elapsed[:, 1] >= samples[:, 4:].sum(axis=1))
    assert np.all(initialization > 0) and runtime > 0
    metadata = {"file": "synthetic", "code": "steane", "num_t": 2, "shots": 3,
                "completed_shots": 2, "decodes": 6}
    summary = save_results(tmp_path, metadata, shots, samples, decisions, elapsed, initialization)
    assert summary["mismatching_decodes"] == 0
    assert summary["decode_us"]["count"] == 12
    assert (tmp_path / "decodes.csv.gz").exists()
    assert (tmp_path / "raw_shot_samples.csv").exists()