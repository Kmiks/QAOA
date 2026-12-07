"""
02b_attack_ip_check.py
Circularity check for the RBA "Is Attack IP" flag (review item 10).

The 54.6% IP-reputation catch rate in 02_rba_params.py is the share of account-takeover
(ATO) logins whose row has Is Attack IP = True. The dataset documentation defines that
flag only as "IP address was found in known attacker data set" and does not say how that
attacker data set was built. If the list was built (even partly) from the same incidents,
the catch rate is circular. We cannot see the list, so this script tests what the data CAN
show:

  1. Is the flag a fixed property of the IP (same value on every row of that IP)?
     If yes, it is a label applied to the IP, not an observation made at login time.
  2. For each flagged ATO login, had that IP appeared anywhere in the data before
     that login? If most flagged ATO IPs never appeared before, the flag cannot have
     been learned from earlier activity in this data set, so it was either applied
     afterwards (hindsight, possibly from these very incidents) or comes from an
     external list. The data cannot tell which.
  3. Same check for flagged non-ATO rows, as a comparison.

Usage: python3 02b_attack_ip_check.py [data/rba-dataset.zip]
Output: outputs/attack_ip_check.json
"""
import sys, json, zipfile
import numpy as np
import pandas as pd
from project_paths import OUTPUT_DIR

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

path = sys.argv[1] if len(sys.argv) > 1 else "data/rba-dataset.zip"
z = zipfile.ZipFile(path)
name = [n for n in z.namelist() if n.endswith(".csv")][0]
cols = ["Login Timestamp", "IP Address", "Login Successful", "Is Attack IP", "Is Account Takeover"]
parts = []
for ch in pd.read_csv(z.open(name), usecols=cols, chunksize=2_000_000, dtype={"IP Address": "string"}):
    parts.append(pd.DataFrame({
        "ts": pd.to_datetime(ch["Login Timestamp"]).astype("int64") // 1_000_000,
        "ip": pd.util.hash_pandas_object(ch["IP Address"].fillna(""), index=False).values,
        "ok": ch["Login Successful"].astype(bool).values,
        "atk": ch["Is Attack IP"].astype(bool).values,
        "ato": ch["Is Account Takeover"].astype(bool).values,
    }))
df = pd.concat(parts, ignore_index=True)
del parts
df = df.sort_values(["ip", "ts"], kind="mergesort").reset_index(drop=True)

# 1. flag constant per IP?
g = df.groupby("ip")["atk"].agg(["min", "max", "size"])
n_ip = len(g)
mixed = int((g["min"] != g["max"]).sum())
flagged_ips = int(g["max"].sum())

# 2./3. first appearance of each IP; position of each row within its IP
df["rank_in_ip"] = df.groupby("ip").cumcount()
first_ts = df.groupby("ip")["ts"].transform("min")
df["ip_seen_before"] = df["ts"] > first_ts            # an earlier row with this IP exists
# earlier non-ATO row with this IP
non_ato_ts = df["ts"].where(~df["ato"])
df["first_non_ato_ts"] = non_ato_ts.groupby(df["ip"]).transform("min")
df["seen_before_non_ato"] = df["first_non_ato_ts"] < df["ts"]

ato = df[df["ato"]]
ato_f = ato[ato["atk"]]
oth_f = df[~df["ato"] & df["atk"]]
# IPs used in ATOs: how many of their rows are ATO rows?
ato_ips = set(ato["ip"])
rows_of_ato_ips = df[df["ip"].isin(ato_ips)]

res = {
    "rows": int(len(df)), "unique_ips": n_ip,
    "ips_with_mixed_flag": mixed, "flagged_ips": flagged_ips,
    "flagged_row_share": float(df["atk"].mean()),
    "ato_logins": int(len(ato)), "ato_logins_flagged": int(len(ato_f)),
    "ato_flagged_ip_seen_before_any": int(ato_f["ip_seen_before"].sum()),
    "ato_flagged_ip_seen_before_non_ato": int(ato_f["seen_before_non_ato"].sum()),
    "ato_unflagged_ip_seen_before_any": int(ato[~ato["atk"]]["ip_seen_before"].sum()),
    "non_ato_flagged_rows": int(len(oth_f)),
    "non_ato_flagged_ip_seen_before_share": float(oth_f["ip_seen_before"].mean()),
    "ato_ips": len(ato_ips),
    "rows_on_ato_ips": int(len(rows_of_ato_ips)),
    "ato_rows_on_ato_ips": int(rows_of_ato_ips["ato"].sum()),
    "flag_share_failed_logins": float(df.loc[~df["ok"], "atk"].mean()),
    "flag_share_successful_non_ato": float(df.loc[df["ok"] & ~df["ato"], "atk"].mean()),
    "definition_from_docs": "IP address was found in known attacker data set (construction of that set not documented)",
}
for k, v in res.items():
    print(f"{k}: {v}")
json.dump(res, open(OUTPUT_DIR / "attack_ip_check.json", "w"), indent=2)
print(f"Saved {OUTPUT_DIR / 'attack_ip_check.json'}")
