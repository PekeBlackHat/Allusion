"""Repeatable authored-fixture benchmark; not a measured live-web accuracy claim."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from allusion import SourceDoc
from historical_sources import assess_source


def evaluate():
    cases = json.loads(Path(__file__).with_name('source_accuracy_cases.json').read_text(encoding='utf-8'))
    rows = []
    for case in cases:
        doc = SourceDoc(title=case['title'], text=case['text'], status=case.get('status', 'ok'),
                        url='https://example.org/'+case['id'], domain=case.get('domain', 'example.org'),
                        source_metadata=case.get('metadata', {}))
        result = assess_source(doc, case['question'])
        rows.append((case, doc, result))
    return rows


if __name__ == '__main__':
    rows = evaluate()
    correct = sum(a.label == c['expected'] for c, _, a in rows)
    supported_correct = sum(a.evidence_supported == c['supported'] for c, _, a in rows)
    print(f'Role agreement: {correct}/{len(rows)}; evidence decisions: {supported_correct}/{len(rows)}')
    for kind in ('primary', 'secondary'):
        returned = [(c, a) for c, _, a in rows if a.evidence_supported and a.label == kind]
        positives = sum(c['supported'] and c['expected'] == kind for c, _, _ in rows)
        true = sum(c['supported'] and c['expected'] == kind for c, a in returned)
        print(f'{kind}: supported precision {true}/{len(returned)}, recall {true}/{positives}')
    for c, _, a in rows:
        if a.label != c['expected'] or a.evidence_supported != c['supported']:
            print(f"FAIL {c['id']}: {a.label}, supported={a.evidence_supported}; {c['rationale']}")
    sys.exit(0 if correct == supported_correct == len(rows) else 1)
