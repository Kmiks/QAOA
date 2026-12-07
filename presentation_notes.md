# Presentation notes

## Research question and method

The project formulates selection among 12 cybersecurity controls as a data-informed QUBO balancing estimated attack coverage against expected login friction. It compares QAOA with exhaustive enumeration, greedy search, and simulated annealing. Pairwise overlap terms make the reference objective a QUBO, but second-order inclusion–exclusion does not bound coverage.

## Main findings

- Exhaustive search is exact for all 4,096 configurations; greedy search finds the saved optimum at all five α values. Simulated annealing found the optimum in 96–100% of its restarts.
- At depth 3, QAOA range-normalized scores are 0.976–0.984. The expected objective improvement captured from deploying no controls is 7.2%, 37.2%, 47.0%, 52.3%, and 63.4% across α = 0.20, 0.35, 0.50, 0.65, and 0.80.
- The QAOA top-1 state was optimal in 1 of 25 saved depth-3 runs; the best of 1,024 samples was optimal in all 25. This is a sampling result, not evidence that QAOA outperforms classical optimization.
- The corrected sampler's 1,000-draw nominal-optimum recurrence is 46.9%, 2.5%, 59.4%, 61.3%, and 32.9% across the five α values. The previous sensitivity outputs remain a separate legacy reference generated with the unfixed sampler.
- Exhaustive bounded independence-union coverage selects GF, AN at α = 0.20; GF, SA at α = 0.35 and 0.50; and HT at α = 0.65 and 0.80. It differs from the original QUBO optimum at α = 0.35 and 0.50.

## Interpretation and limitations

- The bounded alternative assumes independent blocking events within each attack class, fixed marginals, and no use of measured pairwise overlaps. It was enumerated classically and was not run through QAOA.
- The RBA feature values are synthetic; the honeypot represents one sensor; several control effects and the threat mix rely on literature or assumptions.
- Phase 1's nominal 12-variable LP diagnostic found the aggregate singleton and pairwise probabilities feasible. Pairwise feasibility alone does not establish global consistency for every draw.
- Event-level coverage is only directly measurable within a single dataset. A hybrid event/scenario model and bounded quadratic surrogate remain future work.
- The experiment does not show quantum advantage; the instance is small enough for exact classical enumeration.

## Figure order

1. `figures/submission/security_vs_login_friction.png` — bounded coverage and login friction, with the optimum for each α.
2. `figures/submission/qaoa_vs_classical.png` — objective improvement and optimal-solution success rates, with differing budgets distinguished.
3. `figures/submission/range_score_vs_objective_improvement.png` — legacy normalized score versus improvement from the empty configuration.
4. `figures/submission/corrected_sensitivity.png` — corrected sensitivity recurrence.
5. `figures/submission/coverage_formulation_comparison.png` — original pairwise and bounded independence coverage.

The source values and reconstruction checks are in `outputs/submission/metrics_from_saved_baseline.json`, `outputs/submission/coverage_model_comparison.json`, and `outputs/submission/corrected_sensitivity.json`.
