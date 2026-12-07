"""
01_honeypot_params.py
Measure security-control effectiveness against automated SSH credential guessing
using the SSH Honeypot Botnet Dataset (Boiko & Niiakyi, Zenodo 19731615, CC BY 4.0).

What this script MEASURES (directly from the logs):
  RL  Rate limiting      : share of login attempts that a per-IP cap would block
  IP  IP reputation      : share of login attempts from IPs already seen on an earlier day
  PW  Password policy    : share of guessed passwords that a policy would reject
  plus pairwise overlaps (attempts blocked by BOTH controls) -> redundancy terms

What it does NOT measure: MFA, CAPTCHA, hardware tokens, device checks, user friction.
The honeypot has no legitimate users and no second factor.

Output: outputs/honeypot_params.json
"""
import json, re, os
import numpy as np
import pandas as pd
from project_paths import OUTPUT_DIR

DATA = "data/ssh_honeypot_dataset.csv"
OUT = OUTPUT_DIR / "honeypot_params.json"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Primary settings (sensitivity grid reported below)
RL_K, RL_WINDOW = 5, "1h"        # block an IP's attempt if it already made >= K attempts in WINDOW
PW_MIN_LEN, PW_MIN_CLASSES = 12, 3


def wilson(k, n, z=1.96):
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (float(c - h), float(c + h))


def rate_limit_mask(df, k, window):
    """True where the attempt is the (k+1)-th or later from the same IP inside `window`."""
    out = np.zeros(len(df), dtype=bool)
    w = pd.Timedelta(window)
    for _, g in df.groupby("ip", sort=False):
        t = g["t"].values
        # number of earlier attempts from this IP within the window
        left = np.searchsorted(t, t - w.to_timedelta64(), side="left")
        prior = np.arange(len(t)) - left
        out[g.index.values] = prior >= k
    return out


def char_classes(p):
    return sum(bool(re.search(r, p)) for r in [r"[a-z]", r"[A-Z]", r"[0-9]", r"[^A-Za-z0-9]"])


def main():
    d = pd.read_csv(DATA, low_memory=False)
    d["t"] = pd.to_datetime(d["timestamp"], format="ISO8601")
    d = d.sort_values("t").reset_index(drop=True)

    logins = d[d.event_type == "SSH login"].copy().reset_index(drop=True)
    logins["password"] = logins["message"].str.extract(r"password: (.*)$")[0].fillna("")
    logins["username"] = logins["message"].str.extract(r"username: (.*?), password")[0].fillna("")
    n = len(logins)

    # --- RL: per-IP sliding-window cap on login attempts --------------------------
    rl = rate_limit_mask(logins, RL_K, RL_WINDOW)

    # --- IP: online blocklist = IPs observed (any event) on an earlier UTC day ----
    d["day"] = d["t"].dt.floor("D")
    first_day = d.groupby("ip")["day"].min()
    logins["day"] = logins["t"].dt.floor("D")
    ip = (logins["ip"].map(first_day) < logins["day"]).values

    # --- PW: guesses a policy-compliant password could never equal ----------------
    compliant = logins["password"].apply(
        lambda p: len(p) >= PW_MIN_LEN and char_classes(p) >= PW_MIN_CLASSES)
    pw = ~compliant.values

    masks = {"RL": rl, "IP": ip, "PW": pw}
    block = {k: float(v.mean()) for k, v in masks.items()}
    ci = {k: wilson(int(v.sum()), n) for k, v in masks.items()}
    overlap = {}
    keys = list(masks)
    for i in range(len(keys)):
        for j in range(i + 1, len(keys)):
            a, b = keys[i], keys[j]
            overlap[f"{a}-{b}"] = float((masks[a] & masks[b]).mean())
    union_all = float((rl | ip | pw).mean())

    # --- sensitivity of RL to its settings ----------------------------------------
    rl_grid = {}
    for k in [3, 5, 10]:
        for w in ["10min", "1h", "24h"]:
            rl_grid[f"k={k},window={w}"] = float(rate_limit_mask(logins, k, w).mean())

    per_ip = logins.groupby("ip").size().sort_values(ascending=False)
    pw_counts = logins["password"].value_counts()

    result = {
        "source": "SSH Honeypot Botnet Dataset v2, Zenodo record 19731615 (CC BY 4.0)",
        "url": "https://zenodo.org/records/19731615",
        "attack_class": "automated credential guessing (bots)",
        "descriptives": {
            "events_total": int(len(d)),
            "event_counts": {k: int(v) for k, v in d.event_type.value_counts().items()},
            "first_event_utc": str(d.t.min()), "last_event_utc": str(d.t.max()),
            "login_attempts": int(n),
            "unique_ips_all_events": int(d.ip.nunique()),
            "unique_ips_login": int(logins.ip.nunique()),
            "unique_credential_pairs": int(logins[["username", "password"]].drop_duplicates().shape[0]),
            "top10_ip_share_of_logins": float(per_ip.head(10).sum() / n),
            "top10_passwords": {k: int(v) for k, v in pw_counts.head(10).items()},
            "share_root_username": float((logins.username == "root").mean()),
        },
        "settings": {"rate_limit": {"k": RL_K, "window": RL_WINDOW},
                     "ip_reputation": "IP seen on an earlier UTC day (online, no look-ahead)",
                     "password_policy": {"min_length": PW_MIN_LEN, "min_char_classes": PW_MIN_CLASSES}},
        "block_rate": block,
        "block_rate_95ci_wilson": ci,
        "pairwise_both_block_rate": overlap,
        "union_block_rate_RL_IP_PW": union_all,
        "rate_limit_sensitivity": rl_grid,
        "caveats": [
            "Credentials are attacker guesses against a honeypot, not real user passwords.",
            "A single honeypot sensor; attack mix may differ for other services.",
            "IP reputation here is learned from this sensor only; commercial feeds differ.",
            "Password-policy benefit assumes real accounts comply with the policy.",
        ],
    }
    with open(OUT, "w") as f:
        json.dump(result, f, indent=2)

    print(f"Login attempts: {n:,}  ({result['descriptives']['first_event_utc'][:10]} to "
          f"{result['descriptives']['last_event_utc'][:10]})")
    for k in keys:
        print(f"  {k} block rate = {block[k]:.3f}  95% CI [{ci[k][0]:.3f}, {ci[k][1]:.3f}]")
    for k, v in overlap.items():
        print(f"  both {k}: {v:.3f}")
    print(f"  union RL|IP|PW: {union_all:.3f}")
    print("  RL sensitivity:", {k: round(v, 3) for k, v in rl_grid.items()})
    print(f"Saved {OUT}")


if __name__ == "__main__":
    main()
