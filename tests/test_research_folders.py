import http.client
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

import numpy as np
import server
from allusion import SourceDoc
from research_folders import FolderStore
from serendipity import discover
from test_serendipity import empty_report


class FolderApiTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        self.patcher=patch.object(server,'ARCHIVE',self.root);self.patcher.start()
        for rid in ('alpha','beta','private'):
            (self.root/rid).mkdir();report=empty_report();report.topic=rid
            (self.root/rid/'data.json').write_text(report.model_dump_json(),encoding='utf-8')
        self.original={rid:(self.root/rid/'data.json').read_bytes() for rid in ('alpha','beta','private')}
        self.httpd=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler)
        self.thread=threading.Thread(target=self.httpd.serve_forever,daemon=True);self.thread.start()

    def tearDown(self):
        self.httpd.shutdown();self.httpd.server_close();self.thread.join();self.patcher.stop();self.temp.cleanup()

    def request(self,path,data=None,headers=None):
        conn=http.client.HTTPConnection('127.0.0.1',self.httpd.server_port)
        conn.request('POST' if data is not None else 'GET',path,json.dumps(data) if data is not None else None,{'Content-Type':'application/json',**(headers or {})})
        response=conn.getresponse();status=response.status;body=json.loads(response.read());conn.close();return status,body

    def create(self,name='Related research',ids=None,headers=None):
        status,data=self.request('/api/folders',{'action':'create','name':name,'report_ids':ids or ['alpha','beta']},headers)
        self.assertEqual(status,200);return data['folder_id']

    def wait_job(self,job):
        self.assertTrue(server.BUSY.acquire(timeout=5));server.BUSY.release()
        return self.request('/api/jobs/'+job['job_id'])[1]

    def test_bulk_move_persists_without_changing_reports(self):
        key=self.create()
        folder=FolderStore(self.root/'.research-folders.sqlite3').get('local',key)
        self.assertEqual(set(folder['report_ids']),{'alpha','beta'})
        other=self.create('Second',['private'])
        self.assertEqual(self.request('/api/folders',{'action':'move','folder_id':other,'report_ids':['beta']})[0],200)
        self.assertEqual(self.request('/api/folders/'+key)[1]['report_ids'],['alpha'])
        self.assertEqual(self.request('/api/folders',{'action':'rename','folder_id':key,'name':'New name'})[0],200)
        self.assertEqual(self.request('/api/folders/'+key)[1]['name'],'New name')
        for rid,raw in self.original.items(): self.assertEqual((self.root/rid/'data.json').read_bytes(),raw)

    def test_bulk_move_undo_is_atomic_and_preserves_reports(self):
        first=self.create('First',['alpha']);second=self.create('Second',['beta'])
        status,result=self.request('/api/folders',{'action':'move','folder_id':second,'report_ids':['alpha','private','alpha']})
        self.assertEqual(status,200)
        receipt=result['move_receipt']
        self.assertEqual(receipt['before'],{'alpha':first,'private':None})
        self.assertEqual(len(self.request('/api/folders/'+second)[1]['report_ids']),3)
        self.assertEqual(self.request('/api/folders',{'action':'undo_move','receipt':receipt})[0],200)
        self.assertEqual(self.request('/api/folders/'+first)[1]['report_ids'],['alpha'])
        self.assertEqual(self.request('/api/folders/'+second)[1]['report_ids'],['beta'])
        for rid,raw in self.original.items(): self.assertEqual((self.root/rid/'data.json').read_bytes(),raw)
        self.assertEqual(self.request('/api/folders',{'action':'undo_move','receipt':receipt})[0],409)

    def test_undo_refuses_newer_changes_without_partial_restore(self):
        first=self.create('First',['alpha']);second=self.create('Second',['beta'])
        _,result=self.request('/api/folders',{'action':'move','folder_id':second,'report_ids':['alpha','private']})
        self.request('/api/folders',{'action':'move','folder_id':None,'report_ids':['alpha']})
        self.assertEqual(self.request('/api/folders',{'action':'undo_move','receipt':result['move_receipt']})[0],409)
        self.assertEqual(set(self.request('/api/folders/'+second)[1]['report_ids']),{'beta','private'})
        self.assertEqual(self.request('/api/folders/'+first)[1]['report_ids'],[])

    def test_undo_invalid_and_foreign_receipts_are_rejected(self):
        key=self.create();store=server.folder_store()
        receipt=store.move('local',['alpha'],None)
        with self.assertRaises(FileNotFoundError): store.restore_move('other',receipt)
        for invalid in (None,[],{}, {'before':{},'revisions':{}}, {**receipt,'revisions':{}}, {**receipt,'before':{'not-a-saved-report':key}}):
            self.assertIn(self.request('/api/folders',{'action':'undo_move','receipt':invalid})[0],(400,404))
        self.assertEqual(store.get('local',key)['report_ids'],['beta'])

    def test_branch_names_survive_rebuild_and_clear_but_never_transfer_to_other_evidence(self):
        key=self.create();store=server.folder_store();revision=store.get('local',key)['revision']
        bridge={'id':'first','url':'https://target.example/paper','source_anchor':{'url':'https://source.example/paper'},'mechanism':'hydraulic resistance','excerpt':'Original evidence'}
        def save(value): store.save_map('local',key,revision,{'version':1,'bridges':[value]})
        def current(): return self.request('/api/folders/'+key)[1]['map']['bridges'][0]
        save(bridge);original=current()
        payload={'folder_id':key,'action':'rename_branch','branch_id':'first','name_key':original['name_key'],'label':'Living waterways'}
        status,response=self.request('/api/serendipity',payload)
        self.assertEqual(status,200);self.assertEqual(response['map']['bridges'][0]['custom_label'],'Living waterways')
        self.assertEqual(current()['excerpt'],'Original evidence')
        self.request('/api/serendipity',{'folder_id':key,'action':'clear'})
        save({**bridge,'id':'new-ordinal'})
        self.assertEqual(current()['custom_label'],'Living waterways')
        self.assertEqual(self.request('/api/serendipity',payload)[0],409)
        # Labels belong to this folder and this exact pair + source phrase.
        other=self.create('Other',['private']);other_revision=store.get('local',other)['revision']
        store.save_map('local',other,other_revision,{'version':1,'bridges':[bridge]})
        self.assertNotIn('custom_label',store.get('local',other)['map']['bridges'][0])
        save({**bridge,'mechanism':'vascular pressure'})
        self.assertNotIn('custom_label',current())
        self.assertEqual(self.request('/api/serendipity',payload)[0],409)
        save(bridge)
        self.assertEqual(self.request('/api/serendipity',{**payload,'label':''})[0],200)
        self.assertNotIn('custom_label',current())

    def test_branch_naming_validation_ownership_and_busy_guard(self):
        key=self.create();store=server.folder_store();folder=store.get('local',key)
        store.save_map('local',key,folder['revision'],{'version':1,'bridges':[{'id':'one','url':'https://example.org/a','mechanism':'source phrase','excerpt':'evidence'}]})
        name_key=store.get('local',key)['map']['bridges'][0]['name_key']
        payload={'folder_id':key,'action':'rename_branch','branch_id':'one','name_key':name_key,'label':'New name'}
        for bad in ([],None,'x'*81,'new\nline'):
            self.assertEqual(self.request('/api/serendipity',{**payload,'label':bad})[0],400)
        with self.assertRaises(FileNotFoundError): store.rename_branch('someone-else',key,'one',name_key,'Other')
        self.assertTrue(server.BUSY.acquire(False))
        try: self.assertEqual(self.request('/api/serendipity',payload)[0],409)
        finally: server.BUSY.release()
        self.assertEqual(self.request('/api/serendipity',payload,{'Origin':'https://evil.example'})[0],403)

    def test_folder_map_is_separate_clear_and_remove_preserve_research(self):
        key=self.create()
        with patch.object(server,'discover_serendipity',return_value={'version':1,'bridges':[]}) as mapping:
            status,job=self.request('/api/serendipity',{'folder_id':key})
            self.assertEqual(status,202);self.assertEqual(self.wait_job(job)['status'],'complete')
        contexts=mapping.call_args.kwargs['research_contexts']
        self.assertEqual({c['id'] for c in contexts},{'alpha','beta'})
        folder=self.request('/api/folders/'+key)[1]
        self.assertFalse(folder['stale']);self.assertEqual(folder['map']['collection']['focus'],'')
        self.request('/api/folders',{'action':'move','report_ids':['beta'],'folder_id':None})
        self.assertTrue(self.request('/api/folders/'+key)[1]['stale'])
        self.assertEqual(self.request('/api/serendipity',{'folder_id':key,'action':'clear'})[0],200)
        self.assertIsNone(self.request('/api/folders/'+key)[1]['map'])
        self.assertEqual(self.request('/api/folders',{'action':'remove','folder_id':key})[0],200)
        self.assertEqual(self.request('/api/folders')[1],[])
        for rid,raw in self.original.items(): self.assertEqual((self.root/rid/'data.json').read_bytes(),raw)
        self.assertEqual(len(self.request('/api/reports')[1]),3)

    def test_edit_during_mapping_cannot_overwrite_previous_snapshot(self):
        key=self.create();store=server.folder_store();folder=store.get('local',key)
        old={'version':1,'bridges':[],'marker':'previous'};store.save_map('local',key,folder['revision'],old)
        def changed(*args,**kwargs):
            store.move('local',['beta'],None)
            return {'version':1,'bridges':[],'marker':'new'}
        with patch.object(server,'discover_serendipity',side_effect=changed):
            _,job=self.request('/api/serendipity',{'folder_id':key})
            status=self.wait_job(job)
        self.assertEqual(status['status'],'failed');self.assertIn('changed',status['message'])
        self.assertEqual(store.get('local',key)['map'],old)

    def test_owner_scope_and_atomic_validation(self):
        class Access:
            def identify(self,token): return token if token in {'alice','bob'} else None
            def owns_report(self,rid,owner): return (rid in {'alpha','beta'} and owner=='alice') or (rid=='private' and owner=='bob')
        self.httpd.access_store=Access()
        alice={'Authorization':'Bearer alice'};bob={'Authorization':'Bearer bob'}
        key=self.create(headers=alice)
        self.assertEqual(self.request('/api/folders')[0],401)
        self.assertEqual(self.request('/api/folders',headers=bob)[1],[])
        self.assertEqual(self.request('/api/folders/'+key,headers=bob)[0],404)
        self.assertEqual(self.request('/api/serendipity',{'folder_id':key},bob)[0],404)
        self.assertEqual(self.request('/api/folders',{'action':'move','folder_id':key,'report_ids':['private']},bob)[0],404)
        self.assertEqual(self.request('/api/folders',{'action':'create','name':'Mixed','report_ids':['alpha','private']},alice)[0],404)
        self.assertEqual(len(self.request('/api/folders',headers=alice)[1]),1)
        self.assertEqual(self.request('/api/folders',{'action':'remove','folder_id':key},bob)[0],404)

    def test_invalid_payloads_and_clear_busy_guard(self):
        key=self.create()
        for payload in ({'action':[]},{'action':'create','name':''},{'action':'move','report_ids':['../alpha']},{'action':'rename','folder_id':key,'name':'x'*81}):
            self.assertEqual(self.request('/api/folders',payload)[0],400)
        for payload in ({'folder_id':key,'report_id':'alpha'},{'folder_id':key,'action':[]},{'folder_id':key,'problem':[]}):
            self.assertEqual(self.request('/api/serendipity',payload)[0],400)
        self.assertEqual(self.request('/api/folders',{'action':'remove','folder_id':key},{'Origin':'https://evil.example'})[0],403)
        self.assertTrue(server.BUSY.acquire(False))
        try: self.assertEqual(self.request('/api/serendipity',{'folder_id':key,'action':'clear'})[0],409)
        finally: server.BUSY.release()

    def test_empty_and_oversized_folders_cannot_start_a_model_job(self):
        empty=self.request('/api/folders',{'action':'create','name':'Empty','report_ids':[]})[1]['folder_id']
        ids=[]
        for i in range(31):
            rid='capacity-'+str(i);ids.append(rid);(self.root/rid).mkdir()
            (self.root/rid/'data.json').write_bytes(self.original['alpha'])
        large=self.create('Large collection',ids)
        with patch.object(server,'discover_serendipity',return_value={'version':1,'bridges':[]}) as mapping:
            self.assertEqual(self.request('/api/serendipity',{'folder_id':empty})[0],400)
            self.assertEqual(self.request('/api/serendipity',{'folder_id':large})[0],400)
            mapping.assert_not_called()
            self.request('/api/folders',{'action':'move','report_ids':[ids[-1]],'folder_id':None})
            status,job=self.request('/api/serendipity',{'folder_id':large})
            self.assertEqual(status,202);self.assertEqual(self.wait_job(job)['status'],'complete')
            self.assertEqual(len(mapping.call_args.kwargs['research_contexts']),30)

    def saved_query(self,report,topic):
        report=report.model_copy(deep=True);report.topic=topic
        target=self.root/'new-query';target.mkdir()
        (target/'data.json').write_text(report.model_dump_json(),encoding='utf-8')
        return target/'report.md'

    def test_query_is_filed_before_regeneration_and_preserves_map_focus(self):
        key=self.create();store=server.folder_store();folder=store.get('local',key)
        store.save_map('local',key,folder['revision'],{'version':1,'collection':{'focus':'a shared process'}})
        report=server.read_report('alpha')
        with patch.object(server.AllusionAgent,'explore',return_value=report),patch.object(server,'save_report',side_effect=self.saved_query),patch.object(server,'discover_serendipity',return_value={'version':1,'bridges':[]}) as mapping:
            status,job=self.request('/api/research',{'topic':'A new related question','folder_id':key})
            self.assertEqual(status,202);finished=self.wait_job(job)
        self.assertEqual(finished['status'],'complete');self.assertEqual(finished['map_status'],'complete')
        self.assertEqual(finished['folder_id'],key);self.assertEqual(finished['report_id'],'new-query')
        contexts=mapping.call_args.kwargs['research_contexts']
        self.assertEqual({c['id'] for c in contexts},{'alpha','beta','new-query'})
        self.assertEqual(mapping.call_args.args[1],'a shared process')
        folder=store.get('local',key);self.assertFalse(folder['stale'])
        self.assertIn('A new related question',folder['map']['collection']['topics'])

    def test_question_can_save_without_automatically_rebuilding_map(self):
        key=self.create();store=server.folder_store();folder=store.get('local',key)
        previous={'version':1,'bridges':[],'marker':'preserve saved map'}
        store.save_map('local',key,folder['revision'],previous)
        report=server.read_report('alpha')
        with patch.object(server.AllusionAgent,'explore',return_value=report),patch.object(server,'save_report',side_effect=self.saved_query),patch.object(server,'build_folder_map') as mapping:
            code,job=self.request('/api/research',{'topic':'Save without rebuilding','folder_id':key,'refresh_map':False})
            self.assertEqual(code,202)
            finished=self.wait_job(job)
        mapping.assert_not_called()
        self.assertEqual(finished['status'],'complete')
        self.assertEqual(finished['map_status'],'not_requested')
        folder=store.get('local',key)
        self.assertTrue(folder['stale'])
        self.assertEqual(folder['map'],previous)
        self.assertIn('new-query',folder['report_ids'])
        self.assertEqual(self.request('/api/research',{'topic':'Invalid refresh','folder_id':key,'refresh_map':'false'})[0],400)

    def test_map_failure_keeps_new_query_and_previous_map(self):
        key=self.create();store=server.folder_store();folder=store.get('local',key)
        previous={'version':1,'bridges':[],'marker':'keep this'};store.save_map('local',key,folder['revision'],previous)
        report=server.read_report('alpha')
        with patch.object(server.AllusionAgent,'explore',return_value=report),patch.object(server,'save_report',side_effect=self.saved_query),patch.object(server,'discover_serendipity',side_effect=RuntimeError('Model unavailable')):
            _,job=self.request('/api/research',{'topic':'Another question','folder_id':key})
            finished=self.wait_job(job)
        self.assertEqual(finished['status'],'complete');self.assertEqual(finished['map_status'],'failed')
        folder=store.get('local',key);self.assertEqual(folder['map'],previous)
        self.assertTrue(folder['stale']);self.assertIn('new-query',folder['report_ids'])
        self.assertEqual(server.read_report('new-query').topic,'Another question')

    def test_folder_removed_during_research_leaves_saved_query_available(self):
        key=self.create();report=server.read_report('alpha')
        def removed(*args,**kwargs):
            server.folder_store().remove('local',key);return report
        with patch.object(server.AllusionAgent,'explore',side_effect=removed),patch.object(server,'save_report',side_effect=self.saved_query),patch.object(server,'discover_serendipity') as mapping:
            _,job=self.request('/api/research',{'topic':'Keep this query','folder_id':key});finished=self.wait_job(job)
        self.assertEqual(finished['status'],'complete');self.assertEqual(finished['map_status'],'failed')
        self.assertNotIn('folder_id',finished);mapping.assert_not_called()
        self.assertEqual(server.read_report('new-query').topic,'Keep this query')

    def test_query_rejects_foreign_folder_and_capacity_before_research(self):
        key=self.create();store=server.folder_store()
        for i in range(28): store.move('local',['member-'+str(i)],key)
        with patch.object(server.AllusionAgent,'explore') as explore:
            self.assertEqual(self.request('/api/research',{'topic':'Question','folder_id':key})[0],400)
            self.assertEqual(self.request('/api/research',{'topic':'Question','folder_id':'bad'})[0],400)
            class Access:
                def identify(self,token): return 'bob'
                def owns_report(self,rid,owner): return False
            self.httpd.access_store=Access()
            self.assertEqual(self.request('/api/research',{'topic':'Question','folder_id':key},{'Authorization':'Bearer key'})[0],404)
            explore.assert_not_called()


class FolderGroundingTests(unittest.TestCase):
    def test_each_report_keeps_its_question_and_existing_sources_can_connect(self):
        a=empty_report();a.topic='microfluidic channel pressure loss'
        b=empty_report();b.topic='plant vascular fluid transport'
        a.sources=[SourceDoc(title='Microfluidic channels',url='https://micro.example/paper',domain='micro.example',text='Microfluidic channel pressure loss depends on hydraulic resistance that governs pressure gradients and fluid transport in narrow channels.')]
        b.sources=[SourceDoc(title='Plant vessels',url='https://plants.example/paper',domain='plants.example',text='Plant vascular fluid transport depends on hydraulic resistance that governs pressure gradients in narrow channels inside living organisms.')]
        composite=a.model_copy(deep=True);composite.topic='A folder name is not a research question';composite.sources=[]
        searches=[]
        def search(params): searches.append(params.get('search'));return {'results':[]}
        class Agent:
            def fetch_text(self,hit): raise AssertionError('Saved pages should not be fetched again')
        result=discover(composite,encoder=lambda texts:np.array([[1.,0.] for _ in texts]),search=search,web_search=False,agent=Agent(),research_contexts=[{'id':'alpha','report':a},{'id':'beta','report':b}])
        self.assertTrue(result['bridges'])
        self.assertEqual(len(result['bridges']),1) # A -> B and B -> A are the same connection.
        self.assertEqual(result['audit']['reports_represented'],2)
        self.assertNotIn(composite.topic,searches)
        for bridge in result['bridges']:
            self.assertEqual(bridge['discovery_route'],'folder_source')
            self.assertNotIn(bridge['source_anchor']['report_id'],bridge['target_report_ids'])
            self.assertIn(bridge['source_anchor']['question'],[a.topic,b.topic])
            self.assertNotEqual(bridge['url'],bridge['source_anchor']['url'])


if __name__=='__main__': unittest.main()
