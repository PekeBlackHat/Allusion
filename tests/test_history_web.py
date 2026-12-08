"""Regression cases reviewed from actual public history search results.

These snapshots exercise known failures, not an independent accuracy sample.
Live discovery is opt-in through live_history_check.py.
"""
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import requests
from allusion import AllusionAgent, SourceDoc, SearchResult, clean_text
from historical_sources import (assess_source, extract_metadata, original_links,
                                query_discipline, select_candidates, period_mismatch,
                                query_content_match, overlapping_copy, followup_search_plan)


class HistoryWebTests(unittest.TestCase):
    def test_reviewed_web_snapshots(self):
        cases=json.loads(Path(__file__).with_name('history_web_cases.json').read_text(encoding='utf-8'))
        for c in cases:
            with self.subTest(c['id'],rationale=c['rationale']):
                doc=SourceDoc(title=c['title'],url=c['url'],domain='example.org',text=c['text'],status=c['status'],source_metadata=c['metadata'])
                a=assess_source(doc,c['question'])
                self.assertEqual(a.label,c['expected'])
                self.assertEqual(a.query_match,False if c['id']=='challenge-page' else c['query_match'])
                for e in a.evidence:
                    value=doc.source_metadata[e.field[9:]] if e.field.startswith('metadata.') else getattr(doc,e.field)
                    self.assertEqual(value[e.start:e.end],e.quote)

    def test_general_history_routes_and_period_identity(self):
        for q in ('French Revolution causes','Industrial Revolution working conditions','daily life in ancient Egypt','Haitian Revolution','women during World War I','Mughal Empire religious policy','Qing dynasty trade','colonial West Africa','Europe in the 1700s'):
            self.assertEqual(query_discipline(q),'history',q)
        self.assertTrue(period_mismatch('women in WWI','Australian women in World War II'))
        self.assertFalse(period_mismatch('women in WWI','Women in the First World War'))
        self.assertFalse(period_mismatch('Compare World War I and II','World War I'))

    def test_university_item_beats_general_summary_and_collection_index(self):
        hits=[SearchResult(title='Industrial Revolution working conditions summary',url='https://example.org/summary',snippet='Industrial Revolution working conditions'),
              SearchResult(title='Internet History Sourcebooks: Modern History',url='https://sourcebooks.web.fordham.edu/mod/modsbook14.asp',snippet='Industrial Revolution working conditions'),
              SearchResult(title='Sadler',url='https://history.hanover.edu/courses/excerpts/111sad.html',snippet='Factory working conditions and testimony')]
        selected=select_candidates([('Industrial Revolution primary sources',hits)],'Industrial Revolution working conditions','primary',2)
        self.assertEqual(selected[0].title,'Sadler')

    def test_original_links_exclude_edit_pages_and_guide_loops(self):
        html='''<a href="/wiki/Index:Book?action=edit&amp;redlink=1">Original document</a>
        <a href="https://guides.loc.gov/manuscript">Manuscript collection</a>
        <a href="https://history.hanover.edu/courses/excerpts/111sad.html">Factory testimony</a>'''
        links=original_links(html,'https://en.wikisource.org/wiki/Portal:History','factory working conditions')
        self.assertEqual([d['url'] for d in links],['https://history.hanover.edu/courses/excerpts/111sad.html'])

    def test_legacy_heading_and_paragraphs_survive_extraction(self):
        html='<title>Sadler</title><font size="5">The Sadler Committee Report<br>(1832)</font>'
        self.assertEqual(extract_metadata(html)['document_heading'],'The Sadler Committee Report (1832)')
        self.assertEqual(clean_text('Heading\r\n\r\nTranscription:\n  I was there.'),'Heading\n\nTranscription:\nI was there.')
        doc=SourceDoc(title='The Sadler Committee Report (1832)',url='https://history.hanover.edu/courses/excerpts/111sad.html',domain='history.hanover.edu',text='Joshua Drake, called in; and Examined.\nWhat are your working hours?\n--I was employed from morning until night. I have no wages on other days.\nDid the working conditions trouble you?\n--Yes. I have children who work at the factories. We had no choice because our family needed the wages to pay for food and shelter. The committee recorded my answers and the circumstances of my employment.')
        self.assertEqual(assess_source(doc,'Industrial Revolution working conditions').label,'primary')

    def test_http_200_challenge_is_not_readable(self):
        response=requests.Response()
        response.status_code=200
        response.url='https://example.org/article'
        response.headers['Content-Type']='text/html'
        response._content=b'<title>Client Challenge</title><p>A required part of this site could not load. Enable JavaScript.</p>'
        agent=AllusionAgent(delay_seconds=0)
        try:
            with patch('allusion.public_get',return_value=response):
                d=agent.fetch_text(SearchResult(title='Historical paper',url=response.url))
            self.assertEqual(d.status,'skipped')
            self.assertEqual(d.relevance_score,0)
        finally:
            agent.session.close()

    def test_historical_scope_requires_more_than_the_word_revolution(self):
        self.assertFalse(query_content_match('Haitian Revolution','French Revolution in 1848','A revolution took place in France.'))
        self.assertTrue(query_content_match('Haitian Revolution','A declaration from Haiti','The document concerns Haiti.'))
        self.assertTrue(query_content_match('Industrial Revolution working conditions','Factory testimony','Workers described the factories.'))

    def test_overlapping_editions_do_not_count_as_independent_evidence(self):
        body=' '.join(f'Witness {i} described hours and wages at the factory.' for i in range(80))
        first=SourceDoc(title='The Sadler Committee Report (1832)',url='https://example.org/a',domain='example.org',text=body)
        second=first.model_copy(update={'url':'https://example.org/b','text':'A modern introduction to this edition. '+body})
        self.assertEqual(overlapping_copy(second,[first]),first.url)
        second.text='An unrelated account with the same title and no shared testimony. '*100
        self.assertEqual(overlapping_copy(second,[first]),'')

    def test_refinement_uses_document_names_found_in_relevant_text(self):
        source=SourceDoc(title='French Revolution',url='https://example.org/page',domain='example.org',text='One document is the Declaration of the Rights of Man and of the Citizen. It discusses liberty.')
        source.source_assessment.query_match=True
        queries=followup_search_plan('French Revolution causes','primary',[source])
        self.assertIn('"Declaration of the Rights of Man and of the Citizen"',queries[0])
        self.assertEqual(len(queries),2)
        source.source_assessment.query_match=False
        self.assertFalse(any('Rights of Man' in q for q in followup_search_plan('French Revolution causes','primary',[source])))

    def test_sourcebook_title_and_navigation_are_separate(self):
        html='''<title>Internet History Sourcebooks</title><a href="/Halsall/sbook.asp">Medieval Sourcebook</a>
        <table><tr><td id="tbl_rightnav"><p class="H_Title">Internet Modern History Sourcebook</p>
        <p class="H_Title">Emmeline Pankhurst:</p><p class="H_Title">My Own Story, 1914</p>
        <a href="/mod/another.asp">A diary</a></td></tr></table>'''
        metadata=extract_metadata(html)
        self.assertEqual(metadata['document_heading'],'Emmeline Pankhurst: My Own Story, 1914')
        self.assertFalse(any('sbook.asp' in r['url'] for r in original_links(html,'https://sourcebooks.web.fordham.edu/mod/FRENREV.asp','diary')))
