# Blockliner: tests/test_provenance.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Ownership headers: every source file has one, adding them twice changes nothing, others' notices stay."""

import os
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)
import provenance

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


cfg = provenance.config(ROOT)
missing = provenance.run(ROOT, check=True)
check(f"every file has its header (run python provenance.py) {missing[:5]}", not missing)

script = provenance.stamped('#!/usr/bin/env python3\n"""Doc."""\n', cfg, "a.py")
check("a shebang stays first", script.startswith("#!/usr/bin/env python3\n# Blockliner: a.py"))
check("twice is the same", provenance.stamped(script, cfg, "a.py") == script)
newer = provenance.stamped(script, dict(cfg, years="2026-2030"), "a.py")
check("an old header is replaced, not doubled", newer.count("Copyright") == 1 and "2026-2030" in newer)
check("no license chosen: no license line", "SPDX" not in "".join(provenance.header(dict(cfg, license=""), "a.py")))
windows = script.replace("\n", "\r\n")
check("a Windows checkout (CRLF) counts as stamped", provenance.stamped(windows, cfg, "a.py") == windows)
fresh = provenance.stamped("x = 1\r\n", cfg, "a.py")
check("a CRLF file gets a CRLF header", "\n" not in fresh.replace("\r\n", ""))
theirs = "# Copyright (c) 2001 Someone Else\nx = 1\n"
check("someone else's notice is left alone", provenance.stamped(theirs, cfg, "a.py") == theirs)
crlf = provenance.stamped('{\r\n  "name": "x"\r\n}\r\n', cfg, "languages/x/manifest.json")
check("a manifest gets its origin, keeping line endings", '"origin"' in crlf and "\n" not in crlf.replace("\r\n", ""))

print("ALL OK" if not FAILURES else f"FAILURES: {FAILURES}")
sys.exit(1 if FAILURES else 0)
