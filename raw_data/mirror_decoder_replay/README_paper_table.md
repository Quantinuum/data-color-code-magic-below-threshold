# Decoder replay agreement on the hardware SU(2) mirror (T-sequence) runs: paper table

For each decoder, **how many completed hardware shots it replays identically to the online decoder**
(every decision in the shot, one per teleportation plus the final read-out, gives the same logical
flip as the online Bootstrap decoder), split by whether the online run ended **correct** (no logical
error) or **wrong**. Cells are **agree / disagree** (shots). These are the values of Suppl. Table 7,
which `tables.ipynb` checks.

Data: the per-shot CSVs in this folder (`{code}_window{W}_{decoder}_replay_timing.csv`); method,
decoder settings and timing are in `README.md`. Windows: Steane 3 blocks, 4.8.8 d5 and 6.6.6 d5
4 blocks. Frontier is the native Rust PECOS `FrontierCommittee` (K = 512, committee of a forward and
a reverse scan); Tesseract, BP-OSD and Relay-BP are qldpc decoders with default arguments.

Every decoder is counted on every replayed completed shot: Steane and 4.8.8 at 40, 80 and 160 T, and
6.6.6 at 40, 80, 160, 320, 640 and 1000 T, pooled over the lengths as in the paper. The 6.6.6 replays
cover all 240 complete shots at 320 T, all 138 at 640 T and all 79 at 1000 T. The 6.6.6 Frontier
counts come from the files ending `_20261203` (40, 80, 160 T), `_20261207` (320 T), `_640T_20261214`
and `_1000T_20261214`.

## Table 1: all T pooled

| Decoder | Steane correct | Steane wrong | 4.8.8 correct | 4.8.8 wrong | 6.6.6 correct | 6.6.6 wrong |
|---|---|---|---|---|---|---|
| Shots | 3394 | 98 | 3335 | 52 | 3740 | 143 |
| Bootstrap (online) | 3394 / 0 | 98 / 0 | 3335 / 0 | 52 / 0 | 3740 / 0 | 143 / 0 |
| Frontier (K=512, committee) | 3394 / 0 | 98 / 0 | 3293 / 42 | 39 / 13 | 3653 / 87 | 103 / 40 |
| Tesseract | 3389 / 5 | 97 / 1 | 3297 / 38 | 37 / 15 | 3659 / 81 | 96 / 47 |
| BP-OSD | 2800 / 594 | 59 / 39 | 3077 / 258 | 26 / 26 | 3312 / 428 | 50 / 93 |
| Relay-BP | 2776 / 618 | 46 / 52 | 2924 / 411 | 25 / 27 | 3202 / 538 | 41 / 102 |

LaTeX (`booktabs`):

\begin{tabular}{lrrrrrr}
\toprule
 & \multicolumn{2}{c}{Steane} & \multicolumn{2}{c}{4.8.8} & \multicolumn{2}{c}{6.6.6} \\
\cmidrule(lr){2-3}\cmidrule(lr){4-5}\cmidrule(lr){6-7}
Decoder & correct & wrong & correct & wrong & correct & wrong \\
\midrule
Shots & 3394 & 98 & 3335 & 52 & 3740 & 143 \\
\midrule
Bootstrap (online) & 3394 / 0 & 98 / 0 & 3335 / 0 & 52 / 0 & 3740 / 0 & 143 / 0 \\
Frontier ($K{=}512$, committee) & 3394 / 0 & 98 / 0 & 3293 / 42 & 39 / 13 & 3653 / 87 & 103 / 40 \\
Tesseract & 3389 / 5 & 97 / 1 & 3297 / 38 & 37 / 15 & 3659 / 81 & 96 / 47 \\
BP-OSD & 2800 / 594 & 59 / 39 & 3077 / 258 & 26 / 26 & 3312 / 428 & 50 / 93 \\
Relay-BP & 2776 / 618 & 46 / 52 & 2924 / 411 & 25 / 27 & 3202 / 538 & 41 / 102 \\
\bottomrule
\end{tabular}

## Table 2: per number of T injections

Steane (window 3)

| Decoder | 40 T correct (1963) | 40 T wrong (33) | 80 T correct (965) | 80 T wrong (34) | 160 T correct (466) | 160 T wrong (31) |
|---|---|---|---|---|---|---|
| Bootstrap (online) | 1963 / 0 | 33 / 0 | 965 / 0 | 34 / 0 | 466 / 0 | 31 / 0 |
| Frontier (K=512, committee) | 1963 / 0 | 33 / 0 | 965 / 0 | 34 / 0 | 466 / 0 | 31 / 0 |
| Tesseract | 1963 / 0 | 33 / 0 | 962 / 3 | 33 / 1 | 464 / 2 | 31 / 0 |
| BP-OSD | 1749 / 214 | 24 / 9 | 764 / 201 | 22 / 12 | 287 / 179 | 13 / 18 |
| Relay-BP | 1740 / 223 | 21 / 12 | 756 / 209 | 17 / 17 | 280 / 186 | 8 / 23 |

4.8.8 d5 (window 4)

| Decoder | 40 T correct (1941) | 40 T wrong (17) | 80 T correct (943) | 80 T wrong (20) | 160 T correct (451) | 160 T wrong (15) |
|---|---|---|---|---|---|---|
| Bootstrap (online) | 1941 / 0 | 17 / 0 | 943 / 0 | 20 / 0 | 451 / 0 | 15 / 0 |
| Frontier (K=512, committee) | 1925 / 16 | 14 / 3 | 931 / 12 | 16 / 4 | 437 / 14 | 9 / 6 |
| Tesseract | 1929 / 12 | 13 / 4 | 928 / 15 | 13 / 7 | 440 / 11 | 11 / 4 |
| BP-OSD | 1850 / 91 | 10 / 7 | 859 / 84 | 8 / 12 | 368 / 83 | 8 / 7 |
| Relay-BP | 1794 / 147 | 9 / 8 | 796 / 147 | 8 / 12 | 334 / 117 | 8 / 7 |

6.6.6 d5 (window 4)

| Decoder | 40 T correct (1964) | 40 T wrong (19) | 80 T correct (957) | 80 T wrong (22) | 160 T correct (443) | 160 T wrong (21) | 320 T correct (217) | 320 T wrong (23) | 640 T correct (104) | 640 T wrong (34) | 1000 T correct (55) | 1000 T wrong (24) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Bootstrap (online) | 1964 / 0 | 19 / 0 | 957 / 0 | 22 / 0 | 443 / 0 | 21 / 0 | 217 / 0 | 23 / 0 | 104 / 0 | 34 / 0 | 55 / 0 | 24 / 0 |
| Frontier (K=512, committee) | 1952 / 12 | 12 / 7 | 943 / 14 | 17 / 5 | 426 / 17 | 16 / 5 | 205 / 12 | 19 / 4 | 84 / 20 | 21 / 13 | 43 / 12 | 18 / 6 |
| Tesseract | 1953 / 11 | 12 / 7 | 945 / 12 | 18 / 4 | 428 / 15 | 15 / 6 | 206 / 11 | 17 / 6 | 84 / 20 | 14 / 20 | 43 / 12 | 20 / 4 |
| BP-OSD | 1882 / 82 | 9 / 10 | 852 / 105 | 9 / 13 | 368 / 75 | 10 / 11 | 148 / 69 | 9 / 14 | 48 / 56 | 9 / 25 | 14 / 41 | 4 / 20 |
| Relay-BP | 1856 / 108 | 11 / 8 | 841 / 116 | 12 / 10 | 338 / 105 | 6 / 15 | 127 / 90 | 6 / 17 | 27 / 77 | 3 / 31 | 13 / 42 | 3 / 21 |

## Definitions (for a caption)

- **correct / wrong:** the online (Bootstrap) run's recorded logical outcome, no logical error or a
  logical error after the full mirror sequence.
- **agree:** all of the shot's replayed decisions equal the online ones, so the decoder would have
  run the identical circuit and produced the recorded outcome.
- **disagree:** at least one decision differs. Only eight shots differ solely at the final
  read-out: 4.8.8 40 T *wrong* (Frontier and Tesseract), 4.8.8 80 T *correct* (Relay-BP), Steane
  40 T *correct* and 6.6.6 40 T *wrong* (BP-OSD and Relay-BP), three 6.6.6 40 T *correct* shots (two
  with BP-OSD, one with Relay-BP), and 6.6.6 80 T *wrong* (Frontier, Tesseract and BP-OSD). All others differ at an earlier T, where the
  decoder would have applied different S corrections, so their outcome is not determined by replay. No 6.6.6 shot at 320, 640 or
  1000 T differs only at the final read-out.
- Bootstrap replay reproduces every online decision (all *agree*), validating the replay.

## Regenerate

Save as `make_agreement_tables.py` in this folder and run it there with Python 3.9 or later
(standard library only). It prints Table 1 in Markdown and LaTeX and Table 2 in Markdown from the
per-shot CSVs.

```python
"""Replay agreement with the online decoder, split by online-correct / online-wrong shots."""
import collections
import csv
import re
from pathlib import Path

DIR = Path(".")
CODES = [  # (file prefix, column label, Table 2 heading)
    ("steane_window3", "Steane", "Steane (window 3)"),
    ("color488d5_window4", "4.8.8", "4.8.8 d5 (window 4)"),
    ("color666d5_window4", "6.6.6", "6.6.6 d5 (window 4)"),
]
DECODERS = [  # (file stem, decoder column, label)
    ("pecos_frontier_nodm_zc", "pecos_frontier_k512_committee", "Frontier (K=512, committee)"),
    ("tesseract", "tesseract", "Tesseract"),
    ("bp_osd", "bp_osd", "BP-OSD"),
    ("relay_bp", "relay_bp", "Relay-BP"),
]


LENGTHS = {"steane_window3": ("40", "80", "160"), "color488d5_window4": ("40", "80", "160"),
           "color666d5_window4": ("40", "80", "160", "320", "640", "1000")}
# 6.6.6 Frontier file per length; the 3 Dec and 7 Dec files also hold older snapshots of longer sequences.
FRONTIER_666 = {"color666d5_window4_pecos_frontier_nodm_zc_replay_timing_20261203.csv": ("40", "80", "160"),
                "color666d5_window4_pecos_frontier_nodm_zc_replay_timing_20261207.csv": ("320",),
                "color666d5_window4_pecos_frontier_nodm_zc_replay_timing_640T_20261214.csv": ("640",),
                "color666d5_window4_pecos_frontier_nodm_zc_replay_timing_1000T_20261214.csv": ("1000",)}


def read(code, stem):
    if (code, stem) == ("color666d5_window4", "pecos_frontier_nodm_zc"):
        files = FRONTIER_666.items()
    else:
        files = [(f"{code}_{stem}_replay_timing.csv", LENGTHS[code])]
    rows = []
    for name, lengths in files:
        with open(DIR / name) as f:
            rows += [r for r in csv.DictReader(f) if r["n_t"] in lengths]
    return rows


def shot_key(r):
    """(n_t, download stem, shot); a 6.6.6 job's partial downloads share the stem before `_PARTIAL_`."""
    return r["n_t"], re.sub(r"(_PARTIAL_\w+)?\.json$", "", r["file"]), r["shot"]


def counts(code):
    """{(decoder label, n_t or 'all', online_error, agree): shots}, over the shots replayed by Frontier.

    Bootstrap reproduces every online decision, so its row is all agree."""
    frontier = read(code, DECODERS[0][0])
    covered = {shot_key(r) for r in frontier}
    assert len(covered) == len(frontier)
    c = collections.Counter()
    for stem, name, label in DECODERS:
        rows = [r for r in read(code, stem) if shot_key(r) in covered]
        assert len(rows) == len(frontier) and {r["decoder"] for r in rows} == {name}
        assert sorted((r["n_t"], r["online_error"]) for r in rows) == \
            sorted((r["n_t"], r["online_error"]) for r in frontier)
        for r in rows:
            err, agree = int(r["online_error"]), r["category"] == "agree"
            for n_t in (r["n_t"], "all"):
                c[label, n_t, err, agree] += 1
                if stem == DECODERS[0][0]:
                    c["Bootstrap (online)", n_t, err, True] += 1
    return c


def cell(c, d, n_t, err):
    return f"{c[d, n_t, err, True]} / {c[d, n_t, err, False]}"


tables = {code: counts(code) for code, _, _ in CODES}
labels = ["Bootstrap (online)"] + [label for _, _, label in DECODERS]
boot = "Bootstrap (online)"

print("## Table 1: all T pooled\n")
print("| Decoder | " + " | ".join(f"{lab} correct | {lab} wrong" for _, lab, _ in CODES) + " |")
print("|---|" + "---|---|" * len(CODES))
print("| Shots | " + " | ".join(
    f"{tables[c][boot, 'all', 0, True]} | {tables[c][boot, 'all', 1, True]}" for c, _, _ in CODES) + " |")
for d in labels:
    print(f"| {d} | " + " | ".join(f"{cell(tables[c], d, 'all', 0)} | {cell(tables[c], d, 'all', 1)}"
                                 for c, _, _ in CODES) + " |")

print("\nLaTeX (`booktabs`):\n")
print("\\begin{tabular}{l" + "rr" * len(CODES) + "}\n\\toprule")
print(" & " + " & ".join(f"\\multicolumn{{2}}{{c}}{{{lab}}}" for _, lab, _ in CODES) + " \\\\")
print("".join(f"\\cmidrule(lr){{{2 + 2 * i}-{3 + 2 * i}}}" for i in range(len(CODES))))
print("Decoder & " + " & ".join("correct & wrong" for _ in CODES) + " \\\\\n\\midrule")
print("Shots & " + " & ".join(
    f"{tables[c][boot, 'all', 0, True]} & {tables[c][boot, 'all', 1, True]}" for c, _, _ in CODES) + " \\\\\n\\midrule")
for d in labels:
    tex = d.replace("K=512", "$K{=}512$")
    print(tex + " & " + " & ".join(f"{cell(tables[c], d, 'all', 0)} & {cell(tables[c], d, 'all', 1)}"
                                   for c, _, _ in CODES) + " \\\\")
print("\\bottomrule\n\\end{tabular}")

print("\n## Table 2: per number of T injections")
for code, _, heading in CODES:
    c = tables[code]
    nts = sorted({k[1] for k in c if k[1] != "all"}, key=int)
    print(f"\n{heading}\n")
    print("| Decoder | " + " | ".join(f"{t} T correct ({c[boot, t, 0, True]}) | {t} T wrong ({c[boot, t, 1, True]})"
                                     for t in nts) + " |")
    print("|---|" + "---|---|" * len(nts))
    for d in labels:
        print(f"| {d} | " + " | ".join(f"{cell(c, d, t, 0)} | {cell(c, d, t, 1)}" for t in nts) + " |")
```
