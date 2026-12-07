# Presentation notes

Talking points for the final presentation, moved out of the README. All numbers are from `outputs/summary.md` and `outputs/review_analyses.log` after the rerun.

## Likely questions and honest answers

**Where do the numbers come from?**
Each of the 69 inputs is measured, taken from a cited study, logical, or labelled assumed (`outputs/inputs_table.csv`): 48 measured, 10 literature, 2 logical, 9 assumed. I recomputed 10 measured inputs at random from the raw data with separate code and all 10 matched. The 9 assumed inputs are varied in the sensitivity analysis, and I name the ones that change the answer.

**The datasets don't have MFA chains.**
Right, so I only measured what each dataset records: bot-attack blocking from the honeypot, and takeover-vs-friction trade-offs from the RBA data, which I describe as synthetic. MFA, hardware-key and CAPTCHA effectiveness and timing come from published studies.

**Does QAOA beat classical?**
No. At 12 controls, greedy and annealing find the optimum essentially every time. QAOA's average-energy ratio is 0.976–0.984. But its single most likely answer was "deploy nothing" in 23 of 25 runs at depth 3. It only helps if you take many samples and check them classically: the best of 1,024 QAOA samples was optimal in 75 of 75 runs. For 1,024 uniform-random guesses the chance is 22% per run.

**What does α mean?**
α converts coverage into seconds. At α = 0.5 the objective will pay up to 0.6 seconds per login for one extra percentage point of coverage; at α = 0.2, 0.15 s; at α = 0.8, 2.4 s. Figure 6 shows the full trade-off curve. Only 11 of 4,096 configurations are on it.

**Is "use hardware keys" the answer?**
Only conditionally. It is the optimum at α ≥ 0.5 with the literature values: 100% blocking and 9.1 s median per login. It stops being the optimum at α = 0.5 if blocking drops to 98.9% or login time rises to 9.75 s. And the study's own interquartile range for login time is 4.5–16.3 s. Enrolment and hardware costs are not in the model.

**What's new versus the midterm?**
- Data-derived parameters with provenance, and measured redundancy instead of random interactions.
- Multiple seeds, with P(optimum) reported next to the ratio, plus uniform-random baselines.
- Sensitivity analysis, a Pareto frontier, scaling, a noise estimate, and a Qiskit cross-check.

**What should be said carefully?**
- The RBA results come from synthetic data.
- The honeypot is one sensor.
- The 54.6% IP-reputation catch rate may be circular, but removing it doesn't change any optimum.
- The pairwise model under-values stacking many controls. With an independence-based union instead, the optimum changes at α = 0.35 and 0.5.
- A security admin should read the result as a short list of near-equivalent options, not one answer.

## Figure order suggestion

1. `fig1_parameters.png`: what each control costs and blocks, coloured by source.
2. `fig6_pareto.png`: the trade-off curve and what α means.
3. `fig2_optimal_sets.png`: QAOA's top-1 answer vs. the optimum.
4. `fig3_qaoa_depth.png`: depth helps from p = 1 to p = 2, then flat.
5. `fig4_sensitivity.png`: how stable the optimum is under input uncertainty.
6. `fig5_noise.png`: what hardware noise would do.
