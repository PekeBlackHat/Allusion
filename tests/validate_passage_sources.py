"""Opt-in real-model regression against the isolated public citation imports.

Run after .allusion/test_elephant_sources.py has fetched the provided sources
and the separately labeled Tropper preview has been imported.
"""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from allusion import AllusionReport
from passage_index import PassageIndex
from semantic_local import embed


if __name__ == '__main__':
    out=Path('.allusion/elephant-source-test')
    contexts=[dict(id=key,report=AllusionReport.model_validate_json((out/(key+'.json')).read_text(encoding='utf-8')))
              for key in ['morgan','druce','tropper-preview']]
    index=PassageIndex(contexts)
    connections=index.connections(embed,progress=lambda msg:print(msg,flush=True))
    eleazar=next(b for b in connections if 'Eleazar' in b['direction'] and 'Maccabees' in b['direction'])
    assert sorted(p['provenance']['page'] for p in eleazar['evidence_pair'])==[10,26]
    for bridge in connections:
        for evidence in bridge['evidence_pair']:
            doc=next(c['report'].sources[0] for c in contexts if c['report'].sources[0].url==evidence['url'])
            p=evidence['provenance']
            body=next(page['text'] for page in doc.text_pages if page['page']==p['page']) if p['page'] else doc.text
            assert body[p['start']:p['end']]==evidence['excerpt']
    # Recheck the already retrieved live external candidates with the final
    # evidence rules. This step makes no new network or discovery claims.
    mapping=json.loads((out/'map.json').read_text(encoding='utf-8'))
    mapping['bridges']=[b for b in mapping['bridges'] if b.get('discovery_route')!='folder_source']
    mapping['warnings']=[w for w in mapping['warnings'] if not w.startswith('Passage coverage:')]
    mapping=index.attach(mapping,connections)
    assert not any('Penn Station' in b.get('direction','') for b in mapping['bridges'])
    (out/'map.json').write_text(json.dumps(mapping,ensure_ascii=False,indent=2),encoding='utf-8')
    summary=dict(index=index.audit,folder_connections=len(connections),
                 eleazar=[dict(title=p['title'],page=p['provenance']['page'],role=p['provenance']['material_kind']) for p in eleazar['evidence_pair']],
                 final_branches=len(mapping['bridges']),retained_external_leads=mapping['audit']['new_sources'])
    (out/'passage-validation.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    print(json.dumps(summary,ensure_ascii=True),flush=True)
