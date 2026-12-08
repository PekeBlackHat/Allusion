"""Real local model; authored passages and controlled retrieval, not a live-web benchmark."""
import json
import os
from pathlib import Path
import sys
os.environ['HF_HUB_OFFLINE']='1'
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from semantic_local import embed
from test_serendipity_intersections import CASES,scenario

if __name__=='__main__':
    output=[]
    for case in CASES:
        individual,pooled,doc,_,reports=scenario(case,encoder=embed)
        item={'topic':case[0],'individual_new_source':any(b['url']==doc.url for b in individual['bridges']),
              'joint_discoveries':pooled['audit']['joint_discoveries'],'queries':pooled['intersection_searches'],
              'map':pooled,'reports':[r.model_dump(mode='json') for r in reports]}
        output.append(item)
        print(json.dumps({k:v for k,v in item.items() if k not in {'map','reports'}}),flush=True)
        assert not item['individual_new_source']
        assert item['joint_discoveries']>=1,case[0]
        _,negative,_,_,_=scenario(case,encoder=embed,one_sided=True)
        assert not negative['audit']['joint_discoveries'],'One-sided evidence must not pass both questions'
    Path('.allusion/intersection-embedding-validation.json').write_text(json.dumps(output,indent=2),encoding='utf-8')
