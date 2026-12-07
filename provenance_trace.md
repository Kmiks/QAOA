{
  "source": "SSH Honeypot Botnet Dataset v2, Zenodo record 19731615 (CC BY 4.0)",
  "url": "https://zenodo.org/records/19731615",
  "attack_class": "automated credential guessing (bots)",
  "descriptives": {
    "events_total": 145425,
    "event_counts": {
      "SSH connect": 137506,
      "SSH login": 4797,
      "SSH disconnect": 3094,
      "exec_command": 28
    },
    "first_event_utc": "2025-07-27 07:16:44.579977",
    "last_event_utc": "2025-11-14 00:57:51.173075",
    "login_attempts": 4797,
    "unique_ips_all_events": 13897,
    "unique_ips_login": 754,
    "unique_credential_pairs": 2109,
    "top10_ip_share_of_logins": 0.44235980821346677,
    "top10_passwords": {
      "345gs5662d34": 560,
      "3245gs5662d34": 553,
      "123456": 260,
      "123": 65,
      "admin": 58,
      "password": 57,
      "qwerty": 51,
      "123qwe": 46,
      "root": 44,
      "654321": 42
    },
    "share_root_username": 0.33729414217219095
  },
  "settings": {
    "rate_limit": {
      "k": 5,
      "window": "1h"
    },
    "ip_reputation": "IP seen on an earlier UTC day (online, no look-ahead)",
    "password_policy": {
      "min_length": 12,
      "min_char_classes": 3
    }
  },
  "block_rate": {
    "RL": 0.4613299979153638,
    "IP": 0.31874087971648946,
    "PW": 0.9779028559516364
  },
  "block_rate_95ci_wilson": {
    "RL": [
      0.44725942969671684,
      0.47546245306650525
    ],
    "IP": [
      0.30570339347133973,
      0.33206845053201156
    ],
    "PW": [
      0.9733446181060988,
      0.9816962647257778
    ]
  },
  "pairwise_both_block_rate": {
    "RL-IP": 0.06462372316030852,
    "RL-PW": 0.46091307066916826,
    "IP-PW": 0.3068584531999166
  },
  "union_block_rate_RL_IP_PW": 0.9899937460913071,
  "rate_limit_sensitivity": {
    "k=3,window=10min": 0.4646654158849281,
    "k=3,window=1h": 0.4959349593495935,
    "k=3,window=24h": 0.5772357723577236,
    "k=5,window=10min": 0.4473629351678132,
    "k=5,window=1h": 0.4613299979153638,
    "k=5,window=24h": 0.5420054200542005,
    "k=10,window=10min": 0.37544298519908276,
    "k=10,window=1h": 0.4331874087971649,
    "k=10,window=24h": 0.5032311861580154
  },
  "caveats": [
    "Credentials are attacker guesses against a honeypot, not real user passwords.",
    "A single honeypot sensor; attack mix may differ for other services.",
    "IP reputation here is learned from this sensor only; commercial feeds differ.",
    "Password-policy benefit assumes real accounts comply with the policy."
  ]
}