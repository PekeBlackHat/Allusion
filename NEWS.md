# Allusion Dispatches

Choose **Dispatches** beside Research. Enter a specific topic, choose a date
window, and optionally add a location, preferred/excluded publication domains,
or up to three public RSS/Atom feeds.

Below the question, choose **Follow the words** to keep literal vocabulary
across contexts (including figurative uses), or **Follow the subject** to search
for a described meaning. Edit the interpretation directly: for example, a
question titled “Crusades in the media” can follow the word `crusade`, while a
separate subject search can follow `medieval Crusades film depictions`.
Double quotes preserve exact phrases in word mode; unquoted words also match
simple plurals. Subject mode uses the description plus a small, explainable
vocabulary of related terms. It does not automatically disambiguate every topic.
Both approaches are available in Research too, alongside primary/secondary
source preferences. Saved topics and report exports preserve the interpretation.
Changing relevance never bypasses date or corroboration checks.

The report opens on **Evidence checked**. **All stories** shows dated, relevant
discoveries; **All candidates** retains everything inspected. Expand a story's
evidence to compare its quoted excerpt with supporting passages and original
URLs. HTML, Markdown, JSON, CSV, and print exports preserve the news context.

**Keep this topic** saves its settings. Click it on your dispatch desk to refresh.
Opening an edition records its story URLs as read; the next refresh marks unseen
URLs as new. Saved reports remain snapshots. Imported reports never change read
markers. Refresh is manual, with no background monitoring or notifications.
Each recipient can keep 20 topics and 2,000 seen URLs per topic. Removing a topic
does not delete its saved reports.

## Meaning of the badge

The badge applies **only to the displayed excerpt**, not the whole article.
Allusion retrieves article text and seeks an overlapping passage from a different
publisher. It checks matching numbers, basic negation, and qualifying language.
It follows linked source documents and searches for corroborating material for
up to three leading stories. Supporting passages and their URLs are preserved.

This is a conservative text-matching aid, **not independent fact-checking or a
truth guarantee**. It cannot establish publisher independence, authenticate
documents, interpret every claim, or comprehensively resolve contradictions.
Shared errors and misleading context remain possible. Supporting research may
be older than the news. Review the passages and their full context.

Opinion and press-release leads, unavailable article text, duplicate copies,
and unsupported excerpts cannot enter Evidence checked. Allusion never awards
badges merely to fill an empty feed. Genre labels are tentative, not credibility
ratings. Cards quote sources rather than generating factual summaries.

## Search and date behavior

- DDGS news search and optional RSS/Atom feeds supply candidates. Historical
  primary/secondary query expansions are not applied to news.
- Publication dates take precedence over modification dates. The UI identifies
  publisher, feed, and search metadata. Unknown, future, and out-of-range
  publication dates remain in All candidates, outside the dated story feed.
- Date windows use UTC; custom end dates include that day, bounded by now.
  Event dates are not inferred from publication dates.
- Query overlap leads ranking; preferred publications receive a small boost.
  Domain diversity is encouraged and similar coverage is grouped. These
  English-oriented lexical heuristics can miss synonyms and paraphrases.
- A run reads up to `min(requested sources + 8, 48)` article candidates and
  at most eight additional evidence documents. Missing coverage, unavailable
  pages, or bounded reading can leave no supported stories.
- Feed and document downloads use the existing public-network safeguards,
  redirect checks, size limits, and timeouts. No login or paywall bypass occurs.
  Retrieved article text may be only a partial extraction.

## Validation — October 23, 2026

Regression tests cover dates, RSS/Atom parsing, unsafe feeds, missing text,
duplicate coverage, numeric and negation mismatches, evidence integrity,
saved-topic persistence, read markers, and recipient isolation. Browser checks
cover desktop/mobile layouts, custom dates, evidence views, and saved-topic
refresh. Browser screenshots use explicitly marked UI fixtures.

The final live audit requested five results per query in a 30-day window:

| Query | Dated relevant stories | Supported excerpts |
| --- | ---: | ---: |
| seaweed cattle methane | 0 | 0 |
| medieval manuscript discovery | 0 | 0 |
| sodium ion battery recycling | 3 | 0 |

This run did **not** establish corroboration for any live story. The release
provides a discovery and evidence-inspection workflow; describing it as a
verified-news service would overstate the results. Search results vary between
runs, and this small sample is not an accuracy benchmark.

Run the opt-in public-web audit with
`.venv\Scripts\python.exe tests/live_news_check.py`.
It writes `.allusion/news-live-final.json` outside the research library.

Saved topics and seen URLs live in `.allusion/news.sqlite3`, excluded from app
packages. Shared recipients can access only their own topics. Existing
owner-visible submitted research history still applies.
