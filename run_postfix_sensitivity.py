"""Run corrected-sampler sensitivity only; does not execute QAOA or overwrite baseline."""

import json
import platform
from importlib import metadata
from pathlib import Path

import numpy as np

from joint_feasibility import check_joint_feasibility
from model import CONTROLS, MODEL_VERSION, build, build_qubo, load_inputs, sample_inputs, values, all_energies


RUN_ID = "postfix-sensitivity-v1"
OUT = Path("experiments") / RUN_ID / "outputs"
OUT.mkdir(parents=True, exist_ok=True)
SEED = 651999
DRAWS = 1000
ALPHAS = [0.2, 0.35, 0.5, 0.65, 0.8]


def main():
    if (OUT / "sensitivity.json").exists():
        raise FileExistsError(f"Refusing to overwrite existing sensitivity output: {OUT / 'sensitivity.json'}")
    inputs, raw = load_inputs()
    nominal = values(inputs)
    nominal_parameters = build(nominal)
    S, C, R, F, _, _ = nominal_parameters
    names = {control: i for i, control in enumerate(CONTROLS)}
    pairwise = {(CONTROLS[i], CONTROLS[j]): float(R[i, j])
                for i in range(len(CONTROLS)) for j in range(i + 1, len(CONTROLS))}
    feasibility = check_joint_feasibility(
        {control: float(S[i]) for control, i in names.items()}, pairwise)

    counts = {alpha: {} for alpha in ALPHAS}
    rng = np.random.default_rng(SEED)
    for _ in range(DRAWS):
        draw = sample_inputs(inputs, rng)
        Sd, Cd, Rd, Fd, _, _ = build(draw)
        for alpha in ALPHAS:
            energies, configurations = all_energies(build_qubo(Sd, Cd, Rd, Fd, alpha))
            label = ", ".join(CONTROLS[i] for i, selected in enumerate(
                configurations[int(np.argmin(energies))]) if selected) or "(empty)"
            counts[alpha][label] = counts[alpha].get(label, 0) + 1

    sensitivity = {}
    for alpha in ALPHAS:
        energies, configurations = all_energies(build_qubo(S, C, R, F, alpha))
        nominal_label = ", ".join(CONTROLS[i] for i, selected in enumerate(
            configurations[int(np.argmin(energies))]) if selected) or "(empty)"
        sensitivity[str(alpha)] = {
            "nominal_optimum": nominal_label,
            "share_draws_same_optimum": counts[alpha].get(nominal_label, 0) / DRAWS,
            "most_common_optima": [
                {"configuration": label, "draws": count, "share": count / DRAWS}
                for label, count in sorted(counts[alpha].items(), key=lambda item: (-item[1], item[0]))[:10]],
        }

    packages = {}
    for name in ("numpy", "scipy", "pandas", "polars", "matplotlib", "qiskit"):
        try:
            packages[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            packages[name] = None
    payload = {
        "experiment_id": RUN_ID,
        "model_version": MODEL_VERSION,
        "sampler_version": "marginals-first-frechet-clipping-v1",
        "sampler": "marginals sampled first; pairwise joints clipped to both Frechet bounds",
        "seed": SEED,
        "draws": DRAWS,
        "alphas": ALPHAS,
        "sensitivity": sensitivity,
        "global_joint_feasibility_diagnostic": feasibility,
        "diagnostic_scope": "12 variables; singleton objectives S and pairwise joint terms R; diagnostic only",
        "execution_environment": {
            "python_version": platform.python_version(),
            "platform": platform.system(),
            "platform_release": platform.release(),
            "machine_architecture": platform.machine(),
            "dependencies": packages,
            "lanl_measured": bool(raw["lanl"].get("measured")),
        },
        "baseline_reference": {
            "path": "outputs/results.json",
            "sensitivity_status": "generated with the unfixed legacy sampler; retained unchanged",
        },
    }
    with open(OUT / "sensitivity.json", "w", encoding="utf-8") as file:
        json.dump(payload, file, indent=2)
    with open(OUT / "metadata.json", "w", encoding="utf-8") as file:
        json.dump({key: value for key, value in payload.items()
                   if key not in ("sensitivity", "global_joint_feasibility_diagnostic")}, file, indent=2)
    print(json.dumps({"path": str(OUT / "sensitivity.json"),
                      "draws": DRAWS,
                      "global_joint_feasibility_diagnostic": feasibility,
                      "nominal_optima": {alpha: value["nominal_optimum"]
                                         for alpha, value in sensitivity.items()}}, indent=2))


if __name__ == "__main__":
    main()
