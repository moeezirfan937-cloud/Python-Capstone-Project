# Execution and reproducibility guide

## Recommended workflow: Google Colab

Open `Airfoil_Capstone.ipynb` through the README badge. Select `saved` to view original data, `demo` to test actual XFOIL calculations, or `full` to reproduce the project. Select `RUN_VERIFICATION=True` only in full mode to reproduce the additional checks. Run from top to bottom. A CPU runtime is enough. The notebook clones the repository, invokes the setup script in a fresh process, then writes new outputs outside the repository. No uploading of individual Python files is necessary.

## Colab terminal-style commands (alternative)

In a fresh Colab notebook, run:

```python
!git clone https://github.com/moeezirfan937-cloud/Python-Capstone-Project.git
%cd /content/Python-Capstone-Project
!bash setup_colab.sh
!python -m pytest -q
```

Stop if a command reports an error. Setup requires network access and installs Linux build tools, Xvfb and Python libraries. It builds the same XFOIL fork used in the original notebook (https://github.com/RobotLocomotion/xfoil), installs it at `/usr/local/bin/xfoil`, and patches AeroSandbox 4.2.6. Legacy Fortran warnings may be nonfatal. Confirm setup reaches the XFOIL startup check. The setup is intended for Colab, not a native Windows command prompt.

For a safe fresh run:

```python
from pathlib import Path
import tempfile
run = Path(tempfile.mkdtemp(prefix='airfoil_run_', dir='/content'))
print(run)
%cd $run
```

Then run these from the new directory:

```python
!xvfb-run -a python -u /content/Python-Capstone-Project/airfoil_project.py baseline --xfoil /usr/local/bin/xfoil --out baseline
!xvfb-run -a python -u /content/Python-Capstone-Project/airfoil_project.py optimize --xfoil /usr/local/bin/xfoil --population 30 --generations 33 --seed 42 --out results
!xvfb-run -a python -u /content/Python-Capstone-Project/airfoil_project.py sweep --xfoil /usr/local/bin/xfoil --out results
```

For a quick demonstration, replace the optimization parameters with `--population 6 --generations 3 --out demo_results` and skip the full sweep. For verification, use the full-run `results/` folder above (the verification script uses paths relative to the working directory):

```python
!xvfb-run -a python -u /content/Python-Capstone-Project/numerical_verification.py retry
!xvfb-run -a python -u /content/Python-Capstone-Project/numerical_verification.py fine
!xvfb-run -a python -u /content/Python-Capstone-Project/numerical_verification.py panels
!xvfb-run -a python -u /content/Python-Capstone-Project/airfoil_project.py optimize --xfoil /usr/local/bin/xfoil --population 30 --generations 33 --seed 43 --out verification/seed43
!xvfb-run -a python -u /content/Python-Capstone-Project/airfoil_project.py optimize --xfoil /usr/local/bin/xfoil --population 30 --generations 33 --seed 44 --out verification/seed44
!xvfb-run -a python -u /content/Python-Capstone-Project/retry_refined_point.py
!python /content/Python-Capstone-Project/postprocess_verification.py
```

The notebook is preferred because it uses subprocess calls that stop on a nonzero exit code. Never run these commands with `--out results` while your working directory is the repository root if you want to preserve the submitted data.

## Implementation assumptions

| Parameter | Reconstructed implementation |
|---|---|
| CST | Third-order Bernstein basis; class exponents 0.5 and 1; closed trailing edge |
| Baseline | Analytical NACA 4412 with finite trailing edge; least-squares CST fit with leading-edge radius constraint |
| CST search bounds | Baseline coefficient ±0.15 |
| Initial swarm | 80% near baseline (5% scaled Gaussian perturbations); 20% uniform within bounds; baseline included |
| PSO | Global-best; zero initial velocities; velocity clipping ±0.05; c1 = 0.5, c2 = 1; inertia 0.6 to 0.2 |
| Objective | Minimize -L/D + 1000 abs(CM + 0.10) |
| Geometry checks | Maximum thickness >= 0.06c; conservative one-sided CST LE radius >= 0.01c; TE gap <= 0.01c; no interior crossover |
| Solver | XFOIL 6.97, AeroSandbox 4.2.6; Ncrit 9, max iterations 150, Mach 0 |
| Transition | Upper/lower forced-transition limits 0.3/0.6c; natural transition may occur earlier |
| Panel setting | AeroSandbox default in main run; verification explicitly tests 160, 220, 279 points |
| Failure policy | Reject invalid candidates and missing solver output; leave missing sweep values blank/NaN |

The paper does not publish every parameter; choices not specified in the paper are independent reconstruction assumptions. The paper reports 33 generations and 990 evaluations in Section 3.7, which is used here despite its inconsistent convergence-iteration wording elsewhere. Its reported CD = 0.096 is inconsistent with CL = 1.2 and L/D = 123. We use solver-derived CD rather than correct the publication by assumption.

## Output compatibility and limitations

The Ubuntu-packaged XFOIL 6.99 failed in the original Colab runtime. The original notebook compiled XFOIL 6.97 from the RobotLocomotion fork. It also replaced `hinge_point_x=None` with 0.75 in the main program and patched the AeroSandbox parser for the observed nine-values/eight-headers format. The patch inserts the missing Cpmin header and fills absent optional arrays with NaN. The patch is included unchanged from the successful notebook, is guarded against reapplication, and creates a backup of the installed source. It is applied in a new process. It is not a general XFOIL parser repair; the original refined-point continuation retry still had a format error, documented in the archived output. Do not fabricate missing results.

The original dependency lockfile and source commit were not recorded. AeroSandbox is pinned; the setup prints current versions and the XFOIL source revision. Numerical values can differ in another runtime. The code and archived results are preserved, and the original three non-aerodynamic tests and notebook syntax were checked when preparing this package. A fresh Colab end-to-end solver run remains to be tested by the user.

## Original vs new results

The checked-in `results/` and `verification/` files are the original user-generated archives, not new results generated during repository packaging. Original coarse results retain two failed rows; the separate retry recovers 10 degrees, not 0 degrees. The fine sweep retains one failed row at Re = 3 million, alpha = 4.25 degrees. No retry is merged into the archived CSVs. Equal-lift values are interpolated, not direct prescribed-lift solutions. All verification and reproduction outputs from the notebook are saved in a separate fresh directory.
