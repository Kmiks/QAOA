| Control | S (benefit) | S source | How S was obtained | C (cost) | C source | How C was obtained |
|---|---|---|---|---|---|---|
| Rate limiting (RL) | 0.234 | measured | hp: bot attempts over 5/IP/hour; rba: ATO after >=5 account failures/hour | 0.021 | measured + assumed | rba: legit logins after >=5 failures x assumed 60 s lockout |
| IP reputation (IP) | 0.432 | measured | hp: IP seen on an earlier day; rba: Is Attack IP flag on ATO logins | 0.053 | measured + assumed | rba: legit logins from attack IPs x assumed 60 s lockout |
| Password policy (PW) | 0.489 | measured | hp: guesses failing len>=12 & 3 classes; ATO: 0 (has the password) | 0.050 | assumed | assumed 3 s/login amortised |
| CAPTCHA (CA) | 0.150 | literature | bots solve 85-100% of CAPTCHAs (Searles 2023) | 0.062 | literature | 3.7 s median click reCAPTCHA (Searles 2023), every login |
| MFA (TOTP, every login) (MFA) | 0.993 | literature | bots 100% (Google 2019); ATO 98.56% (Microsoft 2023) | 0.252 | literature | 15.1 s median TOTP (Reese 2019), every login |
| Hardware key (every login) (HT) | 1.000 | literature | security keys 100% (Google 2019) | 0.152 | literature | 9.1 s median U2F (Reese 2019), every login |
| Device verification (DV) | 0.658 | measured + literature + assumed | rba: ATO on unseen UA x email-challenge efficacy 73% (Google 2019) | 0.222 | measured + literature | rba: legit logins on unseen UA x 31 s email re-auth (Wiefling 2020) |
| Geo-fencing (new country) (GF) | 0.483 | measured + literature + assumed | rba: ATO from unseen country x 73%; bots' new-country share assumed | 0.003 | measured + literature | rba: legit logins from unseen country x 31 s |
| New-network (ASN) check (AN) | 0.681 | measured + literature + assumed | rba: ATO from unseen network (ASN) x 73%; bots assumed from unseen network | 0.047 | measured + literature | rba: legit logins from unseen network x 31 s |
| Step-up auth (risk-based MFA) (SA) | 0.961 | measured + literature + assumed | rba: ATO with any risk signal x MFA efficacy | 0.124 | measured + literature | rba: legit logins with any risk signal x 15.1 s |
| Email code (every login) (EV) | 0.730 | literature | email challenge blocked 73% of bots (Google 2019) | 0.517 | literature | 31 s email re-auth (Wiefling 2020), every login |
| Session timeout (15 min) (ST) | 0.050 | assumed | no data for these attack classes; assumed small | 0.091 | assumed; LANL gives an upper bound + literature | re-auths forced per session x 10.98 s password login |

S = w*p_automated + (1-w)*p_takeover with w = 0.5 (assumed). C = expected seconds added per legitimate login / 60 s.

References:
- Boiko & Niiakyi, SSH Honeypot Botnet Dataset v2 (Zenodo 19731615): https://zenodo.org/records/19731615
- Wiefling et al., Login Data Set for Risk-Based Authentication (Zenodo 6782156) - synthetic: https://zenodo.org/records/6782156
- Kent, LANL User-Computer Authentication Associations in Time: https://csr.lanl.gov/data/auth/
- Google Security Blog 2019, account hygiene study with NYU/UCSD: https://security.googleblog.com/2019/05/new-research-how-effective-is-basic.html
- Meyer et al. 2023, How effective is MFA at deterring cyberattacks? (Microsoft): https://www.microsoft.com/en-us/research/publication/how-effective-is-multifactor-authentication-at-deterring-cyberattacks/
- Reese et al. 2019, A Usability Study of Five 2FA Methods (SOUPS): https://par.nsf.gov/servlets/purl/10110669
- Searles et al. 2023, An Empirical Study & Evaluation of Modern CAPTCHAs (USENIX Sec): https://www.usenix.org/publications/loginonline/observing-captchas-%E2%80%9C-wild%E2%80%9D
- Wiefling et al. 2020, More Than Just Good Passwords? RBA usability study: https://arxiv.org/html/2010.00339v1
