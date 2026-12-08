# Projects and the manuscript workspace

Existing folders now appear as projects. No archive migration is required.

- **Add research**, in the top bar, opens an existing project or creates one, then
  offers a link, text PDF, citation lookup, or source excerpt. Citation matches
  still need review; a citation alone is not readable evidence.
- Each project has **Research**, **Questions**, and **Serendipity map**. Imported
  sources display their supplied title and capture coverage. Questions lists
  research runs, rather than duplicating imported sources.
- Drag a saved research item's dotted handle onto a project card or a project in
  the sidebar. Native HTML dragging is also supported. The handle supports mouse
  and touch pointers. Right-click an item or choose **…** to open or move it.
- **Remove from project** moves the item to Unfiled research. It does not delete
  its report. Moving research marks affected saved maps stale.
- **Add saved research** offers existing items without the old selection/bulk-move
  toolbar. Items opened only from a local JSON file remain browser-local and are
  not eligible for server-side project mapping.
- Project questions save their results without rebuilding a map unless
  **Also rebuild the map after researching** is checked. Older clients retain
  their previous API behavior; the new client sends an explicit `refresh_map` flag.
- **Branches** and **List** show the same map connections and supporting evidence.
  The map only rebuilds when requested; its coverage limits remain inspectable.
- **Your tree** has its own destination. Its surprise progression is unchanged.
  **Dispatches** remains the news workspace, with its existing griffin and evidence
  checks. Setup, standalone HTML saving, and sharing are under **Settings & sharing**.

The lapis panther and vermilion phoenix add color to the existing forest-green,
gold, and parchment identity. Their prompts and provenance are in
`assets/workspace-bestiary.md`. The animated Yale and griffin remain intact.

Restart Allusion after updating the application, then reload its browser tab.
The new library metadata and explicit map-refresh option require the updated
Python server, as well as the rebuilt HTML.

## Investigations

Open a project’s **Investigation** tab to test claims against exact source passages, record counterevidence, search for alternatives, and export an evidence dossier. See [INVESTIGATION.md](INVESTIGATION.md).
