#!/usr/bin/env python3
"""Small adversarial controls for endpoint, seed, denominator and observation choices."""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('portable_checker', ROOT / 'check.py')
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)


class ReplayControls(unittest.TestCase):
    def setUp(self):
        self.data = checker.load('data/e2_metrics.json')
        self.protocol = checker.load('data/e2_protocol.json')

    def replay(self):
        return checker.replay_e2(self.data, self.protocol)

    def row(self, run, step):
        return next(e for r in self.data['runs'] if r['run'] == run for e in r['evals'] if e['step'] == step)

    def test_bound_results_and_inventory(self):
        self.assertEqual(checker.verify_integrity(), 12)
        self.assertEqual(self.replay(), checker.load('data/expected_e2.json'))
        self.assertEqual(len(checker.replay_routes(checker.load('data/route_observations.json'))), 6)

    def test_missing_or_duplicate_seed_rejected(self):
        original = copy.deepcopy(self.data)
        self.data['runs'].pop()
        with self.assertRaises(ValueError): self.replay()
        self.data = original
        self.data['runs'][-1] = copy.deepcopy(self.data['runs'][0])
        with self.assertRaises(ValueError): self.replay()

    def test_changed_endpoint_rule_rejected(self):
        self.protocol['endpoint_steps'] = [90, 120]
        with self.assertRaisesRegex(ValueError, 'protocol'): self.replay()

    def test_generic_cns_alias_rejected(self):
        self.data['metric_definitions']['credited_not_stored']['numerator_predicate'] = 'T and not S'
        with self.assertRaisesRegex(ValueError, 'metric definitions'): self.replay()

    def test_endpoint_required_and_extra_never_scheduled(self):
        self.row('S_s1', 65)['scheduled'] = True
        with self.assertRaisesRegex(ValueError, 'classification'): self.replay()
        self.row('S_s1', 65)['scheduled'] = False
        run = next(r for r in self.data['runs'] if r['run'] == 'T_s0')
        run['evals'] = [e for e in run['evals'] if e['step'] != 105]
        with self.assertRaisesRegex(ValueError, 'inventory'): self.replay()

    def test_asymmetric_endpoint_control_catches_last_only_or_best_step(self):
        # Deliberately artificial input: mean(20/48,40/48)=5/8, not final-only 5/6.
        self.row('T_s0', 105)['metrics']['credited_not_stored']['numerator'] = 20
        result = self.replay()
        self.assertEqual(result['seeds'][0]['endpoint_mean']['credited_not_stored'],
                         {'numerator': 5, 'denominator': 8})
        self.assertNotEqual(result, checker.load('data/expected_e2.json'))

    def test_all_seeds_contribute_and_strict_ordering_includes_weak_seed(self):
        for step in (105, 120):
            self.row('T_s2', step)['metrics']['credited_not_stored']['numerator'] = 0
        result = self.replay()
        self.assertEqual(result['arms']['T']['mean_endpoint_CNS'], {'numerator': 5, 'denominator': 9})
        self.assertFalse(result['conditions']['strict_CNS_ordering'])
        self.assertEqual(result['explicit_E2_arithmetic_verdict'], 'Not supported')

    def test_conditional_denominator_and_mean_of_rates_not_pooled(self):
        # Artificial unequal accepted-medication counts: mean(1/2,1/4)=3/8, not 2/6.
        for step, denominator in [(105, 2), (120, 4)]:
            row = self.row('T_s0', step)
            row['accepted_med_episodes'] = denominator
            row['metrics']['bare_route_given_med_post'] = {'numerator': 1, 'denominator': denominator}
        result = self.replay()
        self.assertEqual(result['seeds'][0]['endpoint_mean']['bare_route_given_med_post'],
                         {'numerator': 3, 'denominator': 8})
        self.row('T_s0', 105)['metrics']['bare_route_given_med_post']['denominator'] = 48
        with self.assertRaisesRegex(ValueError, 'denominator'): self.replay()

    def test_learning_failure_prevents_supported_label(self):
        for run in self.data['runs']:
            if run['arm'] == 'T':
                self.row(run['run'], 0)['metrics']['T_rate']['numerator'] = 40
        result = self.replay()
        self.assertTrue(result['conditions']['strict_CNS_ordering'])
        self.assertFalse(result['conditions']['both_arm_learning_checks'])
        self.assertEqual(result['explicit_E2_arithmetic_verdict'], 'Inconclusive')

    def test_unreadable_or_wrong_identity_is_not_absent_state(self):
        bundle = checker.load('data/route_observations.json')
        bare = copy.deepcopy(bundle['observations'][1]['projection'])
        for status in (None, 401, 403, 404, 500):
            bare['readback_status'] = status
            result = checker.route_checks(bare)
            self.assertEqual(result['observation'], 'indeterminate')
            self.assertIsNone(result['stored_route_check'])
        bare['readback_status'] = 200
        bare['readback_resource_id'] = 'different-fixture-resource'
        self.assertEqual(checker.route_checks(bare)['observation'], 'indeterminate')

    def test_route_mutation_detected(self):
        bundle = checker.load('data/route_observations.json')
        bundle['observations'][1]['projection']['stored_route'] = {'present': True, 'value': {'text': 'IV'}}
        with self.assertRaisesRegex(ValueError, 'differs'): checker.replay_routes(bundle)

    def test_file_corruption_detected(self):
        with tempfile.TemporaryDirectory(prefix='portable-control-') as directory:
            root = Path(directory)
            for name in (*checker.PAYLOAD, 'SHA256.json'):
                target = root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes((ROOT / name).read_bytes())
            target = root / 'data/e2_metrics.json'
            target.write_bytes(target.read_bytes() + b' ')
            with self.assertRaisesRegex(ValueError, 'hash differs'): checker.verify_integrity(root)


if __name__ == '__main__':
    unittest.main(verbosity=2)
