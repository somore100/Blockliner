# Blockliner 3: design sketch

Status: a sketch for the author to react to (2026-12-24). Nothing here is built except what is marked **[exists]**.
It joins three plans that were separate in `docs/backlog.md`: the library layer, a choice of interface, and the
pointer (source map). They fit together, and the order matters.

## 1. What 3.0 is for

From the versioning rule in the backlog, 3.0 is reached when something changes what Blockliner is:

1. **A layer above the project** (library of projects).
2. **A choice of interface** besides Tk (Kivy, web, or one written in another language). Tk stays.
3. **An extension API break** (permissions, sandbox). Optional; only if it is needed.

Everything that only adds (source map, pointer, import mapping, engines, new languages) stays 2.x. The aim of this
document is that those 2.x pieces are built so 3.0 does not need to redo them.

## 2. Where the code stands

- The app is one `BlocklinerUI` object assembled from about a hundred mixins. Most mixins mix Tk drawing and
  logic **[exists]**.
- A good part is already pure (no Tk) and testable alone: `nodes_model`, `portable`, `project_file`, `import_plan`,
  `project_scan`, `wire_kinds`, `canvas_view`, `code_sync`, `source_follow`, `control_server`, `engine/` **[exists]**.
- A local, token-protected JSON-lines channel already lets outside programs read and edit the open project
  (`control_server.py`, `blockliner_mcp.py`) **[exists]**. Extensions are separate processes that already speak JSON
  **[exists]**.

So the shape of V3 is already visible: a core that does not know about Tk, and front-ends that talk to it.

## 3. Proposal: a core and front-ends, reached by moving logic, not by rewriting

**Core** = the document model (project, files, nodes, blocks), the operations on it (each one named, undoable),
code generation, import, the source map, wires, and a small event stream ("node 7 changed", "code regenerated").
**Front-end** = draws the document and turns input into operations.

- Tk stays the reference front-end and is never dropped.
- A second front-end talks to the core through the channel that exists, grown from "read project / edit project" to
  "operations in, events out". A web or Kivy front-end then needs no Python in the same process, and one in Rust or
  Java is possible (it only needs to speak JSON lines).
- **Method: the pure-first rule.** Any feature touched from now on puts its logic in a pure module and leaves only
  drawing in the mixin (as `import_plan.py` and the wire-drag zones already do). Nothing is moved just to move it. The
  core appears as a by-product, and 3.0 is the point where the protocol is written down and frozen.

## 4. Proposal: ids, so things can point at things

Everything that points (a wire, the source map, a shared node, a pointer to an error) needs a name for its target
that survives edits and does not depend on a widget.

- Nodes already have ids **[exists]** (also used in the code markers).
- Blocks have no id: a block is `(block_id, params)` in a list. The source map therefore names a block by
  *node id + index path* (for example node `n12`, path `(2, 0, 1)`: third block, its first child, that one's second
  child). The map is rebuilt whenever code is generated, so a path is always current.
- A path is wrong after an edit but before the next generate. That window does not exist in practice (code is
  generated on every change), and anything long-lived (a saved pointer, a link to a node in another project) uses the
  **node id** only. If long-lived block links are ever needed, an optional `uid` on a block can be added then; old
  files and old builds ignore it.

## 5. Proposal: the library layer, without breaking old projects

From the backlog, in order of cost:

1. **Library manifest**: a small JSON file (name, project paths, tags), opened by File > Open Library. Pure listing.
   A *new file*, so no project file changes.
2. **Shared nodes**: a node that stands for a node in another project (project path + node id), shown with a link
   badge, read-only unless you open the source project. This is the only change inside a project file: a new optional
   key. A newer file opens in an older Blockliner with the key ignored (the rule already stated for 2.x).
3. **A Projects layer** above Files: wires between projects (one project imports another), drawn from the same
   import analysis that draws file wires.
4. **Search across the library** (nodes by name, text, tag).

Consequence worth saying plainly: with this design **the library does not by itself force a file-format break**, so
by the backlog's own rule it does not by itself make 3.0. 3.0 is then justified by "a second interface" plus "a layer
above the project" together, not by a format change. If the author prefers 3.0 to mean a clean format, a converter and
a version number are the cost; the design does not need it.

Open: manifest or folder. Start with the manifest (works for projects that live in different places).

## 6. The source map (the first piece, built in 2.x)

A source map says which lines of generated code came from which node and block, and the reverse. It is pure data:

```
Span(kind "node"|"block", node_id, path, start, end)      lines are 1-based, inclusive
map.at_line(n)        every span containing line n, outermost first (node, block, child block, ...)
map.node_span(id)     the lines of a node
map.block_span(id, path)
```

Why it belongs to the core: it holds ids and numbers, no widgets, so any front-end can use it. Over the channel it is
just a list of spans. Two coordinate views exist because the Code panel can show node markers: `clean` (what Run uses)
and `shown` (what the panel displays); the map converts between them.

What is built on it, in the backlog's order: errors point at their block (a traceback line in the Run window selects
the node and block), then the eyedropper (click a line, the box lights; click a box, the lines light), then the
running position (Python first).

## 7. Engines

Unchanged from the backlog and `docs/external-tools.md` section 6: an engine is any program, started as a separate
process, speaking JSON lines over stdin/stdout, described by a manifest (name, command, what it can do). Its output
(source text or symbols) goes through the normal import path and its preview, and the source map makes the result
traceable to the original. Install from a repository only after showing the manifest and the command, never silently.
The 3.0 protocol of section 3 and the engine protocol should be one family (same framing, same error shape), so an
engine author and a front-end author learn one thing.

## 8. Order of work

| Step | Ships as | Needs |
|---|---|---|
| Source map (pure, both views) | 2.x | nothing |
| Errors point at their block | 2.x | the map |
| Import mapping (section comments, clusters, user rules) | 2.x | `import_plan` (exists) |
| Eyedropper, running position | 2.x | the map |
| Library manifest + Open Library | 2.x (additive: a new file) | nothing |
| Operations-in / events-out protocol written down | 3.0 | the pure-first rule applied over time |
| Shared nodes, Projects layer, library search | 3.0 | manifest, ids |
| A second front-end | 3.0 | the protocol |
| Engines from a repository | 3.0 or earlier | the protocol family |

## 9. Questions for the author

1. Which second front-end first: a web page (served locally), Kivy, or one in another language? (The protocol is the
   same; the choice only decides what is tested first.)
2. Library as a manifest file or a folder of projects? (Recommended: manifest.)
3. Does the extension API break (permissions, sandbox) go into 3.0, or stay 2.x and optional?
4. Is "3.0" the interface choice plus the library together (no format break), or do you want a format cleanup with it?
