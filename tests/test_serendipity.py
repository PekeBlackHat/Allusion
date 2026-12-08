import json
import http.client
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

import numpy as np
import server
from allusion import AllusionAgent, SourceDoc
from serendipity import abstract_text, citation_pattern, discover, negative_passages, title_repeats_topic, excerpts
from test_pdf import pdf_bytes
from serendipity_grounding import topic_match, source_windows, supported_pair, seed_match, assess_pair, shared_context
from search_intent import SearchIntent


def work(wid, field, abstract='The model estimates an expensive process from sparse observations. Validation measures uncertainty and approximation error in the simulation.'):
    index={}
    for i,word in enumerate(abstract.split()):
        index.setdefault(word,[]).append(i)
    return {'id':'https://openalex.org/W'+wid,'display_name':'Paper '+wid,
            'doi':'https://doi.org/10.1234/'+wid,'abstract_inverted_index':index,
            'primary_topic':{'subfield':{'display_name':field},'field':{'display_name':field}}}


def empty_report():
    agent=AllusionAgent(delay_seconds=0)
    try:
        with patch.object(agent,'search',return_value=[]):
            return agent.explore('needle')
    finally:
        agent.session.close()


class MappingTests(unittest.TestCase):
    def test_large_map_keeps_distinct_evidence_and_bounds_extra_full_text_reads(self):
        topic='microfluidic channel pressure loss'
        passage='Microfluidic channel pressure loss depends on hydraulic resistance that governs pressure gradients and fluid transport in narrow channels.'
        root=work('0','Native',passage)
        candidates=[work(str(i),'Field '+str(i),passage) for i in range(1,36)]
        def search(params):
            if params.get('search')==topic: return {'results':[root]}
            if params.get('filter','').startswith('cites:'): return {'results':[]}
            return {'results':candidates}
        reads=[]
        class Agent:
            def fetch_text(self,hit):
                reads.append(hit.url)
                return SourceDoc(title=hit.title,url=hit.url,domain='example.org',status='fetch_failed')
        report=empty_report();report.topic=topic
        result=discover(report,web_search=False,encoder=lambda texts:np.array([[1.,0.] for _ in texts]),search=search,agent=Agent())
        self.assertEqual(len(result['bridges']),24)
        self.assertEqual(len({b['url'] for b in result['bridges']}),24)
        self.assertEqual(len(reads),5)
        self.assertEqual(sum(b['coverage']['status']=='abstract_only' for b in result['bridges']),19)
        for bridge in result['bridges']:
            self.assertIn(bridge['excerpt'],passage)
            self.assertIn(bridge['source_anchor']['excerpt'],passage)

    def test_same_topic_titles_are_not_surprises_and_quotes_start_at_sentences(self):
        self.assertTrue(title_repeats_topic('Finite-element physics-informed neural networks','Finite Element Analysis Neural Network'))
        self.assertFalse(title_repeats_topic('Surrogate models for climate dynamics','Finite Element Analysis Neural Network'))
        passage='A first sentence about models and observations. '+'A second sentence describes validation across multiple conditions. '*20
        for quote in excerpts(passage):
            self.assertIn(quote,passage)
            self.assertTrue(quote.startswith('A '))
    def test_abstract_reconstruction_preserves_repeated_words(self):
        text='A model is a model with uncertain observations.'
        self.assertEqual(abstract_text(work('1','Native',text)),text)
        self.assertEqual(abstract_text({'abstract_inverted_index':None}),'')

    def test_grounded_discovery_generalizes_across_subjects(self):
        cases=[
            ('Rosicrucian secret societies',
             'Rosicrucian secret societies used initiation rituals to maintain collective identity and transmit esoteric teachings across generations.',
             'Initiation rituals maintain collective identity and transmit esoteric teachings across generations in other communities.'),
            ('sourdough fermentation aroma',
             'Sourdough fermentation aroma depends on microbial cross-feeding and organic acids that regulate volatile compounds during fermentation.',
             'Microbial cross-feeding regulates organic acids and volatile compounds during fermentation in marine communities.'),
            ('microfluidic channel pressure loss',
             'Microfluidic channel pressure loss depends on hydraulic resistance that governs pressure gradients and fluid transport in narrow channels.',
             'Hydraulic resistance governs pressure gradients and fluid transport in narrow vascular channels in living organisms.'),
        ]
        for topic,source,target in cases:
            with self.subTest(topic=topic):
                root=work('1','Native',source);same=work('2','Native',target);bridge=work('3','Distant',target)
                retracted={**work('4','Elsewhere',target),'is_retracted':True}
                missing={**work('5','Other'),'abstract_inverted_index':None}
                unrelated=work('6','Wrong','An inverse problem reconstructs sparse measurements through tomography and mathematical regularization of neural parameters.')
                queries=[]
                def search(params):
                    queries.append(params)
                    if params.get('search')==topic: return {'results':[root]}
                    if params.get('filter','').startswith('cites:'): return {'results':[],'meta':{'count':0}}
                    return {'results':[root,same,bridge,retracted,missing,unrelated]}
                def encoder(texts): return np.array([[1.,0.] for _ in texts])
                class Agent:
                    def fetch_text(self,hit): return SourceDoc(title=hit.title,url=hit.url,domain='example.org',status='fetch_failed')
                report=empty_report();report.topic=topic
                result=discover(report,web_search=False,encoder=encoder,search=search,agent=Agent())
                self.assertEqual([b['work_id'] for b in result['bridges']],['https://openalex.org/W3','https://openalex.org/W2'])
                self.assertEqual([b['field_scope'] for b in result['bridges']],['cross_field','same_field'])
                b=result['bridges'][0]
                self.assertIn(b['excerpt'],abstract_text(bridge))
                self.assertIn(b['source_anchor']['excerpt'],abstract_text(root))
                self.assertEqual(b['coverage']['status'],'fetch_failed')
                quoted={q['search'].strip('"') for q in queries if q.get('search','').startswith('"')}
                self.assertTrue(all(q['search'].strip('"') in quoted for q in queries if 'search' in q and q['search']!=topic))
                self.assertLessEqual(result['audit']['expanded_searches'],3)
                self.assertEqual(result['grounding_version'],2)

    def test_title_can_supply_setting_but_not_replace_passage_evidence(self):
        question='Medieval pilgrimage and collective memory'
        title='Medieval pilgrimage and collective memory'
        passage='Collective memory develops through ritual movement and shared narratives in communities.'
        self.assertEqual(seed_match(question,title,passage),'title_and_passage')
        self.assertFalse(seed_match(question,title,'Neural parameters estimate hydraulic resistance and computational efficiency.'))
        self.assertFalse(seed_match(question,title,passage,'words'))

    def test_tentative_wording_needs_context_and_both_semantic_checks(self):
        source='Initiation rituals sustain collective identity through symbolic membership and shared teachings.'
        target='Rituals of initiation sustain collective identity through symbolic membership and shared teachings.'
        result=assess_pair('initiation rituals',source,target,.6,.85)
        self.assertEqual(result['tier'],'tentative')
        self.assertEqual(result['match_type'],'related_wording')
        self.assertIsNone(assess_pair('initiation rituals',source,target,.44,.99))
        self.assertIsNone(assess_pair('initiation rituals',source,target,.99,.71))
        self.assertIsNone(assess_pair('initiation rituals',source,'Rituals and initiation describe a tomography benchmark.',1.,1.))
        self.assertNotIn('ritual',shared_context('initiation rituals',source,target))
        self.assertEqual(assess_pair('initiation rituals',source,source,.6,.85)['tier'],'supported')
        self.assertEqual(assess_pair('initiation rituals',source,source,.48,.85)['tier'],'tentative')

    def test_wider_search_recovers_neighboring_subfield_without_weakening_checks(self):
        report=empty_report();report.topic='microfluidic channel pressure loss'
        origin=work('1','Microfluidics','Microfluidic channel pressure loss depends on hydraulic resistance that governs pressure gradients and fluid transport in narrow channels.')
        target=work('2','Biomechanics','Hydraulic resistance governs pressure gradients and fluid transport in narrow vascular channels in living organisms.')
        for item in (origin,target): item['primary_topic']['field']['display_name']='Engineering'
        class Agent:
            def fetch_text(self,hit): return SourceDoc(title=hit.title,url=hit.url,domain='example.org',status='fetch_failed')
        def search(params):
            if params.get('search')==report.topic: return {'results':[origin]}
            if params.get('search','').startswith('"') or params.get('filter','').startswith('cites:'): return {'results':[]}
            return {'results':[origin,target,target]}
        result=discover(report,web_search=False,encoder=lambda texts:np.array([[1.,0.] for _ in texts]),search=search,agent=Agent())
        self.assertEqual(result['audit']['expanded_searches'],3)
        self.assertEqual(len(result['bridges']),1)
        self.assertEqual(result['bridges'][0]['field_scope'],'neighboring_field')

    def test_unrelated_origin_cannot_be_rescued_by_high_vector_similarity(self):
        report=empty_report();report.topic='Rosicrucian Nehimilim Secret Society'
        def search(params): return {'results':[work('1','Physics')]}
        with patch('serendipity.embed') as encoder:
            result=discover(report,web_search=False,search=search,encoder=encoder)
        encoder.assert_not_called()
        self.assertEqual(result['bridges'],[])
        self.assertEqual(result['translations'],[])
        self.assertEqual(result['queries'],[report.topic])

    def test_no_semantic_support_means_no_expansion(self):
        report=empty_report();report.topic='acoustic honeybee monitoring'
        def encoder(texts): return np.array([[1.,0.]]+[[0.,1.] for _ in texts[1:]])
        with patch('serendipity.openalex',return_value={'results':[work('1','Biology','Acoustic honeybee monitoring uses spectral entropy to identify acoustic anomalies and changes in insect colony behaviour.')]}) as search:
            result=discover(report,web_search=False,encoder=encoder,search=search)
        self.assertEqual(result['bridges'],[])
        self.assertEqual(result['translations'],[])
        self.assertEqual(search.call_count,1)

    def test_rate_limit_is_not_reported_as_an_empty_map(self):
        with patch('serendipity.openalex',side_effect=ValueError('Source returned HTTP 429.')) as search:
            with self.assertRaisesRegex(RuntimeError,'rate-limited.*saved map is preserved'):
                discover(empty_report(),search=search,web_search=False)
            self.assertEqual(search.call_count,1)

    def test_same_phrase_without_context_does_not_make_a_bridge(self):
        source='Rosicrucian initiation rituals establish collective identity through esoteric teachings and symbolic membership.'
        target='Initiation rituals is the name given to a computational benchmark for optimization of tomography.'
        self.assertFalse(supported_pair('initiation rituals',source,target,1.,1.))
        self.assertFalse(supported_pair('inverse problems',source,target,1.,1.))

    def test_word_intent_and_late_passages_keep_specificity(self):
        self.assertFalse(topic_match('Medieval pilgrimage and collective memory','Medieval Iceland expressed collective memory through saga narratives.'))
        self.assertFalse(topic_match('sourdough fermentation aroma','Wine fermentation produces complex aroma compounds.'))
        self.assertFalse(topic_match('"secret societies" Nephilim','Secret societies developed initiation rites.',mode='words'))
        self.assertTrue(topic_match('"secret societies" Nephilim','Secret societies claimed a Nephilim ancestry.',mode='words'))
        text='A generic opening about geometry. '*30+'Rosicrucian secret societies used initiation rituals and esoteric teachings to maintain a collective identity across generations.'
        windows=source_windows(text)
        self.assertTrue(any('Rosicrucian' in p for p in windows))
        self.assertTrue(all(p in text for p in windows))

    def test_citation_sample_is_not_a_claim_of_being_ignored(self):
        native=work('1','Native')
        sample=[work(str(i),'Other') for i in range(12)]+[{'id':'unknown'}]
        result=citation_pattern(native,sample,100)
        self.assertTrue(result['sampled'])
        self.assertEqual(result['classified'],12)
        self.assertTrue(result['notable'])
        self.assertIn('not proof',result['note'])
        self.assertFalse(citation_pattern(native,sample[:2],100)['notable'])

    def test_negative_results_are_exact_quotes_with_page_provenance(self):
        quote='The tested method did not improve the measured recovery rate in the validation experiment.'
        doc=SourceDoc(title='Paper',url='https://example.org/paper.pdf',domain='example.org',text_pages=[{'page':73,'text':quote,'complete':True}])
        results=negative_passages(doc)
        self.assertEqual(results[0]['page'],73)
        self.assertIn(results[0]['excerpt'],quote)
        self.assertIn('Possible',results[0]['caveat'])
        doc.status='fetch_failed';doc.text_pages=[];doc.text=quote
        self.assertEqual(negative_passages(doc),[])

    def test_deep_pdf_reaches_late_appendix_and_reports_omissions(self):
        agent=AllusionAgent(delay_seconds=0);agent.deep_pdf=True
        from allusion import SearchResult
        from unittest.mock import Mock
        response=Mock(url='https://example.org/paper.pdf',headers={'Content-Type':'application/pdf'},content=pdf_bytes(['Opening content. '*50]*70+['The experiment did not improve performance under the tested boundary conditions.']))
        try:
            with patch('allusion.public_get',return_value=response):
                doc=agent.fetch_text(SearchResult(title='Long paper',url=response.url))
            self.assertEqual(len(doc.text_pages),50)
            self.assertEqual(doc.text_pages[-1]['page'],71)
            self.assertFalse(doc.extraction['complete'])
            self.assertTrue(any(f['page']==71 for f in negative_passages(doc)))
        finally:
            agent.session.close()


class MapApiTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        (self.root/'sample').mkdir();(self.root/'sample'/'data.json').write_text(empty_report().model_dump_json(),encoding='utf-8')
        self.patcher=patch.object(server,'ARCHIVE',self.root);self.patcher.start()
        self.httpd=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler)
        self.thread=threading.Thread(target=self.httpd.serve_forever,daemon=True);self.thread.start()

    def tearDown(self):
        self.httpd.shutdown();self.httpd.server_close();self.thread.join();self.patcher.stop();self.temp.cleanup()

    def request(self,path,data=None,headers=None):
        conn=http.client.HTTPConnection('127.0.0.1',self.httpd.server_port)
        conn.request('POST' if data is not None else 'GET',path,json.dumps(data) if data is not None else None,{'Content-Type':'application/json',**(headers or {})})
        response=conn.getresponse();status=response.status;body=json.loads(response.read());conn.close();return status,body

    def test_owner_scope_and_request_validation(self):
        self.assertEqual(self.request('/api/serendipity/sample')[1],{'map':None})
        for data in [{'report_id':'../sample'},{'report_id':'sample','problem':[]},{'report_id':'sample','problem':'x'*2001}]:
            self.assertEqual(self.request('/api/serendipity',data)[0],400)
        self.assertEqual(self.request('/api/serendipity',{'report_id':'sample'}, {'Origin':'https://evil.example'})[0],403)
        class Access:
            def identify(self,token):return 'other' if token=='key' else None
            def owns_report(self,r,owner):return False
        self.httpd.access_store=Access()
        self.assertEqual(self.request('/api/serendipity/sample')[0],401)
        self.assertEqual(self.request('/api/serendipity/sample',headers={'Authorization':'Bearer key'})[0],404)
        self.assertEqual(self.request('/api/serendipity',{'report_id':'sample'},{'Authorization':'Bearer key'})[0],404)

    def test_map_is_saved_with_original_report_and_export(self):
        result={'version':1,'problem':'needle','model':'test','topic':'needle','scope':'Candidate only','translations':[],'bridges':[],'negative_results':[],'queries':[],'warnings':[]}
        # Historical individual maps remain readable/exportable after moving to folders.
        server.save_serendipity('sample',server.read_report('sample'),result)
        self.assertEqual(self.request('/api/serendipity/sample')[1]['map']['problem'],'needle')
        self.assertIn('Serendipity map',server.read_report('sample').markdown)
        self.assertEqual(len(list(self.root.glob('*/data.json'))),1)

    def test_clear_preserves_research_and_removes_map_from_exports(self):
        report=server.read_report('sample')
        original=report.model_dump()
        result={'version':1,'problem':'needle','model':'test','topic':'needle','scope':'Candidate only','translations':[],'bridges':[],'negative_results':[],'queries':[],'warnings':[]}
        server.save_serendipity('sample',report,result)
        status,response=self.request('/api/serendipity',{'report_id':'sample','action':'clear'})
        self.assertEqual(status,200);self.assertTrue(response['cleared'])
        self.assertEqual(server.read_report('sample').model_dump(),original)
        self.assertEqual((self.root/'sample'/'report.md').read_text(encoding='utf-8'),original['markdown'])
        self.assertIsNone(self.request('/api/serendipity/sample')[1]['map'])
        self.assertEqual(self.request('/api/serendipity',{'report_id':'sample','action':'clear'})[0],200)
        with patch.object(server,'discover_serendipity',return_value=result):
            folder=server.folder_store().create('local','Sample folder',['sample'])
            status,job=self.request('/api/serendipity',{'folder_id':folder})
            self.assertEqual(status,202)
            self.assertTrue(server.BUSY.acquire(timeout=5));server.BUSY.release()
        self.assertEqual(self.request('/api/jobs/'+job['job_id'])[1]['status'],'complete')
        self.assertEqual(len(list(self.root.glob('*/data.json'))),1)

    def test_clear_cannot_race_a_running_job_or_cross_owner(self):
        self.assertTrue(server.BUSY.acquire(blocking=False))
        try:
            self.assertEqual(self.request('/api/serendipity',{'report_id':'sample','action':'clear'})[0],409)
        finally: server.BUSY.release()
        self.assertEqual(self.request('/api/serendipity',{'report_id':'../sample','action':'clear'})[0],400)
        self.assertEqual(self.request('/api/serendipity',{'report_id':'sample','action':[]})[0],400)
        self.assertEqual(self.request('/api/serendipity',{'report_id':'sample','action':'clear'},{'Origin':'https://evil.example'})[0],403)
        class Access:
            def identify(self,token): return 'other' if token=='key' else None
            def owns_report(self,r,owner): return False
        self.httpd.access_store=Access()
        self.assertEqual(self.request('/api/serendipity',{'report_id':'sample','action':'clear'})[0],401)
        self.assertEqual(self.request('/api/serendipity',{'report_id':'sample','action':'clear'},{'Authorization':'Bearer key'})[0],404)

    def test_model_failure_preserves_report_and_releases_worker(self):
        before=(self.root/'sample'/'data.json').read_bytes()
        folder=server.folder_store().create('local','Sample folder',['sample'])
        with patch.object(server,'discover_serendipity',side_effect=RuntimeError('Model unavailable')):
            _,job=self.request('/api/serendipity',{'folder_id':folder})
            self.assertTrue(server.BUSY.acquire(timeout=5));server.BUSY.release()
        self.assertEqual(self.request('/api/jobs/'+job['job_id'])[1]['status'],'failed')
        self.assertEqual((self.root/'sample'/'data.json').read_bytes(),before)

    def test_new_maps_require_a_folder(self):
        with patch.object(server,'discover_serendipity') as discover_mock:
            status,response=self.request('/api/serendipity',{'report_id':'sample'})
        self.assertEqual(status,400)
        self.assertIn('folder',response['error'])
        discover_mock.assert_not_called()


if __name__=='__main__':unittest.main()
