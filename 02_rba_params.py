"""
02_rba_params.py
Measure risk-signal detection vs. user friction using the Login Data Set for
Risk-Based Authentication (Wiefling et al., Zenodo 6782156, CC BY 4.0).

IMPORTANT: feature values in this dataset are synthetic ("plausible but totally
artificial"). The authors state per-user categorical statistics were preserved,
so per-user novelty signals (new device / new country / new ASN) are meaningful
for modelling, but results must be described as measured on SYNTHETIC data.

For each risk check we compute, on the same login events:
  catch rate   = share of account-takeover (ATO) logins the check would flag
  challenge rate = share of legitimate successful logins the check would flag
and the pairwise overlaps (flagged by both), which become the redundancy (R)
and joint-friction (F) inputs of the QUBO.

Checks (definitions are ours, stated explicitly):
  DV  Device verification : user agent string never seen before for this user
  GF  Geo-fencing         : country never seen before for this user
  IP  IP reputation       : 'Is Attack IP' flag (IP present in known attacker list)
  SA  Step-up auth        : any of {new UA, new country, new ASN, attack IP}
  AN  New-network check   : ASN (network provider) never seen before for this user
  RL  Account rate limit  : >= RL_K failed attempts on this account in last RL_WINDOW

Usage:
  python3 02_rba_params.py                       # full file data/rba-dataset.zip
  python3 02_rba_params.py data/rba_sample.csv   # quick test on a sample
Output: outputs/rba_params.json
"""
import sys, os, json, zipfile, hashlib
import numpy as np
import pandas as pd
from project_paths import OUTPUT_DIR

OUT = OUTPUT_DIR / "rba_params.json"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
RL_K, RL_WINDOW_MS = 5, 60 * 60 * 1000  # 5 failures within 1 hour

USECOLS = ["Login Timestamp", "User ID", "Country", "ASN", "User Agent String",
           "Login Successful", "Is Attack IP", "Is Account Takeover"]


def wilson(k, n, z=1.96):
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (float(c - h), float(c + h))


def open_csv(path):
    if path.endswith(".zip"):
        z = zipfile.ZipFile(path)
        name = [n for n in z.namelist() if n.endswith(".csv")][0]
        return z.open(name)
    return open(path, "rb")


def load(path):
    parts = []
    reader = pd.read_csv(open_csv(path), usecols=USECOLS, chunksize=2_000_000,
                         dtype={"Country": "category", "User Agent String": "string"})
    for i, ch in enumerate(reader):
        out = pd.DataFrame({
            "ts": pd.to_datetime(ch["Login Timestamp"]).astype("int64") // 1_000_000,  # ms
            "uid": ch["User ID"].astype("int64"),
            "country": ch["Country"].astype("string").fillna("?"),
            "asn": ch["ASN"].fillna(-1).astype("int64"),
            # 64-bit hash of the UA string keeps memory small
            "ua": pd.util.hash_pandas_object(ch["User Agent String"].fillna(""), index=False).values,
            "ok": ch["Login Successful"].astype(bool),
            "atk": ch["Is Attack IP"].astype(bool),
            "ato": ch["Is Account Takeover"].astype(bool),
        })
        out["country"] = out["country"].astype("category")
        parts.append(out)
        print(f"  read chunk {i + 1} ({sum(len(p) for p in parts):,} rows)", flush=True)
    df = pd.concat(parts, ignore_index=True)
    df["country"] = df["country"].astype("category").cat.codes.astype("int32")
    return df


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "data/rba-dataset.zip"
    print(f"Loading {path} ...")
    df = load(path)
    df = df.sort_values(["uid", "ts"], kind="mergesort")
    df = df.reset_index(drop=True)
    n = len(df)

    # Novelty signals: first time this user is seen with this value (no look-ahead)
    df["first_login"] = ~df.duplicated(["uid"])
    df["new_ua"] = ~df.duplicated(["uid", "ua"])
    df["new_country"] = ~df.duplicated(["uid", "country"])
    df["new_asn"] = ~df.duplicated(["uid", "asn"])

    # Account-level rate limit: failures on this account within the trailing window
    uid_rank = pd.factorize(df["uid"])[0].astype(np.int64)
    t0 = df["ts"].min()
    key = uid_rank * np.int64(10**11) + (df["ts"].values - t0)
    fails = (~df["ok"]).astype(np.int64).values
    cumf = np.concatenate([[0], np.cumsum(fails)])
    left = np.searchsorted(key, key - RL_WINDOW_MS, side="left")
    prior_fails = cumf[np.arange(n)] - cumf[left]  # failures strictly before this row in window
    df["rl"] = prior_fails >= RL_K

    df["DV"] = df["new_ua"]
    df["GF"] = df["new_country"]
    df["IP"] = df["atk"]
    df["AN"] = df["new_asn"]
    df["RL"] = df["rl"]
    df["SA"] = df["new_ua"] | df["new_country"] | df["new_asn"] | df["atk"]
    checks = ["DV", "GF", "AN", "IP", "SA", "RL"]

    ato = df[df["ato"]]
    # Legitimate = successful, not ATO; exclude each user's first-ever login (enrolment)
    legit = df[df["ok"] & ~df["ato"] & ~df["first_login"]]
    legit_incl_first = df[df["ok"] & ~df["ato"]]

    res = {
        "source": "Login Data Set for Risk-Based Authentication, Zenodo record 6782156 (CC BY 4.0)",
        "url": "https://zenodo.org/records/6782156",
        "data_nature": "SYNTHETIC feature values derived from real login behaviour; not real user records",
        "attack_class": "account takeover (labelled by the service's incident response team)",
        "descriptives": {
            "rows": int(n), "users": int(df["uid"].nunique()),
            "successful_logins": int(df["ok"].sum()),
            "ato_logins": int(len(ato)), "ato_users": int(ato["uid"].nunique()),
            "attack_ip_logins": int(df["atk"].sum()),
            "legit_logins_used": int(len(legit)),
            "share_ato_that_are_first_login": float(ato["first_login"].mean()) if len(ato) else None,
            "share_ato_successful": float(ato["ok"].mean()) if len(ato) else None,
        },
        "definitions": {
            "DV": "user agent string never seen before for this user",
            "GF": "country never seen before for this user",
            "AN": "ASN never seen before for this user",
            "IP": "Is Attack IP flag",
            "SA": "any of new UA, new country, new ASN, attack IP",
            "RL": f">= {RL_K} failed attempts on this account in the previous {RL_WINDOW_MS // 60000} min",
            "legit_population": "successful, non-ATO logins, excluding each user's first-ever login",
        },
        "catch_rate_on_ato": {}, "catch_rate_95ci": {},
        "challenge_rate_on_legit": {}, "challenge_rate_on_legit_incl_first_login": {},
        "pair_both_catch_on_ato": {}, "pair_both_challenge_on_legit": {},
    }
    for c in checks:
        k = int(ato[c].sum())
        res["catch_rate_on_ato"][c] = float(ato[c].mean()) if len(ato) else float("nan")
        res["catch_rate_95ci"][c] = wilson(k, len(ato))
        res["challenge_rate_on_legit"][c] = float(legit[c].mean())
        res["challenge_rate_on_legit_incl_first_login"][c] = float(legit_incl_first[c].mean())
    for i in range(len(checks)):
        for j in range(i + 1, len(checks)):
            a, b = checks[i], checks[j]
            res["pair_both_catch_on_ato"][f"{a}-{b}"] = float((ato[a] & ato[b]).mean()) if len(ato) else float("nan")
            res["pair_both_challenge_on_legit"][f"{a}-{b}"] = float((legit[a] & legit[b]).mean())

    with open(OUT, "w") as f:
        json.dump(res, f, indent=2)

    d = res["descriptives"]
    print(f"\nRows {d['rows']:,} | users {d['users']:,} | ATO logins {d['ato_logins']} "
          f"({d['ato_users']} users) | legit logins used {d['legit_logins_used']:,}")
    print(f"{'check':<5}{'catch ATO':>11}{'95% CI':>18}{'challenge legit':>17}")
    for c in checks:
        lo, hi = res["catch_rate_95ci"][c]
        print(f"{c:<5}{res['catch_rate_on_ato'][c]:>11.3f}   [{lo:.3f}, {hi:.3f}]"
              f"{res['challenge_rate_on_legit'][c]:>17.4f}")
    print(f"Saved {OUT}")


if __name__ == "__main__":
    main()
