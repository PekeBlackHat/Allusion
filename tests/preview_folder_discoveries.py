"""Preview actual local-model outputs on authored fixtures, in a temporary archive."""
import copy
import json
from pathlib import Path
import sys
import tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import server
from allusion import AllusionReport

if __name__=='__main__':
    trials=json.loads(Path('.allusion/intersection-embedding-validation.json').read_text(encoding='utf-8'))
    with tempfile.TemporaryDirectory(prefix='allusion-discoveries-preview-') as root:
        server.ARCHIVE=Path(root)
        for index,trial in enumerate(trials):
            ids=[]
            for i,raw in enumerate(trial['reports']):
                rid=f'case-{index}-{i}';ids.append(rid);target=server.ARCHIVE/rid;target.mkdir()
                (target/'data.json').write_text(AllusionReport.model_validate(raw).model_dump_json(),encoding='utf-8')
            name=['Hidden networks','Living waterways','Microbial flavors'][index]
            key=server.folder_store().create('local',name,ids);folder=server.folder_store().get('local',key)
            mapping=trial['map'];mapping['collection']={'name':name,'report_ids':ids,'focus':''}
            for bridge in mapping['bridges']:
                for source in [bridge['source_anchor']]+[e['source'] for e in bridge.get('intersection',{}).get('evidence',[])]:
                    source['report_id']=ids[int(source['report_id'])]
            server.folder_store().save_map('local',key,folder['revision'],mapping)
        def mapping(*args,**kwargs):
            topic=kwargs['research_contexts'][0]['report'].topic
            return copy.deepcopy(next(t['map'] for t in trials if any(r['topic']==topic for r in t['reports'])))
        server.discover_serendipity=mapping
        server.main()
