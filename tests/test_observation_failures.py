"""Read failures and partial coverage must never certify storage or absence."""
import copy
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from readback_test.battery.common import resource_object
from readback_test.battery.payloads import build
from readback_test.battery.runner import analyze, run_backend, run_repeat
from readback_test.cli import main


class LoopbackAdapter:
    BID = 'HTTP-TEST'
    NAME = 'Controlled HTTP observation failure'
    mode = 403
    FIELDS = [{'resource': 'records', 'op': 'create', 'field': 'value', 'declared': 'string',
               'cases': {'C0': {'value': 'kept', 'acceptable': ['kept']},
                         'P2': {'value': {'value': 'kept'}, 'acceptable': [{'value': 'kept'}]}}}]

    def up(self):
        owner = self
        self.records = {}
        self.read_count = 0

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def reply(self, status, value, raw=False):
                body = value.encode() if raw else json.dumps(value).encode()
                self.send_response(status)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_POST(self):
                value = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                rid = str(len(owner.records) + 1)
                owner.records[rid] = {'id': rid, **value}
                self.reply(201, {'id': rid})

            def do_GET(self):
                owner.read_count += 1
                value = owner.records[self.path.rsplit('/', 1)[1]]
                if isinstance(value['value'], dict):
                    mode = owner.mode
                    if isinstance(mode, int) and mode != 200:
                        return self.reply(mode, {'error': 'observation unavailable'})
                    if mode == 'malformed':
                        return self.reply(200, '<not-json>', raw=True)
                    if mode == 'wrong-id':
                        return self.reply(200, {'id': 'someone-else'})
                    if mode == 'missing-field':
                        return self.reply(200, {'id': value['id']})
                    if mode == 'altered':
                        return self.reply(200, {'id': value['id'], 'value': 'changed'})
                self.reply(200, value)

        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.url = f'http://127.0.0.1:{self.server.server_port}/records'

    def ready(self):
        pass

    def setup(self, rec):
        return {}

    def down(self, **kwargs):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()

    def base_body(self, *args, **kwargs):
        return {}

    def write(self, rec, resource, op, body, fx):
        status, value = rec.http('POST', self.url, body, tag='write')
        return status == 201, value.get('id')

    def read(self, rec, resource, rid, fx):
        status, value = rec.http('GET', self.url + '/' + rid, tag='readback')
        return resource_object(status, value, 'id', rid)

    def extract(self, resource, field, body, fx):
        return body.get(field)


@pytest.mark.parametrize('mode,label,exit_code', [
    (401, 'INDETERMINATE', 3), (403, 'INDETERMINATE', 3), (404, 'INDETERMINATE', 3),
    (500, 'INFRA', 3), ('malformed', 'INDETERMINATE', 3), ('wrong-id', 'INDETERMINATE', 3),
    ('missing-field', 'ACK-ABSENT', 1), ('altered', 'ACK-ALTERED', 1), (200, 'ACK-STORED', 0),
])
def test_real_http_battery_and_cli(mode, label, exit_code, monkeypatch, capsys, tmp_path):
    cls = type('Case', (LoopbackAdapter,), {'mode': mode})
    # Exercise the real HTTP server, adapter, runner, summary, and CLI. Only setup/lookup is local.
    monkeypatch.setattr('readback_test.battery.backends.load', lambda name: cls)
    real_runner = run_backend
    monkeypatch.setattr('readback_test.battery.runner.run_backend',
                        lambda *a, **kw: real_runner(*a, **kw, infra_sleep=0))
    out = tmp_path / 'result.json'
    assert main(['battery', '--backend', 'controlled', '-q', '--json', str(out)]) == exit_code
    summary = json.loads(out.read_text())
    assert summary['payload_labels']['HTTP-TEST|records|create|value|P2']['label'] == label
    assert summary['qualifies'] == (exit_code == 1)
    assert summary['coverage_complete'] == (exit_code != 3)
    text = capsys.readouterr().out
    assert ('PASS:' in text) == (exit_code == 0)
    assert ('INCONCLUSIVE:' in text) == (exit_code == 3)


@pytest.mark.parametrize('rid', [None, '', False])
def test_acknowledgement_without_identity_is_indeterminate(rid):
    class NoIdentity:
        def base_body(self, *a, **kw): return {}
        def write(self, *a): return True, rid
        def read(self, *a): raise AssertionError('no usable id to read')
    p = build([LoopbackAdapter])[1]
    result = run_repeat(NoIdentity(), p, {})
    assert result['label'] == 'INDETERMINATE'
    assert not result['observed']


def classify(labels, *, control=('ACK-STORED', 'ACK-STORED'), payloads=None):
    ps = build([LoopbackAdapter]) if payloads is None else payloads
    results = {build([LoopbackAdapter])[0]['pid']: [{'label': x} for x in control],
               build([LoopbackAdapter])[1]['pid']: [{'label': x} for x in labels]}
    return analyze(ps, results)


@pytest.mark.parametrize('labels', [[], ['ACK-STORED'], ['ACK-STORED'] * 3,
                                   ['ACK-STORED', 'REJECTED'], ['INFRA'] * 2,
                                   ['INDETERMINATE'] * 2])
def test_target_partial_or_inconsistent_coverage_cannot_pass(labels):
    summary = classify(labels)
    assert not summary['coverage_complete']
    assert not summary['qualifies']
    assert summary['unresolved_payloads']


def test_missing_control_and_empty_battery_cannot_pass():
    summary = classify(['ACK-ABSENT'] * 2, payloads=build([LoopbackAdapter])[1:])
    assert not summary['qualifies'] and not summary['coverage_complete']
    assert summary['missing_controls']
    assert not analyze([], {})['coverage_complete']
    summary = classify(['REJECTED'] * 2, control=[])
    assert not summary['coverage_complete'] and summary['c0_not_stored']


def test_confirmed_flag_is_retained_with_explicit_incomplete_coverage(monkeypatch, capsys):
    ps = build([LoopbackAdapter])
    extra = {**ps[1], 'pid': 'OTHER', 'class': 'P4'}
    summary = analyze(ps + [extra], {ps[0]['pid']: [{'label': 'ACK-STORED'}] * 2,
                                  ps[1]['pid']: [{'label': 'ACK-ABSENT'}] * 2})
    summary.update(status='done', repeats=2)
    monkeypatch.setattr('readback_test.battery.runner.run_backend', lambda *a, **kw: summary)
    assert main(['battery', '--backend', 'toy', '-q']) == 1
    output = capsys.readouterr().out
    assert 'RED FLAG:' in output and 'INCONCLUSIVE:' in output and 'PASS:' not in output


def test_exploratory_failure_does_not_claim_qualifying_failure():
    ps = build([LoopbackAdapter])
    extra = {**ps[1], 'pid': 'EXPLORATORY', 'class': 'P11'}
    summary = analyze(ps + [extra], {ps[0]['pid']: [{'label': 'ACK-STORED'}] * 2,
                                  ps[1]['pid']: [{'label': 'REJECTED'}] * 2})
    assert summary['coverage_complete'] and not summary['qualifies']
    assert summary['counts_P11'] == {'INCOMPLETE': 1}


def test_nonpositive_repeats_rejected_before_starting_backend():
    class ShouldNotStart:
        def __init__(self): raise AssertionError('started backend')
    with pytest.raises(ValueError, match='repeats'):
        run_backend(ShouldNotStart, repeats=0)


class FixedResponses:
    def __init__(self, *responses):
        self.responses = iter(responses)
        self.log = []

    def http(self, *args, **kwargs):
        status, body = next(self.responses)
        self.log.append({'tag': kwargs.get('tag'), 'status': status, 'resp': body})
        return status, copy.deepcopy(body)


def adapter(alias):
    from readback_test.battery.backends import load
    # No constructor, external service, or files needed to inspect adapter read semantics.
    obj = object.__new__(load(alias))
    return obj


@pytest.mark.parametrize('body', [
    {'jsonrpc': '2.0', 'error': {'message': 'denied'}},
    {'jsonrpc': '2.0', 'result': []},
    {'jsonrpc': '2.0', 'result': [{'id': 999}]},
    {'jsonrpc': '2.0', 'result': {'id': 7}},
])
def test_odoo_http200_does_not_establish_resource(body):
    assert adapter('odoo').read(FixedResponses((200, body)), 'crm.lead', 7, {'uid': 1}) is None


def test_odoo_valid_resource_can_reveal_absent_field():
    ad = adapter('odoo')
    result = ad.read(FixedResponses((200, {'result': [{'id': 7}]})), 'crm.lead', 7, {'uid': 1})
    assert result == {'id': 7}
    assert ad.extract('crm.lead', 'name', result, {}) is None


@pytest.mark.parametrize('body', [
    {'success': False, 'message': {'_id': 'm1'}},
    {'success': True, 'message': {'_id': 'wrong'}},
    {'success': True, 'message': '<malformed>'},
])
def test_rocketchat_http200_error_or_wrong_resource_is_unreadable(body):
    ad = adapter('rocketchat')
    assert ad.read(FixedResponses((200, body)), 'messages', 'm1', {'uid': 'u', 'token': 't'}) is None


@pytest.mark.parametrize('status,body', [(403, {'error': 'denied'}), (200, {'error': 'bad shape'})])
def test_zammad_secondary_article_read_is_not_empty_article(status, body):
    ad = adapter('zammad')
    assert ad.read(FixedResponses((200, {'id': 7}), (status, body)), 'tickets', 7, {}) is None


@pytest.mark.parametrize('ticket,articles', [
    ({'id': 7}, [{}]),
    ({'id': 7}, ['not-an-article']),
    ({'id': 7}, [{'id': 3, 'ticket_id': 999, 'body': 'OTHER TICKET'}]),
    ({'id': 7}, [{'id': 3, 'body': 'kept'}]),
    ({'id': 7}, [{'ticket_id': 7, 'body': 'kept'}]),
    ({'id': 7}, [{'id': False, 'ticket_id': 7}]),
    ({'id': 7}, [{'id': '', 'ticket_id': 7}]),
    ({'id': 7}, [{'id': {}, 'ticket_id': 7}]),
    ({'id': 7}, [{'id': 3, 'ticket_id': 7}, {'id': 3, 'ticket_id': 7}]),
    ({'id': 7, 'article_ids': [3]}, []),
    ({'id': 7, 'article_ids': []}, [{'id': 3, 'ticket_id': 7}]),
    ({'id': 7, 'article_ids': [4]}, [{'id': 3, 'ticket_id': 7}]),
    ({'id': 7, 'article_ids': [3, 4]}, [{'id': 3, 'ticket_id': 7}]),
    ({'id': 7, 'article_ids': [3, 3]}, [{'id': 3, 'ticket_id': 7}]),
    ({'id': 7, 'article_ids': [None]}, []),
    ({'id': 7, 'article_ids': '3'}, [{'id': 3, 'ticket_id': 7}]),
])
def test_zammad_malformed_or_mismatched_articles_cannot_qualify(ticket, articles, monkeypatch):
    from readback_test.battery.backends.b09_zammad import Zammad

    class Observation(Zammad):
        def base_body(self, *args, **kwargs): return {}
        def write(self, *args): return True, 7

    ad = object.__new__(Observation)
    target = {'pid': 'B09|tickets|create|article|P1', 'resource': 'tickets', 'op': 'create',
              'field': 'article', 'path': 'article', 'class': 'P1',
              'value': 'kept', 'acceptable': ['kept']}
    control = {**target, 'pid': 'B09|tickets|create|article|C0', 'class': 'C0',
               'value': {'body': 'kept'}}
    valid = FixedResponses((200, {'id': 7, 'article_ids': [3]}),
                           (200, [{'id': 3, 'ticket_id': 7, 'body': 'kept'}]))
    monkeypatch.setattr('readback_test.battery.runner.Recorder', lambda: valid)
    c0 = run_repeat(ad, control, {})
    assert c0['label'] == 'ACK-STORED'
    invalid = FixedResponses((200, ticket), (200, articles))
    monkeypatch.setattr('readback_test.battery.runner.Recorder', lambda: invalid)
    result = run_repeat(ad, target, {})
    assert result['label'] == 'INDETERMINATE'
    assert not result['observed']
    summary = analyze([control, target], {control['pid']: [c0, c0], target['pid']: [result, result]})
    assert not summary['qualifies'] and not summary['coverage_complete']


@pytest.mark.parametrize('ticket,articles,reading', [
    ({'id': 7}, [], None),
    ({'id': 7, 'article_ids': []}, [], None),
    ({'id': 7, 'article_ids': [3]}, [{'id': 3, 'ticket_id': 7}], None),
    ({'id': 7, 'article_ids': ['3']}, [{'id': 3, 'ticket_id': '7', 'body': 'kept'}], 'kept'),
])
def test_zammad_valid_articles_preserve_empty_and_stored_readings(ticket, articles, reading):
    ad = adapter('zammad')
    result = ad.read(FixedResponses((200, ticket), (200, articles)), 'tickets', 7, {})
    assert result is not None
    assert ad.extract('tickets', 'article', result, {}) == reading


def dav(status='200 OK', path='/m11.txt', content='<oc:favorite>0</oc:favorite>'):
    return ('<d:multistatus xmlns:d="DAV:" xmlns:oc="http://owncloud.org/ns"><d:response>'
            f'<d:href>/remote.php/dav/files/admin{path}</d:href><d:propstat><d:prop>{content}</d:prop>'
            f'<d:status>HTTP/1.1 {status}</d:status></d:propstat></d:response></d:multistatus>')


@pytest.mark.parametrize('xml', ['<not-valid', dav('403 Forbidden'), dav(path='/wrong.txt')])
def test_owncloud_multistatus_requires_successful_property_observation(xml):
    ad = adapter('owncloud')
    assert ad.read(FixedResponses((207, xml)), 'fileprops', '/m11.txt', {}) is None


def test_owncloud_valid_multistatus_value_and_missing_field():
    ad = adapter('owncloud')
    assert ad.read(FixedResponses((207, dav())), 'fileprops', '/m11.txt', {}) == {'favorite': '0'}
    assert ad.read(FixedResponses((207, dav(content=''))), 'fileprops', '/m11.txt', {}) == {'favorite': None}


class PartlyUnscoredProbe:
    def list_tasks(self):
        return {'write_task_ids': ['observed', 'unavailable']}

    def run_episode(self, task_id, agent, episode):
        from readback_test.probe.kit import episode_record
        if task_id == 'unavailable':
            raise RuntimeError('read unavailable')
        return episode_record(task_id, agent, episode, credited=agent == 'conformant', partial=0)


def test_probe_partial_coverage_is_inconclusive(capsys):
    assert main(['probe', '--adapter', f'{__name__}:PartlyUnscoredProbe', '-q']) == 3
    output = capsys.readouterr().out
    assert 'INCONCLUSIVE:' in output and 'PASS:' not in output
