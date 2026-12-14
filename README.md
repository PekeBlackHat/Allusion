<p align="center">
  <img src="assets/allusion-medieval-tree.png" width="210" alt="Allusion’s illuminated golden tree with olive leaves">
</p>

<h1 align="center">Allusion</h1>

<p align="center">
  <strong>Follow a question from its first source to the passage that changes your mind.</strong>
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="#your-first-investigation">First investigation</a> ·
  <a href="#finding-connections">Finding connections</a> ·
  <a href="#living-binding">Living Binding</a> ·
  <a href="#development">Development</a>
</p>

Allusion is a standalone research workspace for searching the public web, bringing
your own sources into a project, and testing ideas against exact passages. Each
saved report grows a leaf on a manuscript-inspired tree. Follow a branch back to
an earlier question, compare two collections, or record why you revised a claim.

**Start with a question.** For example, *How did cities decide which streets to
light first, and whose accounts challenge the official reasons?* You could start
with council minutes, add a historian’s interpretation, then compare both with
letters from residents. Each claim can retain the passages that support or challenge it,
your assessment, and the questions you still have.

## Quick start

[Download the source ZIP](https://github.com/PekeBlackHat/Allusion/archive/refs/heads/main.zip)
and extract it, or clone the repository.

```sh
git clone https://github.com/PekeBlackHat/Allusion.git
cd Allusion
```

| Platform | Start Allusion from the project folder |
| --- | --- |
| Windows | Double-click **Start Allusion.cmd** |
| macOS | Double-click **Start Allusion.command** or run `bash "Start Allusion.command"` |
| Linux | Run `python3 bootstrap.py` |

Use **Python 3.11.5 or newer**. Python 3.12 is recommended. The launcher
creates a private `.venv`, installs the core dependencies on first use, and
opens Allusion in your browser. The default address is [127.0.0.1:8765](http://127.0.0.1:8765/).
If that port is busy, use the address printed in the terminal. Keep the
terminal open while you work. Press **Ctrl+C** to stop the server.

First setup and public searches require internet access. Semantic comparison
may download model files on first use. Inference runs on the computer hosting
Allusion. No model API key is required. See the [setup guide](SETUP.md) for
Python installation, launcher troubleshooting, and shared access.

## Your first investigation

1. **Ask a question.** Under **Search options**, choose **Follow the subject**
   for a concept or **Follow the words** to track wording across contexts.
   Put an exact phrase in double quotes. Choose **Seek primary sources** or
   **Seek secondary sources** when the source’s role matters.
2. **Inspect the report.** Open **Why this source?** to check the evidence
   behind a classification. Use **All candidates** to see what was excluded
   or unavailable. A primary source can still be unreliable.
3. **Build a project.** Open **Projects** and choose **New empty folder**. Drag saved
   reports from **Unfiled research** into it, or use **Move selected…**.
   Use **Add research** to bring in a public URL, a text-based PDF, or a
   pasted excerpt. You can also look up a Chicago citation. Review the
   match before treating it as evidence. Scanned pages need OCR beforehand.
4. **Follow a leaf.** Opening a project takes you to its tree. Select a leaf
   and choose **Open saved report**. **Saved reports** opens the project workspace, where
   you can search saved material, investigate a claim, or build a map.
5. **Test an explanation.** In **Investigation**, enter a question and choose
   **Prepare research**. Review the directions before starting a run. You can
   attach passages as support, challenge, or context and record your own
   assessment. **Refine this direction** keeps the parent investigation intact.

[Organizing projects](PROJECTS.md) · [Evidence review](INVESTIGATION.md) ·
[Adaptive research and retrieval limits](ADAPTIVE_RESEARCH.md)

## Finding connections

| What you want to do | Where to go | What happens |
| --- | --- | --- |
| Find new material around one collection | **Saved reports → Serendipity map** | Compares passages across 1–30 saved items and can follow leads into public papers, repositories, and PDFs. |
| Bring collections together temporarily | **Compare folders → Prepare Graft** | Saves a snapshot of 2–8 populated folders, up to 30 items total. Reports stay in their original projects. |
| Look for overlooked passages from one leaf | Confirm the starting leaf, then **Run Hunt** | The Panther’s Hunt compares captured text locally within the selected Graft. It performs no web search. |

A Graft is ready when you can see the starting leaf and **Run Hunt**.
You can change that leaf before searching. A Hunt separates
new cross-folder leads, new within-folder leads, and earlier comparisons under
**Revisit**. It can return no qualifying connection. Open both passages to
inspect their wording and locators before deciding whether to keep a lead.

**A kept lead is still unverified.** Similar language, a shared citation,
or two websites repeating one account can suggest a question. Establishing
independent evidence and judging the claim require review.

[Serendipity methods and coverage](SERENDIPITY.md) · [Grafts and the Panther’s Hunt](CONCORDANCE.md)

## Living Binding

Turn on **Living Binding** at the top of the tree to explore your project
as an illuminated manuscript. Switch back in place, or use **Tree settings → Reduce motion here**. You can reach the research through text controls, too.

| In the manuscript | What you can inspect |
| --- | --- |
| Binding Serpent | **Question lineage** follows recorded earlier questions and refinements. |
| Bearded Graft Hybrid | A prepared scope is ready for a Hunt. The winged Pinwheel is an ornamental visitor. |
| Winged Readers | **Open both passages** unfolds a pair of captured texts for comparison. |
| Central Root Bearer | In **Saved claims**, compare a claim with its source. **Examine the reasoning** opens the Third Face for notes and unresolved evidence. |
| Crowned Manticore | **Revise with a reason** preserves the earlier wording, your reason, and any evidence you link. |
| Five-headed Hydra | **Record competing explanations** groups claims around one observation. Crossed necks point to a shared source. Open the book marker to see how each explanation uses it. |
| The Root That Eats Itself | **Source trails** traces a documented citation back to an earlier work in the same chain. A loop alone says nothing about whether the claim is true. |

## Saving, sharing, and privacy

- **Share a report.** Export HTML for reading, Markdown for editing, JSON for
  reopening, or CSV for the source list. **Print / Save PDF** uses the browser’s
  print dialog. Review exports for quotations, notes, and research context before sharing.
- **Read offline.** Open `Allusion.html` and choose **Open a saved report**
  to read an exported JSON file. Keep the file for later sessions. Live search, extraction, and project storage require the Python server.
- **Keep a local library.** Back up `research_archive/` and `.allusion/`
  together. They live in the project directory by default. Set
  `ALLUSION_DATA_DIR` to choose a different data directory. Keep both folders private.
- **Understand network use.** Public searches send queries to search providers.
  Web-enabled discovery can use terms from saved passages. Publishers receive
  requests for the pages and documents Allusion retrieves.
- **Host for others.** Shared mode supports recipient keys and an owner
  dashboard at `/admin`. The owner can see submitted questions, run status,
  and saved reports. Revoking access cannot recall downloads or disable an
  independent installation. See [cloud deployment](CLOUD_SETUP.md),
  [privacy](PRIVACY.md), and [security](SECURITY.md).

**Upgrading from a version with Dispatches?** Stop the old server before
updating. On first startup the new server archives saved editions and settings
under `.allusion/retired/dispatches-v1/`. The news feed has been retired.

## Development

The main browser app runs on [server.py](server.py). [allusion.py](allusion.py)
handles web research, [adaptive_research.py](adaptive_research.py) plans
investigations, and [concordance.py](concordance.py) compares saved collections
using the [passage index](passage_index.py).

The checked-in `Allusion.html` includes the interface, illustrations, and fonts.
Edit the template, scripts, and styles in [web/](web/) or the artwork in
[assets/](assets/), then rebuild with `python build_html.py`.

For manual setup, activate a Python virtual environment and run the following
from the repository root.

```sh
python -m pip install -r requirements-core.txt
python server.py
```

| Task | Command |
| --- | --- |
| Search from the terminal | `python allusion.py "Early electric street lighting" --source-focus primary --max-results 8` |
| Build the Windows and macOS setup ZIP | `python build_package.py` |
| Build the cloud deployment ZIP | `python build_cloud_package.py` |
| Run the original Streamlit interface | `python -m streamlit run app.py` |

For the full test suite or Streamlit, install `requirements.txt`. The interface
tests also require Node.js. The browser application itself needs no Node build step.

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests
node tests/test_html.mjs
node tests/test_atmosphere.mjs
```

Both packaging scripts write to `dist/`. Rebuild the HTML first if you changed
the interface. Keep personal reports, recordings, credentials, and model caches
out of distributions.

[Roadmap](ROADMAP.md) · [Manuscript artwork and reuse terms](assets/arbor-bestiary-notices.md) ·
[Binding artwork](assets/binding-artwork.md) · [Typography](assets/artwork.md)
