"""Offline ablation: real local vectors, authored evidence, no live search."""
import json
import os
from pathlib import Path
import sys

os.environ['HF_HUB_OFFLINE']='1'
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from allusion import AllusionReport, SourceDoc
from serendipity import discover
from semantic_local import embed

def report(key,topic,passage):
    return AllusionReport(topic=topic,generated_at='2026-10-25T12:00:00',query=topic,
        sources=[SourceDoc(title=topic,url='https://'+key+'.example/paper',domain=key+'.example',text=passage)],
        themes=[],niche_signals=[],mainstream_signals=[],allusions=[],observations=[],analytical_findings=[],cautions=[],markdown='# Fixture')

class OfflineAgent:
    def fetch_text(self,hit): raise AssertionError('Offline validation must not fetch sources')

def run(r,contexts=None):
    return discover(r,encoder=embed,search=lambda params:{'results':[]},web_search=False,
                    agent=OfflineAgent(),research_contexts=contexts)

def large_folder(size):
    # Four distinct subject areas with eight different questions. These are
    # authored passages, not claims of measured retrieval quality on the web.
    clusters=[
        [('Microfluidic channel pressure loss','Microfluidic channel pressure loss depends on hydraulic resistance that governs pressure gradients and fluid transport in narrow channels.'),
         ('Plant vascular fluid transport','Plant vascular fluid transport depends on hydraulic resistance that governs pressure gradients in narrow channels inside living organisms.')],
        [('Secret society membership communication','Secret society membership communication uses selective disclosure to restrict access through trusted intermediaries. Compartmentalized communication protects member identities and limits information leakage.'),
         ('Clandestine printing courier networks','Clandestine printing courier networks use selective disclosure to restrict access through trusted intermediaries. Compartmentalized communication protects courier identities and limits information leakage.')],
        [('Medieval music manuscript transmission','Medieval music manuscript transmission preserves scribal variants through repeated copying. Textual transmission follows exemplars whose shared copying errors reveal relationships among surviving witnesses.'),
         ('Classical poetry textual transmission','Classical poetry textual transmission preserves scribal variants through repeated copying. Manuscript transmission follows exemplars whose shared copying errors reveal relationships among surviving witnesses.')],
        [('Kombucha fermentation aroma development','Kombucha fermentation aroma development depends on microbial succession and metabolic cross feeding. Yeast populations release metabolites that alter bacterial growth and the production of volatile compounds.'),
         ('Sourdough fermentation microbial communities','Sourdough fermentation microbial communities depend on microbial succession and metabolic cross feeding. Yeast populations release metabolites that alter bacterial growth and the production of volatile compounds.')]]
    contexts=[];membership={}
    for i in range(size):
        group=i%len(clusters);topic,passage=clusters[group][(i//len(clusters))%2]
        key='large-'+str(i);r=report(key,topic,passage+f' This authored validation passage belongs to comparison case {i+1}.')
        contexts.append({'id':key,'report':r});membership[key]=group
    root=contexts[0]['report'].model_copy(deep=True);root.topic='Folder: Broad interdisciplinary collection';root.sources=[]
    mapping=run(root,contexts)
    found=set()
    for b in mapping['bridges']:
        group=membership[b['source_anchor']['report_id']]
        assert all(membership[rid]==group for rid in b['target_report_ids']),'Unrelated subject clusters must not be connected by generic wording'
        found.add(group)
    assert len(found)==4,f'{size}-report folder must retain all four supported subject groups'
    assert mapping['audit']['reports_represented']==size
    return {'report_count':size,'branch_count':len(mapping['bridges']),
            'subject_groups_connected':len(found),'reports_represented':mapping['audit']['reports_represented'],
            'cross_subject_false_pairs':0,'map':mapping}

if __name__=='__main__':
    examples=[
        report('channels','Microfluidic channel pressure loss','Microfluidic channel pressure loss depends on hydraulic resistance that governs pressure gradients and fluid transport in narrow channels.'),
        report('plants','Plant vascular fluid transport','Plant vascular fluid transport depends on hydraulic resistance that governs pressure gradients in narrow channels inside living organisms.'),
        report('manuscripts','Music copied in medieval manuscripts','Medieval music manuscripts record the transmission of notational practices between monastic communities. Scribes copied musical notation into parchment books for liturgical performance.')]
    individual=[run(r) for r in examples]
    composite=examples[0].model_copy(deep=True);composite.topic='Folder: Transport studies';composite.sources=[]
    pooled=run(composite,[{'id':str(i),'report':r} for i,r in enumerate(examples)])
    assert all(not r['bridges'] for r in individual),'Single reports cannot discover the other offline fixture'
    assert pooled['bridges'],'Pooling must expose a supported saved-source connection'
    for bridge in pooled['bridges']:
        assert bridge['discovery_route']=='folder_source'
        assert bridge['source_anchor']['report_id'] in {'0','1'}
        assert set(bridge['target_report_ids'])<={'0','1'},'The unrelated manuscript must not connect'
    large=[large_folder(size) for size in (12,30)]
    output={'validation':'Authored fixtures; real local embeddings; external retrieval disabled. Not a live-web accuracy benchmark.',
            'individual_branch_counts':[len(r['bridges']) for r in individual],
            'folder_branch_count':len(pooled['bridges']),'folder_map':pooled,'larger_folders':large}
    destination=Path('.allusion/folder-embedding-validation.json')
    destination.write_text(json.dumps(output,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in output.items() if k not in {'folder_map','larger_folders'}}))
    for trial in large: print(json.dumps({k:v for k,v in trial.items() if k!='map'}))
