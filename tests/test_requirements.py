# Blockliner: tests/test_requirements.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""A project's requirement list: valid entries only, text round trip, finding imports, installing them all (pure)."""

import os, sys, tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import requirements as R, dep_install as D, project_file

fails = []


def check(label, ok):
    print(f"[{'OK' if ok else 'FAIL'}] {label}")
    if not ok:
        fails.append(label)


check(
    "plain names, extras and version limits are valid",
    R.clean(["requests", "numpy>=1.24", "uvicorn[standard]", "a>=1,<2"]) == ["requests", "numpy>=1.24", "uvicorn[standard]", "a>=1,<2"],
)
check(
    "options, urls, paths and shell bits are refused",
    R.clean(["-r other.txt", "--index-url=x", "https://x/y.whl", "./local", "a; rm -rf /", "a b c", "$(x)", "", 5, None]) == [],
)
check(
    "spaces inside are removed, duplicates (any spelling) dropped, first wins",
    R.clean(["Foo_Bar >= 1", "foo-bar", "foo.bar>=2"]) == ["Foo_Bar>=1"],
)
check("not a list: nothing", R.clean("requests") == [] and R.clean(None) == [])
good, rejected = R.parse_text("requests  # http\n\n# only a comment\nnumpy>=1.2\n--bad\nrequests\n")
check("text: comments and blanks skipped, bad lines reported", good == ["requests", "numpy>=1.2"] and rejected == ["--bad"])
check("text round trip", R.parse_text(R.to_text(["a", "b>=2"]))[0] == ["a", "b>=2"])
check("merge keeps the existing entry", R.merge(["numpy>=1"], ["numpy", "pandas"]) == ["numpy>=1", "pandas"])

src = "import os, requests\nimport cv2 as c\nfrom PIL import Image\nfrom . import sibling\nfrom helper import f\nimport yaml.nodes\nfrom __future__ import annotations\n"
check(
    "imports are read, relative ones are not", R.imported_modules(src) == {"os", "requests", "cv2", "PIL", "helper", "yaml", "__future__"}
)
check(
    "detect: pip names, no stdlib, no project files",
    R.detect([src], own_modules={"helper"}) == ["opencv-python", "Pillow", "PyYAML", "requests"],
)
check("detect: broken source gives nothing", R.detect(["def ("]) == [])

# saved with the project
data = project_file.build_workspace_data(
    [{"title": "a", "language": "python", "nodes": [], "active_node_id": None}], 0, None, ["requests", "-x"]
)
check("the project file keeps the valid entries", data.get("requirements") == ["requests"])
check(
    "and reads them back",
    project_file.parse_workspace_requirements(data) == ["requests"] and project_file.parse_workspace_requirements({}) == [],
)
check("none: no key", "requirements" not in project_file.build_workspace_data([], 0))

# installing
check(
    "pip accepts a version limit but not an option", D._SAFE_REQUIREMENT.match("numpy>=1.2,<2") and not D._SAFE_REQUIREMENT.match("--user")
)
calls = []


def run(args, timeout=0):
    calls.append(list(args))
    text = " ".join(args)
    if "importlib.metadata" in text:
        return (0, "") if args[-1] == "have" else (1, "")
    return 0, ""


tmp = tempfile.mkdtemp()
env = os.path.join(tmp, "run_env")
os.makedirs(os.path.join(env, "bin"))
open(os.path.join(env, "bin", "python"), "w").close()
seen = []
res = D.ensure_all(["python3"], env, ["have", "need", "pinned>=2"], run, seen.append)
check(
    "an installed plain name is skipped, others are installed",
    [(s, ok) for s, ok, _ in res] == [("have", True), ("need", True), ("pinned>=2", True)] and seen == ["need", "pinned>=2"],
)
check("pip got the exact spec as one argument", any(c[-1] == "pinned>=2" and "pip" in c for c in calls))
sys.exit(1 if fails else 0)
