# Investigations

Open **Your projects → a project → Investigation**. Start with an ordinary
question and choose **Prepare research**. Review the directions, then start;
formal claims and the research compass are optional. This workspace works with any topic; it does not
ship with the developer's historical research, claims, or source collection.

The steps below describe the optional evidence-review workflow. For multi-session
work, completed ordinary runs with unfinished directions offer **Prepare next
research round**. Earlier logs remain exportable, and continuing does not move
research between projects. See [ADAPTIVE_RESEARCH.md](ADAPTIVE_RESEARCH.md).

1. Save a research compass: your question, scope, and checked vocabulary groups.
   Use one group per line, separated by `|`. Variants can be translations,
   transliterations, historical spellings, or specialist terms. These are explicit
   researcher mappings, not automatic translations or entity merges.
2. Add a claim. Select association, comparison, analogy, description, influence,
   or causation. Optional mechanism fields describe agent, recipient, medium,
   boundary, initial/resulting state, and intervention in your own terms.
3. **Read across your project** searches all captured passages lexically.
   Optional local semantic comparison samples at most 512 passages, balanced
   across sources, and uses the same English-focused BGE model as Serendipity.
   Results retain exact quotation offsets, physical PDF page numbers, capture
   scope, and passage roles. Up to 24 candidates, at most four per source, are
   shown. A search hit never automatically becomes support or counterevidence.
4. Attach a passage as supporting, challenging, or contextual evidence. Record
   whether it concerns the exact object/edition/study, a parallel witness, a
   secondary account, or an unknown relationship. Evidence classes and original
   locators are explicitly researcher assessments. Citation text alone cannot
   supply a missing transcription or establish what an image depicts.
5. Run a proposed search for evidence, counterexamples, alternatives, prior
   scholarship, or chronology. Review/edit the query before sending it to public
   search. Returned research is saved in this project and logged with the claim.
   A completed search means retrieval finished, not that the claim was verified.
6. Save your assessment and reasoning. Supported/mixed/challenged assessments
   require appropriate attached evidence. Influence/causation additionally need
   current direct documentation from an exact witness (not just a catalogue or
   bibliography), and cannot pass a reversed cause/effect date check. These
   guardrails cannot determine whether the researcher's classification is true.
7. Export a standalone HTML evidence dossier (browser Print can save PDF), or
   JSON including the audit revisions. Dossiers preserve counterevidence, missing
   evidence flags, exact quotations, fingerprints, supplied citations, coverage,
   research queries, and researcher reasoning. Missing bibliographic details are
   not fabricated; supplied Chicago citations still need editorial checking.

Changing a claim, its evidence, its research compass, or completing a new search
preserves its previous assessment and marks it for re-review. Moving a source out of the project preserves the
saved evidence snapshot and marks the assessment for re-review. Claims can be
archived and restored. Saving uses revision checks so a second window cannot
silently overwrite newer work. Audit snapshots live in the existing account-
scoped folder database and are excluded from distributed ZIPs. Removing a project
removes its investigation with the project; source reports remain in the library.

## Connections to Serendipity

The map uses the research compass question as its default focus when no explicit
map focus is entered. Changing the compass marks a saved map stale. A branch's
**Bring this idea to Investigation** button prepares an editable analogy claim;
it does not silently classify or attach the branch as proof. External sources
must be added to the project before their captured passages can become evidence.

Mechanisms with at least two overlapping field descriptions appear under
**Compare your mechanisms**. These are comparisons of researcher-authored models,
not discovered proof of transmission, shared causality, or equivalent physics.

## Architecture audit and scope

| Component | Decision | Implementation |
|---|---|---|
| Public web/PDF retrieval | Retain | `allusion.py`, `public_fetch.py`; bounded reads and explicit extraction limits |
| Primary/secondary assessment | Retain | `historical_sources.py`; question-dependent heuristics, not claim verification |
| Account ownership and folder storage | Extend | `research_folders.py`, `investigation.py`; additive SQLite tables, optimistic revision checks |
| Passage provenance and duplicate captures | Extend | Reuse `passage_index.py`; exact saved passages and capture fingerprints |
| Hybrid passage retrieval | Build | `investigation.retrieve`; lexical retrieval, researcher vocabulary, optional local BGE |
| Cross-source discovery | Retain/extend | `serendipity*.py`, `server.py`; project compass focus and branch-to-claim handoff |
| Claim evidence graph | Build | Claims, typed relationships, evidence attachments and analytical mechanism comparisons |
| Adversarial investigation | Build | Editable counterevidence/alternative/precedent/chronology queries; completed-search trace; human adjudication |
| Research interface and dossier | Build | `web/investigation.js`, `web/investigation.css`; standalone HTML and audit JSON |
| Automatic multilingual translation | Defer | Explicit checked aliases work now; the existing embedding model is English-focused |
| Automatic manuscript/entity resolution | Defer | Exact/parallel distinctions are reviewed manually; aliases never merge objects |
| IIIF/image acquisition, OCR, image-text alignment | Defer | Requires dedicated acquisition, rights metadata and visual verification; no generated image substitutes for evidence |
| Automated entailment and contradiction judgment | Defer | Retrieval scores do not decide truth; no generative reasoning model is installed |
| DOCX/exhibition output | Defer | HTML/print and JSON dossier available; no claimed DOCX or curated image exhibition |

No 95% retrieval-accuracy or historical-certainty threshold is claimed. Regression
tests cover exact capture provenance, counterfeit passage rejection, parallel
witness and chronology restrictions, review invalidation, audit history,
ownership, stale revisions, HTML escaping, and history/biology/engineering/French
vocabulary retrieval. These are software correctness checks, not a substitute for
a held-out, manually adjudicated scholarly benchmark.

## Adaptive research

Investigation now includes bounded planning, source-link traversal, and source-derived follow-up directions. See [ADAPTIVE_RESEARCH.md](ADAPTIVE_RESEARCH.md) for budgets, validation, and limits. Passage retrieval now uses BM25 and reciprocal rank fusion.
