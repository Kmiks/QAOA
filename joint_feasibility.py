"""Exact finite-state LP diagnostic for global Bernoulli joint consistency."""

import numpy as np
from scipy.optimize import linprog


def check_joint_feasibility(marginals, pairwise, tolerance=1e-8):
    """Test whether specified singleton/pairwise probabilities have a joint law.

    The LP has one nonnegative probability variable for each binary pattern.
    Pairwise Fréchet checks alone are not sufficient for global feasibility.
    """
    names = list(marginals)
    n = len(names)
    if n == 0:
        raise ValueError("At least one marginal is required")
    index = {name: i for i, name in enumerate(names)}
    pairwise_violations = []
    for (a, b), probability in pairwise.items():
        if a not in index or b not in index or a == b:
            raise ValueError(f"Invalid pairwise marginal ({a!r}, {b!r})")
        lower = max(0.0, marginals[a] + marginals[b] - 1.0)
        upper = min(marginals[a], marginals[b])
        if probability < lower - tolerance or probability > upper + tolerance:
            pairwise_violations.append({"pair": [a, b], "probability": float(probability),
                                        "lower_bound": float(lower), "upper_bound": float(upper)})

    states = np.arange(2 ** n, dtype=np.uint32)
    patterns = ((states[:, None] >> np.arange(n, dtype=np.uint32)) & 1).astype(float)
    rows = [np.ones(len(states))]
    rhs = [1.0]
    for name in names:
        rows.append(patterns[:, index[name]])
        rhs.append(float(marginals[name]))
    for (a, b), probability in pairwise.items():
        rows.append(patterns[:, index[a]] * patterns[:, index[b]])
        rhs.append(float(probability))

    result = linprog(np.zeros(len(states)), A_eq=np.vstack(rows), b_eq=np.asarray(rhs),
                     bounds=(0, None), method="highs")
    return {"feasible": bool(result.success),
            "status": "feasible" if result.success else "globally_infeasible",
            "message": result.message, "states": int(len(states)),
            "pairwise_bounds_pass": not pairwise_violations,
            "pairwise_violations": pairwise_violations}
