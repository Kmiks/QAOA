# Changelog

## Submission preparation — 2026-12-06

- Preserved `outputs/` and `figures/` as the original experimental baseline.
- Added `prepare_submission.py` to reconstruct improved metrics from saved QAOA angles and run records, and exhaustively compare the original QUBO with a bounded independence-based coverage objective.
- Added separate submission JSON outputs and presentation figures under `outputs/submission/` and `figures/submission/`.
- Replaced the README's long review-response narrative with reproducibility instructions, saved results, model assumptions, validation commands, and rerun requirements.
- Refreshed presentation notes from current saved results and excluded the stale `README.pdf`; `README.md` is the canonical project guide.
- No optimizer or full-pipeline run was launched.

## Phase 1 scientific and reproducibility fixes

- Changed uncertainty sampling to draw marginals first and clip each joint probability to both Fréchet bounds.
- Added an exact finite-state linear-programming feasibility diagnostic and documented that pairwise feasibility does not imply a globally consistent joint distribution.
- Made Qiskit cross-check failures return nonzero and verified failure propagation through both pipeline runners.
- Added mathematical and implementation tests in `tests/`.
- Implemented objective-improvement, optimality-gap, optimal-sampling, and seed-variation metrics, including explicit handling of zero denominators and top-1 probability ties.
- Added run metadata and versioned output locations to protect existing experiment artifacts.
- Ran the corrected 1,000-draw sensitivity analysis into `experiments/postfix-sensitivity-v1/outputs/`. Original sensitivity artifacts remain unchanged and are identified as using the legacy sampler.
- Documented the bounded coverage alternatives and the hybrid event/scenario approach as future work; the original coverage model was not replaced.

## Environment and data setup

- Added pinned requirements, a local Python 3.12 virtual environment, VS Code interpreter settings, and lightweight environment validation.
- Downloaded and verified the publicly available honeypot and RBA datasets. LANL remains optional and requires manual access.
- Added the Windows pipeline runner and excluded virtual environments, caches, and raw datasets from version control.

## Original experiment baseline

- Saved baseline artifacts include exhaustive QUBO results, QAOA runs, greedy and simulated-annealing comparisons, sensitivity, scaling, and noise analyses in `outputs/` and `figures/`.
- The baseline's recorded `05_run_experiment.py` runtime is approximately 950 seconds. Those results remain the reference and were not regenerated during submission preparation.
