# Blockliner: tests/test_run_config.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""run_config (pure) and ProgramRun's own-command mode: cleaning, approval, shell line, file plan, and real runs."""

import os, sys, tempfile, time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import program_runner
import run_config

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


def run_to_end(run, seconds=20):
    out, err, code = "", "", None
    end = time.time() + seconds
    while time.time() < end:
        try:
            kind, payload = run.events.get(timeout=0.2)
        except Exception:
            continue
        if kind == "end":
            code = payload
            break
        if kind == "out":
            out += payload
        else:
            err += payload
    return out, err, code


def main():
    ok = {"command": "  venv/bin/python gui.py  ", "folder": " app "}
    check("clean trims", run_config.clean(ok) == {"command": "venv/bin/python gui.py", "folder": "app"})
    check("folder is optional", run_config.clean({"command": "make run"}) == {"command": "make run", "folder": ""})
    for label, bad in [
        ("empty", {"command": "  "}),
        ("not a dict", "ls"),
        ("two lines", {"command": "a\nb"}),
        ("a NUL", {"command": "a\x00b"}),
        ("a number", {"command": 5}),
        ("too long", {"command": "x" * 3000}),
        ("folder not text", {"command": "a", "folder": 3}),
    ]:
        check(f"clean refuses: {label}", run_config.clean(bad) == {})
    check("problem(): nothing typed", "Type the command" in run_config.problem("  "))
    check("problem(): one line only", "one line" in run_config.problem("a\nb"))
    check("problem(): fine", run_config.problem("python main.py", "") == "")

    a, b = {"command": "python a.py"}, {"command": "python b.py"}
    check("fingerprints differ for different commands", run_config.fingerprint(a) != run_config.fingerprint(b))
    check(
        "and for the same command in another folder",
        run_config.fingerprint(a) != run_config.fingerprint({"command": "python a.py", "folder": "x"}),
    )
    check("nothing is approved at first", not run_config.is_approved([], a) and not run_config.is_approved(None, a))
    approved = run_config.approve(None, a)
    check("approve remembers it", run_config.is_approved(approved, a) and not run_config.is_approved(approved, b))
    check("approving twice adds nothing", run_config.approve(approved, a) == approved)
    many = []
    for i in range(300):
        many = run_config.approve(many, {"command": f"c{i}"})
    check(
        "the list is bounded and keeps the newest",
        len(many) == run_config.MAX_APPROVED and run_config.is_approved(many, {"command": "c299"}),
    )
    check("an empty command is never approved", not run_config.is_approved(["", None], {}))

    check(
        "windows runs through cmd",
        run_config.shell_argv("dir", "nt")[:2] == ["cmd", "/d"] and run_config.shell_argv("dir", "nt")[-1] == "dir",
    )
    check(
        "bash is preferred",
        run_config.shell_argv("x", "posix", lambda n: "/usr/bin/bash" if n == "bash" else None) == ["/usr/bin/bash", "-c", "x"],
    )
    check("sh is the fallback", run_config.shell_argv("x", "posix", lambda n: None) == ["/bin/sh", "-c", "x"])
    env = run_config.environment({"A": "1"}, "/p", "/r")
    check(
        "environment adds the folders and keeps yours",
        env["A"] == "1" and env["BLOCKLINER_PROJECT_DIR"] == "/p" and env["BLOCKLINER_RUN_DIR"] == "/r" and env["PYTHONUNBUFFERED"] == "1",
    )

    check("no folder named", run_config.named_folder({"command": "x"}, "/proj") is None)
    check(
        "a relative folder counts from the project",
        run_config.named_folder({"command": "x", "folder": "app"}, "/proj") == os.path.abspath("/proj/app"),
    )
    check(
        "an absolute folder stays", run_config.named_folder({"command": "x", "folder": "/srv/app"}, "/proj") == os.path.abspath("/srv/app")
    )
    check(
        "~ is your home", run_config.named_folder({"command": "x", "folder": "~/code"}, "") == os.path.join(os.path.expanduser("~"), "code")
    )

    tabs = [
        {"title": "main", "language": "python", "code": "print(1)"},
        {"title": "main", "language": "python", "code": "print(2)"},
        {"title": "empty", "language": "python", "code": "  "},
        {"title": "No code tab", "language": "python", "code": "# No code yet"},
        {"title": "app.js", "language": "javascript", "code": "console.log(1)"},
        {"title": "x", "followed": "pkg/mod.py", "language": "python", "code": "y=1"},
        {"title": "x", "followed": "../escape.py", "language": "python", "code": "z=1"},
    ]
    files = run_config.plan_files(tabs, lambda lang: {"python": ".py", "javascript": ".js"}.get(lang))
    check("two tabs with one title get two names", files["main.py"] == "print(1)" and files["main_2.py"] == "print(2)")
    check("empty and 'No code' tabs are left out", "empty.py" not in files and not any("No_code" in n for n in files))
    check("another language gets its own ending", files.get("app.js") == "console.log(1)")
    check("a followed file keeps its path", files.get("pkg/mod.py") == "y=1")
    check("a path that climbs out is not used", not any(".." in n for n in files) and "z=1" in files.values())

    if os.name == "nt":
        print("ALL OK (shell runs skipped on Windows)" if not FAILURES else f"FAILURES: {FAILURES}")
        return 1 if FAILURES else 0

    folder = tempfile.mkdtemp()
    with open(os.path.join(folder, "marker.txt"), "w") as f:
        f.write("hi")
    run = program_runner.ProgramRun("", command="echo out; echo err 1>&2; cat marker.txt; echo $BLOCKLINER_RUN_DIR; exit 3", cwd=folder)
    run.start()
    out, err, code = run_to_end(run)
    run.cleanup()
    check("runs through the shell with stdout and stderr", "out" in out and "err" in err)
    check("in the folder it was given", "hi" in out and folder in out)
    check("the exit code comes back", code == 3)
    check("a given folder is never removed", os.path.isdir(folder) and os.path.isfile(os.path.join(folder, "marker.txt")))

    run = program_runner.ProgramRun("", command="cat main.py && pwd", files={"main.py": "print('x')\n", "pkg/a.py": "A = 1\n"})
    run.start()
    temp = run.folder
    out, err, code = run_to_end(run)
    check(
        "generated files are written side by side in a temp folder",
        "print('x')" in out and code == 0 and os.path.isfile(os.path.join(temp, "pkg", "a.py")),
    )
    run.cleanup()
    check("and removed afterwards", not os.path.exists(temp))

    run = program_runner.ProgramRun("", command="read x; echo got $x", cwd=folder)
    run.start()
    run.send_line("abc")
    out, err, code = run_to_end(run)
    run.cleanup()
    check("input reaches the command", "got abc" in out)

    run = program_runner.ProgramRun("", command="sleep 30", cwd=folder)
    run.start()
    time.sleep(0.3)
    started = time.time()
    run.stop()
    out, err, code = run_to_end(run, 10)
    run.cleanup()
    check("Stop ends it quickly", time.time() - started < 6 and run.stopped)

    run = program_runner.ProgramRun("", command="echo hi")
    try:
        run.start()
        check("no folder and no files is refused", False)
    except program_runner.RunnerError:
        check("no folder and no files is refused", True)

    run = program_runner.ProgramRun(
        "", command="echo $BLOCKLINER_PROJECT_DIR", cwd=folder, env=run_config.environment(os.environ, "/the/project", folder)
    )
    run.start()
    out, err, code = run_to_end(run)
    run.cleanup()
    check("BLOCKLINER_PROJECT_DIR reaches the command", "/the/project" in out)

    print("ALL OK" if not FAILURES else f"FAILURES: {FAILURES}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
