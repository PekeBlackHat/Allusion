import unittest
from unittest.mock import patch

from benchmark_sources import evaluate
from allusion import AllusionAgent, SourceDoc, SearchResult
from historical_sources import assess_source, search_plan, original_links, extract_metadata


class SourceAccuracyTests(unittest.TestCase):
    def test_reviewed_fixture_roles_evidence_decisions_and_verbatim_evidence(self):
        for case, doc, assessment in evaluate():
            with self.subTest(case=case['id'], rationale=case['rationale']):
                self.assertEqual(assessment.label, case['expected'])
                self.assertEqual(assessment.evidence_supported, case['supported'])
                for item in assessment.evidence:
                    value = doc.source_metadata[item.field[9:]] if item.field.startswith('metadata.') else getattr(doc, item.field)
                    self.assertEqual(value[item.start:item.end], item.quote)

    def test_query_changes_role_without_mutating_the_source(self):
        rows = {c['id']:(d,a) for c,d,a in evaluate()}
        doc, normal = rows['review-as-secondary']
        other = assess_source(doc, 'rhetoric in Book review: Cities and Clean Water')
        self.assertEqual(normal.label, 'secondary')
        self.assertEqual(other.label, 'primary')
        self.assertEqual(doc.historical_source_type, 'unclassified')

    def test_science_queries_do_not_request_historical_material(self):
        for question in ('fermentation flavour chemistry', 'bird migration timing', 'education classroom participation'):
            primary = search_plan(question, 'primary', '')
            secondary = search_plan(question, 'secondary', '')
            self.assertTrue(any('methods results' in q for q in primary))
            self.assertTrue(any('systematic review' in q for q in secondary))
            self.assertFalse(any('diaries' in q or 'historiography' in q for q in primary+secondary))

    def test_original_link_extraction_is_bounded_and_preserves_identifiers(self):
        html = '''<nav><a href="/navigation">View item</a></nav>
          <a href="javascript:alert(1)">View original</a><a href="/login">View item</a>
          <a href="/item?id=42&utm_source=x">View item</a><a href="/item?id=42">View original</a>
          <a href="https://other.example/transcript">Transcription</a><a href="/third">View document</a>'''
        links = original_links(html, 'https://example.org/catalogue')
        self.assertEqual(len(links), 2)
        self.assertIn('id=42', links[0]['url'])
        self.assertEqual(links[1]['url'], 'https://other.example/transcript')

    def test_unspecified_date_is_not_promoted_to_original_creation_date(self):
        meta = extract_metadata('<meta name="DC.date" content="2026"><meta name="citation_publication_date" content="2025"><meta name="DCTERMS.created" content="1320">')
        self.assertEqual(meta, {'date_unspecified':'2026','publication_date':'2025','item_date':'1320'})

    def test_refinement_finds_new_matches_and_retains_uncertain_candidates(self):
        case, good, _ = evaluate()[0]
        bad = SourceDoc(title='Catalogue record: fermentation acids', url='https://example.org/catalogue', domain='example.org', text='Item description: an unavailable document.')
        agent = AllusionAgent(delay_seconds=0)
        hits = lambda d: [SearchResult(title=d.title, url=d.url)]
        try:
            with patch.object(agent,'search',side_effect=[hits(bad)]*6+[hits(good)]*2) as search, patch.object(agent,'fetch_text',side_effect=[bad,good]) as fetch:
                report = agent.explore(case['question'], max_results=1, source_focus='primary')
            self.assertEqual(search.call_count,8)
            self.assertEqual(fetch.call_count,2)
            self.assertEqual(report.search_audit['matching_sources'],1)
            self.assertEqual(len(report.sources),2)
            self.assertIn('Evidence (text',report.markdown)
        finally:
            agent.session.close()

    def test_follow_original_once_deduplicate_and_stop_at_budget(self):
        case, original, _ = evaluate()[5]
        original.original_links=[{'url':'https://example.org/must-not-crawl','title':'View item'}]
        parent = SourceDoc(title='Catalogue record: medieval grain trade', url='https://example.org/catalogue', domain='example.org', text='Item description: manuscript.', original_links=[{'url':original.url,'title':'View item'}])
        agent = AllusionAgent(delay_seconds=0)
        try:
            with patch.object(agent,'search',return_value=[SearchResult(title=parent.title,url=parent.url)]), patch.object(agent,'fetch_text',side_effect=[parent,original]) as fetch:
                report = agent.explore(case['question'],max_results=1,source_focus='primary')
            self.assertEqual(fetch.call_count,2)
            self.assertEqual(report.sources[1].discovered_from,parent.url)
            self.assertEqual(report.search_audit['linked_originals'],1)
            self.assertEqual(report.sources[0].historical_source_type,'unclassified')
            self.assertEqual(report.sources[1].historical_source_type,'primary')
        finally:
            agent.session.close()

    def test_repeated_results_do_not_refetch_or_invent_labels(self):
        source = SourceDoc(title='Unknown item',url='https://example.org/item',domain='example.org')
        agent=AllusionAgent(delay_seconds=0)
        try:
            with patch.object(agent,'search',return_value=[SearchResult(title=source.title,url=source.url)]), patch.object(agent,'fetch_text',return_value=source) as fetch:
                report=agent.explore('rare archival question',max_results=5,source_focus='primary')
            self.assertEqual(fetch.call_count,1)
            self.assertEqual(report.search_audit['matching_sources'],0)
            self.assertEqual(report.follow_ups,[])
            self.assertTrue(any('not relabeled' in c for c in report.cautions))
        finally:
            agent.session.close()

    def test_revocation_prevents_original_link_fetch(self):
        parent=SourceDoc(title='Catalogue record',url='https://example.org/item',domain='example.org',original_links=[{'title':'View item','url':'https://example.org/child'}])
        agent=AllusionAgent(delay_seconds=0)
        def progress(message, completed, total):
            if message.startswith('Reading source 2'):
                raise PermissionError('revoked')
        try:
            with patch.object(agent,'search',return_value=[SearchResult(title=parent.title,url=parent.url)]), patch.object(agent,'fetch_text',return_value=parent) as fetch:
                with self.assertRaises(PermissionError):
                    agent.explore('medieval manuscript',max_results=2,source_focus='primary',progress=progress)
            self.assertEqual(fetch.call_count,1)
        finally:
            agent.session.close()

    def test_many_uncertain_hits_cannot_exceed_read_budget(self):
        hits = [SearchResult(title=f'Medieval records {i}',url=f'https://example.org/item/{i}') for i in range(40)]
        agent = AllusionAgent(delay_seconds=0)
        def fetched(hit):
            return SourceDoc(title=hit.title,url=hit.url,domain='example.org',text='Insufficient readable material.')
        try:
            with patch.object(agent,'search',return_value=hits) as search, patch.object(agent,'fetch_text',side_effect=fetched) as fetch:
                report=agent.explore('medieval records',max_results=5,source_focus='primary')
            self.assertEqual(fetch.call_count,13)
            self.assertEqual(search.call_count,8)
            self.assertEqual(report.search_audit['read_limit'],13)
            self.assertEqual(len({d.url for d in report.sources}),13)
        finally:
            agent.session.close()

    def test_linked_page_title_and_content_override_guide_search_title(self):
        import requests
        parent = requests.Response()
        parent.status_code = 200
        parent.url = 'https://example.org/guide'
        parent.headers['Content-Type'] = 'text/html'
        parent._content = b'<h1>Research guide to medieval grain trade</h1><p>Find the original item here.</p><a href="/original">View original</a>'
        child = requests.Response()
        child.status_code = 200
        child.url = 'https://example.org/original'
        child.headers['Content-Type'] = 'text/html'
        child._content = ('<h1>Merchant account</h1><article><p>Transcription:</p><p>'+evaluate()[5][1].text.split('\n',1)[1]+'</p></article>').encode()
        agent=AllusionAgent(delay_seconds=0)
        try:
            with patch.object(agent,'search',return_value=[SearchResult(title='Research guide',url=parent.url)]), patch('allusion.public_get',side_effect=[parent,child]) as get:
                report=agent.explore('medieval grain trade',max_results=2,source_focus='primary')
            self.assertEqual(get.call_count,2)
            self.assertEqual(report.sources[1].title,'Merchant account')
            self.assertTrue(report.sources[1].source_assessment.evidence_supported)
        finally:
            agent.session.close()
