# Working with other programs (Arduino and friends): state and options

Status: what exists in December 2026. **[exists]** checked in the code, **[proposed]**, **[assumption]** not verified.

## 1. How Blockliner meets another program today: through files

Blockliner has no plug-in into other applications. The meeting point is **a folder of files**:

- **File > Follow a Folder...** reads every supported file in the folder as a file tab cut into nodes, and looks at the folder
  every 1.5 s (size and time, then a content hash; the look runs on a background thread) **[exists]**. When another
  program saves a file, the layers update and nodes keep their places.
- **Write-back** (opt-in when you follow) puts an edit back into the file as a splice of just the edited nodes, written
  atomically; everything else in the file stays byte for byte **[exists]**. If the other program changed the file in
  the meantime, a dialog asks (keep mine / take theirs / save as copy). Blockliner recognises its own writes by hash.
- **Export** writes plain code, with node markers, or with markers and layout **[exists]**.
- **Run Command** (new): Run > Run Command... saves a shell command with the project, run in the followed folder
  (or a named folder) **[exists]**.

So the workflow you describe, "save a file, open it in the other app, edit, save, refresh over there", works **in
principle** with any program that (a) keeps its program in ordinary files and (b) notices or can be told to reload a file
that changed on disk. Whether a given program reloads by itself, asks, or ignores a changed file is up to that program
**[assumption: not tested with Arduino software]**.

## 2. Arduino specifically

- File endings Blockliner recognises: `.py .js .go .rs .java .cs .c .cpp .html .md .txt` (and header endings). `.ino`
  (Arduino sketch) now opens as C++, also when following a folder **[exists]**. Arduino also wants the sketch folder and
  the `.ino` file to share a name; Following keeps the file where it is, so that is not broken **[assumption]**.
- Compile and upload: Blockliner has no Arduino run recipe. With `arduino-cli` installed, something like
  `arduino-cli compile --upload -b <board> -p <port> .` could be stored as the project's **Run Command** today
  **[assumption: arduino-cli not installed here, not tried]**. A proper recipe (board and port settings) would be a new
  language pack run step **[proposed]**.
- Projects of newer Arduino boards that mix a Python program and a sketch in one project folder fit "follow a folder"
  naturally (both files are in one tree) **[assumption: layout not verified]**.

## 3. Programs that do not expose their files

Some tools keep the program in a database, a cloud project or in memory. Options, from safest to riskiest:

1. **The tool's own interface** if it has one: a command line (`arduino-cli`), an HTTP or MCP API, a plugin system, a
   language server. Blockliner talks to it from an extension or a Run Command. Safe, supported by the tool.
2. **Export / import by hand**: copy code out, paste back (Blockliner already has Import Code, Paste Code as Nodes and Apply
   AI Changes). Clumsy, never breaks anything.
3. **Clipboard or screen automation** (accessibility APIs, key presses): works for some programs, breaks with any UI
   change, differs per operating system. Not recommended as a built-in.
4. **Editing another program's memory directly**: **not built and I would not build it.** It is operating-system specific,
   blocked on modern systems (hardened runtimes, ptrace limits, anti-cheat and antivirus treat it as an attack), breaks
   with every update of the target, and can corrupt the user's work. If a tool offers no file, no API and no export, the
   right answer is to ask its authors for one.

## 4. What an extension could do (and cannot yet)

The extension system was designed with a "folder sync" kind of service in mind **[exists in the design]**, but the
permissions `files.read` and `files.write` answer `not_available` **[exists]** and there is no sandbox. So today an
extension cannot watch a file *outside* the project. Following a folder is built into the app instead.

## 5. Suggested order

1. ~~Map `.ino` to the C++ pack~~ (done); test with a real sketch folder.
2. Document "use Run Command with `arduino-cli`" once someone has tried it on hardware.
3. An Arduino run recipe with board and port settings (language pack step).
4. `files.read` / `files.write` for extensions, with the folder the user names, so a sync extension can exist.
5. Never: direct memory editing.

## 6. Vocabulary: language, engine, extension (agreed with the author, nothing built)

| Word | What it is | Where it lives | Example |
|---|---|---|---|
| **Language** | What you write: syntax, blocks, reverse patterns, and a *run recipe* for one file (`php {file}`, `go run {file}`) | a pack in `languages/<name>/` | Python, Go, a new PHP pack |
| **Engine** | How a project is connected to other programs: a **connector** (talks to tools: command line, API, files, several at once) plus **knowledge** (how to read their formats, map them to code, build and run the project) | proposed: delivered as an extension, chosen per project | Blender via its command line, Arduino via `arduino-cli`, a Scratch `.sb3` decoder |
| **Extension** | A feature of the app itself: a panel, a menu, an AI companion | `extensions/` (process-isolated) | AI assistant, Who is editing |

Rules of thumb
- A new language does **not** need an engine to run: its run recipe in `manifest.json` already says how. **Add language** asks for an
  optional run command (`php {file}`) and file ending and writes the recipe.
- An engine is for what a one-file recipe cannot do: decode a foreign save format, build or run a whole project, connect
  several programs, prepare an environment.
- An engine may be *delivered* by an extension, but they stay separate ideas: an extension adds to Blockliner, an engine
  describes how one project meets the outside world. Engines are **per project** (like Requirements and the run command).
- Engines are never shipped for every tool. They are added by whoever needs them (depot), so the app does not grow with
  every program someone wants to connect.

## 7. A project declares what it needs (built for extensions)

Built: **Tools > Project Needs...** edits the list (`project_needs.py`, `ui_needs.py`); it is saved in the project
file and in autosave recovery; opening a project with an unmet need shows one note listing it with its hint. An
extension need is met when it is installed and switched on; an engine need is always reported as not available,
because engines are not built. Not built: copying the list into the export metadata.

Most projects need nothing: languages, blocks and a run command cover them. A project that uses an engine, or a file
format only an extension can read, lists it:

```
"needs": [ {"kind": "engine", "id": "blender-cli", "hint": "https://..."},
           {"kind": "extension", "id": "example/sb3-decoder"} ]
```

- Stored in the **project file** (JSON, like `requirements` and `run_config`), and optionally copied into the metadata
  block of the "with markers and layout" export so a copy opened elsewhere can say "this project needs X".
- **Never in the source code**: the code stays clean and runs without Blockliner.
- On open, Blockliner lists what is missing and **asks**; it never installs by itself (the same rule as the run command:
  anything that arrives inside a project file is untrusted until the user approves it).
- Plain exports carry no `needs`.

## 8. How code is saved and imported (current state, for engine authors)

Exports (File menu): plain code; with node markers (`$$$blockliner:node:<id>$$$ start/end` comment lines, flat nodes on
re-import); with markers and layout (markers plus a commented JSON metadata block: names, kinds, nesting, canvas positions,
per-node fingerprints). Project files (`.blockliner`) are JSON; the code is regenerated from blocks.

Import: (1) markers present: nodes rebuilt from the marker pairs, metadata restores names and positions, fingerprints report
nodes edited outside; (2) no markers: `portable.split_top_level` (one node per top-level class or function, blank-line
groups, Python classes as header + method nodes); (3) each node's text is matched to blocks by the pack's reverse patterns,
unmatched lines become Custom Code (about 19 % on 24 real Python files; other languages are rougher); (4) a followed folder
keeps one node per top-level part and writes back only edited nodes.

An engine's **decoder** has the same job as these importers: turn a foreign format into marked text (see
`workflow_import.workflow_to_marked_text` for the existing example), then hand it to the normal import. That keeps one
import path for everything.
