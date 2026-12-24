## Coming next (not released yet)
- **Errors point at the blocks:** when a program run from Blockliner reports an error or a warning, each place of your own code in the Program Output window is a link: a traceback's `File "...", line N`, or a warning's `name:N:`. After a failed run a *Show where it stopped* line follows. Clicking one goes to that file, opens the node in the Blocks layer, outlines the failing block in red for a few seconds (the outline stays through hover) and tints the exact line in the Code panel, also inside a Custom Code block that holds many lines. It works for a single file and for *Run Whole Project*, and says so when the blocks were changed since the run (the line numbers would no longer match).
- **Eyedropper:** the target button in the Code panel (or *Tools > Eyedropper*) turns on a mode that only follows the pointer, so nothing is clicked by accident. Blocks layer: over a block, the lines it wrote are tinted in the Code panel and scrolled into view; over a line of code, the block that wrote it gets an amber outline (a Custom Code block tints only the line you point at). A click on a line goes to its block, also when it is in another node. Nodes layer (the Code panel shows while the mode is on): over a node box, its lines (a class or category: everything inside); over a call wire, the call blocks that make it; over another wire, the lines of both nodes. Esc or the button turns it off; it switches itself off in the Files layer.
- Under the hood: a source map of the generated code (which lines came from which node and block, also in the Code panel with node markers). Nothing to see yet; the pointer features are built on it.

## What's new in 2.9.6
- **Import files, with a preview:** *File > Import Files...* (also *Several files...* in the Import Code window, and *Import Folder...*, which now opens the same window) takes many files at once and shows the nodes each would become before anything is made. Tick nodes off, rename them, merge a node with the next, choose how the code is cut (a node per function or class with a class's methods apart, a class kept whole, or one node per file with no mapping) and where it goes (a new tab for each file, or into the open file). Create is one Undo step. Folders are scanned for known file types; empty, binary or too big files are listed as skipped, with the reason.
- **Wires:** drag the dot at the end of a wire (or an input dot of the node it ends at) away to take the connection out: a red dashed line shows it will be removed when you let go over empty canvas. Let go over another function node and the call moves there. One Undo step either way. A plain click on an input dot still opens its colour menu, but only when you let go, so you can now drag from it.
- **Wires:** connecting two nodes with the black dot now says what it did (a call block was added to the first node) with an Undo button, and double-clicking a wire to remove it is an Undo step too.
- Fixed: a menu left open (a port's colours, a right-click menu) stayed on screen while the view zoomed or scrolled under it. It now closes.
- **Zoomed-out boxes, automatic (optional):** Settings > Canvas has a new checkbox, off by default: boxes stay full when you zoom out, and become title strips only where they would run into each other. A spread-out project keeps its full boxes all the way out. Left off, boxes use the usual rule (strips below 60%). *Show all details* still never switches.
- Zooming the Files and Nodes layers: the flat shapes shown while zooming now end at exactly the size of the real boxes (the real boxes are resized out of sight first, and the shapes ease to that size), also in the *Show all details* look, and past the zoomed-out limit where a box becomes only its title strip. Before, the boxes jumped, and flashed blank, when the zoom stopped. Zooming in from far out in that look no longer shows shapes much bigger than the boxes.
- **Node boxes:** right-click > *Color...* gives a node its own colour (*Default color* takes it back) and *Description...* adds a note that is shown on the box. The box also lists the variables its code sets, and the id is easier to read; click it to copy it.

## What's new in 2.9.5
- Fixed: scrolling with two fingers on a touchpad could make the list jump up and down (sideways movement was read as scrolling).
- Fixed: code generated from imported files could put functions above the imports they need. A function now moves up only when code before it uses it.
- Fixed: a function that returns something or `return None` no longer shows an extra output port named None.
- Fixed: installed builds kept the language packs of the first version ever run, so upgrading never brought new blocks or languages. They are now updated at start. Your own languages and edits stay; anything replaced that may have been edited is kept in `languages_backup` in the data folder.
- Fixed: About showed a plain hexagon instead of the logo in installed builds.

## What's new in 2.9.4
- Fixed: the .rpm could not be installed on Fedora next to another program built the same way (a "conflicts with file" error about `/usr/lib/.build-id`). The package no longer contains those links.
- Fixed: a window opened from another one could end up underneath it (About or Self-check from Settings, message boxes). New windows now open on top of the one you are working in.
- **Import code:** *Add as nodes* puts the code into the current file as nodes, below the ones already there (Undo takes it back). *Nodes in new tab* does what *Open as nodes* did.

## What's new in 2.9.3
(2.9.2 was never published, so its changes are in this list too.)
- **Updating on Linux:** installing a newer .deb or .rpm replaces the old version; no uninstall needed. The entry that `./add_to_open_with.sh` adds for a copy run from source is now called *Blockliner (source)*, so it is not mistaken for the installed one (run the script again to rename it).
- Fixed: in the UI designer, a narrow window cut controls off the text formatting bar (*reset* first, at 1100 px wide nearly all of them). The bar now wraps onto more rows.
- **Open with Blockliner:** Blockliner opens files and folders it is started with. A source file is linked (it asks whether to write changes back into it), a project is loaded. The .deb, .rpm and AppImage list Blockliner under *Open with* for code files; macOS too; on Windows use *Open with > Choose another app*. Running from source on Linux: `./add_to_open_with.sh` adds it for you.
- **A designer window's code as blocks:** *</> Code...* now gives real, editable blocks (imports, the function with each line as its own block) instead of one big Custom Code block. They write exactly the same code. *Back to designer* reads them back, your edits included. A window already held as one code block has a **Split into blocks** button.
- **Node panel on the Nodes layer:** ready-made nodes on the left (empty function, class, category, raw code, UI windows, prebuilt templates and your own). Click to add one in the middle of the view, or drag it where you want it. It has a search box, closes with the edge strip (remembered), and a node saved with *Save as node template* shows up at once.
- Zooming while dragging: the real boxes now come back only after you let go, so nothing is rebuilt under a drag.
- Fixed: the view could still jump when it was moved while a zoom was finishing (the moment the flat shapes turn back into boxes). Whatever moved it now keeps it there.
- **UI designer:** the window title sits in a title bar above the paper, no longer as faint text inside the window.
- Fixed: zooming with the wheel while dragging the Nodes canvas could throw the view thousands of pixels away (and the Nodes layer then opened there too). The zoom no longer takes over the drag's reference point.
- **UI designer:** the "My app" title on the paper scales with the zoom like the rest, and a widget's text is cut to its box instead of spilling out of it.
- **Smooth zoom** on the Files and Nodes canvas (Settings > Canvas > Zoom feel, on by default): the wheel glides to the new zoom instead of jumping a step per notch; *Classic* keeps the old feel. The lowest zoom is now 30% (it was 20%).
- **File window preview:** the open/save window shows what the selected file holds on its right: the first lines of a code file, the files of a Blockliner project, a picture (png, gif), or a folder's contents.
- **Import changes:** code from a chat can be pasted as it is (Python): each whole function replaces the node with the same name, or becomes a new node. A **Format** button shows how to write changes, with an example, to copy for an AI. Shortened code ("... rest unchanged") is now refused instead of being put into the program.
- The terminal timings (Settings > General) now also cover zooming the Nodes canvas and switching Boxes on or off.
- Widget boxes on the Nodes layer (*Boxes*) move and zoom with less work: each window's widgets are looked at once per step, and dragging several nodes redraws the wires once.
- Source files now carry a short ownership header (project, file, repository, author, license), and the pack manifests an `origin` entry. Code Blockliner generates for you never gets one: it is yours.

## What's new in 2.9.1
- **Blocks in the palette go from simple to involved** (Print, Set Variable, Input ... before Try / With / Class), the same order in every language. The list is `languages/block_order.json`.
- **UI designer, colorful:** the widget list has a coloured bar per group with tinted rows, and the Settings panel has coloured headings (the widget's group, Layout, Events). Plain look keeps both dark.
- **UI designer zoom:** text now shrinks and grows exactly with the paper (zoomed out it used to stay big in a small box). The zoom range is 40% to 300%.
- **Self-check** (Help > Self-check..., also in Settings > Help): checks this very build in a few seconds: the bundled files, the data folder, every language pack and block, the UI designer for tkinter, customtkinter and Kivy (writing code, reading it back, opening a window), finding Python and running a program, importing libraries. *Copy result* puts the report on the clipboard for a bug report. `python self_check.py` or `blockliner --self-check` runs the same checks without the window; a release build now runs it on the file it just built.
- **Code panel:** Ctrl+F finds in the code (Enter / Shift+Enter step, Aa for case), and a full-screen button gives it the whole window (Esc or the same button goes back).
- **Searching blocks** now follows what you type after a short pause (Settings > Block palette can turn it back to Enter).
- **UI designer:** the Delete key removes the selected widget (Undo brings it back).
- **UI designer: a formatting bar over the paper** for the selected widget: font, size (− / + or type it), bold, italic, underline, strike-through, text and background colour, and reset.
- Fixed: a narrow palette hid its scrollbar, palette blocks did not widen with the panel, and a short block list or palette could be scrolled into empty space.
- **Colorful look** (new default): palette blocks are cards in their category color with an icon and more room; workspace blocks are tinted, with values in white bubbles. *Settings > Block palette > Look* switches back to *Plain*.
- **UI designer: widgets follow the window's size** (tkinter): *Resize: sideways* (left, right, center, stretch) and *Resize: up/down* (top, bottom, middle, stretch) on each freely placed widget. New screens stretch to fill the window.
- **UI designer (tkinter):** widgets inside a Frame showed in the designer but not in the running window; the frame now gets its size. On *Computer* the design surface is the window's own Size.
- **Program Output** has a Copy button (the selection, or everything).
- **Timings in the terminal** (Settings > General, off by default, or start with `BLOCKLINER_TIMING=1`): how long loading and drawing take, and where the program is if the window stops answering.
- **Lucode** is a language: blocks for variables, rules, `when` / `why`, conditions, loops, commands, lists, text and files, `.luc` files, and Run (needs `lucode` installed). Calls written without parentheses don't get wires yet.
- **More Python blocks**: Take Out Item (`pop` at a position or key), Delete Item, Get Part (slice), Dictionary Keys / Values, Find Position, Count In List, and Except As.
- Fixed on Windows: an imported GitHub workflow step with several lines ran only the first one.
- Fixed: the Linux downloads could fail to start with *GLIBC_2.42 not found* on Pop!_OS, Mint and older Ubuntu. They are now built on Ubuntu 22.04.
- **Clearer File menu.** *Open Project...* (was Open Blockliner File), *Import Code...* (one entry for a file or pasted text: the window has Choose File), *Import Folder...* (was Open Project Folder), *Link a Folder / a File...*, *Save to Linked Files* and *Unlink Folder* (were Follow, Update Source Files, Stop Following), and the four exports under one **Export** submenu. The command palette still finds the old words.
- **Blockliner's own open, save and folder windows** (on Linux): in the app's colours, with **search** that looks through the folder and everything below it, shortcuts (Home, Documents, Downloads, Blockliner saves), a file-type filter and a hidden-files switch. Settings > Files > *Open / save windows* can switch back to the system's. Windows and macOS keep their own unless you choose Blockliner's there.
- **Several AI connections**: Settings > AI can hold many (each with its own address, key and model), and the Companion has a box to switch connection and model. New providers: Google Gemini, DeepSeek, OpenRouter, Mistral, Groq, and *Other OpenAI-compatible API* for any address. *Get models* asks the server which models it has; *Limit the list...* picks which to offer. A saved key is only sent to the address it was saved for, and switching to a connection on another server starts a new conversation. The new providers have not been tried against the real services yet.
- Fixed: buttons in the Import Code window could be cut off with larger desktop fonts. Project Needs has labelled boxes and lists the installed extensions to pick from.
- **Ask the AI Companion about this**: after a run that ends with an error, the output window has *Ask the AI Companion about this error* (it sends the end of the error text), and the line-check bubble of a flagged line has *Ask the AI Companion about this line* (it sends that line and the check's note). The answer appears in the Companion window. Both buttons only show when a provider is chosen in Settings > AI.
- **Tools > Project Needs...**: a project can list the extensions it needs (later engines too), with a hint where to get each. The list is saved in the project file, never in the code. When you open a project that needs something this Blockliner lacks (not installed, or switched off), it says so once. Blockliner never installs anything from the list.
- **Markdown files open as one node per heading** (Import Code File, Paste Code as Nodes, Open Project Folder): text before the first heading becomes an `intro` node, a `#` inside a code fence is not a heading, and the nodes join back into the same file. Markdown and Text keep every line as written: a blank line becomes a Blank Line block, tabs and the two trailing spaces of a Markdown line break stay (only a line of nothing but spaces comes back empty). The Text pack's Title block has a fixed underline (`=` or `-`).
- Fixed: a file that shows Blockliner's marker lines as examples (such as a Markdown document about Blockliner) was cut at those lines when opened, and text after them could be lost. A marker now only counts as a whole line written in the file's own comment style (`<!-- ... -->` in Markdown and HTML, `//` in JavaScript, ...).
- Faster Nodes-layer redraws: when nothing changed (selecting, moving or scrolling) the code is not generated again and the calls between nodes are not worked out again, and the code panel is left alone when its text is the same (500 nodes: about 66 ms to 42 ms per redraw).
- **Tools > AI Companion...** (first step): a chat window that helps you build things yourself. It sends the part of the project Settings > AI allows (by default only the node you are working on, once per conversation; *What is sent* shows it), asks the provider chosen there (Anthropic, an OpenAI-compatible server, or a local model such as Ollama), and answers one step at a time; *Next step* asks for the next one. In Guide mode code in an answer is folded away until you press *Show hidden code*. It never changes your project. Requests run in the background, errors (wrong key, server down) are shown in the window.
- **Settings > AI**: choose a model provider (Off by default; Anthropic, an OpenAI-compatible server, or a local model such as Ollama), its address and model, how much of a project may be sent (default: only the node you are working on) and extra instructions. The API key is kept in an owner-only file in Blockliner's data folder, never in settings, projects or exports. The AI Companion uses them; outside tools still connect through Tools > AI tools connection.
- **Add language** now asks how a comment starts and, optionally, how to run the language (`php {file}` and a file ending such as `.php`), and writes the run recipe into the new pack, so Run in Terminal and Export & Run work for it straight away.
- Arduino sketches (`.ino`) open as C++, also when following a folder.
- **Markdown and Text languages** (a new "Text and data" section in the language dropdown): blocks for headings, paragraphs, lists, tasks, quotes, links, images, code fences, tables and rules (Markdown) and lines, titles, bullets, key/value (Text). They open `.md`, `.markdown` and `.txt` files by their ending, have no Run, and mark nodes with HTML comments (`<!-- ... -->`) so the markers do not show in rendered Markdown.
- Faster redraws on the Nodes and Blocks layers: the line check remembers each line's verdict between redraws and only judges lines whose context changed (250-node file: the check went from about 95 ms to about 30 ms per redraw).

## What's new in 2.9.0
- **Help moved out of the way**: the "How it fits" button is gone from the layer bar; the same explainer is in **Settings > Help** (with the tour and About), the Help menu and the command palette.
- **Run > Run Command...** saves your own run command with the project (`source venv/bin/activate && python gui.py`, `venv/bin/python main.py --debug`, `npm start`, optional folder), and **Run > Run with Project Command** runs it in the output window. It runs in the named folder, else the followed folder, else a temporary folder with the project's files; `BLOCKLINER_PROJECT_DIR` and `BLOCKLINER_RUN_DIR` are set. A command that came inside a project file asks for your OK before its first run on this computer.
- README: how a project is split (file, node, block, markers) and how Run works, including why a run can fail (Blockliner's own Python environment, which file starts) and that custom per-project run commands are not built yet.
- README: a "How does the app work?" section explaining that the layers sit on top of your source code (two ways to work: from blocks, or following a folder of real files).
- The Blocks layer now shows the open node's **run order** and **id** at the right end of the trail: click the order to change it (locked and frozen nodes show a padlock), click the id to copy it. The node right-click menu also has **Copy id**.
- Blocks layer: a small **+** sits on the gap above or below the block under the pointer; click it, type, press Enter and the block goes right there (also inside bodies, and "+ Add Block" uses the same search box). A block's delete, edit and move buttons now show only on the hovered or selected block. Fixed: those buttons were cut off at the right edge in a narrow workspace, and wrapped palette descriptions were centred.
- Project pages: a website in `docs/` (for GitHub Pages), a social preview design (`docs/social-preview.svg`), CONTRIBUTING, SECURITY, CODE_OF_CONDUCT, issue and pull request templates, and `docs/language-packs.md` (the pack format). The README's language table now says what is true: Run works for Python, JavaScript, C, C++, C#, Java, Rust and Go when their tools are installed (it said Python only). `docs/screenshots-needed.md` lists the real screenshots still to capture.
- The code is now formatted by ruff (`ruff format .`, 140 columns, quotes left as they were), and CI and the pre-push hook check it. This one commit touches most files and changes no behaviour (the program trees are identical; only docstring spacing differs). It is listed in `.git-blame-ignore-revs` so `git blame` skips it (`git config blame.ignoreRevsFile .git-blame-ignore-revs`).

- CI and release builds now install exact dependency versions from `constraints.txt` (the versions the tests were last run with), so a build is made from the same pieces that passed. `requirements.txt` keeps the loose ranges for running from source.
- The "Allow this change?" box for an AI tool or extension edit now shows what it would put in (the first lines of new code, the block and its parameters, the rename), not only a one-line summary.

- Followed folders: the periodic look at the folder (stat and hash of every file) now runs on a background thread, so a big folder no longer stalls the window (it cost about 80 ms every tick at 2000 files). A look that started before one of Blockliner's own writes is thrown away. For extensions that can read the project, the check for a changed project backs off on big projects (never more than about 10% of the time).

- Added a lint check (ruff: unused or undefined names, syntax errors) that runs in CI before the tests and in the pre-push hook; cleaned the 70 unused imports it found. It also caught a line that was a syntax error on Python 3.11.

- Errors are now written to a log file (`logs/blockliner.log` in Blockliner's data folder, 3 files of 200 KB): uncaught errors in timers, buttons and background threads, with their traceback, plus the warnings that used to go to a console that packaged builds do not have. Attach it to a bug report.
- Documentation brought in line with the code: the extension API is built (outside extensions run as separate programs); file access (`files.read`/`files.write`), keyring storage and a sandbox are not.

- Fixed: a change made by an AI tool or extension to a followed file you are not looking at is now written to that file (it used to stay on screen only and be lost on the next outside change). If you approve such a change while another program edits the project, Blockliner refuses it ("the project changed while you were deciding") instead of overwriting that edit.

- Fixed: closing Blockliner no longer throws away edits to followed files that were still waiting to be written (it writes them, or asks in "only on request" mode and then checks before closing). Writing back keeps a file's permissions (an executable script stays executable), and a symlinked file is now read-only instead of being replaced by a copy.

- Fix a syntax mistake for you: when a run dies on a SyntaxError that is a mechanical one (a doubled or stray `:`, a missing `:` after if/for/def/else..., `=` instead of `==` in an if, an extra or unclosed bracket, tabs mixed with spaces), Blockliner finds the node that owns the line, shows before/after and asks. Yes applies it as one Undo step and runs again. It only offers a repair that makes the program compile (or gets past that line); frozen nodes and anything it is unsure of are left alone. Whole-project runs are not covered yet.

- Run > Project Requirements...: a list of the packages the project needs, saved with it. Run installs what is missing (asking first by default, see Settings > Running code) into Blockliner's own environment before it starts; "Find in code" fills the list from the files' imports, and it can be exported as requirements.txt. A package installed because a program asked for it is added to the list.

- Run > Run Whole Project: every Python file of the open project is written side by side (under its tab name, followed files keep their folder), so `import helper` works between them, and the file you are looking at starts. Tracebacks name the project's own files. "Run in Blockliner" still runs just the open file.

- Files saved with node data now remember a fingerprint of each node's code. When you open such a file after editing it elsewhere, Blockliner tells you which nodes were edited outside (the file's code is used, as before). Whitespace-only changes don't count; older files without fingerprints open silently.

- File menu regrouped: Save / Open (Blockliner file, project folder) / Import (code file, pasted code, workflow, AI changes) / Follow / Export. "Load" is now "Open Blockliner File..." and "Open Code File" is "Import Code File...". Export has three explicit forms: plain code, with node markers, or with markers and layout data ("Export Code..." still follows Settings).

- Freeze a node (right-click > Freeze): its blocks, code view, name, order and place can't be changed or deleted, and file/AI updates skip it, until you choose Unfreeze and type its exact name. Saved in project files and the portable metadata.

- Running code now follows a "run" recipe in each language pack's manifest (python, c, cpp, rust, go, javascript, java): tries python3/python/py, g++/clang++ etc., compiles first when needed, and says what to install when a tool is missing. Export & Run shows the same command.


- **Hand-written UI into the designer**: when you import Python code that builds a tkinter or customtkinter window, Blockliner offers to open the window in the UI designer (or use *Open as UI window* in the Import Code dialog). Widgets, layout (grid/place), title and size are read; handlers become links to their function nodes; options the designer has no field for stay as an **Other options** line you can edit; anything else around the window is kept as code. See docs/ui-import.md.
- **UI import, more shapes**: class-based tkinter windows (`class App(tk.Tk)` or `class App: __init__(self, master)`), `.pack()` (new *pack* layout: side, fill, expand, padding, anchor) and **hand-written Kivy** (`class MyApp(App)` with `build()` and `add_widget`) are read too. The Kivy pack gained **Grid box** (GridLayout) and **Box** (BoxLayout) containers, whose widgets use a *cell* layout (fixed width/height or share the space). `.kv` files are not read yet.
- **Copied nodes are kept**: if a node's marker block is copied in the code (same id twice), the copy now becomes its own node (`name (copy)`, running right after the original) instead of being dropped, and a note says so.
- **Missing packages install themselves**: when a run stops on `No module named 'x'`, Blockliner offers to install the package and runs again (Settings > Running code > *Missing packages*: ask first, install automatically, or never). Packages go into Blockliner's own virtual environment (made with `--system-site-packages`, so tkinter and what you already have stay visible), never your system Python; if a venv can't be made it falls back to `pip install --user`, and if the system refuses pip it tells you what to install instead. Import names are mapped to package names (`cv2` is `opencv-python`), modules that ship with Python are never pip-installed, and tkinter says which system package has it. If the Python command isn't found, `python3`, `python` and `py` are tried.
- **File > Apply AI Changes...**: paste changes an AI chat suggested and apply them without line numbers. Each change names a function (node) and quotes the code to find (or replaces the whole function, or adds a new one); you review a before/after for each, and the ticked ones are applied as one undoable step. *Copy instructions for AI* gives the chat the format to use. See docs/ai-changes.md.

## What's new in 2.8.0

**Import**
- Importing code as nodes is much better: groups of code separated by blank lines become separate nodes (import-only groups are named `imports`), and in Python a class becomes a class node with a header node and one node per method. Multi-line statements stay one block, and unrecognised headers keep their body inside a Custom Block, so much less ends up as raw code.
- The **Import Code** dialog has two clear choices, *Convert to blocks (this node)* and *Open as nodes (new tab)*, and its buttons are no longer cut off in a small window.
- **File > Import GitHub Workflow...** opens a workflow file as Python nodes: one per job, `needs` as wires, `run:` steps as shell commands.

**UI builder**
- Menu bar widgets (menu bar, menu, menu item, separator) for tkinter, drawn as a strip under the window title.

**Linux**
- New `.deb` (Debian, Ubuntu) and `.rpm` (Fedora: `sudo dnf install ./blockliner-*.rpm`) packages next to the AppImage.

**Also in this version**
- Followed folders: presence is the built-in extension "Who is editing" (off until you enable it in the extension manager; it has a side panel listing who is where). Each Blockliner shares which node it has open or is editing through a small file in the folder (kept out of git); node boxes show the other people, and a warning appears when you edit the same node.
- Followed files: the "File changed on disk" dialog has a new **Merge** answer. Your edit and the change on disk are merged node by node; nodes only one side changed are taken as they are, nodes both sides changed differently are asked about (theirs / mine / both) or written as git-style conflict markers. A file with markers is read-only until **File > Resolve Conflicts...** (or your editor) resolves them.
- Followed files: Settings can now write edits automatically after a pause you choose, or only when you choose File > Update Source Files.
- Nodes layer: a node box no longer shows a thick border; its resize grips are laid over the same thin ring as a file box.

## What's new in 2.7.0

- Following a folder with write-back: renaming a function or class node renames it in the file, including its calls (strings, comments and members are left alone) - Python, JavaScript/TypeScript, Go, Rust, Java, C# and C/C++. The other followed files that use it (imports, same-package files, includes) are fixed too.
- Fixed: writing back a followed file whose tab was not the one on screen used the wrong language's block pack, which could write code in another language into the file.
- Following a folder with write-back: changing a node's execution order moves it in the file too.
- Following a folder with write-back: when a file changes on disk while you have an edit waiting, a dialog asks: keep mine (overwrite the file), take theirs (drop my edit) or save mine as a copy.

## What's new in 2.6.0

**Follow a folder** (File > Follow a Folder...)
- Point Blockliner at a folder of source files and every file becomes a file tab, cut into nodes (works for Python, JavaScript, Go, Rust, Java, C#, C and C++). When another program or an AI tool changes a file, the layers update by themselves and your nodes keep their places, even when a function is renamed.
- Optional **write-back**: when you follow, choose to let edits made to a block go back into the file. Only the nodes you edited are rewritten; everything else stays exactly as it was, including odd formatting, tabs and Windows line endings. A file another program changed in the meantime is never overwritten. Files that cannot be written back exactly stay read-only, with a notice saying why.
- The folder is remembered and offered again at the next start. File > Stop Following the Folder forgets it.

**Smoother**
- Rebuilding a canvas with many nodes shows the new boxes first (120 nodes: about 0.3 s instead of 1.5 s); the old ones are cleaned up in the background.

**Fixes**
- The Ctrl+wheel scroll test no longer fails on slower displays.

Windows and macOS builds have had much less real-world testing than Linux. Please report problems with your system and what you were doing.

---

**Windows:** run `Blockliner.exe`.
**Linux:** `chmod +x Blockliner-x86_64.AppImage`, then run it. Or install the `.deb` (`sudo apt install ./blockliner_*.deb`) or the `.rpm` (`sudo dnf install ./blockliner-*.rpm`).
**macOS:** pick the zip for your Mac (`AppleSilicon` for M1 or newer, `Intel` for older ones; Apple menu > About This Mac tells you). Unzip it, drag `Blockliner.app` to Applications, then right-click it and choose **Open** the first time (the app is not signed with an Apple developer account).
