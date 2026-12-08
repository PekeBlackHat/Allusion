import json
from datetime import datetime, timezone
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from allusion import AllusionAgent, SourceDoc, AllusionReport
from news import (NewsOptions, NewsArticle, classify, group_stories, check_story,
                  feed_items, parse_date, news_links)
from news_store import NewsStore
from historical_sources import extract_metadata

NOW=datetime(2026,10,23,16,tzinfo=timezone.utc)
CLAIM='Researchers measured a 30 percent reduction in methane emissions using seaweed cattle feed in controlled farm trials.'


def article(title='Seaweed cattle feed reduces methane emissions in farm trials',domain='example.org',body=CLAIM,**kwargs):
    return SourceDoc(title=title,url='https://'+domain+'/story',domain=domain,text=body,status='ok',
                     news=NewsArticle(published='2026-10-22T10:00:00+00:00',date_status='in_range',
                        date_origin='publisher',coverage='article_excerpt',relevant=True,excerpt=CLAIM),**kwargs)


class NewsTests(unittest.TestCase):
    def test_publication_not_modified_controls_window(self):
        doc=article(source_metadata={'publication_date':'2023-01-01','modified_date':'2026-10-23'})
        n=classify(doc,{'date':'2026-10-23'},'seaweed methane',NewsOptions(),NOW)
        self.assertEqual(n.date_status,'outside_range')
        self.assertTrue(n.updated.startswith('2026-10-23'))
        self.assertEqual(n.date_origin,'publisher')

    def test_unknown_future_and_feed_dates(self):
        doc=article()
        self.assertEqual(classify(doc,{},'seaweed',NewsOptions(),NOW).date_status,'unknown')
        self.assertEqual(classify(doc,{'date':'2027-01-01'},'seaweed',NewsOptions(),NOW).date_status,'future')
        n=classify(doc,{'date':'Thu, 22 Oct 2026 12:00:00 GMT','date_origin':'feed'},'seaweed',NewsOptions(),NOW)
        self.assertEqual(n.date_status,'in_range')
        self.assertEqual(n.date_origin,'feed')
        self.assertEqual(n.event_date,'')

    def test_custom_dates_include_end_day_and_reject_bad_ranges(self):
        o=NewsOptions(window='custom',start='2026-10-20',end='2026-10-22')
        self.assertEqual(o.bounds(NOW)[1].day,23)
        for opts in [dict(window='custom',start='2026-02-30',end='2026-03-01'),dict(window='forever'),
                     dict(window='custom',start='2026-10-22',end='2026-10-20'),dict(feeds=['file:///secret']),dict(preferred=['x.com/path'])]:
            with self.assertRaises(ValueError):NewsOptions(**opts)

    def test_metadata_keeps_publication_and_update_distinct(self):
        m=extract_metadata('<meta property="article:published_time" content="2026-10-20"><script type="application/ld+json">{"@type":"NewsArticle","dateModified":"2026-10-23","author":{"name":"A Reporter"}}</script>')
        self.assertEqual(m['publication_date'],'2026-10-20')
        self.assertEqual(m['modified_date'],'2026-10-23')

    def test_snippet_does_not_get_reporting_label(self):
        doc=article(body='blocked');doc.status='fetch_failed';doc.snippet='Our investigation found unusual methane results.'
        n=classify(doc,{},'methane',NewsOptions(),NOW)
        self.assertEqual(n.coverage,'snippet_only')
        self.assertEqual(n.role,'unclassified')

    def test_feed_rss_atom_and_entity_rejection(self):
        rss=b'<rss><channel><item><title>Seaweed</title><link>https://example.org/story</link><pubDate>Thu, 22 Oct 2026 12:00:00 GMT</pubDate></item></channel></rss>'
        self.assertEqual(feed_items(rss,'https://example.org')[0]['date_origin'],'feed')
        atom=b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Seaweed</title><link href="/story"/><updated>2026-10-23</updated></entry></feed>'
        self.assertEqual(feed_items(atom,'https://example.org')[0]['url'],'https://example.org/story')
        self.assertEqual(feed_items(atom,'https://example.org')[0]['date'],'')
        with self.assertRaises(ValueError):feed_items(b'<!DOCTYPE x [<!ENTITY x "boom">]><x/>','https://example.org')

    def test_story_grouping_and_syndication_do_not_verify(self):
        text=' '.join('word'+str(i) for i in range(180))
        a,b=article(body=text),article(domain='copy.org',body=text)
        stories=group_stories([a,b])
        self.assertEqual(len(stories),1)
        self.assertEqual(stories[0].copies,1)
        check_story(stories[0],[a,b],[])
        self.assertEqual(stories[0].verification,'unverified')
        b.news.published='2026-10-01T10:00:00+00:00'
        self.assertEqual(len(group_stories([a,b])),2)

    def test_support_must_be_readable_different_publisher_and_match_numbers(self):
        lead=article(body=CLAIM+' '+' '.join('context'+str(i) for i in range(80)))
        lead.news.evidence_links=[{'url':'https://journal.org/study','title':'Study'}]
        evidence=article(domain='journal.org',body='In controlled farm trials, scientists measured a 30 percent reduction in methane emissions using seaweed cattle feed. '+ ' '.join('method'+str(i) for i in range(90)))
        evidence.url='https://journal.org/study'
        story=group_stories([lead])[0]
        check_story(story,[lead],[evidence])
        self.assertEqual(story.verification,'supported')
        self.assertIn(story.support[0]['passage'],evidence.text)
        evidence.text=evidence.text.replace('30 percent','3 percent')
        story=group_stories([lead])[0];check_story(story,[lead],[evidence])
        self.assertEqual(story.verification,'unverified')
        evidence.text=evidence.text.replace('3 percent','30 percent');evidence.status='fetch_failed'
        story=group_stories([lead])[0];check_story(story,[lead],[evidence])
        self.assertEqual(story.verification,'unverified')

    def test_promotional_lead_never_gets_evidence_badge(self):
        lead=article();lead.news.role='press_release'
        story=group_stories([lead])[0];check_story(story,[lead],[])
        self.assertEqual(story.verification,'unverified')

    def test_unknown_dates_and_irrelevant_hits_not_stories(self):
        a,b=article(),article(domain='other.org');a.news.date_status='unknown';b.news.relevant=False
        self.assertEqual(group_stories([a,b]),[])

    def test_repeated_excerpt_and_negation_are_not_corroboration(self):
        lead=article(body=CLAIM+' '+' '.join('context'+str(i) for i in range(80)))
        other=article(domain='another.org',body=CLAIM+' '+' '.join('background'+str(i) for i in range(90)))
        story=group_stories([lead,other])[0]
        check_story(story,[lead,other],[])
        self.assertEqual(story.verification,'unverified')
        other.text='Researchers measured no 30 percent reduction in methane emissions using seaweed cattle feed in controlled farm trials.'
        story=group_stories([lead,other])[0];check_story(story,[lead,other],[])
        self.assertEqual(story.verification,'unverified')

    def test_saved_topic_new_flags_use_previously_read_urls(self):
        today=datetime.now(timezone.utc).isoformat()
        hit={'title':'Seaweed methane cattle trial','url':'https://example.org/story','body':CLAIM,'date':today}
        doc=article(title=hit['title'],body=CLAIM*4,source_metadata={'publication_date':today})
        with patch('news.DDGS') as provider:
            provider.return_value.__enter__.return_value.news.return_value=[hit]
            provider.return_value.__enter__.return_value.text.return_value=[]
            agent=AllusionAgent(delay_seconds=0)
            try:
                with patch.object(agent,'fetch_text',return_value=doc):
                    r=agent.explore('seaweed methane cattle',mode='news',max_results=5,previous_news_urls=[hit['url']])
            finally:agent.session.close()
        self.assertEqual(len(r.stories),1)
        self.assertFalse(r.stories[0].is_new)

    def test_evidence_links_ignore_navigation_and_unsafe_urls(self):
        html='<nav><a href="/paper">paper</a></nav><article><a href="javascript:alert(1)">study</a><a href="https://doi.org/10.1/test">study</a></article>'
        self.assertEqual(news_links(html,'https://example.org'),[{'url':'https://doi.org/10.1/test','title':'study'}])

    def test_news_search_failure_is_honest_empty_report(self):
        with patch('news.DDGS') as provider:
            provider.return_value.__enter__.return_value.news.side_effect=RuntimeError('offline')
            agent=AllusionAgent(delay_seconds=0)
            try: report=agent.explore('rare orchids',mode='news',max_results=5)
            finally:agent.session.close()
        self.assertEqual(report.mode,'news');self.assertFalse(report.stories)
        self.assertTrue(any('unavailable' in c for c in report.cautions))
        self.assertEqual(AllusionReport.model_validate_json(report.model_dump_json()).mode,'news')

    def test_saved_topics_isolate_owners_and_persist_seen(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'news.db';store=NewsStore(path)
            key=store.save('a','rare orchids',{})
            self.assertEqual(store.save('a','rare orchids',{}),key)
            self.assertEqual(store.list('b'),[])
            with self.assertRaises(ValueError):store.get('b',key)
            store.remove('b',key)
            store.visit('a',key,['https://example.org/story'])
            self.assertEqual(NewsStore(path).get('a',key)['seen'],['https://example.org/story'])
            self.assertTrue(store.list('a')[0]['visited'])


if __name__=='__main__':unittest.main()
