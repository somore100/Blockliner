# Blockliner: dep_install.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Install the Python packages a program is missing (no Tk).

When a run ends with `ModuleNotFoundError: No module named 'requests'`, Blockliner can install `requests` for you. It is
careful about where:

  1. Blockliner's own virtual environment (<user data>/run_env), made from your Python with --system-site-packages, so
     what is already installed (and tkinter) stays visible. Programs run with this Python once it exists.
  2. If a virtual environment can't be made (Debian/Ubuntu without python3-venv, a read-only disk): `pip install --user`.
  3. If the system Python refuses pip (PEP 668, "externally-managed-environment"): nothing is forced; the message says what
     to install (python3-venv) or do instead.

A module that ships with Python (tkinter, sqlite3...) is never pip-installed: tkinter says which system package has it.
Package names are checked first (no leading dash, no spaces), so a module name can't smuggle an option into pip.
"""

import os
import re
import shutil
import subprocess
import sys

_NO_MODULE = re.compile(r"(?:ModuleNotFoundError|ImportError): No module named '([A-Za-z0-9_.]+)'")
_SAFE_PACKAGE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,60}$")
_VER = r"[<>=!~]=?[A-Za-z0-9.*+!_-]+"
_SAFE_REQUIREMENT = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,60}(\[[A-Za-z0-9,_-]+\])?(" + _VER + r"(," + _VER + r")*)?$")

STDLIB = frozenset(getattr(sys, "stdlib_module_names", ())) or frozenset(
    "os sys re json math time random datetime collections itertools functools threading subprocess socket sqlite3 tkinter "
    "typing pathlib shutil tempfile csv io string struct hashlib base64 logging argparse unittest http urllib email xml".split()
)

# the import name is not always the package name
PIP_NAMES = {
    "cv2": "opencv-python",
    "PIL": "Pillow",
    "yaml": "PyYAML",
    "sklearn": "scikit-learn",
    "bs4": "beautifulsoup4",
    "skimage": "scikit-image",
    "dotenv": "python-dotenv",
    "dateutil": "python-dateutil",
    "serial": "pyserial",
    "OpenGL": "PyOpenGL",
    "Crypto": "pycryptodome",
    "jwt": "PyJWT",
    "attr": "attrs",
    "docx": "python-docx",
    "fitz": "PyMuPDF",
    "win32api": "pywin32",
    "usb": "pyusb",
    "magic": "python-magic",
    "git": "GitPython",
    "pygame_gui": "pygame-gui",
    "kivy_garden": "kivy-garden",
}

SYSTEM_HINTS = {
    "tkinter": "tkinter comes with Python but isn't installed here: install your system's Tk package "
    "(Fedora: sudo dnf install python3-tkinter; Debian/Ubuntu: sudo apt install python3-tk).",
    "_tkinter": "tkinter comes with Python but isn't installed here: install your system's Tk package "
    "(Fedora: sudo dnf install python3-tkinter; Debian/Ubuntu: sudo apt install python3-tk).",
}

TIMEOUT = 900


def missing_module(text):
    """The top-level module named by the LAST 'No module named' line of an error, or None."""
    found = _NO_MODULE.findall(text or "")
    return found[-1].split(".")[0] if found else None


def package_for(module):
    """(pip package, None) for a module pip can supply, or (None, why not)."""
    if module in SYSTEM_HINTS:
        return None, SYSTEM_HINTS[module]
    if module in STDLIB:
        return None, f"'{module}' ships with Python, so pip can't add it; this Python install may be incomplete."
    package = PIP_NAMES.get(module, module)
    if not _SAFE_PACKAGE.match(package):
        return None, f"'{module}' is not a name pip can install."
    return package, None


def env_python(env):
    """The virtual environment's Python (as a list), or None when it doesn't exist."""
    for rel in (("bin", "python"), ("Scripts", "python.exe")):
        path = os.path.join(env, *rel)
        if os.path.isfile(path):
            return [path]
    return None


def _run(args, timeout=TIMEOUT):
    """(exit code, output). Never raises; a missing program or a timeout is code -1 with a message."""
    try:
        done = subprocess.run(args, capture_output=True, text=True, errors="replace", timeout=timeout, stdin=subprocess.DEVNULL)
        return done.returncode, (done.stdout or "") + (done.stderr or "")
    except subprocess.TimeoutExpired:
        return -1, "timed out"
    except OSError as e:
        return -1, str(e)


def ensure_env(base, env, run=_run):
    """(python list, note): the environment's Python, made from `base` (a python command as a list) when missing.
    (None, why) when it can't be made; a half-made folder is removed."""
    have = env_python(env)
    if have and run(have + ["-c", "pass"], 60)[0] == 0:
        return have, ""
    shutil.rmtree(env, ignore_errors=True)
    try:
        os.makedirs(os.path.dirname(env), exist_ok=True)
    except OSError as e:
        return None, f"no place for an environment ({e})"
    code, out = run(list(base) + ["-m", "venv", "--system-site-packages", env])
    have = env_python(env)
    if code != 0 or have is None:
        shutil.rmtree(env, ignore_errors=True)
        return None, (out.strip().splitlines() or ["venv failed"])[-1][:200]
    return have, ""


def _pip(py, package, run):
    code, out = run(py + ["-m", "pip", "install", "--disable-pip-version-check", package])
    if code != 0 and "No module named pip" in out:
        if run(py + ["-m", "ensurepip", "--upgrade"])[0] == 0:
            code, out = run(py + ["-m", "pip", "install", "--disable-pip-version-check", package])
    return code, out


def installed(env):
    """Packages Blockliner installed into its environment, sorted."""
    try:
        with open(os.path.join(env, "blockliner_packages.txt"), encoding="utf-8") as f:
            return sorted({ln.strip() for ln in f if ln.strip()})
    except OSError:
        return []


def _remember(env, package):
    try:
        names = set(installed(env)) | {package}
        with open(os.path.join(env, "blockliner_packages.txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(sorted(names)) + "\n")
    except OSError:
        pass


def install(base, env, package, run=_run):
    """Install `package` as described above. Returns (ok, where, message): where is "env" or "user" on success."""
    if not _SAFE_REQUIREMENT.match(package or ""):
        return False, None, f"'{package}' is not a name pip can install."
    py, note = ensure_env(base, env, run)
    if py is not None:
        code, out = _pip(py, package, run)
        if code == 0:
            _remember(env, package)
            return True, "env", f"Installed {package} into Blockliner's environment."
        return False, None, f"pip could not install {package}:\n" + "\n".join(out.strip().splitlines()[-6:])
    code, out = run(list(base) + ["-m", "pip", "install", "--user", "--disable-pip-version-check", package])
    if code == 0:
        return True, "user", f"Installed {package} for your user (a virtual environment wasn't possible: {note})."
    if "externally-managed-environment" in out:
        return (
            False,
            None,
            (
                f"Your system Python won't let pip add {package}, and a virtual environment wasn't possible ({note}).\n"
                "Install the venv package (Debian/Ubuntu: sudo apt install python3-venv) and run again, "
                f"or install it yourself, e.g. with pipx or your system's package manager."
            ),
        )
    return False, None, f"Could not install {package} ({note}).\n" + "\n".join(out.strip().splitlines()[-6:])


def is_installed(py, spec, run=_run):
    """True when `spec` is a plain package name (no version limits) that `py` already has."""
    name = re.match(r"^[A-Za-z0-9][A-Za-z0-9._-]*", spec or "")
    if not name or name.group(0) != spec:
        return False  # a version limit: let pip decide (it is quick when satisfied)
    code, _out = run(list(py) + ["-c", "import importlib.metadata as m, sys; m.version(sys.argv[1])", spec], 60)
    return code == 0


def missing(base, env, specs, run=_run):
    """The requirements that still need installing: a plain name the Python doesn't have, or a version-limited entry
    Blockliner hasn't installed itself (recorded in its environment)."""
    py = env_python(env) or list(base)
    recorded = set(installed(env))
    return [s for s in specs if s not in recorded and not is_installed(py, s, run)]


def ensure_all(base, env, specs, run=_run, progress=None):
    """Make sure every requirement is installed (the environment is used if it exists, else `base`).
    Returns [(spec, ok, message)]; `progress(spec)` is called before each install. Stops being clever on failure:
    the rest still gets tried, the caller shows what failed."""
    results = []
    for spec in specs:
        py = env_python(env) or list(base)
        if spec in installed(env) or is_installed(py, spec, run):
            results.append((spec, True, f"{spec} is already installed."))
            continue
        if progress:
            progress(spec)
        ok, _where, message = install(base, env, spec, run)
        results.append((spec, ok, message))
    return results
