# QAOA for Cybersecurity Control Selection

**Research question:** how should a defender select among 12 security controls to balance estimated attack coverage against legitimate-login friction, and how does QAOA compare with classical optimization on that objective?

This ICS 651 project uses the 12-control QUBO and its saved experiments as the reference baseline. Results do not demonstrate quantum advantage: exhaustive search and greedy optimization solve this 12-variable instance directly.

## Reproducible environment

`README.md` is the canonical guide. The older `README.pdf` was stale and is excluded from the submission.

Use Python 3.12 and the pinned dependencies:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe validate_environment.py
```

The required datasets are:

- SSH honeypot CSV from [Zenodo record 19731615](https://zenodo.org/records/19731615), extracted as `data/ssh_honeypot_dataset.csv`.
- RBA archive from [Zenodo record 6782156](https://zenodo.org/records/6782156), stored as `data/rba-dataset.zip`.

The expected MD5 checksums are `d1ce5b9a0f9428b90b42d3d20360fd9a` for the honeypot archive and `cc1b1078b3929650e6c08678caffcc57` for the RBA ZIP. LANL is optional; access requires a manual request at [LANL Auth Data](https://csr.lanl.gov/data/auth/). Without it, the pipeline uses the documented assumed session-timeout input.

To run the entire pipeline, use a unique run ID. Results go into a new `experiments/<run-id>/` directory; an existing run directory is not overwritten:

```powershell
.\run_all.ps1 -RunId submission-2026-12-06
```

The Unix-like runner is `run_all.sh`. Both runners stop on script failure. `.\run_all.ps1 -TestFailurePropagation` runs a deliberate failing cross-check fixture to test error propagation.

## Model and comparison

For binary decision variables \(x_i\), the reference objective is the upper-triangular QUBO

\[
J(x)=-\alpha\left(\sum_i S_i x_i-\sum_{i<j}R_{ij}x_ix_j\right)
+(1-\alpha)\left(\sum_i C_i x_i+\sum_{i<j}F_{ij}x_ix_j\right).
\]

Here \(S_i\) is the estimated attack-blocking rate, \(C_i\) is expected login friction in units of 60 seconds, \(R_{ij}\) is the measured or modeled pairwise overlap, and \(F_{ij}\) is additional joint friction. Each pair is counted once. The second-order coverage estimate is not bounded and can become negative for large control sets; 3,015 of 4,096 configurations do so in the saved baseline.

A separate bounded comparator uses the independence-based union:

\[
B_{\mathrm{ind}}(x)=w\left[1-\prod_i(1-p_i^{A}x_i)\right]
+(1-w)\left[1-\prod_i(1-p_i^{B}x_i)\right].
\]

Here \(p_i^A\) and \(p_i^B\) are the saved control-blocking probabilities for automated guessing and account takeover, respectively, and \(w=w_{\mathrm{auto}}\). It assumes independent control-blocking events within each attack class, treats saved marginal effects as fixed, and omits observed pairwise overlaps. This higher-order model was evaluated by exhaustive enumeration only; it was not run through QAOA. The original model remains unchanged as the research baseline.

| α | Original QUBO optimum | Bounded independence-union optimum |
|---:|---|---|
| 0.20 | GF, AN | GF, AN |
| 0.35 | SA | GF, SA |
| 0.50 | HT | GF, SA |
| 0.65 | HT | HT |
| 0.80 | HT | HT |

Full enumerated energies, coverage ranges, tie counts, and assumptions are in `outputs/submission/coverage_model_comparison.json`.

## Saved baseline findings

The baseline used an ideal statevector QAOA simulation at depths 1–3, five seeds per setting, ten COBYLA restarts per seed, and 1,024 simulated post-optimization measurements. Classical comparisons were exhaustive enumeration, greedy search, and simulated annealing with 50 restarts of 3,000 proposals per α. Scaling and a simplified noise estimate are included in the saved baseline. At depth 3, the saved range-normalized score is high, but the fraction of the empty-to-optimal objective improvement captured is more informative:

| α | Range-normalized score | Expected improvement captured | QAOA top-1 optimum | QAOA best of 1,024 optimum | Annealing success per restart |
|---:|---:|---:|---:|---:|---:|
| 0.20 | 0.984 | 7.2% | 0/5 | 5/5 | 100% |
| 0.35 | 0.981 | 37.2% | 0/5 | 5/5 | 98% |
| 0.50 | 0.978 | 47.0% | 0/5 | 5/5 | 100% |
| 0.65 | 0.976 | 52.3% | 0/5 | 5/5 | 96% |
| 0.80 | 0.979 | 63.4% | 1/5 | 5/5 | 98% |

The range-normalized score is retained for comparison with the midterm, but it is not presented as a standard approximation ratio. Classical greedy search found the exact optimum at all five α values. These results are evidence about this small instance, not evidence of quantum advantage.

## Submission artifacts

`prepare_submission.py` derives supplementary metrics from the saved parameters, results, QAOA run CSV, and saved angles. It performs no optimization run. Its outputs are:

- `outputs/submission/metrics_from_saved_baseline.json`: raw expected energy, optimality gap, improvement relative to the empty configuration, top-1 and best-of-1,024 metrics, optimal-sampling probabilities, seed summaries, and reconstruction checks.
- `outputs/submission/coverage_model_comparison.json`: exhaustive comparison of the two coverage formulations.
- `outputs/submission/corrected_sensitivity.json`: corrected 1,000-draw analysis, preserved separately from the legacy baseline.
- `outputs/submission/final_readiness.md`: rerun assessment and resource estimate.
- `outputs/submission/final_experiment_config.json`: prepared full-run settings and computational budget; the run has not been launched.
- `figures/submission/security_vs_login_friction.png`
- `figures/submission/qaoa_vs_classical.png`
- `figures/submission/range_score_vs_objective_improvement.png`
- `figures/submission/corrected_sensitivity.png`
- `figures/submission/coverage_formulation_comparison.png`

The corrected 1,000-draw sensitivity results are included at `outputs/submission/corrected_sensitivity.json`. The original sensitivity results in `outputs/results.json` and `figures/fig4_sensitivity.png` remain unchanged and are labeled as generated with the unfixed sampler. Phase 1's exact 12-variable LP diagnostic found the nominal aggregate singleton/pairwise probabilities feasible; this does not establish global consistency for every possible draw.

### Figures

**Figure 1.** Each point is one configuration under the bounded independence model; stars mark the exhaustive optimum at each α.

![Security coverage versus expected login friction](figures/submission/security_vs_login_friction.png)

**Figure 2.** Left: objective improvement relative to the empty-to-optimal gap. Right: optimum probabilities/rates; QAOA shot, uniform 1,024-sample, annealing-restart, and greedy-success units differ and are labeled.

![QAOA and classical baseline comparison](figures/submission/qaoa_vs_classical.png)

**Figure 3.** Five saved depth-3 QAOA seeds per α; diamonds show the seed means. The x-axis retains the midterm range-normalized metric, while the y-axis reports improvement relative to the empty configuration.

![Range-normalized score versus objective improvement](figures/submission/range_score_vs_objective_improvement.png)

**Figure 4.** Share of 1,000 corrected-sampler draws that retain each α's nominal optimum; labels identify that optimum.

![Corrected sensitivity analysis](figures/submission/corrected_sensitivity.png)

**Figure 5.** Coverage distributions by number of controls for the original pairwise estimate and bounded independence union, with exhaustive optima compared at right.

![Original and bounded coverage formulations](figures/submission/coverage_formulation_comparison.png)

## Recalculation and computational budget

The Phase 1 sampler change requires a corrected sensitivity run, which has already been completed. Existing QAOA, greedy, annealing, scaling, and noise results were not invalidated by that sampler correction. Improved metrics were reconstructed from saved run data and rounded QAOA angles; the maximum reconstructed-versus-saved optimal-sampling-probability difference was \(2.6\times10^{-8}\), with no top-1 mismatches. The independence comparison required exhaustive evaluation of 4,096 configurations at each of five α values.

The saved `05_run_experiment.py` runtime was 950.3 seconds on the prior run, before dataset preprocessing and review/provenance scripts. Allow at least 30 minutes and 8 GB RAM for the complete pipeline on this workspace; RBA processing has a documented peak around 4 GB. The expensive full pipeline has not been rerun for submission preparation. A new complete run should only be started if the required datasets are present and the remaining time permits.

## Validation and scientific scope

Lightweight tests are in `tests/` and run with:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The suite covers QUBO conventions, pair counting, QUBO-to-Ising equivalence, bit ordering, state normalization, zero-angle and constant-energy cases, Fréchet clipping, global LP feasibility, and cross-check failure reporting.

The RBA dataset contains synthetic feature values and a small set of labeled account-takeover events. Literature-derived probabilities and assumed threat-mix/model inputs remain important limitations. Event-level union coverage is only directly measurable within a single dataset; future work may combine within-dataset events with explicit scenarios for unobserved classes. A hybrid event/scenario model and bounded quadratic surrogate are documented as future work in `COVERAGE_MODEL_DESIGN.md`, not implemented here.
