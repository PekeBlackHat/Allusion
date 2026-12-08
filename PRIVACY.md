# Privacy Policy

Allusion is designed around a simple principle:

> Public information only.

## What Allusion Accesses

* Public webpages
* Public repositories
* Public documentation
* Public research papers

## What Allusion Does Not Access

* Emails
* Contacts
* Calendars
* Private files
* Private cloud storage
* Private databases
* Social media accounts
* Content behind logins

## Authentication

Shared deployments use an owner key and individual recipient keys. The server
stores SHA-256 hashes of those randomly generated keys, not the original values.
The browser keeps a recipient key in session storage until sign-out or the end
of that browser session. The owner dashboard keeps its key in page memory.

Allusion does not attempt to bypass authentication systems.

## Data Storage

Local installations store reports on the user's machine. Shared deployments
store reports on the host's persistent disk. The service owner can see submitted
questions, recipient labels, submission times, source preferences, run status,
and saved reports. This is disclosed before shared sign-in and beside the
research form. Activity is attributed to an access key, not a verified identity.

Questions are sent to the search provider (DDGS and its search backends), and
source pages are fetched from their publishers. Do not submit sensitive questions
unless you are comfortable with those disclosures. No device/browser history is
collected. Imported JSON reports stay in the browser and are not uploaded.

Serendipity maps send the chosen question and phrases extracted from its source
passages to OpenAlex and public-web search providers. The map also retrieves
selected public pages, PDFs and linked source documents. Semantic comparisons
remain local to the computer running Allusion; no source passages are sent to a
language-model service. This uses only the selected report, not browser history
or unrelated account research. Map exports retain evidence and discovery routes.

Follow-up searches can include the original research subject, recent question
context, your explicitly entered interests, and a passage you choose to
investigate. Those search terms go to the search provider. Trails and interests
are stored with reports, are visible to the shared-service owner, and are included
in report exports. Memory is scoped to an exploration and its branches; fresh
explorations do not inherit it. Suggestions are extracted locally from source
text and are not sent to an external language-model service.

Shared history begins when this feature is installed; old reports are not
retroactively added to the activity log. Activity and reports remain until the
host administrator removes them. Ask the host about retention, backups, and
deletion. Revoking access does not erase downloaded reports or historical records.

## User Responsibility

Users are responsible for ensuring that any data collected complies with applicable laws, website terms of service, and organizational policies.

## Summary

Allusion is a public-web research tool.

It is intentionally designed to avoid access to private information.


Research folder names, report membership, and derived folder maps are stored in the archive’s `.research-folders.sqlite3` database. Shared recipients can access only their own folders and reports. Back up this database with the archive to preserve organization. Folder mapping uses the selected reports’ questions and source-derived phrases for the existing public-web and scholarly searches; folder names are not used as search queries. Local report text is embedded locally (on the server in shared mode). The downloadable installation packages exclude this database and saved research.

Personal branch names are stored in the same folder database and included in map exports. They are display labels, not search terms or model input. Clearing a map retains these names for matching evidence on a later rebuild; removing the folder removes them.

Folder discovery can combine source-derived clues from two different reports into one public search query. These combined terms go to DDGS search backends and OpenAlex; citation queries send public scholarly record identifiers. Full source passages continue to be embedded locally. The saved map and exports retain both original questions and their supporting passages.


## Sources you supply

Citation lookup sends the entered bibliography/footnote text to public search
providers. Choosing a suggested address does not save or verify that source.
Adding a source saves extracted text, supplied citation, provenance notes and
source-role annotation to your archive. Uploaded PDFs are parsed on the computer
running Allusion; only extracted text and page information are retained. On a
shared service this is the host computer and the service owner can view the saved
source. No import automatically starts a map or searches the uploaded text.
When you explicitly build a folder map, the folder's research questions and
selected source-derived phrases are sent to search providers; embeddings remain
local to the host. Report and map exports include supplied provenance and evidence.
Independent-install ZIPs exclude all imported sources and other saved research.

Structured-hypothesis review reads the selected project's saved evidence locally.
Starting its investigation sends source-derived proposition text and evidence-gap
queries to the existing public search and scholarly providers. Proposition-level
inference runs locally on the hosting computer using a pinned model downloaded
from Hugging Face; research passages are not sent to a model API. The private
project database retains hypotheses, captured quotations, provisional assessments
and per-run model caches. Evidence dossier and map exports can include these
materials. Sharing installation ZIPs excludes them and the model cache.
