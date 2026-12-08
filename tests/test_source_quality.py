import unittest
from allusion import SourceDoc
from source_quality import *
from serendipity_grounding import extract_leads, contextual_query, grounded_leads
import numpy as np

class SourceQualityTests(unittest.TestCase):
    def test_navigation_is_not_evidence_but_normal_prose_survives(self):
        self.assertEqual(passage_issue('Back to Top Beast Index Site Map Help Using this site Contact the Editor'), 'navigation_only')
        self.assertEqual(passage_issue('The experiment measures fluid movement through permeable membranes. Pressure gradients change after the intervention.'),'')

    def test_fiction_filter_respects_research_into_games_and_media(self):
        text='A sourcebook supplement for a fantasy role-playing game set in a fictional kingdom.'
        self.assertEqual(passage_issue(text,'medieval disease transmission'),'fictional_setting')
        self.assertEqual(passage_issue(text,'Crusades in video games'),'')
        self.assertEqual(passage_issue(text,'representations in media'),'')

    def test_source_identifiers_are_not_interchangeable(self):
        self.assertTrue(identifier_conflict('BnF Francais 12323','BNF fr. 944'))
        self.assertFalse(identifier_conflict('BnF Français 12323','BNF fr. 12323'))
        self.assertTrue(identifier_conflict('MS M.81','MS M.82'))
        self.assertFalse(identifier_conflict('medieval manuscript','MS M.82'))

    def test_partial_copies_do_not_become_independent_evidence(self):
        base=' '.join('word'+str(i) for i in range(80))
        self.assertTrue(copied_passages('Publisher description '+base,base+' Library details'))
        self.assertFalse(copied_passages('Pressure varies with flow.','Pressure varies with flow.'))

    def test_quality_filter_keeps_original_sources_and_provenance(self):
        text='A study examines how thermal conduction changes with crystal orientation. The experiments compare temperature gradients at different scales.'
        b=dict(id='a',url='https://example.org/a',excerpt=text,source_anchor=dict(excerpt='Crystal orientation alters measured heat transport through the lattice under controlled conditions.',url='https://example.org/b'),provenance={'page':7})
        kept,audit=curate([b],'thermal conduction')
        self.assertEqual(len(kept),1);self.assertEqual(kept[0]['provenance'],{'page':7});self.assertEqual(audit['retained'],1)

    def test_phrases_exclude_furniture_and_broad_labels(self):
        for phrase in ('Top Beast Index','human body','Middle Ages','She toured the museum','broken\nphrase','Maaike van der','sixteenth century','highly original argument','Cambridge University Press'):
            self.assertFalse(phrase_quality(phrase))
        for phrase in ('hydraulic resistance','thermal boundary layer','poisonous properties'):
            self.assertTrue(phrase_quality(phrase))

    def test_long_pdf_with_scattered_table_separators_is_not_a_catalogue(self):
        body=('This paper examines pressure gradients in narrow channels. The geometry governs fluid transport. '*80+' | ')*8
        doc=SourceDoc(title='Channel geometry',url='https://example.org/paper',domain='example.org',text=body)
        self.assertEqual(doc_issue(doc,'fluid transport'),'')

    def test_empty_folder_focus_keeps_each_passages_game_research_context(self):
        b=dict(id='game',url='https://example.org/game',excerpt='A role-playing game depicts a medieval siege with fictional characters.',source_anchor=dict(excerpt='Historical games transform narrative traditions for audiences.',question='Crusades in video games'))
        kept,audit=curate([b])
        self.assertEqual(len(kept),1)
        self.assertEqual(audit['rejected'],{})

    def test_search_directions_are_not_dominated_by_repeated_windows(self):
        a=dict(url='https://example.org/a',excerpt='Hydraulic resistance regulates pressure gradients. Channel geometry governs fluid transport.',similarity=.88)
        b=dict(url='https://example.org/b',excerpt='Vascular conduits maintain water tension. Cavitation thresholds regulate embolism propagation.',similarity=.85)
        leads=extract_leads([a]*10+[b],'fluid transport in plants and channels',limit=2)
        self.assertEqual({s['url'] for lead in leads for s in lead['seeds']},{a['url'],b['url']})
        self.assertTrue(all(any(lead['phrase'] in s['excerpt'] for s in lead['seeds']) for lead in leads))

    def test_public_web_query_carries_only_context_in_its_own_evidence(self):
        lead=dict(phrase='Nile River',query='"Nile River"',seeds=[dict(question='medieval bestiary plague medicine',excerpt='A medieval bestiary describes the hydrus as an inhabitant of the Nile River.')])
        self.assertEqual(contextual_query(lead),'"Nile River" medieval bestiary')
        self.assertNotIn('plague',contextual_query(lead))
        lead['seeds'][0]['question']='unrelated topic'
        self.assertEqual(contextual_query(lead),lead['query'])

    def test_different_excerpts_from_copied_documents_are_still_duplicates(self):
        body=' '.join('token'+str(i) for i in range(200))
        a=SourceDoc(title='Publisher',url='https://example.org/a',domain='example.org',text=body)
        b=SourceDoc(title='Library catalogue',url='https://example.org/b',domain='example.org',text='Catalogue details '+body)
        bridge=dict(id='copy',url=b.url,excerpt=body[-160:],source_anchor=dict(url=a.url,excerpt=body[:160]))
        kept,audit=curate([bridge],documents=[a,b])
        self.assertFalse(kept)
        self.assertEqual(audit['rejected'],{'copied_passage':1})

    def test_unrelated_comment_cannot_borrow_relevance_from_a_topical_page(self):
        seed=dict(question='Pressure gradients in microfluidics',url='https://example.org/a',excerpt='Hydraulic resistance governs pressure gradients in channels. I prefer chocolate ice cream.')
        leads=[dict(phrase='hydraulic resistance',seeds=[seed]),dict(phrase='chocolate ice cream',seeds=[seed])]
        def encoder(texts):
            return np.array([[0.,1.] if 'ice cream' in t else [1.,0.] for t in texts])
        kept=grounded_leads(leads,encoder)
        self.assertEqual([l['phrase'] for l in kept],['hydraulic resistance'])
        self.assertEqual(kept[0]['seeds'][0]['excerpt'],seed['excerpt'])
