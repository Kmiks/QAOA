"""
06_qiskit_crosscheck.py
Checks that the NumPy statevector QAOA in 05_run_experiment.py matches Qiskit
(the toolkit used for the midterm) on the same QUBO and the same angles.

  1. QUBO -> Ising SparsePauliOp; its diagonal must equal the QUBO energies
  2. Qiskit QAOAAnsatz + Statevector vs. our simulator: probabilities must match

Run: python3 06_qiskit_crosscheck.py      (requires: pip install qiskit)
"""
import numpy as np
import qiskit
from qiskit.quantum_info import SparsePauliOp, Statevector
from qiskit.circuit.library import QAOAAnsatz
from model import CONTROLS, load_inputs, values, build, build_qubo, all_energies
import importlib.util

spec = importlib.util.spec_from_file_location("exp", "05_run_experiment.py")
exp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(exp)


def qubo_to_ising(Q):
    """x_i = (1 - Z_i)/2. Returns SparsePauliOp H with <z|H|z> = x^T Q x (upper-triangular Q)."""
    n = Q.shape[0]
    terms = {"I" * n: 0.0}
    def add(ops, coef):
        label = ["I"] * n
        for q in ops:
            label[n - 1 - q] = "Z"          # Qiskit labels are little-endian (qubit 0 rightmost)
        key = "".join(label)
        terms[key] = terms.get(key, 0.0) + coef
    for i in range(n):
        add([], Q[i, i] / 2)
        add([i], -Q[i, i] / 2)
        for j in range(i + 1, n):
            if Q[i, j] != 0:
                add([], Q[i, j] / 4)
                add([i], -Q[i, j] / 4)
                add([j], -Q[i, j] / 4)
                add([i, j], Q[i, j] / 4)
    return SparsePauliOp(list(terms), np.array(list(terms.values()))).simplify()


def crosscheck_exit_code(worst_diag, worst_prob, tolerance=1e-9):
    return 0 if worst_diag < tolerance and worst_prob < tolerance else 1


def main():
    I, _ = load_inputs()
    S, C, R, F, _, _ = build(values(I))
    n = len(CONTROLS)
    rng = np.random.default_rng(0)
    print(f"Qiskit {qiskit.__version__}")
    worst_diag, worst_prob = 0.0, 0.0
    for alpha in [0.2, 0.5, 0.8]:
        Q = build_qubo(S, C, R, F, alpha)
        E, _ = all_energies(Q)
        H = qubo_to_ising(Q)
        diag = np.real(H.to_matrix(sparse=True).diagonal())
        worst_diag = max(worst_diag, np.max(np.abs(diag - E)))
        span = E.max() - E.min()
        Hc = (H - SparsePauliOp("I" * n, E.min())).simplify() * (1 / span)   # same scaling as 05
        Ec = (E - E.min()) / span
        for p in [1, 2, 3]:
            ans = QAOAAnsatz(cost_operator=Hc, reps=p)
            g = rng.uniform(0, 2 * np.pi, p)
            b = rng.uniform(0, np.pi / 2, p)
            bind = {}
            for prm in ans.parameters:
                k = int(prm.name.split("[")[1].rstrip("]"))
                bind[prm] = g[k] if prm.name.startswith("γ") else b[k]
            circ = qiskit.transpile(ans.assign_parameters(bind), basis_gates=["h", "rz", "rx", "rzz", "cx"], optimization_level=0)
            q_probs = Statevector(circ).probabilities()
            our = np.abs(exp.qaoa_state(Ec, n, g, b)) ** 2
            d = np.max(np.abs(q_probs - our))
            worst_prob = max(worst_prob, d)
            print(f"  alpha={alpha} p={p}: max |P_qiskit - P_numpy| = {d:.2e}  (largest prob {q_probs.max():.4f} vs uniform {1 / 2 ** n:.4f})")
    print(f"Max Ising-diagonal error: {worst_diag:.2e}")
    exit_code = crosscheck_exit_code(worst_diag, worst_prob)
    ok = exit_code == 0
    print("PASS: NumPy simulator matches Qiskit" if ok else "FAIL: mismatch")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
