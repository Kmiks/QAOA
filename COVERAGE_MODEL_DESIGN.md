# Coverage model design for Phase 2

The original pairwise QUBO remains the reference baseline. Its second-order
inclusion-exclusion estimate is not bounded: combinations can produce coverage
below zero or above one. Phase 1 fixes the sampler and diagnostics but does not
replace this scientific model.

## Candidate formulations

| Formulation | Statistical interpretation | QAOA/circuit implications |
|---|---|---|
| Original pairwise QUBO | Linear marginal benefit plus pairwise overlap correction. Retain as the midterm/reference result, with its truncation limitation disclosed. | Standard two-local cost Hamiltonian; one control qubit per decision and pairwise ZZ rotations for nonzero couplings. |
| Independence-based bounded union | Per attack class, `1 - product(1 - p_i x_i)`. It is bounded in `[0,1]`, but independence is a strong assumption and may disagree with observed overlaps. | Expands to terms up to order `n`. Direct implementation requires multi-controlled phase operations/decomposition; alternatively introduce ancillas and quadratize, increasing qubits and gates. A quadratic truncation no longer preserves exact union. |
| Event-level / scenario union | For observed events, compute the empirical fraction of events covered by at least one selected control; scenario indicators provide explicit modeled outcomes where observed events do not exist. | Each event contributes an OR/set-cover term, generally higher-order. Auxiliary OR variables and penalty constraints can make a QUBO, at the cost of ancillas, penalty calibration, and a larger search space. Scenario sampling increases classical preprocessing and uncertainty analysis. |
| Bounded quadratic surrogate | Fit a quadratic function to event/scenario union values over all or a designed set of control configurations, subject to bounds and preferably monotonicity constraints. | Preserves a two-local QAOA cost and avoids ancillas, but is approximate. Report fit error, worst-case bound violations (ideally none), monotonicity violations, and held-out scenario error. A constrained fit may be infeasible or materially less accurate. |

## Recommended next model

Use a **hybrid event/scenario model**. Event-level union coverage is measurable
only within a single dataset and its observed event population; it cannot be
treated as a universal joint distribution across the SSH honeypot, synthetic
RBA records, and literature-derived control effects. Compute unions directly
for controls observed together in each dataset. For unobserved controls and
attack classes, explicitly define scenarios and probabilities, retaining their
provenance and uncertainty ranges. Do not silently assume independence for
unmeasured overlaps.

First evaluate the hybrid objective classically over all 4,096 control sets.
Then fit a bounded quadratic surrogate, validate it on held-out scenarios, and
compare its optimum and energy ordering against the exact hybrid objective.
Only after those checks should a QAOA experiment use the surrogate. Keep all
new results separate from the original baseline and report added qubits,
nonzero couplings, compiled two-qubit gates, and depth. Do not claim quantum
advantage from this comparison.

## Phase 1 output provenance

`outputs/results.json` and the associated original sensitivity figure remain
unchanged and were generated with the **unfixed sampler**. The corrected
1,000-draw sensitivity and its metadata are written separately to
`experiments/postfix-sensitivity-v1/outputs/`. The pairwise/12-variable LP
result is a feasibility diagnostic only; it does not change model parameters
or the objective.
