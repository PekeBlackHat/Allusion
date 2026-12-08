"""Authored diagnostic fixtures, not independently reviewed benchmarks."""
import unittest
from copy import deepcopy
from unittest.mock import patch
from hypothesis import build,assess,propositions,entity_resolution,fidelity,attach
from allusion import SourceDoc
from scholarly_acquisition import plan_hypotheses,select_task,acquisition_task,screen_captures
from adaptive_research import options
from test_adaptive_research import state
from test_scholarly_acquisition import vectors

def doc(text,url='https://example.edu/new',**kw):
    return SourceDoc(title='Captured study',url=url,domain='example.edu',text=text,**kw)

def pair():
    a=doc('Hydraulic resistance reduces fluid flow in narrow channels. The study measures transport under controlled pressure.',url='https://one.edu/a')
    b=doc('Channel wall friction lowers fluid flow in narrow channels. Experiments isolate the effect of surface roughness.',url='https://two.edu/b')
    branch=dict(id='h',url=b.url,title='Wall friction',excerpt=b.text,mechanism='fluid flow',source_anchor=dict(url=a.url,title='Hydraulic resistance',excerpt=a.text))
    return branch,[a,b]

class HypothesisTests(unittest.TestCase):
    def test_complete_source_clauses_have_exact_locations_and_no_verdict(self):
        b,docs=pair();h=build(b,docs)
        self.assertTrue(h['actionable']);self.assertEqual(len(h['origins']),2)
        self.assertTrue(all(x['quotation']['verified'] for x in h['origins']))
        self.assertEqual(h['verification_status'],'proposed')
        self.assertTrue(h['alternatives'] and h['counterevidence'] and h['queries'])

    def test_generic_fragment_cannot_spend_search_budget(self):
        b,docs=pair();b['excerpt']='Twenty-eight manuscripts and the general context of society.'
        h=build(b,docs);self.assertFalse(h['actionable']);self.assertFalse(h['queries'])
        v=plan_hypotheses(state(),[],options({}),dict(bridges=[b],problem='Fluid flow'),['h'])
        self.assertFalse(v['tasks']);self.assertEqual(v['branch_reviews'][0]['status'],'needs_hypothesis_revision')

    def test_missing_original_capture_is_not_quote_verification(self):
        b,docs=pair();h=build(b,docs[:1]);self.assertFalse(h['actionable'])
        self.assertEqual(h['origins'][1]['quotation']['status'],'capture_unavailable')

    def test_changed_quote_fails_even_when_meaning_is_similar(self):
        d=doc('Temperature increases hydraulic resistance.');self.assertFalse(fidelity('Temperature raises hydraulic resistance.',[d],d.url)['verified'])
        self.assertFalse(fidelity('',[d],d.url)['verified'])

    def test_same_source_and_copied_origins_remain_dependent(self):
        b,docs=pair();b['url']=b['source_anchor']['url']
        h=build(b,docs);self.assertFalse(h['actionable']);self.assertEqual(h['origin_independence'],'dependent_or_related')

    def test_author_surname_and_persistent_identifiers_are_separate(self):
        a=dict(title='Anna van der Meer',excerpt='');b=dict(title='Elena van der Meer',excerpt='')
        self.assertEqual(entity_resolution(a,b,'van der Meer')['status'],'conflict')
        a['supplied_source']={'author':'Alex Kim','orcid':'0000-0001'};b['supplied_source']={'author':'Alex Kim','orcid':'0000-0002'}
        self.assertEqual(entity_resolution(a,b)['status'],'conflict')
        b['supplied_source']['orcid']='0000-0001';self.assertEqual(entity_resolution(a,b)['status'],'identifier_match')

    def test_different_words_can_provisionally_support_the_same_relation(self):
        a=assess('Hydraulic resistance reduces fluid flow.',doc('Hydraulic resistance lowers fluid flow.'))
        self.assertEqual(a['status'],'provisional_support');self.assertEqual(a['verification_status'],'unverified')

    def test_similarity_alone_is_not_support(self):
        a=assess('Hydraulic resistance reduces fluid flow.',doc('Hydraulic resistance occurs in textbooks about fluid flow.'),semantic_similarity=.999)
        self.assertEqual(a['status'],'insufficient_evidence')

    def test_negation_and_reversed_effect_are_provisional_contradictions(self):
        for evidence in ['Hydraulic resistance does not reduce fluid flow.','Hydraulic resistance increases fluid flow.']:
            self.assertEqual(assess('Hydraulic resistance reduces fluid flow.',doc(evidence))['status'],'provisional_contradiction')

    def test_reversed_subject_object_does_not_support(self):
        a=assess('Hydraulic resistance reduces fluid flow.',doc('Fluid flow reduces hydraulic resistance.'))
        self.assertEqual(a['status'],'insufficient_evidence')

    def test_hedged_claim_does_not_become_direct_documentation(self):
        a=assess('Hydraulic resistance reduces fluid flow.',doc('Hydraulic resistance may reduce fluid flow.'))
        self.assertEqual(a['status'],'insufficient_evidence');self.assertEqual(a['direct_documentation'],'requires_review')

    def test_scope_years_and_named_entities_cannot_be_ignored(self):
        cases=[('Protein inhibition reduces mortality in mice.','Protein inhibition reduces mortality in humans.'),
               ('The treatment reduces mortality by 10 percent.','The treatment reduces mortality by 80 percent.'),
               ('Anna van der Meer describes medieval medicine.','Elena van der Meer describes medieval medicine.')]
        for claim,evidence in cases:
            self.assertEqual(assess(claim,doc(evidence))['status'],'insufficient_evidence')

    def test_translation_requires_explicit_vocabulary_and_preserves_original(self):
        aliases=[['temperature','temperatura'],['increase','aumenta'],['hydraulic resistance','resistencia hidráulica']]
        d=doc('La temperatura aumenta la resistencia hidráulica.')
        self.assertEqual(assess('Temperature increases hydraulic resistance.',d)['status'],'insufficient_evidence')
        a=assess('Temperature increases hydraulic resistance.',d,aliases)
        self.assertEqual(a['status'],'provisional_support');self.assertIn('temperatura',a['passage']['quote'])

    def test_dependent_support_is_not_independent_corroboration(self):
        a=assess('Hydraulic resistance reduces fluid flow.',doc('Hydraulic resistance lowers fluid flow.'),independence=dict(status='dependent_or_related'))
        self.assertEqual(a['status'],'dependent_support')

    def test_inaccessible_evidence_and_ambiguous_claim_abstain(self):
        self.assertEqual(assess('Hydraulic resistance reduces fluid flow.',doc('',status='blocked'))['status'],'insufficient_evidence')
        self.assertEqual(assess('Interesting hydraulics.',doc('Hydraulic resistance reduces fluid flow.'))['status'],'insufficient_evidence')

    def test_domain_neutral_clause_recognition(self):
        cases=['Guild intermediaries regulate access to apprenticeship records.',
               'Enzyme inhibition reduces glucose uptake in cultured cells.',
               'Synaptic stimulation increases inhibitory currents in cortical neurons.',
               'Wall friction reduces fluid flow in narrow channels.',
               'Ice binding proteins inhibit ice recrystallization.']
        for sentence in cases:self.assertTrue(propositions(sentence),sentence)

    def test_metadata_cannot_starve_recursive_reads(self):
        metadata=acquisition_task('metadata','10.1234/a',provider='crossref',priority=20)
        root=acquisition_task('read',url='https://one.edu/a',priority=10);root['attempts']=3
        recursive=acquisition_task('read',url='https://two.edu/b',depth=1,priority=9)
        value=dict(tasks=[metadata,root,recursive],dispatch_history=['metadata','metadata'])
        self.assertEqual(select_task([metadata,recursive],value)['id'],recursive['id'])
        value['dispatch_history']=['read'];self.assertEqual(select_task([root,recursive],value)['id'],recursive['id'])

    def test_map_enrichment_preserves_original_branches_and_names(self):
        b,docs=pair();original=deepcopy(b);m=attach(dict(bridges=[b]),docs)
        self.assertEqual(m['bridges'][0]['id'],original['id']);self.assertEqual(m['bridges'][0]['excerpt'],original['excerpt'])
        self.assertEqual(m['hypothesis_audit']['actionable'],1)

    def test_proposition_capture_survives_recheck_without_identical_clue(self):
        from types import SimpleNamespace
        b,docs=pair();s=state();s['profile']['aliases']=[['hydraulic resistance','hydraulic impedance'],['fluid flow','water transport'],['narrow channels','microchannels']]
        contexts=[dict(id='origin',report=SimpleNamespace(sources=docs))]
        # plan() also indexes the report; use the existing real report fixture.
        from test_serendipity import empty_report
        report=empty_report();report.sources=docs;contexts[0]['report']=report
        value=plan_hypotheses(s,contexts,options({}),dict(bridges=[b],problem=s['profile']['question']),['h'])
        captured=doc('Hydraulic impedance lowers water transport in microchannels.')
        value['captures']=[captured.model_dump(mode='json')]
        value['tasks'].append(acquisition_task('read',url=captured.url,branch_ids=['h']))
        def predicted(pairs):return [dict(scores=dict(entailment=.999998,neutral=.000001,contradiction=.000001),truncated=False) for _ in pairs]
        with patch('nli_local.predict',side_effect=predicted):screen_captures(value,vectors,docs)
        self.assertEqual(len(value['captures']),1)
        self.assertTrue(any(a['status']=='provisional_support' for c in value['proposition_checks'] for a in c['assessments']))

    def test_neutral_or_unavailable_inference_does_not_fall_back_to_rule_support(self):
        from hypothesis import assess_semantically
        def neutral(pairs):return [dict(scores=dict(entailment=.01,neutral=.98,contradiction=.01),truncated=False) for _ in pairs]
        claim='Hydraulic resistance reduces fluid flow.';d=doc(claim)
        self.assertEqual(assess_semantically(claim,d,predictor=neutral)['status'],'insufficient_evidence')
        def failed(pairs):raise RuntimeError('fixture unavailable')
        self.assertEqual(assess_semantically(claim,d,predictor=failed)['status'],'insufficient_evidence')

    def test_nli_cache_and_provisional_labels_preserve_no_verification(self):
        from hypothesis import assess_semantically
        calls=[];cache={}
        def supported(pairs):calls.extend(pairs);return [dict(scores=dict(entailment=.999998,neutral=.000001,contradiction=.000001),truncated=False) for _ in pairs]
        claim='Hydraulic resistance reduces fluid flow.';d=doc(claim)
        for _ in range(2):result=assess_semantically(claim,d,predictor=supported,cache=cache)
        self.assertEqual(len(calls),1);self.assertEqual(result['status'],'provisional_support')
        self.assertEqual(result['verification_status'],'unverified');self.assertTrue(result['passage']['location']['verified'])

    def test_mixed_or_truncated_model_outputs_cannot_verify_a_relationship(self):
        from hypothesis import assess_semantically
        d=doc('Hydraulic resistance reduces fluid flow. Hydraulic resistance increases fluid flow.')
        def mixed(pairs):
            return [dict(scores=dict(entailment=.999998 if 'reduces' in premise else .000001,neutral=.000001,contradiction=.000001 if 'reduces' in premise else .999998),truncated=False) for premise,claim in pairs]
        result=assess_semantically('Hydraulic resistance reduces fluid flow.',d,predictor=mixed)
        self.assertEqual(result['status'],'mixed_evidence');self.assertEqual(result['verification_status'],'unverified')
        def truncated(pairs):return [dict(scores=dict(entailment=.999998,neutral=.000001,contradiction=.000001),truncated=True) for _ in pairs]
        self.assertEqual(assess_semantically('Hydraulic resistance reduces fluid flow.',d,predictor=truncated)['status'],'insufficient_evidence')

    def test_semantic_trace_distinguishes_neutral_from_abstention(self):
        from hypothesis import assess_semantically
        def neutral(pairs):return [dict(scores=dict(entailment=.00001,neutral=.99998,contradiction=.00001),truncated=False) for _ in pairs]
        def uncertain(pairs):return [dict(scores=dict(entailment=.4,neutral=.4,contradiction=.2),truncated=False) for _ in pairs]
        claim='Hydraulic resistance reduces fluid flow.';d=doc('The report discusses hydraulic resistance and fluid flow.')
        a=assess_semantically(claim,d,predictor=neutral);b=assess_semantically(claim,d,predictor=uncertain)
        self.assertEqual(a['decision']['label'],'neutral');self.assertEqual(b['decision']['label'],'abstain')
        self.assertEqual(a['status'],b['status']);self.assertEqual(a['human_review_status'],'not_reviewed')
        self.assertTrue(a['trace'][0]['quotation']['verified']);self.assertIn('score_below_threshold',b['trace'][0]['decision']['reasons'])

    def test_old_precision_cache_cannot_supply_new_model_scores(self):
        from hypothesis import assess_semantically
        from nli_local import REVISION
        from hashlib import sha256
        claim='Hydraulic resistance reduces fluid flow.';d=doc(claim);calls=[]
        old_key=sha256((REVISION+'|'+claim+'|'+claim).encode()).hexdigest()
        cached={old_key:dict(scores=dict(entailment=.99998,neutral=.00001,contradiction=.00001),truncated=False)}
        def neutral(pairs):calls.extend(pairs);return [dict(scores=dict(entailment=.00001,neutral=.99998,contradiction=.00001),truncated=False) for _ in pairs]
        result=assess_semantically(claim,d,predictor=neutral,cache=cached)
        self.assertTrue(calls);self.assertEqual(result['decision']['label'],'neutral')

    def test_malformed_model_output_is_explicit_abstention(self):
        from hypothesis import assess_semantically
        result=assess_semantically('Hydraulic resistance reduces fluid flow.',doc('Hydraulic resistance reduces fluid flow.'),predictor=lambda pairs:[])
        self.assertEqual(result['decision']['label'],'abstain');self.assertEqual(result['decision']['reasons'],['model_or_output_failure'])
