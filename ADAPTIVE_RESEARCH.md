# Adaptive investigation: first orchestration milestone

## Research continuity — December 9, 2026

When an ordinary investigation ends with unfinished directions, **Prepare next
research round** creates a new, reviewable budget for those directions. It keeps
saved result cursors and approval/defer decisions; it does not repeat completed
queries, revive rejected directions, or start network work until you press Start.
The earlier run remains available through **Export previous research log**.
Changing the question, claims or attached evidence requires a fresh plan so that
human corrections govern subsequent research. Scholarly acquisition keeps its
existing persistent queue and resume controls.

Saved captures are recognized through their original and resolved addresses,
including captures from a resumed run. Reuse is reported separately from new
captures and independent corroboration. Empty searches no longer abandon
untouched root directions; three consecutive unavailable provider calls pause
with a provider-failure explanation. Claim scheduling balances first attempts
across claims within the existing budget.

For a question without formal claims, explicit compass vocabulary can propose
bounded alternate searches. These preserve the rest of the wording and require
review; they are not invented translations. The same checked vocabulary now
informs retention as well as ranking. Exact identifiers are not rewritten.

These changes improve continuity, not scholarly verification. A nine-topic live
comparison showed lower acquisition coverage for the revised runs amid variable
provider availability. A separate fixed-response replay demonstrated fewer
repeated reads. Do not infer general relevance or accuracy from those checks.

## System refinement — December 8, 2026

Plain-language questions can now prepare persistent, editable research directions without a formal claim or vocabulary setup. The engine preserves the original wording and marks its overview/limitations scaffold as suggested, not inferred knowledge. Existing claims still drive targeted evidence searches. Optional controls retain budgets, source preferences and approval of subsequent directions.

Provider results must contain usable public HTTP(S) destinations. Relative and cloaked links are excluded without guessing their hosts or bypassing provider restrictions. An empty usable result set permits one explicit alternative-provider attempt. The audit retains provider selections, unusable-link counts and partial failures; DDGS may itself consult multiple backends within one search call. Saved results survive failed provider responses.

Researcher assessments are preserved and marked for re-review when their basis changes. Clause extraction distinguishes explicit passive agents from recipients, rejects noun uses of relation words, and excludes captions spliced into broken PDF lines. These checks improve construction quality, not semantic-model reasoning. Pilot 004 calibration and acceptance thresholds are unchanged.

Live cold-start comparison across ten topics: 15 baseline versus 21 revised source captures; 4 versus 7 topics obtained captures. Conditions were bounded but provider output varied, and some captures represent the same underlying work. The initial four actionable revised candidates included two extraction defects; the corrected clause recognizer withholds those two in a preserved post-hoc diagnostic. No new verified discoveries are claimed. Independent quality and usability evaluation remain necessary.

Security dependency floors now include patched PDF/font, certificate, file-lock, image and selector libraries. FastEmbed was upgraded for compatibility, with the same embedding model retained. Python 3.11.5+ is required. Installation checks distinguish copies, preserve old environments and repair incomplete dependencies. The application remains a research assistant requiring review, not an autonomous scholarly verifier.


## Semantic validation and calibration — Pilot 004

The evidence classifier now distinguishes **neutral** (captured evidence does
not resolve a proposition) from **abstention** (the classifier did not make a
usable decision). Exact quotation, model classification, contextual compatibility,
source independence, direct documentation and human review remain separate.
Expand **Why this assessment was made** to inspect exact assessed windows and
why a decision was withheld. No machine output marks a claim verified.

The original 30 biomedical cases are now diagnostic data, not fresh validation.
All 30 had no eligible non-neutral window. Four also carried lexical scope flags;
zero failed quotation fidelity or source-independence gates. The old pipeline
conflated confident neutral with abstention. Full-precision weights classified
15/30 correctly by argmax on complete supplied rationales, versus 6/30 with the
quantized artifact. This diagnostic improvement is not held-out accuracy.

The production model remains multilingual and local, but now uses pinned
`onnx/model.onnx` full-precision weights: about **1.13 GB** including tokenizer,
instead of about 355 MB. Existing dependencies are sufficient. A fresh download
is required after upgrading; old quantized scores cannot satisfy the new cache
identity. Weights are excluded from ZIPs. Sequential model comparison is advised
on a 16 GB machine; simultaneously loading several alternatives caused memory
pressure during development. The English-only alternative remains an experiment,
not an additional production download.

A scalar temperature of **2.7** was selected by multiclass negative log likelihood
on 93 nontruncated English cases from a separate 105-case calibration split. The remaining
12 complete captures exceeded the model input limit. This calibration is specific
to a small NLI-label mixture, not a probability of scholarly truth. Acceptance
still requires score ≥ .85 and margin ≥ .5, exact captured text and compatible
context checks. No thresholds were lowered. A context flag is evaluated on the
actual assessed passage, rather than allowing unrelated text elsewhere to veto it.
Short complete captures are assessed alongside existing contiguous windows;
contradictory qualifying windows remain mixed evidence requiring review.
A neutral document decision requires a complete, untruncated capture. Isolated
neutral sentences cannot establish whole-document insufficiency, and fragments
cannot override an uncertain complete capture.

The first revised candidate failed its 105-case held-out test: 14 of 29 decisions
were correct. All 13 false neutral decisions selected partial windows. That set
was retained as a diagnostic, the aggregation defect corrected, and a fresh
105-case confirmatory set frozen. On that new set, baseline decision coverage was
**6/105 (5.7%)**, and the corrected candidate **14/105 (13.3%)**. All 6 baseline
and all 14 candidate decisions matched the labels; observed false acceptance and
false rejection were zero. This is low coverage, not evidence of universal
reliability: **91/105 cases still abstained**. Support recall was 7/45, contradiction
recall 3/30 and neutral recall 4/30. Only 14 decisions support the precision
estimate (approximate 95% Wilson interval 78.5–100%). Only one decided case is
shared: 13 new decisions were made while 5 valid baseline decisions now abstain.
This is not a monotonic improvement on every case. Independent expert validation
of all requested research domains remains outstanding. Confirmatory complete-
capture NLL improved from 1.078 to .757 and ECE from .252 to .112; these estimates
apply to that limited sample, not scholarly truth.

Final regression checkpoint: **348 Python tests passed**, plus the Node interface
suite. The previous 335-test baseline and all failed experimental outcomes remain
preserved. Key files: `evidence_decision.py`, `hypothesis.py`, `nli_local.py`,
`tests/evidence_metrics.py`, `tests/test_evidence_decision.py` and the existing
hypothesis and export tests. Further work should prioritize sensitivity and
independent review on larger unfamiliar-domain evidence, not threshold reduction.

The comparable historical Pilot 004 completed with the same five selected branches
and operation caps: 6 searches, 11 network reads, 12 saved-capture hits and 10
metadata-cache hits in 285.1 active seconds. It retained **zero new sources**;
all **36 proposition assessments abstained**, and all five relationships remain
unresolved. Six existing two-sided passage checks were reproduced, with zero new
branch/source pairs passing. Historical claims were unchanged. This is not a
demonstrated historical research-quality gain. Six retrieval failures and four
weak-conceptual matches are retained in the task audit.

Fresh projects without personal context or retrieval caches exposed additional
limits: an engineering search returned six relative redirect URLs, so no valid
read tasks were scheduled; a biology search acquired three sources but produced
no actionable hypothesis. These failed end-to-end checks are preserved. Provider
URL handling and grounded hypothesis formation remain follow-up work; benchmark
classification improvements do not establish useful discovery on unfamiliar topics.

Development, calibration and final evaluation each contain 105 external-label
cases from SciFact, VitaminC and SciTail, with source groups kept separate. The
previous 60 biomedical examples and their claim/document IDs were excluded. A
first sparse sampling was retained and expanded before tuning because it could
not supply enough distinct encyclopedia pages. Source data and split hashes are
frozen in the private experiment archive. These are external labels, but possible
upstream model-training overlap remains unknown. Additional controls cover six
requested domains, provenance, ambiguous entities, contextual mismatches and
multilingual text; those controls are authored diagnostics, not independent
expert review across all six domains.

The experiments retain raw results for precision/model changes, original versus
complete context, claim prefixes, reversed pair order, lexical scope override,
threshold sensitivity, retrieval and quotation checks. Prompt prefixes did not
consistently improve results; reversed pair order degraded accuracy. Neither is
used in the app. BGE embedding similarity was high for both supported and
contradictory evidence; it continues to rank relevance only.

References: [SciFact](https://github.com/allenai/scifact),
[VitaminC](https://huggingface.co/datasets/tals/vitaminc),
[SciTail](https://huggingface.co/datasets/allenai/scitail),
[multilingual model](https://huggingface.co/MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7),
and [English-only alternative](https://huggingface.co/MoritzLaurer/DeBERTa-v3-base-mnli-fever-anli).
All pilot data, labels, experiments and personal reports remain excluded from
installation distributions. Native macOS execution remains untested here.

## Structured hypotheses — experimental milestone, December 7, 2026

In **Projects → Serendipity map**, choose **Review hypotheses locally** for an
existing map. Each branch gains source propositions, exact quotation locations,
identity uncertainties, proposed relationship, alternatives, counterevidence,
scope, evidence gaps and a provisional status. Review does not rebuild the map
or clear its stale indicator. Original leads and personal branch names remain.
Choose **Review hypothesis & research plan** on a branch, then inspect and start
the plan under **Investigation**. Ambiguous, copied or fragmentary candidates
receive no automatic searches. Candidates missing only original quotation
captures can first acquire those originals. Search directions address complete
source propositions, corroboration, counterevidence and primary documentation.
No project-specific vocabulary is built into the constructor.

Quotation fidelity is an exact character-span check against captured source text.
It is separate from proposition assessment, source independence, authority and
direct documentation. Registry abstracts identify themselves as abstracts.
The new local multilingual NLI model can assess different wording or languages;
its outputs remain provisional support, contradiction, mixed evidence, dependent
support or insufficient evidence. Embedding similarity is never proof. No model
output changes a researcher claim to verified. Missing model files, uncertain
scores or truncated model input produce abstention, not a heuristic verdict.
Conflicting and excluded evidence remains in the private audit.

The model is `Xenova/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7`, pinned to
revision `0864ced79bf1ef851bfaf9dd9de0aa54d735d9d0`. At the Pilot 003 baseline, first proposition assessment
downloaded about 355 MB into `.allusion/models`; CPU inference then runs on the
computer hosting Allusion. Existing FastEmbed dependencies supply ONNX Runtime
and tokenization. No model API key or usage bill is required. Model weights are
not in the sharing ZIP. See the [ONNX conversion](https://huggingface.co/Xenova/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7)
and [upstream MIT-licensed model](https://huggingface.co/MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7).
Scores are uncalibrated model outputs; the .85 score/.5 margin gates are
operational thresholds, not truth probabilities. Per-run assessment caches
persist with the acquisition queue and include the model revision.

Limits: hypothesis construction remains an English-oriented extractive clause
recognizer, with explicitly supplied aliases. It cannot resolve every historical
entity, interpret every sentence, infer causal mechanisms or prove source
independence. Multilingual inference does not make hypothesis construction
language-universal. Only up to 12 captured passage windows per proposition are
assessed; inaccessible text and unexamined passages remain unknown.

Evaluation is deliberately unfavorable where appropriate: an externally
expert-labeled, locally held-out 30-case SciFact biomedical sample produced
**30 abstentions, zero support/contradiction recall, and zero false non-abstaining
verdicts**. This does not demonstrate useful biomedical sensitivity. An earlier,
disjoint rule-based diagnostic had 29 abstentions and one false support verdict.
Twenty author-created cross-domain diagnostics scored 13/20, with three missed
support cases and no support verdict on the seven unsupported/ambiguous/inaccessible
controls. These authored fixtures are not independent review. See
[SciFact](https://github.com/allenai/scifact) for external labels and licensing;
upstream model training overlap is unknown. Independently reviewed evaluation
across all five requested domains remains outstanding. Thresholds were not
lowered to improve acceptance counts. Private pilot data is excluded from ZIPs.

Metadata/read scheduling now interleaves available full-text reads with metadata,
shares opportunities across citation depths, and prioritizes registered PDF/OA
locations. It retains all existing operation, host, hop and retry limits.
Empty capture rechecks replace stale report contents while retaining audit data.
Evidence dossiers include structured hypotheses and provisional assessments;
older scholarly logs without timestamps remain exportable.

Validation checkpoint: **335 Python regression tests passed**, plus the Node
interface suite. A live narrow-screen check displayed the hypothesis cards,
quoted evidence and provisional labels with no horizontal overflow or console
errors. The normal Windows launcher serves the updated app on port 8765.
Native macOS execution is still untested on this Windows host.
Relevant additions: `hypothesis.py`, `nli_local.py`, `web/hypothesis.js`, and
targeted tests in `tests/test_hypothesis.py`, `tests/test_adaptive_api.py` and
`tests/test_investigation.py`. The next research-quality milestone is improving
measured corroboration sensitivity with independently reviewed cross-domain
data; do not substitute acceptance counts or model confidence for that evidence.

## Scholarly acquisition from Serendipity

On a saved map branch, choose **Find missing scholarly evidence**. Review the
prepared plan under Investigation and start it using the existing run controls.
The plan snapshots the branch and its observed evidence gaps. It does not claim
to reconstruct rejection details that an older map never recorded.

Crossref resolves exact DOIs and bibliographic title candidates. Europe PMC
provides a second metadata route and repository/full-text location hints. If no
open location is recorded, a bounded exact-title/author web search looks for
legitimate repositories or author manuscripts. This does not bypass paywalls.
Metadata, a location hint, a successfully read document, and a verified claim
are separate outcomes. Titles and source-type assessments remain provisional.
Title lookup checks overlap in both directions so a short institution name
does not identify an unrelated long-titled work. A repository search hit does
not inherit a registry DOI; its possible work identity remains a candidate.

Registry DOI references and explicit source links can be followed recursively,
within the existing hop limit, four references per work, six reads per host and
120 queued tasks. Incoming citation coverage is not implemented by these new
adapters. The existing map's OpenAlex limitations still apply to its own searches.

Scholarly runs have a separate metadata-request budget (default 16, maximum 40),
in addition to web-search, read, hop and active-time limits. Operations reserve
budget before network access. Requests are sequential, respect advertised
intervals and Retry-After, and pause on persisted provider cooldowns instead of
retrying immediately. At most three attempts per metadata task are made. Resume
does not reset counters. A new plan within the same project reuses recent
metadata (24 hours) and preserves provider cooldowns. No user contact information
or API keys are sent by the new adapters.

The durable adaptive queue retains metadata, access outcomes, reference edges,
source-dependence indicators and per-side passage checks. Same-DOI works, copied
text, shared authors and citation links are distinguished; different sites never
prove independence. Captures need branch-specific contextual relevance to enter
the research report. Excluded captures remain in the private acquisition audit.
**Recheck saved captures** repeats local screening without network requests.
Long flattened word lists without sentence structure are held for review, not
treated as prose evidence. This conservative check can also hold unpunctuated
transcriptions; the original capture is preserved for human inspection.

Each side uses a clue actually present in its original passage, rather than
treating a decorative map label as a quotation. Verification still requires the
existing supported exact-phrase, shared-context and semantic thresholds on both
sides, including the original question. Passing these retrieval checks only
marks a candidate for review: independence, authority, meaning and historical or
scientific truth are not automatically established. No claim verdict is changed.

Provider references: [Crossref access and request limits](https://www.crossref.org/documentation/retrieve-metadata/rest-api/access-and-authentication/)
and [Europe PMC REST service](https://europepmc.org/RestfulWebService).

### Validation checkpoint — December 7, 2026

309 regression tests pass, including provider retries, durable cache reuse,
identifier mismatches, recursive traversal budgets, independent-evidence
uncertainty, keyword-index rejection, local rechecks and account isolation.
The JavaScript suite checks controls and escaping. Authored local-model fixtures
pass for history, fluid-flow engineering and fermentation; they are not a
representative live-web accuracy benchmark.
Separate live Crossref probes resolved exact DOIs for engineering and biology
papers. A short biology-title search returned ambiguous candidates rather than
the intended paper, reinforcing the distinction between title candidates and
exact identifier resolution. These four requests are outside the pilot budget.

The private historical pilot retains its original 24 branches, 16 new-to-folder
sources, zero combined discoveries and 291-test baseline. Five branches received
32 metadata requests and 28 page-read attempts over two explicitly budgeted
phases. Fourteen metadata responses were reused. The resulting audit separates
substantive captures, excluded material and unresolved comparisons. Timeout
recovery occurred live; HTTP-429 recovery was tested with controlled responses.
No independent corroboration or verified relationship is claimed. Detailed
private evaluation files remain outside the distribution allowlists.

Open a project → **Investigation** → **Research depth & limits**. Save a governing
question or claim first. Prepare a plan, review its directions, then choose
**Start approved research**. Existing research, map evidence, exact passage
attachments, human assessments, and manuscript styling remain in place.

## Implemented

- A topic-neutral planner proposes discovery, missing-support, counterevidence,
  alternative-explanation, precedent, chronology, vocabulary, and optional
  mechanism queries from the project's current question and claims. Gaps mean
  missing evidence in this project, not proven gaps in worldwide scholarship.
- Explicit source links generate dependent tasks with parent IDs and hop counts.
  Source-derived phrases/acronyms retain the exact observed text and location.
  They propose research directions; they do not establish equivalent terminology.
- Editable directions can be approved, deferred, or rejected. New directions
  require review by default; the automatic option authorizes pursuing them
  within the selected resource limits.
- Scheduling favors missing evidence, productive parents, task diversity, and
  shallower citation paths. These are transparent heuristics, not formal
  information-gain estimates or calibrated probabilities.
- Captured project sources are reused. URLs, redirect targets, and identical
  text captures are deduplicated. Six fresh reads per hostname and 120 total
  tasks constrain concentration and expansion. Different domains do not prove
  source independence.
- SQLite checkpoints preserve queues, returned search hits, source captures,
  reserved operations, access failures, and citation trails. Pause is cooperative
  between network operations. Restart marks runs interrupted; resumption must
  be explicit. Interrupted/reserved attempts still consume budget. One engine
  should run per data directory.
- Each run saves one source report into its project, with physical PDF locations
  and access scope. Resume updates that report and marks its map stale. The
  sources become available to Investigation passage searches and Serendipity.
- Research logs export as JSON; evidence dossiers also include task status,
  searches, access outcomes, resource usage, and citation trails.
- Investigation passage retrieval now uses BM25, exact identifier precedence,
  and reciprocal rank fusion with optional local semantic rankings. Exact
  identifiers do not depend on embedding similarity. Existing English-focused
  BGE weights are reused; no generative model or API service was added.

## Budgets

| Profile | Searches | Source reads | Citation hops | Active-time limit |
|---|---:|---:|---:|---:|
| Rapid | 3 | 8 | 0 | 180 seconds |
| Structured | 6 | 18 | 1 | 420 seconds |
| Deep | 12 | 36 | 2 | 900 seconds |
| Extensive | 20 | 60 | 3 | 1800 seconds |

Each limit can be adjusted within the extensive maximum. A search call requests
at most six candidates from the existing DDGS adapter; provider-internal requests
are not individually counted. Time checks happen between operations, so an
in-flight request may exceed the selected elapsed limit. Sources remain subject
to existing download and extraction limits. Three consecutive searches adding
no new readable in-scope source stop the run, preserving unfinished directions.
An exhausted run needs a new plan; resuming a paused run does not reset budgets.

## Audit decisions

Retained: public-fetch restrictions, web/PDF extraction, historical-source
assessment, project ownership, local embeddings, exact evidence snapshots,
Serendipity, and existing exports.

Extended: passage ranking (`research_retrieval.py`), Investigation exports and
project integration (`investigation.py`, `server.py`), and the existing manuscript
interface (`web/adaptive.js`).

Built: a deterministic planner, dependency queue, bounded executor, and durable
run state in `adaptive_research.py`. Network access uses the existing agent's
`search`/`fetch_text` interface, which is injectable for provider-independent
tests. Retrieved text is never executed or used as system instructions.

Deferred: additional provider adapters, forward-citation indexes, full entity
resolution, cross-encoder reranking, automated multilingual translation, a
systematic-review screening protocol, AI contradiction judgments, and multimodal
verification. Adding them all together would obscure whether retrieval improved.
No automatic truth assessment or originality verdict is claimed.

## Measured baseline

`tests/benchmark_retrieval.py` compares the previous token-coverage ranking with
the new lexical ranking on seven authored fixtures: history, biology,
neuroscience, engineering, computer science, French vocabulary, and textile dyes.
These fixtures are not independently human-adjudicated or a live-web benchmark.

- Original seven cases: old token coverage **4/7**, first BM25 version **6/7**, current version **7/7**.
- Original mean reciprocal rank: **0.786 → 0.929 → 1.000**.
- Recall@3: **7/7 → 7/7**.
- The French case missed the regular plural `membranes` for `membrane`.
  Its reviewed permeability alias already matched; segmentation, embeddings,
  and fusion were not involved in this lexical-only fixture. The shorter art
  distractor then won BM25's length normalization.
- A reduced-weight (0.65 term-frequency) Latin accent/regular-s fallback now
  matches that plural. Exact spelling retains full weight. Protected endings
  (`ss`, `us`, `is`, `ous`), identifiers, non-Latin tokens, and captured text are
  unchanged. This is not translation or full morphology; accent collisions and
  irregular inflections remain limitations.
- Expanded to 15 authored cases covering six languages and multiple disciplines:
  first BM25 **8/15 → current 15/15**, MRR **0.667 → 1.000**. Recall@3
  **12/15 → 15/15**. Each case has only two candidates; these deliberately small
  diagnostic fixtures are not independently judged or representative corpora.
  Japanese uses explicitly separated tokens; general Japanese segmentation is
  not implemented. No multilingual embedding improvement is claimed.

A live smoke run for a generic microfluidic hydraulic-resistance query returned
six candidates, captured two readable sources, and stopped at its two-read
budget (about 6.4 active seconds in that run). This verifies bounded execution;
it does not measure scholarly validity or a general search-quality improvement.

Targeted tests cover budget reservation, source loops, multi-hop traversal,
approval defaults, pause/resume without repeating a completed search, provider
failure, saturation, copied evidence, untrusted document text, exact terminology
locations, account isolation, CSRF, persistence, report filing, and map staleness.

Next milestone: a larger, independently reviewed cross-domain retrieval corpus,
then one scholarly citation adapter with forward/backward citation coverage and
multilingual ranking evaluated against that corpus.


## Development checkpoint — December 3, 2026

Current milestone: complete and validate bounded adaptive orchestration, retaining
Projects → Investigation, Serendipity, evidence dossiers, local models, and art.

Completed this continuation: fetch outcomes persist before cooperative pause;
in-flight interrupted reads retry with their previously reserved budget retained;
canonical URL and normalized-query task identities; edited queries discard stale
hits and reject duplicate directions; startup/export failures become resumable;
engine lock releases even if client cleanup fails. No new provider or model.

Relevant files: `adaptive_research.py`, `research_retrieval.py`, `server.py`,
`tests/test_adaptive_research.py`, `tests/test_adaptive_api.py`,
`tests/test_research_retrieval.py`, `tests/benchmark_retrieval.py`.
Existing UI lives in `web/adaptive.js`; no redesign in this continuation.

Verified: final full regression **278 tests passed** (71.1 seconds), plus the
Node HTML/JavaScript suite. This continuation's
14 adaptive executor/store tests, 5 HTTP integration tests, and 6 retrieval
checks pass. Recovery tests simulate process loss and reopen persisted SQLite
state; API tests inject startup/export failures and verify retry without fetching
completed sources again. Domain fixtures include manuscripts, biology, computing,
and textile chemistry. Existing desktop and 390px mobile checks passed, with no
horizontal overflow or browser console errors. Live engineering smoke artifact
records 2 captured sources, 1 search, and a respected 2-read budget.

Final mobile reload rechecked the rebuilt HTML at 390px: document width equaled
scroll width (375px excluding scrollbar); console error list was empty. Normal
Windows launcher restarted successfully on port 8765. No known failing checks.
All three sharing ZIPs passed CRC and full byte comparisons (41 files each);
no personal archive, database, environment, or runtime directories are included.
The cloud bundle contains only a placeholder `cloud.env.example`, no credentials.
Native macOS execution remains untested on this Windows host; launcher regression
tests passed. The normal application page also reports its engine connected. Logs/fixtures live only in ignored `.allusion/` and
are excluded from sharing distributions.

Exact next task: evaluate a larger independently reviewed
retrieval corpus before adding one scholarly citation adapter. Automated
contradiction judgments and image/folio verification remain unimplemented.


## Refining a saved investigation

In a project's Sources & searches, expand **Project question & searches** and choose **Refine this direction**. Select narrow, redirect, challenge, or expand, then write the specific next question. **Prepare refinement** stores a plan without calling search providers; **Start approved research** is the separate execution approval.

Refinements use the existing adaptive queue and `ResearchMemory`. They keep the original objective, parent and ancestry, current project constraints, checked vocabulary, observed terminology with provenance, source references, recorded open directions and limits, and snapshots of claim assessments. The intent selector records the researcher's choice; it does not invent an interpretation or verify a claim. Changing direction does not overwrite the governing project question. Subsequent reports retain actual executed queries and descriptive, extractive search titles.

Existing project captures are reused when encountered. Matching successful parent queries reuse saved hit cursors. Historical repeats without a reusable cursor are deferred for explicit review. Failed provider requests remain retryable. Source references and reused captures are not counted as new independent evidence. A moved, removed, or changed inherited report, or changed compass/claim review, requires preparing the refinement again before execution.

Child reports are ordinary project reports: organization, passage review, Serendipity context, JSON/HTML exports, and human assessments use the existing workflows. Original reports are not rewritten to backfill lineage. Older investigations receive display labels from recorded searches; no parent relationships are guessed. Refinements with no new captures still save their search record and unresolved directions after execution.
