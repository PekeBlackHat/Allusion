import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from allusion import AllusionAgent, AllusionReport, SearchResult, SourceDoc
from research_trails import (ResearchMemory, branch_memory, context_query,
                             generate_follow_ups, validate_passage)
import server
import test_access


def document(title, body, url='https://example.org/research'):
    return SourceDoc(title=title, text=body, url=url, domain='example.org', relevance_score=85, ranking_score=80)


def report_for(topic='Bird navigation', sources=None):
    agent = AllusionAgent(delay_seconds=0)
    docs = sources if sources is not None else [document('Bird navigation experiments',
        'Bird navigation experiments reveal magnetic orientation during seasonal migration. '
        'Bird navigation also depends on celestial cues during nocturnal migration.')]
    with patch.object(agent, 'search', return_value=[SearchResult(title=d.title,url=d.url) for d in docs]), patch.object(agent, 'fetch_text', side_effect=docs):
        return agent.explore(topic)


class ResearchTrailTests(unittest.TestCase):
    def test_directions_generalize_across_unrelated_subjects_and_cite_exact_text(self):
        topics = [
            ('Bird navigation','Bird navigation experiments reveal magnetic orientation during seasonal migration.'),
            ('Roman letters','Roman letters describe military service along distant provincial frontiers.'),
            ('Ceramic glazes','Ceramic glazes develop crystalline structures during controlled cooling cycles.'),
            ('Kombucha aroma','Kombucha aroma depends on volatile compounds during fruit fermentation.'),
        ]
        for topic, body in topics:
            with self.subTest(topic=topic):
                docs = [document(topic,body)]
                leads = generate_follow_ups(topic,docs)
                self.assertTrue(leads)
                self.assertLessEqual(len(leads),3)
                for lead in leads:
                    self.assertIn(lead.focus,body)
                    self.assertIn(lead.evidence[0].excerpt,body)
                    self.assertEqual(lead.evidence[0].source_url,docs[0].url)
                    if topic != 'Kombucha aroma':
                        self.assertNotIn('kombucha',lead.question.lower())

    def test_comparison_requires_two_sources_and_does_not_claim_contradiction(self):
        docs = [document('Bird navigation','Bird navigation depends on magnetic orientation during seasonal migration.',url=f'https://example.org/{n}') for n in range(2)]
        leads=generate_follow_ups('Bird navigation',docs)
        compare=[lead for lead in leads if lead.kind=='Compare perspectives']
        self.assertTrue(compare)
        self.assertEqual(len(compare[0].evidence),2)
        self.assertNotIn('contradict',compare[0].question)

    def test_failed_irrelevant_and_empty_sources_do_not_invent_directions(self):
        bad=document('Bird navigation','Bird navigation depends on magnetic orientation during seasonal migration.')
        bad.status='fetch_failed'
        irrelevant=bad.model_copy(update={'status':'ok','relevance_score':0})
        self.assertEqual(generate_follow_ups('Bird navigation',[bad,irrelevant]),[])
        self.assertEqual(generate_follow_ups('Bird navigation',[]),[])

    def test_memory_is_per_branch_bounded_and_original_is_not_mutated(self):
        parent=report_for()
        first=branch_memory('parent',parent,'magnetic sensing')
        sibling=branch_memory('parent',parent,'celestial cues')
        self.assertEqual(parent.research_memory.interests,'')
        self.assertEqual(first.interests,'magnetic sensing')
        self.assertEqual(sibling.interests,'celestial cues')
        for n in range(20):
            parent.research_memory=first
            first=branch_memory('report-'+str(n),parent)
        self.assertEqual(first.root_topic,'Bird navigation')
        self.assertEqual(first.root_report_id,'parent')
        self.assertEqual(len(first.steps),12)
        self.assertEqual(first.depth,21)
        self.assertIn('magnetic sensing',context_query('What about accuracy?',first))

    def test_passage_requires_exact_readable_parent_evidence(self):
        parent=report_for()
        excerpt=parent.sources[0].text[:75]
        matched=validate_passage(parent,{'source_url':parent.sources[0].url,'excerpt':excerpt})
        self.assertEqual(matched.excerpt,excerpt)
        for value in ({'source_url':'https://other.org','excerpt':excerpt},
                      {'source_url':parent.sources[0].url,'excerpt':'invented claim '*5},
                      {'source_url':parent.sources[0].url,'excerpt':'short'}, []):
            with self.assertRaises(ValueError):
                validate_passage(parent,value)

    def test_prior_source_is_reused_new_source_is_read_and_marked_correctly(self):
        parent=report_for()
        memory=branch_memory('parent',parent,'magnetic sensing')
        new=document('Bird magnetic compass','Bird magnetic compass experiments test retinal proteins during seasonal migration.','https://example.net/new')
        prior=parent.sources[0]
        results=[SearchResult(title=d.title,url=d.url) for d in (prior,new)]
        agent=AllusionAgent(delay_seconds=0)
        with patch.object(agent,'search',return_value=results) as search, patch.object(agent,'fetch_text',return_value=new) as fetch:
            report=agent.explore('How does the compass work?',research_memory=memory,previous_sources=parent.sources)
        fetch.assert_called_once()
        self.assertEqual(fetch.call_args.args[0].url,new.url)
        self.assertIn('bird navigation',search.call_args.args[0])
        self.assertIn('magnetic sensing',search.call_args.args[0])
        self.assertFalse(report.sources[0].seen_before)
        self.assertTrue(report.sources[1].seen_before)
        self.assertFalse(parent.sources[0].seen_before)
        self.assertIn('Original question: Bird navigation',report.markdown)
        restored=AllusionReport.model_validate_json(report.model_dump_json())
        self.assertEqual(restored.research_memory.parent_report_id,'parent')
        self.assertEqual(restored.follow_ups,report.follow_ups)

    def test_old_reports_remain_readable(self):
        data=report_for().model_dump()
        del data['research_memory']; del data['follow_ups']
        restored=AllusionReport.model_validate(data)
        self.assertEqual(restored.follow_ups,[])
        self.assertEqual(restored.research_memory.depth,0)

    def test_followed_focus_is_not_suggested_again(self):
        parent=report_for()
        lead=parent.follow_ups[0]
        memory=branch_memory('parent',parent)
        next_leads=generate_follow_ups(lead.question,parent.sources,memory)
        self.assertNotIn(lead.focus,[item.focus for item in next_leads])


class TrailApiTests(unittest.TestCase):
    setUp=test_access.SharedAccessTests.setUp
    tearDown=test_access.SharedAccessTests.tearDown
    request=test_access.SharedAccessTests.request

    def test_cannot_branch_from_another_users_report(self):
        self.store.attach_report('parent',self.first['id'])
        with patch.object(server,'read_report') as read:
            status,_=self.request('/api/research',self.second['token'],{'topic':'Follow up','parent_report_id':'parent'})
            self.assertEqual(status,404)
            read.assert_not_called()

    def test_follow_up_uses_saved_question_and_trusted_parent_memory(self):
        parent=report_for()
        self.store.attach_report('parent',self.first['id'])
        lead=parent.follow_ups[0]
        with patch.object(server,'read_report',return_value=parent), patch.object(server.AllusionAgent,'explore',return_value=parent) as explore, patch.object(server,'save_report',return_value=Path('child/report.md')):
            status,body=self.request('/api/research',self.first['token'],{'topic':'untrusted override','parent_report_id':'parent','follow_up_id':lead.id,'interests':'celestial cues','research_memory':{'root_topic':'another users question'}})
            self.assertEqual(status,202)
            self.assertTrue(server.BUSY.acquire(timeout=5)); server.BUSY.release()
            self.assertEqual(explore.call_args.args[0],lead.question)
            memory=explore.call_args.kwargs['research_memory']
            self.assertEqual(memory.root_topic,'Bird navigation')
            self.assertEqual(memory.interests,'celestial cues')
            self.assertTrue(self.store.owns_report('child',self.first['id']))

    def test_bad_parent_and_forged_evidence_rejected_without_starting_worker(self):
        self.store.attach_report('parent',self.first['id'])
        with patch.object(server,'read_report',return_value=report_for()), patch.object(server.AllusionAgent,'explore') as explore:
            for extra in ({'parent_report_id':'../secret'}, {'follow_up_id':'invented'},
                          {'parent_report_id':'parent','follow_up_id':'invented'},
                          {'parent_report_id':'parent','passage':{'source_url':'https://example.org','excerpt':'invented '*8}},
                          {'parent_report_id':'parent','interests':['invalid']}):
                self.assertEqual(self.request('/api/research',self.first['token'],{'topic':'Follow up',**extra})[0],400)
            explore.assert_not_called()

    def test_passage_branch_saves_source_attribution(self):
        parent=report_for(); self.store.attach_report('parent',self.first['id'])
        passage={'source_url':parent.sources[0].url,'excerpt':parent.sources[0].text[:75]}
        with patch.object(server,'read_report',return_value=parent), patch.object(server.AllusionAgent,'explore',return_value=parent) as explore, patch.object(server,'save_report',return_value=Path('passage-child/report.md')):
            status,_=self.request('/api/research',self.first['token'],{'topic':'Investigate','parent_report_id':'parent','passage':passage})
            self.assertEqual(status,202)
            self.assertTrue(server.BUSY.acquire(timeout=5)); server.BUSY.release()
            memory=explore.call_args.kwargs['research_memory']
            self.assertEqual(memory.passage.excerpt,passage['excerpt'])
            self.assertEqual(memory.passage.source_title,parent.sources[0].title)


if __name__=='__main__':
    unittest.main()
