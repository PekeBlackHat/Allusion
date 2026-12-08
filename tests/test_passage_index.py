import unittest
from unittest.mock import patch
import numpy as np

from allusion import AllusionReport, SourceDoc
from passage_index import PassageIndex
from search_intent import SearchIntent


LEFT = ('The medieval elephant illustrations refer to Eleazar and the Book of Maccabees. '
        'The account describes soldiers carried in towers and an elephant killed during the battle. '
        'The author considers how this narrative informed the interpretation of animal imagery.')
RIGHT = ('Eleazar dies beneath an elephant in Maccabees, a narrative about the battle and its soldiers. '
         'This article examines the literary interpretation of the account and questions whether '
         'the narrative describes the historical battle accurately.')


def report(key, text, pages=None, question='Eleazar, elephants, and Maccabees', role='secondary'):
    doc = SourceDoc(title='Interpretation '+key, url='https://example.org/'+key, domain='example.org',
                    text=text, text_pages=pages or [], historical_source_type=role,
                    supplied_source={'citation':'Citation '+key}, extraction={'complete':False})
    value = AllusionReport(topic=question,query=question,generated_at='2026-10-30',sources=[doc],
                          themes=[],niche_signals=[],mainstream_signals=[],allusions=[],observations=[],
                          analytical_findings=[],cautions=[],markdown='')
    return {'id':key,'report':value}


def same_vectors(texts):
    return np.array([[1.,0.] for _ in texts])


class PassageIndexTests(unittest.TestCase):
    def test_late_pdf_evidence_is_indexed_with_exact_offsets_and_citations(self):
        front = 'An editorial introduction discusses the process of digitization and the publication history of this edition. '*90
        contexts = [report('a', front+'\n'+LEFT, [{'page':1,'text':front},{'page':90,'text':LEFT,'complete':True}]),
                    report('b',RIGHT,[{'page':12,'text':RIGHT,'complete':True}])]
        index = PassageIndex(contexts)
        bridges = index.connections(same_vectors)
        self.assertTrue(bridges)
        pair = bridges[0]['evidence_pair']
        self.assertEqual([p['provenance']['page'] for p in pair],[90,12])
        self.assertIn('Eleazar',bridges[0]['direction'])
        self.assertIn('Maccabees',bridges[0]['direction'])
        for item,body in zip(pair,[LEFT,RIGHT]):
            p = item['provenance']
            self.assertEqual(body[p['start']:p['end']],item['excerpt'])
            self.assertTrue(p['citation'].startswith('Citation'))
        self.assertEqual(contexts[0]['report'].sources[0].text,front+'\n'+LEFT)

    def test_unrelated_same_name_and_high_similarity_cannot_supply_context(self):
        unrelated = 'Eleazar calculates mortgage interest for a portfolio of municipal bonds. His financial model predicts repayment schedules and investment profitability under changing credit conditions.'
        index = PassageIndex([report('a',LEFT),report('b',unrelated,question='Eleazar mortgage portfolios')])
        self.assertEqual(index.connections(same_vectors),[])

    def test_semantic_disagreement_rejects_shared_wording(self):
        def vectors(texts):
            return np.array([[0.,1.] if t==RIGHT else [1.,0.] for t in texts])
        index = PassageIndex([report('a',LEFT),report('b',RIGHT)])
        self.assertEqual(index.connections(vectors),[])

    def test_editorial_and_catalogue_provenance_remain_separate(self):
        context = report('a',LEFT,[{'page':1,'text':'Introduction to the Digital Edition\n'+LEFT},
                                 {'page':2,'text':'THE ORIGINAL ARTICLE\n'+LEFT}])
        index = PassageIndex([context,report('b',RIGHT)])
        self.assertEqual(index.records[0]['provenance']['material_kind'],'editorial_commentary')
        self.assertFalse(index.eligible(index.records[0]))
        bridges = index.connections(same_vectors)
        self.assertTrue(bridges)
        self.assertEqual(bridges[0]['source_anchor']['provenance']['page'],2)
        context['report'].sources[0].source_assessment.material_kind='catalogue'
        context['report'].sources[0].text_pages=[]
        index=PassageIndex([context,report('b',RIGHT)])
        self.assertEqual(index.records[0]['provenance']['material_kind'],'catalogue_description')
        self.assertTrue(all(b['evidence_tier']=='tentative' for b in index.connections(same_vectors)))

    def test_copies_are_not_independent_evidence(self):
        index = PassageIndex([report('a',LEFT),report('copy',LEFT)])
        self.assertEqual(index.audit['skipped_duplicate_sources'],1)
        self.assertEqual(index.connections(same_vectors),[])

    def test_duplicate_url_uses_fullest_capture_and_keeps_other_questions(self):
        brief=report('a','An unrelated note about the history of publishing and printing, with no discussion of the battles or animal imagery in the original documents.',question='Publishing and printing')
        full=report('b',LEFT,[{'page':26,'text':LEFT}],question='Eleazar and Maccabees')
        full['report'].sources[0].url=brief['report'].sources[0].url
        index=PassageIndex([brief,full,report('c',RIGHT)])
        self.assertEqual(index.audit['sources'],2)
        entry=index.docs['https://example.org/a']
        self.assertEqual(len(entry['questions']),2)
        bridges=index.connections(same_vectors)
        self.assertTrue(bridges)
        source=next(p for p in bridges[0]['evidence_pair'] if p['url']=='https://example.org/a')
        self.assertEqual(source['provenance']['page'],26)
        self.assertEqual(source['report_id'],'b')

    def test_large_folder_budget_is_disclosed_and_balanced(self):
        contexts=[report(str(i),LEFT+'\n\n'+('Different background paragraphs about old libraries and their collections. '*80),
                         question='Eleazar and elephants') for i in range(4)]
        for i,c in enumerate(contexts):c['report'].sources[0].text += ' Unique ending '+str(i)
        with patch('passage_index.SEMANTIC_LIMIT',8):
            index=PassageIndex(contexts)
            index.connections(same_vectors)
        self.assertEqual(index.audit['sources'],4)
        self.assertEqual(index.audit['semantic_passages'],8)
        self.assertGreater(index.audit['passages'],8)

    def test_literal_word_intent_is_preserved(self):
        a=report('a',LEFT,question='Eleazar "literal missing phrase"')
        a['report'].search_intent=SearchIntent(mode='words',focus=a['report'].topic)
        index=PassageIndex([a,report('b',RIGHT)])
        self.assertEqual(index.connections(same_vectors),[])

    def test_no_fake_page_for_an_unlocatable_abstract(self):
        index=PassageIndex([report('a',LEFT)])
        self.assertIsNone(index.locate('https://example.org/a','Invented quotation'))
        p=index.locate('https://example.org/a',LEFT)
        self.assertIsNone(p['page'])
        self.assertEqual(p['offset_scope'],'saved_text')

    def test_shared_context_generalizes_beyond_history(self):
        cases=[('Fermentation aroma',
                'Microbial cross-feeding regulates organic acids and volatile compounds during sourdough fermentation. Communities exchange metabolites under variable nutrient conditions.',
                'Marine fermentation communities exchange metabolites through microbial cross-feeding. Organic acids influence volatile compounds under variable nutrient conditions.'),
               ('Hydraulic resistance',
                'Hydraulic resistance governs pressure gradients and fluid transport in microfluidic channels. Flow through narrow channels depends on geometry and viscosity.',
                'Plant vascular channels exhibit hydraulic resistance with pressure gradients that govern fluid transport. The flow depends on channel geometry and viscosity.')]
        for question,left,right in cases:
            with self.subTest(question=question):
                index=PassageIndex([report('a',left,question=question),report('b',right,question=question)])
                self.assertTrue(index.connections(same_vectors))

    def test_merge_keeps_evidence_when_older_discovery_has_no_seeds(self):
        index=PassageIndex([report('a',LEFT),report('b',RIGHT)])
        bridges=index.connections(same_vectors)
        result=index.attach(dict(bridges=[],audit={},warnings=['No readable source passage matched this specific question.']),bridges)
        self.assertEqual(len(result['bridges']),len(bridges))
        self.assertEqual(result['evidence_version'],1)
        self.assertFalse(any(w.startswith('No readable') for w in result['warnings']))

    def test_external_passage_pair_cannot_rely_on_grammar_or_a_citation_stub(self):
        index=PassageIndex([])
        weak=dict(id='weak',url='https://example.org/weak',title='Weak',excerpt='Another story about elephants there.',
                  mechanism='war elephants',source_anchor={'url':'https://example.org/a','excerpt':'Another account about war elephants there.'},
                  evidence_tier='tentative')
        stub=dict(weak,id='stub',excerpt='Judas Maccabaeus: The Jewish Struggle against the Seleucids. Cambridge University Press, 1989. 672 pp.',
                  source_anchor={'url':'https://example.org/a','excerpt':'Cambridge University Press published the Jewish Struggle against the Seleucids in 1989.'})
        result=index.attach(dict(bridges=[weak,stub],audit={},warnings=[]),[])
        self.assertEqual(result['bridges'],[])
        self.assertEqual(result['passage_index']['discarded_weak_context'],2)
