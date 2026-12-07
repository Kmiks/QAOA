#!/usr/bin/env bash
# Full pipeline. Datasets go in data/ (see README for download links).
set -e
python3 01_honeypot_params.py
python3 02_rba_params.py data/rba-dataset.zip
python3 02b_attack_ip_check.py data/rba-dataset.zip
python3 03_lanl_params.py data/lanl-auth-dataset-1-00.bz2   # writes assumed fallback if file missing
python3 04_build_parameters.py
python3 05_run_experiment.py
python3 06_qiskit_crosscheck.py
python3 07_review_analyses.py | tee outputs/review_analyses.log
python3 07a_trace_measured.py
