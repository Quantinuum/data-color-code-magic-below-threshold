"""Fit infidelity vs the two-qubit depolarizing rate p for a p-sweep of state-benchmark results.

standard noise: only p_2q (and p_meas = p/800) scale with p, so fixed faults give a + b p + c p^2.
scaled noise (state.py --noise scaled): every rate scales with p; fits c2 p^2, c3 p^3 and both.

usage: python fit_pscan.py results/state_pscan/*.json results/state/<case>_..._seed20262201.json
"""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.optimize import curve_fit
from scipy.stats import chi2

plt.rcParams.update({"mathtext.fontset": "cm", "font.family": "serif", "font.size": 11})


def load(paths):
    rows = sorted((d["p"], d["logical_failures"], d["accepted"], d["infidelity_interval95"],
                   d["case"] + ("_scaled" if d["noise"].get("model") == "scaled" else ""))
                  for d in (json.loads(Path(f).read_text()) for f in paths))
    p, k, n, ci, case = zip(*rows)
    return np.array(p), np.array(k), np.array(n), np.array(ci), case[-1]


MODELS = {
    # name: (function, initial guess, legend label)
    "power": (lambda x, A, s: A * x ** s, [1e-4, 1.0], r"$A\,p^{s}$"),
    "a+bp+cp2": (lambda x, a, b, c: a + b * x + c * x ** 2, [1e-8, 1e-5, 1.0], r"$a + b\,p + c\,p^2$"),
    "a+cp2": (lambda x, a, c: a + c * x ** 2, [2e-7, 1.0], r"$a + c\,p^2$"),
    "cp2": (lambda x, c: c * x ** 2, [1.0], r"$c_2\,p^2$"),
    "cp3": (lambda x, c: c * x ** 3, [1e3], r"$c_3\,p^3$"),
    "cp2+cp3": (lambda x, a, b: a * x ** 2 + b * x ** 3, [0.5, 1e3], r"$c_2\,p^2 + c_3\,p^3$"),
}


def fit(name, p, k, n):
    """Least squares with Poisson errors; quality is the Poisson deviance of the counts."""
    f, p0, _ = MODELS[name]
    popt, pcov = curve_fit(f, p, k / n, p0=p0, sigma=np.sqrt(np.maximum(k, 1)) / n,
                           absolute_sigma=True, bounds=(0, np.inf), maxfev=20000)
    mu = n * f(p, *popt)
    dev = 2 * np.sum(mu - k + np.where(k > 0, k * np.log(np.maximum(k, 1) / mu), 0))
    dof = len(p) - len(popt)
    return popt, np.sqrt(np.diag(pcov)), mu, dev, dof


def main():
    p, k, n, ci, case = load(sys.argv[1:])
    eps = k / n
    names = (["power", "cp2", "cp3", "cp2+cp3"] if case.endswith("_scaled")
             else ["power", "a+bp+cp2", "a+cp2", "cp2"])

    print(f"{'p':>8} {'fails':>6} {'accepted':>11} {'infidelity':>11}  95% CI")
    for row in zip(p, k, n, eps, ci):
        print(f"{row[0]:8.1e} {row[1]:6d} {row[2]:11d} {row[3]:11.3e}  [{row[4][0]:.2e}, {row[4][1]:.2e}]")
    print()
    fits = {}
    for name in names:
        popt, perr, mu, dev, dof = fits[name] = fit(name, p, k, n)
        pval = chi2.sf(dev, dof) if dof > 0 else float("nan")
        params = ", ".join(f"{v:.3g} +/- {e:.2g}" for v, e in zip(popt, perr))
        print(f"{name:9s} [{params}]  deviance {dev:6.2f} / dof {dof}  p-value {pval:.3f}"
              f"  predicted fails {np.round(mu, 1)}")

    xs = np.logspace(np.log10(p.min()) - 0.1, np.log10(p.max()) + 0.1, 200)
    fig, ax = plt.subplots(figsize=(4.8, 3.6))
    ax.errorbar(p, eps, yerr=[eps - ci[:, 0], ci[:, 1] - eps], fmt="o", color="k", capsize=3,
                label="simulation (95% CI)")
    for (name, (popt, *_)), style in zip(fits.items(), ["--", ":", "-", "-."]):
        f, _, label = MODELS[name]
        if name == "power":
            label = rf"$A\,p^{{{popt[1]:.2f}}}$"
        ax.plot(xs, f(xs, *popt), style, label=label)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel(r"$p$ (all rates scaled)" if case.endswith("_scaled")
                  else r"two-qubit depolarizing rate $p$")
    ax.set_ylabel(r"logical infidelity")
    ax.set_title(case, fontsize=10)
    ax.legend(fontsize=8)
    fig.tight_layout()
    out = Path("plots") / f"pscan_{case}"
    out.parent.mkdir(exist_ok=True)
    for ext in ("png", "pdf"):
        fig.savefig(f"{out}.{ext}", dpi=200)
    print(f"\nwrote {out}.png/.pdf")


if __name__ == "__main__":
    main()
