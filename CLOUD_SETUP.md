# Allusion on an always-on cloud server

This deployment runs on the cloud server's CPU, memory, and storage. Your own
computer can be off. A powered-off machine cannot supply processing. Nothing
has been deployed or purchased by preparing these files.

## What to provision

Use a Linux VM with Docker Engine and the Compose plugin, a persistent disk,
and a domain/subdomain pointing to its public IP. The full-precision evidence
model alone reached about 2.04 GiB of process memory in local validation; a
2 GB server is insufficient for this feature. Allow additional headroom for the
web server, embedding model, PDFs and concurrent readers, then measure your
workload. First evidence assessment downloads about 1.13 GB of model files.
No GPU or paid model API is required. Hosting and domain charges are paid to
the providers you choose.
This release runs one research job at a time and limits each recipient to
20 accepted research runs per rolling hour. It is intended for a small,
invited group, not an anonymous public search service.

Allow inbound TCP 80 and 443. Restrict SSH to your administration IP. Do not
publish port 8765. Do not attach cloud IAM roles, credentials, private service
networks, or sensitive host mounts to this crawler. Configure your provider's
outbound firewall to deny private, loopback, link-local, and metadata networks;
allow public HTTPS/HTTP and your DNS resolver. The app retrieves untrusted web
content and PDF documents, so network isolation and dependency updates matter.
Source downloads also reject private/reserved addresses, pin each connection to
a validated public IP, re-check redirect destinations, and cap data at 12 MB.

## First deployment

Upload and extract `Allusion-Cloud.zip` on the VM, then open its `Allusion` folder.
It contains an explicit allowlist of application files, without your local
research archive, recipient keys, owner key, or environment.

```sh
cp deploy/cloud.env.example .env
# Edit .env: replace research.example.com with your actual DNS hostname.
docker compose config --quiet
docker compose build
docker compose run --rm --no-deps allusion python access_control.py init
```

Save the printed owner key privately in your password manager. It appears once;
the server stores only its hash. Initialization refuses to overwrite existing
keys. The command creates the persistent data volume before the service starts.

```sh
docker compose up -d
docker compose ps
```

Caddy requests and renews HTTPS certificates for the configured hostname.
DNS must point to the VM and ports 80/443 must be reachable. Open your HTTPS
site's `/admin` page and enter the owner key. Create one key per person and
share the website URL and their recipient key privately. Recipients need only
a browser. Keep the owner key and this cloud package to yourself.

## Owner dashboard and privacy

The dashboard shows submitted questions, recipient labels, UTC-backed timestamps,
source preferences, run status, and reports. Filter by recipient or question;
page through older activity. Completed reports can be opened and downloaded.
Block a recipient temporarily, restore them, revoke their key permanently, or
pause all access. Authorization is checked on each API request; active research
stops at its next progress checkpoint. Downloaded reports cannot be recalled.

Recipients see the owner-visibility notice before entering a key and beside the
research form. Only questions submitted to this service are tracked. Locally
imported reports and device/browser history are not uploaded. Questions are
sent to the external search provider as part of research. Labels identify keys,
not verified people: shared keys share both attribution and report access.

History starts with new shared requests after this update. Older reports still
have their previous ownership rules, but are not retroactively inserted into
the activity log. The SQLite history and report archive persist until you remove
them as host administrator; establish a retention policy with your recipients.

## Persistence, updates, and recovery

The `allusion_data` volume holds `.allusion/access.json`, `.allusion/history.sqlite3`,
and `research_archive`. Keep this volume across upgrades and redeployments.
Never run `docker compose down -v` unless you intend to destroy stored data.
Run only one Allusion container against the volume. Back up the whole `/data`
directory while the app is stopped so the SQLite file and ownership map agree:

```sh
docker compose stop allusion
docker compose cp allusion:/data ./allusion-backup
docker compose start allusion
```

Keep backups private and encrypted using your provider's storage tools. Test
restoration before relying on them. To restore on a stopped, already-created
container, copy the backup's contents to `/data/`, preserve UID 10001 ownership,
then start it. A missing access file prevents shared startup; it never silently
switches to unrestricted mode. In-flight work after a restart is marked
`interrupted`; it is not automatically re-submitted to external services.

To update application files, retain `.env` and all volumes, then run
`docker compose build --pull` and `docker compose up -d`. Configure the VM to
start Docker at boot. `restart: unless-stopped` restarts exited containers;
a health check marks an unhealthy container but does not itself restart it.
Use your host's monitoring to alert on unhealthy services, disk space, and backups.

## Historical sources

The composer can seek primary or secondary historical sources. That choice runs
six complementary searches, adapts primary searches to historical context, merges
duplicate results, and balances topic relevance with coverage across sites. The
source limit caps downloads. Expect longer runs than the general search mode.
The result filter narrows the displayed candidates. All selected candidates stay
in exports, with discovery queries and available publisher metadata.
Labels use document identity and metadata alongside text, with visible
reasons, not authentication of a document or guarantees of historical accuracy.
Unclassified sources may still be relevant. Check author, date, provenance, and
whether the page reproduces an original item or discusses one. A later memoir
can be primary testimony; an old document can be secondary for another question.
PDF format and an archive domain alone do not determine the classification.

References: [Library of Congress source guidance](https://ask.loc.gov/faq/303148),
[Docker Compose services](https://docs.docker.com/reference/compose-file/services/),
[Caddy HTTPS](https://caddyserver.com/docs/quick-starts/https).

## December 2026 reliability update

Python **3.11.5 or newer** is required by the patched dependencies; Python 3.12 is recommended. Close the existing Allusion launcher before replacing application files, then launch the updated copy. An older server without installation identification must be restarted; the launcher will not open a second ambiguous engine. Updated installations keep research outside the private `.venv`. An incompatible old environment is preserved under `.venv-python-backup-*` before replacement. Broken dependency imports trigger one bounded repair.

The optional evidence model remains a separate ~1.13 GB download. Ordinary searches do not load it. In a project, open **Investigation → Local evidence model · setup & recovery** for preparation status. Failed initialization waits one minute before another attempt; captured sources remain safe. Model setup is reported by phase, not an invented percentage.

The application container now defaults to a 4 GB memory limit instead of 1 GB, which was insufficient for evidence assessment. Set `ALLUSION_MEMORY_LIMIT` in `.env` to adjust it. Provide additional host memory for the operating system and Caddy; concurrent PDF and model work may require more. This is a configuration safeguard based on local measurements, not a measured cloud capacity guarantee. The Docker build context explicitly includes required application modules while excluding private research, models and credentials. This milestone checked packaging and configuration statically; an actual Docker deployment still needs validation.

To begin an investigation, create a project, enter an ordinary question, choose **Prepare research**, review its suggested directions, and start. Scope and vocabulary are optional. A quick-search report can continue directly into a project. Machine abstention means no usable decision; it does not mean a claim is false.

