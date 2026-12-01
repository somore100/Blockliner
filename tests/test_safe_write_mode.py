"""safe_write keeps an existing file's permissions and gives a new file the normal ones (pure)."""

import os, stat, sys, tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import safe_write

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


def mode(p):
    return stat.S_IMODE(os.stat(p).st_mode)


d = tempfile.mkdtemp()
p = os.path.join(d, "run.sh")
open(p, "w").write("old")
os.chmod(p, 0o755)
safe_write.write_text_atomic(p, "new")
check("an executable stays executable", mode(p) == 0o755 and open(p).read() == "new")
safe_write.write_text_atomic(p, "newer", keep_backup=True)
check("also with a backup", mode(p) == 0o755)
q = os.path.join(d, "fresh.txt")
safe_write.write_text_atomic(q, "x")
mask = os.umask(0)
os.umask(mask)
check("a new file gets what open() would give", mode(q) == (0o666 & ~mask))
r = os.path.join(d, "secret.json")
safe_write.write_text_atomic(r, "x", new_mode=0o600)
check("a private new file can be asked for", mode(r) == 0o600)
check("no temp files are left", sorted(os.listdir(d)) == sorted(["run.sh", "run.sh.bak", "fresh.txt", "secret.json"]))
print("ALL OK" if not FAILURES else f"FAILURES: {FAILURES}")
sys.exit(1 if FAILURES else 0)
