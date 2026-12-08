"""Web map evidence tests. All search and fetch results are constructed locally."""
import unittest
from unittest.mock import Mock

import numpy as np
from allusion import SourceDoc, SearchResult
from serendipity import discover
from serendipity_grounding import assess_pair
from serendipity_web import WebDiscovery
from historical_sources import reference_links
from test_serendipity import empty_report

TOPIC='microfluidic channel pressure loss'
SOURCE='Microfluidic channel pressure loss depends on hydraulic resistance that governs pressure gradients and fluid transport in narrow channels.'
TARGET='Hydraulic resistance governs pressure gradients and fluid transport in narrow vascular channels in living organisms.'
WRONG='An unrelated computational benchmark evaluates neural language models using sparse observations and tomography measurements.'


def doc(url,text=TARGET,**kwargs):
    return SourceDoc(title='Constructed test source',url=url,domain=url.split('/')[2],text=text,**kwargs)


def encoder(texts):
    return np.array([[1.,0.] for _ in texts])


class WebMapTests(unittest.TestCase):
    def test_wide_folder_discovery_keeps_hard_search_and_read_limits(self):
        agent=Mock();agent.search_warnings=[];agent.fetch_text.side_effect=lambda hit:doc(hit.url,TARGET+' '+hit.url)
        result={'audit':{'full_text_reads':0},'queries':[],'warnings':[]}
        discovery=WebDiscovery(agent,lambda query,max_results:[],result,lambda _:None,wide=True)
        for i in range(80):
            discovery.search(str(i));discovery.read(SearchResult(title='Fixture',url=f'https://site{i}.example/paper'))
        self.assertEqual(result['audit']['web_searches'],24)
        self.assertEqual(result['audit']['web_reads'],64)

    def test_reference_extraction_uses_bibliography_not_navigation(self):
        html='''<nav class="references"><a href="https://navigation.example/">Menu</a></nav>
        <p><a href="https://advert.example/">Unrelated offer</a></p>
        <ol class="references"><li>Hydraulic resistance <a href="/paper.pdf">Original paper</a></li>
        <li><a href="javascript:alert(1)">Bad URL</a></li>
        <li><a href="#ref1">Backlink</a></li>
        <li><a href="https://journal.example/study">Study</a></li></ol>'''
        result=reference_links(html,'https://archive.example/page','hydraulic resistance')
        self.assertEqual([r['url'] for r in result],['https://archive.example/paper.pdf','https://journal.example/study'])

    def report(self):
        report=empty_report();report.topic=TOPIC
        report.sources=[doc('https://origin.example/source',SOURCE)]
        return report

    def test_rate_limited_scholar_continues_with_web_and_one_source_hop(self):
        report=self.report()
        page=doc('https://specialist.example/page',reference_links=[{'url':'https://archive.example/item','title':'Referenced document'}])
        linked=doc('https://archive.example/item',TARGET+' Validation measures fluid transport through biological membranes.',original_links=[{'url':'https://never.example/deeper','title':'Do not crawl further'}])
        agent=Mock();agent.search_warnings=[]
        agent.fetch_text.side_effect=lambda hit: {page.url:page,linked.url:linked}[hit.url]
        def search(query,max_results):
            return [] if query==TOPIC else [SearchResult(title=page.title,url=page.url)]
        scholar=Mock(side_effect=ValueError('Source returned HTTP 429.'))
        result=discover(report,encoder=encoder,search=scholar,agent=agent,web_search=search)
        self.assertEqual(scholar.call_count,1)
        self.assertEqual({b['url'] for b in result['bridges']},{page.url,linked.url})
        self.assertEqual({b['discovery_route'] for b in result['bridges']},{'web_search','source_link'})
        for bridge in result['bridges']:
            self.assertEqual(bridge['field_scope'],'unconfirmed')
            self.assertEqual(bridge['work_id'],'')
            self.assertEqual(bridge['source_anchor']['url'],report.sources[0].url)
            self.assertEqual(bridge['evidence_origin'],'Retrieved web page')
        self.assertEqual(result['audit']['reference_reads'],1)
        self.assertNotIn('https://never.example/deeper',[c.args[0].url for c in agent.fetch_text.call_args_list])

    def test_snippet_bait_unreadable_pages_and_copied_origins_do_not_pass(self):
        pages=[doc('https://bait.example/page',WRONG),doc('https://failed.example/page',TARGET,status='fetch_failed'),doc('https://copy.example/page',SOURCE)]
        agent=Mock();agent.search_warnings=[];agent.fetch_text.side_effect=lambda hit:next(p for p in pages if p.url==hit.url)
        def search(query,max_results):
            return [] if query==TOPIC else [SearchResult(title='Perfect match',url=p.url,snippet=TARGET) for p in pages]
        result=discover(self.report(),encoder=encoder,search=lambda p:{'results':[]},agent=agent,web_search=search)
        self.assertEqual(result['bridges'],[])
        self.assertEqual(result['audit']['web_failed_reads'],1)

    def test_web_can_supply_starting_evidence_when_no_papers_exist(self):
        report=empty_report();report.topic=TOPIC
        origin=doc('https://origin.example/start',SOURCE)
        target=doc('https://specialist.example/page')
        agent=Mock();agent.search_warnings=[];agent.fetch_text.side_effect=lambda hit:origin if hit.url==origin.url else target
        def search(query,max_results):
            page=origin if query==TOPIC else target
            return [SearchResult(title=page.title,url=page.url)]
        result=discover(report,encoder=encoder,search=lambda p:{'results':[]},agent=agent,web_search=search)
        self.assertEqual(len(result['bridges']),1)
        self.assertEqual(result['bridges'][0]['source_anchor']['url'],origin.url)
        self.assertEqual(result['bridges'][0]['source_anchor']['origin'],'Retrieved web page')

    def test_aliases_and_identical_pages_are_one_source_and_fetches_are_bounded(self):
        agent=Mock();agent.search_warnings=[];agent.fetch_text.side_effect=lambda hit:doc(hit.url,resolved_url='https://canonical.example/source')
        result={'audit':{'full_text_reads':0},'queries':[],'warnings':[]}
        discovery=WebDiscovery(agent,lambda query,max_results:[],result,lambda _:None)
        a=discovery.read(SearchResult(title='A',url='https://one.example/page'))
        b=discovery.read(SearchResult(title='B',url='https://two.example/page'))
        self.assertIs(a,b)
        self.assertEqual(result['audit']['duplicate_pages'],1)
        self.assertIsNone(discovery.read(SearchResult(title='Invalid',url='javascript:alert(1)')))
        for index in range(50):
            discovery.read(SearchResult(title='Test',url=f'https://host{index}.example/page'))
            discovery.search(str(index))
        self.assertEqual(result['audit']['web_reads'],WebDiscovery.MAX_READS)
        self.assertEqual(result['audit']['web_searches'],WebDiscovery.MAX_QUERIES)

    def test_semantic_context_is_tentative_and_still_requires_specific_overlap(self):
        source='Microbial cross-feeding regulates organic acids and volatile compounds during fermentation in mixed cultures.'
        target='Organic acids and volatile compounds form during fermentation in mixed cultures through nutrient exchange.'
        match=assess_pair('Microbial cross-feeding',source,target,.65,.85)
        self.assertEqual(match['match_type'],'semantic_context')
        self.assertEqual(match['tier'],'tentative')
        self.assertIsNone(assess_pair('Microbial cross-feeding',source,WRONG,1.,1.))
        self.assertIsNone(assess_pair('Microbial cross-feeding',source,target,.49,.99))
        self.assertIsNone(assess_pair('Microbial cross-feeding',source,target,.99,.77))


if __name__=='__main__': unittest.main()
