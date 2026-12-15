#!/usr/bin/env python3
"""Full-circuit (symft) results table: |T>_L state vs single-T gate (GATE_SCHEDULE), with the
gate-vs-state discard comparison. Writes plots/results_table.{tex,pdf} (needs scipy + pdflatex), e.g.
python make_table.py
"""

import json
import os
import subprocess
from collections import defaultdict
from pathlib import Path

from scipy.stats import beta

HERE = Path(__file__).resolve().parent
GATE_SCHEDULE = "sequential"
GROUPS = [
    ("Steane $[\\![7,1,3]\\!]$", [("Steane", "steane")]),
    ("$[\\![17,1,5]\\!]$", [("ZLD 1r1", "zld_1715_1r1"), ("ZLD 2r2", "zld_1715_2r2"),
                            ("Branch cover 02", "front_1715_02"),
                            ("Branch cover 09", "front_1715_09"),
                            ("Cultivation", "cult_1715_swap")]),
    ("$[\\![19,1,5]\\!]$", [("ZLD 1r1", "zld_1915_1r1"), ("ZLD 1r1 swap", "zld_1915_1r1_swap"),
                            ("ZLD 2r2", "zld_1915_2r2"), ("ZLD 2r2 swap", "zld_1915_2r2_swap"),
                            ("Branch cover 01", "front_1915_01"),
                            ("Cultivation", "cult_1915_balanced_rotating")]),
]


def interval(k, n):
    return (float(beta.ppf(0.025, k, n - k + 1)) if k else 0.0,
            float(beta.isf(0.025, k + 1, n - k)) if k < n else 1.0)


def load():
    state = defaultdict(lambda: [0, 0, 0])  # shots, accepted, failures
    for path in (HERE / "results" / "state").glob("*.json"):
        r = json.loads(path.read_text())
        if r["init_error_on_all_qubits"]:
            s = state[r["case"]]
            s[0] += r["shots"]
            s[1] += r["accepted"]
            s[2] += r["logical_failures"]
    gate = defaultdict(lambda: [0, 0, 0, 0, 0.0, 0.0])  # shots, accepted, scored, fails, in/res acc
    for path in (HERE / "results" / "gate").glob("*.json"):
        r = json.loads(path.read_text())
        if r["input"] != "native_plus" or r.get("schedule") != GATE_SCHEDULE:
            continue
        g = gate[r["case"]]
        g[0] += r["shots"]
        g[1] += r["accepted"]
        g[2] += r["scored_shots"]
        g[3] += r["logical_failures"]
        g[4] += (1 - r["input_discard_rate"]) * r["shots"]
        g[5] += (1 - r["resource_discard_rate"]) * r["shots"]
    return state, gate


def sci(value, low, high, fails):
    exponent = 0
    while value and value * 10 ** -exponent < 1:
        exponent -= 1
    while value * 10 ** -exponent >= 10:
        exponent += 1
    m = 10 ** -exponent
    return "$%.2f\\,[%.2f, %.2f]\\times10^{%d}$ (%d)" % (value * m, low * m, high * m, exponent, fails)


def bold(text, on):
    return "{\\boldmath\\bfseries %s}" % text if on else text


def main():
    state, gate = load()
    rows = {}
    for _, members in GROUPS:
        for label, case in members:
            shots, accepted, fails = state[case]
            g_shots, g_acc, g_scored, g_fails, in_acc, res_acc = gate[case]
            d_state = 1 - accepted / shots
            d_in = 1 - in_acc / g_shots
            rows[case] = dict(
                label=label, inf=fails / accepted, inf_ci=interval(fails, accepted), inf_fails=fails,
                d_state=d_state, err=g_fails / g_scored, err_ci=interval(g_fails, g_scored),
                err_fails=g_fails, d_gate=1 - g_acc / g_shots, d_in=d_in,
                d_res=1 - res_acc / g_shots, d_pred=1 - (1 - d_in) * (1 - d_state))
    ref_inf, ref_err = rows["steane"]["inf"], rows["steane"]["err"]

    body = []
    for group, members in GROUPS:
        cases = [case for _, case in members]
        best_inf = min(cases, key=lambda c: rows[c]["inf"]) if len(cases) > 1 else None
        best_err = min(cases, key=lambda c: rows[c]["err"]) if len(cases) > 1 else None
        if len(cases) > 1:
            body.append("\\midrule\n\\multicolumn{11}{l}{\\textit{%s}} \\\\" % group)
        for case in cases:
            r = rows[case]
            body.append(" & ".join([
                r["label"],
                bold(sci(r["inf"], *r["inf_ci"], r["inf_fails"]), case == best_inf),
                "%.2f" % (100 * r["d_state"]),
                bold("%.1f" % (ref_inf / r["inf"]), case == best_inf),
                bold(sci(r["err"], *r["err_ci"], r["err_fails"]), case == best_err),
                "%.2f" % (100 * r["d_gate"]),
                "%.2f" % (100 * r["d_in"]),
                "%.2f" % (100 * r["d_res"]),
                "%.2f" % (100 * r["d_pred"]),
                "%.2f" % (100 * (r["d_gate"] - r["d_state"])),
                bold("%.2f" % (ref_err / r["err"]), case == best_err),
            ]) + " \\\\")

    tex = r"""\documentclass[10pt]{article}
\usepackage[a4paper,landscape,margin=1.4cm]{geometry}
\usepackage{booktabs,array}
\pagestyle{empty}
\begin{document}
\begin{center}
{\large Full Clifford$+T$ circuits (symft): $|T\rangle_L$ state vs.\ single-$T$ gate, $p = 8\times10^{-4}$}\\[4pt]
{\small Gate: native $|+\rangle_L$ input prepared first, $|T\rangle_L$ resource afterwards (sequential schedule); teleportation $\times 1$.}\\[8pt]
\small
\setlength{\tabcolsep}{4pt}
\begin{tabular}{l l r r l r r r r r r}
\toprule
 & \multicolumn{3}{c}{State} & \multicolumn{7}{c}{Gate} \\
\cmidrule(lr){2-4}\cmidrule(lr){5-11}
Case & Infidelity [95\% CI] (fails) & Discard (\%) & $\Lambda$ & Error [95\% CI] (fails) & Discard (\%) & Input (\%) & $|T\rangle_L$ (\%) & Predicted (\%) & Gate$-$state & $\Lambda$ \\
\midrule
""" + "\n".join(body) + r"""
\bottomrule
\end{tabular}
\end{center}
\vspace{4pt}
{\footnotesize
\textbf{Columns.} Gate \emph{Input} and \emph{$|T\rangle_L$}: discard of the same gate shots from the $|+\rangle_L$ input checks alone and from the $|T\rangle_L$ resource checks alone.
\emph{Predicted} = 1 $-$ (1 $-$ Input)(1 $-$ State discard). \emph{Gate$-$state}: gate discard minus state discard (percentage points).
$\Lambda$ = Steane value / case value, separately for state infidelity and gate error. Bold: best per code.
Intervals are 95\% Clopper--Pearson. Every qubit carries initialisation error.\par}
\end{document}
"""
    out = HERE / "plots"
    out.mkdir(exist_ok=True)
    (out / "results_table.tex").write_text(tex)
    # the system TeX tree is read-only here; pdflatex needs a writable place for its format file
    env = dict(os.environ, TEXMFVAR=os.environ.get("TEXMFVAR", "/tmp/texmfvar"))
    subprocess.run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "results_table.tex"],
                   cwd=out, check=True, stdout=subprocess.DEVNULL, env=env)
    for suffix in ("aux", "log"):
        (out / ("results_table." + suffix)).unlink(missing_ok=True)
    print("wrote", out / "results_table.pdf")


if __name__ == "__main__":
    main()
