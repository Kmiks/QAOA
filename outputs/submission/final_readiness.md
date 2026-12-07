# Submission readiness report

All quantities below are derived from saved artifacts; no QAOA optimization, annealing, or full pipeline was rerun.

## Model comparison by exhaustive enumeration

| α | Original QUBO optimum | Bounded independence-union optimum | Same? |
|---:|---|---|:---:|
| 0.20 | GF, AN | GF, AN | yes |
| 0.35 | SA | GF, SA | no |
| 0.50 | HT | GF, SA | no |
| 0.65 | HT | HT | yes |
| 0.80 | HT | HT | yes |

The independence alternative computes `w_auto * [1 - product(1-pA_i x_i)] + (1-w_auto) * [1 - product(1-pB_i x_i)]`. It is bounded in [0, 1] but assumes independent control-blocking events within each attack class, treats saved marginal effects as fixed, and discards measured pairwise overlaps. It is an exhaustive mathematical comparator, not a QUBO/QAOA result.

## Rerun assessment

- The original saved QAOA, greedy, annealing, scaling, and noise results remain the reference baseline; Phase 1 did not alter their mathematical objective or optimizer.
- The only experiment whose results were invalidated by the Phase 1 sampler fix was the uncertainty sensitivity analysis. Its corrected 1,000-draw result is preserved at `outputs/submission/corrected_sensitivity.json`.
- Improved objective metrics were reconstructed from saved `qaoa_runs.csv`, `results.json`, `parameters.json`, and the saved rounded QAOA angles. The full optimizer does not need to be rerun to prepare these metrics.
- The independence-model comparison requires only 4,096-configuration exhaustive enumeration for each of five α values; this was completed locally.

## Final full-run configuration and resources

The saved baseline configuration is 12 controls, five α values, depths 1–3, five QAOA seeds, ten COBYLA restarts per seed, 1,024 post-optimization samples, 50 simulated-annealing restarts, and 1,000 sensitivity draws. The prior saved run took 950.3 seconds for `05_run_experiment.py` alone. Dataset preprocessing, review analyses, and the provenance trace add time; RBA processing has a documented peak memory need of about 4 GB. Reserve at least 30 minutes and 8 GB RAM for the complete pipeline on this workspace; actual runtime depends on CPU and data I/O.

The complete run is not launched as part of this preparation. `run_all.ps1 -RunId <unique-id>` writes to a new `experiments/<id>/` directory and refuses to overwrite an existing run. A final run should be launched only after confirming that the required datasets are present and sufficient time remains.

## Generated artifacts

- `outputs/submission/metrics_from_saved_baseline.json`
- `outputs/submission/coverage_model_comparison.json`
- `outputs/submission/corrected_sensitivity.json`
- `outputs/submission/final_experiment_config.json`
- `figures/submission/security_vs_login_friction.png`
- `figures/submission/qaoa_vs_classical.png`
- `figures/submission/range_score_vs_objective_improvement.png`
- `figures/submission/corrected_sensitivity.png`
- `figures/submission/coverage_formulation_comparison.png`
