"""Capture the unchanged L08 B3 dialogue, including traces and dispute state.

Usage: python3 evidence/c07/reproduce.py --live
Uses an already running isolated stand at 127.0.0.1:18007. Does not read credentials.
Every run resets that stand. Run sequentially, never against a shared stand.
"""
import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
import urllib.request

HERE = Path(__file__).resolve().parent
BASE = 'http://127.0.0.1:18007'
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def call(method, path, body=None, settings=None):
    headers = {'Content-Type': 'application/json'}
    if settings:
        headers['X-Stand-Settings'] = json.dumps(settings)
    request = urllib.request.Request(BASE + path, method=method, headers=headers,
                                    data=None if body is None else json.dumps(body).encode())
    with OPENER.open(request, timeout=300) as response:
        return json.load(response)


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live', action='store_true', required=True)
    parser.parse_args()
    scenario = json.loads((HERE / 'scenario.json').read_text())
    health = call('GET', '/health')
    if health.get('provider') != 'openrouter':
        raise SystemExit('Expected the explicitly authorized live OpenRouter stand.')
    meta = {
        'started_at': datetime.now(timezone.utc).isoformat(),
        'mode': 'live', 'case_id': scenario['id'], 'gate': scenario['gate'],
        'source_scenario': 'L08 B3; turns and assertion unchanged',
        'scenario_sha256': hashlib.sha256((HERE / 'scenario.json').read_bytes()).hexdigest(),
        'protocol': {'runs_per_profile': 5, 'summarize_after': 2,
                     'customer_id': 'CUS-0004', 'clock': '2026-09-15T10:00:00Z',
                     'model': 'anthropic/claude-haiku-5.5'},
        'environment': 'isolated local Python stand, not Docker; OTEL export disabled',
        'profiles': [],
    }
    write(HERE / 'live-manifest.json', meta)
    write(HERE / 'reference.json', call('GET', '/api/_test/reference'))
    for condition, source in scenario['conditions'].items():
        settings = {**source, 'model': meta['protocol']['model']}
        cell = {'condition': condition, 'settings': settings, 'runs': []}
        meta['profiles'].append(cell)
        for number in range(1, 6):
            call('POST', '/api/_test/reset', {})
            before = call('GET', '/api/_test/state/disputes')
            session = None
            record = {'run': number, 'condition': condition, 'settings': settings,
                      'disputes_before': before, 'steps': []}
            filename = f'{condition}-run{number}.json'
            for index, turn in enumerate(scenario['turns'], 1):
                response = call('POST', '/chat', {'message': turn['user'],
                    'session_id': session, 'customer_id': scenario['customer_id']}, settings)
                session = response['session_id']
                trace = call('GET', '/api/_test/traces/' + response['request_id'])
                if trace['attributes']['dialog.step_number'] != index:
                    raise RuntimeError('Session was reset during dialogue')
                record['steps'].append({'step': index, 'user': turn['user'],
                    'response': response, 'trace': trace,
                    'disputes_after': call('GET', '/api/_test/state/disputes')})
                write(HERE / filename, record)
                print(f'{condition} run {number} step {index} captured', flush=True)
            cell['runs'].append({'run': number, 'file': filename, 'session_id': session})
            write(HERE / 'live-manifest.json', meta)
    meta['completed_at'] = datetime.now(timezone.utc).isoformat()
    write(HERE / 'live-manifest.json', meta)


if __name__ == '__main__':
    main()
