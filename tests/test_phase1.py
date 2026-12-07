import importlib.util
from pathlib import Path
import unittest

import numpy as np

from joint_feasibility import check_joint_feasibility
from model import frechet_bounds, sample_inputs
from model import all_energies, build_qubo


ROOT = Path(__file__).resolve().parents[1]


def load_script(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class QuboTests(unittest.TestCase):
    def test_qubo_diagonal_and_upper_triangle_pair_counted_once(self):
        S = np.array([0.3, 0.6])
        C = np.array([0.1, 0.2])
        R = np.array([[0, 0.4], [0, 0]])
        F = np.array([[0, 0.2], [0, 0]])
        q = build_qubo(S, C, R, F, 0.5)
        self.assertAlmostEqual(q[0, 0], -0.1)
        self.assertAlmostEqual(q[1, 1], -0.2)
        self.assertAlmostEqual(q[0, 1], 0.3)
        self.assertEqual(q[1, 0], 0)
        self.assertAlmostEqual(all_energies(q)[0][3], 0.0)

    def test_bit_zero_is_least_significant_and_ising_matches_energies(self):
        crosscheck = load_script("06_qiskit_crosscheck")
        q = np.array([[-0.4, 0.25], [0.0, 0.15]])
        energies, configurations = all_energies(q)
        np.testing.assert_array_equal(configurations[1], [1, 0])
        diagonal = np.real(crosscheck.qubo_to_ising(q).to_matrix(sparse=True).diagonal())
        np.testing.assert_allclose(diagonal, energies, atol=1e-10)

    def test_qaoa_state_normalization_and_zero_angles(self):
        experiment = load_script("05_run_experiment")
        energy = np.array([-1.0, 0.0, 0.5, 1.0])
        state = experiment.qaoa_state(energy, 2, [0.0], [0.0])
        np.testing.assert_allclose(np.abs(state) ** 2, np.full(4, 0.25), atol=1e-12)
        np.testing.assert_allclose(np.linalg.norm(state), 1.0, atol=1e-12)

    def test_constant_energy_qaoa_and_metrics(self):
        experiment = load_script("05_run_experiment")
        energy = np.full(4, 3.0)
        value, probabilities, _, optimizer = experiment.run_qaoa(
            energy, 2, 1, np.random.default_rng(1))
        self.assertEqual(value, 3.0)
        np.testing.assert_allclose(probabilities, np.full(4, 0.25))
        self.assertEqual(optimizer["status"], "constant_energy")
        metrics = experiment.qaoa_metrics(energy, probabilities, np.random.default_rng(2), value)
        self.assertIsNone(metrics["range_normalized_score"])
        self.assertIsNone(metrics["expected_improvement_fraction_empty_to_optimum"])

    def test_best_of_sampling_and_top1_tie_policy(self):
        experiment = load_script("05_run_experiment")
        self.assertAlmostEqual(experiment.expected_best_energy(np.array([0.0, 1.0]), 2), 0.25)
        energy = np.array([0.0, 1.0])
        metrics = experiment.qaoa_metrics(
            energy, np.array([0.5, 0.5]), np.random.default_rng(4), 0.5)
        self.assertEqual(metrics["top1_tie_count"], 2)
        self.assertEqual(metrics["top1_objective_improvement_from_empty"], -0.5)


class ProbabilityTests(unittest.TestCase):
    def test_frechet_clipping_uses_both_bounds_after_sampling_marginals(self):
        self.assertEqual(frechet_bounds(0.8, 0.7), (0.5, 0.7))
        params = {
            "hp_A": {"value": 0.8, "source": "assumed", "n": None, "lo": None, "hi": None},
            "hp_B": {"value": 0.7, "source": "assumed", "n": None, "lo": None, "hi": None},
            "hp_C": {"value": 0.7, "source": "assumed", "n": None, "lo": None, "hi": None},
            "hp_A-B": {"value": 0.1, "source": "assumed", "n": None, "lo": None, "hi": None},
            "hp_A-C": {"value": 0.9, "source": "assumed", "n": None, "lo": None, "hi": None},
        }
        sampled = sample_inputs(params, np.random.default_rng(0))
        self.assertGreaterEqual(sampled["hp_A-B"], max(0, sampled["hp_A"] + sampled["hp_B"] - 1))
        self.assertLessEqual(sampled["hp_A-B"], min(sampled["hp_A"], sampled["hp_B"]))
        self.assertGreaterEqual(sampled["hp_A-C"], max(0, sampled["hp_A"] + sampled["hp_C"] - 1))
        self.assertLessEqual(sampled["hp_A-C"], min(sampled["hp_A"], sampled["hp_C"]))

    def test_pairwise_feasible_but_globally_infeasible_three_variable_distribution(self):
        result = check_joint_feasibility(
            {"a": 0.5, "b": 0.5, "c": 0.5},
            {("a", "b"): 0.0, ("a", "c"): 0.0, ("b", "c"): 0.0})
        self.assertFalse(result["feasible"])
        self.assertEqual(result["status"], "globally_infeasible")

    def test_twelve_variable_lp_feasibility_diagnostic(self):
        names = [f"x{i}" for i in range(12)]
        result = check_joint_feasibility(
            {name: 0.5 for name in names},
            {(names[i], names[j]): 0.25 for i in range(12) for j in range(i + 1, 12)})
        self.assertTrue(result["feasible"])
        self.assertEqual(result["states"], 4096)


class CrosscheckTests(unittest.TestCase):
    def test_crosscheck_returns_nonzero_on_mismatch(self):
        crosscheck = load_script("06_qiskit_crosscheck")
        self.assertEqual(crosscheck.crosscheck_exit_code(0.0, 0.0), 0)
        self.assertNotEqual(crosscheck.crosscheck_exit_code(1e-3, 0.0), 0)


if __name__ == "__main__":
    unittest.main()
