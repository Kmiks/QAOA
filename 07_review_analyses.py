"""
07_review_analyses.py  -  analyses added after external review

  A  Pareto frontier of coverage vs. seconds per login over all 2^12 = 4,096 configurations,
     with the exact optimum at each alpha marked, and what alpha means in seconds.
  B  One-at-a-time sensitivity of the hardware key (HT): how far its S (block rate) and its
     C (seconds per login) must move before the optimum changes, at each alpha.
  C  "Is Attack IP" circularity: rerun the optimum with the IP-reputation catch rate replaced
     by non-circular lower bounds (see 02b_attack_ip_check.py).

Usage: python3 07_review_analyses.py
Output: outputs/review_analyses.json, figures/fig6_pareto.png
"""
import json
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from model import CONTROLS, load_inputs, values, build, build_qubo, all_energies, T_REF
from project_paths import OUTPUT_DIR, FIGURES_DIR

ALPHAS = [0.2, 0.35, 0.5, 0.65, 0.8]
I, raw = load_inputs()
V = values(I)
S, C, R, F, _, _ = build(V)
n = len(CONTROLS)
HT = CONTROLS.index("HT")
out = {}


def label(b):
    s = [CONTROLS[i] for i in range(len(b)) if b[i]]
    return ", ".join(s) if s else "(empty)"


def optimum(S, C, R, F, a):
    E, X = all_energies(build_qubo(S, C, R, F, a))
    return label(X[np.argmin(E)].astype(int))


nominal = {a: optimum(S, C, R, F, a) for a in ALPHAS}
print("Nominal optima:", nominal)

# ---------------------------------------------------------------- A. Pareto
z = np.arange(2 ** n)
X = ((z[:, None] >> np.arange(n)) & 1).astype(float)
Ru, Fu = np.triu(R, 1), np.triu(F, 1)
cov = X @ S - np.einsum("ki,ij,kj->k", X, Ru, X)          # second-order coverage estimate
sec = T_REF * (X @ C + np.einsum("ki,ij,kj->k", X, Fu, X))  # seconds added per legit login
order = np.lexsort((-cov, sec))                             # by seconds asc, then coverage desc
front, best = [], -np.inf
for k in order:
    if cov[k] > best + 1e-12:
        front.append(int(k)); best = cov[k]
front_set = set(front)
opt_idx = {}
for a in ALPHAS:
    E = -a * cov + (1 - a) * sec / T_REF
    opt_idx[a] = int(np.argmin(E))
pareto = {"n_configs": int(2 ** n), "n_frontier": len(front),
          "coverage_max": float(cov.max()), "coverage_min": float(cov.min()),
          "configs_with_coverage_gt_1": int((cov > 1 + 1e-9).sum()),
          "frontier": [{"set": label(X[k].astype(int)), "coverage": float(cov[k]), "seconds": float(sec[k])} for k in front],
          "alpha": {}}
for a in ALPHAS:
    k = opt_idx[a]
    price = T_REF * a / (1 - a)   # seconds per login the objective will pay for +1.0 coverage
    pareto["alpha"][str(a)] = {"optimum": label(X[k].astype(int)), "matches_qubo_optimum": label(X[k].astype(int)) == nominal[a],
                               "on_frontier": k in front_set, "coverage": float(cov[k]), "seconds": float(sec[k]),
                               "seconds_per_coverage_point": price / 100}
out["pareto"] = pareto
print(f"A. Pareto: {len(front)} of {2 ** n} configurations are on the frontier; coverage range "
      f"[{cov.min():.3f}, {cov.max():.3f}], {pareto['configs_with_coverage_gt_1']} configs have second-order coverage > 1")
for a in ALPHAS:
    p = pareto["alpha"][str(a)]
    print(f"   alpha={a}: optimum {p['optimum']} (on frontier: {p['on_frontier']}, same as QUBO: {p['matches_qubo_optimum']}), "
          f"coverage {p['coverage']:.3f}, {p['seconds']:.2f} s/login, pays up to {p['seconds_per_coverage_point']:.2f} s per +1 point")
for f in pareto["frontier"]:
    print(f"   frontier: {f['seconds']:7.2f} s  coverage {f['coverage']:.3f}  {f['set']}")

neg = int((cov < 0).sum())
pareto["configs_with_negative_coverage"] = neg
fig, ax = plt.subplots(figsize=(10, 6))
vis = cov >= 0
ax.scatter(sec[vis], cov[vis], s=5, color="#bbbbbb", label=f"configurations ({neg} with coverage < 0 not shown)")
fx = [sec[k] for k in front]; fy = [cov[k] for k in front]
ax.step(fx, fy, where="post", color="#2166ac", lw=1.5, label=f"Pareto frontier ({len(front)} configurations)")
ax.plot(fx, fy, "o", ms=4, color="#2166ac")
lines = []
for i, k in enumerate(front, 1):
    if k not in opt_idx.values():   # starred points are labelled by name instead
        dx, dy = (6, -12) if sec[k] > 7.5 else (-9, 3)
        ax.annotate(str(i), (sec[k], cov[k]), xytext=(dx, dy), textcoords="offset points", fontsize=7.5, color="#2166ac")
    lines.append(f"{i:>2}. {label(X[k].astype(int))}: {sec[k]:.2f} s, {cov[k]:.3f}")
ax.text(0.015, 0.98, "Frontier (seconds, coverage)\n" + "\n".join(lines), transform=ax.transAxes, va="top",
        fontsize=7.5, family="monospace", bbox=dict(facecolor="white", edgecolor="#cccccc", alpha=0.95))
done = {}
for a in ALPHAS:
    done.setdefault(opt_idx[a], []).append(a)
offs = [(25, -40), (-130, 8), (30, -45)]
for j, (k, als) in enumerate(done.items()):
    ax.plot(sec[k], cov[k], "*", ms=16, color="#d95f02", mec="black", zorder=5)
    ax.annotate(f"{front.index(k) + 1}. {label(X[k].astype(int))}  (α = {', '.join(str(a) for a in als)})", (sec[k], cov[k]),
                xytext=offs[j % 3], textcoords="offset points", fontsize=9, fontweight="bold",
                bbox=dict(facecolor="white", edgecolor="#999999", alpha=0.95, pad=2), zorder=6,
                arrowprops=dict(arrowstyle="-", color="gray"))
ax.set_xscale("symlog", linthresh=1)
ax.set_xlim(-0.1, 400)
ax.set_ylim(-0.03, 1.08)
ax.set_xlabel("seconds added per legitimate login (symlog scale: linear below 1 s)")
ax.set_ylabel("coverage = ΣS − ΣR (second-order estimate)")
ax.set_title("Every configuration: coverage vs. login time. Stars = exact optimum at each α")
ax.grid(ls=":", alpha=0.5)
ax.legend(loc="lower right", fontsize=9)
plt.tight_layout()
plt.savefig(FIGURES_DIR / "fig6_pareto.png", dpi=200)
plt.close()

# ---------------------------------------------------------------- A2. truncation check
# Second-order coverage can go negative for large sets (true union is in [max S_i, 1]).
# Compare with an independence-based union per attack class (no truncation, but assumes
# independence instead of the measured pairwise overlaps).
_, _, _, _, pA, pB = build(V)
w = V["w_auto"]
PA = np.array([pA[c] for c in CONTROLS]); PB = np.array([pB[c] for c in CONTROLS])
cov_ind = w * (1 - np.prod(1 - X * PA, axis=1)) + (1 - w) * (1 - np.prod(1 - X * PB, axis=1))
trunc = {}
for a in ALPHAS:
    k2 = int(np.argmin(-a * cov_ind + (1 - a) * sec / T_REF))
    trunc[str(a)] = {"qubo_optimum": nominal[a], "independence_union_optimum": label(X[k2].astype(int)),
                     "same": label(X[k2].astype(int)) == nominal[a]}
    print(f"   truncation check alpha={a}: QUBO {nominal[a]} | independence-union objective {label(X[k2].astype(int))}")
out["truncation_check"] = trunc
print(f"   configurations with second-order coverage < 0: {neg}")

# ---------------------------------------------------------------- B. hardware key one-at-a-time
def scan(param_values, make):
    """Return, per alpha, the first value (in scan order) where the optimum differs from nominal."""
    res = {}
    for a in ALPHAS:
        res[str(a)] = None
        for v in param_values:
            Sx, Cx, Rx, Fx = make(v)
            o = optimum(Sx, Cx, Rx, Fx, a)
            if o != nominal[a]:
                res[str(a)] = {"value": float(v), "new_optimum": o}
                break
    return res


ht_S0, ht_C0, t0 = float(S[HT]), float(C[HT]), float(V["t_u2f"])
# (1) S_HT alone, everything else fixed (direct coefficient change)
def mk_S(v):
    Sx = S.copy(); Sx[HT] = v; return Sx, C, R, F
# (2) C_HT alone expressed as seconds per login
def mk_C(v):
    Cx = C.copy(); Cx[HT] = v / T_REF; return S, Cx, R, F
# (3) input-level: HT block rate input 'ht' (also moves R terms that involve HT)
def mk_in(v):
    Vx = dict(V); Vx["ht"] = v; Sx, Cx, Rx, Fx, _, _ = build(Vx); return Sx, Cx, Rx, Fx
grid_S = np.round(np.arange(1.0, -0.0001, -0.001), 3)
grid_sec_up = np.round(np.arange(t0, 300.0001, 0.05), 2)
grid_sec_dn = np.round(np.arange(t0, -0.0001, -0.05), 2)
ht = {"nominal": {"S": ht_S0, "C": ht_C0, "seconds": t0},
      "S_down_direct": scan(grid_S, mk_S),
      "S_down_input_level": scan(grid_S, mk_in),
      "seconds_up": scan(grid_sec_up, mk_C),
      "seconds_down": scan(grid_sec_dn, mk_C)}
out["ht_one_at_a_time"] = ht
print(f"B. HT one-at-a-time (nominal S={ht_S0:.3f}, {t0:.1f} s/login, C={ht_C0:.4f})")
for k in ["S_down_direct", "S_down_input_level", "seconds_up", "seconds_down"]:
    for a, r in ht[k].items():
        print(f"   {k:20s} alpha={a}: " + ("no change over scanned range" if r is None else
              f"optimum changes at {r['value']} -> {r['new_optimum']}"))

# ---------------------------------------------------------------- C. attack-IP circularity
chk = json.load(open(OUTPUT_DIR / "attack_ip_check.json"))
n_ato = chk["ato_logins"]
alts = {"published_flag": V["rba_catch_IP"],
        "flagged_and_ip_seen_before_in_non_ato_row": chk["ato_flagged_ip_seen_before_non_ato"] / n_ato,
        "zero": 0.0}
ipres = {}
for nm, val in alts.items():
    Vx = dict(V)
    sc = val / V["rba_catch_IP"] if V["rba_catch_IP"] > 0 else 0
    Vx["rba_catch_IP"] = val
    for k in list(Vx):
        if k.startswith("rba_catch_") and "-" in k and "IP" in k[len("rba_catch_"):].split("-"):
            Vx[k] = V[k] * sc
    Sx, Cx, Rx, Fx, _, _ = build(Vx)
    ipres[nm] = {"rba_catch_IP": float(val), "S_IP": float(Sx[CONTROLS.index("IP")]),
                 "optima": {str(a): optimum(Sx, Cx, Rx, Fx, a) for a in ALPHAS}}
    print(f"C. IP catch rate {val:.3f} ({nm}): S_IP={ipres[nm]['S_IP']:.3f}, optima {ipres[nm]['optima']}")
out["attack_ip_sensitivity"] = ipres

# ---------------------------------------------------------------- D. session-timeout cost scan
lanl_path = OUTPUT_DIR / "lanl_params.json"
lanl = json.load(open(lanl_path)) if lanl_path.exists() else {}
ub = lanl.get("st_extra_reauth_per_login_upper_bound")
top = max(2.0, 1.5 * ub) if ub else 2.0
grid = sorted(set(np.round(np.concatenate([np.linspace(0, 0.2, 21), np.linspace(0.2, top, 60)]), 4)))
st_scan = {}
for a in ALPHAS:
    first = None
    for g in grid:
        Vx = dict(V); Vx["st_reauth"] = float(g)
        Sx, Cx, Rx, Fx, _, _ = build(Vx)
        o = optimum(Sx, Cx, Rx, Fx, a)
        if o != nominal[a]:
            first = (float(g), o)            # keep the largest value at which it still differs
    st_scan[str(a)] = None if first is None else {"last_value_with_different_optimum": first[0],
                                                   "optimum_there": first[1]}
out["st_scan"] = {"grid_max": float(top), "lanl_upper_bound": ub, "nominal": V["st_reauth"],
                  "by_alpha": st_scan}
print(f"D. ST re-auth cost scanned 0..{top:.2f} (nominal {V['st_reauth']}, LANL upper bound {ub})")
for a, r in st_scan.items():
    print(f"   alpha={a}: " + ("optimum identical at every value" if r is None else
          f"optimum differs from nominal up to {r['last_value_with_different_optimum']} -> {r['optimum_there']}"))
json.dump(out, open(OUTPUT_DIR / "review_analyses.json", "w"), indent=2)
print(f"Saved {OUTPUT_DIR / 'review_analyses.json'}, {FIGURES_DIR / 'fig6_pareto.png'}")
