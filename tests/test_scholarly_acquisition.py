import unittest
from copy import deepcopy
import numpy as np
import requests
import tempfile
from pathlib import Path
from unittest.mock import patch

from adaptive_research import options, AdaptiveStore
from scholarly_acquisition import (Providers, plan_branches, execute_acquisition, doi, retry_after,
                                    acquisition_task, validate_capture, independence)
from scholarly_acquisition import screen_captures, attach_work, title_match
from test_adaptive_research import Agent, state, source


def mapping():
    a=source('https://old.example/a');b=source('https://old.example/b',text=a.text+' An alternative experiment assesses uncertainty.')
    return dict(problem='Hydraulic resistance pressure loss',warnings=[],bridges=[dict(id='one',title='Hydraulic resistance measurements',url=b.url,
        mechanism='hydraulic resistance',direction='Hydraulic resistance',excerpt=b.text,evidence_tier='supported',source_anchor=dict(title=a.title,url=a.url,excerpt=a.text))])


def run_state():return plan_branches(state(),[],options({'automatic':True,'hops':2}),mapping(),['one'])
def vectors(texts):return np.array([[1.,0.] for _ in texts])
def response(payload=None,status=200,headers=None):
    import json
    r=requests.Response();r.status_code=status;r.headers.update(headers or {});r._content=json.dumps(payload or {}).encode();return r
def record(identifier='10.1234/a',refs=()):return {'DOI':identifier,'title':['Hydraulic resistance measurements'],'author':[{'given':'A','family':'Scholar'}],
    'URL':'https://doi.org/'+identifier,'reference':[{'DOI':d} for d in refs]}


class ScholarlyTests(unittest.TestCase):
    def test_generic_institution_title_does_not_identify_an_unrelated_work(self):
        self.assertFalse(title_match('Regional Science Museum','A catalogue of antique furniture in the Regional Science Museum collection'))
        self.assertTrue(title_match('Hydraulic resistance measurements','Hydraulic resistance measurements in narrow channels'))

    def test_flattened_keyword_index_is_saved_for_review_not_passage_evidence(self):
        value=run_state();doc=source(text=' '.join(['hydraulic resistance pressure gradients narrow channels']*20))
        value['captures']=[doc.model_dump(mode='json')]
        value['tasks']=[acquisition_task('read',value['question'],url=doc.url,branch_ids=['one'])]
        screen_captures(value,vectors)
        self.assertEqual(value['captures'],[])
        self.assertEqual(value['excluded_captures'][0]['reason'],'insufficient_passage_structure')
        self.assertEqual(value['excluded_captures'][0]['source']['text'],doc.text)

    def test_exact_doi_mismatch_is_rejected_and_cached(self):
        value=run_state();calls=[]
        def fetch(*a,**k):calls.append(a);return response({'message':record('10.1234/wrong')})
        client=Providers(value,lambda:None,fetch,lambda:100)
        self.assertEqual(client.request('crossref','https://doi.org/10.1234/right')['records'],[])
        self.assertEqual(client.request('crossref','https://doi.org/10.1234/right')['records'],[])
        self.assertEqual(len(calls),1)
        self.assertEqual(value['metadata_log'][0]['identifier_rejections'],['10.1234/wrong'])

    def test_retry_after_and_cached_response_survive_serialization(self):
        import json
        value=run_state();stamp=[100]
        client=Providers(value,lambda:None,lambda *a,**k:response(status=429,headers={'Retry-After':'120'}),lambda:stamp[0])
        first=client.request('crossref','10.1234/a')
        self.assertEqual(first['retry_at'],220)
        value=json.loads(json.dumps(value));calls=[]
        def recovered(*a,**k):calls.append(a);return response({'message':record()})
        client=Providers(value,lambda:None,recovered,lambda:stamp[0])
        self.assertEqual(client.request('crossref','10.1234/a')['status'],'waiting');self.assertFalse(calls)
        stamp[0]=221;self.assertTrue(client.request('crossref','10.1234/a')['records'])
        client.request('crossref','10.1234/a');self.assertEqual(len(calls),1)
        self.assertEqual(value['counters']['metadata_requests'],2)

    def test_http_date_retry_and_identifier_punctuation(self):
        self.assertEqual(retry_after('Thu, 01 Jan 1970 00:02:00 GMT',100),20)
        self.assertEqual(doi('https://doi.org/10.1234/ABC.'),'10.1234/abc')
        self.assertEqual(doi('(https://doi.org/10.1234/test(2))'),'10.1234/test(2)')

    def test_fallback_and_recursive_references_keep_budgets(self):
        value=run_state();value['tasks']=[acquisition_task('metadata','10.1234/a',provider='crossref',branch_ids=['one'])]
        tick=[100];urls=[]
        def fetch(url,**kwargs):
            tick[0]+=2;urls.append(url)
            if 'europepmc' in url:return response({'resultList':{'result':[]}})
            return response({'message':record('10.1234/b',['10.1234/a']) if '10.1234%2Fb' in url else record(refs=['10.1234/b'])})
        agent=Agent();execute_acquisition(value,[],agent,lambda v:None,transport=fetch,epoch=lambda:tick[0],encoder=vectors)
        self.assertEqual(len(value['works']),2)
        self.assertTrue(value['citation_edges'])
        self.assertLessEqual(value['counters']['metadata_requests'],value['settings']['metadata_requests'])
        self.assertTrue(any('europepmc' in u for u in urls))
        self.assertEqual(len(urls),len(set(urls)))

    def test_blocked_provider_does_not_block_repository_fallback(self):
        value=run_state();value['tasks']=[acquisition_task('metadata','10.1234/a',provider=p,branch_ids=['one']) for p in ('crossref','europepmc')]
        def fetch(url,**kwargs):
            if 'crossref' in url:return response(status=429,headers={'Retry-After':'300'})
            return response({'resultList':{'result':[{'doi':'10.1234/a','id':'1','source':'MED','title':'Hydraulic resistance measurements','pmcid':'PMC123'}]}})
        execute_acquisition(value,[],Agent(),lambda v:None,transport=fetch,epoch=lambda:100,encoder=vectors)
        self.assertEqual(value['status'],'paused')
        self.assertIn('10.1234/a',value['works'])
        self.assertTrue(any(l['access']=='repository_full_text' for l in value['works']['10.1234/a']['locations']))

    def test_two_sides_require_evidence_and_never_verify_truth(self):
        value=run_state();doc=source()
        checks=validate_capture(doc,value['branch_reviews'],value['question'],vectors)
        self.assertTrue(checks[0]['passage_checks_satisfied'])
        self.assertEqual(checks[0]['relationship_status'],'proposed')
        self.assertEqual(checks[0]['sides'][0]['provenance']['page'],3)
        value['branch_reviews'][0]['snapshot']['excerpt']='Volcanic activity and mineral composition govern mountain growth.'
        self.assertFalse(validate_capture(doc,value['branch_reviews'],value['question'],vectors)[0]['passage_checks_satisfied'])

    def test_copies_shared_authors_and_distinct_urls_do_not_prove_independence(self):
        a=source();b=source('https://mirror.example/a');a.text+=' '.join('term'+str(i) for i in range(80));b.text=a.text
        self.assertEqual(independence(b,[a],{})['related'][0]['reason'],'copied_text')
        unrelated=source(url='https://another.edu/unrelated',text='Unrelated laboratory methods.')
        unrelated.title='Unrelated laboratory methods'
        self.assertEqual(independence(unrelated,[a],{})['status'],'independence_unknown')
        long_title='A detailed investigation of hydraulic resistance in narrow channels'
        a.title=long_title;b.title=long_title;b.text='Different description from a different source.'
        self.assertEqual(independence(b,[a],{})['related'][0]['reason'],'matching_title_requires_identity_review')
        a.title='First paper';b.title='Second paper'
        a.supplied_source['doi']='10.1234/a';b.supplied_source['doi']='10.1234/b'
        works={'10.1234/a':dict(authors=['A Scholar'],references=[]),'10.1234/b':dict(authors=['A Scholar'],references=[])}
        self.assertEqual(independence(b,[a],works)['related'][0]['reason'],'shared_authors')
        works['10.1234/b'].update(authors=['B Scholar'],references=['10.1234/a'])
        self.assertEqual(independence(b,[a],works)['related'][0]['reason'],'citation_link')

    def test_pause_resume_does_not_repeat_completed_capture(self):
        value=run_state();value['tasks']=[acquisition_task('read',value['question'],url='https://a.example/p',branch_ids=['one'])]
        a=Agent();value['settings']['hops']=0
        execute_acquisition(value,[],a,lambda v:None,control=lambda:len(a.read_calls)>0,encoder=vectors)
        # Fetch and validation checkpoint before honoring the cooperative pause.
        value['status']='running'
        execute_acquisition(value,[],a,lambda v:None,encoder=vectors)
        self.assertEqual(len(a.read_calls),1)

    def test_domain_neutral_planning_and_invalid_branch(self):
        for question in ['Secret society initiation','Microfluidic transport','Fermentation aroma']:
            s=state();s['profile']['question']=question
            value=plan_branches(s,[],options({}),mapping(),['one'])
            self.assertEqual(value['question'],question)
            self.assertTrue(value['branch_reviews']);self.assertFalse(any(t['status']=='working' for t in value['tasks']))
        with self.assertRaises(ValueError):plan_branches(state(),[],options({}),mapping(),['missing'])

    def test_sqlite_reopen_preserves_cooldown_queue_and_owner_isolation(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'state.sqlite3';store=AdaptiveStore(path);folder=store.create('alice','Project')
            v=run_state();v['provider_state']={'crossref':{'not_before':999,'failures':1}}
            v['metadata_cache']={'crossref:10.1234/a':[{'doi':'10.1234/a'}]}
            store.create_run('alice',folder,v)
            reopened=AdaptiveStore(path).get_run('alice',folder,v['id'])
            self.assertEqual(reopened['provider_state'],v['provider_state'])
            self.assertEqual(reopened['metadata_cache'],v['metadata_cache'])
            self.assertEqual(reopened['branch_reviews'],v['branch_reviews'])
            with self.assertRaises(FileNotFoundError):store.get_run('bob',folder,v['id'])

    def test_irrelevant_citation_capture_is_preserved_in_audit_not_report(self):
        value=run_state();bad=source(text='A medieval king reigned over a kingdom and went to war with an army. Chronicles record a succession dispute and the royal family history.')
        value['captures']=[bad.model_dump(mode='json')];value['tasks']=[acquisition_task('read',value['question'],url=bad.url,branch_ids=['one'])]
        screen_captures(value,vectors)
        self.assertEqual(value['captures'],[])
        self.assertEqual(value['excluded_captures'][0]['source']['text'],bad.text)
        self.assertEqual(value['branch_reviews'][0]['status'],'unresolved')

    def test_new_plan_reuses_recent_metadata_without_resetting_cooldown(self):
        import time
        prior=run_state();prior['metadata_cache']={'crossref:10.1234/a':[{'doi':'10.1234/a'}]}
        prior['metadata_log']=[dict(provider='crossref',query='10.1234/a',status='returned',at=time.time())]
        prior['provider_state']={'europepmc':dict(not_before=time.time()+300,failures=1)}
        value=plan_branches(state(),[],options({}),mapping(),['one'],prior)
        self.assertEqual(value['metadata_cache'],prior['metadata_cache'])
        self.assertEqual(value['provider_state'],prior['provider_state'])
        value['provider_state']['europepmc']['failures']=9
        self.assertEqual(prior['provider_state']['europepmc']['failures'],1)
        third=plan_branches(state(),[],options({}),mapping(),['one'],value)
        self.assertEqual(third['metadata_cache'],prior['metadata_cache'])

    def test_repository_search_hit_does_not_inherit_registry_identity(self):
        work=dict(doi='10.1234/a',title='Hydraulic resistance measurements',provider='Crossref',locations=[dict(url='https://publisher.example/paper')])
        doc=source(url='https://repository.example/search')
        task=acquisition_task('read',url=doc.url,origin=dict(work_id=work['doi']))
        attach_work(doc,task,{work['doi']:work})
        self.assertNotIn('doi',doc.supplied_source)
        self.assertEqual(doc.supplied_source['candidate_work']['identity'],'unconfirmed_repository_search_hit')
        task['url']='https://publisher.example/paper'
        attach_work(doc,task,{work['doi']:work})
        self.assertEqual(doc.supplied_source['doi'],work['doi'])

    def test_nonliteral_display_label_does_not_prevent_source_specific_checks(self):
        value=run_state();value['branch_reviews'][0]['snapshot']['mechanism']='Pressure · Transport'
        checks=validate_capture(source(),value['branch_reviews'],value['question'],vectors)
        self.assertTrue(checks[0]['passage_checks_satisfied'])
        for clue,side in zip(checks[0]['clues'],[value['branch_reviews'][0]['snapshot']['source_anchor'],value['branch_reviews'][0]['snapshot']]):
            self.assertIn(clue.casefold(),side['excerpt'].casefold())

    def test_recheck_uses_captured_text_without_network_or_budget_reset(self):
        value=run_state();doc=source();value['captures']=[doc.model_dump(mode='json')]
        value['tasks']=[acquisition_task('read',value['question'],url=doc.url,branch_ids=['one'])]
        value.update(recheck_only=True,status='running');value['counters'].update(metadata_requests=5,reads=3)
        agent=Agent()
        execute_acquisition(value,[],agent,lambda v:None,transport=lambda *a,**k:self.fail('Unexpected network'),encoder=vectors)
        self.assertEqual(agent.read_calls,[]);self.assertEqual(agent.search_calls,[])
        self.assertEqual(value['counters']['metadata_requests'],5);self.assertEqual(value['counters']['reads'],3)
        self.assertEqual(value['status'],'complete');self.assertEqual(len(value['captures']),1)
