# Allusion: start here

1. Extract the entire **Allusion-Windows-Mac.zip** to a folder you want to keep.
2. On Windows, double-click **Start Allusion.cmd**. On Mac, double-click
   **Start Allusion.command**.
3. The launcher finds Python 3.11.5+, creates `.venv` inside this folder, installs
   the research dependencies, and opens Allusion in your browser.

If Python is missing, the launcher offers to install Python 3.12 through Windows
Package Manager. You can decline and install it yourself from
https://www.python.org/downloads/windows/. Python's package is listed in Microsoft's
[WinGet repository](https://github.com/microsoft/winget-pkgs/tree/master/manifests/p/Python/Python/3/12).
The first setup requires internet access. It does not change your system Python
packages, add a startup task, or install a background service. Keep the launcher
window open while using the app; close it or press Ctrl+C to stop the server.
Subsequent launches reuse the environment unless dependency requirements change.

On Mac, the launcher looks for an existing Python installation. If none is
available, it offers to open [Python's Mac downloads](https://www.python.org/downloads/macos/).
Install Python 3.12, then open **Start Allusion.command** again. Python's universal2
installer supports both Apple Silicon and Intel; Allusion installs dependencies
for the recipient's own machine. If Python reports certificate errors, run
**Install Certificates.command** in the Python folder inside Applications.

If macOS blocks the downloaded launcher, inspect the files and use **System
Settings → Privacy & Security → Open Anyway** for this launcher if you trust its
sender. No system-wide security changes are needed. If extraction loses its
executable permission, open Terminal, type `bash ` (with a space), drag **Start
Allusion.command** into the Terminal window, and press Return.

Linux users can run `python3 bootstrap.py` in the extracted folder with Python
3.10+ installed. A CMD file itself runs only on Windows; the two launchers use
the same application and setup script. Mac launches still need a real-device
smoke test; packaging checks on Windows do not prove every Mac configuration.

## Send a copy

Share **dist/Allusion-Windows-Mac.zip**, not just a launcher or HTML file. The
recipient extracts the whole ZIP and chooses their operating system's launcher.
The package contains the app and setup instructions, but no saved research,
account keys, Python environment, or downloaded models. Do not zip your working
app folder yourself. If your email provider blocks ZIPs containing scripts or
the attachment is too large, upload this same ZIP to a file-sharing service and
email its download link instead.

The first Serendipity map also downloads the local embedding model. Research and
maps use the recipient's computer; your computer can be off. Each recipient has
their own history. Local copies do not provide remote owner history or revocation.

The first proposition-level evidence assessment downloads a separate local
multilingual model (about 1.13 GB). Its validation process peaked around 2.04 GiB
of memory, in addition to other apps. Model scores remain provisional and the
interface distinguishes a neutral evidence assessment from a withheld decision.

Reports are stored in `research_archive` next to the app. Export HTML for reading,
JSON for reopening in Allusion, Markdown for editing, or CSV for a source list.
Use Print / Save PDF to print a report. Standalone `Allusion.html` is a report
reader; a browser cannot install a Python environment by itself.

After researching, choose **Explore this direction** on a suggested question, or
type your own follow-up in the composer. The current exploration supplies context;
**Start fresh** clears it. Optional interests apply only to that research branch.
Use **Read & investigate** inside a source to select a passage and research it.
Saved reports remember the trail so you can pick it up again later. Suggestions
are extracted from source text and include citations; they are not factual answers.

## Revocable shared access (owner setup)

An independent local installation cannot be remotely revoked. Only share a hosted
service URL and recipient key when you need ongoing control of access. Do not
send this full local-install ZIP to someone whose independent copy you expect
to disable later. Previously downloaded reports cannot be recalled.

1. On the machine that will host the research service, run
   `.venv\Scripts\python access_control.py init` (or the matching Python command
   on your host). Save the displayed owner key privately; it is shown once.
2. Run `.venv\Scripts\python server.py --shared`. For local testing, open
   `http://127.0.0.1:8765/admin` and enter your owner key.
3. Create a separate recipient key for each person. The `/admin` panel can revoke
   one key permanently, or pause/restore all recipient access. Authorization is
   checked on every research, job, and report request. Revocation interrupts an
   active research run between source fetches, not in the middle of a network call.
4. For actual remote use, deploy behind an HTTPS reverse proxy on a host you
   control. Run `server.py --shared --public-url https://YOUR-ACTUAL-DOMAIN` using
   your real origin. Forward the original Host header. Keep the Python listener
   private on 127.0.0.1 and expose only the HTTPS proxy. Add rate limits at the
   proxy. This project does not provision a host or register a domain for you.
5. Share that HTTPS URL and the recipient key privately. Recipients need only a
   browser for this mode. They do not need the local installer or Python.

For an always-on cloud deployment, use the separate **Allusion-Cloud.zip** package
and CLOUD_SETUP.md from the project. The cloud server uses its own hardware.
Shared users are told that the owner can view questions and saved reports. The
owner dashboard includes research-history filters, report viewing, and temporary
block/restore as well as permanent revocation. Its SQLite history is stored at
`.allusion/history.sqlite3`; include it in private backups.

The private `.allusion/access.json` stores token hashes, revocation settings, and
report ownership. Back it up on the host and exclude it from downloads and source
control. Run one server process against that file. Existing local reports are not
automatically assigned to shared recipients. Never share your owner key.


Research folders: in **Your tree & library**, select related saved reports and create a folder or move them into one. **Open folder map** pools their evidence into a separate Serendipity map (up to 30 reports). Folder maps can be cleared, rebuilt, and downloaded as HTML/JSON. Removing a folder keeps its reports. See [SERENDIPITY.md](SERENDIPITY.md#research-folders).


## Bring your own sources

Create or open a folder in **Your tree & library**, then choose **Bring your own
evidence**. Paste a Chicago citation and select **Find the cited source**. Review
possible matches for author, title, year, and edition before choosing one. Lookup
sends the citation to public search; results are suggestions, not verified matches.
If no readable public copy exists, supply a text PDF (up to 8 MB) or paste an
excerpt. Citation text alone is not enough to map. Scanned PDFs need OCR first.

Enter the research question the source addresses, and optionally record its
creator, original date, edition/translator, printed page or archive reference,
and primary/secondary role. Your notes remain distinct from automated assessment.
Choose **History project** in the search composer or source form to request
historical document/interpretation searches even for an ambiguous topic.

**Add source to folder** saves the evidence and marks an existing map stale.
Open the folder map and build/rebuild it to compare your sources with other
saved research and public discoveries. Imported sources retain their citation and
provenance in reports and map evidence. PDF page numbers are file page numbers;
enter printed pagination or foliation separately. Only extracted text is stored,
not the original PDF. Keep your original files separately.


## Project workspace

See [PROJECTS.md](PROJECTS.md) for adding sources, dragging research into projects,
right-click menus, and the Serendipity map. Existing folders appear as projects.
After updating, restart the launcher and reload the browser to use the updated
server and interface together.


### If another app uses port 8765

The launcher automatically tries the next available local port and prints the
correct browser address. Follow that address instead of an old bookmark. It
leaves other applications running. Windows launchers also accept options such
as `"Start Allusion.cmd" --port 8800`.

## December 2026 reliability update

Python **3.11.5 or newer** is required by the patched dependencies; Python 3.12 is recommended. Close the existing Allusion launcher before replacing application files, then launch the updated copy. An older server without installation identification must be restarted; the launcher will not open a second ambiguous engine. Updated installations keep research outside the private `.venv`. An incompatible old environment is preserved under `.venv-python-backup-*` before replacement. Broken dependency imports trigger one bounded repair.

The optional evidence model remains a separate ~1.13 GB download. Ordinary searches do not load it. In a project, open **Investigation → Local evidence model · setup & recovery** for preparation status. Failed initialization waits one minute before another attempt; captured sources remain safe. Model setup is reported by phase, not an invented percentage.

To begin an investigation, create a project, enter an ordinary question, choose **Prepare research**, review its suggested directions, and start. Scope and vocabulary are optional. A quick-search report can continue directly into a project. Machine abstention means no usable decision; it does not mean a claim is false.


### Removing a local installation

Stop its launcher first. Back up `research_archive` and `.allusion/access.json` if you want to retain research or shared-access settings. The app installs no background service. Its private `.venv` and `.allusion/models` contain reinstallable dependencies and model downloads; deleting the entire application folder also deletes research stored there unless you configured `ALLUSION_DATA_DIR`. Keep that separate data directory if it is still needed.
