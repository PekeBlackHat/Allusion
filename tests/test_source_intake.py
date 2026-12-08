import base64
import http.client
import json
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock, patch

import numpy as np
import allusion
import server
from allusion import AllusionAgent, SourceDoc, SearchResult
from access_control import AccessStore
from historical_sources import assess_source, search_plan, source_identity, canonical_url
from serendipity import discover
from serendipity_grounding import source_windows
from source_intake import validate, make_report, lookup, pdf_text
from test_pdf import pdf_bytes


def payload(**changes):
    return dict(kind='text', question='Microfluidic channel pressure loss', title='Microfluidic channel pressure loss',
                text='Microfluidic channel pressure loss depends on hydraulic resistance that governs pressure gradients and fluid transport in narrow channels.',
                citation='Author. A supplied work. 1901.', **changes)


class SourceIntakeTests(unittest.TestCase):
    def test_later_book_passages_survive_window_budget(self):
        preface = ' '.join(f'Editorial note {i} discusses the preparation of this volume and thanks the contributors for their work.' for i in range(400))
        passage = payload()['text']
        windows = source_windows(preface + ' ' + passage, payload()['question'])
        self.assertLessEqual(len(windows), 180)
        self.assertTrue(any(passage in w for w in windows))

    def test_large_pdf_coverage_does_not_claim_all_pages(self):
        raw = pdf_bytes([payload()['text']] * 60)
        _, pages, coverage = pdf_text(raw)
        self.assertEqual(len(pages), 50)
        self.assertEqual(coverage['pages_read'], list(range(1,36)) + list(range(46,61)))
        self.assertFalse(coverage['complete'])

    def test_citation_candidates_are_not_auto_fetched_or_saved(self):
        agent = Mock(); agent.search_warnings = []
        agent.search.return_value = [SearchResult(title='A different edition', url='https://example.org/edition')]
        result = lookup('Author. A supplied work. 1901. https://example.org/original.', agent)
        self.assertEqual(len(result['candidates']), 2)
        self.assertEqual(result['candidates'][0]['url'], 'https://example.org/original')
        agent.fetch_text.assert_not_called()
        self.assertIn('Possible matches', result['note'])

    def test_user_role_never_overwrites_evidence_assessment(self):
        agent = AllusionAgent(delay_seconds=0); self.addCleanup(agent.session.close)
        data = payload(role='primary', creator='A supplied creator', item_date='1901', locator='Folio 9r')
        report = make_report(validate(data), agent); doc = report.sources[0]
        self.assertEqual(doc.supplied_source['role'], 'primary')
        self.assertEqual(doc.historical_source_type, 'unclassified')
        self.assertEqual(doc.source_metadata, {})
        self.assertTrue(doc.url.startswith('urn:allusion:source:'))
        self.assertEqual(source_identity(doc.url), doc.url)
        self.assertIsNone(canonical_url(doc.url))
        self.assertIn('Folio 9r', report.markdown)

    def test_pdf_retains_pages_and_rejects_scans_and_passwords(self):
        text = payload()['text']
        raw = pdf_bytes([text, text + ' This is another page.'])
        body, pages, coverage = pdf_text(raw)
        self.assertEqual([p['page'] for p in pages], [1, 2])
        self.assertTrue(coverage['complete'])
        self.assertIn(text, body)
        for raw in (pdf_bytes(['']), pdf_bytes([text], password='secret')):
            with self.assertRaises(ValueError): pdf_text(raw)

    def test_payload_rejects_citation_only_invalid_pdf_and_private_fetch(self):
        for change in ({'text': 'Only a citation'}, {'kind':'pdf','file_base64':'broken'}, {'url':'file:///private'}):
            data=payload();data.update(change)
            with self.assertRaises(ValueError): validate(data)
        data=payload();data.update(kind='url',url='http://127.0.0.1/private')
        agent=AllusionAgent(delay_seconds=0);self.addCleanup(agent.session.close)
        with self.assertRaisesRegex(ValueError, 'Readable text'):
            make_report(validate(data),agent)

    def test_two_local_documents_can_connect_without_fake_public_urls(self):
        agent=AllusionAgent(delay_seconds=0);self.addCleanup(agent.session.close)
        a=make_report(validate(payload()),agent)
        data=payload();data.update(question='Plant vascular fluid transport',title='Plant vascular fluid transport',
            text='Plant vascular fluid transport depends on hydraulic resistance that governs pressure gradients in narrow channels inside living organisms.')
        b=make_report(validate(data),agent)
        self.assertNotEqual(a.sources[0].url,b.sources[0].url)
        no_fetch=Mock();no_fetch.fetch_text.side_effect=AssertionError('An upload must never be fetched as a public URL')
        mapping=discover(a,encoder=lambda texts:np.array([[1.,0.] for _ in texts]),search=lambda p:{'results':[]},
                         web_search=False,agent=no_fetch,research_contexts=[{'id':'a','report':a},{'id':'b','report':b}])
        self.assertTrue(mapping['bridges'])
        self.assertEqual(mapping['bridges'][0]['supplied_source']['citation'], data['citation'])
        self.assertTrue(mapping['bridges'][0]['source_anchor']['supplied_source'])
        no_fetch.fetch_text.assert_not_called()

    def test_history_context_and_analysis_of_quoted_letter(self):
        queries=search_plan('Guild membership', 'primary', 'Guild membership research', context='history')
        self.assertTrue(any('transcript' in q for q in queries))
        secondary=search_plan('Guild membership', 'secondary', 'query', context='history')
        self.assertTrue(any('historiography' in q for q in secondary))
        doc=SourceDoc(title='A letter from a guild member, 1791',url='https://example.org/paper',domain='example.org',
            text='This article argues that guild membership changed over time. '+('The quoted letter states: I was a member. I have records. I saw the gathering. Historical analysis examines these statements in context. '*4))
        self.assertEqual(assess_source(doc,'Guild membership',context='history').label,'secondary')


class SourceApiTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        self.patches=[patch.object(server,'ARCHIVE',self.root/'research_archive'),patch.object(allusion,'ARCHIVE',self.root/'research_archive')]
        for p in self.patches:p.start()
        self.httpd=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler)
        self.thread=threading.Thread(target=self.httpd.serve_forever,daemon=True);self.thread.start()

    def tearDown(self):
        self.httpd.shutdown();self.httpd.server_close();self.thread.join()
        for p in self.patches:p.stop()
        self.temp.cleanup()

    def request(self,path,data=None,token=''):
        c=http.client.HTTPConnection('127.0.0.1',self.httpd.server_port,timeout=10)
        c.request('POST' if data is not None else 'GET',path,json.dumps(data) if data is not None else None,
                  {'Content-Type':'application/json','Authorization':'Bearer '+token})
        r=c.getresponse();result=r.status,json.loads(r.read());c.close();return result

    def test_import_persists_and_marks_map_stale_without_auto_search(self):
        folder=server.folder_store().create('local','Test sources')
        server.folder_store().save_map('local',folder,0,{'version':1,'bridges':[]})
        with patch.object(server,'discover_serendipity') as mapping,patch.object(AllusionAgent,'search',side_effect=AssertionError('No search on text import')):
            status,job=self.request('/api/sources',dict(payload(),folder_id=folder))
            self.assertEqual(status,202)
            for _ in range(100):
                _,result=self.request('/api/jobs/'+job['job_id'])
                if result['status']!='running':break
                time.sleep(.02)
            self.assertEqual(result['status'],'complete',result)
            mapping.assert_not_called()
        saved=server.folder_store().get('local',folder)
        self.assertTrue(saved['stale']);self.assertEqual(len(saved['report_ids']),1)
        report=server.read_report(saved['report_ids'][0])
        self.assertEqual(report.sources[0].supplied_source['citation'],payload()['citation'])

    def test_shared_import_cannot_target_another_recipients_folder(self):
        store,_=AccessStore.initialize(self.root/'access.json')
        a=store.issue('A');b=store.issue('B');self.httpd.access_store=store
        folder=server.folder_store().create('shared:'+a['id'],'Private folder')
        status,_=self.request('/api/sources',dict(payload(),folder_id=folder),b['token'])
        self.assertEqual(status,404)
        self.assertEqual(self.request('/api/source-lookup',{'citation':payload()['citation']})[0],401)
        self.assertFalse(list((self.root/'research_archive').glob('*/data.json')))


if __name__=='__main__':unittest.main()
