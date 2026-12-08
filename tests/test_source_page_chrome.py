"""Short museum records must not turn visitor directions into map evidence."""
import unittest
from unittest.mock import Mock, patch

from allusion import AllusionAgent, SearchResult
from serendipity_grounding import extract_leads, source_windows


class SourcePageChromeTests(unittest.TestCase):
    def test_short_item_excludes_site_directions_in_both_extractors(self):
        description = ('Bestiary: Elephant carrying Army. Elephant, standing, with three helmeted '
                       'soldiers, in mail, armed with shields, seated in a crenellated howdah '
                       'on its back (elephant and castle).')
        html = ('<html><head><title>Bestiary folio</title></head><body>'
                '<nav>Visit Tickets Shop</nav><p class="address-top">225 Madison Avenue. '
                'Just a short walk from Grand Central and Penn Station</p>'
                '<main><h1>Bestiary folio</h1><p>' + description + '</p></main>'
                '<footer>Opening hours and visitor parking</footer></body></html>')
        response = Mock(url='https://example.org/manuscript/23r',
                        headers={'Content-Type':'text/html'}, content=html.encode(), text=html)
        for fallback in (False, True):
            with self.subTest(fallback=fallback), patch('allusion.public_get', return_value=response):
                agent = AllusionAgent(delay_seconds=0)
                try:
                    if fallback:
                        with patch('allusion.trafilatura.extract', return_value=None):
                            doc = agent.fetch_text(SearchResult(title='Bestiary', url=response.url))
                    else:
                        doc = agent.fetch_text(SearchResult(title='Bestiary', url=response.url))
                finally:
                    agent.session.close()
                self.assertIn(description, doc.text)
                self.assertNotIn('Penn Station', doc.text)
                self.assertNotIn('visitor parking', doc.text)
                seeds = [dict(excerpt=p, url=doc.url, similarity=.9) for p in source_windows(doc.text)]
                leads = extract_leads(seeds, 'Elephants in medieval bestiaries')
                self.assertTrue(leads)
                self.assertFalse(any('Station' in lead['phrase'] for lead in leads))

    def test_an_address_inside_the_source_is_preserved(self):
        html = ('<html><body><main><h1>Letter from a traveler</h1><p>'
                'I was staying near Penn Station when I received your letter. '
                'My address was 225 Madison Avenue, and I have kept your original envelope.'
                '</p></main></body></html>')
        response = Mock(url='https://example.org/letter', headers={'Content-Type':'text/html'},
                        content=html.encode(), text=html)
        agent = AllusionAgent(delay_seconds=0)
        try:
            with patch('allusion.public_get', return_value=response):
                doc = agent.fetch_text(SearchResult(title='Letter', url=response.url))
            self.assertIn('Penn Station', doc.text)
            self.assertIn('225 Madison Avenue', doc.text)
        finally:
            agent.session.close()
