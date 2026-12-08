"""Opt-in offline model check using constructed passages, not research evidence."""
import json
import os
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
os.environ['HF_HUB_OFFLINE']='1'
from allusion import SourceDoc
from semantic_local import embed
from serendipity import discover
from serendipity_grounding import assess_pair
from test_serendipity import empty_report, work

CASES=[
    ('Medieval pilgrimage and collective memory',
     'Collective memory develops through ritual movement and shared narratives during medieval pilgrimage.',
     'Ritual movement and shared narratives sustain collective memory in community commemorations.',
     'collective memory'),
    ('sourdough fermentation aroma',
     'Sourdough fermentation aroma depends on microbial cross-feeding and organic acids that regulate volatile compounds during fermentation.',
     'Cross-feeding between microbial communities regulates organic acids and volatile compounds during fermentation in marine communities.',
     'microbial cross-feeding'),
    ('microfluidic channel pressure loss',
     'Microfluidic channel pressure loss depends on hydraulic resistance that governs pressure gradients and fluid transport in narrow channels.',
     'Hydraulic resistance governs pressure gradients and fluid transport in narrow vascular channels in living organisms.',
     'hydraulic resistance'),
]
WRONG='An inverse problem reconstructs sparse measurements through tomography and mathematical regularization of neural parameters.'


class NoNetworkAgent:
    def fetch_text(self,hit):
        return SourceDoc(title=hit.title,url=hit.url,domain='example.org',status='fetch_failed')


if __name__=='__main__':
    folder=Path('.allusion/balanced-map-validation');folder.mkdir(parents=True,exist_ok=True)
    for index,(question,source,target,phrase) in enumerate(CASES):
        vectors=embed([question,source,target,WRONG])
        assessment=assess_pair(phrase,source,target,float(vectors[0]@vectors[2]),float(vectors[1]@vectors[2]))
        assert assessment, question
        assert assess_pair(phrase,source,WRONG,float(vectors[0]@vectors[3]),float(vectors[1]@vectors[3])) is None
        origin=work('1','Starting discipline',source)
        neighbor=work('2','Related discipline',target)
        neighbor['display_name']='Constructed comparison passage (UI test only)'
        neighbor['doi']='https://example.org/constructed-test'
        distractor=work('3','Unrelated discipline',WRONG)
        def search(params):
            if params.get('search')==question: return {'results':[origin]}
            if params.get('filter','').startswith('cites:'): return {'results':[]}
            return {'results':[neighbor,distractor]}
        report=empty_report();report.topic=question
        result=discover(report,web_search=False,search=search,agent=NoNetworkAgent())
        assert len(result['bridges'])==1, (question,result['audit'])
        assert result['bridges'][0]['work_id']==neighbor['id']
        # Preview files must never masquerade as real scholarly findings.
        result['topic']='Constructed UI test: '+question
        result['bridges'][0]['work_id']=''
        result['bridges'][0]['evidence_origin']='Constructed test passage, not a publication'
        result['bridges'][0]['source_anchor']['url']='https://example.org/constructed-source'
        result['bridges'][0]['source_anchor']['title']='Constructed starting passage (test only)'
        (folder/f'offline-{index}.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
        print(question,assessment['tier'],'accepted; unrelated passage rejected',flush=True)
