import http.client
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

import server
from news_store import NewsStore


class NewsApiTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.store=NewsStore(Path(self.temp.name)/'news.db')
        self.patcher=patch.object(server,'NewsStore',return_value=self.store);self.patcher.start()
        self.httpd=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler)
        self.thread=threading.Thread(target=self.httpd.serve_forever,daemon=True);self.thread.start()

    def tearDown(self):
        self.httpd.shutdown();self.httpd.server_close();self.thread.join();self.patcher.stop();self.temp.cleanup()

    def request(self,path,data=None,headers=None):
        conn=http.client.HTTPConnection('127.0.0.1',self.httpd.server_port)
        conn.request('POST' if data is not None else 'GET',path,json.dumps(data) if data is not None else None,
                     {'Content-Type':'application/json',**(headers or {})})
        response=conn.getresponse();status=response.status;body=json.loads(response.read());conn.close()
        return status,body

    def test_save_list_remove_and_cross_origin_rejection(self):
        status,body=self.request('/api/news/topics',{'topic':'rare orchids','options':{'window':'month'}})
        self.assertEqual(status,200);key=body['id']
        self.assertEqual(self.request('/api/news/topics')[1][0]['id'],key)
        self.assertEqual(self.request('/api/news/topics',{'topic':'x'},headers={'Origin':'https://evil.example'})[0],403)
        self.assertEqual(self.request('/api/news/topics',{'action':'remove','id':key})[0],200)
        self.assertEqual(self.request('/api/news/topics')[1],[])

    def test_invalid_options_never_start_worker(self):
        with patch.object(server,'run_research') as thread:
            for extra in [{'mode':[]},{'mode':'news','news_options':{'window':'everything'}},
                          {'search_intent':{'mode':'invalid'}}, {'search_intent':{'focus':[]}},
                          {'mode':'news','news_options':{'feeds':['file:///secret']}},
                          {'mode':'news','news_watch_id':'missing'}, {'mode':'news','parent_report_id':'old'}]:
                self.assertEqual(self.request('/api/research',{'topic':'rare orchids',**extra})[0],400)
            thread.assert_not_called()

    def test_interpretation_reaches_worker_and_saved_watch_wins(self):
        from allusion import AllusionAgent
        agent = AllusionAgent(delay_seconds=0)
        with patch.object(agent,'search',return_value=[]):
            report = agent.explore('sample')
        agent.session.close()
        chosen = {'mode':'words','focus':'crusade'}
        # Local handlers use owner=None; save under that same scope.
        key = self.store.save(None,'Crusades in the media',{'search_intent':chosen})
        with patch.object(server.AllusionAgent,'explore',return_value=report) as explore, patch.object(server,'save_report',return_value=Path('sample/report.md')):
            for payload in [
                {'topic':'Crusades in the media','search_intent':chosen},
                {'topic':'ignored','mode':'news','news_watch_id':key,'search_intent':{'mode':'subject','focus':'ignored'}},
            ]:
                status,body=self.request('/api/research',payload)
                self.assertEqual(status,202)
                self.assertTrue(server.BUSY.acquire(timeout=5))
                server.BUSY.release()
                self.assertEqual(self.request('/api/jobs/'+body['job_id'])[1]['status'],'complete')
            self.assertEqual(explore.call_args_list[0].kwargs['search_intent'],dict(chosen,context='auto'))
            self.assertEqual(explore.call_args_list[1].kwargs['news_options']['search_intent'],dict(chosen,context='auto'))

    def test_shared_topics_require_auth_and_are_isolated(self):
        class Access:
            def identify(self,token):return {'key-a':'a','key-b':'b'}.get(token)
        self.httpd.access_store=Access()
        key=self.store.save('a','private research topic',{})
        self.assertEqual(self.request('/api/news/topics')[0],401)
        self.assertEqual(self.request('/api/news/topics',headers={'Authorization':'Bearer key-b'})[1],[])
        self.assertEqual(self.request('/api/research',{'topic':'x','mode':'news','news_watch_id':key},headers={'Authorization':'Bearer key-b'})[0],400)
        self.assertEqual(len(self.request('/api/news/topics',headers={'Authorization':'Bearer key-a'})[1]),1)


if __name__=='__main__':unittest.main()
