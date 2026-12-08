"""Real local model, authored sources, controlled retrieval; no live-web accuracy claim."""
import os,json,sys
from pathlib import Path
os.environ['HF_HUB_OFFLINE']='1'
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from semantic_local import embed
from scholarly_acquisition import plan_branches,validate_capture,independence
from adaptive_research import options
from allusion import SourceDoc
from test_serendipity_intersections import CASES

out=[]
for case,phrase in zip(CASES,['trusted intermediaries','pressure gradients','volatile compounds']):
    left,a,right,b=case
    question=left+' and '+right
    branch=dict(id='case',title=right,url='https://b.example/paper',excerpt=b,mechanism=phrase,evidence_tier='supported',
                question=right,source_anchor=dict(title=left,url='https://a.example/paper',excerpt=a,question=left))
    state=dict(revision=0,profile=dict(question=question,context='',aliases=[]),claims=[])
    value=plan_branches(state,[],options({}),dict(problem=question,bridges=[branch]),['case'])
    body=a+' '+b
    doc=SourceDoc(title='Comparative research',url='https://new.example/paper',domain='new.example',text=body,text_pages=[dict(page=4,text=body,complete=True)])
    positive=validate_capture(doc,value['branch_reviews'],question,embed)
    wrong=SourceDoc(title='Unrelated archive',url='https://other.example/paper',domain='other.example',text='The catalogue lists royal weddings, dynastic succession and diplomatic gifts. The estate inventory gives household expenditure and the names of foreign ambassadors.')
    negative=validate_capture(wrong,value['branch_reviews'],question,embed)
    assert positive[0]['passage_checks_satisfied'],(left,positive)
    assert not negative[0]['passage_checks_satisfied'],left
    assert positive[0]['relationship_status']=='proposed'
    assert positive[0]['sides'][0]['provenance']['page']==4
    out.append(dict(topic=left,positive_passage_checks=True,unrelated_rejected=True,relationship='proposed',page_provenance=True))
Path('.allusion/acquisition-embedding-validation.json').write_text(json.dumps(out,indent=2))
print(json.dumps(out))
