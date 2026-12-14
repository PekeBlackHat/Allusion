from copy import deepcopy
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import adaptive_research as ar
import server
from research_trails import branch_memory
from allusion import SearchResult
from test_adaptive_research import state, source, Agent
import test_research_folders as fixtures


def fixture(question='Hydraulic resistance pressure loss'):
    s=state();s['profile'].update(question=question,context='Use original measurements; retain uncertainty.',aliases=[['flow','flux']])
    s['claims'][0]['review']={'verdict':'mixed','note':'Counterevidence remains.'}
    v=ar.plan(s,[],ar.options({'hops':0}))
    v['search_log']=[dict(query=question,status='returned',task_id=v['tasks'][0]['id'])]
    v['captures']=[source().model_dump(mode='json')]
    r=ar.report_for(v)
    return s,v,[{'id':'parent','report':r}]


class LineageTests(unittest.TestCase):
    def test_modes_and_domains_preserve_context_without_mutation(self):
        for objective in ('Book history: marginalia in printed herbals',
                          'Hydraulic resistance pressure loss','Sleep and memory consolidation','Oral history and urban migration'):
            for mode in ('narrow','redirect','challenge','expand'):
                with self.subTest(objective=objective,mode=mode):
                    s,old,contexts=fixture(objective);before=deepcopy((s,old,contexts[0]['report'].model_dump()))
                    v=ar.refine_plan(s,contexts,ar.options({}), 'parent',objective,objective+' comparative evidence',mode,old)
                    m=v['research_memory'];l=m['lineage']
                    self.assertEqual(m['parent_report_id'],'parent');self.assertEqual(l['objective'],objective)
                    self.assertEqual(l['constraints'],s['profile']['context']);self.assertEqual(l['aliases'],s['profile']['aliases'])
                    self.assertEqual(l['claims'][0]['review']['verdict'],'mixed');self.assertTrue(l['evidence']);self.assertTrue(l['unresolved'])
                    self.assertEqual(v['status'],'planned');self.assertEqual(v['counters']['searches'],0)
                    self.assertEqual((s,old,contexts[0]['report'].model_dump()),before)
                    self.assertFalse(any(t['claim_id'] for t in v['tasks']))

    def test_recorded_direction_and_project_membership_required(self):
        s,old,c=fixture()
        for parent,direction,question,mode in [('other',s['profile']['question'],'new question','narrow'),('parent','invented','new question','narrow'),('parent',s['profile']['question'],s['profile']['question'],'narrow'),('parent',s['profile']['question'],'new question','invented')]:
            with self.assertRaises(ValueError):ar.refine_plan(s,c,ar.options({}),parent,direction,question,mode)

    def test_saved_sources_are_reused_not_reported_as_new_evidence(self):
        s,old,c=fixture();v=ar.refine_plan(s,c,ar.options({'searches':1,'hops':0}), 'parent',s['profile']['question'],'Hydraulic resistance pressure loss experiments','challenge',old)
        agent=Agent(hits=[SearchResult(url=source().url,title=source().title)])
        ar.execute(v,c,agent,lambda _:None)
        self.assertEqual(agent.read_calls,[]);self.assertEqual(v['counters']['accepted'],0);self.assertEqual(v['counters']['cache_hits'],1)
        r=ar.report_for(v);self.assertEqual(r.research_memory.parent_report_id,'parent');self.assertFalse(r.sources)
        self.assertTrue(r.research_memory.lineage['evidence']);self.assertIn('Project objective:',r.markdown)
        m=branch_memory('child',r);self.assertEqual(m.lineage['objective'],s['profile']['question']);self.assertEqual(m.depth,2)

    def test_matching_cached_queries_and_legacy_repeats(self):
        s,old,c=fixture();q='Hydraulic resistance comparison'
        cached=ar.task('objective',q,'fixture');cached.update(hits=[],cursor=0,status='complete');old['tasks'].append(cached)
        old['search_log'].append(dict(query=q,status='returned',task_id=cached['id']))
        c[0]['report'].search_queries.append(q)
        v=ar.refine_plan(s,c,ar.options({'searches':1,'hops':0}), 'parent',s['profile']['question'],q,'expand',old)
        self.assertEqual(v['tasks'][0]['hits'],[])
        v['tasks']=v['tasks'][:1];agent=Agent();ar.execute(v,c,agent,lambda _:None)
        self.assertEqual(agent.search_calls,[])
        v=ar.refine_plan(s,c,ar.options({}), 'parent',s['profile']['question'],q,'expand')
        self.assertEqual(v['tasks'][0]['status'],'deferred')

    def test_stale_context_blocks_execution_and_continuations_keep_child_question(self):
        s,old,c=fixture();v=ar.refine_plan(s,c,ar.options({}), 'parent',s['profile']['question'],'Hydraulic resistance measurement limits','challenge',old)
        ar.validate_refinement(v,s,c)
        with self.assertRaises(ValueError):ar.validate_refinement(v,s,[])
        altered=deepcopy(c);altered[0]['report'].sources[0].text+=' Changed capture.'
        with self.assertRaises(ValueError):ar.validate_refinement(v,s,altered)
        changed=deepcopy(s);changed['profile']['context']='Changed constraint'
        with self.assertRaises(ValueError):ar.validate_refinement(v,changed,c)
        child=ar.continue_plan(s,c,ar.options({}),v)
        self.assertEqual(child['question'],v['question']);self.assertEqual(child['research_memory'],v['research_memory'])


class LineageApiTests(unittest.TestCase):
    setUp=fixtures.FolderApiTests.setUp
    tearDown=fixtures.FolderApiTests.tearDown
    request=fixtures.FolderApiTests.request
    create=fixtures.FolderApiTests.create

    def prepare(self):
        s,old,c=fixture();parent=c[0]['report'];(self.root/'alpha'/'data.json').write_text(parent.model_dump_json(),encoding='utf-8')
        key=self.create();server.investigation_store().mutate('local',key,0,'profile',s['profile'],[])
        payload=dict(action='refine',folder_id=key,parent_report_id='alpha',direction=s['profile']['question'],question='Hydraulic resistance experimental uncertainty',mode='challenge',searches=1,hops=0)
        return key,payload

    def test_prepare_requires_separate_start_and_keeps_original_records(self):
        key,payload=self.prepare();parent=(self.root/'alpha'/'data.json').read_bytes();before=server.investigation_store().get_state('local',key)
        with patch.object(server,'AllusionAgent',side_effect=AssertionError('No research while preparing')):
            status,v=self.request('/api/adaptive',payload)
        self.assertEqual(status,200);self.assertEqual(v['status'],'planned')
        self.assertEqual(server.investigation_store().get_state('local',key)['profile'],before['profile'])
        agent=Agent(hits=[SearchResult(url='https://example.org/new-lineage',title='Hydraulic resistance')]);agent.session=SimpleNamespace(close=lambda:None)
        with patch.object(server,'AllusionAgent',return_value=agent):
            self.assertEqual(self.request('/api/adaptive',dict(action='start',folder_id=key,run_id=v['id']))[0],200)
            self.assertTrue(server.BUSY.acquire(timeout=5));server.BUSY.release()
        run=self.request('/api/adaptive/'+key)[1];report=server.read_report(run['report_id'])
        self.assertEqual(report.research_memory.parent_report_id,'alpha');self.assertEqual((self.root/'alpha'/'data.json').read_bytes(),parent)
        self.assertIn(run['report_id'],server.folder_store().get('local',key)['report_ids'])
        # The ordinary project map receives the child and parent through its existing contexts.
        with patch.object(server,'discover_serendipity',return_value={'version':1,'bridges':[]}) as mapping:
            self.assertEqual(self.request('/api/serendipity',{'folder_id':key})[0],202)
            self.assertTrue(server.BUSY.acquire(timeout=5));server.BUSY.release()
        mapped={c['id'] for c in mapping.call_args.kwargs['research_contexts']}
        self.assertTrue({'alpha',run['report_id']}<=mapped)
        entry=next(x for x in self.request('/api/reports')[1] if x['id']==run['report_id'])
        self.assertEqual(entry['parent_report_id'],'alpha');self.assertIn('experimental uncertainty',entry['title'])
        self.assertEqual(server.investigation_store().get_state('local',key)['claims'],before['claims'])

    def test_foreign_parent_and_moved_context_are_rejected(self):
        key,payload=self.prepare()
        self.assertEqual(self.request('/api/adaptive',dict(payload,parent_report_id='private'))[0],400)
        status,v=self.request('/api/adaptive',payload);self.assertEqual(status,200)
        server.folder_store().move('local',['alpha'],None)
        with patch.object(server,'AllusionAgent',side_effect=AssertionError('No research after removal')):
            self.assertEqual(self.request('/api/adaptive',dict(action='start',folder_id=key,run_id=v['id']))[0],400)
        self.assertEqual(server.adaptive_store().get_run('local',key,v['id'])['status'],'planned')
