"""
07a_trace_measured.py  -  provenance audit (review item 11)

Picks 10 "measured" inputs at random (fixed seed 2026) from outputs/inputs_table.csv and
recomputes each one from the RAW data with independent code (polars, written from the
stated definitions, not copied from 01/02). Reports: value in inputs_table.csv, value in the
JSON written by 01/02, independent recomputation, and whether they agree to 1e-4.

Usage: python3 07a_trace_measured.py
Output: outputs/provenance_trace.md, outputs/provenance_trace.json
"""
import csv, json, zipfile
import numpy as np
import pandas as pd
import polars as pl
from project_paths import OUTPUT_DIR

rows = [x for x in csv.DictReader(open(OUTPUT_DIR / "inputs_table.csv")) if x["source"] == "measured"]
rng = np.random.default_rng(2026)
pick = [rows[i] for i in sorted(rng.choice(len(rows), 10, replace=False))]
names = [r["input"] for r in pick]
print("Picked:", names)
hp_json = json.load(open(OUTPUT_DIR / "honeypot_params.json"))
rba_json = json.load(open(OUTPUT_DIR / "rba_params.json"))


def json_value(name):
    if name.startswith("hp_"):
        k = name[3:]
        src = hp_json["pairwise_both_block_rate"] if "-" in k else hp_json["block_rate"]
        return src[k], "honeypot_params.json:" + ("pairwise_both_block_rate" if "-" in k else "block_rate") + f"[{k}]"
    kind, k = name.split("_", 2)[1], name.split("_", 2)[2]
    if kind == "catch":
        sec = "pair_both_catch_on_ato" if "-" in k else "catch_rate_on_ato"
    else:
        sec = "pair_both_challenge_on_legit" if "-" in k else "challenge_rate_on_legit"
    return rba_json[sec][k], f"rba_params.json:{sec}[{k}]"


indep = {}
# ---------------- honeypot, independent ----------------
if any(n.startswith("hp_") for n in names):
    d = pl.read_csv("data/ssh_honeypot_dataset.csv", infer_schema_length=0)
    d = d.with_columns(pl.col("timestamp").str.to_datetime(time_zone="UTC", strict=False).alias("t"))
    d = d.with_row_index("row").sort(["t", "row"])
    first_day = d.group_by("ip").agg(pl.col("t").min().dt.truncate("1d").alias("first_day"))
    lg = d.filter(pl.col("event_type") == "SSH login").join(first_day, on="ip", how="left")
    lg = lg.with_columns(
        pl.col("message").str.extract(r"password: (.*)$", 1).fill_null("").alias("pw"),
        (pl.col("first_day") < pl.col("t").dt.truncate("1d")).alias("IP"))
    # RL: this attempt had >= 5 earlier attempts from the same IP in the trailing hour
    lg = lg.sort(["ip", "t", "row"]).with_columns(pl.lit(1).alias("one"))
    lg = lg.with_columns(pl.int_range(pl.len()).over("ip").alias("pos"))
    tt = lg["t"].dt.epoch("ms").to_numpy()
    ipc = lg["ip"].to_numpy()
    pos = lg["pos"].to_numpy()
    rl = np.zeros(len(lg), dtype=bool)
    start = 0
    for i in range(1, len(lg) + 1):
        if i == len(lg) or ipc[i] != ipc[start]:
            t = tt[start:i]
            left = np.searchsorted(t, t - 3_600_000, side="left")
            rl[start:i] = (np.arange(i - start) - left) >= 5
            start = i
    lg = lg.with_columns(pl.Series("RL", rl))
    pwv = lg["pw"].to_list()
    def ok(p):
        cls = sum([any(c.islower() and c.isascii() for c in p), any(c.isupper() and c.isascii() for c in p),
                   any(c.isdigit() and c.isascii() for c in p), any(not (c.isascii() and c.isalnum()) for c in p)])
        return len(p) >= 12 and cls >= 3
    lg = lg.with_columns(pl.Series("PW", [not ok(p) for p in pwv]))
    for n in names:
        if n.startswith("hp_"):
            parts = n[3:].split("-")
            m = lg.select(pl.all_horizontal([pl.col(c) for c in parts]).mean()).item()
            indep[n] = float(m)

# ---------------- RBA, independent ----------------
if any(n.startswith("rba_") for n in names):
    z = zipfile.ZipFile("data/rba-dataset.zip")
    nm = [x for x in z.namelist() if x.endswith(".csv")][0]
    cols = ["Login Timestamp", "User ID", "Country", "ASN", "User Agent String", "Login Successful",
            "Is Attack IP", "Is Account Takeover"]
    frames = []
    for ch in pd.read_csv(z.open(nm), usecols=cols, chunksize=3_000_000, dtype={"Country": "string",
                                                                                  "User Agent String": "string"}):
        frames.append(pl.DataFrame({
            "t": pd.to_datetime(ch["Login Timestamp"]).astype("int64").values // 1_000_000,
            "uid": ch["User ID"].astype("int64").values,
            "cty": pd.util.hash_pandas_object(ch["Country"].fillna("?"), index=False).values,
            "asn": ch["ASN"].fillna(-1).astype("int64").values,
            "ua": pd.util.hash_pandas_object(ch["User Agent String"].fillna(""), index=False).values,
            "ok": ch["Login Successful"].astype(bool).values,
            "IP": ch["Is Attack IP"].astype(bool).values,
            "ato": ch["Is Account Takeover"].astype(bool).values}))
    df = pl.concat(frames).with_row_index("row").sort(["uid", "t", "row"])
    del frames
    df = df.with_columns(
        (pl.int_range(pl.len()).over("uid") == 0).alias("first"),
        (pl.int_range(pl.len()).over(["uid", "ua"]) == 0).alias("DV"),
        (pl.int_range(pl.len()).over(["uid", "cty"]) == 0).alias("GF"),
        (pl.int_range(pl.len()).over(["uid", "asn"]) == 0).alias("AN"),
        (~pl.col("ok")).cast(pl.Int64).alias("fail"))
    # RL: >= 5 failed logins on this account among EARLIER rows within the trailing 60 min
    df = df.with_columns(pl.col("fail").cum_sum().over("uid").alias("cf"))
    uid = df["uid"].to_numpy(); t = df["t"].to_numpy(); cf = df["cf"].to_numpy(); fl = df["fail"].to_numpy()
    # global key keeps users apart (t span < 1e11 ms)
    rank = np.concatenate([[0], np.cumsum(uid[1:] != uid[:-1])]).astype(np.int64)
    key = rank * np.int64(10 ** 11) + (t - t.min())
    left = np.searchsorted(key, key - 3_600_000, side="left")
    cf_before_self = cf - fl                                  # failures strictly before this row (same user)
    cf_before_left = np.where(left > 0, cf[np.maximum(left - 1, 0)], 0)
    same_user_left = (left > 0) & (rank[np.maximum(left - 1, 0)] == rank)
    prior = cf_before_self - np.where(same_user_left, cf_before_left, 0)
    df = df.with_columns(pl.Series("RL", prior >= 5))
    df = df.with_columns((pl.col("DV") | pl.col("GF") | pl.col("AN") | pl.col("IP")).alias("SA"))
    ato = df.filter(pl.col("ato"))
    legit = df.filter(pl.col("ok") & ~pl.col("ato") & ~pl.col("first"))
    for n in names:
        if n.startswith("rba_"):
            kind, k = n.split("_", 2)[1], n.split("_", 2)[2]
            parts = k.split("-")
            src = ato if kind == "catch" else legit
            indep[n] = float(src.select(pl.all_horizontal([pl.col(c) for c in parts]).mean()).item())

out = []
L = ["| input | inputs_table.csv | JSON written by 01/02 | independent recomputation (07a) | match (1e-4) |", "|---|---|---|---|---|"]
for r in pick:
    n = r["input"]
    jv, where = json_value(n)
    iv = indep[n]
    ok = abs(float(r["value"]) - jv) < 1e-4 and abs(jv - iv) < 1e-4
    out.append({"input": n, "table": float(r["value"]), "json": jv, "json_path": where, "independent": iv, "match": ok})
    L.append(f"| {n} | {float(r['value']):.5f} | {jv:.5f} (`{where}`) | {iv:.5f} | {'yes' if ok else 'NO'} |")
    print(f"{n:18s} table {float(r['value']):.5f}  json {jv:.5f}  indep {iv:.5f}  {'OK' if ok else 'MISMATCH'}")
open(OUTPUT_DIR / "provenance_trace.md", "w").write("\n".join(L) + "\n")
json.dump(out, open(OUTPUT_DIR / "provenance_trace.json", "w"), indent=2)
print(f"Saved {OUTPUT_DIR / 'provenance_trace.md'}")
