import copy
import unittest
from unittest.mock import patch
import numpy as np
import server
import test_research_folders as fixtures
from allusion import SourceDoc
from concordance import GraftStore, capture_scope, compare, relationship_graph, illuminate


class ConcordanceTests(unittest.TestCase):
    setUp = fixtures.FolderApiTests.setUp
    tearDown = fixtures.FolderApiTests.tearDown
    request = fixtures.FolderApiTests.request
    create = fixtures.FolderApiTests.create
    wait_job = fixtures.FolderApiTests.wait_job

    def prepare(self):
        left=self.create('Collection A',['alpha']);right=self.create('Collection B',['beta'])
        code,value=self.request('/api/grafts',dict(action='prepare',folder_ids=[left,right],focus='Compare mechanisms'))
        self.assertEqual(code,200)
        return value

    def test_pre_upgrade_research_fingerprints_are_stable(self):
        import json
        from concordance import digest
        raw = server.read_report('alpha').model_dump()
        raw.update(mode='research', news_options={}, stories=[], news_watch_id='')
        for source in raw['sources']:
            source['news'] = {}
        (server.ARCHIVE/'alpha'/'data.json').write_text(json.dumps(raw),encoding='utf-8')
        snapshot = self.prepare()['scope']['reports']['alpha']
        self.assertEqual(snapshot['version'],digest(raw))
        self.assertEqual([s['version'] for s in snapshot['sources']], [digest(s) for s in raw['sources']])
        self.assertNotIn('news_options',server.read_report('alpha').model_dump())

    def test_prepare_run_and_no_research_or_source_changes(self):
        with patch.object(server,'AllusionAgent',side_effect=AssertionError('No retrieval')):
            value=self.prepare()
            self.assertEqual(value['status'],'draft')
            self.assertFalse(value['conditions']['network_research'])
            self.assertEqual(self.request('/api/grafts',dict(action='run',graft_id=value['id']))[0],400)
            code,job=self.request('/api/grafts',dict(action='run',graft_id=value['id'],approved=True))
            self.assertEqual(code,202);self.assertEqual(self.wait_job(job)['status'],'complete')
        loaded=self.request('/api/grafts/'+value['id'])[1]
        self.assertEqual(loaded['status'],'complete');self.assertFalse(loaded['stale'])
        self.assertEqual(loaded['map']['bridges'],[])
        self.assertEqual(self.request('/api/grafts',dict(action='run',graft_id=value['id'],approved=True))[0],409)
        for rid,raw in self.original.items():self.assertEqual((self.root/rid/'data.json').read_bytes(),raw)

    def test_changed_and_deleted_scope_and_rename(self):
        value=self.prepare();fid=value['scope']['folders'][0]['id']
        server.folder_store().rename('local',fid,'New name')
        self.assertFalse(self.request('/api/grafts/'+value['id'])[1]['stale'])
        report=server.read_report('alpha');report.topic='Changed source version'
        (self.root/'alpha/data.json').write_text(report.model_dump_json(),encoding='utf-8')
        self.assertTrue(self.request('/api/grafts/'+value['id'])[1]['stale'])
        self.assertEqual(self.request('/api/grafts',dict(action='run',graft_id=value['id'],approved=True))[0],409)
        server.folder_store().remove('local',fid)
        self.assertTrue(self.request('/api/grafts/'+value['id'])[1]['stale'])
        self.assertEqual(GraftStore(self.root/'.research-folders.sqlite3').get_graft('local',value['id'])['scope'],value['scope'])

    def test_movement_invalidates_but_does_not_rewrite(self):
        value=self.prepare();server.folder_store().move('local',['alpha'],'')
        loaded=self.request('/api/grafts/'+value['id'])[1]
        self.assertTrue(loaded['stale']);self.assertEqual(loaded['scope'],value['scope'])

    def test_scope_security_limits_and_refined_versions(self):
        value=self.prepare();ids=[f['id'] for f in value['scope']['folders']]
        for bad in (None,'bad',[],[ids[0]],[ids[0],ids[0]],ids*5):
            self.assertEqual(self.request('/api/grafts',dict(action='prepare',folder_ids=bad))[0],400)
        self.assertEqual(self.request('/api/grafts',dict(action='prepare',folder_ids=ids,focus='x'*2001))[0],400)
        self.assertEqual(self.request('/api/grafts',dict(action='prepare',folder_ids=ids),{'Origin':'https://evil.example'})[0],403)
        self.assertEqual(self.request('/api/grafts',dict(action='prepare',folder_ids=ids,parent_id='missing'))[0],404)
        code,child=self.request('/api/grafts',dict(action='prepare',folder_ids=ids,parent_id=value['id'],focus='Challenge the link'))
        self.assertEqual(code,200);self.assertEqual(child['parent_id'],value['id'])
        self.assertNotEqual(child['id'],value['id'])
        with self.assertRaises(FileNotFoundError):server.graft_store().get_graft('another-owner',value['id'])

    def test_recovery_and_atomic_run_state(self):
        value=self.prepare();store=server.graft_store();value['status']='running';store.save('local',value,['draft'])
        with self.assertRaises(RuntimeError):store.save('local',value,['draft'])
        store.resume_interrupted();self.assertEqual(store.get_graft('local',value['id'])['status'],'interrupted')

    def test_cross_folder_filtering_and_exact_passages(self):
        value=self.prepare()
        for rid in ('alpha','beta'):
            report=server.read_report(rid);report.sources=[SourceDoc(url='https://'+rid+'.example/study',title=rid,domain=rid+'.example',status='ok',text='The experiment records capillary pressure and contact angle in porous channels.')]
            (self.root/rid/'data.json').write_text(report.model_dump_json(),encoding='utf-8')
        scope,contexts=server.graft_scope('local',[f['id'] for f in value['scope']['folders']]);value['scope']=scope
        quote=contexts[0]['report'].sources[0].text
        branch=dict(id='existing',url='https://beta.example/study',title='B',excerpt=quote,mechanism='capillary pressure',source_anchor=dict(url='https://alpha.example/study',excerpt=quote),evidence_pair=[dict(url='https://alpha.example/study',excerpt=quote),dict(url='https://beta.example/study',excerpt=quote)])
        within=copy.deepcopy(branch);within['evidence_pair'][1]['url']='https://alpha.example/study'
        with patch('concordance.PassageIndex.connections',return_value=[within,branch]),patch('concordance.PassageIndex.attach',side_effect=lambda m,c:{**m,'bridges':c}),patch('concordance.attach',side_effect=lambda m,*a:m):
            mapping=compare(value,contexts)
        self.assertEqual(len(mapping['bridges']),1);self.assertEqual(mapping['bridges'][0]['excerpt'],quote)
        self.assertEqual(mapping['bridges'][0]['graft_origins'],[['alpha'],['beta']])
        value['map']=mapping;graph=relationship_graph(value)
        self.assertEqual(graph['edges'][0]['status'],'proposed')
        result=illuminate(graph,'alpha');self.assertGreater(result['scores']['beta'],0)
        self.assertAlmostEqual(sum(result['scores'].values()),1)
        self.assertIn('not probability',result['meaning'])

    def test_diffusion_bounds_and_no_invented_edges(self):
        graph=dict(nodes=[dict(id='hub')]+[dict(id=str(i)) for i in range(50)],edges=[dict(a='hub',b=str(i)) for i in range(49)])
        scores=illuminate(graph,'0',steps=500)['scores']
        self.assertEqual(scores['49'],0);self.assertAlmostEqual(sum(scores.values()),1)
        self.assertGreater(scores['0'],scores['1'])
        with self.assertRaises(ValueError):illuminate(graph,'unknown')

    def test_changed_scope_during_comparison_preserves_snapshot(self):
        value=self.prepare()
        def changed(*args,**kwargs):
            report=server.read_report('alpha');report.topic='Changed while running'
            (self.root/'alpha/data.json').write_text(report.model_dump_json(),encoding='utf-8')
            return {'bridges':[]}
        with patch.object(server,'compare_graft',side_effect=changed):
            code,job=self.request('/api/grafts',dict(action='run',graft_id=value['id'],approved=True))
            self.assertEqual(code,202);self.assertEqual(self.wait_job(job)['status'],'failed')
        saved=server.graft_store().get_graft('local',value['id'])
        self.assertIsNone(saved['map']);self.assertEqual(saved['scope'],value['scope'])

    def test_graph_only_projects_cross_folder_existing_origins(self):
        value=self.prepare();value['scope']['folders'][0]['report_ids'].append('private')
        value['scope']['reports']['private']={'topic':'same folder'}
        value['map']={'bridges':[{'id':'pair','graft_origins':[['alpha'],['private','beta','unknown']]}]}
        graph=relationship_graph(value)
        self.assertEqual(graph['edges'],[dict(a='alpha',b='beta',branch_id='pair',status='proposed')])

    def test_illumination_is_local_navigation_and_marks_historical_scope(self):
        value=self.prepare();value['map']={'bridges':[{'id':'pair','graft_origins':[['alpha'],['beta']]}]};value['status']='complete'
        server.graft_store().save('local',value,['draft'])
        with patch.object(server,'compare_graft',side_effect=AssertionError('Do not recompute')),patch.object(server,'AllusionAgent',side_effect=AssertionError('Do not research')):
            code,result=self.request('/api/grafts',dict(action='illuminate',graft_id=value['id'],seed='alpha'))
            self.assertEqual(code,200);self.assertFalse(result['stale']);self.assertGreater(result['scores']['beta'],0)
            self.assertEqual(result['scope_version'],value['scope']['version'])
            self.assertEqual(self.request('/api/grafts',dict(action='illuminate',graft_id=value['id'],seed='private'))[0],400)
            server.folder_store().move('local',['alpha'],'')
            self.assertTrue(self.request('/api/grafts',dict(action='illuminate',graft_id=value['id'],seed='alpha'))[1]['stale'])
