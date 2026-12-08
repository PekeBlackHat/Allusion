"""Regression controls for defects observed in the system-wide audit."""
import unittest
from unittest.mock import patch
from pathlib import Path
import tempfile

from allusion import AllusionAgent
from public_fetch import search_target
from search_intent import research_outline
from hypothesis import propositions
from investigation import invalidate_review
import bootstrap
from app_paths import workspace_id
import nli_local


class SystemRefinementTests(unittest.TestCase):
    def test_invalid_and_cloaked_urls_are_not_invented_destinations(self):
        for url in ['/go/v1/opaque','//example.org/p','javascript:alert(1)',
                    'https://search.brave.com/go/v1/opaque','http://127.0.0.1/x',
                    'http://[::1]/','http://user:pass@example.org/','http://localhost/',
                    'https://example.org:999/a','https://example.org/\nsecret',None]:
            self.assertIsNone(search_target(url),url)
        self.assertEqual(search_target('https://doi.org/10.1234/a'),'https://doi.org/10.1234/a')

    def test_bad_links_trigger_one_bounded_fallback_and_preserve_wording(self):
        agent=AllusionAgent()
        try:
            with patch('allusion.DDGS') as provider:
                search=provider.return_value.__enter__.return_value.text
                search.side_effect=[[{'href':'/go/v1/opaque','title':'Opaque'}],
                                    [{'href':'https://example.org/p','title':'Actual source'}]]
                hits=agent.search('"Alpha" without heat below 20 C')
                self.assertEqual([x.url for x in hits],['https://example.org/p'])
                self.assertEqual(search.call_count,2)
                self.assertEqual(search.call_args.args[0],'"Alpha" without heat below 20 C')
                self.assertEqual(search.call_args.kwargs['backend'],'duckduckgo')
                self.assertEqual(agent.search_events[0]['rejected'],1)
        finally:agent.session.close()

    def test_provider_failure_is_bounded_and_has_recovery_guidance(self):
        agent=AllusionAgent()
        try:
            with patch('allusion.DDGS') as provider:
                search=provider.return_value.__enter__.return_value.text
                search.side_effect=RuntimeError('private error details')
                self.assertEqual(agent.search('a question'),[])
                self.assertEqual(search.call_count,2)
                self.assertIn('PDF',agent.search_warnings[-1])
                self.assertNotIn('private error',str(agent.search_warnings))
        finally:agent.session.close()

    def test_different_install_or_data_root_does_not_reuse_a_server(self):
        with patch.object(bootstrap,'health',side_effect=[{'app':'allusion','workspace':'another-copy'},None]),patch.object(bootstrap,'port_available',side_effect=[False,True]):
            self.assertEqual(bootstrap.choose_port(8765),(8766,False))
        self.assertNotEqual(workspace_id(Path('/one'),Path('/data')),workspace_id(Path('/two'),Path('/data')))

    def test_outline_keeps_constraints_and_explicit_identifiers(self):
        q='Compare cooling methods without water below 20 C'
        outline=research_outline(q)
        self.assertEqual(outline['original_question'],q)
        self.assertTrue(all(d['query'].startswith(q) for d in outline['directions']))
        self.assertEqual(research_outline('Find DOI 10.1234/abc')['directions'],[])
        self.assertTrue(research_outline('mercury')['guidance'])
        self.assertNotIn('neuroscience',str(research_outline('Why do rituals persist?')))

    def test_passive_relations_preserve_agent_direction_and_quote(self):
        quote='Hydraulic resistance is reduced by the surface coating.'
        p=propositions(quote)[0]
        self.assertEqual(p['subject'],'the surface coating')
        self.assertEqual(p['object'],'Hydraulic resistance')
        self.assertEqual(p['quote'],quote)
        self.assertEqual(propositions('Hydraulic resistance is reduced substantially.'),[])

    def test_invalidating_review_preserves_the_researchers_reasoning(self):
        claim={'review':{'verdict':'mixed','note':'Important counterexample','by':'researcher','stale':False}}
        invalidate_review(claim)
        self.assertTrue(claim['review']['stale'])
        self.assertEqual(claim['review']['note'],'Important counterexample')

    def test_noun_named_like_a_relation_is_not_a_verb(self):
        self.assertEqual(propositions('The advanced degree of control of trapped particles enables precise experiments.'),[])
        self.assertTrue(propositions('Surface coatings control the transport of heat.'))

    def test_caption_spliced_into_pdf_line_is_not_a_complete_proposition(self):
        self.assertEqual(propositions('The account describes faulty net-\nFigure 1: A diagram depicts system architecture.'),[])

    def test_model_status_is_read_only_and_initialization_failure_cools_down(self):
        with patch.object(nli_local,'_retry_at',0),patch.object(nli_local,'_progress',{'phase':'not_loaded','message':'Optional'}):
            with patch('huggingface_hub.hf_hub_download',side_effect=OSError('secret location')) as download:
                self.assertEqual(nli_local.status()['phase'],'not_loaded');download.assert_not_called()
                with self.assertRaises(OSError):nli_local.prepare_model()
                self.assertEqual(nli_local.status()['phase'],'unavailable')
                self.assertNotIn('secret',str(nli_local.status()))
                with self.assertRaisesRegex(RuntimeError,'cooling'):nli_local.prepare_model()
                self.assertEqual(download.call_count,1)


if __name__=='__main__':unittest.main()
