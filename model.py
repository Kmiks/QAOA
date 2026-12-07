"""
model.py  -  turns measured / literature / assumed inputs into QUBO parameters.

Every scalar input carries a provenance tag:
  measured   : computed by 01/02/03 scripts from the datasets
  literature : taken from a published study (citation + URL stored)
  assumed    : modelling choice with no data; varied in the sensitivity analysis
  logical    : follows from the definition (e.g. password policy cannot stop
               an attacker who already holds the correct password)

Units
  S_i  expected share of attacks blocked, weighted over two attack classes
       A = automated credential guessing (honeypot), B = account takeover (RBA)
  C_i  expected seconds added per legitimate login, divided by T_REF seconds
  R_ij second-order inclusion-exclusion correction: share of attacks blocked by
       BOTH i and j (so coverage ~= sum S_i - sum R_ij)
  F_ij extra burden when i and j challenge the SAME login
"""
import json, os
import numpy as np
from project_paths import OUTPUT_DIR

MODEL_VERSION = "pairwise-baseline-1"

CONTROLS = ["RL", "IP", "PW", "CA", "MFA", "HT", "DV", "GF", "AN", "SA", "EV", "ST"]
NAMES = {
    "RL": "Rate limiting", "IP": "IP reputation", "PW": "Password policy",
    "CA": "CAPTCHA", "MFA": "MFA (TOTP, every login)", "HT": "Hardware key (every login)",
    "DV": "Device verification", "GF": "Geo-fencing (new country)",
    "SA": "Step-up auth (risk-based MFA)", "EV": "Email code (every login)",
    "AN": "New-network (ASN) check", "ST": "Session timeout (15 min)",
}
INTERACTIVE = {"CA", "MFA", "HT", "DV", "GF", "AN", "SA", "EV"}   # add a user step when triggered
ALWAYS_ON = {"CA", "MFA", "HT", "EV"}                       # challenge every login
T_REF = 60.0  # seconds; sets the cost scale (alpha absorbs any rescaling)

REFS = {
    "honeypot": ("Boiko & Niiakyi, SSH Honeypot Botnet Dataset v2 (Zenodo 19731615)",
                 "https://zenodo.org/records/19731615"),
    "rba": ("Wiefling et al., Login Data Set for Risk-Based Authentication (Zenodo 6782156) - synthetic",
            "https://zenodo.org/records/6782156"),
    "lanl": ("Kent, LANL User-Computer Authentication Associations in Time",
             "https://csr.lanl.gov/data/auth/"),
    "google2019": ("Google Security Blog 2019, account hygiene study with NYU/UCSD",
                   "https://security.googleblog.com/2019/05/new-research-how-effective-is-basic.html"),
    "msft2023": ("Meyer et al. 2023, How effective is MFA at deterring cyberattacks? (Microsoft)",
                 "https://www.microsoft.com/en-us/research/publication/how-effective-is-multifactor-authentication-at-deterring-cyberattacks/"),
    "reese2019": ("Reese et al. 2019, A Usability Study of Five 2FA Methods (SOUPS)",
                  "https://par.nsf.gov/servlets/purl/10110669"),
    "searles2023": ("Searles et al. 2023, An Empirical Study & Evaluation of Modern CAPTCHAs (USENIX Sec)",
                    "https://www.usenix.org/publications/loginonline/observing-captchas-%E2%80%9C-wild%E2%80%9D"),
    "wiefling2020": ("Wiefling et al. 2020, More Than Just Good Passwords? RBA usability study",
                     "https://arxiv.org/html/2010.00339v1"),
}


def _inp(value, source, ref=None, lo=None, hi=None, n=None, note=""):
    """lo/hi: uniform range for sensitivity; n: binomial sample size for measured rates."""
    return {"value": value, "source": source, "ref": ref, "lo": lo, "hi": hi, "n": n, "note": note}


def load_inputs(out_dir=None):
    if out_dir is None:
        out_dir = OUTPUT_DIR
    hp = json.load(open(os.path.join(out_dir, "honeypot_params.json")))
    rba = json.load(open(os.path.join(out_dir, "rba_params.json")))
    lanl_path = os.path.join(out_dir, "lanl_params.json")
    lanl = json.load(open(lanl_path)) if os.path.exists(lanl_path) else {"measured": False,
                                                                          "st_extra_reauth_per_login": 0.5}
    n_hp = hp["descriptives"]["login_attempts"]
    n_ato = rba["descriptives"]["ato_logins"]
    n_leg = rba["descriptives"]["legit_logins_used"]
    I = {}
    # ---- measured: honeypot (attack class A) -----------------------------------
    for c in ["RL", "IP", "PW"]:
        I[f"hp_{c}"] = _inp(hp["block_rate"][c], "measured", "honeypot", n=n_hp,
                            note=f"share of {n_hp} bot login attempts blocked")
    for pair, v in hp["pairwise_both_block_rate"].items():
        I[f"hp_{pair}"] = _inp(v, "measured", "honeypot", n=n_hp, note="blocked by both")
    # ---- measured: RBA (attack class B + legit friction) ------------------------
    for c in ["DV", "GF", "AN", "IP", "SA", "RL"]:
        I[f"rba_catch_{c}"] = _inp(rba["catch_rate_on_ato"][c], "measured", "rba", n=n_ato,
                                   note=f"share of {n_ato} ATO logins flagged (synthetic data)")
        I[f"rba_chal_{c}"] = _inp(rba["challenge_rate_on_legit"][c], "measured", "rba", n=n_leg,
                                  note="share of legitimate logins flagged (synthetic data)")
    for pair, v in rba["pair_both_catch_on_ato"].items():
        I[f"rba_catch_{pair}"] = _inp(v, "measured", "rba", n=n_ato, note="ATO flagged by both")
    for pair, v in rba["pair_both_challenge_on_legit"].items():
        I[f"rba_chal_{pair}"] = _inp(v, "measured", "rba", n=n_leg, note="legit flagged by both")
    # ---- LANL -------------------------------------------------------------------
    # ST stays ASSUMED. LANL only supplies an upper bound (see 03_lanl_params.py), which
    # 07_review_analyses.py scans; it is not used as the nominal value or MC range.
    ub = lanl.get("st_extra_reauth_per_login_upper_bound") if lanl.get("measured") else None
    I["st_reauth"] = _inp(0.5, "assumed", None, lo=0.2, hi=2.0,
                          note="extra re-auths per session" + (
                              f"; LANL upper bound {ub:.2f} (scanned in 07)" if ub is not None
                              else " (run 03_lanl_params.py for an upper bound)"))
    # ---- literature -------------------------------------------------------------
    I["mfa_bot"] = _inp(1.00, "literature", "google2019", lo=0.99, hi=1.00,
                        note="on-device prompt blocked 100% of automated bots")
    I["mfa_ato"] = _inp(0.9856, "literature", "msft2023", lo=0.95, hi=0.995,
                        note="MFA risk reduction 98.56% when credentials leaked")
    I["ht"] = _inp(1.00, "literature", "google2019", lo=0.99, hi=1.00,
                   note="security keys: no victims of targeted phishing in study")
    I["captcha_block"] = _inp(0.15, "literature", "searles2023", lo=0.0, hi=0.15,
                              note="bots solve CAPTCHAs with 85-100% accuracy -> blocks <=15%")
    I["email_block"] = _inp(0.73, "literature", "google2019", lo=0.6, hi=0.85,
                            note="secondary-email challenge blocked 73% of automated bots")
    I["t_totp"] = _inp(15.1, "literature", "reese2019", lo=10.7, hi=23.3, note="TOTP median s (IQR range)")
    I["t_u2f"] = _inp(9.1, "literature", "reese2019", lo=4.5, hi=16.3, note="U2F key median s (IQR range)")
    I["t_captcha"] = _inp(3.7, "literature", "searles2023", lo=3.1, hi=26.0,
                          note="click reCAPTCHA median 3.7 s; image types up to 26 s")
    I["t_email"] = _inp(31.02, "literature", "wiefling2020", lo=20.0, hi=48.0,
                        note="median 42 s with email re-auth minus 10.98 s without")
    I["t_password"] = _inp(10.98, "literature", "wiefling2020", lo=8.0, hi=14.0,
                           note="median password-only login time")
    # ---- assumed ----------------------------------------------------------------
    I["w_auto"] = _inp(0.5, "assumed", None, lo=0.3, hi=0.7, note="share of threat that is automated guessing")
    I["dv_auto_flag"] = _inp(1.0, "assumed", None, lo=0.8, hi=1.0, note="bots arrive from an unseen device")
    I["gf_auto_flag"] = _inp(0.5, "assumed", None, lo=0.2, hi=0.8, note="bots arrive from an unseen country")
    I["st_block"] = _inp(0.05, "assumed", None, lo=0.0, hi=0.15, note="timeout vs these attack classes")
    I["an_auto_flag"] = _inp(1.0, "assumed", None, lo=0.8, hi=1.0, note="bots arrive from an unseen network")
    I["pw_cost_s"] = _inp(3.0, "assumed", None, lo=1.0, hi=10.0, note="amortised s/login for stricter policy")
    I["lockout_cost_s"] = _inp(60.0, "assumed", None, lo=30.0, hi=300.0, note="s lost when wrongly blocked")
    I["kappa"] = _inp(0.5, "assumed", None, lo=0.25, hi=1.0, note="extra annoyance from stacked challenges")
    I["rba_catch_RL_floor"] = _inp(0.0, "logical", None, note="")
    I["pw_ato"] = _inp(0.0, "logical", None, note="ATO already has the correct password")
    return I, {"honeypot": hp, "rba": rba, "lanl": lanl}


def _sample_rate(v, rng):
    x = v["value"]
    if v["source"] == "measured" and v["n"]:
        k = x * v["n"]
        return rng.beta(k + 1, v["n"] - k + 1)
    if v["lo"] is not None and v["hi"] is not None and v["hi"] > v["lo"]:
        return rng.uniform(v["lo"], v["hi"])
    return x


def _pairwise_marginal_keys(key):
    for prefix in ("hp_", "rba_catch_", "rba_chal_"):
        if key.startswith(prefix) and "-" in key[len(prefix):]:
            return prefix, key[len(prefix):].split("-")
    return None


def frechet_bounds(p_i, p_j):
    """Return the necessary lower and upper bounds for a Bernoulli joint rate."""
    return max(0.0, p_i + p_j - 1.0), min(p_i, p_j)


def sample_inputs(I, rng):
    """Sample marginals, then pairwise joints clipped to their Fréchet bounds.

    Pairwise feasibility is necessary but does not guarantee that all sampled
    marginals and pairwise joints arise from one global joint distribution.
    """
    J = {}
    pairwise_keys = []
    for key, value in I.items():
        if _pairwise_marginal_keys(key):
            pairwise_keys.append(key)
        else:
            J[key] = _sample_rate(value, rng)

    for key in pairwise_keys:
        J[key] = _sample_rate(I[key], rng)

    for key in pairwise_keys:
        parsed = _pairwise_marginal_keys(key)
        if parsed is None:
            continue
        prefix, (a, b) = parsed
        marginal_a, marginal_b = prefix + a, prefix + b
        if marginal_a not in J or marginal_b not in J:
            continue
        lower, upper = frechet_bounds(J[marginal_a], J[marginal_b])
        J[key] = float(np.clip(J[key], lower, upper))
    return J


def values(I):
    return {k: v["value"] for k, v in I.items()}


def build(V):
    """V: dict name -> value. Returns S, C, R, F (n x n, upper triangle used), pA, pB."""
    n = len(CONTROLS)
    idx = {c: i for i, c in enumerate(CONTROLS)}
    e = V["email_block"]
    pA = {"RL": V["hp_RL"], "IP": V["hp_IP"], "PW": V["hp_PW"], "CA": V["captcha_block"],
          "MFA": V["mfa_bot"], "HT": V["ht"], "DV": V["dv_auto_flag"] * e, "GF": V["gf_auto_flag"] * e,
          "AN": V["an_auto_flag"] * e, "SA": V["dv_auto_flag"] * V["mfa_bot"], "EV": e, "ST": V["st_block"]}
    effB = {"DV": e, "GF": e, "AN": e, "IP": 1.0, "SA": V["mfa_ato"], "RL": 1.0}  # effect once a check fires
    pB = {"RL": V["rba_catch_RL"], "IP": V["rba_catch_IP"], "PW": V["pw_ato"], "CA": V["captcha_block"],
          "MFA": V["mfa_ato"], "HT": V["ht"], "DV": V["rba_catch_DV"] * e, "GF": V["rba_catch_GF"] * e,
          "AN": V["rba_catch_AN"] * e, "SA": V["rba_catch_SA"] * V["mfa_ato"], "EV": e, "ST": V["st_block"]}
    # legit challenge rate q and seconds per challenge t
    q = {"RL": V["rba_chal_RL"], "IP": V["rba_chal_IP"], "PW": 1.0, "CA": 1.0, "MFA": 1.0, "HT": 1.0,
         "DV": V["rba_chal_DV"], "GF": V["rba_chal_GF"], "AN": V["rba_chal_AN"], "SA": V["rba_chal_SA"],
         "EV": 1.0, "ST": V["st_reauth"]}
    t = {"RL": V["lockout_cost_s"], "IP": V["lockout_cost_s"], "PW": V["pw_cost_s"], "CA": V["t_captcha"],
         "MFA": V["t_totp"], "HT": V["t_u2f"], "DV": V["t_email"], "GF": V["t_email"], "AN": V["t_email"],
         "SA": V["t_totp"], "EV": V["t_email"], "ST": V["t_password"]}
    w = V["w_auto"]
    S = np.array([w * pA[c] + (1 - w) * pB[c] for c in CONTROLS])
    C = np.array([q[c] * t[c] / T_REF for c in CONTROLS])

    R = np.zeros((n, n))
    F = np.zeros((n, n))
    for i, a in enumerate(CONTROLS):
        for j in range(i + 1, n):
            b = CONTROLS[j]
            # --- joint block, class A
            kA = f"hp_{a}-{b}" if f"hp_{a}-{b}" in V else f"hp_{b}-{a}"
            jA = V[kA] if kA in V else pA[a] * pA[b]
            # --- joint block, class B
            kB = f"rba_catch_{a}-{b}" if f"rba_catch_{a}-{b}" in V else f"rba_catch_{b}-{a}"
            if kB in V:
                jB = V[kB] * effB[a] * effB[b]
            else:
                jB = pB[a] * pB[b]
            R[i, j] = w * jA + (1 - w) * jB
            # --- joint friction
            if a in INTERACTIVE and b in INTERACTIVE:
                kq = f"rba_chal_{a}-{b}" if f"rba_chal_{a}-{b}" in V else f"rba_chal_{b}-{a}"
                both = V[kq] if kq in V else q[a] * q[b]
                F[i, j] = V["kappa"] * both * (t[a] + t[b]) / T_REF
            if "ST" in (a, b):
                other = b if a == "ST" else a
                if other in ALWAYS_ON:  # every forced re-auth repeats that challenge
                    F[i, j] = V["st_reauth"] * t[other] / T_REF
    return S, C, R, F, pA, pB


def build_qubo(S, C, R, F, alpha):
    """Upper-triangular Q: J(x) = sum_i Q_ii x_i + sum_{i<j} Q_ij x_i x_j  (each pair counted ONCE)."""
    Q = np.triu(alpha * R + (1 - alpha) * F, k=1)
    Q[np.diag_indices_from(Q)] = -alpha * S + (1 - alpha) * C
    return Q


def all_energies(Q):
    n = Q.shape[0]
    z = np.arange(2 ** n)
    X = ((z[:, None] >> np.arange(n)) & 1).astype(float)   # bit i <-> qubit i (Qiskit order)
    return np.einsum("ki,ij,kj->k", X, Q, X), X
