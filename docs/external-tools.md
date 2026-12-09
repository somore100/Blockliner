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

- File endings Blockliner recognises: `.py .js .go .rs .java .cs .c .cpp .html .md .txt` (and header endings). **`.ino`
  (Arduino sketch) is not recognised**, so a sketch is ignored when following a folder **[exists as a gap]**. A sketch is
  C++, so mapping `.ino` to the C++ pack is a small change **[proposed]**. Arduino also wants the sketch folder and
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

1. Map `.ino` (and other plain-text code endings people ask for) to the C++ pack; test with a real sketch folder.
2. Document "use Run Command with `arduino-cli`" once someone has tried it on hardware.
3. An Arduino run recipe with board and port settings (language pack step).
4. `files.read` / `files.write` for extensions, with the folder the user names, so a sync extension can exist.
5. Never: direct memory editing.
