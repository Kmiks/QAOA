"""
04_build_parameters.py
Build S, C, R, F from the measured/literature/assumed inputs and write:
  outputs/parameters.json       (S, C, R, F, inputs with provenance)
  outputs/provenance_table.md   (one row per control: where S and C come from)
  outputs/inputs_table.csv      (every scalar input, its value, source and reference)
  figures/fig1_parameters.png
"""
import json, os, csv
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from model import CONTROLS, NAMES, REFS, T_REF, load_inputs, values, build
from project_paths import OUTPUT_DIR, FIGURES_DIR

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
FIGURES_DIR.mkdir(parents=True, exist_ok=True)

# Which kind of evidence drives each control's S and C (for the table and figure)
S_SRC = {"RL": "measured", "IP": "measured", "PW": "measured", "CA": "literature",
         "MFA": "literature", "HT": "literature", "DV": "measured + literature + assumed",
         "GF": "measured + literature + assumed", "AN": "measured + literature + assumed", "SA": "measured + literature + assumed",
         "EV": "literature", "ST": "assumed"}
C_SRC = {"RL": "measured + assumed", "IP": "measured + assumed", "PW": "assumed",
         "CA": "literature", "MFA": "literature", "HT": "literature",
         "DV": "measured + literature", "GF": "measured + literature",
         "AN": "measured + literature", "SA": "measured + literature", "EV": "literature", "ST": None}
S_HOW = {
    "RL": "hp: bot attempts over 5/IP/hour; rba: ATO after >=5 account failures/hour",
    "IP": "hp: IP seen on an earlier day; rba: Is Attack IP flag on ATO logins",
    "PW": "hp: guesses failing len>=12 & 3 classes; ATO: 0 (has the password)",
    "CA": "bots solve 85-100% of CAPTCHAs (Searles 2023)",
    "MFA": "bots 100% (Google 2019); ATO 98.56% (Microsoft 2023)",
    "HT": "security keys 100% (Google 2019)",
    "DV": "rba: ATO on unseen UA x email-challenge efficacy 73% (Google 2019)",
    "GF": "rba: ATO from unseen country x 73%; bots' new-country share assumed",
    "SA": "rba: ATO with any risk signal x MFA efficacy",
    "EV": "email challenge blocked 73% of bots (Google 2019)",
    "AN": "rba: ATO from unseen network (ASN) x 73%; bots assumed from unseen network",
    "ST": "no data for these attack classes; assumed small",
}
C_HOW = {
    "RL": "rba: legit logins after >=5 failures x assumed 60 s lockout",
    "IP": "rba: legit logins from attack IPs x assumed 60 s lockout",
    "PW": "assumed 3 s/login amortised",
    "CA": "3.7 s median click reCAPTCHA (Searles 2023), every login",
    "MFA": "15.1 s median TOTP (Reese 2019), every login",
    "HT": "9.1 s median U2F (Reese 2019), every login",
    "DV": "rba: legit logins on unseen UA x 31 s email re-auth (Wiefling 2020)",
    "GF": "rba: legit logins from unseen country x 31 s",
    "SA": "rba: legit logins with any risk signal x 15.1 s",
    "EV": "31 s email re-auth (Wiefling 2020), every login",
    "AN": "rba: legit logins from unseen network x 31 s",
    "ST": "re-auths forced per session x 10.98 s password login",
}


def main():
    I, raw = load_inputs()
    C_SRC["ST"] = ("assumed; LANL gives an upper bound + literature" if raw["lanl"].get("measured")
                   else "assumed (LANL not run) + literature")
    V = values(I)
    S, C, R, F, pA, pB = build(V)

    json.dump({"controls": CONTROLS, "names": NAMES, "T_REF_s": T_REF,
               "S": S.tolist(), "C": C.tolist(), "R": R.tolist(), "F": F.tolist(),
               "pA_automated": pA, "pB_account_takeover": pB,
               "inputs": I, "refs": REFS}, open(OUTPUT_DIR / "parameters.json", "w"), indent=2)

    with open(OUTPUT_DIR / "inputs_table.csv", "w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["input", "value", "source", "reference", "url", "sensitivity_range", "note"])
        for k, v in I.items():
            ref = REFS.get(v["ref"], ("", ""))
            rng = f"[{v['lo']}, {v['hi']}]" if v["lo"] is not None else ("binomial n=%s" % v["n"] if v["n"] else "")
            wr.writerow([k, round(v["value"], 5), v["source"], ref[0], ref[1], rng, v["note"]])

    lines = ["| Control | S (benefit) | S source | How S was obtained | C (cost) | C source | How C was obtained |",
             "|---|---|---|---|---|---|---|"]
    for i, c in enumerate(CONTROLS):
        lines.append(f"| {NAMES[c]} ({c}) | {S[i]:.3f} | {S_SRC[c]} | {S_HOW[c]} | {C[i]:.3f} | {C_SRC[c]} | {C_HOW[c]} |")
    lines += ["", f"S = w*p_automated + (1-w)*p_takeover with w = {V['w_auto']} (assumed). "
              f"C = expected seconds added per legitimate login / {T_REF:.0f} s.", "",
              "References:"] + [f"- {name}: {url}" for name, url in REFS.values()]
    open(OUTPUT_DIR / "provenance_table.md", "w").write("\n".join(lines) + "\n")

    # ---- figure 1 ---------------------------------------------------------------
    col = {"measured": "#1b7837", "literature": "#2166ac", "assumed": "#b2182b"}
    def color(src):
        if src.startswith("measured"):
            return col["measured"]
        if src.startswith("literature"):
            return col["literature"]
        return col["assumed"]
    x = np.arange(len(CONTROLS))
    fig, ax = plt.subplots(1, 2, figsize=(13, 4.8))
    ax[0].bar(x, S, color=[color(S_SRC[c]) for c in CONTROLS], edgecolor="black")
    ax[0].set_title("Security benefit S (share of attacks blocked)")
    ax[1].bar(x, C, color=[color(C_SRC[c]) for c in CONTROLS], edgecolor="black")
    ax[1].set_title(f"Engagement cost C (seconds per login / {T_REF:.0f} s)")
    for a in ax:
        a.set_xticks(x)
        a.set_xticklabels(CONTROLS, rotation=0)
        a.grid(axis="y", ls=":", alpha=0.6)
    from matplotlib.patches import Patch
    ax[1].legend(handles=[Patch(color=col["measured"], label="driven by dataset measurement"),
                          Patch(color=col["literature"], label="published study"),
                          Patch(color=col["assumed"], label="assumed (no data)")], loc="upper left")
    plt.tight_layout()
    plt.savefig(FIGURES_DIR / "fig1_parameters.png", dpi=200)

    print("Control   S      C     | S source / C source")
    for i, c in enumerate(CONTROLS):
        print(f"{c:<6} {S[i]:6.3f} {C[i]:6.3f}   | {S_SRC[c]} / {C_SRC[c]}")
    nz = (np.abs(R) > 1e-6).sum(), (np.abs(F) > 1e-6).sum()
    print(f"Non-zero pairs: R={nz[0]}, F={nz[1]}")
    print(f"Saved {OUTPUT_DIR / 'parameters.json'}, {OUTPUT_DIR / 'provenance_table.md'}, "
          f"{OUTPUT_DIR / 'inputs_table.csv'}, {FIGURES_DIR / 'fig1_parameters.png'}")


if __name__ == "__main__":
    main()
