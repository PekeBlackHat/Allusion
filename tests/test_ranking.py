import unittest
from unittest.mock import patch

from allusion import (
    AllusionAgent, SourceDoc, SearchResult, contains_term, detect_query_mode,
    discover_niche_signals, expand_query, relevance_tokens, source_rank,
)


def source(title, text, domain="example.org", snippet=""):
    return SourceDoc(title=title, text=text, domain=domain,
                     url=f"https://{domain}/source", snippet=snippet)


class QueryRankingTests(unittest.TestCase):
    def setUp(self):
        self.agent = AllusionAgent(delay_seconds=0)

    def score(self, topic, *docs):
        for doc in docs:
            self.agent.score_source(doc, topic)
        return sorted(docs, key=source_rank, reverse=True)

    def test_relevant_sources_beat_unrelated_technical_sources_across_topics(self):
        for subject in ("kombucha", "ceramics", "astronomy", "bird migration", "medieval history"):
            with self.subTest(subject=subject):
                relevant = source(f"{subject} research", f"Results and methods for {subject}. " * 50)
                unrelated = source("Autonomous agent framework", (
                    "Experimental prototype github repository stars forks benchmark "
                    "neuroevolution reinforcement swarm research dataset 2026 "
                ) * 50, domain="github.com")
                ranked = self.score(f"really good {subject} research", unrelated, relevant)
                self.assertIs(ranked[0], relevant)
                self.assertGreater(relevant.relevance_score, 0)
                self.assertEqual(unrelated.ranking_score, 0)

    def test_changing_query_reverses_ranking(self):
        pottery = source("Ceramic glazing", "Ceramic glazing measurements. " * 50)
        astronomy = source("Stellar spectroscopy", "Stellar spectroscopy measurements. " * 50)
        self.assertIs(self.score("ceramic glazing", astronomy, pottery)[0], pottery)
        self.assertIs(self.score("stellar spectroscopy", astronomy, pottery)[0], astronomy)

    def test_specific_query_favors_full_subject_coverage(self):
        general = source("Kombucha", "Kombucha basics. " * 80)
        specific = source("Kombucha fermentation temperature", "Kombucha fermentation temperature results. " * 30)
        self.assertIs(self.score("kombucha fermentation temperature", general, specific)[0], specific)
        self.assertTrue(any("not found" in reason for reason in general.relevance_reasons))

    def test_title_match_outweighs_incidental_body_mention(self):
        focused = source("Bird migration", "Field observations. " * 60)
        incidental = source("General newsletter", "Bird migration. " + "Other topics. " * 60)
        self.assertIs(self.score("bird migration", incidental, focused)[0], focused)

    def test_keyword_repetition_does_not_inflate_relevance(self):
        once = source("Topic", "Ceramics")
        repeated = source("Topic", "Ceramics " * 1000)
        self.score("ceramics", once, repeated)
        self.assertEqual(once.relevance_score, repeated.relevance_score)

    def test_short_terms_and_subjects_from_page_stoplist_are_preserved(self):
        self.assertEqual(relevance_tokens("research on AI pH privacy"), {"ai", "ph", "privacy"})
        self.assertEqual(relevance_tokens("fermentation temperatures"),
                         relevance_tokens("fermentation temperature"))

    def test_filler_only_query_has_no_false_relevance(self):
        doc = source("Research", "Useful studies and research")
        self.score("find really good research", doc)
        self.assertEqual(doc.ranking_score, 0)
        self.assertIn("more specific", doc.relevance_reasons[0])

    def test_substrings_do_not_trigger_topic_or_relevance_matches(self):
        self.assertEqual(detect_query_mode("chair repair"), "general")
        self.assertEqual(detect_query_mode("tea brewing"), "general")
        self.assertFalse(contains_term("repair", "ai"))
        doc = source("Chair repair", "Repairing chairs")
        self.score("AI", doc)
        self.assertEqual(doc.relevance_score, 0)

    def test_software_remains_supported(self):
        self.assertEqual(detect_query_mode("open source library"), "software")
        self.assertEqual(detect_query_mode("AI agents"), "ai_technical")
        relevant = source("Python testing library", "Python testing library repository research. " * 50, "github.com")
        unrelated = source("Fermentation", "Fermentation methods results. " * 50)
        self.assertIs(self.score("Python testing library", unrelated, relevant)[0], relevant)

    def test_software_host_bonus_is_not_applied_to_other_topics(self):
        github = source("Ceramics", "Ceramics " * 100, "github.com")
        independent = source("Ceramics", github.text)
        self.score("ceramics", github, independent)
        self.assertEqual(github.ranking_score, independent.ranking_score)

    def test_lookalike_domains_do_not_get_research_bonus(self):
        fake = source("Ceramics", "Ceramics " * 100, "notgithub.com")
        neutral = source("Ceramics", fake.text)
        self.score("ceramics library", fake, neutral)
        self.assertEqual(fake.niche_score, neutral.niche_score)

    def test_failed_fetch_is_not_ranked_from_title_or_snippet(self):
        doc = source("Ceramics", "Ceramics", snippet="Ceramics")
        doc.status = "fetch_failed"
        self.score("ceramics", doc)
        self.assertEqual(doc.ranking_score, 0)

    def test_expansion_preserves_explicit_research_requests(self):
        for topic in ("really good kombucha research", "medieval history papers", "Python documentation"):
            self.assertEqual(expand_query(topic), topic)
        self.assertEqual(expand_query("ceramic glazing"), "ceramic glazing research")

    def test_pipeline_and_report_use_query_ranking(self):
        unrelated = source("Agent framework", "Repository prototype experimental research. " * 50, "github.com")
        relevant = source("Ceramics study", "Ceramics measurements methods results. " * 50)
        with patch.object(self.agent, "search", return_value=[SearchResult(title=d.title,url=d.url) for d in (unrelated,relevant)]), \
             patch.object(self.agent, "fetch_text", side_effect=[unrelated, relevant]):
            report = self.agent.explore("ceramics")
        self.assertGreater(relevant.ranking_score, unrelated.ranking_score)
        self.assertIn("### 1. Ceramics study", report.markdown)
        self.assertIn("Query terms in title: ceramic", report.markdown)
        self.assertIn("Ceramics study", discover_niche_signals(report.sources)[0])
        restored = SourceDoc.model_validate(relevant.model_dump())
        self.assertEqual(restored.ranking_score, relevant.ranking_score)

    def test_old_sources_still_have_a_sort_key(self):
        old = SourceDoc(title="Older source", url="https://example.org", domain="example.org", niche_score=42)
        self.assertEqual(source_rank(old), 42)


if __name__ == "__main__":
    unittest.main()
