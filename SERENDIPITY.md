# Serendipity map

Create a folder of related saved reports in **Your tree & library**, then choose
**Open folder map**. Serendipity accepts folders only; individual reports remain
available to read and organize. A folder may contain one report to start. Optionally
describe a shared process or constraint, then choose **Find unexpected connections**.

The first map downloads BAAI/bge-small-en-v1.5 ONNX weights (about 67 MB, plus
tokenizer/cache files). FastEmbed runs the model on the server computer's CPU,
with at most four inference threads. In a normal Windows installation that is
your computer. A shared/cloud installation runs it on its server, not visitors'
hardware. No model API or model API key is used. Model weights live under
`.allusion/models`; they are not included in shareable ZIPs.

Folder maps now index passages throughout every saved, readable source, including
later captured PDF pages. Exact names, references, and context nominate passage
pairs; the local model also retrieves semantic neighbors. Both sides must retain
specific shared context and relevance to their own research question. A shared
name alone cannot establish a connection. Identical copies are not counted as
independent evidence, and literal-word searches retain their required wording.

Every captured passage participates in lexical retrieval. At most 2,048 passages
per map receive semantic comparison, balanced across documents and nominated by
lexical matches and distributed samples. This is not a claim to have read entire
books: source extraction limits, missing pages, scans, and access barriers still
apply. The map exposes indexed and compared passage counts and source coverage.

Open a branch to **Read both sides**. Each quotation retains its exact saved-text
offsets, PDF page when available, citation, and observed section heading when
detectable. PDF page links use physical PDF pagination, not printed numbering.
Tentative passage-role labels distinguish original text, scholarly or editorial
commentary, catalogue descriptions, and uncertain material. They do not replace
source verification or claim that embedded quotations make an article primary.
New internal connections also supply later passages to public discovery searches.
Shared references support comparison; they do not prove agreement, historical
influence, causation, or equivalent methods. Rebuild existing maps to use this index.

Discovery first checks source passages against the exact question. Follow-the-words
mode keeps all requested keywords and quoted phrases; subject mode requires both
lexical coverage and local semantic agreement. Source text is embedded locally.
The original questions and source-derived phrases go to OpenAlex and public
web search through DDGS and its backends. Folder discovery also searches up to
four combinations of clues from different reports and eight additional phrase
directions, preferring reports not represented by the first five directions. If fewer than three matches survive,
up to three of those phrases are retried without exact-phrase quotes. Wider web
queries also retain another phrase from the same starting source as context. These
phrases may reveal part of the topic, so avoid including private information in
research queries. No source text is sent to a model service. Anonymous OpenAlex
access has a limited shared daily budget. An OpenAlex outage or rate limit now
stops further scholarly calls for that run while web discovery continues.
If neither route supplies readable starting evidence, the existing map is
preserved and the job reports the retrieval failure.

Web discovery reads HTML pages and PDFs, rather than treating search snippets as
evidence. If starting evidence is missing, it tries the original question and a
second search with `research` appended. Folder runs use at most 24 web searches
and 64 web retrieval attempts, reserving up to 12 reads for a single hop through
explicit bibliography or source/full-text links. The legacy single-report path
retains ten searches and 32 reads. Per-host reads remain capped at four. Each linked page must pass the original question and
starting-passage checks; a hyperlink alone never establishes a connection.
Per-host limits and round-robin reads across search directions prevent one
popular phrase or site from exhausting the budget. Redirect aliases and exact
copied text are deduplicated. These limits do not constitute an exhaustive crawl.

The map extracts phrases from relevant passages instead of assigning the topic
to a fixed mechanism or discipline menu. It searches quoted phrases and checks
the actual returned abstracts. A paper title may supply the setting missing from
a method paragraph, but that paragraph must still share at least two specific
query terms and pass a higher semantic threshold. Literal words mode stays literal.
A closer source match needs the same phrase in both passages, additional shared
context, and sufficient similarity to both the question and starting passage.
A tentative lead may use reordered or inflected terms, or be less directly tied
to the question, but requires at least two additional shared context terms and
stronger source-to-source agreement. Tentative branches are dashed and labeled.
An additional tentative route allows different terminology when the passages
share at least four specific context terms and stronger semantic agreement.
Both tiers expose the two passages, source links, and the reason for the match.
Web branches name extracted source phrases, retain publisher attribution, and identify their
search or followed-link route. No website or source claim becomes verified merely
by appearing in the map.
These are explainable retrieval checks, not factual verification or proof of an
analogy. The local model and phrase extraction are primarily for English text.

Original-search papers and duplicate sources are excluded. Nearby subfields and
same-field leads are allowed and explicitly labeled, rather than described as
distant discoveries. Ranking prefers closer source matches, then different fields.
Up to 24 branches can appear, first favoring different destination subfields and
questions, then filling available room with distinct source pairs. The second
pass allows at most four connections per exact source phrase. Zero is still a valid outcome. When origin metadata is unavailable,
the map explicitly says cross-field distance is unconfirmed. Map positions are
artistic, not measurements. The source-grounding revision is recorded as
`grounding_version: 2`; older maps are flagged for rebuilding in the UI.
Wider folder retrieval uses `retrieval_version: 5` and `discovery_version: 1`;
rebuild an existing map to apply it. Model and search coverage still favor English, and inaccessible,
paywalled, scanned or unindexed sources remain gaps.

Possible negative results are extracted as quotes, not summarized as failures.
Full-text attempts inspect up to five accepted bridge sources and two topical
original PDFs. Limitation excerpts must also overlap the question or its extracted
source phrases; unrelated documents are excluded.
Deep PDF reads retain numbered pages: at most 50 pages and 6,000 characters per
page. For longer PDFs, the first 35 and last 15 pages are inspected. Missing
pages, truncated pages, scanned text and inaccessible documents remain limits.
OCR is not included. A null finding is not proof of no effect; an empty list is
not evidence that all methods succeeded.

Citation patterns inspect at most 50 citing works for each of the first three
bridges, using OpenAlex field labels. A possible cross-field pattern requires
at least ten classified citations, at least 80% outside the native field. The
sample size, total available and missing classifications stay visible. This
does not prove neglect by the native field or adjust for field size or age.

Legacy individual maps remain attached to their original reports and retain
recipient ownership and their JSON, Markdown and HTML/print exports. New maps
are saved on research folders and have separate HTML/JSON downloads. Rebuilding
a folder map replaces that map; it does not add another tree leaf. **Clear map** removes only
the derived map and its export section. The original report, sources, ownership,
and tree leaves remain. You can edit the problem and run again. Clearing is
blocked while a research job is running to prevent an older job restoring it. Archived reports remain
readable without the model runtime. Ordinary research works if the model cannot
load. Tests use controlled fixtures; live validation uses actual local vectors
and public abstracts, recorded separately under `.allusion`.


## Research folders

Open **Your tree & library**, select related reports, enter a folder name and
choose **Create folder**. Use **Move selected to** to file reports in an existing
folder or return them to **Unfiled research**. The sidebar groups filed reports
in collapsible folders; the library can search titles within a folder or across
all reports. You can also move an open report with its **Folder** selector.

Choose **Open folder map**, then **Find unexpected connections**. A folder map
pools source passages from up to 30 saved reports. Leave its focus blank to retain
each report's original question, or supply one specific focus for the whole map.
It can connect sources already present in different reports as well as search
for new sources. Shared URLs and reverse duplicates of a connection are removed. Branch selection favors different source questions and phrases so repeated reports do not crowd out other subjects.
Each represented report can contribute two additional phrase directions for comparisons within the folder, beyond the five outward search directions. Each connection retains its starting report and evidence on both sides. Pooling
more relevant sources improves the available evidence; it does not guarantee a
connection or verify an analogy.

The bounded run considers up to 12 sources per report, 96 source documents,
192 passage windows and 32 selected seed passages across the folder. The map
shows how many reports supplied selected passages. It still displays at most
24 connections. Very broad folders should be split into smaller collections.

Folder maps have their own saved snapshot and HTML/JSON downloads. Membership
or name changes mark that snapshot for rebuilding. A folder changed during a
run cannot have its previous map overwritten by that run. **Clear map** removes
only the folder map. **Remove folder; keep reports** unfiles its members and
removes its map. Neither action deletes reports or tree leaves; folder mapping
does not create another leaf. Per-report maps remain independent.

Folders are persisted in `.research-folders.sqlite3` inside the configured
archive. Shared-service folders are scoped to the recipient account. Imported
JSON files remain browser-only and cannot be added to server folders.


Offline folder validation uses the actual local embedding model with authored passages and external retrieval disabled (`tests/validate_folder_embeddings.py`). A three-report comparison found zero individual branches and one pooled connection, excluding an unrelated report. Mixed folders of 12 and 30 reports retained all four supported subject groups, with eight and 22 branches respectively and no cross-group false pairs in these fixtures. This demonstrates pooling and selection behavior; it is not a live-web accuracy measurement.


### Add a query and refresh the map

Inside a folder, use **Add a question → Research & refresh map**. Choose whether
to follow the subject or exact words and optionally seek primary or secondary
sources. Allusion researches the submitted question, saves its report into that
folder, and then rebuilds the folder map. The same job continues on the server
if the browser closes. Reloading the same browser session resumes its progress.
**Add a query** on the map opens this composer; **Investigate this connection**
also saves the follow-up into the current folder and refreshes its map.

Regeneration retains any saved map focus. It does not treat an unanswered query
as source evidence: the new report must supply qualifying passages. If the model
or retrieval fails, the new report remains saved and the previous map remains
available. Folder changes during mapping still prevent a stale overwrite. A full
30-report folder rejects new folder queries before running research; if it fills
or is removed during research, the new report remains available in the library.

Map branch labels and direction headings use extracted source phrases, such as
“hydraulic resistance”, rather than publisher hostnames. They are research leads,
not generated claims of equivalence. Publisher/field attribution and both source
passages remain in the evidence details and exports. Existing saved maps use
their stored source phrase without requiring a rebuild just to change labels.

### Name and navigate branches

The map spreads around a neural emblem in illuminated canopies of up to eight
branches, with curling vines, painted leaves, gilt details and Roman numerals.
Larger maps continue below, keeping all 24 possible branches accessible.
Gold, moss and verdigris pigments are decorative, not evidence categories. Select a branch or use **Find a branch** to read its evidence. On
narrow screens, selecting a leaf moves to the evidence; **Back to this branch**
returns to its place in the tree. Layout is decorative, not a similarity scale.

Use **Name this branch → Save name** to label an aspect of your research. Names
are limited to 80 characters and included in HTML/JSON exports. Leave the field
blank and save to restore the original source phrase. Personal labels never
change that phrase, the source passages, or the match assessment.

Names are stored privately with the folder in its SQLite database. They survive
clearing and rebuilding when the same source pair and original phrase reappear,
even at a different branch position. Different evidence does not inherit an old
name. Removing a folder removes its branch names. Existing maps need rebuilding
to find additional connections; 24 is a ceiling, not a target to fill with weak
evidence. Extra full-text retrieval remains capped at five bridge sources; other
branches retain their checked abstracts or already-read source passages.

### Discoveries across questions

Folder discovery combines complementary phrases from two different reports,
using locally embedded passages and shared context to propose up to four joint
searches. Phrases must occur in the original evidence; repeated questions, the
same source, and identical clues do not create a joint search. Queries first
quote both clues and retry broader wording if no joint result passes. These
combinations are search hypotheses, not established connections.

A newly found page or abstract becomes a **folder intersection** only when it
passes the existing strong exact-phrase, contextual and semantic checks for each
of the two original questions independently. The weaker side determines its
joint ranking. Two source passages, both original questions, both matching
passages in the new source, and the search query are retained. Sources reached
through individual searches or references can also qualify after both checks.
Joint discoveries are prioritized, with ordinary and saved-source leads retained.

**New source for this folder** means its URL (including known resolved aliases)
was not in any saved report, including reports outside the sampling budget. It
does not mean a novel scientific result, independent corroboration, or knowledge
that no single well-written query could find. Shared wording can still reflect
different definitions, so inspect the evidence and counterevidence.

Scholarly discovery follows incoming citations and outgoing references from up
to two qualifying starting works, six records per direction (four bounded API
calls). Returned abstracts must pass the same relevance checks. Missing metadata,
provider failures, rate limits, paywalls, scanned PDFs and unindexed material
still limit reach. This is a broad public-web search, not access to the entire
internet; deeper runs may take longer. No additional model download is needed.

`tests/validate_intersection_embeddings.py` compares individual and pooled runs
using the real local embedding model on authored history, transport and
fermentation passages with controlled retrieval. Each pooled run found one joint
source missed by its individual run; one-sided evidence was rejected. This tests
the discovery mechanism and evidence checks, not live-web discovery quality.

### Source quality and research threads

Map discovery now filters navigation-only passages, catalogue lists, conflicting
explicit manuscript identifiers, and role-playing material outside a gaming or
media question. These are explainable heuristics, not source verification.
Original saved documents and Investigation evidence are never removed.

Copied passages and copied document descriptions no longer count as separate
connections. Repeated evidence from one target is set aside before the 24-branch
limit is applied, leaving room for other eligible connections. Exact page and
character references remain attached to both sides of a branch.

Search directions give distinct sources a turn instead of rewarding overlapping
windows from one source. Date-only phrases, navigation text and incomplete name
fragments are filtered. Public-web queries add context words present in both the
source passage and its question; scholarly phrase searches remain broad. Broader
web retries relax quotation without discarding that context.
The local model also checks the sentence containing each discovery clue against
its research question, so unrelated comments cannot borrow relevance from the
surrounding page. Publisher metadata and generic promotional phrases are not
used as discovery clues. These checks can miss useful leads and are not a factual
verification model.

Adaptive research can record several searches under one project question. The
map can combine distinct recorded source searches across reports while retaining
the original question. These are research threads, not newly invented user
questions. A joint discovery still requires independent passage checks for both
clues; a combined query alone does not qualify.

Open **How these branches were selected** for final candidate counts, rejection
reasons, and any additional leads beyond the display limit. Retrieval-stage
rejections are shown separately when available. The same notes are included in
HTML and JSON map exports. Rebuild older maps to apply these checks.
