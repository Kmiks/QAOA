# Changelog

## LANL session-timeout update (2026-11-29)

- The 5M-row LANL test run gave `st_extra_reauth_per_login` = 19.24 (8,919 users, median 122 auths per user-day). It is now treated as an upper bound, not a measurement. Reasons: gaps between authentication events are at least as long as true idle gaps; LANL does not say which accounts are people; and a roughly two-day window inflates the per-login ratio.
- `03_lanl_params.py`: the output key is renamed to `st_extra_reauth_per_login_upper_bound`. The script now also records `span_days`, `baseline_logins`, `forced_reauths` and `forced_reauths_per_user_day`, and name encoding is vectorised so a full 30-day file is practical.
- `model.py`: ST stays assumed (0.5, range 0.2–2.0) whether or not LANL was run, so the Monte Carlo inputs are unchanged. The measured/assumed counts stay at 48/9.
- `07_review_analyses.py` section D scans ST cost from 0 to 1.5 × the LANL bound. The only change to the optimum is at a cost of 0, at α = 0.35 (SA → SA, ST).
- Your rerun of `summary.md`, `review_analyses.log` and `provenance_trace.md` was byte-identical to mine after line-ending normalisation.

## Review response (2026-11-29)

Pipeline rerun from the datasets first (scripts 01–06, log in `rerun.log`). `outputs/qaoa_runs.csv` was byte-identical to the previous run on the shared columns, and 01–04 reproduced the same parameters. Then `05_run_experiment.py` was extended and rerun (`rerun2.log`). All pre-existing columns of `qaoa_runs.csv`, the scaling rows and the sensitivity results were identical to the first rerun.

| # | Review point | Verdict | Change |
|---|---|---|---|
| 1 | Top-1 count mismatch | Review correct. README said 24/25; `qaoa_runs.csv` gives 23/25. At α = 0.8 (p = 3), seed 1 returned HT (the optimum) and seed 4 returned MFA (0.19% of the range above the optimum). | README corrected. A per-seed top-1 table was added to `outputs/summary.md`. |
| 2 | "Geo-fencing appears in most optima" | Review correct. Inclusion is 0.82 / 0.56 / 0.33 / 0.36 / 0.69, and 38% of GF's S comes from the assumed gf_auto_flag. | Claim rewritten as "cheapest control, but inclusion varies and depends on an assumption". |
| 3 | Figure 2 shows nothing real | Review correct. | Redesigned: per-seed probability of QAOA's top-1 vs. probability of the optimum, and the top-1 energy gap. |
| 4 | Bug item 1 (`minimize` argument order) | Can't verify. The only copy of your original script available to me is cut off at 4,000 characters, before `qaoa_expectation` / `run_qaoa`. The earlier "crash" test ran on a stub I wrote, not your code. The same applies to the old items about the 1% threshold, the mixer norm, a single annealing run, and the "copy/paste findings". | All of those items deleted (see "Earlier script" below). Paste the full script if you want them checked. |
| 5 | "Within 1%" ambiguous | Review correct; the code always used the energy range, but the text didn't say so. | Defined once (E ≤ E_min + 0.01·(E_max − E_min)) in README, code comment and summary. |
| 6 | P(optimum) as multiple of 1/2^n | Done. | Added to the main table, depth table and scaling table, plus a note that each n is a different problem. |
| 7 | Uniform-random best-of-1024 baseline | Done. | Exact probability 1 − (1 − k/2^n)^1024 and a simulated draw per run (separate random stream so QAOA results are unchanged). |
| 8 | α has no natural meaning; Pareto plot | Review correct. | `figures/fig6_pareto.png`, plus an α → "seconds paid per coverage point" table. This also exposed that 3,015 of 4,096 configurations get negative second-order coverage, so an independence-union check was added. |
| 9 | Hardware-key one-at-a-time | Done. | `07_review_analyses.py` section B. The HT optimum flips at S = 0.989 or 9.75 s per login at α = 0.5. |
| 10 | "Is Attack IP" circularity | Partly confirmed: can't verify how the attacker list was built. The flag is constant per IP, and 28 of 77 flagged takeovers come from IPs with no earlier appearance in the data. | Flagged as possibly circular and an upper bound. Optima rerun with 0.305 and 0: no change at any α. New script `02b_attack_ip_check.py`. |
| 11 | Provenance spot-check | 10 of 10 match. | `07a_trace_measured.py` recomputes them from raw data with separate code (polars); results in `outputs/provenance_trace.md`. |
| 12 | Move sections; PDF ligatures | Sections moved. Neither of your two attached PDFs contains "oen" or "Microso" (`pdftotext … \| rg` found no match), and the project had no PDF. | `presentation_notes.md` and `CHANGELOG.md` created. A `README.pdf` was generated and its text extraction checked for "often", "Microsoft", "first" and "after". |

### Other changes
- Figure 6 and the README α table added. The README findings on QAOA now cite uniform baselines next to every QAOA number.
- New limitation: second-order truncation. With an independence-based union, the optimum changes at α = 0.35 (SA → GF, SA) and α = 0.5 (HT → GF, SA).
- `run_all.sh` now also runs 02b, 07 and 07a.

## Earlier script (midterm version) — verifiable differences only

From the visible first 4,000 characters of the script you pasted:
- S, C, R and F were hard-coded (`S_base`, `C_base`, R = 0.35 and F = 0.30 on five hand-picked pairs each) despite the "data-informed" docstring. Nothing was read from any dataset.
- `build_qubo_matrix` sets Q[i,j] = Q[j,i] = αR + (1 − α)F and `evaluate_qubo` returns xᵀQx, so each pair term enters twice (2·Q_ij). That matches the slides' "xᵀQx", so it is a convention, not necessarily a bug. It does mean the effective R and F weights were double the listed values. Whether the QAOA cost Hamiltonian used the same convention can't be verified from the truncated copy.

## Initial version (2026-11-29)
- Pipeline 01–06 built: honeypot and RBA measurements, literature inputs, provenance table, QAOA / classical comparison, sensitivity, scaling, noise, Qiskit cross-check.
