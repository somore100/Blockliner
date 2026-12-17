# Blockliner: tests/test_file_preview.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""The preview on the right of the file window: text, projects, pictures, folders, binary files. Run under Xvfb."""

import base64
import json
import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import file_preview as FP

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAIAAAD91JpzAAAAEElEQVR4nGP4z8AARAwQCgAf7gP9i18U1AAAAABJRU5ErkJggg==")
root = tempfile.mkdtemp()


def put(name, data, mode="w"):
    path = os.path.join(root, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, mode, **({} if "b" in mode else {"encoding": "utf-8"})) as f:
        f.write(data)
    return path


code = put("a.py", "\n".join(f"line {i}" for i in range(200)))
r = FP.preview(code)
check("text: the first lines only", r["kind"] == "text" and len(r["lines"]) == FP.MAX_LINES and r["lines"][0] == "line 0")
check("and says it was cut", "first lines" in r["note"])
proj = put(
    "p.blockliner",
    json.dumps(
        {
            "version": 3,
            "files": [{"title": "main", "language": "python", "nodes": [{}, {}]}, {"title": "ui", "language": "python", "nodes": [{}]}],
        }
    ),
)
r = FP.preview(proj)
check("a project lists its files", r["kind"] == "project" and r["lines"][0] == "main   python, 2 nodes" and "2 files" in r["note"])
old = put("old.blockliner", json.dumps({"language": "python", "blocks": [1, 2, 3]}))
check("an older save is one file", FP.preview(old)["lines"][0].endswith("python, 3 blocks"))
broken = put("bad.blockliner", "{not json")
check("a broken project shows as text, not an error", FP.preview(broken)["kind"] == "text")
binary = put("b.bin", b"\x00\x01\x02" * 50, "wb")
check("binary: name and size only", FP.preview(binary)["kind"] == "binary")
img = put("i.png", PNG, "wb")
check("a png is an image", FP.preview(img)["kind"] == "image")
r = FP.preview(os.path.join(root, "sub"))
check("a missing path is 'none'", r["kind"] == "none")
put("sub/x.txt", "x")
r = FP.preview(os.path.join(root, "sub"))
check("a folder lists what is in it", r["kind"] == "folder" and r["lines"] == ["  x.txt"])
check("utf-8 text with accents is text", FP.preview(put("u.txt", "héllo wörld ✓\n"))["kind"] == "text")


def window():
    try:
        import tkinter as tk
        import ui_filepicker as P
    except ImportError:
        return
    app = tk.Tk()
    app.withdraw()
    try:
        p = P.FilePicker(app, "open", initialdir=root)
        app.update()
        names = {p.rows[i]["name"]: i for i in p.tree.get_children()}
        p.tree.selection_set(names["a.py"])
        time.sleep(0.2)
        for _ in range(10):
            app.update()
            time.sleep(0.03)
        shown = p.preview_text.get("1.0", "end")
        check("selecting a file shows its lines", "line 0" in shown and p.preview_title.cget("text") == "a.py")
        p.tree.selection_set(names["p.blockliner"])
        time.sleep(0.2)
        for _ in range(10):
            app.update()
            time.sleep(0.03)
        check("a project shows its files", "main" in p.preview_text.get("1.0", "end"))
        p.tree.selection_set(names["i.png"])
        time.sleep(0.2)
        for _ in range(10):
            app.update()
            time.sleep(0.03)
        check("a picture is drawn", p.preview_photo is not None and bool(p.preview_image.winfo_manager()))
        p.tree.selection_set(names["a.py"])
        time.sleep(0.2)
        for _ in range(10):
            app.update()
            time.sleep(0.03)
        check("and goes away for text", not bool(p.preview_image.winfo_manager()))
        p.refresh()
        check("a new listing empties the preview", p.preview_title.cget("text") == "")
        p.win.destroy()
    finally:
        app.destroy()


window()
print("ALL OK" if not FAILURES else f"FAILURES: {FAILURES}")
sys.exit(1 if FAILURES else 0)
