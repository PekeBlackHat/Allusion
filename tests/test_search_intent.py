import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from allusion import AllusionAgent, SearchResult, SourceDoc
from news import NewsOptions, classify, group_stories
from news_store import NewsStore
from search_intent import SearchIntent, intent_queries, match_intent


class IntentTests(unittest.TestCase):
    def test_keyword_keeps_figurative_use_and_plural(self):
        intent = SearchIntent(mode='words', focus='crusades')
        self.assertTrue(match_intent(intent, '', 'A crusade against plastic waste', '')['relevant'])
        self.assertFalse(match_intent(intent, '', 'The Crusaders win a match', '')['relevant'])
        self.assertTrue(match_intent(intent, '', 'A campaign', 'Their crusade brought public attention.')['relevant'])

    def test_phrase_respects_order_and_boundaries(self):
        intent = SearchIntent(mode='words', focus='"cold war"')
        self.assertTrue(match_intent(intent, '', 'Cold War memories', '')['relevant'])
        self.assertFalse(match_intent(intent, '', 'War in cold weather', '')['relevant'])
        self.assertFalse(match_intent(intent, '', 'Cold warrior memoirs', '')['relevant'])
        self.assertFalse(match_intent(SearchIntent(mode='words',focus='"crusades"'), '', 'One crusade', '')['relevant'])
        self.assertTrue(match_intent(SearchIntent(mode='words',focus='"crusades"'), '', 'Many Crusades', '')['relevant'])

    def test_subject_accepts_related_words_but_rejects_other_meaning(self):
        intent = SearchIntent(mode='subject', focus='medieval Crusades film depictions')
        self.assertTrue(match_intent(intent, '', 'Portrayals of the Crusades in cinema', 'The Middle Ages on screen.')['relevant'])
        self.assertFalse(match_intent(intent, '', 'A crusade against plastic waste', 'A new film follows campaigners.')['relevant'])
        self.assertGreater(len(intent_queries(intent, '')), 1)

    def test_not_specific_to_history(self):
        intent = SearchIntent(mode='subject', focus='car color')
        self.assertTrue(match_intent(intent, '', 'Automobile colour trends', '')['relevant'])
        literal = SearchIntent(mode='words', focus='car color')
        self.assertFalse(match_intent(literal, '', 'Automobile colour trends', '')['relevant'])

    def test_options_validation_and_saved_topic_roundtrip(self):
        for data in ({'mode':'anything'}, {'focus':[]}, {'focus':'x'*4001}):
            with self.assertRaises(ValueError):
                SearchIntent.model_validate(data)
        with tempfile.TemporaryDirectory() as temp:
            store = NewsStore(Path(temp)/'news.db')
            key = store.save('owner', 'Crusades in the media', {'search_intent':{'mode':'words','focus':'crusade'}})
            self.assertEqual(store.get('owner', key)['options']['search_intent'], {'mode':'words','focus':'crusade','context':'auto'})

    def test_intent_does_not_bypass_news_date_or_verification(self):
        doc = SourceDoc(title='A crusade for cleaner rivers', domain='example.org', url='https://example.org/story', text='Reporters investigated water quality. '*20)
        options = NewsOptions(search_intent=SearchIntent(mode='words', focus='crusade'))
        doc.news = classify(doc, {}, 'Crusades in the media', options, datetime.now(timezone.utc))
        self.assertTrue(doc.news.relevant)
        self.assertEqual(doc.news.date_status, 'unknown')
        self.assertEqual(group_stories([doc]), [])

    def test_research_uses_interpretation_and_retains_rejected_candidates(self):
        hits = [SearchResult(title='Crusades in cinema',url='https://example.org/film'),
                SearchResult(title='A crusade for cleaner rivers',url='https://example.net/water')]
        def fetch(hit):
            return SourceDoc(title=hit.title,url=hit.url,domain='example.org',text=('Medieval film depictions of the Crusades. ' if 'film' in hit.url else 'A campaign against river pollution. ')*30)
        agent = AllusionAgent(delay_seconds=0)
        try:
            with patch.object(agent,'search',return_value=hits) as search, patch.object(agent,'fetch_text',side_effect=fetch):
                report = agent.explore('Crusades in the media',max_results=2,search_intent={'mode':'subject','focus':'medieval Crusades film depictions'})
            self.assertTrue(all('media' not in call.args[0] for call in search.call_args_list))
            self.assertEqual(len(report.sources),2)
            self.assertEqual([d.intent_match for d in report.sources], [True,False])
            self.assertEqual(report.search_intent.focus,'medieval Crusades film depictions')
            self.assertIn('Follow the subject',report.markdown)
        finally:
            agent.session.close()


if __name__ == '__main__':
    unittest.main()
