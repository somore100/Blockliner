# Blockliner: self_check.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Blockliner's self-check (no test framework needed, so it also runs in the packaged app).

Some problems only show in a packaged build: a data folder that was left out, a Python that can't be found, a library
that wasn't bundled. Each check here is small, names what it looked at, and says what it found. `run_all` yields
(name, status, detail) one at a time, status being "ok", "fail" or "skip".

`Context` carries what the checks need: where the language packs and UI packs are, the Python command from Settings,
and (optionally) the running app, for the few checks that use it."""

import os
import platform
import re
import sys
import tempfile
import time
from dataclasses import dataclass
from typing import Any, Optional

import app_paths


class Skip(Exception):
    """A check that can't apply here (nothing wrong); the message says why."""


@dataclass
class Context:
    languages_path: str
    ui_packs_root: str
    python_command: str = "python3"
    app: Optional[Any] = None  # the running BlocklinerUI, for the checks that use it


# the folders and files the packaged app must carry (build.py: EXTRA_DATA_DIRS / EXTRA_DATA_FILES)
BUNDLED_DIRS = ("languages", "nodes", "extensions", "ui_packs")
BUNDLED_FILES = ("concepts.json", "LICENSE.md", "feedback.json", "blockliner_mcp.py")


def describe(ctx):
    """Lines about this computer and build, for the top of the report (and for a bug report)."""
    try:
        import about_info

        version = f"{about_info.APP_VERSION} (build {about_info.BUILD_NUMBER})"
    except Exception:
        version = "unknown"
    tk_version = "unknown"
    try:
        import tkinter

        tk_version = str(tkinter.TkVersion)
    except Exception:
        pass
    return [
        f"Blockliner {version}",
        f"Packaged build: {'yes' if getattr(sys, 'frozen', False) else 'no (running from source)'}",
        f"Python {platform.python_version()}, Tk {tk_version}",
        f"System: {platform.system()} {platform.release()} ({platform.machine()})",
        f"Data folder: {app_paths.data_root()}",
        f"Program folder: {app_paths.bundle_dir()}",
        f"Python for running programs: {ctx.python_command or 'python3'}",
    ]


# ---- the checks ----------------------------------------------------------------------------


def check_bundled_files(ctx):
    base = app_paths.bundle_dir()
    missing = [n for n in BUNDLED_DIRS if not os.path.isdir(os.path.join(base, n))]
    missing += [n for n in BUNDLED_FILES if not os.path.isfile(os.path.join(base, n))]
    if missing:
        raise AssertionError("missing from the program folder: " + ", ".join(missing))
    return f"{len(BUNDLED_DIRS)} folders and {len(BUNDLED_FILES)} files are there"


def check_pictures(ctx):
    """Pillow and the part of it that hands pictures to Tk (the logo, file previews)."""
    try:
        import PIL._tkinter_finder  # noqa: F401 - imported by name at run time, so a build can miss it
        from PIL import Image, ImageTk  # noqa: F401
    except ImportError as e:
        if not getattr(sys, "frozen", False):
            raise Skip("Pillow is not installed") from e
        raise AssertionError(f"the build lacks {e.name}") from e
    with Image.open(os.path.join(app_paths.bundle_dir(), "logo.png")) as logo:
        logo.load()
    return "Pillow is there and reads the logo"


def check_data_folder(ctx):
    folder = app_paths.data_root()
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, ".self_check")
    with open(path, "w", encoding="utf-8") as f:
        f.write("ok")
    with open(path, encoding="utf-8") as f:
        assert f.read() == "ok", "what was written was not read back"
    os.unlink(path)
    return "can write and read there"


def check_temp_folder(ctx):
    with tempfile.TemporaryDirectory(prefix="blockliner_check_") as d:
        path = os.path.join(d, "x.py")
        with open(path, "w", encoding="utf-8") as f:
            f.write("print(1)")
    return "programs can be written to the temporary folder"


def _packs(ctx):
    from engine import loader

    return loader.load_all_language_packs(ctx.languages_path)


def check_language_packs(ctx):
    packs = _packs(ctx)
    assert packs, f"no language packs found in {ctx.languages_path}"
    empty = [n for n, p in packs.items() if not p["blocks"]]
    assert not empty, "packs without blocks: " + ", ".join(empty)
    total = sum(len(p["blocks"]) for p in packs.values())
    return f"{len(packs)} languages, {total} blocks"


def check_every_block_writes_code(ctx):
    from engine import renderer

    packs = _packs(ctx)
    bad, total = [], 0
    for lang, pack in packs.items():
        for bid, block in pack["blocks"].items():
            if not isinstance(block, dict) or "template" not in block or block["template"].strip() in ("", "[[code]]"):
                continue  # Raw Code writes whatever is typed into it: empty until then
            total += 1
            params = {p["name"]: p.get("default", "") for p in block.get("params", []) if isinstance(p, dict) and "name" in p}
            unknown = sorted(set(re.findall(r"\[\[(\w+)\]\]", block["template"])) - set(params) - {"body"})
            if unknown:
                bad.append(f"{lang}/{bid}: the template uses [[{unknown[0]}]], which no parameter provides")
                continue
            try:
                code = renderer.render_block(block, params, [] if block.get("is_container") else None, pack["blocks"])
            except Exception as e:
                bad.append(f"{lang}/{bid}: {e}")
                continue
            if not code.strip() or "[[" in code:
                bad.append(f"{lang}/{bid}: wrote {code.strip()[:30]!r}")
    assert not bad, f"{len(bad)} of {total} blocks failed, e.g. " + "; ".join(bad[:3])
    return f"all {total} blocks write code"


def check_node_markers(ctx):
    import portable

    plain = "import os\n\ndef greet():\n    return 1\n\nx = greet()\n"
    chunks = portable.split_top_level(plain)
    assert len(chunks) >= 3, f"split into {len(chunks)} parts"
    marked = portable.wrap_with_classes(chunks, "#", "python")
    assert portable.strip_portable(marked) == plain, "taking the markers away did not give the code back"
    return f"{len(chunks)} nodes, and the code comes back unchanged"


def check_code_to_blocks(ctx):
    app = ctx.app
    if app is None or getattr(app, "current_language", None) != "python":
        raise Skip("needs the window open on Python")
    program = 'total = 0\nfor i in range(3):\n    total += i\nprint("done", total)\n'
    blocks, matched, raw = app.import_code_to_blocks(program)
    assert matched >= 3 and raw <= 1, f"{matched} lines became blocks, {raw} stayed raw"
    return f"{matched} lines became blocks"


def _ui_trees(ctx):
    """(pack, tree) for every UI library: a window holding one of every widget."""
    import ui_designer_model as dm
    import ui_pack
    from ui_tree import UITree

    out = []
    if not os.path.isdir(ctx.ui_packs_root):
        raise AssertionError(f"no UI packs folder at {ctx.ui_packs_root}")
    for language in sorted(os.listdir(ctx.ui_packs_root)):
        packs, notes = ui_pack.find_packs([ctx.ui_packs_root], language)
        assert not notes, f"{language}: {notes[0]}"
        for pack in packs:
            tree = UITree.new(
                pack.id,
                root_type=pack.root_types[0],
                root_name="root",
                props=pack.defaults(pack.root_types[0]),
                is_container=pack.is_container,
            )
            for wtype in pack.widgets:
                if wtype not in pack.root_types:
                    dm.add_widget(tree, pack, wtype, None)
            out.append((pack, tree))
    assert out, "no UI libraries found"
    return out


def check_designer_packs(ctx):
    import ui_gen

    done = []
    for pack, tree in _ui_trees(ctx):
        result = ui_gen.generate(tree, pack)
        assert not result["problems"], f"{pack.id}: {result['problems'][0]}"
        source = ui_gen.render(result, include_run=False)
        compile(source, pack.id, "exec")
        done.append(f"{pack.id} ({sum(1 for _ in tree.walk()) - 1} widgets)")
    return "windows with every widget write valid code: " + ", ".join(done)


# gaps we know about, so the report says so instead of failing every time (also listed in docs/backlog.md)
KNOWN_NO_READ_BACK = {"python/kivy": "the class the designer writes (UIApp) is not read back yet"}


def check_designer_read_back(ctx):
    import ui_gen
    import ui_import_reader

    done = []
    for pack, tree in _ui_trees(ctx):
        source = ui_gen.render(ui_gen.generate(tree, pack), include_run=False)
        back = ui_import_reader.read(source, pack)
        if back.tree is None and pack.id in KNOWN_NO_READ_BACK:
            done.append(f"{pack.id} (known gap: {KNOWN_NO_READ_BACK[pack.id]})")
            continue
        if back.tree is None:
            raise AssertionError(f"{pack.id}: the window was not found when reading its own code ({back.problems[:1]})")
        want, got = sum(1 for _ in tree.walk()), sum(1 for _ in back.tree.walk())
        # a library's own wrappers may read back as plain code, but nothing may be lost
        assert got >= want * 0.9, f"{pack.id}: {want} widgets written, {got} read back"
        done.append(f"{pack.id} {got}/{want}")
    return "code reads back into the designer: " + ", ".join(done)


def _run(ctx, source, timeout=25):
    """(output, error, exit code) of running `source` the way Run does."""
    import program_runner

    run = program_runner.ProgramRun(source, ctx.python_command)
    try:
        run.start()
    except program_runner.RunnerError as e:
        raise AssertionError(str(e).splitlines()[0])
    out, err, code = [], [], None
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            kind, value = run.events.get(timeout=0.2)
        except Exception:
            continue
        if kind == "out":
            out.append(value)
        elif kind == "err":
            err.append(value)
        elif kind == "end":
            code = value
            break
    else:
        run.stop()
        raise AssertionError(f"the program did not finish in {timeout} seconds")
    run.cleanup()
    return "".join(out), "".join(err), code


def check_run_python(ctx):
    out, err, code = _run(ctx, "print(40 + 2)")
    assert code == 0 and out.strip() == "42", f"exit {code}, printed {out.strip()!r} {err.strip()[:100]}"
    import program_runner

    found = program_runner.find_python(ctx.python_command)
    return f"a program ran and printed 42 (with {' '.join(found or [])})"


def check_standard_libraries(ctx):
    out, err, code = _run(ctx, "import json, math, random, datetime\nprint(json.dumps([math.floor(2.5)]))")
    assert code == 0 and out.strip() == "[2]", f"exit {code}, printed {out.strip()!r} {err.strip()[:100]}"
    return "imports of json, math, random and datetime work in a run"


def check_python_has_tkinter(ctx):
    out, err, code = _run(ctx, "import tkinter\nprint(tkinter.TkVersion)")
    if code != 0:
        raise Skip("the Python for running programs has no tkinter, so windows made in the designer can't open there")
    return f"tkinter {out.strip()} is there"


def check_designer_window_opens(ctx):
    """A designer window with every tkinter widget really opens (in the Python that runs programs)."""
    import ui_gen

    pack, tree = next((p, t) for p, t in _ui_trees(ctx) if p.id == "python/tkinter")
    source = ui_gen.render(ui_gen.generate(tree, pack), include_run=False)
    source += "\nui.root.update()\nprint('opened', len(ui.root.winfo_children()))\nui.root.destroy()\n"
    out, err, code = _run(ctx, source)
    if code != 0 and "tkinter" in err and "No module" in err:
        raise Skip("the Python for running programs has no tkinter")
    if code != 0 and ("display" in err.lower() or "TclError" in err and "no display" in err):
        raise Skip("no screen to open a window on")
    assert code == 0 and out.strip().startswith("opened"), f"exit {code}: {(err or out).strip()[-200:]}"
    return f"the window opened ({out.strip()})"


def check_python_libraries(ctx):
    import libraries

    libs, notes = libraries.load_libraries(os.path.join(ctx.languages_path, "python", "libraries"))
    assert libs, "no Python libraries are described"
    assert not notes, notes[0]
    name = "math" if "math" in libs else next(iter(libs))
    lines = libraries.import_lines(libs, [name])
    assert lines and lines[0].strip(), f"no import line for {name}"
    return f"{len(libs)} libraries are described; '{name}' gives {lines[0].strip()!r}"


def check_clipboard(ctx):
    app = ctx.app
    if app is None:
        raise Skip("needs the window")
    app.clipboard_clear()
    app.clipboard_append("blockliner")
    assert app.clipboard_get() == "blockliner", "the clipboard did not hold what was put in it"
    return "copy works"


def check_extensions(ctx):
    app = ctx.app
    if app is None or not hasattr(app, "_ext_all"):
        raise Skip("needs the window")
    bad = [e["manifest"].get("id", "?") for e in app._ext_all if e.get("error")]
    assert not bad, "extensions with an error: " + ", ".join(bad)
    return f"{len(app._ext_all)} extensions are listed"


CHECKS = (
    ("Program files are all there", check_bundled_files),
    ("Pictures can be shown", check_pictures),
    ("Data folder can be written", check_data_folder),
    ("Temporary folder can be written", check_temp_folder),
    ("Language packs load", check_language_packs),
    ("Every block writes code", check_every_block_writes_code),
    ("Node markers round trip", check_node_markers),
    ("Code turns into blocks (Python)", check_code_to_blocks),
    ("UI designer writes code (all UI libraries)", check_designer_packs),
    ("UI designer reads its code back", check_designer_read_back),
    ("Python can be found and runs a program", check_run_python),
    ("Libraries can be imported in a run", check_standard_libraries),
    ("Python libraries are described", check_python_libraries),
    ("That Python has tkinter", check_python_has_tkinter),
    ("A designer window opens", check_designer_window_opens),
    ("Copy to the clipboard", check_clipboard),
    ("Extensions load", check_extensions),
)


def run_one(fn, ctx):
    """(status, detail) of one check; it never raises."""
    try:
        return "ok", fn(ctx)
    except Skip as why:
        return "skip", str(why)
    except AssertionError as why:
        return "fail", str(why)
    except Exception as why:  # a crash is a failed check too, with its kind named
        return "fail", f"{type(why).__name__}: {why}"


def run_all(ctx):
    for name, fn in CHECKS:
        status, detail = run_one(fn, ctx)
        yield name, status, detail


def report(ctx, results):
    """The whole result as text, for the window and for Copy."""
    marks = {"ok": "PASS", "fail": "FAIL", "skip": "skip"}
    lines = describe(ctx) + [""]
    lines += [f"{marks[status]}  {name}: {detail}" for name, status, detail in results]
    failed = sum(1 for _n, s, _d in results if s == "fail")
    lines += [
        "",
        f"{sum(1 for _n, s, _d in results if s == 'ok')} passed, {failed} failed, {sum(1 for _n, s, _d in results if s == 'skip')} skipped",
    ]
    return "\n".join(lines)


if __name__ == "__main__":  # python self_check.py: the same checks without the window
    here = os.path.dirname(os.path.abspath(__file__))
    context = Context(os.path.join(here, "languages"), os.path.join(here, "ui_packs"))
    results = list(run_all(context))
    print(report(context, results))
    sys.exit(1 if any(s == "fail" for _n, s, _d in results) else 0)
