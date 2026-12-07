"""Derive submission artifacts from saved outputs; does not run optimizers."""

import csv
import importlib.util
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from model import CONTROLS, all_energies, build_qubo


ROOT = Path(__file__).resolve().parent
SUBMISSION_OUT = ROOT / "outputs" / "submission"
SUBMISSION_FIGURES = ROOT / "figures" / "submission"
SUBMISSION_OUT.mkdir(parents=True, exist_ok=True)
SUBMISSION_FIGURES.mkdir(parents=True, exist_ok=True)

with open(ROOT / "outputs" / "parameters.json", encoding="utf-8") as file:
    PARAMETERS = json.load(file)
with open(ROOT / "outputs" / "results.json", encoding="utf-8") as file:
    BASELINE = json.load(file)
with open(ROOT / "experiments" / "postfix-sensitivity-v1" / "outputs" / "sensitivity.json",
          encoding="utf-8") as file:
    SENSITIVITY = json.load(file)

CONTROLS = PARAMETERS["controls"]
N = len(CONTROLS)
X = ((np.arange(2 ** N)[:, None] >> np.arange(N)) & 1).astype(float)
S = np.asarray(PARAMETERS["S"], dtype=float)
C = np.asarray(PARAMETERS["C"], dtype=float)
R = np.asarray(PARAMETERS["R"], dtype=float)
F = np.asarray(PARAMETERS["F"], dtype=float)
PA = np.asarray([PARAMETERS["pA_automated"][c] for c in CONTROLS], dtype=float)
PB = np.asarray([PARAMETERS["pB_account_takeover"][c] for c in CONTROLS], dtype=float)
W_AUTO = float(PARAMETERS["inputs"]["w_auto"]["value"])
ALPHAS = [float(a) for a in BASELINE["settings"]["alphas"]]


def load_experiment_module():
    spec = importlib.util.spec_from_file_location("saved_experiment", ROOT / "05_run_experiment.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


EXPERIMENT = load_experiment_module()


def label(configuration):
    chosen = [CONTROLS[i] for i, bit in enumerate(configuration) if bit]
    return ", ".join(chosen) if chosen else "(empty)"


def tie_indices(energies):
    return np.flatnonzero(np.isclose(energies, energies.min(), atol=1e-9, rtol=0))


def expected_uniform_best(energies, draws):
    unique, counts = np.unique(energies, return_counts=True)
    before = np.concatenate(([0.0], np.cumsum(counts[:-1]) / len(energies)))
    through = np.cumsum(counts) / len(energies)
    return float(np.sum(unique * ((1 - before) ** draws - (1 - through) ** draws)))


def bootstrap_summary(values, seed, n_boot=10000):
    values = np.asarray(values, dtype=float)
    rng = np.random.default_rng(seed)
    bootstrap_means = rng.choice(values, (n_boot, len(values)), replace=True).mean(axis=1)
    return {
        "mean": float(values.mean()),
        "sd": float(values.std(ddof=1)) if len(values) > 1 else 0.0,
        "bootstrap_95ci": [float(x) for x in np.percentile(bootstrap_means, [2.5, 97.5])],
    }


def enumerate_coverage_models():
    original_coverage = X @ S - np.einsum("ki,ij,kj->k", X, np.triu(R, 1), X)
    coverage_auto = 1 - np.prod(1 - X * PA, axis=1)
    coverage_ato = 1 - np.prod(1 - X * PB, axis=1)
    bounded_coverage = W_AUTO * coverage_auto + (1 - W_AUTO) * coverage_ato
    friction_normalized = X @ C + np.einsum("ki,ij,kj->k", X, np.triu(F, 1), X)
    friction_seconds = 60 * friction_normalized
    comparison = []

    for alpha in ALPHAS:
        original_q = build_qubo(S, C, R, F, alpha)
        original_energies, _ = all_energies(original_q)
        original_minima = tie_indices(original_energies)
        bounded_energies = -alpha * bounded_coverage + (1 - alpha) * friction_normalized
        bounded_minima = np.flatnonzero(np.isclose(bounded_energies, bounded_energies.min(),
                                                   atol=1e-9, rtol=0))
        if label(X[original_minima[0]]) != BASELINE["main"][str(alpha)]["optimal_set"]:
            raise ValueError(f"Saved baseline optimum does not match exhaustive QUBO at alpha={alpha}")
        denominator_original = original_energies[0] - original_energies.min()
        denominator_bounded = bounded_energies[0] - bounded_energies.min()
        comparison.append({
            "alpha": alpha,
            "original_qubo": {
                "optimal_configurations": [label(X[i]) for i in original_minima],
                "tie_count": int(len(original_minima)),
                "optimal_energy": float(original_energies.min()),
                "optimal_coverage_estimate": float(original_coverage[original_minima[0]]),
                "optimal_friction_seconds": float(friction_seconds[original_minima[0]]),
            },
            "independence_union": {
                "optimal_configurations": [label(X[i]) for i in bounded_minima],
                "tie_count": int(len(bounded_minima)),
                "optimal_energy": float(bounded_energies.min()),
                "optimal_coverage": float(bounded_coverage[bounded_minima[0]]),
                "optimal_friction_seconds": float(friction_seconds[bounded_minima[0]]),
            },
            "same_optimum": bool(
                {label(X[i]) for i in original_minima} == {label(X[i]) for i in bounded_minima}),
            "original_empty_to_optimum_energy_scale": float(denominator_original),
            "bounded_empty_to_optimum_energy_scale": float(denominator_bounded),
        })

    bounded_pareto = []
    order = np.lexsort((-bounded_coverage, friction_seconds))
    best_cover = -np.inf
    for index in order:
        if bounded_coverage[index] > best_cover + 1e-12:
            bounded_pareto.append(int(index))
            best_cover = bounded_coverage[index]
    return original_coverage, bounded_coverage, friction_seconds, friction_normalized, comparison, bounded_pareto


def derive_saved_metrics(energies_by_alpha):
    csv_path = ROOT / "outputs" / "qaoa_runs.csv"
    with open(csv_path, newline="", encoding="utf-8") as file:
        saved_runs = list(csv.DictReader(file))
    if len(saved_runs) != len(ALPHAS) * len(BASELINE["settings"]["depths"]) * BASELINE["settings"]["seeds"]:
        raise ValueError("Unexpected number of saved QAOA run rows")

    per_run = []
    max_p_opt_error = 0.0
    max_range_score_error = 0.0
    mismatched_top1 = []
    for row in saved_runs:
        alpha, depth = float(row["alpha"]), int(row["p"])
        energy = energies_by_alpha[alpha]
        emin, emax = float(energy.min()), float(energy.max())
        span = emax - emin
        empty_energy = float(energy[0])
        objective_scale = empty_energy - emin
        theta = np.asarray([float(value) for value in row["theta"].split()], dtype=float)
        if len(theta) != 2 * depth:
            raise ValueError(f"Bad saved angle count in QAOA row: alpha={alpha}, p={depth}")
        state = EXPERIMENT.qaoa_state((energy - emin) / span, N, theta[:depth], theta[depth:])
        probabilities = np.abs(state) ** 2
        probabilities /= probabilities.sum()
        opt_mask = np.isclose(energy, emin, atol=1e-9, rtol=0)
        saved_p_opt = float(row["p_opt"])
        max_p_opt_error = max(max_p_opt_error, abs(float(probabilities[opt_mask].sum()) - saved_p_opt))
        top_ties = np.flatnonzero(np.isclose(probabilities, probabilities.max(), rtol=1e-12, atol=1e-15))
        top_improvements = empty_energy - energy[top_ties]
        top_improvement = float(top_improvements.mean())
        top_display = label(X[int(top_ties[0])])
        if top_display != row["top1_set"]:
            mismatched_top1.append({"alpha": alpha, "p": depth, "seed": int(row["seed"]),
                                    "saved_top1": row["top1_set"], "reconstructed_top1": top_display})

        expected_energy = float(row["expected_energy"])
        ratio_from_energy = (emax - expected_energy) / span if span > 1e-12 else None
        if ratio_from_energy is not None:
            max_range_score_error = max(max_range_score_error,
                                        abs(ratio_from_energy - float(row["approx_ratio"])))
        best_gap = float(row["best1024_gap_pct_range"]) * span / 100
        best_energy = emin + best_gap
        range_score = float(row["approx_ratio"])
        per_run.append({
            "alpha": alpha, "p": depth, "seed": int(row["seed"]),
            "raw_expected_energy": expected_energy,
            "absolute_optimality_gap": expected_energy - emin,
            "range_normalized_score": range_score,
            "expected_improvement_from_empty": empty_energy - expected_energy,
            "expected_improvement_fraction_empty_to_optimum":
                (empty_energy - expected_energy) / objective_scale if objective_scale > 1e-12 else None,
            "top1_configuration": row["top1_set"],
            "top1_tie_count_reconstructed": int(len(top_ties)),
            "top1_objective_improvement_from_empty": top_improvement,
            "top1_improvement_fraction_empty_to_optimum":
                top_improvement / objective_scale if objective_scale > 1e-12 else None,
            "best1024_objective_improvement_from_empty": empty_energy - best_energy,
            "best1024_improvement_fraction_empty_to_optimum":
                (empty_energy - best_energy) / objective_scale if objective_scale > 1e-12 else None,
            "probability_sampling_optimum": saved_p_opt,
            "probability_improving_on_empty_reconstructed": float(
                probabilities[energy < empty_energy - 1e-12].sum()),
            "qaoa_p_hit_in_1024_shots": float(1 - (1 - saved_p_opt) ** 1024),
            "uniform_best1024_expected_energy": expected_uniform_best(energy, 1024),
            "uniform_best1024_expected_improvement_from_empty":
                empty_energy - expected_uniform_best(energy, 1024),
        })

    seed_summaries = {}
    p3_rows = [run for run in per_run if run["p"] == 3]
    metric_names = [
        "raw_expected_energy", "absolute_optimality_gap", "range_normalized_score",
        "expected_improvement_from_empty", "expected_improvement_fraction_empty_to_optimum",
        "top1_objective_improvement_from_empty", "top1_improvement_fraction_empty_to_optimum",
        "best1024_objective_improvement_from_empty", "best1024_improvement_fraction_empty_to_optimum",
        "probability_sampling_optimum", "probability_improving_on_empty_reconstructed",
    ]
    for alpha in ALPHAS:
        rows = [run for run in p3_rows if run["alpha"] == alpha]
        seed_summaries[str(alpha)] = {
            metric: bootstrap_summary([row[metric] for row in rows], int(alpha * 10000) + 651)
            for metric in metric_names
        }

    aggregate_errors = []
    for alpha in ALPHAS:
        for depth in BASELINE["settings"]["depths"]:
            runs = [row for row in saved_runs
                    if float(row["alpha"]) == alpha and int(row["p"]) == int(depth)]
            aggregate = BASELINE["main"][str(alpha)]["qaoa"][str(depth)]
            aggregate_errors.extend([
                abs(np.mean([float(row["approx_ratio"]) for row in runs]) - aggregate["approx_ratio"]),
                abs(np.mean([float(row["p_opt"]) for row in runs]) - aggregate["p_opt"]),
            ])
            if sum(row["top1_is_opt"].lower() == "true" for row in runs) != aggregate["top1_hits"]:
                raise ValueError(f"Saved top-1 hit count mismatch at alpha={alpha}, p={depth}")
            if sum(row["best_of_1024_is_opt"].lower() == "true" for row in runs) != aggregate["best1024_hits"]:
                raise ValueError(f"Saved best-of-1,024 hit count mismatch at alpha={alpha}, p={depth}")
    max_aggregate_error = float(max(aggregate_errors))
    if max_aggregate_error > 1e-10 or max_range_score_error > 1e-10:
        raise ValueError("Saved CSV metrics do not reconcile with saved result summaries")

    metrics_data = {
        "source_files": ["outputs/results.json", "outputs/qaoa_runs.csv", "outputs/parameters.json"],
        "baseline_runtime_seconds": float(BASELINE["runtime_s"]),
        "metrics_reconstructed_from_saved_qaoa_angles": True,
        "saved_angles_decimal_places": 6,
        "p_opt_max_abs_difference_vs_saved_csv": max_p_opt_error,
        "range_score_max_abs_difference_vs_saved_energy": max_range_score_error,
        "aggregate_qaoa_csv_vs_results_max_abs_difference": max_aggregate_error,
        "top1_mismatches_after_reconstructing_rounded_angles": mismatched_top1,
        "uniform_best1024_expectation": "exact order-statistic expectation over all 4096 enumerated energies",
        "top1_tie_handling": "mean improvement across all maximum-probability states; smallest state index used for display",
        "post_optimization_samples_per_run": 1024,
        "seed_summaries_p3": seed_summaries,
        "per_run": per_run,
    }
    with open(SUBMISSION_OUT / "metrics_from_saved_baseline.json", "w", encoding="utf-8") as file:
        json.dump(metrics_data, file, indent=2)
    return metrics_data, per_run


def save_coverage_comparison(original, bounded, seconds, comparison, pareto):
    rows_by_cardinality = []
    for count in range(N + 1):
        mask = X.sum(axis=1) == count
        rows_by_cardinality.append({
            "selected_controls": count,
            "original_mean": float(original[mask].mean()),
            "original_min": float(original[mask].min()),
            "original_max": float(original[mask].max()),
            "independence_union_mean": float(bounded[mask].mean()),
            "independence_union_min": float(bounded[mask].min()),
            "independence_union_max": float(bounded[mask].max()),
        })
    payload = {
        "coverage_comparison": comparison,
        "coverage_by_control_count": rows_by_cardinality,
        "configuration_count": int(len(X)),
        "original_negative_coverage_configurations": int((original < 0).sum()),
        "original_coverage_min": float(original.min()),
        "original_coverage_max": float(original.max()),
        "independence_coverage_min": float(bounded.min()),
        "independence_coverage_max": float(bounded.max()),
        "independence_assumptions": [
            "Within each attack class, blocking events from selected controls are mutually independent.",
            "The automated-guessing and account-takeover class probabilities are mixed using the saved w_auto.",
            "The pA and pB control effects are treated as fixed; uncertainty in those effects is not propagated here.",
            "Measured pairwise overlaps in the original model are not used in this alternative.",
        ],
        "independence_union_equation": (
            "w_auto * (1 - product_i(1-pA_i*x_i)) + "
            "(1-w_auto) * (1 - product_i(1-pB_i*x_i))"),
        "scope": "Exhaustive objective comparison only; the independence model is not a QUBO and was not run through QAOA.",
    }
    with open(SUBMISSION_OUT / "coverage_model_comparison.json", "w", encoding="utf-8") as file:
        json.dump(payload, file, indent=2)

    plt.rcParams.update({"font.size": 10, "axes.titlesize": 13, "axes.labelsize": 11,
                         "figure.dpi": 120, "savefig.dpi": 220})
    fig, ax = plt.subplots(figsize=(9.0, 5.8))
    ax.scatter(seconds, bounded, s=12, color="#8da0cb", alpha=0.28, edgecolors="none",
               label="All 4,096 configurations")
    ax.plot([seconds[i] for i in pareto], [bounded[i] for i in pareto],
            color="#1b6ca8", lw=2, marker="o", ms=3, label="Independence-model Pareto frontier")
    color_cycle = plt.get_cmap("viridis")(np.linspace(0.08, 0.92, len(ALPHAS)))
    for color, row in zip(color_cycle, comparison):
        k = next(i for i in range(len(X))
                 if label(X[i]) == row["independence_union"]["optimal_configurations"][0])
        ax.scatter(seconds[k], bounded[k], marker="*", s=190, color=color, edgecolor="black",
                   linewidth=0.5, label=f"α={row['alpha']}: {label(X[k])}", zorder=5)
    ax.set(xlabel="Expected added login time (seconds per login)",
           ylabel="Bounded independence-based attack coverage",
           title="Security coverage versus login friction")
    ax.set_ylim(-0.03, 1.04)
    ax.grid(alpha=0.25)
    ax.legend(fontsize=8, loc="best", frameon=True)
    fig.tight_layout()
    fig.savefig(SUBMISSION_FIGURES / "security_vs_login_friction.png")
    plt.close(fig)

    counts = np.arange(N + 1)
    original_stats = [original[X.sum(axis=1) == k] for k in counts]
    bounded_stats = [bounded[X.sum(axis=1) == k] for k in counts]
    fig, axes = plt.subplots(1, 2, figsize=(12.2, 5.5), gridspec_kw={"width_ratios": [1.35, 1]})
    positions = counts
    axes[0].boxplot(original_stats, positions=positions - 0.17, widths=0.30, manage_ticks=False,
                    showfliers=False, patch_artist=True,
                    boxprops={"facecolor": "#d95f5f", "alpha": 0.7},
                    medianprops={"color": "black"})
    axes[0].boxplot(bounded_stats, positions=positions + 0.17, widths=0.30, manage_ticks=False,
                    showfliers=False, patch_artist=True,
                    boxprops={"facecolor": "#4c9f70", "alpha": 0.7},
                    medianprops={"color": "black"})
    axes[0].axhline(0, color="black", lw=0.8, ls="--")
    axes[0].set(xlabel="Number of selected controls", ylabel="Estimated attack coverage",
                title="Coverage estimates across all configurations", xticks=counts)
    axes[0].set_xticks(counts)
    axes[0].set_xlim(-0.6, N + 0.6)
    axes[0].grid(axis="y", alpha=0.2)
    axes[0].plot([], [], color="#d95f5f", lw=8, alpha=0.7, label="Original pairwise estimate")
    axes[0].plot([], [], color="#4c9f70", lw=8, alpha=0.7, label="Bounded independence union")
    axes[0].legend(fontsize=8)

    axes[1].axis("off")
    table_rows = [["α", "Original QUBO", "Bounded independence"]]
    for row in comparison:
        table_rows.append([f"{row['alpha']:.2f}",
                           row["original_qubo"]["optimal_configurations"][0],
                           row["independence_union"]["optimal_configurations"][0]])
    table = axes[1].table(cellText=table_rows, loc="center", cellLoc="center",
                          colWidths=[0.16, 0.40, 0.44])
    table.auto_set_font_size(False)
    table.set_fontsize(9)
    table.scale(1.0, 1.8)
    axes[1].set_title("Exhaustive optimum by α", pad=20)
    fig.suptitle("Original pairwise versus bounded independence coverage", fontsize=14)
    fig.tight_layout()
    fig.savefig(SUBMISSION_FIGURES / "coverage_formulation_comparison.png")
    plt.close(fig)
    return payload


def save_performance_figures(metrics_data, per_run, comparison):
    p3 = [row for row in per_run if row["p"] == 3]
    fig, axes = plt.subplots(1, 2, figsize=(12.2, 5.2))
    positions = np.arange(len(ALPHAS))
    width = 0.19
    methods = [
        ("QAOA expected", lambda a: np.mean([r["expected_improvement_fraction_empty_to_optimum"]
                                              for r in p3 if r["alpha"] == a]), "#1b6ca8"),
        ("QAOA best/1024", lambda a: np.mean([r["best1024_improvement_fraction_empty_to_optimum"]
                                               for r in p3 if r["alpha"] == a]), "#e07a31"),
        ("Uniform expected best/1024", lambda a: np.mean([
            r["uniform_best1024_expected_improvement_from_empty"] /
            (0 - float(BASELINE["main"][str(a)]["E_opt"]))
            for r in p3 if r["alpha"] == a]), "#8c8c8c"),
    ]
    greedy_values = [-(float(BASELINE["main"][str(a)]["E_opt"]) +
                       float(BASELINE["main"][str(a)]["greedy_gap"])) /
                     (0 - float(BASELINE["main"][str(a)]["E_opt"])) for a in ALPHAS]
    for i, (name, value_fn, color) in enumerate(methods):
        axes[0].bar(positions + (i - 1) * width, [value_fn(a) for a in ALPHAS],
                    width=width, label=name, color=color)
    axes[0].bar(positions + 1.5 * width, greedy_values, width=width,
                label="Greedy objective", color="#3a923a")
    axes[0].set(xticks=positions, xticklabels=[f"{a:.2f}" for a in ALPHAS],
                xlabel="Benefit weight α",
                ylabel="Objective improvement / (empty-to-optimum gap)",
                title="Objective improvement captured")
    axes[0].set_ylim(bottom=min(-0.05, axes[0].get_ylim()[0]), top=1.08)
    axes[0].grid(axis="y", alpha=0.22)
    axes[0].legend(fontsize=8)

    qaoa_hits = [np.mean([r["probability_sampling_optimum"] for r in p3 if r["alpha"] == a])
                 for a in ALPHAS]
    uniform_hits = [float(BASELINE["main"][str(a)]["qaoa"]["3"]["uniform_best1024_p_hit_exact"])
                    for a in ALPHAS]
    sa_success = [float(BASELINE["main"][str(a)]["sa_success_rate"]) for a in ALPHAS]
    greedy_success = [float(BASELINE["main"][str(a)]["greedy_is_opt"]) for a in ALPHAS]
    axes[1].plot(positions, qaoa_hits, marker="o", lw=2, label="QAOA P(optimum) per shot")
    axes[1].plot(positions, uniform_hits, marker="s", lw=2, label="Uniform P(hit in 1,024)")
    axes[1].plot(positions, sa_success, marker="^", lw=2, label="Annealing optimum rate per restart")
    axes[1].plot(positions, greedy_success, marker="D", lw=1.5, label="Greedy exact optimum")
    axes[1].set(xticks=positions, xticklabels=[f"{a:.2f}" for a in ALPHAS],
                xlabel="Benefit weight α", ylabel="Success probability / observed rate",
                title="Optimal-solution success (budgets differ)")
    axes[1].set_ylim(-0.04, 1.05)
    axes[1].grid(alpha=0.22)
    axes[1].legend(fontsize=8)
    fig.suptitle("QAOA and classical baselines: saved 12-control experiment", fontsize=14)
    fig.tight_layout()
    fig.savefig(SUBMISSION_FIGURES / "qaoa_vs_classical.png")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7.8, 5.8))
    colors = plt.get_cmap("viridis")(np.linspace(0.08, 0.92, len(ALPHAS)))
    for color, alpha in zip(colors, ALPHAS):
        rows = [row for row in p3 if row["alpha"] == alpha]
        x = [row["range_normalized_score"] for row in rows]
        y = [row["expected_improvement_fraction_empty_to_optimum"] for row in rows]
        ax.scatter(x, y, color=color, s=34, alpha=0.65)
        ax.scatter(np.mean(x), np.mean(y), color=color, marker="D", s=85,
                   edgecolor="black", linewidth=0.6, label=f"α={alpha:.2f}")
    ax.set(xlabel="Range-normalized score (legacy midterm metric)",
           ylabel="Expected objective improvement / empty-to-optimum gap",
           title="High range scores need not mean much improvement over doing nothing")
    ax.grid(alpha=0.25)
    ax.legend(title="Five saved seeds", fontsize=8)
    fig.tight_layout()
    fig.savefig(SUBMISSION_FIGURES / "range_score_vs_objective_improvement.png")
    plt.close(fig)


def save_sensitivity_figure():
    alpha_values = [float(alpha) for alpha in SENSITIVITY["sensitivity"]]
    shares = [SENSITIVITY["sensitivity"][str(alpha)]["share_draws_same_optimum"]
              for alpha in alpha_values]
    labels = [SENSITIVITY["sensitivity"][str(alpha)]["nominal_optimum"]
              for alpha in alpha_values]
    fig, ax = plt.subplots(figsize=(8.5, 4.8))
    bars = ax.bar([f"{alpha:.2f}" for alpha in alpha_values], shares,
                  color="#5177a5", edgecolor="white", width=0.68)
    for bar, share, optimal_set in zip(bars, shares, labels):
        ax.text(bar.get_x() + bar.get_width() / 2, share + 0.025,
                f"{share:.1%}\n{optimal_set}", ha="center", va="bottom", fontsize=8)
    ax.set(xlabel="Benefit weight α",
           ylabel="Corrected-sampler draws with nominal optimum",
           title="Sensitivity to uncertain inputs (1,000 corrected draws)")
    ax.set_ylim(0, min(1.0, max(shares) + 0.22))
    ax.grid(axis="y", alpha=0.22)
    fig.tight_layout()
    fig.savefig(SUBMISSION_FIGURES / "corrected_sensitivity.png")
    plt.close(fig)


def main():
    original_coverage, bounded_coverage, seconds, friction, comparison, pareto = enumerate_coverage_models()
    energies_by_alpha = {}
    for alpha in ALPHAS:
        energies_by_alpha[alpha] = all_energies(build_qubo(S, C, R, F, alpha))[0]
    metrics_data, per_run = derive_saved_metrics(energies_by_alpha)
    comparison_data = save_coverage_comparison(original_coverage, bounded_coverage, seconds,
                                               comparison, pareto)
    save_performance_figures(metrics_data, per_run, comparison)
    save_sensitivity_figure()
    with open(SUBMISSION_OUT / "corrected_sensitivity.json", "w", encoding="utf-8") as file:
        json.dump(SENSITIVITY, file, indent=2)
    full_config = {
        "run_id": None,
        "recommended_run_id_format": "submission-YYYYMMDD-HHMMSS",
        "quick_mode": False,
        "alphas": ALPHAS,
        "qaoa_depths": BASELINE["settings"]["depths"],
        "qaoa_seeds_per_setting": BASELINE["settings"]["seeds"],
        "cobyla_restarts_per_seed": BASELINE["settings"]["restarts"],
        "cobyla_maxiter": "300 * depth per restart",
        "post_optimization_samples_per_qaoa_run": BASELINE["settings"]["shots"],
        "simulated_annealing_restarts_per_alpha": BASELINE["settings"]["sa_restarts"],
        "annealing_proposals_per_restart": 3000,
        "sensitivity_draws": BASELINE["settings"]["mc_draws"],
        "master_seed": BASELINE["settings"]["master_seed"],
        "model": "Original pairwise QUBO; bounded independence union is comparison-only exhaustive analysis",
        "baseline_core_experiment_runtime_seconds": float(BASELINE["runtime_s"]),
        "full_pipeline_wall_clock_budget_minutes": "At least 30; full prior pipeline runtime not recorded as one measurement",
        "recommended_available_ram_gb": 8,
        "documented_rba_peak_ram_gb": 4,
        "upper_bound_estimates": {
            "main_qaoa_statevector_expectation_evaluations": 450000,
            "scaling_qaoa_statevector_expectation_evaluations": 126000,
            "total_qaoa_statevector_expectation_evaluations": 576000,
            "simulated_annealing_flip_proposals": 750000,
            "post_optimization_samples_main_and_scaling": 98304,
            "sensitivity_configuration_energies": 20480000,
        },
        "datasets": {
            "required": ["data/ssh_honeypot_dataset.csv", "data/rba-dataset.zip"],
            "optional_manual": ["data/lanl-auth-dataset-1-00.bz2"],
        },
        "execution_policy": "Prepared but not launched; use a unique RunId so saved outputs are not overwritten",
    }
    with open(SUBMISSION_OUT / "final_experiment_config.json", "w", encoding="utf-8") as file:
        json.dump(full_config, file, indent=2)
    report_lines = [
        "# Submission readiness report",
        "",
        "All quantities below are derived from saved artifacts; no QAOA optimization, annealing, or full pipeline was rerun.",
        "",
        "## Model comparison by exhaustive enumeration",
        "",
        "| α | Original QUBO optimum | Bounded independence-union optimum | Same? |",
        "|---:|---|---|:---:|",
    ]
    for row in comparison:
        report_lines.append(
            f"| {row['alpha']:.2f} | {', '.join(row['original_qubo']['optimal_configurations'])} "
            f"| {', '.join(row['independence_union']['optimal_configurations'])} "
            f"| {'yes' if row['same_optimum'] else 'no'} |")
    report_lines += [
        "",
        "The independence alternative computes `w_auto * [1 - product(1-pA_i x_i)] + "
        "(1-w_auto) * [1 - product(1-pB_i x_i)]`. It is bounded in [0, 1] but assumes independent control-blocking events within each attack class, treats saved marginal effects as fixed, and discards measured pairwise overlaps. It is an exhaustive mathematical comparator, not a QUBO/QAOA result.",
        "",
        "## Rerun assessment",
        "",
        "- The original saved QAOA, greedy, annealing, scaling, and noise results remain the reference baseline; Phase 1 did not alter their mathematical objective or optimizer.",
        "- The only experiment whose results were invalidated by the Phase 1 sampler fix was the uncertainty sensitivity analysis. Its corrected 1,000-draw result is preserved at `outputs/submission/corrected_sensitivity.json`.",
        "- Improved objective metrics were reconstructed from saved `qaoa_runs.csv`, `results.json`, `parameters.json`, and the saved rounded QAOA angles. The full optimizer does not need to be rerun to prepare these metrics.",
        "- The independence-model comparison requires only 4,096-configuration exhaustive enumeration for each of five α values; this was completed locally.",
        "",
        "## Final full-run configuration and resources",
        "",
        f"The saved baseline configuration is 12 controls, five α values, depths 1–3, five QAOA seeds, ten COBYLA restarts per seed, 1,024 post-optimization samples, 50 simulated-annealing restarts, and 1,000 sensitivity draws. The prior saved run took {BASELINE['runtime_s']:.1f} seconds for `05_run_experiment.py` alone. Dataset preprocessing, review analyses, and the provenance trace add time; RBA processing has a documented peak memory need of about 4 GB. Reserve at least 30 minutes and 8 GB RAM for the complete pipeline on this workspace; actual runtime depends on CPU and data I/O.",
        "",
        "The complete run is not launched as part of this preparation. `run_all.ps1 -RunId <unique-id>` writes to a new `experiments/<id>/` directory and refuses to overwrite an existing run. A final run should be launched only after confirming that the required datasets are present and sufficient time remains.",
        "",
        "## Generated artifacts",
        "",
        "- `outputs/submission/metrics_from_saved_baseline.json`",
        "- `outputs/submission/coverage_model_comparison.json`",
        "- `outputs/submission/corrected_sensitivity.json`",
        "- `outputs/submission/final_experiment_config.json`",
        "- `figures/submission/security_vs_login_friction.png`",
        "- `figures/submission/qaoa_vs_classical.png`",
        "- `figures/submission/range_score_vs_objective_improvement.png`",
        "- `figures/submission/corrected_sensitivity.png`",
        "- `figures/submission/coverage_formulation_comparison.png`",
    ]
    (SUBMISSION_OUT / "final_readiness.md").write_text("\n".join(report_lines) + "\n", encoding="utf-8")
    print(f"Submission artifacts generated under {SUBMISSION_OUT} and {SUBMISSION_FIGURES}")
    print(f"Saved baseline QAOA rows verified: {len(per_run)}; max P(opt) reconstruction delta: "
          f"{metrics_data['p_opt_max_abs_difference_vs_saved_csv']:.3g}")
    print("Independence-model optima:",
          {str(row["alpha"]): row["independence_union"]["optimal_configurations"]
           for row in comparison})


if __name__ == "__main__":
    main()
