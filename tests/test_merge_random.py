# Blockliner: tests/test_merge_random.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""source_merge on randomised files: my edit to one statement and their inserts/deletes/edits elsewhere must merge with
no conflict, whatever the loose top-level statements' positions are (pure). Seeded, so a failure repeats."""

import os, random, sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import portable, source_merge

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


def cut(text):
    chunks = portable.split_top_level(text)
    return [(i, c) for i, (_n, c) in zip(portable.unique_ids(n for n, _c in chunks), chunks)]


def render(items):
    return "".join(t.rstrip("\n") + "\n\n\n" for t in items).rstrip("\n") + "\n"


def case(seed):
    rnd = random.Random(seed)
    n = rnd.randint(3, 9)
    base = [f"def fn{k}():\n    return {k}" if rnd.random() < 0.3 else f"v{k} = {k}" for k in range(n)]
    mine_at = rnd.randrange(n)
    mine = list(base)
    mine[mine_at] = base[mine_at].replace(str(mine_at), str(mine_at) + "0")
    theirs = list(base)
    others = [k for k in range(n) if k != mine_at]
    # theirs edits one other statement, deletes one other, and inserts a few new ones at random places
    edit_k = rnd.choice(others)
    theirs[edit_k] = base[edit_k] + "  # theirs"
    gone = [k for k in others if k != edit_k]
    if gone and rnd.random() < 0.5:
        theirs[rnd.choice(gone)] = None
    for j in range(rnd.randint(0, 3)):
        theirs.insert(rnd.randint(0, len(theirs)), f"new{j} = 'theirs {j}'")
    theirs = [t for t in theirs if t is not None]
    expected = [mine[mine_at] if t == base[mine_at] else t for t in theirs]
    base_t, mine_t, theirs_t = render(base), render(mine), render(theirs)
    chunks, conflicts = source_merge.merge(cut(base_t), cut(mine_t), cut(theirs_t))
    return (
        seed,
        conflicts,
        source_merge.has_conflicts("".join(t for _i, t in chunks)),
        [t.rstrip("\n") for _i, t in chunks],
        expected,
        (base_t, mine_t, theirs_t),
    )


bad = []
for seed in range(300):
    seed, conflicts, marked, got, want, texts = case(seed)
    if conflicts or marked or got != want:
        bad.append((seed, conflicts, got, want))
check(f"300 random merges: mine and theirs both land, no conflict ({len(bad)} wrong)", not bad)
for seed, conflicts, got, want in bad[:3]:
    print("seed", seed, "conflicts", conflicts, "\n got ", got, "\n want", want)

# the two shapes found by hand
base = "x = 1\n\n\ndef f():\n    return x\n\n\nprint(f())\n"
chunks, conflicts = source_merge.merge(cut(base), cut(base.replace("x = 1", "x = 10")), cut("y = 2\n\n\n" + base))
text = "".join(t for _i, t in chunks)
check(
    "an insertion above my edited statement: no conflict, both kept",
    not conflicts and "x = 10" in text and "y = 2" in text and "x = 1\n" not in text,
)
print("ALL OK" if not FAILURES else f"FAILURES: {FAILURES}")
sys.exit(1 if FAILURES else 0)
