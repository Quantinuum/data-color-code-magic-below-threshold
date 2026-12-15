# Third-party notices and source acknowledgments

[LICENSE.md](LICENSE.md) describes the licenses for original material in this research package.
The following sources, components and dependencies retain their own terms. References to a project
identify its role in the research and do not grant rights to its source code.

## Material included in the repository

| Material | Source and use |
|---|---|
| [Fault checks and preparation circuits](raw_data/simulations/ZLD_benchmark/codes/) | The three `ft_check_*.py` modules identify lookup tables and preparation sequences from the Guppy QEC work. The [simulation notes](raw_data/simulations/ZLD_benchmark/README.md) identify the source of each circuit, including the standalone Steane benchmark and `guppy_qec`. |
| [Noise model](raw_data/simulations/ZLD_benchmark/codes/noise_model.py) | A port of the search evaluator's reference model to SymFT text. The error model, partitioning and idling routines reuse source code. See the [provenance notes](raw_data/simulations/ZLD_benchmark/SWARM_RESET_ISSUE.md). |
| [Resource circuits](raw_data/simulations/ZLD_benchmark/circuits/) | The [benchmark source table](raw_data/simulations/ZLD_benchmark/README.md) identifies copied and transformed circuits from `Color-code-T-state-verification` and the state searches. The [parallel preparation script](raw_data/simulations/ZLD_benchmark/make_quantinuum_parallel.py) adapts Quantinuum's homomorphic preparation circuit. |
| [Detector model scripts](raw_data/frontier_postselection/pecos_dems/) | Includes the Steane T-sequence module and a generalization for self-dual CSS codes. The circuit recorder reads preparation routines from a separately supplied `guppy_qec` tree. See the [method](raw_data/frontier_postselection/README.md). |

The simulation PDFs contain glyphs from DejaVu Serif ([Bitstream Vera and Arev notices](LICENSES/DejaVu.txt))
and Computer Modern. Matplotlib supplies the [BaKoMa fonts](https://github.com/matplotlib/matplotlib/blob/main/LICENSE/LICENSE_BAKOMA)
by Basil K. Malyshev. The Type 1 Computer Modern subsets in
[results_table.pdf](raw_data/simulations/ZLD_benchmark/plots/results_table.pdf) carry American Mathematical Society
copyright notices and the [SIL Open Font License 1.1](https://openfontlicense.org/open-font-license-official-text/).

## Separately installed software

The following tables identify direct tools and project licenses. The research package does not bundle
their Python distributions. Consult the license files in the exact distributions used for additional
components, including numerical libraries packaged in platform-specific wheels.

### Notebook environment

The versions below follow [requirements.txt](requirements.txt).

| Package | Version | Project license |
|---|---|---|
| [Matplotlib](https://matplotlib.org/stable/project/license.html) | 3.11.2 | Matplotlib license |
| [FontTools](https://pypi.org/project/fonttools/4.67.0/) | 4.67.0 | MIT |
| [NumPy](https://numpy.org/doc/1.26/license.html) | 1.26.4 | BSD-3-Clause |
| [SciPy](https://pypi.org/project/scipy/1.17.1/) | 1.17.1 | BSD-3-Clause |
| [Stim](https://pypi.org/project/stim/1.16.0/) | 1.16.0 | Apache-2.0 |
| [NetworkX](https://pypi.org/project/networkx/2.8.8/) | 2.8.8 | BSD-3-Clause |
| [JupyterLab](https://pypi.org/project/jupyterlab/) | Unpinned | BSD-3-Clause |

### Optional tools and software used to produce the data

These tools support specific experiments, tests and recomputation. The project licenses below
describe the linked projects. Historical builds and local modifications may differ.

| Use | Projects and licenses |
|---|---|
| Rotation synthesis | [pygridsynth](https://pypi.org/project/pygridsynth/) and [trasyn](https://pypi.org/project/trasyn/) (MIT), [mpmath](https://pypi.org/project/mpmath/) (BSD-3-Clause) |
| Simulation and progress reporting | [SymFT 0.1.1](https://pypi.org/project/symft/0.1.1/) (Apache-2.0), [tqdm](https://pypi.org/project/tqdm/) (MPL-2.0 AND MIT) |
| Decoder benchmarks | [PECOS](https://pypi.org/project/quantum-pecos/), [Frontier](https://github.com/aleverrier/frontier), [qLDPC 0.4.1](https://pypi.org/project/qldpc/0.4.1/) and [Tesseract](https://pypi.org/project/tesseract-decoder/) (Apache-2.0), [LDPC 2.4.1](https://pypi.org/project/ldpc/2.4.1/) (MIT) |
| Compilation and replay | [Guppy](https://pypi.org/project/guppylang/), [Selene](https://pypi.org/project/selene-sim/0.3.4/) and the [Selene HUGR QIS compiler](https://pypi.org/project/selene-hugr-qis-compiler/) ([Apache-2.0](https://github.com/Quantinuum/selene)) |
| Replay tests | [pytest](https://pypi.org/project/pytest/) (MIT) |

The [decoder replay notes](raw_data/mirror_decoder_replay/README.md) distinguish the PECOS Frontier
implementation from the other decoders and identify the Tesseract development build.
The [bootstrap method](raw_data/bootstrap_decoder_timing/METHOD.md) describes the separate Guppy QEC
environment. Project licenses listed above do not extend to separately supplied research modules
such as `guppy_qec`, `qec_decoders` or local Frontier helpers.

## Published comparisons

- [Main figures](main_figures.ipynb) use comparison results from Lavasani et al. (arXiv:2610.24077),
  Lacroix et al. (arXiv:2412.14256v1) and Sivak et al. (arXiv:2511.08493v4).
- [Shared constants](common.py) and [tables](tables.ipynb) identify the kickback comparisons from
  Garner et al. (arXiv:2611.00404) and Liao et al. (arXiv:2611.22035). The
  [rotation data](figure_data/experimental_rotation_results.json) identifies the Willow result
  by the paper's citation key `rosenfeld_cultivation_2025`.
- The [simulation data](figure_data/t_simulation_results.json) identifies the cultivation reference
  as `gidney_magic_2024`. The [benchmark notes](raw_data/simulations/ZLD_benchmark/README.md)
  distinguish the published Magic State Labs comparison from the simulations supplied here.
