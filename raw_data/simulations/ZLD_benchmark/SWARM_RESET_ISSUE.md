# Swarm search: reset and idle loopholes, and how to close them

The swarm's evaluator scores some circuits too well. The benefit comes from how resets and idle noise
are counted, not from better fault tolerance. On hardware, every measured qubit must be reset
before it is used again. Once that rule is enforced, the benefit disappears. This note describes the
loopholes, shows where they come from, and gives a drop-in fix for the swarm's scoring step.

The `New_states*/` search outputs named below are not included; their benchmark copies are in
`circuits/state/` (see the Cases table in `README.md`).

## 1. The loopholes

### 1a. Reuse after a measurement is free

A measured qubit that reads 0 is left in |0⟩, wrong only with the readout error (1e-6). A reset prepares
|0⟩ with an 8e-4 error. The evaluator charges initialisation error only at an explicit `R` or at a
qubit's first use, so reusing a measured qubit without `R` gives a near-perfect |0⟩ for free.

Example: `New_states/optimal_state_17_1_5.tsim` (swarm researcher-167, [[17,1,5]]) contains no `R` at all
and reuses 5 check ancillas right after measuring them:

| Qubit | Measured at op | Reused at op | By |
|---|---:|---:|---|
| 18 | 121 | 129 | `CX 2 18` |
| 17 | 136 | 149 | `CX 34 17` |
| 20 | 143 | 167 | `CX 8 20` |
| 23 | 146 | 176 | `CX 32 23` |
| 22 | 179 | 188 | `CX 33 22` |

### 1b. Reset-then-measure as a herald (`R q; M q`)

Writing `R q; M q` and then using `q` turns the 8e-4 reset error into a detectable flip. The 1e-6
readout catches it, postselection discards the shot, and the qubit continues as a near-perfect |0⟩
for about 8e-4 discard per qubit.

Example: `New_states_19_1_5/optimal_circuit.tsim` (Candidate 2, [[19,1,5]]; same gates as
`../swarm_1915_best_export/circuit.tsim`) has **39** such pairs, and
all 39 qubits are then used without a reset. Unrelated gates between the `R` and the `M` (for example
`R 6; S 20; M 6`) hide the pattern from a line-by-line check.

### 1c. Data labels start error-free in the default mode

`ft_check_*_tsim.py` with `reset_mode=1` (the default) treats labels `0..n-1` as ideal |0⟩ and adds
noisy resets only to the other qubits. That's correct only if those labels are the data from the
start. Role-exchange circuits put cats and fresh qubits on low labels. Candidate 2 uses labels 0–18
for its cat ancillas ({0, 4}, {2, 10, 11, 16}) and 14 fresh output qubits, so in this mode they start
with no initialisation error.

### 1d. Single-qubit gates replace idle dephasing

The scheduler applies idle `Z_ERROR` (1.89e-4 per layer) only to qubits that do nothing in a layer. A
qubit doing a 1-qubit gate gets `DEPOLARIZE1(2.5e-5)` instead. Filling idle slots with gates that
cancel logically therefore lowers the score without changing the circuit's function.

Example: Candidate 2 has a pair of cancelling logical-Clifford layers (an H/S layer before its final
round and an S/H/X layer after it, 95 gates). Removing them leaves the noiseless output identical, but:

| | Expected idle-Z faults per shot | State infidelity (64M shots) |
|---|---:|---:|
| With the 95 gates (`optimal_1915_clean`) | 0.0232 | 1.83e-7 |
| Without them (`optimal_1915_noframe`) | 0.0416 | 7.56e-7 |

On hardware a qubit still dephases while a gate runs. Most of this gain is an accounting artefact.

## 2. Where it comes from

Both files are from the search evaluator's source repository; `codes/noise_model.py` is a port of the first to SymFT text, with the error model and the idling and
partitioning code kept verbatim; the second is not included.

- **`noise_model.py`, `abstract_to_symft_text`.** `R` → `X_ERROR(p_init)` after; `M` → flip with `p_meas`.
  Nothing re-initialises a qubit after `M`.
- **`noise_model.py`, `add_idling_gates_fast`.** Idle noise is applied only over empty slots on a qubit.
  `partition_circ` postpones every `R` to just before use, so a reset adds no idle time. After `M`, the
  qubit idles in |0⟩, where Z noise does nothing.
- **`ft_check_17_1_5_tsim.py`, `load_prep`** (also used for 19_1_5). It adds `R` only when
  `q not in seen`, i.e. only before a qubit's **first** use. In `reset_mode=1`, labels below `n_data`
  never get a reset.

```python
if q >= lowest and q not in seen and not is_reset:
    lines.append("R %d" % q)
seen.add(q)
```

## 3. Effect on reported numbers

| Circuit | Swarm's own score | ZLD benchmark (resets enforced, 64M shots) |
|---|---|---|
| [[17,1,5]] `optimal_state_17_1_5` | LER 7.31e-7, p_acc 0.862 | 1.24e-6, p_acc 0.857 (`researcher167_1715_reset`) |
| [[19,1,5]] `optimal_circuit` (Candidate 2) | n/a | 7.56e-7, p_acc 0.848 (`optimal_1915_noframe`: the 39 heralds and the 95-gate cancelling layer pair removed) |

The benchmark adds a noisy reset to every qubit at first use and before every reuse
(`common.reset_unreset` plus resets inserted by hand), uses p_meas = 1e-6, and accepts a shot only if
its full measurement record lies in the noiseless affine span.

## 4. Fix for the swarm's scoring step

Apply this to every candidate **before** it is simulated. Repair what can be repaired and reject what
is a loophole by construction. Enforce it in code, not only in the agents' instructions, because the
search will find any gap.

```python
import re

TWO_Q = {"CX", "CZ", "SWAP"}

def canonicalize(text):
    """Return (lines, trivial).

    lines   : the circuit with a noisy R before every qubit's first use (data included)
              and before every reuse after a measurement.
    trivial : qubits measured with no two-qubit gate since their reset / first use
              (R;M heralds, or measurements that carry no information about the state).
    """
    ops = [l.split() for l in text.splitlines() if l.strip() and not l.startswith("#")]
    out, live, measured, touched, trivial = [], set(), set(), {}, []
    for g, *qs in ops:
        qubits = [q for q in qs if re.fullmatch(r"\d+", q)]   # skips rec[-k] targets
        if g in ("R", "RZ"):
            live.update(qubits)
            measured.difference_update(qubits)
            touched.update({q: False for q in qubits})
        else:
            for q in qubits:
                if q not in live or q in measured:            # first use, or reuse after M
                    out.append("R " + q)
                    live.add(q)
                    measured.discard(q)
                    touched[q] = False
            if g in TWO_Q:
                touched.update({q: True for q in qubits})
            if g == "M":
                trivial += [q for q in qubits if not touched.get(q)]
                measured.update(qubits)
        out.append(" ".join([g, *qs]))
    return out, trivial


def score_candidate(text, evaluate):
    lines, trivial = canonicalize(text)
    if trivial:
        return None            # reject: herald / uninformative measurement
    return evaluate(lines)     # evaluate with p_meas = 1e-6 and noisy R on every qubit
```

What each part closes:

| Rule | Closes |
|---|---|
| Noisy `R` before every reuse after `M` | 1a |
| Reject any measurement with no two-qubit gate since the qubit's reset or first use | 1b |
| Noisy `R` before every qubit's first use, data labels included (replaces `reset_mode=1`) | 1c |

Checked on the circuits in this study:

| Circuit | Resets added | Rejected? |
|---|---:|---|
| `New_states_19_1_5/optimal_circuit.tsim` (Candidate 2 swarm source) | 39 | **yes**: 39 trivial measurements |
| `New_states/optimal_state_17_1_5.tsim` ([[17,1,5]] swarm source) | 40 (35 first use + 5 reuse) | no |
| `New_states_19_1_5/circuit_new_strict.tsim` (Candidate 1) | 19 | no |
| `circuits/state/optimal_1915_noframe.tsim` (Candidate 2, cleaned) | 36 (first use only) | no |
| `circuits/state/researcher167_1715_reset.tsim` | 35 (first use only) | no |

### Closing 1d (idle noise during single-qubit gates)

In `add_idling_gates_fast` (or in the noisy-text emitter), also apply the per-layer idle channel to a
qubit during layers in which it executes a 1-qubit gate. Equivalently, apply `Z_ERROR(1.89e-4)` in every
layer in which the qubit is live, on top of the gate's own error. Better still, integrate dephasing over
the real duration of each operation. Without this, inserting gates that cancel logically lowers the
score.

### Other settings to keep in line with the benchmark

- `p_meas = 1e-6` (the `helios_pmeas_1e-6` profile). With the rules above in place, this value no
  longer makes the herald profitable.
- **Acceptance in the objective:** include acceptance (or discard), not only LER. Otherwise a search can
  win by discarding more shots.
- **Acceptance rule:** accept a shot only if its measurement record lies in the noiseless affine span,
  computed from the canonicalised circuit.

## 5. Sentence for the agents' instructions

> Every measured qubit must be reset (`R`) before it is used again; every qubit, data included, starts
> with a noisy reset; a qubit may only be measured after it has taken part in a two-qubit gate since its
> last reset. Circuits that violate this are repaired or rejected before scoring.

## 6. Quick check after the change

1. Score `New_states_19_1_5/optimal_circuit.tsim`. It must be **rejected**.
2. Score `New_states/optimal_state_17_1_5.tsim`. The score should get worse than the swarm's old
   7.3e-7 and move towards our 1.24e-6.
3. Score a known-good circuit, for example `circuits/state/strict_1915.tsim`. Its score should only
   change by the first-use resets on data labels.
