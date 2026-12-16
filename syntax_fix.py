# Blockliner: syntax_fix.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Offer a fix for a plain syntax mistake (pure, no Tk).

When a Python run dies with a SyntaxError, `suggest(code)` looks at the first error and tries a short list of
mechanical repairs on the one line involved: a doubled or stray ':', a missing ':' after a block header, '=' where
'==' was meant, an extra closing bracket, a bracket never closed, tabs mixed with spaces. A repair is only offered
when the whole program, with that one line changed, compiles or at least gets past that line. Nothing is guessed:
anything not on the list gives None and the normal error message stands.

`node_at(ranges, line)` finds which node owns a line, given [(node id, first line, last line)] (1-based).
"""

import re
from dataclasses import dataclass

_BLOCK_HEAD = re.compile(
    r"^\s*(if|elif|else|for|while|def|class|try|except|finally|with|async\s+def|async\s+for|async\s+with|match|case)\b"
)
_COMPARE_HEAD = re.compile(r"^(\s*(?:if|elif|while)\s+)(.*)$")


@dataclass
class Fix:
    line: int  # 1-based line in the code that was checked
    old: str
    new: str
    why: str  # "an extra ':'"
    code: str  # the whole program with the repair in
    clean: bool  # True: the repaired program compiles; False: it just gets past this line


def first_error(code):
    """(line, column, message, kind) of the first SyntaxError, or None when the code compiles (or fails otherwise)."""
    try:
        compile(code, "<blockliner>", "exec")
    except (SyntaxError, ValueError) as e:
        if isinstance(e, SyntaxError) and e.lineno:
            return e.lineno, (e.offset or 0), (e.msg or ""), type(e).__name__
    return None


def _split_comment(line):
    """(code part, comment part) of one line; a '#' inside quotes is not a comment."""
    quote = None
    for i, ch in enumerate(line):
        if quote:
            if ch == "\\":
                continue
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
        elif ch == "#":
            return line[:i], line[i:]
    return line, ""


def _candidates(line, col, msg):
    """[(why, new line)] in the order they are tried. Each is checked by compiling, so a wrong guess costs nothing."""
    out = []
    body, comment = _split_comment(line)
    tail = ("  " + comment) if comment else ""
    stripped = body.rstrip()
    if "::" in body:
        out.append(("a doubled ':'", line.replace("::", ":", 1)))
    if re.search(r":\s*:\s*$", stripped):
        out.append(("an extra ':'", re.sub(r"(:)\s*:\s*$", r"\1", stripped) + tail))
    if stripped.endswith(":") and not _BLOCK_HEAD.match(stripped) and not stripped.lstrip().startswith(("lambda", "@")):
        out.append(("an extra ':'", stripped[:-1].rstrip() + tail))
    if not stripped.endswith(":") and _BLOCK_HEAD.match(stripped):
        out.append(("a missing ':'", stripped + ":" + tail))
    m = _COMPARE_HEAD.match(stripped)
    if m and "=" in m.group(2):
        cond = re.sub(r"(?<![=!<>:])=(?![=])", "==", m.group(2), count=1)
        if cond != m.group(2):
            out.append(("'=' where '==' was meant", m.group(1) + cond + tail))
    if "unmatched" in msg or "closing parenthesis" in msg:
        i = col - 1
        if 0 <= i < len(line) and line[i] in ")]}":
            out.append((f"an extra '{line[i]}'", line[:i] + line[i + 1 :]))
    if "was never closed" in msg:
        opens = {"(": ")", "[": "]", "{": "}"}
        stack = []
        quote = None
        for ch in body:
            if quote:
                if ch == quote:
                    quote = None
            elif ch in "\"'":
                quote = ch
            elif ch in opens:
                stack.append(opens[ch])
            elif stack and ch == stack[-1]:
                stack.pop()
        if stack:
            out.append((f"a missing '{stack[-1]}'", stripped + "".join(reversed(stack)) + tail))
    if "\t" in line[: len(line) - len(line.lstrip())] or "tabs and spaces" in msg:
        lead = line[: len(line) - len(line.lstrip())]
        out.append(("tabs mixed with spaces", lead.expandtabs(4) + line.lstrip()))
    return out


def suggest(code):
    """A Fix for the first syntax error in `code`, or None."""
    err = first_error(code)
    if err is None:
        return None
    line_no, col, msg, _kind = err
    lines = code.split("\n")
    if not 1 <= line_no <= len(lines):
        return None
    old = lines[line_no - 1]
    for why, new in _candidates(old, col, msg):
        if new == old:
            continue
        fixed = "\n".join(lines[: line_no - 1] + [new] + lines[line_no:])
        after = first_error(fixed)
        if after is None:
            return Fix(line_no, old, new, why, fixed, True)
        if after[0] > line_no:
            return Fix(line_no, old, new, why, fixed, False)
    return None


def node_at(ranges, line):
    """The (node id, first line, last line) whose range holds `line`, or None."""
    for item in ranges:
        if item[1] <= line <= item[2]:
            return item
    return None
