from types import SimpleNamespace
import unittest
from unittest.mock import patch
import server
import test_research_folders as fixtures
from test_adaptive_research import Agent, source
from allusion import SearchResult


class AdaptiveApiTests(unittest.TestCase):
    setUp=fixtures.FolderApiTests.setUp
    tearDown=fixtures.FolderApiTests.tearDown
    request=fixtures.FolderApiTests.request
    create=fixtures.FolderApiTests.create

    def test_plain_question_prepares_persistent_directions_without_a_claim(self):
        key=self.create()
        status,value=self.request('/api/adaptive',{'action':'plan','folder_id':key,'revision':0,'question':'Why do memories persist longer after sleep?'})
        self.assertEqual(status,200)
        self.assertEqual(value['status'],'planned')
        self.assertEqual(len(value['tasks']),3)
        self.assertEqual(value['counters']['searches'],0)
        state=self.request('/api/investigations/'+key)[1]
        self.assertEqual(state['profile']['question'],value['question'])
        self.assertEqual(state['claims'],[])
        self.assertEqual(value['outline']['original_question'],value['question'])

    def test_question_update_respects_revision_and_running_work(self):
        key,plan=self.prepare()
        status,_=self.request('/api/adaptive',{'action':'plan','folder_id':key,'revision':0,'question':'A stale overwrite'})
        self.assertEqual(status,409)
        server.adaptive_store().start('local',key,plan['id'])
        status,_=self.request('/api/adaptive',{'action':'plan','folder_id':key,'revision':1,'question':'An active overwrite'})
        self.assertEqual(status,409)
        self.assertEqual(server.investigation_store().get_state('local',key)['profile']['question'],'Hydraulic resistance pressure loss')

    def test_continuation_is_explicit_and_previous_run_remains_exportable(self):
        key,old=self.prepare()
        status,new=self.request('/api/adaptive',{'action':'continue','folder_id':key,'run_id':old['id'],'depth':'rapid'})
        self.assertEqual(status,200);self.assertNotEqual(new['id'],old['id'])
        self.assertEqual(new['status'],'planned');self.assertEqual(new['counters']['searches'],0)
        self.assertEqual(new['continuation']['run_id'],old['id'])
        status,previous=self.request('/api/adaptive/'+key+'?run_id='+old['id'])
        self.assertEqual(status,200);self.assertEqual(previous['id'],old['id'])
        self.assertNotIn('captures',previous)
        other=self.create()
        self.assertEqual(self.request('/api/adaptive/'+other+'?run_id='+old['id'])[0],404)
        self.assertEqual(self.request('/api/adaptive',{'action':'continue','folder_id':key,'run_id':old['id']})[0],409)

    def prepare(self,headers=None):
        key=self.create(headers=headers)
        owner='shared:alice' if headers else 'local'
        server.investigation_store().mutate(owner,key,0,'profile',{'question':'Hydraulic resistance pressure loss'},[])
        status,value=self.request('/api/adaptive',{'action':'plan','folder_id':key,'depth':'rapid','searches':1,'reads':2},headers)
        self.assertEqual(status,200);return key,value

    def test_end_to_end_sources_saved_and_map_invalidated(self):
        key,plan=self.prepare();old=server.folder_store().get('local',key)
        server.folder_store().save_map('local',key,old['revision'],{'version':1,'bridges':[]})
        agent=Agent(hits=[SearchResult(url='https://example.org/new',title='Hydraulic resistance')]);agent.session=SimpleNamespace(close=lambda:None)
        with patch.object(server,'AllusionAgent',return_value=agent):
            status,value=self.request('/api/adaptive',{'action':'start','folder_id':key,'run_id':plan['id']})
            self.assertEqual(status,200);self.assertTrue(server.BUSY.acquire(timeout=5));server.BUSY.release()
        run=self.request('/api/adaptive/'+key)[1]
        self.assertIn(run['status'],('complete','awaiting_review'));self.assertEqual(run['counters']['accepted'],1)
        self.assertNotIn('captures',run);self.assertNotIn('lease',run)
        folder=server.folder_store().get('local',key);self.assertIn(run['report_id'],folder['report_ids']);self.assertTrue(folder['stale'])
        report=server.read_report(run['report_id']);self.assertEqual(report.sources[0].text,source().text)
        self.assertEqual(report.sources[0].text_pages[0]['page'],3)
        self.assertEqual(self.request('/api/investigations/'+key)[1]['adaptive']['id'],plan['id'])

    def test_shared_ownership_and_csrf(self):
        class Access:
            def identify(self,t):return t if t in ('alice','bob') else None
            def owns_report(self,rid,owner):return owner=='alice'
        self.httpd.access_store=Access();alice={'Authorization':'Bearer alice'};bob={'Authorization':'Bearer bob'}
        key,plan=self.prepare(alice)
        self.assertEqual(self.request('/api/adaptive/'+key,headers=bob)[0],404)
        for action in ('plan','refine','continue','plan_branches','plan_hypotheses','review_hypotheses','start','recheck_acquisition','cancel','decision'):
            self.assertEqual(self.request('/api/adaptive',{'action':action,'folder_id':key,'run_id':plan['id']},bob)[0],404)
        self.assertEqual(self.request('/api/adaptive',{'action':'cancel','folder_id':key,'run_id':plan['id']},{**alice,'Origin':'https://evil.example'})[0],403)

    def test_invalid_budgets_and_busy_guard(self):
        key,plan=self.prepare()
        self.assertEqual(self.request('/api/adaptive',{'action':'plan','folder_id':key,'reads':99999})[0],400)
        server.BUSY.acquire()
        try:self.assertEqual(self.request('/api/adaptive',{'action':'start','folder_id':key,'run_id':plan['id']})[0],409)
        finally:server.BUSY.release()
        self.assertEqual(self.request('/api/adaptive/'+key)[1]['status'],'planned')

    def test_branch_acquisition_plan_uses_owned_saved_map_and_keeps_snapshot(self):
        from test_scholarly_acquisition import mapping
        key,_=self.prepare();folder=server.folder_store().get('local',key)
        server.folder_store().save_map('local',key,folder['revision'],mapping())
        status,value=self.request('/api/adaptive',{'action':'plan_branches','folder_id':key,'branch_ids':['one']})
        self.assertEqual(status,200);self.assertEqual(value['kind'],'scholarly_acquisition')
        self.assertEqual(value['branch_reviews'][0]['branch_id'],'one')
        self.assertEqual(value['status'],'planned');self.assertNotIn('lease',value)
        self.assertEqual(self.request('/api/adaptive',{'action':'plan_branches','folder_id':key,'branch_ids':['missing']})[0],400)

    def test_hypothesis_plan_has_no_tasks_for_ambiguous_branch(self):
        from test_scholarly_acquisition import mapping
        key,_=self.prepare();folder=server.folder_store().get('local',key);m=mapping()
        m['bridges'][0]['excerpt']='A list of incidental dates and general contextual references.'
        server.folder_store().save_map('local',key,folder['revision'],m)
        status,value=self.request('/api/adaptive',{'action':'plan_hypotheses','folder_id':key,'branch_ids':['one']})
        self.assertEqual(status,200);self.assertEqual(value['hypothesis_version'],1);self.assertFalse(value['tasks'])

    def test_local_hypothesis_review_preserves_stale_map_and_branch_identity(self):
        from test_scholarly_acquisition import mapping
        key,_=self.prepare();folder=server.folder_store().get('local',key);m=mapping()
        server.folder_store().save_map('local',key,folder['revision'],m)
        server.folder_store().rename('local',key,'Updated project')
        self.assertTrue(server.folder_store().get('local',key)['stale'])
        with patch.object(server,'AllusionAgent',side_effect=AssertionError('No network agent during local review')):
            status,value=self.request('/api/adaptive',{'action':'review_hypotheses','folder_id':key})
        self.assertEqual(status,200);self.assertEqual(value['bridges'][0]['id'],m['bridges'][0]['id'])
        self.assertTrue(server.folder_store().get('local',key)['stale'])
        self.assertIn('hypothesis',server.folder_store().get('local',key)['map']['bridges'][0])

    def test_empty_recheck_replaces_stale_report_without_losing_private_audit(self):
        key,plan=self.prepare()
        agent=Agent(hits=[SearchResult(url='https://example.org/recheck',title='Hydraulic resistance')]);agent.session=SimpleNamespace(close=lambda:None)
        with patch.object(server,'AllusionAgent',return_value=agent):
            self.request('/api/adaptive',{'action':'start','folder_id':key,'run_id':plan['id']})
            self.assertTrue(server.BUSY.acquire(timeout=5));server.BUSY.release()
        value=server.adaptive_store().get_run('local',key,plan['id'])
        self.assertTrue(server.read_report(value['report_id']).sources)
        value['kind']='scholarly_acquisition';value['captures']=[source().model_dump(mode='json')]
        value['excluded_captures']=[dict(source=value['captures'][0],reason='test audit')]
        value['captures']=[];value['report_id']='adaptive-'+plan['id']
        with patch.object(server,'AllusionAgent',return_value=agent),patch.object(server,'execute_adaptive',return_value=None):
            server.BUSY.acquire();server.run_adaptive(key,'local',value,[])
        self.assertFalse(server.read_report(value['report_id']).sources)
        self.assertTrue(server.adaptive_store().get_run('local',key,plan['id'])['excluded_captures'])

    def test_startup_failure_is_resumable_and_releases_engine(self):
        key,plan=self.prepare()
        with patch.object(server,'AllusionAgent',side_effect=RuntimeError('fixture startup failure')):
            self.assertEqual(self.request('/api/adaptive',{'action':'start','folder_id':key,'run_id':plan['id']})[0],200)
            self.assertTrue(server.BUSY.acquire(timeout=5));server.BUSY.release()
        value=self.request('/api/adaptive/'+key)[1]
        self.assertEqual(value['status'],'failed');self.assertEqual(value['counters']['reads'],0)

    def test_export_failure_keeps_captures_and_retry_does_not_fetch_again(self):
        key,plan=self.prepare()
        agent=Agent(hits=[SearchResult(url='https://example.org/new',title='Hydraulic resistance')]);agent.session=SimpleNamespace(close=lambda:None)
        with patch.object(server,'AllusionAgent',return_value=agent),patch.object(server,'report_for',side_effect=OSError('fixture export failure')):
            self.assertEqual(self.request('/api/adaptive',{'action':'start','folder_id':key,'run_id':plan['id']})[0],200)
            self.assertTrue(server.BUSY.acquire(timeout=5));server.BUSY.release()
        value=self.request('/api/adaptive/'+key)[1]
        self.assertEqual(value['status'],'failed');self.assertEqual(len(value['sources']),1)
        reads=len(agent.read_calls);searches=len(agent.search_calls)
        with patch.object(server,'AllusionAgent',return_value=agent):
            self.assertEqual(self.request('/api/adaptive',{'action':'start','folder_id':key,'run_id':plan['id']})[0],200)
            self.assertTrue(server.BUSY.acquire(timeout=5));server.BUSY.release()
        value=self.request('/api/adaptive/'+key)[1]
        self.assertTrue(value['report_id']);self.assertNotEqual(value['status'],'failed')
        self.assertEqual(len(agent.read_calls),reads);self.assertEqual(len(agent.search_calls),searches)
