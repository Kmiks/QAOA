# Quantum Optimization for Balancing Security Controls and User Engagement — Final Project Pipeline

ICS 651 final project, extending the midterm. Same question, same QUBO form, same comparison of QAOA against classical methods. Every parameter is now either measured from a dataset, taken from a published study, or explicitly labelled as assumed and then stress-tested. Every number below is produced by the scripts and can be regenerated with `run_all.ps1` on Windows or `run_all.sh` on Unix-like systems. The output file each number comes from is named next to it.

Companion files: `presentation_notes.md` (talking points), `CHANGELOG.md` (what changed and why, including the review response).

## How to run

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
New-Item -ItemType Directory -Force data | Out-Null
curl.exe --fail --location --output data/rba-dataset.zip https://zenodo.org/api/records/6782156/files/rba-dataset.zip/content
if ((Get-FileHash data/rba-dataset.zip -Algorithm MD5).Hash -ne 'cc1b1078b3929650e6c08678caffcc57') { throw 'RBA checksum mismatch' }
curl.exe --fail --location --output data/ssh_honeypot_dataset.csv.v2.tar.gz https://zenodo.org/api/records/19731615/files/ssh_honeypot_dataset.csv.v2.tar.gz/content
if ((Get-FileHash data/ssh_honeypot_dataset.csv.v2.tar.gz -Algorithm MD5).Hash -ne 'd1ce5b9a0f9428b90b42d3d20360fd9a') { throw 'Honeypot checksum mismatch' }
tar.exe -xzf data/ssh_honeypot_dataset.csv.v2.tar.gz -C data ssh_honeypot_dataset.csv
.\.venv\Scripts\python.exe validate_environment.py
# The full pipeline (not needed for environment setup):
.\run_all.ps1
```

On Unix-like systems, install the same pinned packages with `python3 -m pip install -r requirements.txt` and run `./run_all.sh`.

The required input files are `data/ssh_honeypot_dataset.csv` and `data/rba-dataset.zip`. The SSH CSV is distributed inside the Zenodo record's `ssh_honeypot_dataset.csv.v2.tar.gz` archive; the archive MD5 is `d1ce5b9a0f9428b90b42d3d20360fd9a`. The RBA ZIP MD5 is `cc1b1078b3929650e6c08678caffcc57`. LANL is optional and requires requesting the dataset through its website; see below.

The local Python environment is checked without running the experiment by:

```powershell
.\.venv\Scripts\python.exe validate_environment.py
```

| Script | What it does | Runtime on 2 CPUs |
|---|---|---|
| `01_honeypot_params.py` | Rate-limit, IP-reputation and password-policy block rates on 4,797 real bot login attempts | 1 s |
| `02_rba_params.py` | Takeover catch rate vs. legitimate-user challenge rate for 6 risk checks on 31,269,264 (synthetic) logins | 100 s, ~4 GB RAM |
| `02b_attack_ip_check.py` | Tests whether the RBA "Is Attack IP" flag can be explained by earlier activity in the data (circularity check) | 70 s |
| `03_lanl_params.py` | Optional upper bound on session-timeout cost from LANL authentication events (manual download; see below) | not timed on a full file |
| `model.py` | Turns all inputs into S, C, R, F with a provenance tag on every number | — |
| `04_build_parameters.py` | `outputs/provenance_table.md`, `outputs/inputs_table.csv`, `figures/fig1_parameters.png` | 1 s |
| `05_run_experiment.py` | Exhaustive / greedy / annealing / QAOA (p = 1..3, 5 seeds × 10 restarts × 1,024 shots), uniform-random baseline, near-optimal analysis, 1,000-draw sensitivity, scaling, noise estimate | 953–970 s |
| `06_qiskit_crosscheck.py` | NumPy simulator vs. Qiskit 2.6.2 probabilities | 2 s |
| `07_review_analyses.py` | Pareto frontier, hardware-key sensitivity, attack-IP rerun, pairwise-truncation check | 24 s |
| `07a_trace_measured.py` | Recomputes 10 random measured inputs from the raw data with independent code | not timed (several minutes) |

Datasets:

- SSH honeypot: https://zenodo.org/records/19731615 (`ssh_honeypot_dataset.csv.v2.tar.gz`; extract `ssh_honeypot_dataset.csv` into `data/`)
- RBA login data: https://zenodo.org/records/6782156 (`rba-dataset.zip`, MD5 `cc1b1078b3929650e6c08678caffcc57`)
- LANL auth: https://csr.lanl.gov/data/auth/. The site asks for your email before downloading, so this step is not automated. Put one 30-day file (e.g. `lanl-auth-dataset-1-00.bz2`) in `data/` and rerun from step 03. The LANL result is used only as an upper bound on the session-timeout cost (see Limitations); the nominal value stays assumed either way.

## What each dataset can and cannot tell us

None of the three datasets contains a full password + MFA chain, so each is used only for what it records.

| Dataset | Nature | Used to measure | Cannot tell us |
|---|---|---|---|
| SSH honeypot | Real attacks on one sensor; the file spans 2025-07-27 to 2025-11-14 | Rate limiting, IP reputation and password-policy effects on bot guessing, and their overlaps | Legitimate users, MFA, friction |
| RBA login data | Synthetic feature values derived from a real Norwegian SSO service | Catch rate on 141 labelled takeover logins vs. challenge rate on 9,911,484 legitimate logins for new-device, new-country, new-network, attack-IP, step-up and account rate-limit checks | MFA/CAPTCHA performance; real (non-synthetic) values |
| LANL auth | Real anonymised enterprise logins | An upper bound on how often a 15-min idle timeout would force re-authentication | Attacks, MFA, true idle time, which accounts are people |
| Published studies | Measurements by Google, Microsoft and academic usability studies | MFA, hardware key, CAPTCHA and email-code effectiveness; seconds per challenge | Your environment |

Of the 69 scalar inputs in `outputs/inputs_table.csv`, 48 are measured, 10 are from the literature, 2 are logical (a password policy cannot stop an attacker who already has the password), and 9 are assumed. A random sample of 10 measured inputs was recomputed from the raw data with independent code and all 10 matched to 1e-4 (`outputs/provenance_trace.md`).

## The model

12 controls: RL rate limiting, IP reputation, PW password policy, CA CAPTCHA, MFA (TOTP every login), HT hardware key (every login), DV device verification, GF geo-fencing (new country), AN new-network (ASN) check, SA step-up auth (MFA only when a risk signal fires), EV email code every login, ST 15-min session timeout.

- **S_i** (dimensionless) = share of attacks blocked = w · p_automated + (1 − w) · p_takeover, w = 0.5 (assumed; varied 0.3–0.7).
- **C_i** = expected seconds added per legitimate login ÷ 60.
- **R_ij** = share of attacks blocked by both i and j (measured where both are in the same dataset, otherwise independence): the second-order inclusion–exclusion correction, coverage ≈ Σ S_i − Σ R_ij.
- **F_ij** = extra burden when i and j challenge the same login, plus the cost of a session timeout repeating an every-login challenge.
- Objective (minimise), each pair counted once: J(x) = −α(Σ S_i x_i − Σ R_ij x_i x_j) + (1 − α)(Σ C_i x_i + Σ F_ij x_i x_j).

### How to read α

S and C have different units, so α is not a percentage of importance. Since C is seconds ÷ 60, the objective accepts a change that adds Δt seconds per login and Δc of coverage exactly when Δt ≤ 60 · α/(1 − α) · Δc. In practice, α sets how many seconds of login time you'll pay for one percentage point of coverage (`outputs/review_analyses.log`):

| α | Seconds per login paid for +1 point of coverage | Exact optimum | Coverage | Seconds per login |
|---|---|---|---|---|
| 0.20 | 0.15 | GF, AN | 0.813 | 3.19 |
| 0.35 | 0.32 | SA | 0.961 | 7.43 |
| 0.50 | 0.60 | HT | 1.000 | 9.10 |
| 0.65 | 1.11 | HT | 1.000 | 9.10 |
| 0.80 | 2.40 | HT | 1.000 | 9.10 |

Figure 6 (`figures/fig6_pareto.png`) plots coverage against seconds per login for all 4,096 configurations. Only 11 are Pareto-optimal (no other configuration has more coverage for less time), and every α optimum is one of them. Changing the 60-second scale would only rescale α. The trade-off curve itself doesn't depend on α.

Key measured values (full list in `outputs/provenance_table.md`):

| Measurement | Value |
|---|---|
| Bot login attempts blocked by a 5-per-IP-per-hour limit | 0.461 [0.447, 0.475] |
| …from IPs already seen on an earlier day | 0.319 [0.306, 0.332] |
| …using passwords a 12-char / 3-class policy would reject | 0.978 [0.973, 0.982] |
| Takeover logins flagged by new-country check / legit logins challenged | 0.823 [0.751, 0.877] / 0.0064 |
| …by new-network (ASN) check / legit challenged | 0.865 [0.799, 0.912] / 0.0905 |
| …by new-device check / legit challenged | 0.801 [0.728, 0.859] / 0.4301 |
| …from "Is Attack IP" addresses / legit logins from those IPs | 0.546 [0.464, 0.626] / 0.0531 (possibly circular; see Limitations) |
| …after ≥5 account failures in the past hour | 0.007 [0.001, 0.039] |

## Results (n = 12, 5 seeds per setting)

From `outputs/summary.md`. Approximation ratio = (E_max − ⟨E⟩)/(E_max − E_min). A random guess has a non-zero ratio, shown in brackets. P(optimum) is also given as a multiple of the uniform-guess probability 1/2^12 = 1/4096.

| α | Exact optimum | Greedy | Annealing success (50 restarts) | QAOA p=3 ratio (random) | P(opt) p=3 (× uniform) | QAOA top-1 = opt | QAOA best of 1,024 = opt | Uniform best of 1,024 = opt (exact P) |
|---|---|---|---|---|---|---|---|---|
| 0.20 | GF, AN | optimal | 100% | 0.984 (0.741) | 0.0085 (35×) | 0/5 | 5/5 | 0/5 (0.221) |
| 0.35 | SA | optimal | 98% | 0.981 (0.767) | 0.0050 (20×) | 0/5 | 5/5 | 2/5 (0.221) |
| 0.50 | HT | optimal | 100% | 0.978 (0.784) | 0.0070 (29×) | 0/5 | 5/5 | 1/5 (0.221) |
| 0.65 | HT | optimal | 96% | 0.976 (0.795) | 0.0078 (32×) | 0/5 | 5/5 | 0/5 (0.221) |
| 0.80 | HT | optimal | 98% | 0.979 (0.804) | 0.0122 (50×) | 1/5 | 5/5 | 0/5 (0.221) |

"Near-optimal" means one thing throughout: energy within 1% of the energy range above the optimum, E ≤ E_min + 0.01 · (E_max − E_min). Gaps are always given as a % of that range.

### Main findings

1. **Classical methods solve this problem.** At n = 12, exhaustive search is exact, greedy found the optimum at all 5 α, and annealing found it in 96–100% of restarts.
2. **QAOA's single most likely answer is usually wrong.** At p = 3, the top-1 state was the empty set ("deploy nothing") in 23 of 25 runs. At α = 0.8 the five seeds returned the empty set 3 times, HT once (the optimum) and MFA once, which sits 0.19% of the range above it.
   - The empty set's gap above the optimum ranges from 1.7% of the range at α = 0.2 to 5.8% at α = 0.8.
   - QAOA gives the empty set 1.1–11.3% probability, versus 0.4–2.5% for the optimum (Figure 2).
3. **QAOA does better than uniform sampling when you sample.** P(optimum) is 20–50× the uniform 1/4096. The best of 1,024 QAOA samples was optimal in 75 of 75 runs (all α and depths). For 1,024 uniform-random samples, the exact chance is 0.221 per run, and the simulated draws hit the optimum in 3 of 25 runs at p = 3.
   - QAOA puts 16.5–31.6% of its probability on near-optimal configurations at p = 3, versus 0.76–1.78% for uniform sampling.
   - Depth helps from p = 1 to p = 2: the ratio rises 0.964–0.970 → 0.976–0.983. From p = 2 to p = 3 it changes by at most 0.002.
4. **The landscape is flat.** 31–73 configurations are near-optimal depending on α. The second-best configuration is only 0.01–0.06% of the range above the optimum. At α = 0.5, for example, the order is HT, then HT + GF (+0.03%), then SA (+0.05%).
5. **The data don't pin down a single optimum.** Across 1,000 joint draws of all uncertain inputs, the nominal optimum recurs in 42%, 3%, 63%, 61% and 31% of draws for α = 0.2, 0.35, 0.5, 0.65 and 0.8. The robust negatives: CAPTCHA, device verification, email-every-login and session timeout are in 0% of optima at every α (`figures/fig4_sensitivity.png`).
6. **Geo-fencing: cheap, but not reliably in the optimum.** At 0.20 s per login it is the cheapest of the 12 controls (`outputs/parameters.json`). Its inclusion frequency in the optimum varies widely: 0.82, 0.56, 0.33, 0.36 and 0.69 for α = 0.2 to 0.8.
   - 38% of its S comes from the assumed share of bots arriving from a new country (gf_auto_flag = 0.5).
   - Moving that assumption to 0.2 or 0.8 changes the optimum at α = 0.2 or α = 0.35 respectively.
7. **The hardware-key result depends on its literature values and is fragile** (`07_review_analyses.py`, section B). HT is the optimum at α ≥ 0.5 with S = 1.000 and 9.1 s per login. The optimum changes if:
   - HT's S falls to 0.989 at α = 0.5, or 0.977 / 0.971 at α = 0.65 / 0.8, holding everything else fixed;
   - its login time rises to 9.75 s, 11.6 s or 16.05 s at α = 0.5, 0.65 or 0.8;
   - at α = 0.2 and 0.35 instead, HT becomes the optimum if its login time drops to 5.95 s or 8.65 s.

   Reese et al.'s interquartile range for U2F login time (4.5–16.3 s) covers all of these thresholds.
8. **Scaling (α = 0.5, p = 2)** is reported in `outputs/summary.md`. Each n uses different random subsets of the controls, so each n is a different problem, not the same problem grown.
   - As n goes 4 → 12, P(optimum) goes 0.316 → 0.0072 (5.1× → 29.6× uniform).
   - Top-1 hits go 4/5 → 0/1, and greedy is 5/5 at every n up to 10 (1/1 at n = 12).
9. **Noise.** Under a global-depolarizing estimate, with 132 CNOTs per layer (no routing), 0.5% two-qubit error at p = 3 leaves fidelity 0.132 and P(optimum) 0.0011, which is 4.5× uniform.

## Limitations

- **Second-order truncation is wrong for large sets.** 3,015 of the 4,096 configurations get a negative coverage estimate (minimum −14.3), even though true coverage lies between max S_i and 1. The model therefore over-penalises stacking.
  - Replacing coverage with an independence-based union, 1 − Π(1 − p_i) per attack class, changes the optimum at α = 0.35 (SA → GF, SA) and α = 0.5 (HT → GF, SA). It stays the same at the other three α.
  - Any QUBO is limited to pairwise terms, so this is a limitation of the formulation, not only of the data.
- **"Is Attack IP" may be circular.** The documentation defines it only as "IP address was found in known attacker data set" and doesn't say how that set was built ([Zenodo](https://zenodo.org/records/6782156)). In the file, the flag is constant for every IP (0 of 3,512,330 IPs have mixed values). Of the 77 flagged takeover logins, 28 come from IPs never seen earlier in the data, so the flag can't have been learned from earlier activity. Treat 0.546 as an upper bound.
  - Counting only flagged takeovers whose IP appeared earlier in a non-takeover row gives 0.305. Setting it to 0 doesn't change the optimum at any α either (`outputs/review_analyses.json`).
- RBA feature values are synthetic, and 141 takeovers give wide intervals.
- The honeypot is a single sensor. The RBA file has 31,269,264 rows and 4,304,857 user IDs, versus ">33M" and ">3.3M" on its Zenodo page.
- Engagement cost counts login time only. It leaves out enrolment, hardware purchase, lost keys and abandonment, which favours HT.
- The noise model is a crude estimate with no qubit routing, so real hardware would do worse.
- **Session-timeout cost is assumed (0.5 extra re-logins per session, range 0.2–2.0).** On the first 5,000,000 rows of `lanl-auth-dataset-1-00.bz2` (8,919 users, 10,915 computers), `03_lanl_params.py` gives 19.24 extra re-authentications per baseline login, with a median of 122 authentication events per user-day. That is not a usable point estimate, for three reasons:
  - a 15-minute gap between authentication events doesn't mean the user was idle, so this count is an upper bound;
  - a median of 122 events per user-day suggests many accounts are automated, but LANL doesn't say which accounts are people;
  - 5,000,000 rows is roughly two days of a 30-day file, by LANL's own counts (708,304,516 events in 9 files of 30 days each; [LANL](https://csr.lanl.gov/data/auth/)). With that window most users have only one baseline login, which inflates the ratio.

  Scanning the cost from 0 to 28.9 (1.5 × the bound) leaves the optimum unchanged at every α, except that at a cost of exactly 0, ST joins the α = 0.35 optimum (SA → SA, ST; `07_review_analyses.py`, section D). The conclusion "session timeout is never worth it" therefore holds for any non-zero cost up to the LANL bound.
- The provenance audit shares definitions with 01/02 (same rules, different code), so it checks the implementation, not the definitions.

## References

- Boiko & Niiakyi, SSH Honeypot Botnet Dataset v2, Zenodo — https://zenodo.org/records/19731615
- Wiefling et al., Login Data Set for Risk-Based Authentication, Zenodo — https://zenodo.org/records/6782156
- Kent, LANL User-Computer Authentication Associations in Time — https://csr.lanl.gov/data/auth/
- Google Security Blog (2019), how effective basic account hygiene is — https://security.googleblog.com/2019/05/new-research-how-effective-is-basic.html
- Meyer et al. (2023), How effective is MFA at deterring cyberattacks? (Microsoft) — https://www.microsoft.com/en-us/research/publication/how-effective-is-multifactor-authentication-at-deterring-cyberattacks/
- Reese et al. (2019), A Usability Study of Five Two-Factor Authentication Methods, SOUPS — https://par.nsf.gov/servlets/purl/10110669
- Searles & Tsudik (2023), Observing CAPTCHAs "in the Wild", USENIX ;login: — https://www.usenix.org/publications/loginonline/observing-captchas-%E2%80%9C-wild%E2%80%9D
- Wiefling et al. (2020), More Than Just Good Passwords? RBA usability study — https://arxiv.org/html/2010.00339v1
