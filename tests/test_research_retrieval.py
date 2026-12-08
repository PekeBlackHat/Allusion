import unittest
from copy import deepcopy
from research_retrieval import lexical_rows, lexical_variant, identifiers, fuse


class RetrievalTests(unittest.TestCase):
    def test_accent_and_regular_plural_fallback_preserves_capture(self):
        records=[dict(id='a',title='Biologie',excerpt='La perméabilité des membranes change.')]
        before=deepcopy(records)
        row=lexical_rows(records,'permeabilite membrane')[0]
        self.assertEqual(row['matched'],['membrane','permeabilite'])
        self.assertGreater(row['lexical'],0);self.assertEqual(records,before)

    def test_exact_surface_precedes_equally_sized_fallback(self):
        records=[dict(id='fallback',title='',excerpt='resumes'),dict(id='exact',title='',excerpt='résumé')]
        self.assertEqual(lexical_rows(records,'résumé')[0]['record']['id'],'exact')

    def test_protected_endings_and_non_latin_are_not_stemmed(self):
        for term in ('analysis','status','glass','various','温度'):
            self.assertEqual(lexical_variant(term),term)
        self.assertEqual(lexical_rows([dict(id='a',title='',excerpt='analysis')],'analysi')[0]['lexical'],0)

    def test_identifiers_remain_exact_despite_lexical_fallback(self):
        records=[dict(id='wrong',title='MS M.82',excerpt='membranes'),dict(id='right',title='MS M.81',excerpt='folio')]
        self.assertEqual(fuse(lexical_rows(records,'MS M.81 membranes'))[0]['record']['id'],'right')
        self.assertNotEqual(identifiers('MS M.81'),identifiers('MS M.82'))

    def test_no_inferred_translation_without_researcher_alias(self):
        records=[dict(id='a',title='',excerpt='perméabilité')]
        self.assertEqual(lexical_rows(records,'permeability')[0]['lexical'],0)
        self.assertGreater(lexical_rows(records,'permeability',[['permeability','perméabilité']])[0]['lexical'],0)

    def test_missing_and_irrelevant_passages_do_not_enter_fusion(self):
        self.assertEqual(fuse(lexical_rows([], 'fluid mechanics')),[])
        self.assertEqual(fuse(lexical_rows([dict(id='a',title='',excerpt='medieval manuscript')],'fluid mechanics')),[])
