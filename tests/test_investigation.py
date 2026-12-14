import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from allusion import SourceDoc
from investigation import InvestigationStore, decorate, dossier, retrieve, source_catalog, search_plan
from test_serendipity import empty_report
from test_research_folders import FolderApiTests
import server


def contexts():
    examples = [
        ('history','A medieval witness','The hydrus narrative describes a creature entering the crocodile and destroying it from within. This textual witness provides an example of inversion in an earlier manuscript tradition, not evidence of later medical influence.'),
        ('biology','Fermentation experiment','Temperature controls fermentation kinetics in yeast cultures. The controlled experiment found a lower growth rate under refrigeration, although acidity varied with the substrate and oxygen supply. This finding needs replication.'),
        ('engineering','Channel flow experiment','Hydraulic resistance controls fluid pressure loss in narrow channels. The channel geometry and viscosity change the pressure gradient. These measurements do not establish a comparable resistance law for urban traffic flow.'),
        ('francais','Un témoin','La perméabilité des membranes dépend du milieu et de la structure. Cette observation ne démontre pas une transmission historique entre les traditions savantes ni une relation de causalité entre les textes.')]
    report=empty_report()
    report.sources=[SourceDoc(url='https://example.org/'+rid,title=title,domain='example.org',status='ok',text=text,
                     text_pages=[{'page':7,'text':text,'complete':True}],extraction={'complete':False,'scope':'One captured PDF page.'}) for rid,title,text in examples]
    return [dict(id='saved-report',report=report)]


class InvestigationTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.store=InvestigationStore(Path(self.temp.name)/'folders.sqlite3')
        self.folder=self.store.create('alice','Research',['saved-report']);self.contexts=contexts()
        self.state=self.store.get_state('alice',self.folder)

    def tearDown(self): self.temp.cleanup()

    def mutate(self,action,**data):
        self.state=self.store.mutate('alice',self.folder,self.state['revision'],action,data,self.contexts)
        return self.state

    def claim(self,**kwargs):
        self.mutate('add_claim',text='The hydrus narrative influenced medical theories.',relation='influence',**kwargs)
        return self.state['claims'][-1]['id']

    def attach(self,cid,**kwargs):
        passage=source_catalog(self.contexts)[1][0]
        self.mutate('attach',claim_id=cid,passage_id=passage['id'],**kwargs)
        return self.state['claims'][-1]['evidence'][-1]

    def test_only_explicit_revision_carries_reason_and_selected_evidence(self):
        cid=self.claim()
        e=self.attach(cid,stance='challenges',note='Original assessment')
        self.mutate('edit_claim',claim_id=cid,text='Corrected earlier text',relation='description')
        self.assertNotIn('revisions',self.state['claims'][0])
        self.mutate('review',claim_id=cid,verdict='challenged',note='Keep this review')
        for reason,ids in [(' ',[]),('Why',['unknown']),('Why',[e['id'],e['id']])]:
            with self.assertRaises(ValueError):
                self.mutate('revise_claim',claim_id=cid,text='Revised',reason=reason,evidence_ids=ids)
        self.mutate('revise_claim',claim_id=cid,text='Revised',reason='New reading',evidence_ids=[e['id']])
        self.mutate('revise_claim',claim_id=cid,text='Again',reason='Another reading')
        c=self.store.get_state('alice',self.folder)['claims'][0]
        self.assertTrue(c['review']['stale'])
        first,second=c['revisions']
        self.assertEqual((first['previous'],first['revised'],first['reason']),('Corrected earlier text','Revised','New reading'))
        self.assertEqual(first['evidence'][0]['record'],e['record'])
        self.assertEqual(second['previous'],first['revised'])
        self.assertEqual(second['evidence'],[])

    def test_explanations_require_distinct_active_claims(self):
        a,b=self.claim(),self.claim()
        for ids in [[a],[a,a],[a,b]]:
            with self.assertRaises(ValueError):
                self.mutate('explanations',observation='Shared observation',claims=ids)
        self.mutate('edit_claim',claim_id=b,text='Alternative',relation='description')
        self.mutate('explanations',observation='Shared observation',claims=[a,b])
        self.mutate('archive',claim_id=b,archived=True)
        with self.assertRaises(ValueError):
            self.mutate('explanations',observation='Shared observation',claims=[a,b])
        self.assertEqual(self.state['explanations'][0]['wording'][1],'Alternative')

    def test_third_face_is_an_annotation_not_a_review(self):
        cid=self.claim()
        e=self.attach(cid,stance='challenges',note='Original assessment')
        self.mutate('review',claim_id=cid,verdict='challenged',note='Existing review')
        review=self.state['claims'][0]['review']
        revision=self.state['revision']
        args=dict(claim_id=cid,evidence_id=e['id'])
        with self.assertRaises(ValueError):self.mutate('reasoning_note',**args,rationale='  ')
        with self.assertRaises(ValueError):self.mutate('reasoning_note',claim_id=cid,evidence_id='other',questions='Why?')
        self.mutate('reasoning_note',**args,rationale='A note',questions='What is missing?',
                    assumptions='A',limitations='B',verdict='supported',excerpt='invented')
        current=self.store.get_state('alice',self.folder)['claims'][0]
        self.assertEqual(current['review'],review)
        note=current['evidence'][0].pop('reasoning')
        self.assertEqual(current['evidence'][0],e)
        self.assertEqual(note['questions'],'What is missing?')
        self.assertEqual(note['claim_text'],current['text'])
        with self.assertRaises(RuntimeError):
            self.store.mutate('alice',self.folder,revision,'reasoning_note',args,self.contexts)

    def test_generalized_retrieval_and_exact_pdf_locations(self):
        for query,title in [('hydrus','A medieval witness'),('yeast fermentation','Fermentation experiment'),('hydraulic resistance','Channel flow experiment')]:
            result=retrieve(self.contexts,query,{'aliases':[]})
            record=result['candidates'][0]['record'];self.assertEqual(record['title'],title)
            p=record['provenance'];doc=next(d for d in self.contexts[0]['report'].sources if d.title==title)
            self.assertEqual(record['excerpt'],doc.text_pages[0]['text'][p['start']:p['end']]);self.assertEqual(p['page'],7)
            self.assertFalse(record['capture']['complete'])
        french=retrieve(self.contexts,'membrane permeability',{'aliases':[['permeability','perméabilité']]})
        self.assertEqual(french['candidates'][0]['record']['title'],'Un témoin')
        self.assertEqual(retrieve(self.contexts,'astronaut orbit',{'aliases':[]})['candidates'],[])

    def test_semantic_candidates_never_become_support(self):
        result=retrieve(self.contexts,'a process crosses a boundary',{},True,encoder=lambda texts:np.array([[1.,0.] for _ in texts]))
        self.assertEqual(result['semantic_compared'],4)
        self.assertTrue(result['candidates']);self.assertNotIn('stance',result['candidates'][0])
        self.assertEqual(self.store.get_state('alice',self.folder)['claims'],[])

    def test_no_fabricated_quotes_or_parallel_witness_causal_upgrade(self):
        cid=self.claim()
        with self.assertRaises(ValueError):self.mutate('attach',claim_id=cid,passage_id='invented',excerpt='fake')
        evidence=self.attach(cid,stance='supports',witness='parallel',evidence_class='direct_documentation',excerpt='forged')
        self.assertNotEqual(evidence['record']['excerpt'],'forged')
        with self.assertRaises(ValueError):self.mutate('review',claim_id=cid,verdict='supported',note='Similarity is enough.')
        self.mutate('review',claim_id=cid,verdict='insufficient',note='A parallel narrative does not establish transmission.')
        self.assertEqual(self.state['claims'][0]['review']['by'],'researcher')

    def test_chronological_control_and_review_invalidation(self):
        cid=self.claim(chronology={'cause_start':1500,'cause_end':1520,'effect_start':1200,'effect_end':1250})
        self.attach(cid,stance='supports',witness='exact',evidence_class='direct_documentation')
        with self.assertRaises(ValueError):self.mutate('review',claim_id=cid,verdict='supported',note='Direct reading.')
        self.mutate('edit_claim',claim_id=cid,text='The sources are comparable.',relation='comparison')
        self.mutate('review',claim_id=cid,verdict='supported',note='Limited to the attached passages.')
        self.mutate('edit_claim',claim_id=cid,text='A materially different claim.',relation='comparison')
        self.assertTrue(self.state['claims'][0]['review']['stale'])

    def test_context_only_and_missing_sources_cannot_support_claim(self):
        cid=self.claim();self.mutate('edit_claim',claim_id=cid,text='A comparison.',relation='comparison')
        e=self.attach(cid,stance='context')
        with self.assertRaises(ValueError):self.mutate('review',claim_id=cid,verdict='supported',note='Context only.')
        self.mutate('assess_evidence',claim_id=cid,evidence_id=e['id'],stance='supports')
        self.mutate('review',claim_id=cid,verdict='supported',note='Reviewed this limited comparison.')
        current=decorate(self.state,[])
        self.assertTrue(current['claims'][0]['review']['stale']);self.assertEqual(current['claims'][0]['evidence'][0]['availability'],'not_in_current_capture')
        self.assertEqual(current['claims'][0]['evidence'][0]['record']['excerpt'],e['record']['excerpt'])

    def test_challenging_evidence_and_immutable_audit(self):
        cid=self.claim();e=self.attach(cid,stance='supports')
        self.mutate('assess_evidence',claim_id=cid,evidence_id=e['id'],stance='challenges',note='The passage denies the proposed influence.')
        self.mutate('review',claim_id=cid,verdict='challenged',note='Opposing evidence retained.')
        history=self.store.versions('alice',self.folder)
        self.assertEqual(history[1]['claims'][0]['evidence'][0]['stance'],'supports')
        self.assertEqual(history[-1]['claims'][0]['evidence'][0]['stance'],'challenges')
        with self.assertRaises(FileNotFoundError):self.store.versions('bob',self.folder)
        with self.assertRaises(RuntimeError):self.store.mutate('alice',self.folder,0,'add_claim',{'text':'stale'},self.contexts)

    def test_profile_vocabulary_mechanisms_and_searches_do_not_invent_facts(self):
        self.mutate('profile',question='How do barriers operate?',context='Compare experiments and historical representations.',aliases=[['hydrus','water serpent']])
        cid=self.claim(mechanism={'medium':'fluid channel','boundary':'permeable membrane'})
        self.mutate('add_claim',text='A membrane controls transfer.',mechanism={'medium':'fluid channel','boundary':'permeable membrane'})
        decorated=decorate(self.state,self.contexts)
        self.assertEqual(decorated['mechanism_comparisons'][0]['classification'],'researcher_model_comparison')
        plan=search_plan(self.state['claims'][0],self.state['profile'])
        self.assertIn('challenge',{p['direction'] for p in plan})
        self.assertTrue(any('water serpent' in p['query'] for p in plan))
        self.store.record_search('alice',self.folder,cid,'challenge','Counterexample query','saved-report')
        self.assertTrue(decorate(self.store.get_state('alice',self.folder),self.contexts)['claims'][0]['searches'][0]['available'])

    def test_export_escapes_and_keeps_counterevidence(self):
        cid=self.claim();self.attach(cid,stance='challenges',note='<script>evil()</script>')
        output=dossier(decorate(self.state,self.contexts),'<img src=x onerror=evil()>')
        self.assertIn('challenges',output);self.assertIn('PDF page 7',output)
        self.assertIn('&lt;script&gt;',output);self.assertNotIn('<script>',output);self.assertNotIn('<img src=x',output)

    def test_hypothesis_export_preserves_provisional_status_and_legacy_search_logs(self):
        from hypothesis import build
        from test_hypothesis import pair
        branch,docs=pair();h=build(branch,docs);h['statement']='<script>untrusted hypothesis</script>'
        state=decorate(self.state,self.contexts)
        state['adaptive']=dict(question='A test',reason='Completed',counters={},tasks=[],citation_edges=[],
            search_log=[dict(query='Source proposition',status='returned',provider='web/DDGS')],hypothesis_version=1,
            branch_reviews=[dict(title='Proposition comparison',hypothesis=h)],proposition_checks=[])
        output=dossier(state,'Evidence')
        self.assertIn('Structured hypotheses',output);self.assertIn('Time not recorded',output)
        self.assertIn('Verification: proposed',output);self.assertIn('Counterevidence',output)
        self.assertIn('&lt;script&gt;',output);self.assertNotIn('<script>',output)


class InvestigationApiTests(FolderApiTests):
    # Reuse real HTTP fixture; inherited folder regressions also verify compatibility.
    def test_claim_api_ownership_revision_csrf_and_capture_validation(self):
        key=self.create();path='/api/investigations/'+key
        status,state=self.request(path);self.assertEqual(status,200)
        payload={'action':'add_claim','folder_id':key,'revision':state['revision'],'text':'A testable claim'}
        status,state=self.request('/api/investigations',payload);self.assertEqual(status,200)
        self.assertEqual(self.request('/api/investigations',payload)[0],409)
        self.assertEqual(self.request('/api/investigations',{**payload,'revision':1},{'Origin':'https://evil.example'})[0],403)
        self.assertEqual(self.request('/api/investigations',{'action':'attach','folder_id':key,'revision':1,'claim_id':state['claims'][0]['id'],'passage_id':'invented'})[0],400)
        with self.assertRaises(FileNotFoundError):server.investigation_store().get_state('bob',key)
        status,export=self.request(path+'?history=1');self.assertEqual(status,200);self.assertEqual(len(export['audit_versions']),1)

    def test_investigation_query_returns_to_project_and_records_completed_search(self):
        key=self.create();state=server.investigation_store().mutate('local',key,0,'add_claim',{'text':'A defensible claim'},[])
        cid=state['claims'][0]['id'];report=server.read_report('alpha')
        with patch.object(server.AllusionAgent,'explore',return_value=report),patch.object(server,'save_report',side_effect=self.saved_query):
            status,job=self.request('/api/research',{'topic':'Find conflicting evidence','folder_id':key,'refresh_map':False,'investigation_claim_id':cid,'investigation_direction':'challenge'})
            self.assertEqual(status,202);self.assertEqual(self.wait_job(job)['status'],'complete')
        state=self.request('/api/investigations/'+key)[1]
        self.assertEqual(state['claims'][0]['searches'][0]['report_id'],'new-query')
        self.assertTrue(state['claims'][0]['searches'][0]['available'])

    def test_shared_account_cannot_read_export_mutate_or_search_another_investigation(self):
        class Access:
            def identify(self,token): return token if token in {'alice','bob'} else None
            def owns_report(self,rid,owner): return owner=='alice' and rid in {'alpha','beta'}
        self.httpd.access_store=Access()
        alice={'Authorization':'Bearer alice'};bob={'Authorization':'Bearer bob'}
        key=self.create(headers=alice)
        status,state=self.request('/api/investigations',{'action':'add_claim','folder_id':key,'revision':0,'text':'Private project claim'},alice)
        self.assertEqual(status,200)
        for suffix in ('','?history=1','?format=html'):
            self.assertEqual(self.request('/api/investigations/'+key+suffix,headers=bob)[0],404)
        for action in ('find','add_claim'):
            self.assertEqual(self.request('/api/investigations',{'action':action,'folder_id':key,'revision':1,'text':'Other','claim_id':state['claims'][0]['id']},bob)[0],404)

    def test_compass_is_default_map_focus_and_changes_mark_previous_map_stale(self):
        key=self.create();store=server.investigation_store()
        state=store.mutate('local',key,0,'profile',{'question':'How does the evidence describe transfer?'},[])
        with patch.object(server,'discover_serendipity',return_value={'version':1,'bridges':[]}) as mapping:
            status,job=self.request('/api/serendipity',{'folder_id':key})
            self.assertEqual(status,202);self.assertEqual(self.wait_job(job)['status'],'complete')
        self.assertEqual(mapping.call_args.args[1],'How does the evidence describe transfer?')
        store.mutate('local',key,state['revision'],'profile',{'question':'A changed focus'},[])
        self.assertTrue(server.folder_store().get('local',key)['stale'])

