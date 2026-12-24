# Blockliner: tests/test_error_point.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Errors point back at the blocks: the traceback places are found, a run that fails gets clickable places, a click goes
to the node and outlines the block, a stale run is refused, a project run reaches another file. Run under Xvfb."""

import os
import sys
import time
from tkinter import messagebox

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import error_locations as el

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


def settle(app):
    for _ in range(4):
        app.update_idletasks()
        app.update()


def wait(app, cond, seconds=20):
    end = time.time() + seconds
    while time.time() < end:
        settle(app)
        if cond():
            return True
        time.sleep(0.05)
    return False


def click(app, widget, index):
    """A real click on the character at `index` of a Text: the pointer moves there first (that is what makes Tk look up
    the tag under it), then the button goes down. The times are apart so that Tk sees two separate clicks."""
    x, y, _w, _h = widget.bbox(index)
    widget.event_generate("<Motion>", x=x + 3, y=y + 3, time=1000)
    settle(app)
    widget.event_generate("<Button-1>", x=x + 3, y=y + 3, time=2000)
    widget.event_generate("<ButtonRelease-1>", x=x + 3, y=y + 3, time=2100)
    settle(app)


def pure():
    tb = (
        "Traceback (most recent call last):\n"
        '  File "your program", line 7, in <module>\n    go()\n'
        '  File "/usr/lib/python3/json/__init__.py", line 346, in loads\n    x\n'
        '  File "your program", line 3, in go\n    1/0\n'
        "ZeroDivisionError: division by zero\n"
    )
    hits = el.find(tb)
    check(
        "three places found, in order",
        [(h.file, h.line) for h in hits] == [("your program", 7), ("/usr/lib/python3/json/__init__.py", 346), ("your program", 3)],
    )
    check(
        "the offsets cover exactly the File ... line N part",
        all(tb[h.start : h.end].startswith("File ") and tb[h.start : h.end].endswith(str(h.line)) for h in hits),
    )
    check("own() leaves out the standard library", [h.line for h in el.own(hits, ["your program"])] == [7, 3])
    check("last_own is the deepest of the program's own", el.last_own(hits, ["your program"]).line == 3)
    check("no own place gives None", el.last_own(hits, ["other.py"]) is None and el.last_own([], ["x"]) is None)
    check("a SyntaxError place is found too", el.find('  File "your program", line 2\n    x = (\n')[0].line == 2)
    check("backslashes in a Windows path are normalised", el.find('File "sub\\mod.py", line 4')[0].file == "sub/mod.py")
    warn = 'your program:3: UserWarning: careful\n  warnings.warn("careful")\nhelper.py:12:5: error: x\nTime: 12:30:45 ok\n'
    wh = el.find(warn)
    check("a warning place is found", [(h.file, h.line) for h in wh][:2] == [("your program", 3), ("helper.py", 12)])
    check(
        "a clock time is found but not taken for the program's",
        [h.file for h in el.own(wh, ["your program", "helper.py"])] == ["your program", "helper.py"],
    )
    check("both kinds come out in text order", [h.start for h in el.find(tb + warn)] == sorted(h.start for h in el.find(tb + warn)))
    check("nothing found in plain output", el.find("hello\nworld") == [] and el.find(None) == [])


def main():
    pure()
    messagebox.showinfo = lambda *a, **k: None
    messagebox.showwarning = lambda *a, **k: None
    from ui import BlocklinerUI

    app = BlocklinerUI(initial_lang="python", languages_path="languages")
    app.geometry("1400x900+0+0")
    app.settings["python_command"] = os.environ.get("BLOCKLINER_TEST_PYTHON") or sys.executable
    bars = []
    app.show_change_bar = lambda text, undo=True: bars.append(text)
    try:
        settle(app)
        tab = app.tabs[app.active_tab_index]
        node = app.get_active_node(tab)
        node["blocks"][:] = [
            ("assign_variable", {"variable": "x", "value": "1"}),
            (
                "if_statement",
                {
                    "condition": "x > 0",
                    "_children": [("print_output", {"value": "'before'"}), ("assign_variable", {"variable": "z", "value": "1 / 0"})],
                },
            ),
            ("print_output", {"value": "'never'"}),
        ]
        app.refresh_workspace()
        app.update_generated_code()
        settle(app)

        view = app.run_code()
        check("the run ends with an error", wait(app, lambda: view.status_text.startswith("Exit code")))
        text = view.contents()
        check("the traceback names the program", 'File "your program", line 4' in text and "ZeroDivisionError" in text)
        check("the place is a link", bool(view.text.tag_ranges("place1")))
        check("a line that shows where it stopped was added", bool(view.text.tag_ranges("place_last")) and "Show where it stopped" in text)

        # a click goes to the node and outlines the failing block (the assignment, child 1 of the if)
        app.goto_layer("nodes")
        settle(app)
        click(app, view.text, view.text.tag_ranges("place_last")[0])
        check("the app is in the Blocks layer of that node", app.view_mode == "node" and tab.get("active_node_id") == node["id"])
        widget = app._block_widget_at((1, 1))
        check("the failing block has a widget", widget is not None and widget.block_id == "assign_variable")
        check("it is outlined in red", widget is not None and str(widget.cget("highlightbackground")) == "#ff5555")
        check("the message names the node and the block", bool(bars) and "line 4" in bars[-1] and "Error in" in bars[-1])
        wait(app, lambda: str(widget.cget("highlightbackground")) != "#ff5555", seconds=5)
        check("the outline goes away again", str(widget.cget("highlightbackground")) != "#ff5555")

        # the first place (not the last) goes to its own block: the if is block 1 and line 4 holds only the child
        where, why = app.locate_error(tab, view.ran_code, 4)
        check("line 4 is the child assignment", where and where["path"] == (1, 1) and where["node_id"] == node["id"] and why == "")
        where, _ = app.locate_error(tab, view.ran_code, 2)
        check("line 2 is the if block", where and where["path"] == (1,))
        where, _ = app.locate_error(tab, view.ran_code, 1)
        check("line 1 is the first block", where and where["path"] == (0,) and where["line_in_node"] == 1)

        # the blocks changed since the run: refused, nothing moves
        node["blocks"].append(("print_output", {"value": "'added'"}))
        bars.clear()
        check("a stale run is refused", app.point_at_error(view, "your program", 4) is False and "changed since" in bars[-1])
        node["blocks"].pop()

        # an unknown file
        bars.clear()
        check("a file that was not run is refused", app.point_at_error(view, "other.py", 1) is False and bool(bars))
        view.close()

        # the failing line itself is tinted in the Code panel, also inside a Custom Code block
        raw = app.get_raw_code_block_id("python")
        node["blocks"][:] = [(raw, {"code": "a = 1\nb = 2\nc = 1 / 0\nd = 4"}), ("print_output", {"value": "'x'"})]
        app.refresh_workspace()
        app.update_generated_code()
        settle(app)
        view = app.run_code()
        check("the Custom Code run fails", wait(app, lambda: view.status_text.startswith("Exit code")))
        check("the traceback says line 3", 'line 3, in <module>' in view.contents())
        click(app, view.text, view.text.tag_ranges("place_last")[0])
        r = app.code_text.tag_ranges("errline")
        shown = app.code_text.get(r[0], r[1]).rstrip("\n") if r else None
        check("only line 3 of the Custom Code block is tinted in the Code panel", shown == "c = 1 / 0")
        wait(app, lambda: not app.code_text.tag_ranges("errline"), seconds=6)
        check("and the tint goes away again", not app.code_text.tag_ranges("errline"))
        view.close()

        # a warning (the program still ends well) gets links too, and a second run links only its own output
        node["blocks"][:] = [(raw, {"code": "import warnings\nx = 1\nwarnings.warn('careful')\nprint('done')"})]
        app.refresh_workspace()
        app.update_generated_code()
        settle(app)
        view = app.run_code()
        check("the warning run finishes", wait(app, lambda: view.status_text == "Finished"))
        check("the warning's place is a link", "your program:3: UserWarning" in view.contents() and bool(view.text.tag_ranges("place1")))
        check("no 'where it stopped' line when it did not stop", not view.text.tag_ranges("place_last"))
        n_before = view.link_count
        view.again()
        wait(app, lambda: view.status_text == "Finished" and view.link_count > n_before)
        check("a second run adds one link, not two", view.link_count == n_before + 1)
        view.close()

        # a project run: the failing line is in another file
        node["blocks"][:] = [(app.get_raw_code_block_id("python"), {"code": "import helper\nhelper.boom()"})]
        tab["title"] = "main_prog"
        other = app._append_new_tab()
        other["title"] = "helper"
        onode = app.get_active_node(other)
        onode["blocks"][:] = [(app.get_raw_code_block_id("python"), {"code": "def boom():\n    return 1 / 0"})]
        app.refresh_workspace()
        app.update_generated_code()
        settle(app)
        view = app.run_project()
        check("the project run fails", wait(app, lambda: view.status_text.startswith("Exit code")))
        names = sorted(view.ran_tabs)
        check("both files are known to the window", len(names) == 2)
        helper_name = next((n for n in names if "helper" in n), None)
        check(
            "the other file's place is a link",
            helper_name is not None and helper_name in view.contents() and bool(view.text.tag_ranges("place_last")),
        )
        before = app.active_tab_index
        click(app, view.text, view.text.tag_ranges("place_last")[0])
        check("the click goes to the other tab", app.tabs[app.active_tab_index] is other and app.active_tab_index != before)
        check("and opens its node", other.get("active_node_id") == onode["id"] and app.view_mode == "node")
        view.close()
    finally:
        try:
            app.destroy()
        except Exception:
            pass
    if FAILURES:
        print(f"\nFAILED ({len(FAILURES)}): {FAILURES}")
        sys.exit(1)
    print("\nAll error-pointing checks passed")


if __name__ == "__main__":
    main()
