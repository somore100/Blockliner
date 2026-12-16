# Blockliner: tests/test_dep_install.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Installing a program's missing packages: reading the error, choosing a package, and where it goes (no Tk, no network)."""

import os, sys, tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import dep_install as D

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


def fake(script):
    """A runner that answers from `script`: [(substring of the command, (code, output))], recording what ran."""
    calls = []

    def run(args, timeout=0):
        calls.append(list(args))
        text = " ".join(args)
        for key, answer in script:
            if key in text:
                return answer
        return 0, ""

    run.calls = calls
    return run


def main():
    tb = "Traceback (most recent call last):\n  File 'x', line 1\nModuleNotFoundError: No module named 'requests'\n"
    check("the missing module is read from the error", D.missing_module(tb) == "requests")
    check("a submodule gives its top-level name", D.missing_module("ModuleNotFoundError: No module named 'yaml.nodes'") == "yaml")
    check("the last one wins", D.missing_module("No module named 'a'\nModuleNotFoundError: No module named 'b'") == "b")
    check("no match, no module", D.missing_module("ZeroDivisionError") is None and D.missing_module(None) is None)

    check("a plain module is its own package", D.package_for("requests") == ("requests", None))
    check(
        "import names are mapped to package names",
        D.package_for("cv2")[0] == "opencv-python" and D.package_for("PIL")[0] == "Pillow" and D.package_for("yaml")[0] == "PyYAML",
    )
    pkg, why = D.package_for("os")
    check("a standard module is never pip-installed", pkg is None and "ships with Python" in why)
    pkg, why = D.package_for("tkinter")
    check("tkinter points at the system package", pkg is None and "python3-tkinter" in why)
    check("an unsafe name is refused", D.package_for("--index-url=evil")[0] is None and D.package_for("a b")[0] is None)

    tmp = tempfile.mkdtemp()
    env = os.path.join(tmp, "data", "run_env")

    # a real virtual environment (offline: nothing is downloaded); only where this Python can make one
    can_venv = D._run([sys.executable, "-c", "import ensurepip, venv"])[0] == 0
    if can_venv:
        py, note = D.ensure_env([sys.executable], env)
        check("an environment is made from the given Python", py is not None and os.path.isfile(py[0]) and note == "")
        check("and found again afterwards", D.env_python(env) == py)
        check("an existing one is reused", D.ensure_env([sys.executable], env)[0] == py)
    else:
        print("[skip] this Python can't make virtual environments (no ensurepip); using a stand-in")
        check(
            "without venv support, no environment is made and the folder is cleaned up",
            D.ensure_env([sys.executable], os.path.join(tmp, "nv", "run_env"))[0] is None
            and not os.path.exists(os.path.join(tmp, "nv", "run_env")),
        )
        os.makedirs(os.path.join(env, "bin"))
        os.symlink(sys.executable, os.path.join(env, "bin", "python"))  # a stand-in environment

    # install: the environment first
    env2 = os.path.join(tmp, "e2")
    run = fake([("-m venv", (0, ""))])
    # the fake venv call makes no files, so ensure_env finds no python and gives up: falls back to --user
    ok, where, msg = D.install(["python3"], env2, "requests", run)
    check("venv not possible: pip --user is tried", ok and where == "user" and any("--user" in " ".join(c) for c in run.calls))

    run = fake(
        [
            ("-m venv", (1, "The virtual environment was not created successfully because ensurepip is not available")),
            ("--user", (1, "error: externally-managed-environment")),
        ]
    )
    ok, where, msg = D.install(["python3"], env2, "requests", run)
    check(
        "a system that refuses pip is told what to do, nothing forced",
        not ok and "python3-venv" in msg and not any("--break" in " ".join(c) for c in run.calls),
    )
    check("a half-made environment is removed", not os.path.exists(env2))

    ok, where, msg = D.install(["python3"], env, "--evil", fake([]))
    check("an unsafe package name never reaches pip", not ok)

    # a working environment: pip in it
    class Run:
        def __init__(self):
            self.calls = []

        def __call__(self, args, timeout=0):
            self.calls.append(list(args))
            if "ensurepip" in args:
                return 0, ""
            if "install" in args and not getattr(self, "pip_ready", False):
                self.pip_ready = True
                return 1, "No module named pip"
            return 0, ""

    r = Run()
    ok, where, msg = D.install([sys.executable], env, "requests", r)
    check("installed into the environment, pip bootstrapped when missing", ok and where == "env" and any("ensurepip" in c for c in r.calls))
    check("the packages are listed", D.installed(env) == ["requests"])
    ok, where, msg = D.install([sys.executable], env, "numpy", Run())
    check("the list grows, sorted", ok and D.installed(env) == ["numpy", "requests"])

    failed = lambda args, timeout=0: (1, "ERROR: No matching distribution found for nopkg\n")
    ok, where, msg = D.install([sys.executable], env, "nopkg", failed)
    check("a failed install says why", not ok and "No matching distribution" in msg and "nopkg" not in D.installed(env))

    print(f"\n{len(FAILURES)} failure(s)")
    sys.exit(1 if FAILURES else 0)


main()
