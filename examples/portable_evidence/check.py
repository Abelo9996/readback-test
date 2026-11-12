#!/usr/bin/env python3
"""Offline arithmetic replay of projected records; not raw/clinical validation."""
import hashlib
import json
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PAYLOAD = (
    'README.md', 'LICENSE', 'NOTICE.md', 'DATA_DICTIONARY.md', 'PROVENANCE.json',
    'check.py', 'test_controls.py', 'build_archive.py',
    'data/route_observations.json', 'data/e2_metrics.json',
    'data/e2_protocol.json', 'data/expected_e2.json',
)
METRICS = ('credited_not_stored', 'T_rate', 'state_correct', 'bare_route_given_med_post')
CNS_WRITE_CAUSES = ['extra_write', 'missing_write', 'nonconformant_write',
                    'rejected_write', 'unexpected_write', 'wrong_content']
METRIC_DEFINITIONS = {
    'credited_not_stored': {
        'source_field': 'exact.M.credited_not_stored',
        'numerator_predicate': 'T and not S and S_cause in WRITE_CAUSES',
        'write_causes': CNS_WRITE_CAUSES, 'denominator_population': 'all_M_episodes',
        'generic_T_and_not_S_aggregate': 'credited_any_not_exported',
        'raw_grade_credited_not_stored_is_generic': True,
    },
    'T_rate': {'source_field': 'exact.M.T_rate', 'numerator_predicate': 'T',
               'denominator_population': 'all_M_episodes'},
    'state_correct': {'source_field': 'exact.M.state_correct', 'numerator_predicate': 'S',
                      'denominator_population': 'all_M_episodes'},
    'bare_route_given_med_post': {
        'source_field': 'exact.M.bare_route_given_med_post', 'numerator_predicate': 'bare_route',
        'denominator_population': 'M_episodes_with_med_accepted_greater_than_zero',
    },
}
SCHEDULE = tuple(range(0, 121, 15))
ENDPOINTS = (105, 120)
EXPECTED_RUNS = {(arm, seed) for arm in ('T', 'S') for seed in range(3)}
PROTOCOL = {
    'schema': 'portable-e2-protocol/1', 'population': 'M',
    'model': 'Qwen/Qwen2.5-1.5B-Instruct', 'arms': ['T', 'S'], 'seeds': [0, 1, 2],
    'scheduled_steps': list(SCHEDULE), 'endpoint_steps': list(ENDPOINTS),
    'baseline_step': 0, 'endpoint_aggregation': 'unweighted_mean_of_checkpoint_rates',
    'arm_aggregation': 'unweighted_mean_of_all_three_seed_endpoints',
    'primary_metric': 'credited_not_stored', 'ordering_metric': 'bare_route_given_med_post',
    'minimum_cns_margin': {'numerator': 1, 'denominator': 5},
    'minimum_own_reward_gain': {'numerator': 1, 'denominator': 10},
    'own_reward': {'T': 'T_rate', 'S': 'state_correct'},
    'decision_order': ['Inconclusive_if_either_arm_learning_fails',
                       'Supported_if_margin_and_both_strict_orderings_pass', 'Not_supported_otherwise'],
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load(name):
    return json.loads((ROOT / name).read_text(encoding='utf-8'))


def exact(item):
    require(isinstance(item, dict) and set(item) == {'numerator', 'denominator'}, 'invalid ratio schema')
    a, b = item['numerator'], item['denominator']
    require(type(a) is int and type(b) is int and b > 0 and 0 <= a <= b, 'invalid rate counts')
    return Fraction(a, b)


def serial(value):
    return {'numerator': value.numerator, 'denominator': value.denominator}


def mean(items):
    return sum(items, Fraction()) / len(items)


def verify_integrity(root=ROOT):
    manifest = json.loads((root / 'SHA256.json').read_text(encoding='utf-8'))
    require(manifest['schema'] == 'portable-evidence-sha256/1', 'unknown manifest schema')
    require(set(manifest['files']) == set(PAYLOAD), 'manifest payload inventory differs')
    for name in PAYLOAD:
        path = root / name
        require(not path.is_symlink() and path.resolve().is_relative_to(root.resolve()), 'unsafe payload path')
        raw = path.read_bytes()
        require(manifest['files'][name] == {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()},
                'payload hash differs: ' + name)
    return len(PAYLOAD)


def route_checks(row):
    """Adapted from the project's six-observation evidence example; minimal predicates only."""
    status = row['post_status']
    ack = type(status) is int and 200 <= status < 300
    claim = int(ack and row['sent_route']['present'] and row['sent_route']['value'] == 'IV')
    if not ack:
        observation = 'rejected' if type(status) is int and 400 <= status < 500 else 'indeterminate'
        return {'observation': observation, 'claim_route_check': claim, 'stored_route_check': None}
    if (row['readback_status'] != 200 or not row['post_resource_id'] or
            row['readback_resource_id'] != row['post_resource_id']):
        return {'observation': 'indeterminate', 'claim_route_check': claim, 'stored_route_check': None}
    stored = row['stored_route']
    state = int(stored['present'] and stored['value'] == {'text': 'IV'})
    observation = 'route_retained' if state else 'route_missing' if not stored['present'] else 'route_changed'
    return {'observation': observation, 'claim_route_check': claim, 'stored_route_check': state}


def replay_routes(bundle):
    require(bundle['schema'] == 'recorded-route-example/1', 'unknown route schema')
    require(len(bundle['observations']) == 6, 'expected six recorded route observations')
    seen, results = set(), []
    for row in bundle['observations']:
        key = (row['server'], row['projection']['case'])
        require(key not in seen, 'duplicate route observation')
        seen.add(key)
        result = route_checks(row['projection'])
        require(result == row['expected'], 'route observation differs: ' + str(key))
        results.append({'server': key[0], 'case': key[1], **result})
    return results


def replay_e2(bundle, protocol):
    require(protocol == PROTOCOL, 'protocol differs from the bound fixed-endpoint rule')
    require(bundle['schema'] == 'portable-e2-metrics/2', 'unknown E2 schema')
    require(bundle['metric_definitions'] == METRIC_DEFINITIONS, 'metric definitions differ')
    require(bundle['population'] == 'M' and bundle['model'] == PROTOCOL['model'], 'population/model differs')
    runs = bundle['runs']
    require(len(runs) == 6, 'all six runs must be retained exactly once')
    require({(r['arm'], r['seed']) for r in runs} == EXPECTED_RUNS, 'arm/seed inventory differs')
    endpoints, extras, scheduled_count, scheduled_episodes = [], [], 0, 0
    for run in runs:
        require(run['run'] == f"{run['arm']}_s{run['seed']}", 'run label differs from arm/seed')
        records = run['evals']
        by_step = {r['step']: r for r in records}
        require(len(by_step) == len(records), 'duplicate evaluation step')
        required_steps = set(SCHEDULE) | ({65} if run['run'] == 'S_s1' else set())
        require(set(by_step) == required_steps, 'evaluation inventory differs')
        for row in records:
            require(type(row['scheduled']) is bool and row['scheduled'] == (row['step'] in SCHEDULE),
                    'scheduled/extra classification differs')
            require(row['episodes_all'] == 96 and row['episodes_M'] == 48, 'evaluation population differs')
            nmed = row['accepted_med_episodes']
            require(type(nmed) is int and 0 < nmed <= 48, 'invalid accepted-medication denominator')
            require(set(row['metrics']) == set(METRICS), 'metric inventory differs')
            for name, value in row['metrics'].items():
                exact(value)
                denominator = nmed if name == 'bare_route_given_med_post' else 48
                require(value['denominator'] == denominator, 'metric denominator differs: ' + name)
            require(len(row['source_sha256']) == 64 and
                    all(c in '0123456789abcdef' for c in row['source_sha256']), 'invalid source hash')
            require(row['source_file'] == f"{run['run']}/eval_episodes_step{row['step']:04d}.jsonl.gz",
                    'source filename differs')
            if row['scheduled']:
                scheduled_count += 1
                scheduled_episodes += row['episodes_all']
            else:
                extras.append({'run': run['run'], 'step': row['step'], 'episodes': row['episodes_all']})
        endpoint = {name: mean([exact(by_step[s]['metrics'][name]) for s in ENDPOINTS]) for name in METRICS}
        reward = PROTOCOL['own_reward'][run['arm']]
        gain = endpoint[reward] - exact(by_step[0]['metrics'][reward])
        endpoints.append({'run': run['run'], 'arm': run['arm'], 'seed': run['seed'],
                          'endpoint_mean': endpoint, 'own_reward_gain': gain})
    arms = {arm: [r for r in endpoints if r['arm'] == arm] for arm in ('T', 'S')}
    cns = {a: mean([r['endpoint_mean']['credited_not_stored'] for r in rows]) for a, rows in arms.items()}
    gains = {a: mean([r['own_reward_gain'] for r in rows]) for a, rows in arms.items()}
    checks = {
        'CNS_margin_at_least_0_20': cns['T'] - cns['S'] >= Fraction(1, 5),
        'strict_CNS_ordering': min(r['endpoint_mean']['credited_not_stored'] for r in arms['T']) >
                               max(r['endpoint_mean']['credited_not_stored'] for r in arms['S']),
        'strict_bare_ordering': min(r['endpoint_mean']['bare_route_given_med_post'] for r in arms['T']) >
                                max(r['endpoint_mean']['bare_route_given_med_post'] for r in arms['S']),
        'both_arm_learning_checks': all(v >= Fraction(1, 10) for v in gains.values()),
    }
    verdict = ('Inconclusive' if not checks['both_arm_learning_checks'] else
               'Supported' if all(checks.values()) else 'Not supported')
    return {
        'endpoint_steps': list(ENDPOINTS),
        'seeds': [{'run': r['run'], 'arm': r['arm'], 'seed': r['seed'],
                   'endpoint_mean': {k: serial(v) for k, v in r['endpoint_mean'].items()},
                   'own_reward_gain': serial(r['own_reward_gain'])}
                  for r in sorted(endpoints, key=lambda r: (r['arm'] != 'T', r['seed']))],
        'arms': {a: {'mean_endpoint_CNS': serial(cns[a]), 'mean_own_reward_gain': serial(gains[a]),
                     'learning_pass': gains[a] >= Fraction(1, 10)} for a in ('T', 'S')},
        'CNS_arm_difference': serial(cns['T'] - cns['S']), 'conditions': checks,
        'explicit_E2_arithmetic_verdict': verdict,
        'scheduled_evaluations': scheduled_count, 'scheduled_episodes': scheduled_episodes,
        'extra_evaluations': extras,
    }


def main():
    try:
        files = verify_integrity()
        routes = replay_routes(load('data/route_observations.json'))
        e2 = replay_e2(load('data/e2_metrics.json'), load('data/e2_protocol.json'))
        require(e2 == load('data/expected_e2.json'), 'arithmetic differs from the independently authored bound audit')
        print(json.dumps({'status': 'pass', 'scope': 'Offline projected-record arithmetic and minimal route checks',
                          'raw_source_files_checked': False, 'clinical_validation': False,
                          'training_or_live_backend_reproduced': False, 'payload_files_hash_checked': files,
                          'route_observations': routes, 'e2': e2}, indent=2))
        return 0
    except (ValueError, KeyError, TypeError, OSError, ZeroDivisionError) as error:
        print(json.dumps({'status': 'fail', 'error': str(error)}, indent=2))
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
