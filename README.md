# Airfoil Shape Optimization and Off-Design Analysis

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/moeezirfan937-cloud/Python-Capstone-Project/blob/main/Airfoil_Capstone.ipynb)

**Python Capstone Project — Track A (Research)**

Independent reproduction of PSO-based airfoil shape optimization using Class-Shape Transformation (CST), XFOIL and Python, with an extension to varying Reynolds numbers and angles of attack.

## Benchmark and research question

R. Ullah, S. Bibi, Z. Asghar and A. Shah, “Multi-objective optimization of parametric airfoil shape using NSGA-II and PSO metaheuristic algorithms,” *Aerospace Science and Technology*, vol. 168, article 111314, 2026. [DOI](https://doi.org/10.1016/j.ast.2025.111314).

We reconstruct the PSO part of the paper, targeting Figure 3 (convergence), Figure 6 (optimized shape) and Table 1 (geometry). This is an independent implementation, not the authors' original source code. The extension asks whether the aerodynamic efficiency gain at the design point persists across the operating envelope. See [research proposal](PROPOSAL.md).

## Methodology

- NACA 4412 baseline; eight CST coefficients (four per surface).
- Global-best PSO, 30 particles, 33 generations, seed 42; objective `-L/D + 1000*abs(CM + 0.10)`.
- XFOIL 6.97 through AeroSandbox 4.2.6; Mach 0, design Re = 1,000,000, alpha = 5 degrees, Ncrit = 9, upper/lower forced-transition limits = 0.3/0.6 chord.
- Fixed baseline and optimized geometries evaluated at Re = 0.5, 1, 2 and 3 million and alpha = -4 to 12 degrees (1-degree increment).
- Numerical verification: 160/220/279 panel-point settings, seeds 42–44, refined 0.25-degree alpha sweeps, failed-point retries and interpolated equal-lift comparisons.

## Main archived results

| Metric at design point | NACA 4412 | CST baseline | PSO (seed 42) |
|---|---:|---:|---:|
| CL | 1.0156 | 0.9402 | 0.9855 |
| CD | 0.00967 | 0.00944 | 0.00869 |
| CM | -0.0983 | -0.0821 | -0.1000 |
| L/D | 105.026 | 99.597 | 113.406 |

The optimized design improved L/D by 7.98% relative to the original baseline while reducing drag by 10.13%. The paper reports optimized L/D = 123; our numerical value is 7.80% lower. The exact published geometry was not recovered.

| Reynolds number | L/D gain at alpha = 5 degrees |
|---:|---:|
| 500,000 | +8.59% |
| 1,000,000 | +7.98% |
| 2,000,000 | -8.73% |
| 3,000,000 | -19.56% |

The advantage is not uniform off-design. Refined calculations indicate earlier upper-surface transition coinciding with rising drag. This is a plausible explanation, not a definitive decomposition of drag mechanisms.

![Baseline and optimized airfoils](results/geometry.png)
![Off-design L/D](results/polar_LD.png)

### Verification summary

All 18 panel-study evaluations converged; maximum L/D difference between 220 and 279 points was 0.129% at the tested conditions. Three PSO runs gave mean L/D = 110.398 and sample standard deviation = 4.090. All three reached CM = -0.1000 at reported precision. The original 136-point sweep contains 134 valid results, and the 72-point refined sweep contains 71 valid results. The separate retry recovered NACA 4412 at Re = 1 million, alpha = 10 degrees. Original CSVs are unchanged; one baseline point and one refined point remain unresolved in the automated files. See [retry results](verification/retry_failed.csv) and [refined retry](verification/fine_retry.csv).

## Run the project

1. Click **Open in Colab** above, using a CPU runtime.
2. Choose `saved`, `demo`, or `full` in the first code cell.
3. Run the notebook cells in order (Runtime > Run all). No manual source-file uploads are needed.

| Mode | Action |
|---|---|
| `saved` (default) | Read archived CSVs and show plots; no XFOIL installation. |
| `demo` | Compile XFOIL, install dependencies, apply patch, run unit tests, baseline and small 18-evaluation PSO. |
| `full` | Run full seed-42 optimization (990 candidate evaluations) and 136-point sweep. |
| `full` + `RUN_VERIFICATION=True` | Also reproduce the numerical verification studies, including seeds 43 and 44. |

New results are written to a separate temporary directory in Colab. The original repository results are never overwritten. See [RUN_GUIDE.md](RUN_GUIDE.md) for terminal commands, assumptions and known compatibility limitations.

## Repository contents

| File/folder | Purpose |
|---|---|
| `Airfoil_Capstone.ipynb` | Clean Colab entry point |
| `airfoil_project.py` | Geometry, XFOIL, PSO and extension |
| `numerical_verification.py` | Retry, fine sweeps and panel study |
| `postprocess_verification.py` | Repeatability and equal-lift postprocessing |
| `retry_refined_point.py` | Optional retry of the missing refined point |
| `setup_colab.sh`, `patch_aerosandbox.py` | Linux setup and original parser compatibility correction |
| `requirements.txt`, `test_airfoil_project.py` | Python dependencies and tests |
| `results/` | Original seed-42 simulations and figures |
| `verification/` | Original verification results, plots and seeds 43/44 |

## Limitations

The paper does not specify all CST bounds, scalarization weights and solver settings; several independent choices are documented in the run guide. The study is two-dimensional and computational, not independently validated using experiments or ANSYS Fluent. The XFOIL parser correction addresses the observed 6.97 output format, but some multi-point output sequences still failed in the original run. Exact numerical repeatability in another runtime is not guaranteed; original dependency versions other than AeroSandbox and XFOIL and the XFOIL Git revision were not recorded. The setup script reports these for future runs.

## Python skills profile

Add the completed skills-profile link here before final submission.

## Acknowledgement

ChatGPT assisted with research planning, independent code implementation, debugging, numerical verification and documentation. The archived simulation outputs are from the completed Google Colab calculations. The unit-test dummy function is only for testing PSO mechanics and is not used to generate aerodynamic results.
