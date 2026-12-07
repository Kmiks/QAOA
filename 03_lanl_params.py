"""
03_lanl_params.py
Measure normal enterprise authentication behaviour from the LANL
"User-Computer Authentication Associations in Time" dataset (Kent, 2014).

Download (requires filling in the form on the site, so it is not automated here):
  https://csr.lanl.gov/data/auth/
One 30-day file is enough, e.g. lanl-auth-dataset-1-00.bz2 (215 MB).
Put it in data/ and run:
  python3 03_lanl_params.py data/lanl-auth-dataset-1-00.bz2

What it MEASURES (successful logins only; no attacks, no MFA in this data):
  * authentications per active user-day                    (login frequency)
  * ST cost UPPER BOUND: extra re-authentications a 15-min idle timeout would force,
    per baseline login (returns after an idle gap of 15 min .. 8 h)
  * DV cost (enterprise cross-check): share of auth events to a computer the
    user had never used before (after a 7-day warm-up)

The model never uses this as the nominal ST cost (see model.py); 07 scans it.
If the file is not available, the experiment uses the clearly-labelled
ASSUMED fallback values in FALLBACK below and says so in the provenance table.

Output: outputs/lanl_params.json
"""
import sys, os, json
import numpy as np
import pandas as pd
from project_paths import OUTPUT_DIR

OUT = OUTPUT_DIR / "lanl_params.json"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
IDLE_TIMEOUT_S = 15 * 60
NEW_SESSION_GAP_S = 8 * 3600
WARMUP_S = 7 * 86400

FALLBACK = {  # used only when the LANL file has not been processed
    "measured": False,
    "st_extra_reauth_per_login": 0.5,
    "dv_new_computer_rate": None,
    "auths_per_user_day_median": None,
    "note": "ASSUMED fallback: LANL file not processed. Run 03_lanl_params.py to replace.",
}


def load(path, max_rows=None):
    parts, total = [], 0
    reader = pd.read_csv(path, header=None, names=["t", "u", "c"], chunksize=5_000_000,
                         compression="infer", dtype={"t": "int64", "u": "string", "c": "string"})
    ucodes, ccodes = {}, {}
    for ch in reader:
        for col, codes in (("u", ucodes), ("c", ccodes)):   # vectorised: only new names hit Python
            for name in pd.unique(ch[col]):
                if name not in codes:
                    codes[name] = len(codes)
        u = ch["u"].map(ucodes).astype("int32")
        c = ch["c"].map(ccodes).astype("int32")
        parts.append(pd.DataFrame({"t": ch["t"].values, "u": u.values, "c": c.values}))
        total += len(ch)
        print(f"  read {total:,} rows", flush=True)
        if max_rows and total >= max_rows:
            break
    return pd.concat(parts, ignore_index=True)


def main():
    if len(sys.argv) < 2 or not os.path.exists(sys.argv[1]):
        print("LANL file not found; writing ASSUMED fallback values.")
        json.dump(FALLBACK, open(OUT, "w"), indent=2)
        return
    max_rows = int(sys.argv[2]) if len(sys.argv) > 2 else None
    df = load(sys.argv[1], max_rows)
    df = df.sort_values(["u", "t"], kind="mergesort")
    df = df.reset_index(drop=True)

    same_user = df["u"].values[1:] == df["u"].values[:-1]
    gap = np.full(len(df), np.inf)
    gap[1:][same_user] = (df["t"].values[1:] - df["t"].values[:-1])[same_user]

    baseline_login = gap > NEW_SESSION_GAP_S                    # start of a work session
    forced = (gap > IDLE_TIMEOUT_S) & (gap <= NEW_SESSION_GAP_S)  # timeout would force re-auth
    st_extra = forced.sum() / max(1, baseline_login.sum())
    span_days = (df["t"].max() - df["t"].min()) / 86400.0
    n_user_days = df.assign(day=df["t"] // 86400).groupby(["u", "day"]).ngroups
    forced_per_user_day = forced.sum() / max(1, n_user_days)

    df["day"] = df["t"] // 86400
    per_user_day = df.groupby(["u", "day"]).size()

    t_first_user = df.groupby("u")["t"].transform("min")
    new_pair = ~df.duplicated(["u", "c"])
    after_warm = (df["t"] - t_first_user) > WARMUP_S
    dv_rate = float(new_pair[after_warm].mean()) if after_warm.any() else None

    res = {
        "measured": True,
        "source": "LANL User-Computer Authentication Associations in Time (Kent 2014)",
        "url": "https://csr.lanl.gov/data/auth/",
        "file": os.path.basename(sys.argv[1]),
        "rows": int(len(df)), "users": int(df["u"].nunique()), "computers": int(df["c"].nunique()),
        "auths_per_user_day_median": float(per_user_day.median()),
        "auths_per_user_day_mean": float(per_user_day.mean()),
        "st_idle_timeout_s": IDLE_TIMEOUT_S,
        "span_days": float(span_days),
        "baseline_logins": int(baseline_login.sum()),
        "forced_reauths": int(forced.sum()),
        "forced_reauths_per_user_day": float(forced_per_user_day),
        # UPPER BOUND, not a point estimate: a 15-min gap between authentication events
        # does not mean the user was idle (they can work without new auth events), and
        # 'users' include non-interactive accounts (median auths/user-day is in the 100s).
        # model.py therefore does NOT use this as the nominal ST cost.
        "st_extra_reauth_per_login_upper_bound": float(st_extra),
        "dv_new_computer_rate": dv_rate,
        "caveats": [
            "Successful authentications only. LANL labels every account U<n>; it does not say which are people, but hundreds of auths per user-day suggest many are automated.",
            "Gap between auth events >= true idle gap, so forced re-auths are an upper bound.",
            "If span_days is small (e.g. a row cap), most users have only their first event as a baseline login, which inflates the per-login ratio.",
            "An 'authentication event' is not the same as an interactive user login.",
        ],
    }
    json.dump(res, open(OUT, "w"), indent=2)
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
