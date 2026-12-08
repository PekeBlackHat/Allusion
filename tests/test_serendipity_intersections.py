"""Controlled discovery ablations. Invented passages and retrieval, no live web."""
import unittest
from unittest.mock import Mock
import numpy as np

from allusion import SourceDoc, SearchResult
from serendipity import discover
from serendipity_intersections import plan_intersections
from research_folders import branch_name_key
from test_serendipity import empty_report, work

CASES=[
 ('Secret society initiation rituals',
  'Secret society initiation rituals regulate selective disclosure of membership information. Trusted intermediaries protect identities while limiting information leakage through compartmentalized communication.',
  'Clandestine printing courier networks',
  'Clandestine printing courier networks rely on brokerage networks to carry restricted information. Trusted intermediaries protect identities while limiting information leakage through compartmentalized communication.'),
 ('Microfluidic channel pressure loss',
  'Microfluidic channel pressure loss depends on hydraulic resistance. Pressure gradients drive fluid transport through narrow channels, with wall friction limiting flow rates.',
  'Plant vascular fluid transport',
  'Plant vascular fluid transport responds to embolism repair. Pressure gradients drive fluid transport through narrow channels, with tissue damage limiting flow rates.'),
 ('Kombucha fermentation aroma development',
  'Kombucha fermentation aroma development involves ester biosynthesis. Microbial succession alters volatile compounds as yeast populations release metabolites during fermentation.',
  'Sourdough fermentation microbial communities',
  'Sourdough fermentation microbial communities involve bacterial acidification. Microbial succession alters volatile compounds as yeast populations release metabolites during fermentation.')]


def vectors(texts): return np.array([[1.,0.] for _ in texts])


def scenario(case=CASES[0],encoder=vectors,one_sided=False,known=False,relaxed=False,focus=''):
    left,source_a,right,source_b=case
    reports=[]
    for i,(topic,passage) in enumerate(((left,source_a),(right,source_b))):
        r=empty_report();r.topic=topic
        r.sources=[SourceDoc(title=topic,url=f'https://saved{i}.example/paper',domain=f'saved{i}.example',text=passage)]
        reports.append(r)
    new_text=source_a+' A comparative analysis examines additional settings.' if one_sided else source_a+' '+source_b+' A comparative analysis examines how these processes interact and where their assumptions differ.'
    new_doc=SourceDoc(title='A comparative source outside the saved folder',url='https://discovery.example/paper',domain='discovery.example',text=new_text)
    if known:
        # Beyond the per-report source sampling limit; still cannot be called new.
        reports[0].sources += [SourceDoc(title='Unavailable',url=f'https://unused{i}.example/paper',domain='unused.example',status='fetch_failed') for i in range(12)]
        reports[0].sources.append(new_doc)
    searches=[]
    def search(query,max_results):
        searches.append(query)
        # Our controlled index only exposes this result for a two-clue query.
        # Individual questions and single-phrase expansion cannot retrieve it.
        eligible=(query.count('"')==0 and 'brokerage networks' in query and 'selective disclosure' in query) if relaxed else query.count('"')==4
        return [SearchResult(title=new_doc.title,url=new_doc.url,snippet=new_text)] if eligible else []
    agent=Mock();agent.search_warnings=[];agent.fetch_text.return_value=new_doc
    def run(contexts=None):
        root=reports[0].model_copy(deep=True)
        if contexts: root.sources=[];root.topic='Folder: neutral label'
        return discover(root,focus,encoder=encoder,search=lambda params:{'results':[]},web_search=search,agent=agent,research_contexts=contexts)
    individual=run()
    pooled=run([{'id':str(i),'report':r} for i,r in enumerate(reports)])
    return individual,pooled,new_doc,searches,reports


class IntersectionTests(unittest.TestCase):
    def test_shared_focus_preserves_both_original_questions(self):
        _,mapping,_,_,_=scenario(focus='Trusted intermediaries protect identities')
        self.assertTrue(any(b.get('intersection') for b in mapping['bridges']))
        self.assertEqual(set(mapping['intersection_searches'][0]['questions']),{CASES[0][0],CASES[0][2]})

    def test_joint_branch_name_does_not_transfer_to_different_secondary_evidence(self):
        _,mapping,_,_,_=scenario()
        branch=next(b for b in mapping['bridges'] if b.get('intersection'))
        key=branch_name_key(branch)
        branch['intersection']['evidence'][1]['source']['url']='https://different.example/paper'
        self.assertNotEqual(key,branch_name_key(branch))

    def test_wider_combined_search_runs_even_when_saved_sources_already_connect(self):
        individual,pooled,doc,queries,_=scenario(relaxed=True)
        self.assertFalse(any(b['url']==doc.url for b in individual['bridges']))
        self.assertTrue(any(b.get('intersection') for b in pooled['bridges']))
        self.assertGreater(pooled['audit']['intersection_wider_searches'],0)

    def test_combined_clues_find_new_source_that_single_question_misses(self):
        for case in CASES:
            with self.subTest(topic=case[0]):
                individual,pooled,doc,queries,_=scenario(case)
                self.assertFalse(any(b['url']==doc.url for b in individual['bridges']))
                joint=[b for b in pooled['bridges'] if b.get('intersection')]
                self.assertTrue(joint)
                self.assertEqual(joint[0]['url'],doc.url);self.assertTrue(joint[0]['new_to_folder'])
                evidence=joint[0]['intersection']['evidence']
                self.assertEqual({e['source']['report_id'] for e in evidence},{'0','1'})
                for e in evidence:
                    self.assertIn(e['excerpt'],doc.text)
                    self.assertIn(e['phrase'],e['source']['excerpt'])
                self.assertEqual(pooled['bridges'][0]['url'],doc.url)
                self.assertLessEqual(pooled['audit']['web_searches'],24)
                self.assertLessEqual(pooled['audit']['web_reads'],64)

    def test_one_sided_evidence_cannot_become_joint_discovery(self):
        _,pooled,_,_,_=scenario(one_sided=True)
        self.assertFalse(any(b.get('intersection') for b in pooled['bridges']))

    def test_unsampled_saved_url_is_not_a_new_discovery(self):
        _,pooled,_,_,_=scenario(known=True)
        self.assertFalse(any(b.get('intersection') or b.get('new_to_folder') for b in pooled['bridges']))

    def test_duplicate_questions_and_unrelated_sources_do_not_plan_combinations(self):
        seeds=[dict(report_id=str(i),url=f'https://{i}.example/',question='Same question',
                    excerpt=case[1],similarity=.9) for i,case in enumerate(CASES[:2])]
        lookup={s['excerpt']:np.array([1.,0.]) for s in seeds}
        self.assertEqual(plan_intersections(seeds,lookup),[])
        seeds[1]['question']='A completely different question'
        self.assertEqual(plan_intersections(seeds,lookup),[])

    def test_adaptive_sources_keep_distinct_search_threads_under_one_project_question(self):
        left,a,right,b=CASES[0]
        seeds=[dict(report_id=str(i),url=f'https://{i}.example/',question='How do organizations protect information?',
                    discovery_query=query,excerpt=passage,similarity=.9)
               for i,(query,passage) in enumerate(((left,a),(right,b)))]
        lookup={s['excerpt']:np.array([1.,0.]) for s in seeds}
        plans=plan_intersections(seeds,lookup)
        self.assertTrue(plans)
        self.assertEqual(plans[0]['seeds'][0]['question'],'How do organizations protect information?')
        seeds[1]['discovery_query']=left
        self.assertFalse(plan_intersections(seeds,lookup))

    def test_scholarly_citation_trail_still_requires_passage_evidence(self):
        r=empty_report();r.topic=CASES[1][0]
        root=work('111','Fluid mechanics',CASES[1][1]);target=work('222','Biology',CASES[1][1]+' A comparison concerns plant tissues.')
        calls=[]
        def search(params):
            calls.append(params)
            if params.get('search')==r.topic:return {'results':[root]}
            if params.get('filter','').startswith('cited_by:'):return {'results':[target]}
            return {'results':[]}
        agent=Mock();agent.fetch_text.return_value=SourceDoc(title='Unavailable',url=target['doi'],domain='doi.org',status='fetch_failed')
        value=discover(r,encoder=vectors,search=search,web_search=False,agent=agent,research_contexts=[{'id':'one','report':r}])
        self.assertTrue(any(b['discovery_route']=='citation_trail' for b in value['bridges']))
        self.assertEqual(value['audit']['citation_searches'],2)


if __name__=='__main__': unittest.main()
