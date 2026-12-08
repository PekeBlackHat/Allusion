import unittest
from unittest.mock import patch
from allusion import AllusionAgent, SourceDoc, SearchResult
from historical_sources import (classify_historical_source, research_query, search_plan,
                                select_candidates, canonical_url, extract_metadata, apply_source_preference)


def doc(title, text="", status="ok", domain="example.org"):
    return SourceDoc(title=title, text=text, status=status, domain=domain, url="https://"+domain+"/item")


class HistoricalSourceTests(unittest.TestCase):
    def test_original_items_and_later_interpretation(self):
        for title in ("Diary of a Civil War nurse", "Letter from Frederick Douglass", "Oral history of a steelworker", "Treaty of Paris"):
            self.assertEqual(classify_historical_source(doc(title))[0], "unclassified", title)
        for title in ("Historical analysis of industrialization", "Biography of a nurse", "Historiography of Reconstruction"):
            self.assertEqual(classify_historical_source(doc(title))[0], "secondary", title)

    def test_mixed_and_unavailable_sources_stay_unclassified(self):
        for source in (doc("Digital collection", domain="loc.gov"), doc("Archive guide"), doc("Diary of a nurse", status="fetch_failed")):
            self.assertEqual(classify_historical_source(source)[0], "unclassified")
        self.assertEqual(classify_historical_source(doc("Unknown item", "Bibliography: letter from Washington"))[0], "unclassified")

    def test_search_preference_changes_query_and_preserves_candidates(self):
        agent = AllusionAgent(delay_seconds=0)
        source = doc("An unidentified historical item")
        try:
            with patch.object(agent, "search", return_value=[SearchResult(title=source.title,url=source.url)]) as search, patch.object(agent, "fetch_text", return_value=source):
                report = agent.explore("Reconstruction", source_focus="primary")
            self.assertEqual(search.call_count, 8)
            self.assertIn('"primary source"', search.call_args_list[0].args[0])
            self.assertEqual(len(report.sources), 1)
            self.assertEqual(len(report.sources[0].discovery_queries), 8)
            self.assertEqual(report.source_focus, "primary")
            self.assertEqual(report.sources[0].historical_source_type, "unclassified")
            self.assertIn("Classification evidence", report.markdown)
            self.assertTrue(any("All selected candidates" in s for s in report.cautions))
        finally:
            agent.session.close()

    def test_general_search_is_preserved_and_invalid_focus_rejected(self):
        self.assertEqual(research_query("ceramics", "all", "ceramics research"), "ceramics research")
        self.assertTrue(any("historiography" in q for q in search_plan("Rome", "secondary", "Rome research")))
        with self.assertRaises(ValueError):
            research_query("Rome", "invalid", "Rome research")

    def test_interpretation_of_primary_material_is_secondary(self):
        for title in ('Historical analysis of a diary', 'A reassessment of medieval chronicles', 'Book review: Letters from Rome'):
            self.assertEqual(classify_historical_source(doc(title))[0], 'secondary')
        guide = doc('Research guide to Roman letters', 'Transcription:\nA text')
        self.assertEqual(classify_historical_source(guide)[0], 'unclassified')

    def test_metadata_can_identify_an_archival_item_without_keyword_title(self):
        source = doc('Item 42: a message home')
        source.source_metadata = {'document_type':'Correspondence','creator':'A soldier','item_date':'1916'}
        kind,reasons = classify_historical_source(source)
        self.assertEqual(kind,'unclassified')
        self.assertTrue(any('metadata' in reason for reason in reasons))
        source.source_metadata = {'journal':'A history journal'}
        self.assertEqual(classify_historical_source(source)[0], 'unclassified')

    def test_scholarly_article_does_not_become_primary_from_subject_title(self):
        source = doc('Letters from a medieval court', 'This article argues that the correspondence reveals political rivalries.')
        source.source_metadata={'journal':'History','creator':'A historian'}
        self.assertEqual(classify_historical_source(source)[0],'secondary')

    def test_original_text_section_is_useful_but_bibliography_is_not(self):
        self.assertEqual(classify_historical_source(doc('An ancient account','Translation:\nWe travelled across the sea.'))[0],'primary')
        self.assertEqual(classify_historical_source(doc('An ancient account','Bibliography: a transcription of an inscription.'))[0],'unclassified')

    def test_extracts_structured_metadata_and_tolerates_invalid_jsonld(self):
        html='''<meta name="DC.type" content="Manuscript"><meta name="DC.creator" content="Anonymous">
        <meta name="DCTERMS.created" content="1200"><meta name="citation_doi" content="10.1/example">
        <script type="application/ld+json">invalid</script><script type="application/ld+json">{"@type":42}</script>
        <script type="application/ld+json">{"@graph":[{"@type":["Article","ScholarlyArticle"]}]}</script>'''
        metadata=extract_metadata(html)
        self.assertEqual(metadata['document_type'],'Manuscript')
        self.assertEqual(metadata['item_date'],'1200')
        self.assertEqual(metadata['schema_type'],'ScholarlyArticle')

    def test_topic_specific_query_plans_preserve_names_dates_and_quotes(self):
        medieval=search_plan('Find primary sources on "Eleanor of Aquitaine" medieval 1173','primary','')
        self.assertTrue(all('"Eleanor of Aquitaine"' in q and '1173' in q for q in medieval))
        self.assertTrue(any('chronicle' in q for q in medieval))
        self.assertFalse(any('oral history' in q for q in medieval))
        ancient=search_plan('Roman Egypt','primary','')
        self.assertTrue(any('papyri.info' in q for q in ancient))
        self.assertEqual(search_plan('Ceramics','all','Ceramics research'),['Ceramics research'])

    def test_canonicalization_removes_tracking_but_keeps_record_ids(self):
        self.assertEqual(canonical_url('http://www.example.org/item/?id=42&utm_source=x#page1'), 'https://example.org/item?id=42')
        self.assertNotEqual(canonical_url('https://example.org/item?id=42'),canonical_url('https://example.org/item?id=43'))
        self.assertIsNone(canonical_url('javascript:alert(1)'))

    def test_fusion_diversifies_hosts_and_deprioritizes_off_topic_guides(self):
        def hit(title,url):
            return SearchResult(title=title,url=url)
        first=[hit('Roman letters '+str(i),'https://archive.example/item/'+str(i)) for i in range(8)]
        first += [hit('Roman letters','https://museum.example/letter'),hit('Roman letters','https://library.example/letter')]
        second=[hit('Bird migration diary','https://unrelated.example/diary'),hit('Research guide to Roman letters','https://guide.example/rome'),hit('Roman letters','https://museum.example/letter?utm_source=x')]
        selected=select_candidates([('first',first),('second',second)],'Roman letters','primary',4)
        self.assertEqual(len(selected),4)
        self.assertLessEqual(sum('archive.example' in r.url for r in selected),2)
        self.assertTrue(all('unrelated.example' not in r.url and 'guide.example' not in r.url for r in selected))
        museum=next(r for r in selected if 'museum.example' in r.url)
        self.assertEqual(museum.discovery_queries,['first','second'])

    def test_preference_does_not_rescue_irrelevant_sources(self):
        irrelevant=doc('Diary of someone unrelated')
        irrelevant.historical_source_type='primary'
        irrelevant.relevance_score=0
        irrelevant.ranking_score=0
        apply_source_preference(irrelevant,'primary')
        self.assertEqual(irrelevant.ranking_score,0)
        match=doc('Roman letters'); match.relevance_score=80; match.ranking_score=70; match.historical_source_type='primary'
        mismatch=match.model_copy(deep=True); mismatch.historical_source_type='secondary'
        apply_source_preference(match,'primary'); apply_source_preference(mismatch,'primary')
        self.assertGreater(match.ranking_score,mismatch.ranking_score)

    def test_cancellation_checkpoint_between_search_passes(self):
        agent=AllusionAgent(delay_seconds=0)
        try:
            with patch.object(agent,'search',return_value=[]) as search:
                def progress(message,completed,total):
                    if 'pass 2' in message:
                        raise PermissionError('revoked')
                with self.assertRaises(PermissionError):
                    agent.explore('Roman history',source_focus='primary',progress=progress)
                self.assertEqual(search.call_count,1)
        finally:
            agent.session.close()

    def test_partial_search_results_survive_provider_error(self):
        def results():
            yield {'title':'Roman letters','href':'https://example.org/letter'}
            raise RuntimeError('provider failed')
        agent=AllusionAgent(delay_seconds=0)
        try:
            with patch('allusion.DDGS') as provider:
                provider.return_value.__enter__.return_value.text.return_value=results()
                found=agent.search('Roman letters')
            self.assertEqual(len(found),1)
            self.assertTrue(agent.search_warnings)
        finally:
            agent.session.close()
