"""
Allusion v2
A privacy-friendly public-web exploration agent.

What it does:
- Searches public web results with DDGS
- Safely fetches and parses readable text
- Skips non-text/binary pages instead of crashing
- Scores "niche" sources
- Separates mainstream signals from niche signals
- Produces a cleaner Markdown intelligence brief

Privacy model:
- No private accounts
- No email/calendar/contact access
- No scraping behind logins
- Only public URLs returned from search
"""

from __future__ import annotations

import json

import argparse
import datetime as dt
import re
import time
from io import BytesIO
from collections import Counter
from pathlib import Path
from typing import Callable, Iterable, List
from urllib.parse import urlparse

import requests
import trafilatura
from bs4 import BeautifulSoup
from ddgs import DDGS
from pydantic import BaseModel, Field
from pypdf import PdfReader
from app_paths import ARCHIVE
from historical_sources import (search_plan, select_candidates, extract_metadata,
                                apply_source_preference, subject_query, assess_source,
                                SourceAssessment, original_links, followup_search_plan,
                                access_barrier, period_mismatch, overlapping_copy)
from public_fetch import public_get, search_target
from historical_sources import canonical_url
from news import NewsArticle, NewsOptions, NewsStory, explore_news, news_links
from search_intent import SearchIntent, intent_queries, match_intent, intent_note
from research_trails import (FollowUp, ResearchMemory, context_query,
                             generate_follow_ups, trail_markdown)


def load_word_set(filename: str) -> set[str]:
    path = Path(__file__).resolve().parent / "config" / filename

    if not path.exists():
        print(f"[warning] Missing config file: {path}")
        return set()

    return {
        line.strip().lower()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    }


STOPWORDS = load_word_set("stopwords.txt")

NICHE_TERMS = load_word_set("niche_terms.txt")

MAINSTREAM_DOMAINS = load_word_set("mainstream_domains.txt")

HIGH_SIGNAL_DOMAINS = load_word_set("high_signal_domains.txt")

BLOCKED_DOMAINS = load_word_set("blocked_domains.txt")

IGNORED_ALLUSION_TERMS = load_word_set("ignored_allusion_terms.txt")


class SearchResult(BaseModel):
    title: str
    url: str
    snippet: str = ""
    discovery_queries: List[str] = Field(default_factory=list)


class SourceDoc(BaseModel):
    title: str
    url: str
    domain: str
    snippet: str = ""
    text: str = ""
    status: str = "ok"
    niche_score: float = 0.0
    mainstream_score: float = 0.0
    niche_reasons: List[str] = Field(default_factory=list)
    keywords: List[str] = Field(default_factory=list)
    relevance_score: float = 0.0
    ranking_score: float | None = None
    relevance_reasons: List[str] = Field(default_factory=list)
    historical_source_type: str = "unclassified"
    historical_source_reasons: List[str] = Field(default_factory=list)
    source_metadata: dict[str, str] = Field(default_factory=dict)
    discovery_queries: List[str] = Field(default_factory=list)
    seen_before: bool = False
    source_assessment: SourceAssessment = Field(default_factory=SourceAssessment)
    original_links: List[dict[str, str]] = Field(default_factory=list)
    reference_links: List[dict[str, str]] = Field(default_factory=list)
    discovered_from: str = ""
    resolved_url: str = ""
    duplicate_of: str = ""
    news: NewsArticle = Field(default_factory=NewsArticle)
    intent_match: bool | None = None
    text_pages: list[dict] = Field(default_factory=list)
    extraction: dict = Field(default_factory=dict)
    supplied_source: dict = Field(default_factory=dict)


class Observation(BaseModel):
    title: str
    insight: str
    evidence: List[str] = Field(default_factory=list)
    confidence: float = 0.0
    category: str = "pattern"


class AnalyticalFinding(BaseModel):
    title: str
    finding: str
    implication: str
    evidence: List[str] = Field(default_factory=list)
    confidence: float = 0.0


class AllusionReport(BaseModel):
    topic: str
    generated_at: str
    query: str
    sources: List[SourceDoc]
    themes: List[str]
    niche_signals: List[str]
    mainstream_signals: List[str]
    allusions: List[str]
    observations: List[Observation]
    analytical_findings: List[AnalyticalFinding]
    cautions: List[str]
    markdown: str
    source_focus: str = "all"
    search_audit: dict[str, int] = Field(default_factory=dict)
    search_queries: List[str] = Field(default_factory=list)
    search_candidate_count: int = 0
    follow_ups: List[FollowUp] = Field(default_factory=list)
    research_memory: ResearchMemory = Field(default_factory=ResearchMemory)
    mode: str = 'research'
    news_options: NewsOptions = Field(default_factory=NewsOptions)
    stories: List[NewsStory] = Field(default_factory=list)
    news_watch_id: str = ''
    search_intent: SearchIntent | None = None
    serendipity: dict | None = None


class AllusionAgent:
    def __init__(
        self,
        delay_seconds: float = 0.75,
        timeout: int = 15,
        include_social: bool = False,
        verbose: bool = False,
    ):
        self.delay_seconds = delay_seconds
        self.timeout = timeout
        self.include_social = include_social
        self.verbose = verbose
        self.search_warnings = []
        self.search_events = []

        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": (
                    "AllusionResearchAgent/0.2 "
                    "(public web research; privacy-friendly; no private account access)"
                ),
                "Accept": "text/html,application/xhtml+xml,application/pdf,text/plain;q=0.9,*/*;q=0.1",
                "Accept-Language": "en-US,en;q=0.9",
            }
        )

    def search(self, query: str, max_results: int = 10) -> List[SearchResult]:
        results: List[SearchResult] = []
        seen: set[str] = set()
        event_start = len(self.search_events)

        # At most one fallback, with the original question unchanged. Never
        # invent hosts for relative URLs or decode cloaked provider links.
        for backend in ('auto', 'duckduckgo'):
            event = dict(query=query, backend=backend, returned=0, rejected=0, status='returned')
            try:
                with DDGS(timeout=20) as ddgs:
                    items = ddgs.text(query, max_results=max_results, backend=backend)
                for item in items:
                    event['returned'] += 1
                    url = search_target(item.get("href") or item.get("url"))

                    if not url:
                        event['rejected'] += 1
                        continue

                    if url in seen:
                        continue

                    domain = domain_of(url)

                    if not self.include_social and domain in BLOCKED_DOMAINS:
                        continue

                    seen.add(url)

                    results.append(
                        SearchResult(
                            title=item.get("title", "Untitled"),
                            url=url,
                            snippet=item.get("body", ""),
                        )
                    )

            except Exception:
                event['status'] = 'provider_unavailable'
            self.search_events.append(event)
            if results:
                break
        if any(e['rejected'] for e in self.search_events[event_start:]):
            self.search_warnings.append('A provider returned unusable source links. They were excluded; a bounded alternative-provider search was attempted when needed.')
        if not results:
            self.search_warnings.append('No usable source links were returned. Try again later or add a known source URL, DOI, PDF, or citation to your project.')
        elif any(e['status']=='provider_unavailable' for e in self.search_events[event_start:]):
            self.search_warnings.append('A provider could not finish. Usable results from completed responses were retained.')

        if self.verbose:
            print(f"[search] Found {len(results)} result(s).")

        return results

    def discover(self, topic, source_focus, max_results, progress=None):
        intent = getattr(self, 'search_intent', None)
        queries = search_plan(topic, source_focus, expand_query(topic), context=intent.context if intent else 'auto')
        if intent:
            queries = list(dict.fromkeys(intent_queries(intent, topic) + (queries if source_focus != 'all' else [])))
        self.search_warnings = []
        if source_focus == "all" and not intent:
            results = self.search(queries[0], max_results=max_results)
            return queries, results, len(results)
        batches = []
        per_query = min(12, max(6, (max_results + 1) // 2))
        if source_focus == 'all':
            per_query = max_results
        for index, query in enumerate(queries, 1):
            if progress:
                progress(f"Searching {source_focus} sources: pass {index} of {len(queries)}", 0, 0)
            batches.append((query, self.search(query, max_results=per_query)))
        selected = select_candidates(batches, topic, source_focus, max_results + min(max(8, max_results), 20))
        if intent:
            selected.sort(key=lambda r: match_intent(intent, topic, r.title, r.snippet)['coverage'], reverse=True)
        return queries, selected, sum(len(results) for _, results in batches)

    def fetch_text(self, result: SearchResult) -> SourceDoc:
        domain = domain_of(result.url)

        try:
            response = public_get(result.url, timeout=self.timeout, headers=self.session.headers)
            response.raise_for_status()

            content_type = response.headers.get("Content-Type", "").lower()
            raw = response.content
            is_pdf = "application/pdf" in content_type or raw.lstrip().startswith(b"%PDF-")
            if not is_pdf and content_type and not any(
                t in content_type
                for t in ["text/html", "text/plain", "application/xhtml"]
            ):
                return self._skipped_doc(
                    result, domain, f"Skipped non-text content type: {content_type}."
                )

            if not is_pdf and looks_binary(raw):
                return self._skipped_doc(
                    result, domain, "Skipped binary-looking response."
                )

            response.encoding = response.encoding or "utf-8"
            html = "" if is_pdf else response.text

        except Exception as exc:
            return SourceDoc(
                title=result.title,
                url=result.url,
                domain=domain,
                snippet=result.snippet,
                text=f"[Fetch failed: {exc}]",
                status="fetch_failed",
                niche_score=0.0,
                niche_reasons=["Could not fetch page."],
            )

        text_pages, extraction = [], {}
        try:
            if is_pdf:
                reader = PdfReader(BytesIO(raw))
                if reader.is_encrypted and not reader.decrypt(""):
                    return self._skipped_doc(
                        result, domain, "Password-protected PDF; cannot extract text."
                    )
                pages = []
                text_length = 0
                deep = getattr(self, 'deep_pdf', False)
                total_pages = len(reader.pages)
                indices = list(range(min(50,total_pages)))
                if deep and total_pages>50:
                    indices = list(range(35)) + list(range(total_pages-15,total_pages))
                for page_index in indices:
                    page = reader.pages[page_index]
                    page_text = clean_text(page.extract_text() or "")
                    captured = page_text[:6000] if deep else page_text[:max(0,9000-sum(len(p) for p in pages))]
                    text_pages.append({'page':page_index+1,'text':captured,'complete':len(captured)==len(page_text)})
                    pages.append(captured)
                    text_length += len(page_text)
                    if not deep and text_length >= 9000:
                        break
                extraction = {'format':'pdf','total_pages':total_pages,'pages_read':[p['page'] for p in text_pages],
                              'complete':len(text_pages)==total_pages and all(p['complete'] for p in text_pages),
                              'scope':'Up to 50 pages, 6000 characters per page; long PDFs include the first 35 and last 15 pages.' if deep else 'Opening excerpt; up to 50 pages and approximately 9000 characters.'}
                extracted = "\n\n".join(pages)
                if not extracted.strip():
                    return self._skipped_doc(
                        result, domain,
                        "PDF has no extractable text in the first 50 pages; "
                        "scanned/image-only PDFs require OCR, which is not supported.",
                    )
            else:
                # Remove explicit site furniture before extraction. On short
                # catalogue pages, visitor directions can otherwise outweigh
                # the item description and become false map evidence.
                soup = BeautifulSoup(html, "html.parser")
                for tag in soup.select('script, style, noscript, svg, form, nav, footer, '
                                       '[role="navigation"], [role="banner"], [role="contentinfo"], '
                                       '.address-top, .site-address, .visitor-information'):
                    tag.decompose()
                source_html = str(soup)
                extracted = trafilatura.extract(
                    source_html,
                    include_comments=False,
                    include_tables=False,
                    favor_precision=True,
                )

            if not extracted:
                extracted = soup.get_text(" ", strip=True) if not is_pdf else ''

            text = clean_text(extracted or "")

        except Exception as exc:
            return SourceDoc(
                title=result.title,
                url=result.url,
                domain=domain,
                snippet=result.snippet,
                text=f"[Parse failed: {exc}]",
                status="parse_failed",
                niche_score=0.0,
                niche_reasons=["Could not safely parse page text."],
            )

        metadata = extract_metadata(html) if not is_pdf else {}
        if is_pdf and reader.metadata:
            for key, value in [('creator', reader.metadata.author), ('title', reader.metadata.title)]:
                if value and (key!='title' or len(str(value).strip())>=12):
                    metadata[key] = str(value)[:500]
        if access_barrier(metadata.get('title') or result.title, text):
            return self._skipped_doc(result, domain, 'The site returned an access challenge or download shell; source text was not available.')
        resolved_url = response.url or result.url
        references=[]
        if getattr(self,'serendipity_mode',False) and not is_pdf:
            from historical_sources import reference_links
            references=reference_links(html,resolved_url,getattr(self,'research_topic',''))
        doc = SourceDoc(
            title=metadata.get('document_heading') or metadata.get('title') or result.title,
            url=result.url,
            domain=domain,
            snippet=result.snippet,
            text=text[:300000 if getattr(self, 'deep_source', False) else 9000],
            status="ok" if len(text) >= 200 else "thin_text",
            source_metadata=metadata,
            original_links=original_links(html, resolved_url, getattr(self, 'research_topic', '') or result.title) if not is_pdf else [],
            reference_links=references,
            resolved_url=resolved_url,
            text_pages=text_pages,
            extraction=extraction,
        )

        self.score_source(doc)
        if getattr(self, 'news_mode', False) and not is_pdf:
            doc.news.evidence_links = news_links(html, resolved_url)
        doc.keywords = top_keywords(doc.text, limit=12)
        return doc

    def _skipped_doc(self, result: SearchResult, domain: str, reason: str) -> SourceDoc:
        return SourceDoc(
            title=result.title,
            url=result.url,
            domain=domain,
            snippet=result.snippet,
            text=f"[Skipped: {reason}]",
            status="skipped",
            niche_score=0.0,
            niche_reasons=[reason],
        )

    # Discovery signals are secondary to query relevance during exploration.
    # Software vocabulary is rewarded only for technical queries (or legacy
    # callers that do not provide a topic). Scores are heuristic, not confidence.

    def score_source(self, doc: SourceDoc, topic: str = "") -> None:
        if doc.status not in {"ok", "thin_text"}:
            doc.relevance_score = 0.0
            doc.ranking_score = 0.0
            return
        text = f"{doc.title or ''} {doc.snippet or ''} {doc.text or ''}".lower()
        reasons: List[str] = []
        score = 0.0
        mainstream = 0.0

        technical = detect_query_mode(topic) in {"ai_technical", "software"}
        discovery_terms = {
            "experimental", "prototype", "research", "preprint", "unusual",
            "novel", "emerging", "obscure", "underexplored", "unexplored",
            "overlooked", "alternative", "forgotten", "revisited", "paper",
        }
        terms = NICHE_TERMS if technical or not topic else discovery_terms
        term_hits = sorted({term for term in terms if contains_term(text, term)})
        if term_hits:
            score += min(35, len(term_hits) * 4)
            reasons.append(
                f"Contains discovery/research language: {', '.join(term_hits[:7])}."
            )

        high_signal = any(
            doc.domain == d or doc.domain.endswith("." + d)
            for d in HIGH_SIGNAL_DOMAINS
        )
        software_host = any(
            doc.domain == d or doc.domain.endswith("." + d)
            for d in {"github.com", "gitlab.com", "huggingface.co"}
        )
        if high_signal and (not topic or technical or not software_host):
            score += 28
            reasons.append("Comes from a research/open-source oriented source.")

        if doc.domain in MAINSTREAM_DOMAINS:
            mainstream += 35
            if not topic:
                score -= 10
            reasons.append(
                "Mainstream source; may provide useful baseline coverage."
            )

        if not topic and re.search(r"\b(2024|2025|2026)\b", text):
            score += 10
            reasons.append("Mentions recent years, suggesting newer activity.")

        if re.search(
            r"\b(beta|alpha|prototype|demo|experiment|workshop|preprint)\b", text
        ):
            score += 12
            reasons.append("Signals early-stage or experimental work.")

        if (technical or not topic) and re.search(
            r"\b(stars|forks|issues|pull requests|commits|repository)\b", text
        ):
            score += 8
            reasons.append(
                "Looks like an open-source project with inspectable activity."
            )

        if topic:
            evidence_terms = {
                "methods", "methodology", "results", "systematic review",
                "meta-analysis", "measurements", "experiment", "data",
            }
            evidence_hits = sorted(t for t in evidence_terms if contains_term(text, t))
            if evidence_hits:
                score += min(24, 6 * len(evidence_hits))
                reasons.append(
                    "Research-content indicators (not a quality guarantee): "
                    + ", ".join(evidence_hits) + "."
                )

        if len(doc.text) < 800:
            score -= 8
            reasons.append("Short page text; signal may be weak.")

        if any(
            x in text for x in ["what is", "beginner", "introduction", "complete guide"]
        ):
            mainstream += 15

        doc.niche_score = max(0.0, min(100.0, score))
        doc.mainstream_score = max(0.0, min(100.0, mainstream))
        doc.niche_reasons = reasons or ["No strong niche signals detected."]
        if topic:
            score_relevance(doc, topic)
            if period_mismatch(topic, doc.title):
                doc.relevance_score = 0
                doc.relevance_reasons.append('The title concerns a different world war than the question.')
            # Discovery signals break close matches, but cannot rescue an
            # unrelated source. These are heuristics, not confidence estimates.
            doc.ranking_score = round(
                doc.relevance_score * (0.85 + 0.15 * doc.niche_score / 100), 2
            )

    def explore(
        self, topic: str, max_results: int = 10,
        progress: Callable[[str, int, int], None] | None = None,
        source_focus: str = "all",
        research_memory: ResearchMemory | None = None,
        previous_sources: List[SourceDoc] | None = None,
        mode: str = 'research', news_options=None, previous_news_urls=(),
        search_intent=None,
    ) -> AllusionReport:
        if type(max_results) is not int or not 1 <= max_results <= 100:
            raise ValueError("Choose between 1 and 100 sources.")
        if mode not in {'research', 'news'}:
            raise ValueError('Choose research or news.')
        if mode == 'news':
            settings = NewsOptions.model_validate(news_options or {})
            if search_intent is not None:
                settings.search_intent = SearchIntent.model_validate(search_intent)
            return explore_news(self, topic, max_results, settings, progress, previous_news_urls)
        if progress:
            progress("Searching public sources", 0, 0)
        memory = research_memory or ResearchMemory(root_topic=topic)
        search_topic = context_query(topic, memory)
        self.search_intent = SearchIntent.model_validate(search_intent) if search_intent is not None else None
        if self.search_intent:
            # Resolve once, so report exports preserve the actual interpretation.
            if self.search_intent.focus.strip() != topic.strip():
                search_topic = self.search_intent.target(search_topic)
            self.search_intent.focus = search_topic
        self.research_topic = search_topic
        queries, search_results, candidate_count = self.discover(search_topic, source_focus, max_results, progress)
        query = queries[0]
        seen = {canonical_url(url) for url in memory.seen_urls}
        cached = {canonical_url(d.url): d for d in (previous_sources or []) if d.status in {'ok', 'thin_text'}}
        # New discoveries come first; readable parent sources can be reused.
        search_results.sort(key=lambda result: canonical_url(result.url) in seen)

        docs: List[SourceDoc] = []
        visited = set()
        budget = max_results + min(max(8, max_results), 20) if source_focus != 'all' else max_results
        linked_count = 0

        def matches(doc):
            return (doc.historical_source_type == source_focus and doc.status in {'ok', 'thin_text'} and doc.source_assessment.query_match is not False and doc.intent_match is not False and not doc.duplicate_of)

        def read_candidates(results, stage_limit):
            nonlocal linked_count
            queue = list(results)
            while queue and len(docs) < stage_limit:
                if source_focus != 'all' and sum(matches(d) for d in docs) >= max_results:
                    break
                result, parent = queue.pop(0)
                key = canonical_url(result.url)
                if not key or key in visited:
                    continue
                # Check revocation before every additional network operation.
                if progress:
                    progress(f"Reading source {len(docs)+1} (limit {budget})", len(docs), budget)
                visited.add(key)
                prior = cached.get(key)
                fetched = prior.model_copy(deep=True) if prior else self.fetch_text(result)
                fetched.seen_before = key in seen
                fetched.discovery_queries = list(result.discovery_queries)
                fetched.discovered_from = parent
                fetched.duplicate_of = overlapping_copy(fetched, docs)
                self.score_source(fetched, subject_query(search_topic))
                fetched.source_assessment = assess_source(fetched, search_topic, context=self.search_intent.context if self.search_intent else 'auto')
                fetched.historical_source_type = fetched.source_assessment.label
                fetched.historical_source_reasons = fetched.source_assessment.reasons + fetched.source_assessment.uncertainties
                apply_source_preference(fetched, source_focus)
                if self.search_intent:
                    match = match_intent(self.search_intent, search_topic, fetched.title, fetched.text or fetched.snippet)
                    fetched.intent_match = match['relevant']
                    fetched.relevance_reasons.append(match['reason'])
                    fetched.relevance_score = round(100 * match['coverage'], 2)
                    fetched.ranking_score = round(.8 * fetched.relevance_score + .2 * (fetched.ranking_score or 0), 2)
                    if not fetched.intent_match:
                        fetched.ranking_score *= .25
                docs.append(fetched)
                if fetched.resolved_url:
                    visited.add(canonical_url(fetched.resolved_url))
                if parent:
                    linked_count += 1
                if source_focus != 'all' and not parent:
                    # One hop only; linked content earns its own classification.
                    for link in fetched.original_links[:2]:
                        if canonical_url(link.get('url', '')) not in visited:
                            queue.insert(0, (SearchResult(title=link.get('title') or fetched.title,
                                                              url=link['url'], discovery_queries=result.discovery_queries), fetched.url))
                time.sleep(self.delay_seconds)
            return queue

        remaining = read_candidates([(r, '') for r in search_results], max_results)
        if source_focus != 'all' and sum(matches(d) for d in docs) < max_results:
            # At most two refinement searches; preserve the remaining initial
            # candidates and original links within the same global read budget.
            if len(docs) < budget:
                batches = []
                for extra_query in followup_search_plan(search_topic, source_focus, docs, context=self.search_intent.context if self.search_intent else 'auto'):
                    if progress:
                        progress('Searching again for better-supported matches', len(docs), budget)
                    extra_results = self.search(extra_query, max_results=min(20, budget))
                    queries.append(extra_query)
                    candidate_count += len(extra_results)
                    batches.append((extra_query, extra_results))
                    for doc in docs:
                        if any(canonical_url(hit.url) == canonical_url(doc.url) for hit in extra_results):
                            doc.discovery_queries = list(dict.fromkeys(doc.discovery_queries + [extra_query]))
                extra_candidates = select_candidates(batches, search_topic, source_focus, budget)
                read_candidates([pair for pair in remaining if pair[1]] + [(r, '') for r in extra_candidates] + [pair for pair in remaining if not pair[1]], budget)

        matching_count = sum(matches(d) for d in docs)
        valid_docs = [d for d in docs if d.status in {"ok", "thin_text"} and not d.duplicate_of
                      and d.intent_match is not False
                      and (source_focus == 'all' or matches(d))]

        themes = discover_themes(valid_docs)
        niche_signals = discover_niche_signals(valid_docs)
        mainstream_signals = discover_mainstream_signals(valid_docs)
        allusions = discover_allusions(valid_docs)
        # observations = generate_observations(valid_docs, topic)
        # analytical_findings = generate_analytical_findings(valid_docs, topic)
        observations = []
        analytical_findings = []
        cautions = build_cautions(docs)
        if self.search_intent:
            cautions.append(intent_note(self.search_intent, topic))
            cautions.append('Intent matching uses words and a small vocabulary of related terms. It does not establish meaning or verify claims. Candidates outside the chosen interpretation remain inspectable.')
        cautions.extend(dict.fromkeys(self.search_warnings))
        if any(canonical_url(d.url) in cached for d in docs):
            cautions.append("Previously read sources from the parent report were reused as saved snapshots; check the original for updates.")
        cautions.append("Source roles and confidence are explainable heuristics, not verified provenance or quality ratings. Classification uses the question and the available text excerpt; inspect creator, dates, and full context.")
        if source_focus != "all":
            cautions.append(f"Search emphasized {source_focus} sources. All selected candidates are retained for inspection and export; labels describe the material actually inspected. Mixed and uncertain sources stay available in All candidates.")
            cautions.append(f"Ran {len(queries)} searches; considered {candidate_count} hits before deduplication and read {len(docs)} candidates (limit {budget}), including {linked_count} linked originals. Found {matching_count} distinct {source_focus} matches of {max_results} requested. Overlapping copies remain in All candidates.")
            if matching_count < max_results:
                cautions.append("The bounded search found fewer matching sources than requested. Uncertain sources are available under All candidates; they were not relabeled to fill the count.")
            cautions.append("Themes and suggested directions use matching sources. Exports retain every candidate and its classification evidence.")

        markdown = render_markdown_report(
            topic=topic,
            query=query,
            docs=docs,
            themes=themes,
            niche_signals=niche_signals,
            mainstream_signals=mainstream_signals,
            allusions=allusions,
            observations=observations,
            analytical_findings=analytical_findings,
            cautions=cautions,
        )
        if source_focus != "all":
            markdown += "\n\n## Search audit\n\n" + "\n".join(f"- {q}" for q in queries)
        follow_ups = generate_follow_ups(topic, valid_docs, memory)
        markdown += trail_markdown(memory, follow_ups)

        return AllusionReport(
            topic=topic,
            generated_at=dt.datetime.now().isoformat(timespec="seconds"),
            query=query,
            sources=docs,
            themes=themes,
            niche_signals=niche_signals,
            mainstream_signals=mainstream_signals,
            allusions=allusions,
            observations=observations,
            analytical_findings=analytical_findings,
            cautions=cautions,
            markdown=markdown,
            source_focus=source_focus,
            search_audit={'requested': max_results, 'read': len(docs), 'read_limit': budget,
                          'matching_sources': matching_count, 'linked_originals': linked_count},
            search_queries=queries,
            search_candidate_count=candidate_count,
            follow_ups=follow_ups,
            research_memory=memory,
            search_intent=self.search_intent,
        )


def contains_term(text: str, term: str) -> bool:
    return re.search(r"(?<!\w)" + re.escape(term) + r"(?!\w)", text, re.I) is not None


# Keep subject words (including short terms like AI and pH), while ignoring
# conversational requests and generic research intent. Do not reuse the page
# keyword stoplist: it removes meaningful subjects such as privacy and content.
QUERY_FILLER = set("""
a an the and or of in on at to for from with without by as is are was were be
been being it its this that these those i me my we our you your they their
can could would should will do does did have has had how what when where why
which who about into than then also more most very really good great best
better useful interesting cool find finding show give tell help want need
please looking learn research study studies paper papers source sources
article articles evidence information info overview review reviews
underexplored emerging niche latest recent
""".split())


def relevance_tokens(text: str) -> set[str]:
    words = re.findall(r"[^\W_]+", text.lower())
    # A deliberately small plural normalization, avoiding short words like gas.
    return {
        word[:-3] + "y" if len(word) > 4 and word.endswith("ies")
        else word[:-1] if len(word) > 4 and word.endswith("s")
        and not word.endswith(("ss", "us", "is")) else word
        for word in words if word not in QUERY_FILLER
    }


def score_relevance(doc: SourceDoc, topic: str) -> None:
    terms = relevance_tokens(topic)
    if not terms:
        doc.relevance_score = 0.0
        doc.relevance_reasons = ["No specific subject terms found; try a more specific query."]
        return
    fields = [("title", doc.title, 0.5), ("snippet", doc.snippet, 0.15),
              ("source text", doc.text, 0.35)]
    score = 0.0
    matched = set()
    reasons = []
    for label, text, weight in fields:
        hits = terms & relevance_tokens(text)
        matched.update(hits)
        score += weight * len(hits) / len(terms)
        if hits:
            reasons.append(f"Query terms in {label}: {', '.join(sorted(hits))}.")
    missing = terms - matched
    if missing:
        reasons.append(f"Query terms not found: {', '.join(sorted(missing))}.")
    doc.relevance_score = round(100 * score, 2)
    doc.relevance_reasons = reasons


def source_rank(doc: SourceDoc) -> float:
    # Older archived sources do not have a query-aware ranking score.
    return doc.ranking_score if doc.ranking_score is not None else doc.niche_score


def detect_query_mode(topic: str) -> str:
    text = topic.lower()

    mode_terms = {
        "ai_technical": [
            "ai",
            "agent",
            "agents",
            "llm",
            "machine learning",
            "deep learning",
            "reinforcement",
            "neuroevolution",
            "artificial life",
            "open ended",
            "open-ended",
            "autonomous",
            "algorithm",
            "model",
            "neural",
        ],
        "software": [
            "github",
            "open source",
            "open-source",
            "framework",
            "library",
            "toolkit",
            "api",
            "developer",
            "repository",
            "code",
            "package",
        ],
        "psychology_social": [
            "psychology",
            "psychological",
            "behavior",
            "behaviour",
            "identity",
            "motivation",
            "personality",
            "cognition",
            "mental health",
            "social",
            "development",
            "longitudinal",
        ],
        "biomedical_neuroscience": [
            "eeg",
            "brain",
            "neuroscience",
            "clinical",
            "medical",
            "biomarker",
            "patient",
            "diagnosis",
            "pac",
            "cfc",
            "neural signal",
            "electrophysiology",
        ],
        "business_policy": [
            "startup",
            "market",
            "industry",
            "policy",
            "regulation",
            "economics",
            "finance",
            "adoption",
            "risk",
            "governance",
        ],
    }

    scores = {
        mode: sum(1 for term in terms if contains_term(text, term))
        for mode, terms in mode_terms.items()
    }

    best_mode, best_score = max(scores.items(), key=lambda item: item[1])

    return best_mode if best_score > 0 else "general"


def expand_query(topic: str) -> str:
    topic = topic.strip()
    mode = detect_query_mode(topic)

    expansions = {
        "ai_technical": "research implementation",
        "software": "documentation implementation",
        "psychology_social": "empirical research",
        "biomedical_neuroscience": "research evidence",
        "business_policy": "research analysis",
        "general": "research",
    }

    if any(contains_term(topic, term) for term in
           ("research", "study", "studies", "paper", "papers", "review", "documentation")):
        return topic
    return f"{topic} {expansions.get(mode, expansions['general'])}"


def domain_of(url: str) -> str:
    return urlparse(url).netloc.lower().replace("www.", "")


def looks_binary(raw: bytes) -> bool:
    sample = raw[:2048]
    if not sample:
        return False
    if b"\x00" in sample:
        return True
    text_chars = bytearray({7, 8, 9, 10, 12, 13, 27} | set(range(32, 127)))
    non_text = sample.translate(None, text_chars)
    return len(non_text) / max(1, len(sample)) > 0.35


def clean_text(text: str) -> str:
    # Paragraph boundaries distinguish source headings from incidental mentions
    # and allow bibliography exclusion and verifiable evidence offsets.
    text = text.replace('\r\n', '\n').replace('\r', '\n')
    text = re.sub(r"[^\S\n]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"([\w\)])([A-Z][a-z])", r"\1 \2", text)
    return text.strip()


def tokenize(text: str) -> List[str]:
    words = re.findall(r"[a-zA-Z][a-zA-Z\-]{2,}", text.lower())
    return [w for w in words if w not in STOPWORDS and len(w) < 32]


def top_keywords(text: str, limit: int = 10) -> List[str]:
    counts = Counter(tokenize(text))
    return [word for word, _ in counts.most_common(limit)]


def discover_themes(docs: List[SourceDoc], limit: int = 8) -> List[str]:
    combined = " ".join(doc.text for doc in docs)
    keywords = top_keywords(combined, limit=limit)
    return [f"Repeated signal around `{kw}`." for kw in keywords] or [
        "No repeated themes detected."
    ]


def discover_niche_signals(docs: List[SourceDoc], limit: int = 7) -> List[str]:
    ranked = sorted(docs, key=source_rank, reverse=True)
    signals = []
    for doc in ranked[:limit]:
        if source_rank(doc) <= 0:
            continue
        reasons = doc.relevance_reasons or doc.niche_reasons
        reason = reasons[0] if reasons else "Possible research source."
        signals.append(f"{doc.title} — research rank {source_rank(doc):.0f}/100. {reason}")
    return signals or ["No strong niche sources found. Try a more specific query."]


def discover_mainstream_signals(docs: List[SourceDoc], limit: int = 5) -> List[str]:
    ranked = sorted(docs, key=lambda d: d.mainstream_score, reverse=True)
    signals = []
    for doc in ranked[:limit]:
        if doc.mainstream_score <= 0:
            continue
        signals.append(
            f"{doc.title} — mainstream score {doc.mainstream_score:.0f}/100."
        )
    return signals or ["No obvious mainstream baseline sources detected."]


def discover_allusions(docs: List[SourceDoc], limit: int = 6):

    combined_keywords = []

    for doc in docs:
        combined_keywords.extend(
            [kw for kw in doc.keywords[:10] if kw not in IGNORED_ALLUSION_TERMS]
        )

    counts = Counter(combined_keywords)

    pairs = []

    for a, count_a in counts.most_common(20):
        for b, count_b in counts.most_common(20):

            if a >= b:
                continue

            if a in b or b in a:
                continue

            if a in IGNORED_ALLUSION_TERMS or b in IGNORED_ALLUSION_TERMS:
                continue

            pairs.append(
                (
                    count_a + count_b,
                    a,
                    b,
                )
            )

    pairs = sorted(pairs, reverse=True)[:limit]

    if not pairs:
        return ["No clear hidden connections detected yet. Try a narrower topic."]

    return [
        f"`{a}` repeatedly appears near `{b}`; "
        "this may be a useful connection to investigate."
        for _, a, b in pairs
    ]


def source_mentions(doc: SourceDoc, terms: Iterable[str]) -> bool:
    text = f"{doc.title or ''} {doc.snippet or ''} {doc.text or ''}".lower()
    return any(term.lower() in text for term in terms)


def evidence_titles(
    docs: List[SourceDoc], terms: Iterable[str], limit: int = 4
) -> List[str]:
    matches = [doc.title for doc in docs if source_mentions(doc, terms)]
    return matches[:limit]


# Observation Engine
#
# Converts source clusters into analyst-style observations.
# Observations must be evidence-backed and derived from
# fetched sources rather than generated speculation.


def generate_observations(
    docs: List[SourceDoc], topic: str, limit: int = 6
) -> List[Observation]:
    """
    Observation Engine v1.

    This turns search results into analyst-style observations by comparing
    source clusters instead of only reporting keywords.

    It is deliberately extractive:
    every observation must be backed by titles from the fetched sources.
    """
    if not docs:
        return [
            Observation(
                title="No usable source cluster found",
                insight="Allusion did not collect enough readable public sources to infer a pattern.",
                evidence=[],
                confidence=0.15,
                category="caution",
            )
        ]

    clusters = {
        "LLM-agent coordination": [
            "llm",
            "large language",
            "language model",
            "agentverse",
            "agentscope",
        ],
        "reinforcement learning": [
            "reinforcement",
            "rl",
            "policy",
            "reward",
            "multi-agent reinforcement",
        ],
        "simulation environments": [
            "simulation",
            "simulator",
            "environment",
            "benchmark",
            "scenario",
        ],
        "open-source tooling": [
            "github",
            "repository",
            "open-source",
            "install",
            "stars",
            "forks",
        ],
        "research surveys": ["survey", "review", "progress and challenges", "taxonomy"],
        "early-stage prototypes": [
            "prototype",
            "demo",
            "alpha",
            "beta",
            "experimental",
            "workshop",
            "preprint",
        ],
        "privacy/local-first": ["privacy", "local", "offline", "on-device", "private"],
        "neural/evolutionary methods": [
            "neuroevolution",
            "evolution",
            "genetic",
            "neural",
            "darwinian",
        ],
        "EEG/signal processing": [
            "eeg",
            "cross-frequency",
            "phase amplitude",
            "comodulogram",
            "pac",
            "cfc",
        ],
    }

    cluster_hits: dict[str, List[SourceDoc]] = {}
    for name, terms in clusters.items():
        hits = [doc for doc in docs if source_mentions(doc, terms)]
        if hits:
            cluster_hits[name] = hits

    observations: List[Observation] = []

    if cluster_hits:
        dominant_name, dominant_docs = max(
            cluster_hits.items(), key=lambda item: len(item[1])
        )
        confidence = min(0.95, 0.45 + len(dominant_docs) / max(1, len(docs)))
        observations.append(
            Observation(
                title=f"{dominant_name} appears to be the strongest signal",
                insight=(
                    f"Across the collected sources, `{dominant_name}` appears more often than the other detected clusters. "
                    "Treat this as the current center of gravity for the search topic."
                ),
                evidence=[d.title for d in dominant_docs[:4]],
                confidence=round(confidence, 2),
                category="dominant-pattern",
            )
        )

    llm_count = len(cluster_hits.get("LLM-agent coordination", []))
    rl_count = len(cluster_hits.get("reinforcement learning", []))
    sim_count = len(cluster_hits.get("simulation environments", []))
    open_count = len(cluster_hits.get("open-source tooling", []))

    if llm_count >= 3 and rl_count <= 1:
        observations.append(
            Observation(
                title="Possible gap: LLM agents dominate while RL appears sparse",
                insight=(
                    "The source set leans toward LLM-based agent frameworks, while reinforcement-learning-specific work appears less represented. "
                    "That gap may be worth investigating if the goal is to build adaptive agents or NPC-like systems."
                ),
                evidence=evidence_titles(
                    docs, ["llm", "large language", "agentverse", "agentscope"], limit=4
                ),
                confidence=0.72,
                category="opportunity",
            )
        )

    if sim_count >= 3 and open_count >= 3:
        observations.append(
            Observation(
                title="Open-source simulation infrastructure is a strong entry point",
                insight=(
                    "Multiple sources connect simulation environments with inspectable repositories or tooling. "
                    "This suggests the topic has enough public infrastructure to support prototypes, comparisons, and follow-up experiments."
                ),
                evidence=evidence_titles(
                    docs, ["github", "simulation", "simulator", "environment"], limit=4
                ),
                confidence=0.78,
                category="build-opportunity",
            )
        )

    if "research surveys" in cluster_hits:
        observations.append(
            Observation(
                title="Survey papers can anchor the research map",
                insight=(
                    "At least one survey or review-style source appeared. Use it as the backbone for building a cleaner taxonomy of the field."
                ),
                evidence=[d.title for d in cluster_hits["research surveys"][:4]],
                confidence=0.67,
                category="research-strategy",
            )
        )

    if "early-stage prototypes" in cluster_hits:
        observations.append(
            Observation(
                title="Early-stage work is present",
                insight=(
                    "The search surfaced prototype, demo, preprint, or experimental language. "
                    "That usually means the area is still moving and may contain niche opportunities."
                ),
                evidence=[d.title for d in cluster_hits["early-stage prototypes"][:4]],
                confidence=0.64,
                category="niche-signal",
            )
        )

    niche_docs = [d for d in docs if d.niche_score >= 70 and d.mainstream_score <= 15]
    if len(niche_docs) >= 2:
        observations.append(
            Observation(
                title="High-niche sources outweigh mainstream coverage",
                insight=(
                    "Several sources scored high for niche/research value while showing low mainstream baseline scores. "
                    "This is usually where Allusion is most useful: the topic is visible to builders and researchers before it is broadly popular."
                ),
                evidence=[
                    d.title
                    for d in sorted(
                        niche_docs, key=lambda x: x.niche_score, reverse=True
                    )[:4]
                ],
                confidence=0.8,
                category="niche-opportunity",
            )
        )

    if not observations:
        top = sorted(docs, key=lambda d: d.niche_score, reverse=True)[:3]
        observations.append(
            Observation(
                title="No strong cross-source pattern detected yet",
                insight=(
                    "The sources were readable, but Allusion did not find a confident repeated pattern. "
                    "Try a narrower query or add domain terms like `github`, `arxiv`, `framework`, or `benchmark`."
                ),
                evidence=[d.title for d in top],
                confidence=0.35,
                category="caution",
            )
        )

    priority = {
        "opportunity": 0,
        "build-opportunity": 1,
        "niche-opportunity": 2,
        "dominant-pattern": 3,
        "research-strategy": 4,
        "niche-signal": 5,
        "caution": 9,
    }
    observations = sorted(
        observations, key=lambda obs: (priority.get(obs.category, 8), -obs.confidence)
    )

    return observations[:limit]


# Domain routing system.
#
# Attempts to classify the topic into a known analytical
# domain so findings can be tailored to the source material.
#
# Current domains:
# - eeg
# - rl_evolution
# - multi_agent
# - general (fallback when no strong domain signals are detected)


def detect_topic_domain(topic: str, docs: List[SourceDoc]) -> str:
    text = " ".join(
        [topic] + [f"{d.title or ''} {d.snippet or ''} {d.text or ''}" for d in docs]
    ).lower()

    domain_terms = {
        "eeg": [
            "eeg",
            "brain",
            "neural",
            "electrophysiological",
            "pac",
            "cfc",
            "phase-amplitude",
            "cross-frequency",
        ],
        "rl_evolution": [
            "reinforcement",
            "reward",
            "policy",
            "evolution",
            "evolutionary",
            "open-ended",
            "neuroevolution",
            "self-evolving",
        ],
        "multi_agent": [
            "multi-agent",
            "agents",
            "autonomous agents",
            "llm agents",
            "agentic",
        ],
    }

    scores = {
        domain: sum(1 for term in terms if term in text)
        for domain, terms in domain_terms.items()
    }

    best_domain, best_score = max(scores.items(), key=lambda item: item[1])

    return best_domain if best_score > 0 else "general"


# Analytical Findings Engine
#
# Produces higher-level synthesis from retrieved sources.
# Unlike observations, findings attempt to identify
# implications, opportunities, and recurring research
# directions within a specific domain.


def generate_analytical_findings(
    docs: List[SourceDoc], topic: str
) -> List[AnalyticalFinding]:
    domain = detect_topic_domain(topic, docs)
    combined = " ".join(
        f"{d.title or ''} {d.snippet or ''} {d.text or ''}" for d in docs
    ).lower()

    def evidence_for(terms: List[str], limit: int = 4) -> List[str]:
        results = []
        for doc in docs:
            text = f"{doc.title or ''} {doc.snippet or ''} {doc.text or ''}".lower()
            if any(term in text for term in terms):
                results.append(doc.title)
        return results[:limit]

    findings: List[AnalyticalFinding] = []

    if domain == "eeg":
        findings.append(
            AnalyticalFinding(
                title="PAC/CFC is behaving like a feature-representation layer",
                finding="The sources repeatedly connect EEG, PAC/CFC, features, classification, and models.",
                implication="Your strongest pipeline framing is not just CFC visualization, but EEG decoding using CFC-derived heatmap features.",
                evidence=evidence_for(
                    [
                        "eeg",
                        "pac",
                        "cfc",
                        "phase-amplitude",
                        "classification",
                        "features",
                    ]
                ),
                confidence=0.84,
            )
        )

        findings.append(
            AnalyticalFinding(
                title="Statistical validation should be part of the pipeline",
                finding="PAC/CFC papers frequently discuss significance, inference, modulation index reliability, or statistical control.",
                implication="Add surrogate testing, significance masking, or confidence scoring before sending heatmaps into ML.",
                evidence=evidence_for(
                    [
                        "statistical",
                        "significance",
                        "inference",
                        "modulation index",
                        "surrogate",
                    ]
                ),
                confidence=0.78,
            )
        )

    elif domain == "rl_evolution":
        findings.append(
            AnalyticalFinding(
                title="The field is moving from trained agents toward self-evolving agents",
                finding="The source set repeatedly connects open-ended learning, evolution, self-improvement, autonomous agents, and research systems.",
                implication="The highest-upside direction is not just RL training, but agents that modify strategies, tools, or behaviors over time.",
                evidence=evidence_for(
                    [
                        "open-ended",
                        "evolution",
                        "self-evolving",
                        "self-improving",
                        "autonomous",
                    ]
                ),
                confidence=0.86,
            )
        )

        findings.append(
            AnalyticalFinding(
                title="Classical RL is not the center of gravity",
                finding="The results emphasize open-ended discovery, evolutionary systems, and autonomous agent research more than PPO/Q-learning-style methods.",
                implication="Search and build around open-ended evolution, agent self-improvement, and artificial life rather than only reward optimization.",
                evidence=evidence_for(
                    [
                        "evolution",
                        "open-ended",
                        "autonomous",
                        "multi-agent",
                        "discovery",
                    ]
                ),
                confidence=0.79,
            )
        )

    elif domain == "multi_agent":
        findings.append(
            AnalyticalFinding(
                title="Multi-agent work is clustering around coordination frameworks",
                finding="The source set repeatedly connects agents, frameworks, simulation, tools, and autonomous workflows.",
                implication="A strong project angle is comparing how different frameworks support memory, planning, coordination, and environment feedback.",
                evidence=evidence_for(
                    [
                        "multi-agent",
                        "framework",
                        "coordination",
                        "simulation",
                        "autonomous",
                    ]
                ),
                confidence=0.78,
            )
        )

    else:
        findings.append(
            AnalyticalFinding(
                title="No confident domain-specific synthesis detected",
                finding="Allusion found sources, but the topic did not match a known analytical domain strongly enough.",
                implication="Use a more specific query with method + domain + task.",
                evidence=[doc.title for doc in docs[:3]],
                confidence=0.35,
            )
        )

    return findings


def build_cautions(docs: List[SourceDoc]) -> List[str]:
    cautions = []
    failed = [d for d in docs if d.status == "fetch_failed"]
    parsed = [d for d in docs if d.status == "parse_failed"]
    skipped = [d for d in docs if d.status == "skipped"]

    if failed:
        cautions.append(f"{len(failed)} source(s) could not be fetched.")
    if parsed:
        cautions.append(f"{len(parsed)} source(s) could not be parsed safely.")
    if skipped:
        cautions.append(
            f"{len(skipped)} source(s) were skipped; see their source entries for reasons."
        )
    if len([d for d in docs if d.status in {"ok", "thin_text"}]) < 4:
        cautions.append(
            "Small usable source set; conclusions should be treated as exploratory."
        )

    cautions.append(
        "This agent only analyzes public pages and should not be treated as authoritative research."
    )
    return cautions


# Report Renderer
#
# Converts structured Allusion output into a human-readable
# research brief suitable for archiving or sharing.


def render_markdown_report(
    topic: str,
    query: str,
    docs: List[SourceDoc],
    themes: List[str],
    niche_signals: List[str],
    mainstream_signals: List[str],
    allusions: List[str],
    observations: List[Observation],
    analytical_findings: List[AnalyticalFinding],
    cautions: List[str],
) -> str:
    generated = dt.datetime.now().strftime("%Y-%m-%d %H:%M")

    lines = [
        f"# Allusion Report: {topic}",
        "",
        f"Generated: {generated}",
        "",
        "## Search Frame",
        "",
        f"Query used: `{query}`",
        "",
        "**Research Note:**",
        "",
        "Allusion generates exploratory observations from public sources.",
        "Verify findings against the linked sources before relying on them.",
        "",
    ]

    # lines += [
    #     "## Analytical Findings",
    #     "",
    # ]

    # for finding in analytical_findings:
    #     lines += [
    #         f"### {finding.title}",
    #         f"- Confidence: {finding.confidence:.2f}",
    #         f"- Finding: {finding.finding}",
    #         f"- Implication: {finding.implication}",
    #     ]

    #     if finding.evidence:
    #         lines.append("- Evidence:")
    #         for item in finding.evidence:
    #             lines.append(f"  - {item}")

    #     lines.append("")

    lines += [
        "## Observations",
        "",
    ]

    for obs in observations:
        lines += [
            f"### {obs.title}",
            f"- Category: {obs.category}",
            f"- Confidence: {obs.confidence:.2f}",
            f"- Insight: {obs.insight}",
        ]

        if obs.evidence:
            lines.append("- Evidence:")
            for item in obs.evidence:
                lines.append(f"  - {item}")

        lines.append("")

    lines += [
        "## What Looks Niche",
        "",
    ]

    for signal in niche_signals:
        lines.append(f"- {signal}")

    lines += [
        "",
        "## Mainstream Baseline",
        "",
    ]

    for signal in mainstream_signals:
        lines.append(f"- {signal}")

    lines += [
        "",
        "## Allusions in the Machine",
        "",
    ]

    for item in allusions:
        lines.append(f"- {item}")

    lines += [
        "",
        "## Repeated Themes",
        "",
    ]

    for theme in themes:
        lines.append(f"- {theme}")

    lines += [
        "",
        "## Ranked Sources",
        "",
    ]

    ranked_docs = sorted(docs, key=source_rank, reverse=True)

    for i, doc in enumerate(ranked_docs, start=1):
        lines += [
            f"### {i}. {doc.title}",
            f"- URL: {doc.url}",
            f"- Domain: {doc.domain}",
            f"- Status: {doc.status}",
            f"- Source role (tentative): {doc.historical_source_type}",
            f"- Classification confidence: {doc.source_assessment.confidence} (heuristic)",
            f"- Classification question: {doc.source_assessment.question}",
            f"- Material kind: {doc.source_assessment.material_kind}",
            f"- Classification evidence: {' '.join(doc.historical_source_reasons)}",
            *[f"- Evidence ({e.field}, characters {e.start}–{e.end}): {e.quote}" for e in doc.source_assessment.evidence],
            f"- Linked from: {doc.discovered_from or 'Search result'}",
            f"- Overlapping copy of: {doc.duplicate_of or 'No overlapping copy detected'}",
            f"- Source metadata (publisher supplied): {json.dumps(doc.source_metadata, ensure_ascii=False) if doc.source_metadata else 'Not supplied'}",
            f"- Discovered by: {'; '.join(doc.discovery_queries) or 'General search'}",
            f"- Research rank: {source_rank(doc):.0f}/100 (heuristic)",
            f"- Query relevance: {doc.relevance_score:.0f}/100 (term matching)",
            f"- Niche score: {doc.niche_score:.0f}/100",
            f"- Mainstream score: {doc.mainstream_score:.0f}/100",
            f"- Keywords: {', '.join(doc.keywords[:8]) if doc.keywords else 'none'}",
            f"- Query match: {' '.join(doc.relevance_reasons) or 'Not evaluated.'}",
            f"- Discovery signals: {' '.join(doc.niche_reasons) or 'No reason generated.'}",
            "",
        ]

    lines += [
        "## Cautions",
        "",
    ]

    for caution in cautions:
        lines.append(f"- {caution}")

    lines += [
        "",
        "## Privacy Note",
        "",
        "Allusion used only the topic provided by the user and public webpages. "
        "It did not access private accounts, emails, files, contacts, calendars, or content behind logins.",
        "",
    ]

    return "\n".join(lines)


def save_report(report: AllusionReport, topic: str) -> Path:
    archive = ARCHIVE
    archive.mkdir(parents=True, exist_ok=True)

    slug = re.sub(r"[^a-zA-Z0-9]+", "-", topic.lower()).strip("-")[:60] or "report"
    timestamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S-%f")

    run_dir = archive / f"{timestamp}-{slug}"
    run_dir.mkdir(exist_ok=True)

    markdown_path = run_dir / "report.md"
    json_path = run_dir / "data.json"

    markdown_path.write_text(report.markdown, encoding="utf-8")
    json_path.write_text(
        json.dumps(report.model_dump(), indent=2, ensure_ascii=False), encoding="utf-8"
    )

    return markdown_path


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Allusion v2: privacy-friendly public-web exploration agent."
    )
    parser.add_argument("topic", help="Topic to investigate.")
    parser.add_argument("--max-results", type=int, default=10)
    parser.add_argument("--delay", type=float, default=0.75)
    parser.add_argument("--source-focus", choices=['all', 'primary', 'secondary'], default='all')
    parser.add_argument(
        "--include-social",
        action="store_true",
        help="Allow social/video domains in search results.",
    )
    parser.add_argument(
        "--verbose", action="store_true", help="Print search/fetch progress."
    )
    args = parser.parse_args()

    agent = AllusionAgent(
        delay_seconds=args.delay,
        include_social=args.include_social,
        verbose=args.verbose,
    )
    report = agent.explore(args.topic, max_results=args.max_results, source_focus=args.source_focus)
    path = save_report(report, args.topic)

    print(report.markdown)
    print(f"\nSaved report to: {path}")


if __name__ == "__main__":
    main()
