# Projects and the manuscript workspace

Existing folders now appear as projects. No archive migration is required.

- **Add research**, in the top bar, opens an existing project or creates one, then
  offers a link, text PDF, citation lookup, or source excerpt. Citation matches
  still need review; a citation alone is not readable evidence.
- Each project has **Sources & searches**, **Ask a question**, **Investigation**,
  and **Serendipity map**. Added sources display their supplied title and capture
  coverage. Find saved research by question or acquired source title; filter added
  sources separately from saved searches. Search does not make a new web request.
- Drag a saved research item's dotted handle onto a project card or a project in
  the sidebar. Native HTML dragging is also supported. The handle supports mouse
  and touch pointers. Right-click an item or choose **…** to open or move it.
- **Remove from project** moves the item to Unfiled research. It does not delete
  its report. Moving research marks affected saved maps stale.
- Select several items, then drag any selected handle to move the selection, or
  use **Move selected…** with a keyboard or touchscreen. Selection counts include
  items hidden by the current filter. **Select visible** adds only visible items.
  Create an empty folder with **＋** beside **Folders**, then drag research into it.
  Creating a folder never moves selected research silently.
- Moves change membership: each saved item belongs to at most one project. They
  neither copy nor delete report files. Evidence assessments and investigation
  histories remain in their original project; their existing availability checks
  still apply. A moved source does not automatically support another project's claim.
- **Undo move** restores the most recent move in this browser session. It survives
  navigation but not a reload. It refuses to overwrite newer project changes;
  in that case, refresh and move the items explicitly. Invalid drops and canceled
  dialogs change nothing. Escape cancels a handle drag or move dialog.
- Projects are flat, not nested. Maps still require 1–30 saved items. Moving a
  larger collection is allowed for organization, but it must be split explicitly
  before mapping. Items opened only from a local JSON file remain browser-local
  and are not eligible for server-side project mapping.
- Project questions save their results without rebuilding a map unless
  **Also rebuild the map after researching** is checked. Older clients retain
  their previous API behavior; the new client sends an explicit `refresh_map` flag.
- **Branches** and **List** show the same map connections and supporting evidence.
  The map only rebuilds when requested; its coverage limits remain inspectable.
- Open a project to enter its tree. Choose **All projects** for account-wide growth.
  Choose **Living Binding** below **Projects** in the sidebar to jump to the
  illustrated view. Pick a project when there is no active folder. On the
  tree, the switch beside Allusion changes views in place. **Saved reports**
  includes the JSON importer.
  **Compare folders** prepares a Graft. Choose a starting leaf and explicitly run a Hunt.
  The return arrow restores your original tree and leaf. In Living Binding, **Source trails**
  shows documented registry references for an investigation. A root opens only on a
  return to a work in the same trail. It says nothing about the truth of a claim.

The lapis panther and vermilion phoenix add color to the existing forest-green,
gold, and parchment identity. Their prompts and provenance are in
`assets/workspace-bestiary.md`. The animated Yale remains intact.

Restart Allusion after updating the application, then reload its browser tab.
The new library metadata and explicit map-refresh option require the updated
Python server, as well as the rebuilt HTML.

## Investigations

Open a project’s **Investigation** tab to test claims against exact source passages, record counterevidence, search for alternatives, and export an evidence dossier. See [INVESTIGATION.md](INVESTIGATION.md).

The project research desk links directly to continuation and source-access details,
claim review, and the existing Serendipity map. Its status comes from saved claims
and the latest research run; unfinished directions include proposed or deferred
work, not just approved tasks. **Vocabulary, comparisons & exports** reveals the
research compass, captured-passage comparison, dossier export, and local model
setup. These navigation actions never start research or turn a lead into a verified
relationship. The dossier is project-wide; report exports remain available in each
report. General web-provider credentials are not configured through this desk.


To continue one precise direction, expand an investigation's **Project question & searches**, then choose **Refine this direction**. The parent stays intact. Choose how the question changes, review the inherited context, and prepare a plan. Nothing is searched until **Start approved research**. Parent links and subsequent refinements appear beside saved investigations; the report's research lineage keeps the objective, evidence context, and open questions distinct.

To choose your own heading, open a saved report and select **Rename investigation** beneath its title. Save a name of up to 160 characters, or choose **Use automatic title**. Names are account-specific display metadata; they do not change the original question, evidence, source files, map validity, or research lineage.


## Empty folders and direct dragging

Use the **＋** beside **Folders** in the sidebar, or **New empty folder** in Your projects. Creation always starts with zero items, even if research is selected, and leaves your current view open. Drag an Unfiled sidebar entry or a saved research card onto a folder. Folder headings highlight as drop targets. Drag research back to **Unfiled** to remove its folder membership. The sidebar lists all unfiled items, rather than just the ten most recent.

Use the grip for pointer/touch dragging, or drag the row/card directly with a mouse. Selected library items can move together. Escape cancels a grip drag. **Undo move** restores the previous membership; right-click or the item menu supplies keyboard-accessible movement. The separate “Move saved research here” picker and report destination dropdown have been removed. Moving preserves report contents, provenance, and existing evidence assessments; affected project maps use their existing refresh rules.
