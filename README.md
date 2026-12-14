# Allusion

**Allusion** is a research scout for discovering emerging ideas, hidden patterns, and underexplored opportunities across the public web.

Instead of answering questions directly, Allusion explores a topic, gathers public sources, detects recurring signals, and builds a structured research map that helps users investigate a field more efficiently.

---

## Why Allusion?

Most search tools answer:

> What exists?

Allusion attempts to answer:

> What is worth investigating?

Its goal is to help researchers, engineers, students, founders, and curious builders discover promising directions before they become mainstream.

---

## Features

* Public web exploration
* Text extraction from public PDF papers and reports
* Source discovery and ranking
* Query-aware ranking with visible term-match explanations across subjects
* Niche signal detection
* Research observations
* Repeated theme extraction
* Emerging topic discovery
* Markdown research reports
* Privacy-first design

---

## Quick Start

### Requirements

* Python 3.11.5+
* Internet connection

### Installation

```bash
git clone https://github.com/PekeBlackHat/Allusion.git

cd Allusion

pip install -r requirements.txt
```

### Launch the Web Interface

For Windows or Mac setup, extract `dist/Allusion-Windows-Mac.zip` and double-click
**Start Allusion.cmd** (Windows) or **Start Allusion.command** (Mac). It creates a local `.venv`, installs only the research
dependencies, and opens the browser. If Python is missing, it offers a Windows
Package Manager installation with a local confirmation. On Mac, it directs you
to Python's official installer if Python is missing. See [SETUP.md](SETUP.md).
The **Setup & share** menu also downloads this bundle from a running local app.
Build a fresh bundle with `python build_package.py` after rebuilding the HTML.

The three feature cards now include custom medieval botanical, celestial, and
journal illustrations. Artwork is embedded so shared HTML files do not depend
on an asset server. The prompt keeps its visible label without placeholder copy.

### Revocable shared research

Run `python access_control.py init`, privately retain the owner key, and start
`python server.py --shared`. Open `/admin` to create recipient keys, revoke
individual keys, or pause/restore all recipient access. Each recipient sees only
their own reports and jobs; existing local archives remain private. State persists
in `.allusion/access.json`, which is excluded from Git and from the setup ZIP.

To use those controls remotely, deploy the service behind an HTTPS reverse proxy
with `--shared --public-url` set to its actual public origin. No hosting or domain
is provisioned automatically. Share the hosted URL and keys for revocable access;
share the Windows/Mac ZIP only for independent installations. Revocation cannot undo
downloads or disable independent local copies. See [SETUP.md](SETUP.md) for details.

### Manual launch

The new HTML interface has a multiline prompt composer, a tree illustration,
an archive browser, and report exports. Run:

```bash
python server.py
```

Open **http://127.0.0.1:8765**. Enter submits the question; Shift+Enter inserts a
new line. A running search reports its source-fetch progress and can be resumed
after refreshing the page in the same tab. Previous reports appear in the library.

The tree artwork is inspired by medieval illuminated manuscripts, using olive
leaves, ivory branches, and gilded roots. To edit the HTML interface, change
`web/Allusion.template.html`, then run `python build_html.py` to rebuild the
self-contained `Allusion.html` with its embedded artwork. No frontend packages or
external fonts are required.

### Share and export

* **Save HTML app** downloads a self-contained copy of `Allusion.html`, including
  its illustration, styles, and scripts. It does not embed your research history.
* Double-click the HTML file to use the offline report reader. **Open a saved
  report** accepts Allusion JSON exports locally, without uploading them.
* **Export report** offers standalone HTML, Markdown, JSON, and a sources CSV.
  **Print / Save PDF** opens your browser's print dialog; choose Save as PDF there.
* Shared HTML reports are readable without Allusion or Python. Use JSON when the
  recipient wants to reopen a report inside the application. Imported reports
  remain available for the current page session; retain the JSON file for later.

An HTML file alone cannot run the Python web-search and PDF-extraction engine.
For live research, the recipient needs this project, its Python dependencies,
and `python server.py`. The server binds to your own computer only. This is a
local application, not a public hosted link; public hosting would need a separate
deployment with authentication and resource limits. Opening the HTML from other
static hosting sites enables the offline reader, not live research.

### Original Streamlit Interface

The previous interface remains available:

```bash
python -m streamlit run app.py
```

---

## Example Query

```text
underexplored AI agent architectures
```

Allusion explores public sources and produces:

* Ranked Sources
* Research Observations
* What Looks Niche
* Repeated Themes
* Source Keywords
* Research Leads

---

## Research Workflow

Sources are ranked against the original query, rather than the expanded search
string. Subject-term coverage in the title (50%), search snippet (15%), and
extracted text (35%) determines relevance. Conversational filler is ignored;
repeating a keyword does not increase relevance. Discovery/research indicators
provide a secondary adjustment, and software-specific bonuses apply only to
technical queries. A source with no matching subject terms receives zero rank.

The interface and Markdown reports show research rank, query relevance, and
matched/missing terms. These scores are transparent heuristics, not measures of
scientific quality or confidence. Matching is lexical with basic plural handling;
it does not yet understand synonyms or paraphrases. Search expansion is kept short
and preserves queries that already explicitly ask for research or documentation.

```text
Query
↓
Search
↓
Extract
↓
Score
↓
Observe
↓
Rank
↓
Report
```

---

## Example Research Questions

### Technology

```text
future of autonomous systems
```

```text
underexplored technologies with growing adoption
```

### Innovation & Trends

```text
emerging ideas gaining traction across industries
```

```text
early signals of technological change
```

### Science & Research

```text
unresolved scientific questions with active research
```

```text
competing explanations for a complex phenomenon
```

### Business & Society

```text
industries likely to be transformed by emerging technologies
```

```text
shifts in consumer behavior and market trends
```

### Project Discovery

```text
interesting open source projects solving real-world problems
```

```text
underexplored opportunities for builders and researchers
```

### Personal Interests & Projects

```text
underexplored approaches to a personal project
```

```text
emerging ideas and techniques within a topic of interest
```

### General Exploration

```text
hidden patterns across public sources on a given topic
```

```text
what researchers, developers, and communities are discussing before it becomes mainstream
```

---

### Trend Exploration

```text
emerging trends in renewable energy storage
```

```text
niche communities driving new consumer technologies
```

---


## What Makes Allusion Different?

Allusion is designed to prioritize:

* Research papers
* Open-source repositories
* Technical reports
* Academic sources
* Emerging projects
* High-signal domains

Rather than simply summarizing information, it attempts to surface useful sources, recurring themes, and potential research directions.

---

## Follow your research further

The HTML interface uses an illuminated initial, subtle ink grain, and numbered
folio cards. **Your tree & library** holds one medieval tree across all subjects.
It starts bare and gains one leaf per completed, saved report, including follow-ups.
Existing saved reports count automatically; imports and unfinished jobs do not.
Each painted leaf opens its report, and the newest leaf has a gilded highlight.
The bare ivory-and-gold tree and olive leaf artwork match the original Allusion
emblem; see [the saved artwork and prompts](assets/research-tree-artwork.md). The canopy shows the
latest 120 leaves; the total and the library below include all saved reports.
As the library grows, the painted tree quietly reveals new finishes. Only the
earned finish is shown, with no progress bar or next-tier hints. Upgrades preserve
the full canopy and every report; the finish is restored from the account's saved count.
Growth is restored from the archive on reload. Shared hosting scopes it to the
recipient's account; local mode uses that installation's library. Reports retain
an **Earlier questions** path instead of a separate tree. Small mandrake and
hound illustrations take their subject matter from the user's bestiary reference;
see [artwork and generation prompts](assets/manuscript-marginalia.md).
Fonts, illustrations, and styles are embedded in the shared HTML.

New HTML reports suggest up to three questions drawn from exact passages in
readable, relevant sources. Open **What sparked this?** to inspect each citation,
then choose **Explore this direction**. Suggestions use local phrase extraction
across subjects, without an API key or a fixed list of research topics. They are
questions to investigate, not generated answers or verified disagreements.
Sparse or inaccessible sources may produce fewer suggestions.

The composer continues the open saved report by default. Add optional interests
for that exploration, or use **Start fresh** / **New exploration** to reset its
context. Each branch saves its original question, recent trail, interests, and
previously read URLs. Click an earlier question to branch from there. Readable
parent sources can be reused as saved snapshots and are labeled as seen earlier.
Memory retains the latest 12 ancestor questions and up to 200 source URLs.

Under a source, open **Read & investigate**, select 20–600 characters, and choose
**Investigate this**. The server checks the passage against the saved source and
keeps its attribution in the new report. Shared users can continue only reports
they own; interests and trails do not transfer between users or fresh explorations.

HTML, Markdown, and JSON exports include follow-up evidence and trail context.
Saved server reports can be resumed after restarting Allusion. Imported JSON
files remain local, read-only reports; they are not uploaded to create a trail.
Older reports still open, but new suggestions appear on newly generated reports.

## Cloud owner dashboard and historical research

The shared-service owner dashboard at `/admin` shows submitted research by
recipient, question, time, source preference, run status, and report. It supports
temporary block/restore, permanent key revocation, and pause/restore for everyone.
Recipients see a notice explaining owner visibility. Imported files and device
history are not collected.

Choose **Seek primary sources** or **Seek secondary sources** in the composer.
There is no strict mode. The result filter separates primary material, secondary
interpretation, mixed pages, reference overviews, and unclassified candidates.
It excludes clearly unrelated material and overlapping copies from the primary
and secondary views. **All candidates** preserves the complete audit, including
unavailable items. Themes and follow-up directions use the matching sources.

History searches recognize broad events, periods, empires, and wars. Other topics
continue to use empirical, literary, or general query plans. Six search passes
merge results across sites; up to two refinement passes can follow document names
encountered in the text. Original-item links are followed one hop, at most two per
parent, with the existing public-network, redirect, timeout, and size checks.
Collection navigation, missing-page edit links, and login links are excluded.

The source count is a target. Focused searches read at most `N + min(max(N, 8), 20)`
candidates, including failed downloads and linked items. General searches retain
an N-source limit. The report records search queries, reads, distinct matching
sources, and shortfalls. Documents are not relabeled to fill the target.

Classification uses the actual question and retrieved material. Paragraphs and
legacy document headings are preserved; a catalogue, browser challenge, reference
entry, or title mentioning manuscripts is not treated as a readable primary source.
Dated testimony, personal accounts, legal clauses, transcriptions, and original
empirical studies can support primary labels. Historical explanation and analysis
can support secondary labels without needing the phrase “this article argues.”
A source's role is separate from its quality: a popular history article can be
secondary without being peer-reviewed or reliable.

**Why this source?** shows the reasoning, exact evidence passages, creator and
dates when supplied, and uncertainties. HTML, Markdown, JSON, and CSV exports keep
all candidates and their evidence. Older reports remain readable with their saved
labels; run a new search for updated classification. CLI: `--source-focus primary`
or `--source-focus secondary`. The Streamlit interface has the same source choices.

These are conservative English-language heuristics, not source authentication or
an expert historical judgment. The saved text is limited to 9,000 characters;
image-only PDFs still require OCR. Search availability, missing metadata, and
inaccessible repositories can leave broad questions without a matching primary
source. Publication dates must not be mistaken for original creation dates.

`python tests/benchmark_sources.py` runs 22 authored regression cases.
`python -m unittest discover -s tests` also checks snapshots of actual history
results, historical scope, sourcebook extraction, blocked pages, duplicate copies,
retrieval limits, ownership, and exports. For an opt-in public-web evaluation, run
`python tests/live_history_check.py --output .allusion/history-check.json`.
It searches six general history questions with both filters without saving anything
to the user's research archive. Live counts measure retrieval behavior, not
independently established precision or recall.

See [CLOUD_SETUP.md](CLOUD_SETUP.md) for Docker Compose, HTTPS, persistent storage,
backup, and owner initialization. `python build_cloud_package.py` builds
`dist/Allusion-Cloud.zip` without private state. Hosting is not provisioned by the
build. A cloud server uses its own hardware and stays available while your
computer is off. Docker container execution requires a Docker installation;
the app still runs locally without Docker.

## Privacy

Allusion analyzes only publicly accessible information.

It does not access:

* Email
* Contacts
* Calendars
* Private accounts
* Private files
* Content behind authentication

---

## Limitations

Allusion is an exploratory research tool, not an authoritative source.

Research observations and detected patterns may be incomplete, incorrect, or speculative.

Users should review the ranked sources and verify important conclusions independently.

PDF sources are detected by their content type or PDF file signature and use the
same ranking and reporting pipeline as webpages. Extraction reads up to the first
50 pages, stopping once enough text is collected for the existing 9,000-character
source limit. Scanned/image-only PDFs require OCR, which is not supported.
Password-protected and textless PDFs are skipped with an explanation; malformed
PDFs are recorded as parse failures so the rest of the research run can continue.

---

## Philosophy

Allusion is not a chatbot.

It is a research scout.

Its purpose is to reveal signals, sources, patterns, and opportunities hidden across public technical information.


## Serendipity map

The home page maps a folder of saved reports, comparing their source evidence and tracing concepts across scholarly records, specialist websites, archives and PDFs using a local CPU embedding model. It reads source text, widens searches with context from the starting evidence, and follows selected bibliography/full-text links one step further. OpenAlex is optional coverage: a rate limit does not stop web discovery. Closer source matches and tentative semantic leads are distinguished, with both passages and the discovery route retained. Website labels are hostnames, not invented academic disciplines. The map can return no branches when evidence is insufficient. Clear map removes its derived output while keeping the research report. See [SERENDIPITY.md](SERENDIPITY.md) for installation, privacy, budgets and coverage limits.


Research folders: in **Your tree & library**, select related saved reports and create a folder or move them into one. **Open folder map** pools their evidence into a separate Serendipity map (up to 30 reports). Folder maps can be cleared, rebuilt, and downloaded as HTML/JSON. Removing a folder keeps its reports. See [SERENDIPITY.md](SERENDIPITY.md#research-folders).

### Upgrading older libraries

Stop the previous server before starting the new version. The first startup
archives saved Dispatches topics, seen URLs and news editions under
`.allusion/retired/dispatches-v1/` in the configured Allusion data directory.
The archive is local and private. It is excluded from packages and has no
viewer, subscription or refresh service. Existing shared research audit
records and historical Graft snapshots retain their provenance.
