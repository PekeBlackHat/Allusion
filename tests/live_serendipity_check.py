"""Opt-in public-search check. Writes results outside the user's research archive."""
import argparse
import json
from pathlib import Path
import sys
from hashlib import sha256

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from allusion import AllusionReport, AllusionAgent, SearchResult, SourceDoc
from serendipity import discover, openalex

parser=argparse.ArgumentParser()
parser.add_argument('reports',nargs='*',help='Explicitly authorized saved data.json paths; originals are not changed.')
parser.add_argument('--synthetic',action='store_true',help='Use invented, non-personal test questions; do not read saved reports.')
parser.add_argument('--record',action='store_true',help='Record public test retrievals for an offline replay; synthetic topics only.')
parser.add_argument('--replay',action='store_true',help='Replay recorded synthetic retrievals without network access.')
args=parser.parse_args()
if (args.record or args.replay) and not args.synthetic: parser.error('Recording and replay are restricted to synthetic topics.')
output=Path('.allusion/grounded-map-validation');output.mkdir(parents=True,exist_ok=True)
cases=[]
if args.synthetic:
    for index,topic in enumerate(['Moss water retention during drought','Medieval pilgrimage and collective memory']):
        cases.append((f'synthetic-{index}',AllusionReport(topic=topic,generated_at='',query=topic,sources=[],themes=[],niche_signals=[],mainstream_signals=[],allusions=[],observations=[],analytical_findings=[],cautions=[],markdown='')))
else:
    cases=[(Path(filename).parent.name,AllusionReport.model_validate_json(Path(filename).read_text(encoding='utf-8'))) for filename in args.reports]
for name,report in cases:
    print('CHECK:',report.topic,flush=True)
    if args.record or args.replay:
        cache=Path('.allusion/web-map-retrievals')/name;cache.mkdir(parents=True,exist_ok=True)
        def recorded(kind,key,fetch):
            path=cache/(kind+'-'+sha256(key.encode()).hexdigest()+'.json')
            if args.replay:
                if not path.exists(): return [] if kind=='search' else {'results':[]} if kind=='scholar' else None
                data=json.loads(path.read_text(encoding='utf-8'))
                if 'error' in data: raise RuntimeError(data['error'])
                return data['value']
            try: value=fetch()
            except Exception as exc:
                path.write_text(json.dumps({'error':str(exc)}),encoding='utf-8');raise
            path.write_text(json.dumps({'value':value},ensure_ascii=False),encoding='utf-8')
            return value
        class RecordedAgent(AllusionAgent):
            def search(self,query,max_results=6):
                raw=recorded('search',query,lambda:[r.model_dump() for r in super(RecordedAgent,self).search(query,max_results)])
                return [SearchResult.model_validate(r) for r in raw]
            def fetch_text(self,hit):
                raw=recorded('page',hit.url,lambda:super(RecordedAgent,self).fetch_text(hit).model_dump())
                return SourceDoc.model_validate(raw) if raw else SourceDoc(title=hit.title,url=hit.url,domain='',status='fetch_failed')
        agent=RecordedAgent(delay_seconds=0,timeout=10)
        try:
            result=discover(report,progress=lambda message:print(message,flush=True),agent=agent,
                search=lambda params:recorded('scholar',json.dumps(params,sort_keys=True),lambda:openalex(params)))
        finally: agent.session.close()
    else:
        result=discover(report,progress=lambda message:print(message,flush=True))
    target=output/(name+'.json')
    target.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'topic':report.topic,'phrases':[t['query'] for t in result['translations']],
        'bridges':[(b['field'],b['title']) for b in result['bridges']],
        'audit':result['audit'],'warnings':result['warnings']},ensure_ascii=True),flush=True)
