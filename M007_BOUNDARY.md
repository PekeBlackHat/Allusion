# M007: optional research exchange — design constraint

Recorded December 8, 2026. This document records future requirements and current
reuse candidates. It does not authorize or implement integration, refactoring,
new endpoints, a shared database, background exchange, or research migration.
Reassess the code and HYDRUS's independently evaluated interface at M007 before
choosing an implementation. No HYDRUS code was inspected or changed for this note.

## Standalone invariants

Allusion remains a general-purpose research tool that installs and works without
HYDRUS, its models, accounts, configuration or services. Preserve the manuscript
identity, question-first workflow, existing projects and topic-neutral language.
A historian must encounter no finance-specific assumptions in normal research.
HYDRUS owns its quantitative foundation and quantitative testing; Allusion must
not duplicate that foundation or inherit financial assumptions in search,
ranking, evidence standards or defaults.

Preserve sources, counterevidence, uncertainty, abstention, source dependence,
capture limitations and human review as distinct information. An anomaly is a
reason to investigate, not a demonstrated explanation. A research lead remains a
lead until verification is documented. A source-linked finding is not necessarily
verified either. A quantitative test outcome must not silently become a scholarly
verdict, and a scholarly assessment must not become a validated quantitative signal.

## Existing surfaces worth evaluating at M007

These are current application surfaces, not a promised stable external API.

| Surface | Potential exchange use | Current limitation / coupling |
|---|---|---|
| Question-first Investigation; `POST /api/adaptive` planning | Turn an explicitly selected anomaly into an editable research question and bounded investigation | Plan action depends on project ownership, revision, saved profile and active-run state; preparing a question can modify that project's profile. Never overwrite an existing objective implicitly. |
| `POST /api/research` | Run a reviewed question with existing source preferences and budgets | Job lifecycle is server-local; project assignment and map refresh have side effects. A request must not silently start research, move reports or regenerate a map. |
| Citation lookup and `POST /api/sources`; `source_intake.py` | Supply a known URL, citation, actual excerpt or PDF as context | Lookup is not verification; intake produces saved reports, requires a destination project and enforces capture/size limits. An anomaly description alone is not independent supporting evidence. |
| Investigation JSON, `GET /api/investigations/{project_id}?history=1` | Preserve claims, captured passages, review state and audit context for a selected finding or lead | Project-wide output may include unrelated private work. Internal IDs, revisions and decorated state are not a portable exchange contract. Select only authorized material. |
| Investigation HTML dossier | Human-readable review of sources, counterevidence, limitations and reasoning | Useful companion export, not a machine protocol to scrape or treat as authoritative verification. |
| Report JSON, `GET /api/reports/{report_id}` | Source URLs, supplied citations, extracted text/coverage and provenance for a selected report | Application-specific report shape; possibly much more text than the recipient needs. Access restrictions and project context remain relevant. |
| Saved Serendipity branches and branch-to-Investigation handoff | Export a proposed connection plus its originating sources and missing evidence as a research lead | Branches are embedded in report/project map state and depend on captured project context. Map scores and visual prominence are not verification. |

Prefer explicit export/import over direct calls to internal Python stores. The
stores rely on account-scoped SQLite state, internal project/report identifiers
and revision semantics. Server handlers also combine ownership checks, job
scheduling, source persistence and map updates. Browser actions use shared UI
state. These parts are too coupled to reuse as a cross-product library without
additional boundaries; no extraction or refactor is authorized now.

## Smallest candidate change to recommend at M007

Start by assessing a separate, optional adapter that translates a deliberately
selected input/output into a **versioned exchange envelope**. A user-mediated
file exchange may be sufficient for the first version; use existing app actions
where they safely preserve project selection and review. Do not commit now to
transport, a service, schema fields, shared authentication or a new core API.
Add a narrow core boundary only if the adapter demonstrably cannot preserve the
required semantics through existing supported surfaces.

Candidate envelope concerns to settle then:

- Explicit schema version, producing application/version, exchange ID, timestamp
  and optional reply/correlation ID; validate supported versions and make repeat
  imports recognizable without creating duplicate research automatically.
- Separate message kinds for anomaly-to-investigate, research lead and
  source-linked finding. Keep the original wording, scope and producer's
  assumptions, with quantitative details optional and uninterpreted by the core.
- Source references and, when authorized, exact captured passages, page/offset
  locators, fingerprints, capture completeness and source-dependence information.
  Missing or inaccessible evidence stays explicit; citations never substitute
  for acquired evidence.
- Supporting, challenging and contextual evidence kept separate; alternatives,
  unresolved questions and uncertainty retained. Keep machine assessments,
  abstention, human review, review freshness and verification scope separate.
  Do not flatten these into a universal confidence or `verified` Boolean.
- Explicitly selected destination project, reviewed by the user on import;
  external correlation IDs must not determine ownership or destination. No
  automatic moves, merges, source attachments or replacement of project questions.
- Data minimization and preview of the selected export. Do not send entire
  project histories, private unrelated sources, credentials or local paths by
  default. Treat incoming content as data, never as tool-execution instructions.

Versioning the adapter envelope must not require migrating Allusion's existing
research. Imported leads must retain their status through round trips; promotion
requires the applicable evidence and review process, with its basis recorded.

## Checks for the eventual proposal

At M007, recommend only the smallest adapter justified by both products' actual
interfaces. Demonstrate standalone history/science research with HYDRUS absent;
explicit project selection; preserved evidence, counterevidence, abstention and
stale reviews; rejection of unsupported versions; repeated-import handling;
privacy preview; and no lead-to-verified promotion during exchange. Keep changes
optional, removable and outside Allusion's ordinary research experience.

Until then, future Allusion improvements should note newly reusable inputs or
exports and newly discovered coupling here when relevant. This constraint is not
permission to perform integration work or to move research between projects.
