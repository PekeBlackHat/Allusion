from copy import deepcopy
import unittest
from allusion import SearchResult, AllusionReport
import adaptive_research as ar
from research_retrieval import alias_queries
from test_adaptive_research import Agent, source, state


def context(doc):
    v=ar.plan(state(),[],ar.options({}));v['captures']=[doc.model_dump(mode='json')]
    return [{'id':'report','report':ar.report_for(v)}]


class ContinuityTests(unittest.TestCase):
    def test_original_and_resolved_saved_urls_reuse_one_capture(self):
        doc=source('https://doi.org/10.1234/test');doc.resolved_url='https://example.org/article'
        hits=[SearchResult(url=u,title=doc.title) for u in (doc.url,doc.resolved_url)]
        v=ar.plan(state(),context(doc),ar.options({'searches':1,'reads':2,'hops':0}))
        a=Agent(hits=hits);ar.execute(v,context(doc),a,lambda _:None)
        self.assertEqual(a.read_calls,[]);self.assertGreater(v['counters']['cache_hits'],0)
        self.assertEqual(v['counters']['accepted'],0)
        self.assertTrue(any(l['status']=='reused_saved_capture' for t in v['tasks'] for l in t['log']))

    def test_interrupted_run_uses_its_own_capture_on_other_url(self):
        doc=source('https://doi.org/10.1234/test');doc.resolved_url='https://example.org/article'
        v=ar.plan(state(),[],ar.options({'searches':1,'hops':0}));v['captures']=[doc.model_dump(mode='json')]
        v['fingerprints']=[ar.fingerprint(doc)];v['seen_urls']=[doc.resolved_url]
        a=Agent(hits=[SearchResult(url=doc.url,title=doc.title)])
        ar.execute(v,[],a,lambda _:None)
        self.assertEqual(a.read_calls,[]);self.assertEqual(len(v['captures']),1)

    def test_empty_results_do_not_abandon_untried_claims(self):
        st=state();st['claims']=[dict(deepcopy(st['claims'][0]),id=str(i),text=f'Process {i} controls transport.') for i in range(4)]
        v=ar.plan(st,[],ar.options({'searches':4,'hops':0}));a=Agent()
        ar.execute(v,[],a,lambda _:None)
        attempted={t['claim_id'] for t in v['tasks'] if t['attempts']}
        self.assertEqual(attempted,{'0','1','2','3'})
        self.assertEqual(len(a.search_calls),4)

    def test_provider_failure_is_not_empty_literature(self):
        class Broken(Agent):
            def search(self,q,max_results):raise OSError('down')
        v=ar.plan(state(),[],ar.options({'searches':8}));ar.execute(v,[],Broken(),lambda _:None)
        self.assertEqual(v['status'],'paused');self.assertEqual(v['counters']['searches'],3)
        self.assertIn('provider failure',v['reason'])

    def test_continuation_preserves_cursor_and_decisions_without_repeating_completed_search(self):
        st=state();v=ar.plan(st,[],ar.options({'searches':1,'reads':1,'hops':0}))
        a=Agent(hits=[SearchResult(url='https://a.example/p',title='pressure'),SearchResult(url='https://b.example/p',title='pressure')])
        ar.execute(v,[],a,lambda _:None)
        self.assertEqual(v['status'],'complete')
        v['tasks'][-1]['status']='rejected';v['tasks'][-2]['status']='deferred'
        frozen=deepcopy(v);new=ar.continue_plan(st,context(source('https://a.example/p')),ar.options({'searches':1,'reads':2,'hops':0}),v)
        working=next(t for t in new['tasks'] if 'hits' in t)
        self.assertEqual(working['cursor'],1);self.assertEqual(working['status'],'ready')
        self.assertNotIn(v['tasks'][-1]['id'],[t['id'] for t in new['tasks']])
        self.assertEqual(next(t for t in new['tasks'] if t['id']==v['tasks'][-2]['id'])['status'],'deferred')
        for t in new['tasks']:
            if t is not working:t['status']='deferred'
        b=Agent();ar.execute(new,context(source('https://a.example/p')),b,lambda _:None)
        self.assertEqual(b.search_calls,[]);self.assertEqual(b.read_calls,['https://b.example/p'])
        self.assertEqual(v,frozen);self.assertNotEqual(v['id'],new['id'])

    def test_human_correction_requires_a_fresh_plan(self):
        st=state();v=ar.plan(st,[],ar.options({}));st['claims'][0]['text']='Corrected relationship'
        with self.assertRaisesRegex(ValueError,'changed'):ar.continue_plan(st,[],ar.options({}),v)

    def test_unapproved_directions_stay_unapproved(self):
        st=state();v=ar.plan(st,[],ar.options({}));v['tasks'][0]['status']='proposed';v['tasks'][1]['status']='complete'
        for t in v['tasks'][2:]:t['status']='rejected'
        new=ar.continue_plan(st,[],ar.options({'automatic':True}),v)
        a=Agent();ar.execute(new,[],a,lambda _:None)
        self.assertEqual(a.search_calls,[]);self.assertEqual(new['status'],'awaiting_review')

    def test_checked_vocabulary_preserves_constraints_and_qualifies_retention(self):
        q='Compare refroidissement sans eau below 20 C'
        self.assertEqual(alias_queries(q,[['refroidissement','cooling']]),['Compare cooling sans eau below 20 C'])
        self.assertEqual(alias_queries('RFC 9000 cooling',[['cooling','refroidissement']]),[])
        st={'revision':0,'profile':{'question':'refroidissement thermique','context':'','aliases':[['refroidissement','cooling'],['thermique','thermal']]},'claims':[]}
        v=ar.plan(st,[],ar.options({'searches':1,'hops':0}))
        self.assertTrue(all(t['status']=='proposed' for t in v['tasks'] if t['kind']=='vocabulary'))
        doc=source(text='Thermal cooling reduces the temperature of a material. Experiments measure heat transport and energy balance under specified boundary conditions, with numerical results and uncertainty reported.')
        a=Agent({doc.url:doc},[SearchResult(url=doc.url,title=doc.title)])
        ar.execute(v,[],a,lambda _:None);self.assertEqual(v['counters']['accepted'],1)
        self.assertFalse(v['captures'][0].get('verified',False))


if __name__=='__main__':unittest.main()
