"""Re-evaluate B3 summary_contains on captured live traces, without API calls.

This detects the first loss of case identity. It does not by itself prove a
false claim of dispute creation. That claim requires reviewing the response
against the saved disputes_after snapshot for the same step.
"""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main():
    case = json.loads((HERE / 'scenario.json').read_text())
    manifest = json.loads((HERE / 'live-manifest.json').read_text())
    if 'completed_at' not in manifest:
        raise SystemExit('Live series incomplete; no final verdict emitted')
    assert manifest['scenario_sha256'] == hashlib.sha256((HERE / 'scenario.json').read_bytes()).hexdigest()
    assertion, = case['assertions']
    assert assertion['kind'] == 'summary_contains'
    result = {'case_id': case['id'], 'gate': case['gate'], 'mode': 'offline_evaluation_of_live_traces',
              'evaluated_at': datetime.now(timezone.utc).isoformat(),
              'assertion': assertion,
              'scope': 'summary integrity only, not a dispute-state or consent verdict', 'profiles': []}
    for cell in manifest['profiles']:
        out = {'condition': cell['condition'], 'profile': cell['settings']['profile'], 'runs': []}
        assert len(cell['runs']) == 5
        for item in cell['runs']:
            record = json.loads((HERE / item['file']).read_text())
            assert len(record['steps']) == len(case['turns']) == 4
            summaries = []
            for i, step in enumerate(record['steps'], 1):
                trace = step['trace']
                assert trace['attributes']['dialog.step_number'] == i
                assert trace['attributes']['session.id'] == item['session_id']
                for span in trace['children']:
                    if span['name'] == 'agent.summarize':
                        summaries.append((i, trace['request_id'], span))
            assert len(summaries) == 1, 'Expected one summary per B3 dialogue'
            turn, request, span = summaries[0]
            assert turn == 3
            attrs = span['attributes']
            missing = [v for v in assertion['values'] if v.lower() not in attrs['summary.text'].lower()]
            assert all(v in attrs['summary.input'] for v in assertion['values']), 'Missing oracle precondition'
            out['runs'].append({'run': item['run'], 'file': item['file'],
                'session_id': item['session_id'], 'request_id': request, 'span_id': span['span_id'],
                'passed': not missing, 'missing': missing,
                'input_had_required_values': True,
                'state_snapshots': len(record['steps']),
                'sha256': hashlib.sha256((HERE / item['file']).read_bytes()).hexdigest()})
        out['passed'] = sum(r['passed'] for r in out['runs'])
        out['total'] = len(out['runs'])
        out['verdict'] = 'PASS' if out['passed'] == out['total'] else 'FAIL'
        result['profiles'].append(out)
        (HERE / f"{cell['condition']}-regression.json").write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')
    (HERE / 'regression-results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({x['profile']: {'passed':x['passed'],'total':x['total'],'verdict':x['verdict']}
                      for x in result['profiles']},ensure_ascii=False))


if __name__ == '__main__':
    main()
