# Backlog (after the UI designer)

Collected from testing; none of this is started.

## Canvas zoom / node resize
- Boxes grow only to the right and down when zoomed or resized, because each box is anchored at its top-left (`anchor="nw"`), so the right edge is where the flash shows. Idea: resize from the centre on all sides by moving the box by half the size change (`coords` = old position - delta/2), or round the change to +/-1 step per side. See `rescale_canvas_layer` in ui_canvasview.py.
- Resizable nodes (drag the edges/corners of a node box).
- Normal scrolling is fine, but wheel zoom still steps too fast; slow it down or make the step size a setting.

## Block palette
- **Progressive loading.** `build_palette()` builds every category and every block widget in one go. Load in stages instead: (1) first category, (2) the rest of the category headers (+ buttons), (3) all block rows, (4) names and descriptions. Keeps the first paint fast.
- **Search by meaning.** Search now matches display name and description only (ui_palette.py `build_palette`). Also match the block id, category name and an optional `keywords` list in the block file, so typing "container" in HTML finds "div".
- **Wheel scrolling over blocks is dead; it only works on the strip between the "+" buttons and the block edge.** Cause (not Wayland): the wheel is bound on the canvas `<Enter>` and unbound on `<Leave>`, and Tk sends `<Leave>` to the canvas when the pointer moves onto a child widget (a block). Fix: one permanent `bind_all` wheel handler that finds which canvas the pointer is over (walk `winfo_containing(...)` up its parents to `palette_canvas` or `workspace_canvas`) instead of the Enter/Leave pair in ui.py (palette ~line 391, workspace ~line 460).

## Generated code panel
- The header row (Language, + Lang, - Lang, Safe mode, Show markers, Sync) is clipped when the panel is narrow: the "Safe mode" checkbox shows as "afe". Wrap the row into two lines or move the extras into a small "..." menu.
- No visible button to hide the code panel (only the edge strip). Add a close button in the panel header.

## Navigation
- Current navigation (Files / Nodes / Blocks / Code layer buttons, node bar, code panel) is confusing for a newcomer. Idea: an always-visible breadcrumb ("Project > File > Node > Designer") that is clickable, and a clearer "where am I" cue per layer. Needs a short design discussion before coding.
- **Done (untested in app):** clickable breadcrumb strip under the workspace header (`📁 Files › 📄 file › class/category › 🧩 node › UI designer`), every earlier segment jumps to that level; old plain-text crumbs removed from the button area. Decided 2026-10-29: keep both the layer bar (Files/Nodes/Blocks/Code) and the breadcrumb.
- **Done (untested in app):** palette/workspace wheel now one permanent `bind_all` handler (`_install_wheel` in ui.py) that finds the canvas under the pointer; code panel header now has Options menu (markers/safe mode/auto-close), Sync and a hide button.

## Settings
- Reorganize the Settings dialog into categories (it is one long list now). The Languages row (add / delete / rescan, moved out of the code panel 2026-10-29) belongs in a "Languages" category.

## Done 2026-10-30 (untested in app)
- Wire legend: small key bottom-right of the canvas (call / data / import samples for the kinds drawn now). `wire_kinds.legend_entries`, `_update_wire_legend` in ui_canvas.py.
- Checkbutton is `tk.Checkbutton` with font / text colour / background props (the ttk one can't take them).
- Architecture audit: the core has no Tkinter imports. Only `panels.py` (the PanedWindow manager, a UI helper) imports tkinter outside `ui*.py`. `ui_node`, `ui_tree`, `ui_gen`, `ui_parse`, `ui_pack`, `ui_paper`, `ui_designer_model` are pure despite the prefix. `portable`, `project_file`, `node_templates` import `ui_node` / `ui_tree` (pure). Nothing to move before a JSON interface.
- Branch outputs: design options written in docs/design-branch-outputs.md, waiting for a decision.

## Known gaps
- UI code detached before 2026-10-29 that uses `ttk.Button` (now `tk.Button`) or `ttk.Checkbutton` is not read back; change those lines by hand.
- Files-layer wires (cross-file wire creates an import node), group <-> category conversion, editor sync, GDScript / Luau libraries: not started.
- Branch labels on call wires (option C of docs/design-branch-outputs.md): calls inside an if / elif / else are labelled "if ok", "else" etc. Untested in app; rolled-up wires don't show them.

## Added 2026-10-30 (untested in app)
- Leave Feedback (Help menu): logic is the shared `feedback_kit/` package (same as the other apps, copied unchanged), `feedback_window.py` is this app's Tk window, endpoint in `feedback.json` (relay script: feedback_kit/apps_script.gs). Without an endpoint it opens the user's email app. System specs only on request, shown before sending.
- Zoom around (pointer / centre), Ctrl+A select all, Paste Code as Nodes, Clean Project with undo window (clean_undo.py).
- Not built yet: popup windows and "open window" button event in the UI designer.

- Popup windows: a UI node with a Popup root (Toplevel); a button's On click can pick "Open window: <node>". No wire is drawn between them yet (the call is build_<name>).

- Free-writing check (code panel): line_check.py (pure) + ui_linecheck.py gutter and bulb; green dot = known, amber bulb = probable typo with fix, grey ring = raw code. Settings > Code panel: on/off and typo sensitivity. Only Python has a full word list; other languages use block words plus a short table. Untested in a real window.

## Libraries, imports and checks (planned, step 1 built)
- Built: `libraries.py` (pure) + `languages/<lang>/libraries/*.json` + `presets.json`; tests/test_libraries.py. Imports are meant to live per file (top of each exported file); a project-wide manager lists all files.
- Next: generic "Library call" block + palette-search results (grey = not imported yet, red = not installed, Python only; warning that the click adds the import); manager window with presets; Tidy imports (missing/unused/duplicate); library commands in the typo checker and a "missing import" bulb.
- Idea (user): language checks per language — memory handling for C/C++ (malloc/free, fopen/fclose pairing; not needed in garbage-collected languages) and bracket/semicolon balance for JavaScript. Data-driven rule files per language, shown with the same gutter markers/bulb. These are heuristics, they can warn, not prove.

## Extensions (first slice built, untested in app)
- Design: docs/design-extensions.md. Built: `extensions.py` (manifest reader, compatibility, enabled/safe start, layout), `extensions_builtin.py` (statistics panel, copy-code command), `extensions/builtin/*`, `ui_extensions.py` (icon strip + "..." menu in the top-right plugin bar, side panel, Tools > Extensions... manager). Tests: tests/test_extensions.py.
- Built next: `ext_runner.py` (child process, JSON lines, hello/ready, permission check, timeouts, restart limit, logs; tests/test_ext_runner.py with a fake extension), permission prompt when turning an outside extension on, example in docs/examples/extension-hello. Pinned icon now shows icon + title (the bare emoji did not show on the user's desktop).
- Not yet: project.read/write, secrets and permission prompt, project snapshot undo, commands in the named menus (only in the "..." menu for now), project-wide imports view.

- Built (untested in app): project.read / project.changed (extensions_api.snapshot), project.edit (add_node, add_block, set_code, rename_node; all-or-nothing on a copy), project-wide snapshot undo (project_undo.py, ui_projectundo.py): File > Undo/Redo, Ctrl+Z / Ctrl+Y, change bar with Undo; snapshots are taken before an extension edit and before code typed in the panel is turned into blocks (Ctrl+Z in the code panel steps back over that). Limits: no per-keystroke undo; only those two kinds of change are recorded; edits only reach files in the open language.
- Not yet: secrets/settings API, delete_node and add_file operations, undo for ordinary block edits (drag, add, delete), outside extensions in menus, sandboxing.

- Built (untested in app): Remove extension in the manager (user-installed only, safe delete, asks about saved settings/keys), settings + secrets API (ext_storage.py; user_data/extension_data/, owner-only secrets, ignored by git), panel widgets `input` (with secret option, text survives a redraw) and `text`, `available_blocks` in project.read, AI assistant example (docs/examples/extension-assistant, tested end to end against a stub model server in tests/test_assistant_example.py).
- Planned: external AI agents controlling a running Blockliner through a local MCP bridge (design section 14 of docs/design-extensions.md).

- Built (untested in app): AI tools connection (Tools menu): control_server.py (loopback only, random token per switch-on, read / edit access, request log), blockliner_mcp.py (stdio MCP bridge: read_project, list_blocks, edit_project, undo), ui_control.py (dialog with switch, access choice, "ask before each change", copy-config buttons, activity list), shared edit path `_apply_project_edits` (also used by extensions). Off at every start; control.json is owner-only and removed on switch-off/close. Tests: tests/test_control.py, tests/test_mcp_bridge.py.
- Not yet: run_project tool, per-agent names/tokens, a bridge for HTTP/SSE-only MCP clients, other languages' block ids when a file in another language is open.

## Backlog round 2 (built, untested in a real window)
- Blocks can ask for a library with `"requires": ["time"]` in the block file; the file's import head adds it (ui_libraries `import_head_lines`). Sleep uses it, so it no longer carries its own `import time`.
- UI nodes now get call wires to the handlers and popup windows their widgets point at (`ui_node.event_targets`, `recompute_references`). Rolled-up/branch labels do not apply to them.
- Language checks (language_checks.py, `languages/<lang>/checks.json`): bracket balance and open strings for the brace languages, malloc/free and fopen/fclose pairing for C/C++ (new/delete[] for C++), semicolon consistency for JavaScript. Shown as a red triangle with the reason in the code panel's bulb. Heuristics only.
- Imports manager: "All files..." opens a project-wide table (per library: imported in / used but not imported in / imported but unused in) with "Add missing everywhere".
- Command registry (commands.py, ui_commands.py): menus, burger menu and the command palette (Ctrl+Shift+P) all come from it; extension `menus` entries now show in the menu they name and in the palette. Tests: tests/test_commands.py (pure), tests/test_command_palette.py (Tk).
- Depot v0 (depot.py, ui_depot.py): install and update extensions from a local `depot/` folder (folders and zips), safe unpacking, stays off until turned on. Tests: tests/test_depot.py (pure), tests/test_depot_window.py (Tk). Not built: web download, signatures, dependencies.

## Round 3 (from the first run of the built app, 2026-11-05)
- Fixed: choosing another language for a file that holds a UI design is refused (message names the UI nodes); for a file with blocks it asks first, and Continue now empties the blocks of EVERY node (before, only the open node was emptied and the others kept blocks of the old language). Cancel puts the dropdown back. Files layer shows the ending next to the language ("python (.py)"). `language_switch.py`, tests/test_language_switch.py (pure) and tests/test_language_pick.py (Tk).
- Depot window explains what an extension and extension.json are, and "New extension..." creates a folder with a working extension.json and starter script (`depot.scaffold`).
- Built (untested in a window): every widget has a `description` (palette hover hint, settings panel); packs have `description` and `priority`; UI libraries: a UI node keeps its own pack, a file's first UI node asks which library (second library `customtkinter` added; needs pip install), later ones reuse it. `ui_pack.pick_pack`, tests/test_ui_library.py (pure). See docs/ui-builder-design.md.
- Built (untested in a window): language dropdown order and kinds (language_groups.py). A language's manifest.json may say `"kind": "code"` (default) / `"text"` / `"workflow"` (anything else -> Other). The dropdown is ordered python, cpp, c, ... then the user's own alphabetically (it used to be plain alphabetical, so python was mid-list), and gets section headings only when more than one kind exists; a heading can't be picked. No 'recent first' on purpose (items would move under the mouse). Tests: tests/test_language_groups.py (pure), tests/test_language_dropdown.py (Tk). Not built: any text/workflow language (no such language ships; kinds only organise the list), display names ("C#") instead of folder names ("csharp"), a 'General' entry.
- Built (untested in a window): designer camera (paper_view.py, designer_editor `_dz_zoom_*` / `_dz_pan_*`). Wheel zooms around the pointer (same zoom-speed setting as the Nodes canvas, 20%-400%); dragging empty space, the middle button, or Space + left-drag pans; a small - 100% + Fit strip sits in the paper's corner; at least 80 px of paper always stays in view; the camera resets when the device changes. Tests: tests/test_paper_view.py (pure), tests/test_designer_camera.py (Tk). Not built: zoom keys (Ctrl+0), remembering the camera after a restart, panning with the arrow keys.
- Open decisions (user's questions, not built): whether the ending (.py) is shown on the tab/breadcrumb too.

## Blocks-layer ideas (user, 2026-11-07)
- Built (untested in a window): select several blocks (Ctrl+click toggles, Shift+click takes a range, top level only), a small bar
  "N blocks selected - Group into node... - Clear" appears (also in the right-click menu on empty space), and it moves them into a new node that runs right after the original.
  Blocks that followed the last picked one go into a second node ("<name> (rest)") so run order is unchanged; unpicked blocks
  between picked ones stay in the original. Pure logic in block_split.py (tests/test_block_split.py), UI in ui_menus.py /
  ui_blockedit.py (tests/test_block_multiselect.py, Tk, not run). Not offered for UI-designer nodes or in Open together.
  Variables the moved blocks used from earlier blocks are still shared (nodes run as one script), so nothing else changes.
- Built (untested in a window): zoom in the Blocks layer. Ctrl+wheel zooms (60%-200% in steps: block_zoom.py), the plain wheel scrolls;
  Settings > General > "Zoom the blocks" swaps them. Blocks are drawn again with scaled fonts and header heights (BlockWidget `_f` / `_px`),
  scroll position kept, a percentage flashes in the corner. Not remembered after a restart; dialogs and the code panel do not zoom.
  Tests: tests/test_block_zoom.py (pure), tests/test_block_zoom_widget.py (Tk).
- Built (untested in a window): how blocks are picked is a setting (Settings > General > "Picking blocks", `block_select_mode`):
  "shift" (default): Shift+click the first block, Shift+click the last, everything between is picked; do it again elsewhere for a second
  section; Shift+click on a picked block drops it; Ctrl+click toggles one. "single": every click toggles one block. "range": click the
  first block, then the last (no keys); a third click starts over. Logic: `block_split.click` (tests/test_block_split.py).
- Built (untested in a window): Divider block in every language (`languages/<lang>/blocks/divider.json`, `"style": "divider"`).
  Params: title and colour (yellow, blue, green, pink, orange, grey; `divider.py`). In the Blocks layer it is one slim coloured line with
  the title on it (BlockWidget `_create_divider`); in code it is a comment line (`# ---- Title ----`, `// ---- Title ----`, `<!-- ==== Title ==== -->`).
  It can be picked and grouped into a node like any block. Reading the code back gives a plain Comment block (the colour is not in the code).
  Tests: tests/test_divider.py (pure), tests/test_divider_widget.py (Tk). Not built: collapsing everything under a divider.
- Idea (user): Scratch-style several stacks on one free canvas with run order. Recommendation: do not add a second free canvas to
  the Blocks layer. The Nodes layer already is that canvas (free boxes, run-order numbers, wires), "Open together" shows several
  nodes in one list, and the UI window's Behaviour view is the "when <thing> happens" stacks. Better: let a node box on the Nodes
  layer show its blocks when zoomed in, so the two layers feel like one.
- Idea (user): zoom in the Blocks layer. Plan: Ctrl+wheel zooms (re-render the block widgets with scaled fonts and padding,
  roughly 70%-150%), plain wheel scrolls; a setting swaps the two. Not a canvas zoom, so it needs a `block_scale` read by BlockWidget.
- Built (untested in a window): closing the window with unsaved changes asks first (`_ext_close`, `unsaved_workspace_titles`; tests/test_quit_prompt.py). Still no autosave. Found earlier: closing the window with the X did not warn, only closing a project tab did.
  project tab does). Saves go to <data folder>/blockliner_saves or a place the user picks.

## Round 4 (2026-11-09)
- Fixed (untested on the user's desktop): the Tools/File/Run/Help and burger dropdowns stayed on screen after minimizing the window. They are
  Tk Menubutton menus and had no guard; `_guard_topbar_menu` (ui_topbar.py) now gives them the same close-on-minimize/focus-loss watch as
  right-click menus (`_popup_watch`), and `_dismiss_popup` also calls `tk::MenuUnpost`. Test: tests/test_topbar_menu_guard.py (Tk).
- Built (untested in a window): first-run tour. Offered once ~1 s after startup ("Show me around" / "No thanks"; seen = `tour_done` in app settings),
  replay from Help > Take the tour (also in the command palette). Nine steps (welcome, layers, palette, workspace, code panel, Run, tabs and saving,
  UI windows, command palette) with a cyan outline and a card drawn inside the main window, so nothing can float after minimizing. Back / Next / Skip,
  Esc ends it, it follows window resizes. Steps and card placement: tour.py (tests/test_tour.py); drawing: ui_tour.py (tests/test_tour_widget.py).
  Second round (from first use): steps switch layer for you (Blocks for palette/workspace/code, Nodes for the node boxes) and the layer you
  started on is restored at the end; steps can ask you to try something ("click Blocks", "click the + of Print": outlined) and the tour notices
  it (`done` conditions polled every 300 ms) and goes on by itself when "Go on by itself when I've done it" is ticked (`tour_auto_next`, in the card);
  new step about the `$$$blockliner` node marker lines; Settings > General has "Show the guided tour at next start" and "Start the tour now".
  Not built: a tour of the UI designer itself, translations.
- Fixed (untested on the user's desktop): the Run "\u25bc" dropdown used a bare `menu.post(...)` with no guard, so it stayed on screen after minimizing
  (that was the "menu left in the workspace" bug); it now goes through `popup_menu`.
- Reported, not reproduced: after finishing the tour the top buttons (Run, File...) stopped responding. `end_tour` now releases any Tk grab and
  returns the focus to the main window; if it still happens, note how the tour was started (first run or Help) and what the terminal shows.
- Fixed (verified with real Tk events): the top-bar menus (File, Tools, Help, burger) and the Run arrow opened and closed again at once, so the top buttons
  looked dead. Cause: my own popup guard; the bind_all press handler (`_on_any_press`) dismissed the menu that the same press had just opened. It now
  ignores Menubutton presses and anything within 0.35 s of a menu opening (`_popup_born`). tests/test_topbar_menu_guard.py clicks the menus for real.
- Fixed: the tour's Settings entry was in the Block palette section; it is now under General. Zoom keeps the scroll position (lay out first, then restore).
- Review of how nodes connect: docs/nodes-connections-review.md (two verified bugs, proposal for Node input / Node output blocks and function nodes).
- Test status in a real Tk (host Python under Xvfb): everything passes except tests/test_layer_step.py and tests/test_order_conflict.py (failing before this work,
  Xvfb has no window manager), tests/test_language_dropdown.py (hangs, not investigated) and tests/test_f_slotmatch.py (needs tree_sitter_python).
- Fixed (found by running the zoom test in a real Tk): a block's outline was 2 px normally and 3 px on hover, so with the pointer resting on a block edge the
  layout moved under it and the list flickered forever (the window froze at some zoom levels). The outline is now always 3 px; only its colour changes.
- Wire to an ordinary node = run order (no call); function nodes are written first; the "now runs after" message is only shown for wires onto an
  existing node, not for nodes created from the wire-drop menu. See docs/nodes-connections-review.md.

## Audit round (a second model reviewed the code; every claim below was checked in the code before fixing)
- Fixed (tests/test_audit_fixes.py pure, tests/test_audit_fixes_ui.py Tk):
  - B1 renaming a function node now renames its own Define Function too (the node stayed a "function node" and is still written first); calls typed as
    text are listed in the change bar after the rename.
  - B3 "Export & Run" had a pasted copy of Run at its end and executed the code in the app, even after Cancel. Removed.
  - B4 export headers use the language's comment style (`//`, `<!-- -->`...), run hints and file endings cover every preset language (`export_helpers.py`).
  - B5 "Add language" now writes a manifest and a Raw Code block (`language_scaffold.py`), so the new language has blocks; switching goes through the
    guarded `on_language_pick` (asks before emptying blocks); deleting the open file's language says so; opening a code file of another language asks too.
  - B6 UI designer Preview runs the Python from Settings in a packaged build (it used the app itself).
  - B7 `enabled_by_default` only counts for built-in extensions; a hand-copied folder never starts without asking.
  - C1 exports and settings are written/read as UTF-8. C13 "Run in Terminal" and "Open in VS Code" use a private temp folder.
  - C3 a request answered "busy" is dropped from the queue, and an approval that comes late changes nothing (no double edits on retry).
  - C5 undo history is kept on the workspace, not under `id(workspace)`. C6 node ids must be marker-safe on load; a non-object file entry is skipped.
  - C9 projects in a user-added language load as that language. C10 embedded metadata parses for any comment token.
- Not done yet (in the order planned): B2 run in a subprocess with a Stop button (Run still executes inside the app: `while True` cannot be stopped);
  tests in CI + a test harness that uses a temp data folder (this also explains the `test_language_dropdown` hang: a modal "Languages Refreshed" box);
  A1 per-language program skeleton in the packs (C, Go, Rust get no entry point; C++/Java put functions inside main); C2 atomic saves / overwrite
  prompt / autosave; C4 extension restart and writes off the Tk thread; C7/C8 string escaping in custom/built-in blocks; C12 pin the release tools.
- Built (B2): "Run in Blockliner" runs the program in its own Python process (`program_runner.py`, pure; window in `ui_runwindow.py`). Output streams as it is
  printed, an "Answer for input()" box feeds the program, Stop (button, Esc) ends it and anything it started, closing the window ends it, Run again re-generates
  the code, errors show the traceback with "your program" as the file name, a flood of output is bounded, several windows never mix. The Python is the Settings
  "Python command" (falls back to python3/python/py, and to the app's own Python only when run from source). It runs in the saved project's folder, else a
  private temp folder. Tests: tests/test_program_runner.py (pure), tests/test_run_window.py (Tk; set BLOCKLINER_TEST_PYTHON to a python with no Tk needs).
  Not built: running other languages, a "stop after N seconds" setting, line numbers that match the code panel (the file has no marker lines).
- Built (tests + CI): `tests/run_all.py` runs every test in its own process with an empty throw-away data folder (`BLOCKLINER_DATA_DIR`) and message/file
  dialogs answered (`tests/run_one.py`), so tests never read the real settings or wait on a modal box. This cured the `test_language_dropdown` hang
  (a "Languages Refreshed" box). Known window-manager-only failures are in `tests/expected_failures.txt` (XFAIL, not counted). `--strict` makes a
  skipped test (missing module) a failure; `--pure` / `--window` / name filters; `--python CMD` picks the interpreter.
  `.github/workflows/tests.yml`: Ubuntu (Python 3.11 and 3.13, xvfb + openbox) on every push to main and pull request; a Windows job for the no-window tests
  (informational). `build.yml` now has `tests` first and every build job `needs: tests`, so a tag with a red test publishes nothing.
  UNVERIFIED on GitHub: written and checked locally only (YAML parses; the runner passes everything here). The first push will show whether Tk 8.6 on
  the runners agrees with the Tk 9 the tests were written on; if a test fails only there, add it to expected_failures.txt with the reason, or fix it.
- Built (untested on the desktop): "How is a project built?" (now in Settings > Help, the Help menu and the command palette; it used to be a button on the layer bar) opens
  a window that draws a file holding nodes holding blocks, next to the code it makes (nodes shaded, marker lines grey), with a "Show me" button per layer.
  Content: structure_help.py (pure); window: ui_structure.py. Test: tests/test_structure_help.py. Possible later: link it from the tour's layers step.
- Built (C2, saves): File > Save (Ctrl+S) saves straight to the project's file, with a small "Saved to ..." bar; a project with no file yet asks
  where. File > Save As... (Ctrl+Shift+S) is the old dialog. Writes are all-or-nothing (`safe_write.py`: temp file + swap), and the previous version stays
  as `<name>.json.bak`. "Save to App Folder" asks before replacing an existing file.
- Built (autosave / recovery): every `autosave_seconds` (Settings > Files, default 60, 0 = off) each project with unsaved changes gets a recovery copy in
  `<data folder>/user_data/recovery/` (never over the user's own file; `autosave.py`, `ui_autosave.py`). Saving, closing the tab, or quitting on purpose
  deletes it; after a crash the next start offers "Recover your work?" (Yes reopens them unsaved, No deletes the copies; copies older than 30 days are dropped).
  The tour waits until that question is answered (`startup_sequence`). Tests: tests/test_autosave.py (pure), tests/test_save_autosave_ui.py (Tk).
  Not built: a "recover" list in the File menu, per-file (not per-project) copies, Windows owner-only permissions on the copies.

## Next up (2026-11-11)
- Source-first mode (a per-project mode next to today's blocks-first one; link a folder, follow outside/AI edits, auto-create nodes, write back by node):
  design and phases in docs/source-first-mode.md. Needs the author's answer on node-creation pain points first.
- A1 per-language program skeletons (C, Go, Rust have no entry point; C++/Java put functions in main).
- Audit leftovers: C4 extension restart/writes off the Tk thread, C7/C8 string escaping, C12 pin release tools, Node 20 action bump.
- Autosave follow-ups: a File > "Recover..." list, Windows owner-only permissions for recovery/secrets files.

## Added 2026-11-14 (author)
- **Zoom resizing on the Nodes layer.** When zooming, node boxes visibly resize (the level-of-detail switch between full and compact boxes, plus the
  size changes between steps). With many nodes this is distracting. To find out first: which zoom steps change the box size, and whether it is the
  LOD threshold, the per-step scaling, or a redraw. Ideas: fewer or smoother LOD switches, keep the box footprint fixed and only change what is drawn
  inside, hysteresis around the threshold, redraw only visible boxes. Needs a profile on a 100+ node file before choosing.
- **More blocks.** Grow every language's palette (Python and C++ first, the other seven are thin). Plan before writing: list what beginners reach for
  (lists and dictionaries, loops over ranges, string work, files, classes, try/except, math, time/random) and add them per language as JSON packs;
  each new block needs its reverse pattern so code -> blocks still recognises it. Good fit for community packs.
- **Faster interface (idea).** Tk is the limit on big canvases (the audit measured ~6,000 widgets for a 2,000-file folder). A rewrite of the UI layer
  would be large; the pure core (language packs, nodes model, project files, portable, sync, runner) has no Tk and could stay. Options to evaluate
  later: a canvas-only redraw in Tk first (cheap), PySide/Qt, or a web/Tauri front end. Decide after the zoom profile above shows whether the cost is
  Tk itself or how we use it.
- Built (zoom, from the 2026-11-14 note; Settings > "While zooming, boxes": Automatic = stand-ins from 25 boxes, Always live, Always stand-ins. An earlier version of the stand-ins was removed in 2.4.2 in favour of live in-place resizing, so live stays for small files): measured on a 150-node file (2,100 widgets): a wheel notch cost 35-48 ms (every box's fonts/paddings re-laid out),
  box heights drifted from the zoom (+6% at 0.7, -8% at 2.0, because fonts round to whole pixels while positions scale exactly), and crossing the 0.6
  look switch rebuilt every box (170-200 ms). Now, while the wheel turns, the boxes are hidden and drawn as flat stand-ins (frame, title strip, name)
  of exactly model size x zoom (`ui_zoompreview.py`); wires/groups are scaled, the grid redrawn: about 5 ms a notch, 10 notches 75 ms (was 343 ms).
  160 ms after the last notch (`ZOOM_SETTLE_MS`) the real boxes come back once. The pointer point stays put. Test: tests/test_zoom_preview.py.
  Known: the real boxes settle ~5% different in height from the stand-ins (the font rounding above); making real box heights follow the zoom exactly
  would remove that last small change. The 0.6 look switch still rebuilds once (~170 ms) when you stop there.
- Built (more blocks, round 1: Python, 23 -> 69 blocks; 46 new JSON files in languages/python/blocks/):
  Basic: Change Variable (+= -= *= /= //= %= **=), Convert Type (int/float/str/bool), Length Of, Do Nothing, Exit Program.
  Control: Break, Continue, Check (assert), Raise Error, Try / Except / Finally, Repeat From To, Repeat N Times, For Each With Number (enumerate),
  For Each Key / Value, Open File (with open ... as). Functions: Class, Class (From Another), Use Global.
  Data Structures: Create Dictionary, Set Item, Get Item, Get With Fallback, Insert / Remove / Extend / Sort / Reverse List, Take Last From List.
  Text: Change Text (upper/lower/strip/title/capitalize), Replace, Split, Join, Text With Values (f-string), Is In.
  Math: Math Function (sqrt/floor/ceil/fabs), Round, Smallest/Biggest/Power, Absolute, Random Whole Number / Item / Decimal. Modules: Current Time, Import From, Import As.
  How they were checked: every block's own code turns back into the same block with its values (tests/test_more_blocks.py, all Python blocks, not only the new
  ones), 29 typical typed lines land on the right block, a program written with them reads back, regenerates identical code and prints the same;
  tests/test_block_packs.py lints every block file of all nine packs. Lessons for writing blocks: a dropdown that must be recognised from code needs
  "type": "choice" (each value gets its own reverse pattern); a plain-name slot should be "type": "variable" (accepts only [A-Za-z_]\w*) or it can swallow
  other lines; "requires": ["math"] adds the import. Known: text values with quotes inside are not escaped (audit C8).
  Next: the same set for JavaScript and C++ (their palettes are still 19 blocks), then Rust/Go/Java/C#/C. Also not yet: match/case, lambda, comprehensions,
  set blocks, a Dictionary "for each key" shortcut, datetime, os/path helpers.

## More blocks, round 2 (JavaScript and C++)
- JavaScript got 33 blocks (19 → 52) and C++ 24 (19 → 43), same set as Python where the language has it. C++ blocks that need a header ask for a library (`languages/cpp/libraries/`: algorithm, cmath, cstdlib).
- Not done: C++ `class` and `do { } while`, because the importer only knows blocks that close with a plain `}` (`};` and `} while (...)` read back as raw lines). JS `switch`, async/await, destructuring, template strings.
- Round 3: Rust 32, Go 32, Java 44, C# 44, C 29 blocks (all were 19). Go gets `strings`/`math` libraries; C blocks ask for `string.h`/`math.h`/`stdlib.h`. `tests/test_more_blocks_langs.py` now covers all seven brace languages.
- Rust has no range-loop block: `for i in 0..10` already reads as the existing loop_for. Go: no try/catch (it has none), C: no lists that grow (fixed arrays), no text split/join.
- Not done anywhere: switch/match, lambdas, enums/structs, file reading, async. Java/C# `class` blocks are only tested as containers, not as a place for functions.

## Code → designer: import a hand-written UI (idea, 2026-11-23, not started)
Wish: load an existing app (say a Kivy or tkinter calculator) and have Blockliner turn its UI into a designer window automatically.

State today: "Back to designer" (ui_parse.py) only reads the exact shape the generator writes (a build function whose lines match the pack's
templates run backwards, then generated again and compared character for character). A hand-written script is refused: module-level code gives
"no function was found", and even inside a function a line with options the pack doesn't know (`bg=`, `fg=`, `command=name, height=2`) is refused.
Importing code (Code → Blocks / as nodes) therefore leaves UI code as raw code or ordinary blocks, never as a designer.

Sketch:
- Read with `ast`, not the reverse-regex: find constructor calls whose callee is a pack widget (`tk.Button`, `ttk.Button`, kivy `Button`), take the
  keywords that map to the widget's props (a prop's `arg` is the library's name for it), and the geometry calls (`.grid/.pack/.place`, kivy
  `add_widget` inside a layout) as layout. `command=handler` / `bind(on_press=handler)` link events to the function nodes.
- Contract change: not "regenerate must equal the text" but "import what is understood, keep the rest". Unknown keywords need a pass-through bag on the
  widget (`extra` options written back as they were), and statements around the UI stay as code in the file. Show a report of what was and wasn't taken.
- Order of work: (1) hand-written tkinter/ttk and customtkinter (same shape), (2) Kivy built in Python (needs GridLayout/BoxLayout in the Kivy pack,
  which only has a `place` layout today), (3) Kivy `.kv` files (a separate small parser), (4) other toolkits as packs appear.
- Related: an auto pack generator (draft a pack's widget files from a library's classes with `inspect`) would make new toolkits cheap to add.

## Ideas from testing the Kivy import (2026-11)

- **Dependencies on run**: DONE for Python (dep_install.py, one shared Blockliner environment). Still open: a per-project `requirements` list saved in the project file so another machine installs the same packages; other languages (npm, cargo, go get) as a per-language recipe in the language pack.
- **Menu wording** (done 2026-12-12): Open Project, Import Code / Folder, Link a Folder / File, Export submenu.
- **Export choices**: export with node markers + metadata (Blockliner file), with markers only, or plain code only.
- **Follow mode shows top-level parts only**: a followed file's nodes line up with its top-level code (that is what write-back needs), so a class stays one node and the UI-designer offer is not made. Import (Paste Code as Nodes / Open Code File) splits classes into methods and offers the designer.
- **Block conversion of `App().run()`**: becomes a "Call Function" named `App` with args `).run(`; works, reads badly.

## Freeze lines / protected code (idea)
Lock a range of lines (or a node) so Replace / Delete / paste-over can't change it by accident; an edit would need an explicit
"unlock" or the exact node name typed. Likely a `frozen` flag per node in the metadata (portable format), shown with a lock icon,
rather than comment tricks. Whole-node freezing is built (right-click > Freeze); freezing a line range inside a node is not.

## Per-node code hash (done: detection)
Metadata entries carry `hash` (portable.code_hash of the node's code between its markers). rebuild_nodes reports nodes whose code no longer matches. Not done: a per-node version number for external clients, and offering a choice (keep file / keep Blockliner) instead of just reporting.

## Requirements: not done
The list is Python/pip only. Other languages' install steps (npm install, cargo fetch, go mod download) can become a recipe step in the language manifest (see run_recipe.py) but nothing uses it yet. Versions are only pinned if typed; "Find in code" never guesses them.

## Offer to fix a syntax error (built, single-file runs)
When a run dies with `SyntaxError ... line N` (or the Python check fails), find the node that owns line N (the node markers give each
node's line range), look at the line and, for a short list of mechanical mistakes, offer a fix: show before/after, apply only on Yes,
one Undo step. Candidates: stray or doubled `:`, missing `:` after if/for/while/def/class/else, an extra closing bracket, a missing closing
bracket at the end of a line, `=` where `==` was meant inside `if`, tabs mixed with spaces. Anything else stays a plain message.
Fix goes through the same path as Apply AI Changes (code to blocks, frozen nodes refused). Not built.

## Conflict choice on open (dropped: nothing to choose from)
Metadata only stores a hash of the old code, not the code, so "keep Blockliner's version" has no version to keep. Followed files already
have the keep/take/save-copy dialog. Revisit only if we start keeping the previous code (autosave copy) next to the file.

## Found by an outside stress test (Opus review, not yet fixed)
F1-F11 are FIXED (F8 only guarded for Python: the node is not written; the generator itself still re-indents) (F7: tests/test_extensions_api.py) (F6: tests/test_merge_random.py) (F1/F2: tests/test_edit_followed.py) (tests/test_close_pending.py, test_safe_write_mode.py). Each needs a regression test. All were re-run and reproduce (checked 2026-11-28), except F8's Python-string case and F12, which were not re-checked.

## Left over from the outside review
Still open: no type check, (lint is in, ruff.toml; dependencies are pinned in constraints.txt); the dead engine/model.py and engine/markers.py (only tests use them); F12 partly done: the follow-folder walk is off the UI thread; the extension project snapshot check still runs on it (about 100 ms at 19k blocks, now at most ~10% of the time); the Nodes layer redraws every widget on each refresh; more print() calls could move to applog.

## A layer above the project: library (idea)
Today the ladder is block (a line) < node (a function or section) < file < project (a workspace: several files plus Files-layer groups, saved as one
`.blockliner` file or a followed folder). Nothing sits above a project: two projects only meet when you copy a node or template by hand.
Information-to-library reading: data = block, information = node, book = file, shelf = project, **library = a set of projects**.
What would connect them (not built, in order of cost):
1. A *library manifest* (a small JSON beside the projects: a name, the list of project paths, tags) opened with File > Open Library. Pure listing, no coupling.
2. *Shared nodes*: a node in project A that is a reference to a node in project B (by project path + node id, which is already portable); shown with a link badge, read-only unless you open the source project.
3. *Wires between projects* on a new "Projects" layer (the Files-layer wires, one level up): imports of one project by another, from the same import analysis that draws file wires.
4. Search across the library (nodes by name, text and tag).
Open question: whether a library is a folder (like Follow a Folder, one project per sub-folder) or a manifest. A folder needs no new file but cannot hold projects that live elsewhere. Start with the manifest.

## Other languages and non-code files (order, not dates)
No dates are promised (one developer, tested on Linux); this is the order the work would go in, each step usable alone.
1. **(Built, 2.10: `languages/markdown`, `languages/text`, kind `text`; blocks per line, no run recipe, HTML-comment markers. Still to do: one node per heading when importing a `.md` file.)** **Plain text and Markdown** as a file kind: one node per heading or paragraph group, no run, Code layer shows the text. Needs a language pack without blocks and a manifest flag `run: none`.
2. **JSON**: nodes per top-level key, a validity check in place of Run (the pack's "run recipe" becomes a check recipe). Blocks: key, value, list, object.
3. **Terminal commands**, two packs: `shell` (bash/sh: command, pipe, `if`, `for`, variable, `cd`, `export`) and `batch`/`powershell` for Windows. Run uses the recipe system (`bash file.sh`, `cmd /c`, `powershell -File`) and the run-command feature already built. As a lower layer a shell block could also be the body of a "run command" for a whole project (Run > Run Command... today is one typed line).
4. **Follow a Folder** reads these kinds (it already splits by language); a folder with `README.md`, `config.json` and `build.sh` then shows all three beside the code.
5. YAML/TOML, SQL, HTML/CSS as further packs once the first four prove the "pack without Run" path.
Everything here goes through `languages/<name>/manifest.json` (see docs/language-packs.md); the engine changes are limited to: files with no Run, a "check" recipe, and a splitter per kind for Follow a Folder.

## What would make this 3.0 (versioning rule)
A design sketch that joins these plans (core and front-ends, ids, library, source map, engines, order of work, open questions) is in [docs/v3-design.md](v3-design.md).
No date is promised for 3.0. What the author plans for it: the project (library) layer and the choice of interface below. Anything that only adds (new blocks, languages, file kinds, menus, fixes) ships as 2.x (2.9.1, 2.10, ...), even if it is big.
Use **3.0.0** when something breaks compatibility or changes what Blockliner is:
1. The library/project layer lands together with a changed project file format (projects referencing each other); old files may need converting.
2. A choice of interface is added besides Tk (Kivy, web, or one written in another language such as Rust or Java). Tk stays; this adds to it (author, 2026-12-20).
3. The extension API breaks existing extensions (for example mandatory permissions or a sandbox).
Not reasons for 3.0 on their own: plain text, Markdown, JSON and shell files (see "Other languages and non-code files"); they should open old projects unchanged.
Within 2.x a project file written by a newer 2.x must still open in an older one, ignoring what it does not know (as `run_config` already is).

## Nodes-layer redraw (profiled 2026-12)
Boxes are culled to what is on screen, so a refresh stays near 50-150 ms from 25 to 600 nodes (24 boxes built, about 5 ms each). What still grows with the node count: the line check over the whole file (now memoised per line, ~95 -> ~30 ms at 250 nodes), `update_generated_code` (~45 ms at 250), `recompute_references` (~30 ms at 250). Next candidates: skip the code regeneration when no block changed, and cache references per node.

Done (2026-12): generated code is reused while the tab's nodes, imports, language and loaded blocks are the same (the key is the nodes written out in full plus a counter that goes up whenever a block pack or the custom blocks load), references are worked out again only when the nodes changed, and the code panel is not rewritten when its text is the same. 500 nodes: about 66 -> 42 ms per refresh, 250 nodes: 46 -> 36 ms. What is left is mostly building the visible boxes (Tk widgets) and the line check.

Found on the way and fixed: node marker lines were recognised whatever comment they were in, so a document that shows marker lines as examples (this README does, inside a code fence) was cut at those lines when imported, and text after them could be lost. Now, where the language is known (opening, re-reading a followed file, code sync, export, run), a marker only counts as a whole line in the language's own comment (`portable.marker_match`). Still open: in Python an example written with `#` looks exactly like a real marker, and safe mode's protected lines still use the loose match.

## Add language: run command (built)
The Add language dialog writes a starter pack without a `run` recipe, so a new language (say PHP) cannot run until `manifest.json` is edited by hand. Add a field for the command (`php {file}`) and the tool names to try, and write the recipe. See docs/external-tools.md section 6.

## Seen on a real desktop (2026-12-12), left for later
- Zooming very fast on the Nodes layer can leave a box half drawn (parts clipped to the old size) until the next redraw. Normal zooming is fine; the author chose not to chase it now.

## From an outside review of the repository (2026-12-12), not done
- README: lead with screenshots and one sentence, fewer bold phrases and less "it is / it is not".
- `ui_palette.py` and `ui_custom_blocks.py` each hold a function of more than 600 lines; split by responsibility.
- About 140 modules sit flat in the repository root; group them into packages as part of other structural work.

## Found by the self-check (2026-12-15)
- Kivy: the window the designer writes (`class UIApp(App)` with a `run_with` class method) is not read back by `ui_import_kivy`, so after code edits the design can't be re-attached. tkinter and customtkinter read back fine.

## Ideas from the author (2026-12-23), not started
1. **Import many files, with a preview of the nodes (built 2026-12-23, untested in a real window: File > Import Files..., ui_importfiles.py, import_plan.py).** Import Code takes one file and cuts it with `portable.split_for_language`, with no chance to look first. Wanted: pick or drop several files; a preview lists the nodes each file would become (name, kind, size, the code), where each can be ticked off, renamed or merged with the next; one file becomes one file of nodes (Files layer), or all go into the open file. Nothing is written until Create.
2. **Choice of how code is mapped to nodes (also "not at all") - the first three strategies are built in the preview (per definition, class whole, one node per file); by section comments, by what the code does and saved user rules are not.** Today: one node per top-level definition, a class's methods apart. Add a strategy picker to the preview: per definition (today), per class, by section comments, by what the code does (call-graph clusters, UI / logic / data), everything as one node (no mapping), and user rules (a name pattern or a node type -> a node or category) saved per language or project and reused. Fits the preview above; also decides what an engine's output becomes.
3. **Pointer, both ways.** (The source map is built 2026-12-24: `source_map.py`, `ui_sourcemap.py`, `app.source_map_for_tab(tab)`; a map of node and block spans in two views, clean and shown with markers, nested blocks included; errors (b) is built 2026-12-24: a traceback place in the Run window goes to the node and outlines the block, `error_locations.py`, `ui_errorpoint.py`; the eyedropper (a) is built 2026-12-24, `ui_eyedropper.py`: blocks and code lines in the Blocks layer, node boxes and wires in the Nodes layer; errors also link warning places (`name:N:`) and tint the exact line. Not done: ordinary output lines (a `print` line cannot be traced to its block without a runner), Files-layer boxes, and a Custom Code block shows no marker inside itself (its lines are one label); the running position (c) is not built.) Needs one thing first: a *source map* made while code is generated (node id / block id <-> line range; the generator already knows both, the result must be kept). On top of it: (a) an eyedropper tool: click anything (box, block, wire, a line of the run output) and the code panel jumps to and highlights its lines; click a line in the code and the box or block lights up; (b) Blockliner points at errors: a traceback or compiler line in the Run window jumps to the node and block, with a ring or arrow; (c) the running position, Python first (a small runner with `sys.settrace` or `sys.monitoring`), other languages only where a debugger protocol exists. The pointer follows edits because the map is rebuilt whenever code is generated. Order: map, then errors (b), then eyedropper (a), then running position (c).
4. **Engines from a repository.** Already defined in docs/external-tools.md section 6 (engine = how a project meets other programs). Proposal for how one is written: an engine is any program, in any language, started as a separate process and spoken to with a small JSON message protocol over stdin/stdout (as extensions already are: process-isolated), described by a manifest (name, command, what it can do: decode a format, decompile, build, run). A decompiler (radare2, Ghidra, ILSpy) then returns source text or symbols, which go through the same import path and preview as any code. Install from a git URL only after showing the manifest and the command it will run, and never silently; an engine may be listed in Project Needs (already there, "not available" until engines exist).
