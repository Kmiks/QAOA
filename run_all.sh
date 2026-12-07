A. Main comparison
  alpha=0.20 p=1: ratio 0.964+-0.000 (random 0.741) P(opt) 0.007 (random 0.0002) top1 0/5 best1024 5/5  [19s]
  alpha=0.20 p=2: ratio 0.983+-0.000 (random 0.741) P(opt) 0.009 (random 0.0002) top1 0/5 best1024 5/5  [69s]
  alpha=0.20 p=3: ratio 0.984+-0.000 (random 0.741) P(opt) 0.009 (random 0.0002) top1 0/5 best1024 5/5  [163s]
     optimum: GF, AN | greedy ok=True | SA 50/50
  alpha=0.35 p=1: ratio 0.968+-0.000 (random 0.767) P(opt) 0.008 (random 0.0002) top1 0/5 best1024 5/5  [182s]
  alpha=0.35 p=2: ratio 0.981+-0.001 (random 0.767) P(opt) 0.005 (random 0.0002) top1 0/5 best1024 5/5  [231s]
  alpha=0.35 p=3: ratio 0.981+-0.000 (random 0.767) P(opt) 0.005 (random 0.0002) top1 0/5 best1024 5/5  [326s]
     optimum: SA | greedy ok=True | SA 49/50
  alpha=0.50 p=1: ratio 0.968+-0.000 (random 0.784) P(opt) 0.007 (random 0.0002) top1 0/5 best1024 5/5  [345s]
  alpha=0.50 p=2: ratio 0.978+-0.000 (random 0.784) P(opt) 0.007 (random 0.0002) top1 0/5 best1024 5/5  [394s]
  alpha=0.50 p=3: ratio 0.978+-0.001 (random 0.784) P(opt) 0.007 (random 0.0002) top1 0/5 best1024 5/5  [488s]
     optimum: HT | greedy ok=True | SA 50/50
  alpha=0.65 p=1: ratio 0.968+-0.000 (random 0.795) P(opt) 0.006 (random 0.0002) top1 0/5 best1024 5/5  [507s]
  alpha=0.65 p=2: ratio 0.976+-0.001 (random 0.795) P(opt) 0.007 (random 0.0002) top1 0/5 best1024 5/5  [556s]
  alpha=0.65 p=3: ratio 0.976+-0.001 (random 0.795) P(opt) 0.008 (random 0.0002) top1 0/5 best1024 5/5  [650s]
     optimum: HT | greedy ok=True | SA 48/50
  alpha=0.80 p=1: ratio 0.970+-0.000 (random 0.804) P(opt) 0.005 (random 0.0002) top1 0/5 best1024 5/5  [669s]
  alpha=0.80 p=2: ratio 0.977+-0.001 (random 0.804) P(opt) 0.006 (random 0.0002) top1 0/5 best1024 5/5  [718s]
  alpha=0.80 p=3: ratio 0.979+-0.003 (random 0.804) P(opt) 0.012 (random 0.0002) top1 1/5 best1024 5/5  [813s]
     optimum: HT | greedy ok=True | SA 49/50
B. Near-optimal analysis
  alpha=0.2: 31 configs within 1% of range
  alpha=0.35: 47 configs within 1% of range
  alpha=0.5: 48 configs within 1% of range
  alpha=0.65: 55 configs within 1% of range
  alpha=0.8: 73 configs within 1% of range
C. Sensitivity analysis
  alpha=0.2: nominal optimum recurs in 41.6% of 1000 draws
  alpha=0.35: nominal optimum recurs in 2.8% of 1000 draws
  alpha=0.5: nominal optimum recurs in 62.7% of 1000 draws
  alpha=0.65: nominal optimum recurs in 61.1% of 1000 draws
  alpha=0.8: nominal optimum recurs in 31.1% of 1000 draws
  w_auto=0.3 changes optimum at alpha ['0.35']
  w_auto=0.7 changes optimum at alpha ['0.2', '0.35', '0.5']
  dv_auto_flag=0.8 changes optimum at alpha ['0.35']
  gf_auto_flag=0.2 changes optimum at alpha ['0.2']
  gf_auto_flag=0.8 changes optimum at alpha ['0.35']
  an_auto_flag=0.8 changes optimum at alpha ['0.2']
  pw_cost_s=1.0 changes optimum at alpha ['0.2', '0.35']
  lockout_cost_s=30.0 changes optimum at alpha ['0.2']
D. Scaling
  n=4: done [847s]
  n=6: done [875s]
  n=8: done [906s]
  n=10: done [940s]
  n=12: done [950s]
E. Noise estimate
Done in 950s
[05 took 953s]
Qiskit 2.6.2
  alpha=0.2 p=1: max |P_qiskit - P_numpy| = 6.07e-18  (largest prob 0.0069 vs uniform 0.0002)
  alpha=0.2 p=2: max |P_qiskit - P_numpy| = 1.46e-18  (largest prob 0.0003 vs uniform 0.0002)
  alpha=0.2 p=3: max |P_qiskit - P_numpy| = 4.01e-18  (largest prob 0.0005 vs uniform 0.0002)
  alpha=0.5 p=1: max |P_qiskit - P_numpy| = 1.46e-18  (largest prob 0.0006 vs uniform 0.0002)
  alpha=0.5 p=2: max |P_qiskit - P_numpy| = 1.13e-17  (largest prob 0.0089 vs uniform 0.0002)
  alpha=0.5 p=3: max |P_qiskit - P_numpy| = 2.08e-17  (largest prob 0.0144 vs uniform 0.0002)
  alpha=0.8 p=1: max |P_qiskit - P_numpy| = 2.60e-17  (largest prob 0.0109 vs uniform 0.0002)
  alpha=0.8 p=2: max |P_qiskit - P_numpy| = 6.07e-18  (largest prob 0.0031 vs uniform 0.0002)
  alpha=0.8 p=3: max |P_qiskit - P_numpy| = 3.47e-18  (largest prob 0.0009 vs uniform 0.0002)
Max Ising-diagonal error: 1.24e-14
PASS: NumPy simulator matches Qiskit
Picked: ['hp_IP', 'hp_RL-IP', 'rba_chal_DV', 'rba_chal_SA', 'rba_chal_RL', 'rba_catch_DV-IP', 'rba_catch_GF-RL', 'rba_catch_IP-SA', 'rba_chal_DV-GF', 'rba_chal_SA-RL']
hp_IP              table 0.31874  json 0.31874  indep 0.31874  OK
hp_RL-IP           table 0.06462  json 0.06462  indep 0.06462  OK
rba_chal_DV        table 0.43009  json 0.43009  indep 0.43009  OK
rba_chal_SA        table 0.49197  json 0.49197  indep 0.49197  OK
rba_chal_RL        table 0.02124  json 0.02124  indep 0.02124  OK
rba_catch_DV-IP    table 0.45390  json 0.45390  indep 0.45390  OK
rba_catch_GF-RL    table 0.00709  json 0.00709  indep 0.00709  OK
rba_catch_IP-SA    table 0.54610  json 0.54610  indep 0.54610  OK
rba_chal_DV-GF     table 0.00499  json 0.00499  indep 0.00499  OK
rba_chal_SA-RL     table 0.00441  json 0.00441  indep 0.00441  OK
Saved outputs/provenance_trace.md
RUN2_DONE
