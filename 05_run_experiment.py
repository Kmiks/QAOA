"""
05_run_experiment.py
QAOA vs. classical baselines on the data-informed security-control QUBO.

Sections
  A  Main comparison over alpha in {0.2,0.35,0.5,0.65,0.8}, depth p=1..3,
     several independent seeds (each seed = 10 COBYLA restarts + 1024 shots)
     Baselines: exhaustive (ground truth), greedy, simulated annealing (many restarts)
  B  Near-optimal analysis (configs within 1% of the energy range of the optimum)
  C  Sensitivity analysis: Monte Carlo over every input's uncertainty, plus
     one-at-a-time extremes for each ASSUMED input
  D  Scaling over n = 4..12 (random control subsets)
  E  Crude noise model (global depolarizing) for hardware-realistic error rates

Outputs: outputs/results.json, outputs/*.csv, figures/fig2..fig5, outputs/summary.md
Run: python3 05_run_experiment.py          (about 5-10 minutes on a laptop)
     python3 05_run_experiment.py --quick  (fewer seeds/draws for testing)
"""
import json, os, sys, time, csv
import platform
from pathlib import Path
from importlib import metadata as package_metadata
import numpy as np
from scipy.optimize import minimize
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from model import (CONTROLS, NAMES, MODEL_VERSION, load_inputs, values, sample_inputs,
                   build, build_qubo, all_energies)
from project_paths import OUTPUT_DIR, FIGURES_DIR, RUN_ID

QUICK = "--quick" in sys.argv
ALPHAS = [0.2, 0.35, 0.5, 0.65, 0.8]
DEPTHS = [1, 2, 3]
N_SEEDS = 2 if QUICK else 5
N_RESTARTS = 4 if QUICK else 10
SHOTS = 1024
SA_RESTARTS = 50
MC_DRAWS = 100 if QUICK else 1000
NEAR_TOL = 0.01      # "near-optimal" everywhere = E <= E_min + 0.01 * (E_max - E_min), i.e. within 1% of the energy RANGE
MASTER_SEED = 651
UNIF_RNG = np.random.default_rng([MASTER_SEED, 1024])
if RUN_ID == "legacy":
    RUN_ID = time.strftime("standalone-%Y%m%d-%H%M%S")
    RESULTS_DIR = Path("experiments") / RUN_ID / "outputs"
    RESULTS_FIGURES_DIR = Path("experiments") / RUN_ID / "figures"
else:
    RESULTS_DIR = OUTPUT_DIR
    RESULTS_FIGURES_DIR = FIGURES_DIR


def label(bits, names=CONTROLS):
    s = [names[i] for i in range(len(bits)) if bits[i]]
    return ", ".join(s) if s else "(empty)"


def bits_of(k, n):
    return (k >> np.arange(n)) & 1


# ============================================================================
# Exact noiseless QAOA statevector simulator (bit i <-> qubit i, Qiskit order)
# ============================================================================
def qaoa_state(Ecirc, n, gammas, betas):
    N = 2 ** n
    psi = np.full(N, 1 / np.sqrt(N), dtype=complex)
    for g, b in zip(gammas, betas):
        psi = psi * np.exp(-1j * g * Ecirc)                     # cost layer exp(-i g H_C)
        c, s = np.cos(b), np.sin(b)                             # mixer exp(-i b X) on each qubit
        for i in range(n):
            v = psi.reshape(2 ** (n - 1 - i), 2, 2 ** i)
            a0, a1 = v[:, 0, :].copy(), v[:, 1, :].copy()
            v[:, 0, :] = c * a0 - 1j * s * a1
            v[:, 1, :] = -1j * s * a0 + c * a1
            psi = v.reshape(N)
    return psi


def run_qaoa(E, n, p, rng, restarts=N_RESTARTS):
    """Minimise <E>. Circuit uses E scaled to unit range (equivalent to rescaling gamma)."""
    span = E.max() - E.min()
    if np.isclose(span, 0.0):
        return float(E.min()), np.full(len(E), 1 / len(E)), np.zeros(2 * p), {
            "evaluation_count": 0, "status": "constant_energy", "success": True,
            "runtime_s": 0.0, "restart_statuses": []}
    Ecirc = (E - E.min()) / span
    started = time.perf_counter()
    evaluation_count = 0
    def f(theta):
        nonlocal evaluation_count
        evaluation_count += 1
        pr = np.abs(qaoa_state(Ecirc, n, theta[:p], theta[p:])) ** 2
        return float(pr @ E)
    best = None
    statuses = []
    for _ in range(restarts):
        x0 = np.concatenate([rng.uniform(0, 2 * np.pi, p), rng.uniform(0, np.pi / 2, p)])
        r = minimize(f, x0, method="COBYLA", options={"maxiter": 300 * p, "rhobeg": 0.5})
        statuses.append({"success": bool(r.success), "status": int(r.status),
                         "message": str(r.message), "nfev": int(r.nfev)})
        if best is None or r.fun < best.fun:
            best = r
    probs = np.abs(qaoa_state(Ecirc, n, best.x[:p], best.x[p:])) ** 2
    probs = probs / probs.sum()
    return best.fun, probs, best.x, {
        "evaluation_count": int(evaluation_count), "status": str(best.message),
        "success": bool(best.success), "runtime_s": time.perf_counter() - started,
        "restart_statuses": statuses}


def expected_best_energy(E, draws):
    """Exact expected minimum of independent uniform samples from the energy list."""
    unique, counts = np.unique(E, return_counts=True)
    cdf_before = np.concatenate(([0.0], np.cumsum(counts[:-1]) / len(E)))
    cdf_through = np.cumsum(counts) / len(E)
    return float(np.sum(unique * ((1 - cdf_before) ** draws - (1 - cdf_through) ** draws)))


def qaoa_metrics(E, probs, rng, exp_val):
    Emin, Emax = E.min(), E.max()
    span = Emax - Emin
    opt = np.isclose(E, Emin, atol=1e-9)
    near = E <= Emin + NEAR_TOL * span
    shots = rng.choice(len(E), size=SHOTS, p=probs)
    top1_ties = np.flatnonzero(np.isclose(probs, probs.max(), rtol=1e-12, atol=1e-15))
    top1 = int(top1_ties[0])
    N = len(E)
    k_opt = int(opt.sum())
    p_unif = k_opt / N
    empty_energy = float(E[0])
    objective_scale = empty_energy - float(Emin)
    normalized_improvement = lambda improvement: (
        float(improvement / objective_scale) if objective_scale > 1e-12 else None)
    top1_improvement = float(np.mean(empty_energy - E[top1_ties]))
    best1024_energy = float(E[shots].min())
    uniform_best_energy = expected_best_energy(E, SHOTS)
    range_score = float((Emax - exp_val) / span) if span > 1e-12 else None
    # Uniform samples are independent draws, reported analytically rather than simulated.
    ushots = UNIF_RNG.integers(0, N, size=SHOTS)   # separate stream: leaves QAOA/scaling draws unchanged
    return {
        "n": int(np.log2(N)),
        "p_opt_x_uniform": float(probs[opt].sum() / p_unif),
        "top1_prob": float(probs[top1]),
        "top1_gap_pct_range": float(100 * (E[top1] - Emin) / span) if span > 1e-12 else 0.0,
        "best1024_gap_pct_range": float(100 * (best1024_energy - Emin) / span) if span > 1e-12 else 0.0,
        "uniform_best1024_is_opt": bool(opt[ushots].any()),
        "uniform_best1024_gap_pct_range": float(100 * (E[ushots].min() - Emin) / span) if span > 1e-12 else 0.0,
        "uniform_best1024_p_hit_exact": float(1 - (1 - p_unif) ** SHOTS),
        "expected_energy": float(exp_val),
        "raw_expected_energy": float(exp_val),
        "absolute_optimality_gap": float(exp_val - Emin),
        "expected_objective_improvement_from_empty": float(empty_energy - exp_val),
        "expected_improvement_fraction_empty_to_optimum": normalized_improvement(empty_energy - exp_val),
        "top1_objective_improvement_from_empty": top1_improvement,
        "top1_improvement_fraction_empty_to_optimum": normalized_improvement(top1_improvement),
        "top1_tie_count": int(len(top1_ties)),
        "top1_tie_policy": "average improvement over all maximum-probability ties; smallest index is display representative",
        "best1024_objective_improvement_from_empty": float(empty_energy - best1024_energy),
        "best1024_improvement_fraction_empty_to_optimum": normalized_improvement(empty_energy - best1024_energy),
        "uniform_best1024_expected_energy": uniform_best_energy,
        "uniform_best1024_expected_improvement_from_empty": float(empty_energy - uniform_best_energy),
        "probability_sampling_optimum": float(probs[opt].sum()),
        "probability_improving_on_empty": float(probs[E < empty_energy - 1e-12].sum()),
        "range_normalized_score": range_score,
        "range_normalized_score_label": "range-normalized energy score (legacy midterm metric; not a standard approximation ratio)",
        "approx_ratio": range_score,
        "random_ratio": float((Emax - E.mean()) / span) if span > 1e-12 else None,
        "p_opt": float(probs[opt].sum()),
        "p_opt_random": float(opt.mean()),
        "top1_is_opt": bool(opt[top1]),
        "top1_index": top1,
        "best_of_1024_is_opt": bool(opt[shots].any()),
        "near_opt_mass": float(probs[near].sum()),
        "near_opt_mass_random": float(near.mean()),
        "statevector_expectation_evaluations": 0,
        "post_optimization_simulated_measurement_samples": int(SHOTS),
    }


def bootstrap_seed_summary(values, seed, n_boot=2000):
    values = np.asarray(values, dtype=float)
    rng = np.random.default_rng(seed)
    samples = rng.choice(values, size=(n_boot, len(values)), replace=True).mean(axis=1)
    return {"mean": float(values.mean()), "sd": float(values.std(ddof=1)) if len(values) > 1 else 0.0,
            "bootstrap_95ci": [float(x) for x in np.percentile(samples, [2.5, 97.5])]}


def environment_metadata(settings):
    packages = {}
    for package in ("numpy", "scipy", "pandas", "polars", "matplotlib", "qiskit"):
        try:
            packages[package] = package_metadata.version(package)
        except package_metadata.PackageNotFoundError:
            packages[package] = None
    return {"experiment_id": RUN_ID, "configuration": settings, "model_version": MODEL_VERSION,
            "sampler_version": "marginals-first-frechet-clipping-v1",
            "random_seeds": {"master": MASTER_SEED, "qaoa": "derived from master, alpha, depth, and seed index",
                             "sensitivity": [MASTER_SEED, 999]},
            "python_version": platform.python_version(), "platform": platform.system(),
            "platform_release": platform.release(), "machine_architecture": platform.machine(),
            "dependencies": packages}


# ============================================================================
# Classical baselines
# ============================================================================
def greedy(Q):
    n = Q.shape[0]
    x = np.zeros(n, dtype=int)
    Qs = Q + Q.T - np.diag(np.diag(Q))           # symmetric pair weights for deltas
    cur = 0.0
    while True:
        best_d, best_i = 0.0, None
        for i in range(n):
            if x[i] == 0:
                d = Q[i, i] + Qs[i] @ x - Qs[i, i] * x[i]
                if d < best_d - 1e-12:
                    best_d, best_i = d, i
        if best_i is None:
            return x, cur
        x[best_i] = 1
        cur += best_d


def anneal(Q, rng, steps=3000, T0=0.5, T1=1e-3):
    n = Q.shape[0]
    Qs = Q + Q.T - np.diag(np.diag(Q))
    x = rng.integers(0, 2, n)
    e = float(x @ np.triu(Q) @ x)
    best_x, best_e = x.copy(), e
    for k in range(steps):
        T = T0 * (T1 / T0) ** (k / steps)
        i = rng.integers(n)
        field = Q[i, i] + Qs[i] @ x - Qs[i, i] * x[i]
        d = field if x[i] == 0 else -field
        if d < 0 or rng.random() < np.exp(-d / T):
            x[i] ^= 1
            e += d
            if e < best_e - 1e-12:
                best_e, best_x = e, x.copy()
    return best_x, best_e


# ============================================================================
def main():
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    RESULTS_FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    t_start = time.time()
    rng = np.random.default_rng(MASTER_SEED)
    I, raw = load_inputs()
    V = values(I)
    S, C, R, F, _, _ = build(V)
    n = len(CONTROLS)
    results = {"settings": {"alphas": ALPHAS, "depths": DEPTHS, "seeds": N_SEEDS, "restarts": N_RESTARTS,
                            "shots": SHOTS, "sa_restarts": SA_RESTARTS, "mc_draws": MC_DRAWS,
                            "near_tol_fraction_of_range": NEAR_TOL, "master_seed": MASTER_SEED,
                            "experiment_id": RUN_ID, "model_version": MODEL_VERSION,
                            "sampler_version": "marginals-first-frechet-clipping-v1",
                            "optimization_expectations_are_statevector": True,
                            "shots_are_post_optimization_simulated_measurements": SHOTS,
                            "sa_proposals_per_restart": 3000,
                            "top1_tie_policy": "average objective improvement over maximum-probability ties; smallest index is display representative",
                            "lanl_measured": bool(raw["lanl"].get("measured"))}}

    # ---------------- A. main comparison ----------------
    print("A. Main comparison")
    rowsA, per_alpha = [], {}
    for a in ALPHAS:
        Q = build_qubo(S, C, R, F, a)
        E, X = all_energies(Q)
        k_opt = int(np.argmin(E))
        opt_bits = X[k_opt].astype(int)
        gx, ge = greedy(Q)
        sa = [anneal(Q, rng) for _ in range(SA_RESTARTS)]
        sa_hits = sum(np.isclose(e, E.min(), atol=1e-9) for _, e in sa)
        entry = {"optimal_set": label(opt_bits), "E_opt": float(E.min()), "E_max": float(E.max()),
                 "n_optimal_ties": int(np.isclose(E, E.min(), atol=1e-9).sum()),
                 "greedy_set": label(gx), "greedy_is_opt": bool(np.isclose(ge, E.min(), atol=1e-9)),
                 "greedy_gap": float(ge - E.min()), "sa_success_rate": sa_hits / SA_RESTARTS,
                 "classical_sa_proposal_count": SA_RESTARTS * 3000, "qaoa": {}}
        for p in DEPTHS:
            runs = []
            for s in range(N_SEEDS):
                srng = np.random.default_rng([MASTER_SEED, int(a * 100), p, s])
                ev, probs, theta, optimizer = run_qaoa(E, n, p, srng)
                m = qaoa_metrics(E, probs, srng, ev)
                m["statevector_expectation_evaluations"] = optimizer["evaluation_count"]
                m["optimizer_evaluation_count"] = optimizer["evaluation_count"]
                m["optimization_status"] = optimizer["status"]
                m["optimization_success"] = optimizer["success"]
                m["optimization_runtime_s"] = optimizer["runtime_s"]
                m["optimizer_restart_statuses"] = optimizer["restart_statuses"]
                m["top1_set"] = label(X[m["top1_index"]].astype(int))
                runs.append(m)
                rowsA.append({"alpha": a, "p": p, "seed": s, **{k: v for k, v in m.items() if k != "top1_index"},
                              "theta": " ".join(f"{t:.6f}" for t in theta)})
            agg = {k: float(np.mean([r[k] for r in runs])) for k in
                   ["approx_ratio", "p_opt", "near_opt_mass", "random_ratio", "p_opt_random",
                    "near_opt_mass_random", "raw_expected_energy", "absolute_optimality_gap",
                    "expected_objective_improvement_from_empty",
                    "top1_objective_improvement_from_empty",
                    "best1024_objective_improvement_from_empty",
                    "probability_sampling_optimum", "probability_improving_on_empty",
                    "uniform_best1024_expected_improvement_from_empty"]}
            agg.update({k + "_sd": float(np.std([r[k] for r in runs])) for k in ["approx_ratio", "p_opt"]})
            agg["top1_hits"] = int(sum(r["top1_is_opt"] for r in runs))
            agg["best1024_hits"] = int(sum(r["best_of_1024_is_opt"] for r in runs))
            agg["top1_sets"] = [r["top1_set"] for r in runs]
            for key in ["raw_expected_energy", "absolute_optimality_gap",
                        "expected_objective_improvement_from_empty",
                        "top1_objective_improvement_from_empty",
                        "best1024_objective_improvement_from_empty",
                        "probability_sampling_optimum", "probability_improving_on_empty",
                        "optimizer_evaluation_count", "optimization_runtime_s",
                        "approx_ratio", "p_opt",
                        "expected_improvement_fraction_empty_to_optimum",
                        "top1_improvement_fraction_empty_to_optimum",
                        "best1024_improvement_fraction_empty_to_optimum"]:
                agg[key + "_by_seed"] = [r[key] for r in runs]
                agg[key + "_seed_summary"] = bootstrap_seed_summary(
                    [r[key] for r in runs], [MASTER_SEED, int(a * 100), p, 991])
            for k in ["p_opt_x_uniform", "top1_prob", "top1_gap_pct_range", "best1024_gap_pct_range",
                      "uniform_best1024_gap_pct_range", "uniform_best1024_p_hit_exact"]:
                agg[k] = float(np.mean([r[k] for r in runs]))
            agg["uniform_best1024_hits"] = int(sum(r["uniform_best1024_is_opt"] for r in runs))
            agg["runs"] = [{k: r[k] for k in ["top1_set", "top1_prob", "top1_gap_pct_range", "p_opt",
                                              "best1024_gap_pct_range", "uniform_best1024_gap_pct_range"]} for r in runs]
            entry["qaoa"][p] = agg
            print(f"  alpha={a:.2f} p={p}: ratio {agg['approx_ratio']:.3f}+-{agg['approx_ratio_sd']:.3f} "
                  f"(random {agg['random_ratio']:.3f}) P(opt) {agg['p_opt']:.3f} "
                  f"(random {agg['p_opt_random']:.4f}) top1 {agg['top1_hits']}/{N_SEEDS} "
                  f"best1024 {agg['best1024_hits']}/{N_SEEDS}  [{time.time() - t_start:.0f}s]", flush=True)
        print(f"     optimum: {entry['optimal_set']} | greedy ok={entry['greedy_is_opt']} | SA {sa_hits}/{SA_RESTARTS}")
        per_alpha[a] = entry
    results["main"] = {str(k): v for k, v in per_alpha.items()}
    with open(RESULTS_DIR / "qaoa_runs.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rowsA[0].keys()))
        w.writeheader()
        w.writerows(rowsA)

    # ---------------- B. near-optimal configurations ----------------
    print("B. Near-optimal analysis")
    near_out = {}
    for a in ALPHAS:
        Q = build_qubo(S, C, R, F, a)
        E, X = all_energies(Q)
        span = E.max() - E.min()
        idx = np.where(E <= E.min() + NEAR_TOL * span)[0]
        idx = idx[np.argsort(E[idx])]
        near_out[str(a)] = {"count": int(len(idx)),
                            "configs": [{"set": label(X[k].astype(int)), "E": float(E[k]),
                                         "gap_pct_of_range": float(100 * (E[k] - E.min()) / span)} for k in idx[:15]]}
        print(f"  alpha={a}: {len(idx)} configs within {NEAR_TOL:.0%} of range")
    results["near_optimal"] = near_out

    # ---------------- C. sensitivity ----------------
    print("C. Sensitivity analysis")
    mc_rng = np.random.default_rng([MASTER_SEED, 999])
    nominal = {a: per_alpha[a]["optimal_set"] for a in ALPHAS}
    incl = {a: np.zeros(n) for a in ALPHAS}
    same = {a: 0 for a in ALPHAS}
    set_counts = {a: {} for a in ALPHAS}
    for d in range(MC_DRAWS):
        Vd = sample_inputs(I, mc_rng)
        Sd, Cd, Rd, Fd, _, _ = build(Vd)
        for a in ALPHAS:
            E, X = all_energies(build_qubo(Sd, Cd, Rd, Fd, a))
            b = X[np.argmin(E)].astype(int)
            incl[a] += b
            lab = label(b)
            same[a] += lab == nominal[a]
            set_counts[a][lab] = set_counts[a].get(lab, 0) + 1
    sens = {}
    for a in ALPHAS:
        top = sorted(set_counts[a].items(), key=lambda kv: -kv[1])[:5]
        sens[str(a)] = {"nominal_optimum": nominal[a], "share_draws_same_optimum": same[a] / MC_DRAWS,
                        "inclusion_frequency": {c: float(incl[a][i] / MC_DRAWS) for i, c in enumerate(CONTROLS)},
                        "most_common_optima": [{"set": s, "share": c / MC_DRAWS} for s, c in top]}
        print(f"  alpha={a}: nominal optimum recurs in {same[a] / MC_DRAWS:.1%} of {MC_DRAWS} draws")
    # one-at-a-time extremes for assumed inputs (alpha = 0.5)
    oat = []
    for k, v in I.items():
        if v["source"] != "assumed" or v["lo"] is None:
            continue
        for side in ["lo", "hi"]:
            Vk = dict(V)
            Vk[k] = v[side]
            Sk, Ck, Rk, Fk, _, _ = build(Vk)
            changes = {}
            for a in ALPHAS:
                E, X = all_energies(build_qubo(Sk, Ck, Rk, Fk, a))
                lab = label(X[np.argmin(E)].astype(int))
                if lab != nominal[a]:
                    changes[str(a)] = lab
            oat.append({"input": k, "side": side, "value": v[side], "nominal": v["value"],
                        "alphas_where_optimum_changes": changes, "note": v["note"]})
    results["sensitivity"] = {"monte_carlo": sens, "one_at_a_time_assumed": oat}
    for o in oat:
        if o["alphas_where_optimum_changes"]:
            print(f"  {o['input']}={o['value']} changes optimum at alpha {list(o['alphas_where_optimum_changes'])}")

    # ---------------- D. scaling ----------------
    print("D. Scaling")
    scale = []
    sc_rng = np.random.default_rng([MASTER_SEED, 7])
    for nn in [4, 6, 8, 10, 12]:
        reps = 1 if nn == 12 else (3 if QUICK else 5)
        for r in range(reps):
            sub = np.sort(sc_rng.choice(n, nn, replace=False)) if nn < 12 else np.arange(12)
            Q = build_qubo(S[sub], C[sub], R[np.ix_(sub, sub)], F[np.ix_(sub, sub)], 0.5)
            E, X = all_energies(Q)
            ev, probs, _, optimizer = run_qaoa(E, nn, 2, sc_rng, restarts=N_RESTARTS)
            m = qaoa_metrics(E, probs, sc_rng, ev)
            m["optimizer_evaluation_count"] = optimizer["evaluation_count"]
            m["optimization_status"] = optimizer["status"]
            m["optimization_runtime_s"] = optimizer["runtime_s"]
            gx, ge = greedy(Q)
            scale.append({"n": nn, "rep": r, "controls": [CONTROLS[i] for i in sub],
                          "approx_ratio": m["approx_ratio"], "random_ratio": m["random_ratio"],
                          "p_opt": m["p_opt"], "p_opt_random": m["p_opt_random"],
                          "p_opt_x_uniform": m["p_opt_x_uniform"],
                          "expected_objective_improvement_from_empty": m["expected_objective_improvement_from_empty"],
                          "top1_objective_improvement_from_empty": m["top1_objective_improvement_from_empty"],
                          "best1024_objective_improvement_from_empty": m["best1024_objective_improvement_from_empty"],
                          "uniform_best1024_expected_improvement_from_empty": m["uniform_best1024_expected_improvement_from_empty"],
                          "optimizer_evaluation_count": optimizer["evaluation_count"],
                          "optimization_status": optimizer["status"],
                          "optimization_runtime_s": optimizer["runtime_s"],
                          "classical_sa_proposal_count": SA_RESTARTS * 3000,
                          "uniform_best1024_is_opt": m["uniform_best1024_is_opt"],
                          "uniform_best1024_p_hit_exact": m["uniform_best1024_p_hit_exact"],
                          "top1_is_opt": m["top1_is_opt"], "best1024_is_opt": m["best_of_1024_is_opt"],
                          "greedy_is_opt": bool(np.isclose(ge, E.min(), atol=1e-9))})
        print(f"  n={nn}: done [{time.time() - t_start:.0f}s]", flush=True)
    results["scaling"] = scale

    # ---------------- E. noise (global depolarizing estimate) ----------------
    print("E. Noise estimate")
    noise = []
    a = 0.5
    Q = build_qubo(S, C, R, F, a)
    E, _ = all_energies(Q)
    n_pairs = int((np.abs(np.triu(Q, 1)) > 1e-12).sum())
    for p in DEPTHS:
        clean = per_alpha[a]["qaoa"][p]
        for eps2 in [0.0, 0.001, 0.005, 0.01]:
            eps1 = eps2 / 10
            n2q = 2 * n_pairs * p                           # each ZZ term = 2 CNOTs (no routing/SWAPs)
            n1q = n * (2 * p + 1)
            fid = (1 - eps2) ** n2q * (1 - eps1) ** n1q
            p_opt = fid * clean["p_opt"] + (1 - fid) * clean["p_opt_random"]
            ratio = fid * clean["approx_ratio"] + (1 - fid) * clean["random_ratio"]
            noise.append({"p": p, "eps_2q": eps2, "cnot_count": n2q, "fidelity": fid,
                          "p_opt": p_opt, "approx_ratio": ratio})
    results["noise"] = {"model": "global depolarizing: rho = f*rho_ideal + (1-f)*I/2^n; "
                                 "f = (1-e2)^(#CNOT) (1-e1)^(#1q); all-to-all connectivity assumed",
                        "alpha": a, "zz_terms": n_pairs, "rows": noise}

    results["runtime_s"] = time.time() - t_start
    results["metadata"] = environment_metadata(results["settings"])
    json.dump(results, open(RESULTS_DIR / "results.json", "w"), indent=2)
    make_figures(results)
    write_summary(results, I, raw)
    print(f"Done in {results['runtime_s']:.0f}s")


# ============================================================================
def make_figures(res):
    RESULTS_FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    A = [float(a) for a in res["main"]]
    # fig2: what QAOA's single most likely answer actually is, vs the optimum (p=3, every seed)
    fig, ax = plt.subplots(1, 2, figsize=(12.5, 4.6))
    g3 = lambda e: e["qaoa"]["3"] if "3" in e["qaoa"] else e["qaoa"][3]
    for yi, a in enumerate(A):
        e = res["main"][str(a)]
        runs = g3(e)["runs"]
        jit = np.linspace(-0.18, 0.18, len(runs))
        for r, dj in zip(runs, jit):
            hit = r["top1_gap_pct_range"] < 1e-9
            ax[0].plot(r["top1_prob"], yi + dj, "o", ms=7, color="#1b7837" if hit else "#d95f02")
            ax[0].plot(r["p_opt"], yi + dj, "s", ms=6, mfc="none", mec="#1b7837", mew=1.5)
            ax[1].plot(max(r["top1_gap_pct_range"], 1e-3), yi + dj, "o", ms=7,
                       color="#1b7837" if hit else "#d95f02")
        tops = [r["top1_set"] for r in runs]
        summ = ", ".join(f"{t} {tops.count(t)}/{len(tops)}" for t in sorted(set(tops), key=lambda t: -tops.count(t)))
        ax[1].text(1.02, yi, f"top-1: {summ}\noptimum: {e['optimal_set']}", transform=ax[1].get_yaxis_transform(),
                   va="center", fontsize=8)
    ax[0].axvline(1 / 4096, color="gray", ls=":", lw=1)
    ax[0].text(1 / 4096, -0.45, " uniform guess = 1/4096", fontsize=8, color="gray", va="bottom")
    ax[0].set_xscale("log")
    ax[0].set_xlabel("probability (log scale)")
    ax[0].set_title("Filled = probability of QAOA's top-1 state\nOpen square = probability of the optimum", fontsize=10)
    ax[1].set_xscale("log")
    ax[1].set_xlabel("energy gap of top-1 above optimum, % of energy range (log; 0 plotted at 0.001)")
    ax[1].set_title("Orange = top-1 is not the optimum; green = top-1 is the optimum", fontsize=10)
    for x in ax:
        x.set_yticks(range(len(A)))
        x.set_yticklabels([f"α={a}" for a in A])
        x.grid(ls=":", alpha=0.5)
    fig.suptitle("QAOA p=3, 5 seeds per α: its single most likely answer vs the exact optimum", fontsize=11)
    plt.tight_layout()
    plt.savefig(RESULTS_FIGURES_DIR / "fig2_optimal_sets.png", dpi=200, bbox_inches="tight")
    plt.close()

    # fig3: QAOA quality vs depth with seed error bars and random baselines
    fig, ax = plt.subplots(1, 2, figsize=(12, 4.5))
    cmap = plt.get_cmap("viridis")
    for k, a in enumerate(A):
        q = res["main"][str(a)]["qaoa"]
        P = sorted(int(p) for p in q)
        g = lambda p, key: q[p][key] if p in q else q[str(p)][key]
        ax[0].errorbar(P, [g(p, "approx_ratio") for p in P], yerr=[g(p, "approx_ratio_sd") for p in P],
                       marker="o", capsize=3, color=cmap(k / len(A)), label=f"α={a}")
        ax[0].axhline(g(P[0], "random_ratio"), color=cmap(k / len(A)), ls=":", lw=1)
        ax[1].errorbar(P, [g(p, "p_opt") for p in P], yerr=[g(p, "p_opt_sd") for p in P],
                       marker="o", capsize=3, color=cmap(k / len(A)), label=f"α={a}")
    ax[0].set_title("Range-normalized score (legacy midterm metric)")
    ax[1].set_title("P(optimum)  (random guess ≈ 1/4096)")
    for x in ax:
        x.set_xlabel("QAOA depth p")
        x.set_xticks(DEPTHS)
        x.grid(ls=":", alpha=0.6)
    ax[1].legend(fontsize=9)
    plt.tight_layout()
    plt.savefig(RESULTS_FIGURES_DIR / "fig3_qaoa_depth.png", dpi=200)
    plt.close()

    # fig4: sensitivity inclusion frequencies
    mc = res["sensitivity"]["monte_carlo"]
    M = np.array([[mc[str(a)]["inclusion_frequency"][c] for c in CONTROLS] for a in A])
    fig, ax = plt.subplots(figsize=(11, 3.8))
    im = ax.imshow(M, cmap="Greens", vmin=0, vmax=1, aspect="auto")
    for i in range(M.shape[0]):
        for j in range(M.shape[1]):
            ax.text(j, i, f"{M[i, j]:.2f}", ha="center", va="center", fontsize=8,
                    color="white" if M[i, j] > 0.6 else "black")
    ax.set_xticks(range(len(CONTROLS)))
    ax.set_xticklabels(CONTROLS)
    ax.set_yticks(range(len(A)))
    ax.set_yticklabels([f"α={a}" for a in A])
    ax.set_title(f"How often each control is in the optimum across {res['settings']['mc_draws']} "
                 "random draws of all uncertain inputs")
    plt.colorbar(im, ax=ax, fraction=0.025)
    plt.tight_layout()
    plt.savefig(RESULTS_FIGURES_DIR / "fig4_sensitivity.png", dpi=200)
    plt.close()

    # fig5: noise
    rows = res["noise"]["rows"]
    fig, ax = plt.subplots(figsize=(6.5, 4.2))
    for p in DEPTHS:
        r = [x for x in rows if x["p"] == p]
        ax.plot([x["eps_2q"] * 100 for x in r], [x["p_opt"] for x in r], marker="o", label=f"p={p}")
    ax.axhline(1 / 4096, color="gray", ls=":", label="random guess")
    ax.set_xlabel("two-qubit gate error (%)")
    ax.set_ylabel("P(optimum)")
    ax.set_title("Estimated effect of hardware noise (α=0.5)")
    ax.legend()
    ax.grid(ls=":", alpha=0.6)
    plt.tight_layout()
    plt.savefig(RESULTS_FIGURES_DIR / "fig5_noise.png", dpi=200)
    plt.close()


def write_summary(res, I, raw):
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    def seed_interval(q, key):
        summary = q[key + "_seed_summary"]
        low, high = summary["bootstrap_95ci"]
        return f"{summary['mean']:.5g} ± {summary['sd']:.3g} [{low:.5g}, {high:.5g}]"

    L = ["# Results summary (auto-generated by 05_run_experiment.py)", ""]
    L.append(f"LANL measured: {res['settings']['lanl_measured']}. Seeds per setting: {res['settings']['seeds']}, "
             f"COBYLA restarts: {res['settings']['restarts']}, shots: {res['settings']['shots']}.")
    L += ["", "## Optimum and baselines", "",
          "| α | Exact optimum | Greedy | SA success | QAOA p=3 range-normalized score (random) | P(opt) p=3 (× 1/4096) | Top-1 p=3 | Best of 1024 p=3 | Uniform best of 1024 (exact P) |",
          "|---|---|---|---|---|---|---|---|---|"]
    for a, e in res["main"].items():
        q = e["qaoa"].get(3, e["qaoa"].get("3"))
        L.append(f"| {a} | {e['optimal_set']} | {'optimal' if e['greedy_is_opt'] else 'missed by %.4f' % e['greedy_gap']} "
                 f"| {e['sa_success_rate']:.0%} | {q['approx_ratio']:.3f} ({q['random_ratio']:.3f}) "
                 f"| {q['p_opt']:.4f} ({q['p_opt_x_uniform']:.0f}×) | {q['top1_hits']}/{res['settings']['seeds']} | {q['best1024_hits']}/{res['settings']['seeds']} "
                 f"| {q['uniform_best1024_hits']}/{res['settings']['seeds']} ({q['uniform_best1024_p_hit_exact']:.3f}) |")
    L += ["", "## QAOA top-1 at p=3, every seed", "", "| α | seed | top-1 set | P(top-1) | gap of top-1 (% of range) | P(opt) | best-of-1024 gap | uniform best-of-1024 gap |", "|---|---|---|---|---|---|---|---|"]
    for a, e in res["main"].items():
        q = e["qaoa"].get(3, e["qaoa"].get("3"))
        for si, r in enumerate(q["runs"]):
            L.append(f"| {a} | {si} | {r['top1_set']} | {r['top1_prob']:.4f} | {r['top1_gap_pct_range']:.3f} | {r['p_opt']:.4f} "
                     f"| {r['best1024_gap_pct_range']:.3f} | {r['uniform_best1024_gap_pct_range']:.3f} |")
    L += ["", "## Objective improvements and seed variation (p=3)", "",
          "Improvements are relative to the empty configuration. Top-1 ties use the mean objective improvement across all maximum-probability states; the smallest state index is only the display representative. "
          "The uniform best-of-1,024 result is computed from its exact expected energy over independent uniform draws, not a single Monte Carlo sample. Seed entries are mean ± sample SD [bootstrap 95% CI].", "",
          "| α | Expected improvement | Top-1 improvement | QAOA best of 1,024 | Uniform expected best-of-1,024 improvement | P(sample optimum) | P(improve empty) |",
          "|---|---|---|---|---|---|---|"]
    for a, e in res["main"].items():
        q = e["qaoa"].get(3, e["qaoa"].get("3"))
        L.append(f"| {a} | {seed_interval(q, 'expected_objective_improvement_from_empty')} "
                 f"| {seed_interval(q, 'top1_objective_improvement_from_empty')} "
                 f"| {seed_interval(q, 'best1024_objective_improvement_from_empty')} "
                 f"| {q['uniform_best1024_expected_improvement_from_empty']:.6g} "
                 f"| {seed_interval(q, 'probability_sampling_optimum')} "
                 f"| {seed_interval(q, 'probability_improving_on_empty')} |")
    L += ["", "## QAOA by depth (mean ± sd over seeds)", "", "| α | p | range-normalized score | P(opt) (× 1/4096) | near-opt mass (uniform) | top-1 | best of 1024 | uniform best of 1024 |", "|---|---|---|---|---|---|---|---|"]
    for a, e in res["main"].items():
        for p, q in e["qaoa"].items():
            L.append(f"| {a} | {p} | {q['approx_ratio']:.3f} ± {q['approx_ratio_sd']:.3f} | {q['p_opt']:.4f} ± {q['p_opt_sd']:.4f} ({q['p_opt_x_uniform']:.0f}×) "
                     f"| {q['near_opt_mass']:.3f} ({q['near_opt_mass_random']:.4f}) | {q['top1_hits']}/{res['settings']['seeds']} | {q['best1024_hits']}/{res['settings']['seeds']} "
                     f"| {q['uniform_best1024_hits']}/{res['settings']['seeds']} |")
    L += ["", "## Near-optimal configurations", "", "Definition used everywhere: E <= E_min + 0.01 × (E_max − E_min), i.e. within 1% of the energy range above the optimum. Gaps below are also % of the energy range.", ""]
    for a, v in res["near_optimal"].items():
        L.append(f"- α={a}: {v['count']} configs. Best few: " +
                 "; ".join(f"{c['set']} (+{c['gap_pct_of_range']:.2f}%)" for c in v["configs"][:4]))
    L += ["", "## Sensitivity", ""]
    for a, v in res["sensitivity"]["monte_carlo"].items():
        L.append(f"- α={a}: nominal optimum ({v['nominal_optimum']}) recurs in {v['share_draws_same_optimum']:.0%} of draws. "
                 "Most common: " + "; ".join(f"{m['set']} {m['share']:.0%}" for m in v["most_common_optima"][:3]))
    ch = [o for o in res["sensitivity"]["one_at_a_time_assumed"] if o["alphas_where_optimum_changes"]]
    L += ["", "Assumed inputs that change the optimum when pushed to an extreme (others do not):", ""]
    L += [f"- {o['input']} = {o['value']} (nominal {o['nominal']}): α {', '.join(o['alphas_where_optimum_changes'])}" for o in ch] or ["- none"]
    L += ["", "## Scaling (α=0.5, p=2)", "", "Each n uses different random subsets of the 12 controls, so each row is a different problem, not the same problem made larger.", "",
          "| n | mean ratio (random) | mean P(opt) (uniform 1/2^n) | P(opt) ÷ uniform | top-1 hits | best-of-1024 hits | uniform best-of-1024 hits (exact P) | greedy hits |", "|---|---|---|---|---|---|---|---|"]
    for nn in sorted(set(s["n"] for s in res["scaling"])):
        r = [s for s in res["scaling"] if s["n"] == nn]
        L.append(f"| {nn} | {np.mean([x['approx_ratio'] for x in r]):.3f} ({np.mean([x['random_ratio'] for x in r]):.3f}) "
                 f"| {np.mean([x['p_opt'] for x in r]):.4f} ({np.mean([x['p_opt_random'] for x in r]):.4f}) | {np.mean([x['p_opt_x_uniform'] for x in r]):.1f}× "
                 f"| {sum(x['top1_is_opt'] for x in r)}/{len(r)} | {sum(x['best1024_is_opt'] for x in r)}/{len(r)} "
                 f"| {sum(x['uniform_best1024_is_opt'] for x in r)}/{len(r)} ({np.mean([x['uniform_best1024_p_hit_exact'] for x in r]):.3f}) | {sum(x['greedy_is_opt'] for x in r)}/{len(r)} |")
    L += ["", "## Noise estimate (α=0.5)", "", "| p | 2q error | CNOTs | fidelity | P(opt) |", "|---|---|---|---|---|"]
    for r in res["noise"]["rows"]:
        L.append(f"| {r['p']} | {r['eps_2q']:.3f} | {r['cnot_count']} | {r['fidelity']:.3f} | {r['p_opt']:.4f} |")
    open(RESULTS_DIR / "summary.md", "w").write("\n".join(L) + "\n")


if __name__ == "__main__":
    if "--figures-only" in sys.argv:
        make_figures(json.load(open(RESULTS_DIR / "results.json")))
    else:
        main()
