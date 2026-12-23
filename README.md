<p align="center">
  <img src="logo.png" width="110" alt="Blockliner logo" />
</p>

<h1 align="center">Blockliner</h1>

<p align="center">
  <b>Visual programming. Real code.</b><br>
  Build software visually using connected nodes and drag-and-drop programming blocks, then generate real, editable source code:
  Python, C, C++, C#, Java, JavaScript, Rust, Go, HTML or Lucode. A cross-platform visual programming IDE for Linux, Windows and macOS.
</p>

<p align="center">
  <a href="https://github.com/somore100/Blockliner/releases"><img alt="Latest release" src="https://img.shields.io/github/v/release/somore100/Blockliner?include_prereleases&label=release" /></a>
  <a href="https://github.com/somore100/Blockliner/stargazers"><img alt="GitHub stars" src="https://img.shields.io/github/stars/somore100/Blockliner?style=flat" /></a>
  <img alt="Status: beta" src="https://img.shields.io/badge/status-beta-orange" />
  <img alt="Generates 10 programming languages" src="https://img.shields.io/badge/generates-10%20programming%20languages-4c8bf5" />
  <img alt="Platforms: Linux, Windows, macOS" src="https://img.shields.io/badge/platform-Linux%20%7C%20Windows%20%7C%20macOS-lightgrey" />
  <img alt="Python 3.11+" src="https://img.shields.io/badge/python-3.11%2B-3776AB" />
  <a href="LICENSE.md"><img alt="License: source-available" src="https://img.shields.io/badge/license-source--available-blue" /></a>
</p>

<p align="center">
  <a href="https://somore100.github.io/Blockliner/">Website</a> ·
  <a href="#screenshots">Screenshots</a> ·
  <a href="#download">Download</a> ·
  <a href="#quick-start">Quick start</a> ·
  <a href="#how-does-the-app-work">How the app works</a> ·
  <a href="#how-it-works">Layers and wires</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#supported-languages">Languages</a> ·
  <a href="#status">Status</a> ·
  <a href="#roadmap">Roadmap</a> ·
  <a href="#license">License</a>
</p>

---

Blockliner is a desktop **visual programming IDE** (Python + Tkinter) that combines **block-based programming**, **node-based programming** and **multi-language source code generation**, for people who want the structure of visual programming without giving up real code. You assemble logic from blocks, group it into **nodes**, and connect nodes with **wires**. Blockliner generates ordinary, properly formatted source files, and you can read, edit and export that code at any time.

It exists to fix one problem: **remembering exact syntax**. Most block tools are made for teaching and stop at small programs. Blockliner is aimed at real projects: many files, many languages, and a way out to plain code whenever you want one.

## How does the app work?

**Blockliner is not a separate editor that hands you a generated file at the end.** It is a visual layer on top of your source code, the way an editor like VS Code works on files in a folder: the code is the real thing, and the Files, Nodes, Blocks and Code layers are different ways of looking at and changing it.

```
 your source files (.py, .js, .go, .rs, ...)
        │  split into nodes: each function, class, or run of loose code is one node
        ▼
 nodes ──► blocks inside each node ──► the four layers you see
        ▲                                   │
        └──── an edit is written back ◄─────┘   (as code, in the same place)
```

**Two ways to work, one model:**

| | Start from blocks | Link a folder (source-first) |
|---|---|---|
| Where the truth lives | the Blockliner project file | your real source files on disk |
| Where the code comes from | generated from your blocks | the files themselves |
| Edit in another editor, or let an AI tool edit | picked up when you re-import | picked up live: the layers refresh by themselves |
| Edit a block | the code panel updates | the edit is written into that node's lines in the file (opt-in) |

You choose **File > Link a Folder** to work on files that already exist. Nodes are created automatically from each file; renamed functions keep their place on the canvas. With write-back turned on, Blockliner changes only the node you edited, writes atomically, and never writes over a file that another program changed first (it asks: keep mine, take theirs, or save mine as a copy). A line Blockliner doesn't recognise stays a Raw Code block holding its exact text, so reading a file and writing it back changes nothing. More detail in [docs/source-first-mode.md](docs/source-first-mode.md).

**The layers are built from the code, not stored next to it.** Wires between nodes are worked out from the calls and variables in the code, so the graph and the code can't drift apart; deleting a wire deletes the call it stood for. The code panel is editable, and typing there turns back into blocks.

### How a project is split

Big to small: **a file holds nodes, a node holds blocks, and a block is one line of code.** (The app shows the same picture in **Settings > Help > How is a project built?**, also in the Help menu.)

| Level | What it is | Example |
|---|---|---|
| **File** | One program in one language. A project holds one or more files. | `entry.py` |
| **Node** | A batch of code that does one job, like asking the age or checking it. Nodes run in order; wires show how they connect. | `ask_age`, `check_age`, `goodbye` |
| **Block** | One line of code. A block like `if` can hold more blocks inside it. | `age = int(input('Age? '))` |

In the Code layer, the grey marker lines remember where each node starts and ends:

```python
# $$$blockliner:node:ask_age$$$ start
age = int(input('Age? '))
# $$$blockliner:node:ask_age$$$ end
# $$$blockliner:node:check_age$$$ start
if age > 18:
    print("allow entry")
else:
    print("too young")
# $$$blockliner:node:check_age$$$ end
# $$$blockliner:node:goodbye$$$ start
print("bye")
# $$$blockliner:node:goodbye$$$ end
```

A file with no markers (one you wrote yourself, or one you followed from a folder) is split by its structure instead: each top-level function or class becomes a node, and the loose statements between them are grouped.

### How Run works, and why a run can fail

**Run** starts your code with a program on your computer, in its own process (with Stop and an input box). It is a convenience for trying things, not a copy of your project's own start-up routine, so these can go wrong:

- **Python** runs in a virtual environment that Blockliner keeps for itself (in its data folder), not in your project's `venv`. A package you installed only in your own environment may be "missing"; Blockliner can install what a project needs there (ask first, install automatically or never, in Settings). The Python it starts from is the **Python command** in Settings.
- **Which file starts.** A single-file run starts that file. **Run > Run Whole Project** puts every Python file of the project side by side and starts the one that is open, so a project whose real entry point is `main.py` or `gui.py` only runs right when that file is the open one.
- **Other languages** use their own tools (see [Supported languages](#supported-languages)), compile first when needed, and say what to install when a tool is missing. The C++ compiler can be chosen in Settings.
- **Your own run command:** **Run > Run Command...** saves a command with the project, such as `source venv/bin/activate && python gui.py` or `venv/bin/python main.py --debug`, and **Run > Run with Project Command** runs it in the usual output window (Stop and an input box work). It runs through bash (cmd on Windows), in the folder you name, else in the followed folder, else in a temporary folder holding the project's generated files side by side; `BLOCKLINER_PROJECT_DIR` points at the folder the project is saved in. Because the command is saved in the project file, a command that came with a file you opened asks for your OK before it first runs on this computer.

**What this is not.** Blockliner is not a full code editor: you can edit the code in its Code layer, but for heavy text editing you will still want your own editor, and Blockliner follows along. Following a folder uses the same path for every language, but Python gets the most real blocks (typed code snaps into structured blocks only for Python); in the other languages more code stays as raw blocks. See [Known limitations](#known-limitations). It is beta software: keep backups of anything you care about.

## What it is, and what it isn't

- It **is** a visual layer on top of real programming languages: every block and node becomes ordinary source code that you own and can edit by hand.
- It is **not** a no-code app builder. Nothing is hidden or locked; you still write programs, you just stop retyping syntax.
- It is **not** a teaching toy. Tools like Scratch are built for learning and run programs in their own player; Blockliner outputs plain source files in the language you pick.
- It is **not** a web or Electron app. It is a small Python/Tkinter desktop program.

## Screenshots

**Nodes layer**: every function is a node. Wires and ports are drawn from your code.

<p align="center">
  <img src="docs/nodes-layer.png" width="92%" alt="Blockliner Nodes layer: nodes with coloured input and output ports connected by dashed blue data wires and a solid green call wire" />
</p>

**Blocks layer**: edit one node as blocks, with the generated code beside it.

<p align="center">
  <img src="docs/blocks-layer.png" width="92%" alt="Blockliner Blocks layer: block palette on the left, a function built from blocks in the middle, generated Python code on the right" />
</p>

## Why Blockliner

- **Real code, always visible.** Blocks never hide the output: the generated source is one click away, and editing it syncs back to the blocks.
- **Not a dead end.** Anything the block library can't express stays as a *Raw Code* block, so you are never stuck.
- **Built for more than one file.** Projects have files, files have nodes, nodes have blocks.
- **Twelve languages (ten of code, plus Markdown and plain text) from one editor**, defined by plain JSON language packs you can extend.
- **Wires are derived, never stored.** The graph and the code can't drift apart. See [How it works](#how-it-works).

## Who it's for

| You are | What you get |
|---|---|
| **Learning to code** | Concepts without the syntax errors, and the real code to read next to your blocks |
| **An intermediate developer** | Less repetitive typing, the same logic in ten languages |
| **An advanced developer** | Reusable node templates, custom blocks and language packs, and a code panel that never locks you out |

## Download

Prebuilt downloads (Windows `.exe`, Linux `.AppImage`, `.deb` for Debian/Ubuntu and `.rpm` for Fedora/RHEL, macOS zips for Apple Silicon and Intel) are attached to each version on the
**[Releases page](https://github.com/somore100/Blockliner/releases)** once the automated build for that version has finished.
If there is no download for your system yet, [run it from source](#quick-start); it takes a few minutes.

Linux packages: `sudo apt install ./blockliner_*.deb` (Debian, Ubuntu) or `sudo dnf install ./blockliner-*.rpm` (Fedora). The Linux downloads are built on Ubuntu 22.04 and need glibc 2.35 or newer.

**Updating:** run the same command on the newer `.deb` or `.rpm`. The package is always named `blockliner`, so it replaces the installed version; there is nothing to uninstall first. An `.AppImage` is a single file: delete the old one. Your settings and projects stay.

The packages also list Blockliner under *Open with* for code files. **Help > Self-check** checks that an installed copy has everything it needs.

## Quick start

You need **Python 3.11+** and **tkinter**. Tkinter is bundled with the python.org installers on Windows and macOS; on Linux it is a separate package that the setup script installs for you. With a Homebrew Python on macOS, install the matching `python-tk` package first.

**Linux / macOS**

```bash
git clone https://github.com/somore100/Blockliner.git
cd Blockliner
./setup_venv.sh
venv/bin/python main.py
```

**Windows (PowerShell)**

```powershell
git clone https://github.com/somore100/Blockliner.git
cd Blockliner
python -m venv venv
venv\Scripts\pip install -r requirements.txt
venv\Scripts\python main.py
```

Your first five minutes: pick a language, add a **Print** block from the palette, and press **Run** (it runs in its own process, with a Stop button; Python needs nothing extra, other languages need their own tools installed). Each file has one language; switching it empties the blocks, because blocks can't be converted between languages.

## How it works

Blockliner has four layers, switched from the bar at the top right. Each one is a closer look at the same project:

| Layer | What you see |
|---|---|
| **Files** | The files in your project and how they import each other |
| **Nodes** | The nodes of one file as a canvas of boxes and wires |
| **Blocks** | The blocks inside one node (drag from the palette) |
| **Code** | The generated source, editable, synced back to the blocks |

**Nodes and wires.** A node is a part of your program: usually a function, or a group of statements. Calls between nodes appear as wires automatically; dragging a wire between two nodes writes the call for you. Delete the wire (double-click it, or drag its end away) and the call goes with it; drop the end on another node to move the call there. Wires come in three kinds, all derived from the code:

| Wire | Meaning | Look |
|---|---|---|
| **Call** | one node runs another | solid green |
| **Data** | a node uses another node's result, or reads a variable it sets | dashed blue |
| **Import** | one file imports another | dotted violet |

**Ports.** A node's public interface is shown as coloured dots. A function's parameters are its inputs; its returned values are its outputs. A node with no function offers the variables it assigns as outputs. Drag an output onto another node or onto one of its inputs to wire them together. A **category** shows on its edge every output of the nodes inside it that nothing inside uses.

**Organising.** Nodes have a visible run order. You can *Ignore* a node (leave it out of the output) or *Skip* it (bypass it: its code and every call to it appear as `##` comments). **Categories** open like folders; **groups** are labelled coloured regions on the canvas. **Node templates** let you save a node and reuse it.

**Code in, code out.** Export real source files. Edit the generated code and the blocks follow. Import an existing file: Blockliner recognises what it can and keeps the rest as editable raw code. **File > Import Files...** (or *Import Folder...*) takes many files at once and shows the nodes each would become, where you can leave nodes out, rename or merge them and choose how the code is cut, before anything is made. **File > Import Code...** takes pasted text or a chosen file and can turn it into blocks in the current node, or open it in a new tab as nodes, split at blank lines and top-level definitions (in Python a class becomes a class node with one node per method; a Markdown file gets one node per heading). **File > Apply AI Changes...** applies changes a chatbot suggested, by function name and quoted code instead of line numbers, with a before/after review and Undo. A Python program that builds a tkinter or customtkinter window can be opened **in the UI designer** (the window becomes a designer window, the rest ordinary nodes; see docs/ui-import.md). **File > Import GitHub Workflow...** opens a workflow as one node per job, with `needs` as wires. In Python, typing an expression into a block's slot converts recognised patterns (such as a function call) into structured sub-blocks, and leaves anything else as plain text.

## Architecture

[![Architecture diagram](https://gitdiagram.com/diagram-badge.svg)](https://gitdiagram.com/somore100/blockliner?utm_source=readme&utm_medium=badge)

*The diagram is generated automatically by [GitDiagram](https://gitdiagram.com/somore100/blockliner) from this repository. Source: GitDiagram; added 2026-11-05. Being machine-made, it can lag behind the code; the notes below and `docs/design-extensions.md` are the reference.*

In short:

- **Pure core.** Language packs, the block engine, project files, libraries, line checks and the UI-designer model have no Tk in them and are tested without a window.
- **Shell and editors.** The window (`ui*.py` mixins) asks an editor registry (`editors.py`) which editor owns the centre panel. Code Builder's canvas and blocks are the default; the UI designer is a separate component that reaches Code Builder only through `codebuilder_api.py` and `designer_port.py`.
- **Commands.** Menus and the command palette (Ctrl+Shift+P) are built from one command registry (`commands.py`).
- **Extensions.** Extensions run as separate processes and talk to Blockliner over JSON lines with permissions; an AI tool can be connected through a local MCP bridge. Packages can be installed from a local depot folder. See `docs/design-extensions.md`.
- **AI Companion (first steps).** Tools > AI Companion... helps you build a feature yourself, one step at a time, instead of writing it for you. Set up one or several models in Settings > AI (off by default; Claude, ChatGPT, Gemini, DeepSeek, OpenRouter, Mistral, Groq, any OpenAI-compatible API, or a local model such as Ollama so nothing leaves your computer) and switch between them in the Companion. It sends only what you allow (by default the node you are working on), never changes your project, and in Guide mode keeps code out of its answers. When a run fails or the line check flags a line, *Ask the AI Companion about this* sends just that error or line. Plan: `docs/ai-companion.md`.
- **A project says what it needs.** Tools > Project Needs... lists the extensions a project only works with (and where to get them). Opening the project tells you what is missing; nothing is ever installed by itself.
- **Your data** lives in the OS user-data folder (`~/.local/share/blockliner`, `%APPDATA%\Blockliner`), copied once from the old location; set `BLOCKLINER_DATA_DIR` to choose another.

## Supported languages

| Language | Generates code | Run from the app | Needs installed on your machine |
|---|:---:|:---:|---|
| Python | ✅ | ✅ | `python3`, `python` or `py` |
| JavaScript | ✅ | ✅ | `node` |
| C | ✅ | ✅ (compiles, then runs) | `gcc`, `cc` or `clang` |
| C++ | ✅ | ✅ (compiles, then runs) | `g++` or `clang++` |
| C# | ✅ | ✅ | `dotnet-script` |
| Java | ✅ | ✅ (compiles, then runs) | `javac` and `java` |
| Rust | ✅ | ✅ (compiles, then runs) | `rustc` |
| Go | ✅ | ✅ | `go` |
| HTML | ✅ | | nothing to run; open the file in a browser |
| Markdown | ✅ | | nothing to run; any Markdown viewer shows it |
| Text | ✅ | | nothing to run |

"Run from the app" means Blockliner starts your own installed tool on the generated file, in a separate process with a Stop button and an input box. Blockliner does not bundle any compilers; when a tool is missing it says what to install. Run recipes for the non-Python languages are newer and have had less testing than Python's. Generated C, Go and Rust output may still need a program skeleton to compile (see the roadmap).

Each language is a folder of JSON files under `languages/` (one file per block), so adding a language or a block means adding files, not changing the program. There is also a custom block builder inside the app. Smart slots currently work for Python only.

## Status

**Beta (version 2.x).** The core is built and used daily by its author: you can build, wire, save, reopen and export projects in all ten languages. Beta here means:

- It is developed and tested mainly on **Linux**. Windows and macOS builds exist but have had much less real-world use.
- Some newer features have only been tested automatically (a headless UI test suite of 120+ files), not on every desktop.
- File formats can still change between versions. **Keep backups of projects you care about.**
- Some features are partial; see [Known limitations](#known-limitations).

## Known limitations

- Run works for Python, JavaScript, C, C++, C#, Java, Rust and Go, but only if that language's tools are installed (see [Supported languages](#supported-languages)); HTML has nothing to run. Python's run is the best tested.
- Importing existing C, C++, C# or Java code puts it inside the app's generated `main`/class wrapper, and in these languages raw code blocks lose indentation and blank lines.
- Code that Blockliner doesn't recognise stays as raw code; there is no full automatic conversion of arbitrary projects yet.
- Zoomed-out (compact) node boxes have no ports.
- Outside extensions can read and edit the project (with permissions) but cannot yet read or write files on their own (`files.read` / `files.write` are declared, not implemented) and are not sandboxed: they run as you.

## Roadmap

**Done**

- [x] Block editor, code generation and the JSON language-pack system
- [x] Ten language packs: Python, C, C++, C#, Java, JavaScript, Rust, Go, HTML, Lucode
- [x] Custom block builder
- [x] Code-to-blocks import and live sync from the code panel
- [x] Import as nodes: blank-line groups, Python class methods, multi-line statements, GitHub workflows
- [x] Menu bar widgets in the UI builder
- [x] Smart slots for Python (typed code snaps into structured blocks)
- [x] Node-and-wire canvas: drag-to-wire, wires derived from code, run order, zoom and pan
- [x] Ports (inputs and outputs from function parameters, returns and variables), drag a port onto a node or input
- [x] Wire kinds: call, data and import, each with its own look
- [x] Categories (with output ports), groups, Ignore and Skip, multi-select and multi-open
- [x] Node templates
- [x] Projects: save and reopen workspaces, open a whole folder
- [x] Zoom level-of-detail (compact boxes when zoomed out)
- [x] About window, top-bar menus, settings
- [x] Automated release builds (Windows, macOS Apple Silicon and Intel, Linux AppImage, `.deb` and `.rpm`), gated by the tests
- [x] Guided tour, a "How it fits" explainer, Node Input/Output blocks and *Make this node a function*
- [x] Run in its own process with Stop and an input box
- [x] Safer saving: Ctrl+S, all-or-nothing writes with a .bak, recovery copies after a crash
- [x] Source-first mode, phase 1: File > Link a Folder - nodes made automatically, layers follow outside edits, renamed functions keep their place, folder remembered ([design](docs/source-first-mode.md))
- [x] Source-first mode, phase 2: opt-in write-back - an edited block is spliced into its file (only the edited nodes, atomic, never over a file another program changed first)
- [x] Source-first mode, phase 3: a "file changed on disk" dialog (keep mine / take theirs / save as copy)
- [x] Source-first mode: node order written back
- [x] Source-first mode: renames written back, with the files that use the name fixed too (Python, JS, Go, Rust, Java, C#, C/C++)
- [x] Team editing, phase A: node-level three-way merge with conflict markers (docs/team-editing.md)
- [x] Team editing, phase B: presence (who has which node open or is editing it, with the starting line)
- [x] A custom run command per project (your own venv, which file starts, arguments), instead of only Blockliner's own run environment
- [x] Calmer zoom: the wheel glides to the new zoom (*Classic* is in Settings), 30% at the lowest
- [x] Wires to and from categories and classes (rolled up to the box, with a count) and a legend for the wire kinds
- [x] Settings in categories
- [x] A designer window's code as real blocks, a ready-made node panel, *Open with Blockliner*, and a self-check every release build runs
- [x] Wires between files on the Files layer, drawn from their imports

**Next**

- [ ] Testing and polish on Windows and macOS (the builds check themselves; real use is still little, the author develops on Linux)
- [ ] Program skeletons so C, Go and Rust output compiles (C++, C# and Java already get one)
- [ ] Reading a Kivy window made by the designer back into the designer (tkinter and customtkinter already do)
- [ ] Drag a wire between two files to write the import
- [ ] Group ⇄ category conversion
- [ ] Output ports that follow the branches of a node's code (call wires are already labelled with their branch)
- [ ] Source-first mode, later: write-back and renames for more languages, renames outside the followed folder
- [ ] More blocks for every language (ongoing)

**Toward 3.0** (no date; [what counts as 3.0](docs/backlog.md#what-would-make-this-30-versioning-rule))

- [ ] A project layer above single projects: connect several into a library ([idea](docs/backlog.md#a-layer-above-the-project-library-idea))
- [ ] A choice of interface besides Tk, added rather than replacing it: Kivy, web, or one written in another language such as Rust or Java

**Later / ideas**

- [x] Plugin and extension API (process-isolated, JSON lines, permissions; file access and a sandbox are still to do)
- [ ] Growing the library of prebuilt and custom node templates
- [ ] Full "open an existing project" conversion into nodes and blocks (the first step is source-first mode)
- [ ] More languages able to run inside the app
- [ ] Block descriptions that show the real generated syntax
- [x] Plain text and Markdown packs (blocks, `.md`/`.txt` open by ending, no Run; Markdown opens as one node per heading)
- [ ] More non-code files inside a project, in order: JSON, then shell scripts and terminal commands for Unix and Windows (see [the plan](docs/backlog.md#other-languages-and-non-code-files-order-not-dates))
- [ ] A "push to git" button

## Contributing

Ideas, bug reports and language packs are welcome: open an [issue](https://github.com/somore100/Blockliner/issues) (there are templates for bugs and feature requests). Because Blockliner is in beta, please include your operating system and the language you were generating when you report a problem. See [CONTRIBUTING.md](CONTRIBUTING.md) for pull requests, custom blocks and new languages, [docs/language-packs.md](docs/language-packs.md) for the pack format, [SECURITY.md](SECURITY.md) for vulnerabilities and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

To run the tests:

```bash
venv/bin/python tests/run_all.py            # everything (git config core.hooksPath githooks runs it before every push)
venv/bin/python tests/run_all.py --pure     # only the tests that need no window
venv/bin/python tests/run_all.py tour       # only tests whose file name contains "tour"
```

Each test runs in its own process with an empty data folder (your real settings are never touched) and message boxes are answered automatically. The interface tests need a display; on a headless machine run `xvfb-run -a venv/bin/python tests/run_all.py`. Tests that are known to need a window manager are listed in `tests/expected_failures.txt`. GitHub runs the same thing (`.github/workflows/tests.yml`) on every push and before a release is built.

## License

Blockliner is **source-available**, not open source, under the [PolyForm Shield License 1.0.0](LICENSE.md). You can read it, run it, modify it and share it, including for work and paid projects. You may not use it to offer a competing product, such as selling a copy or a hosted clone. Programs you make with Blockliner are yours, free of charge, to use under any terms. The name and logo are not licensed to forks. See [NOTICE.md](NOTICE.md) for details.

> Not a toy, and not a replacement for code: a different way to write it.
