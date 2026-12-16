# Blockliner: tests/test_run_recipe.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Run recipes: manifest "run" entries -> commands (pure)."""

import json, os, sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import run_recipe

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
fails = []


def check(name, ok):
    print(("PASS " if ok else "FAIL ") + name)
    if not ok:
        fails.append(name)


have = lambda *names: lambda n: "/bin/" + n if n in names else None


def recipe(lang):
    return run_recipe.clean(json.load(open(os.path.join(ROOT, "languages", lang, "manifest.json"))).get("run"))


for lang in ("python", "c", "cpp", "rust", "go", "javascript", "java"):
    check(f"{lang} has a valid recipe", recipe(lang) is not None)
check("bad recipes are ignored", run_recipe.clean({"steps": [{"tools": [], "argv": []}]}) is None and run_recipe.clean(None) is None)

p = run_recipe.plan(recipe("python"), "print(1)", "/t", ".py", which=have("python"))
check(
    "python falls back to python",
    p.missing is None and p.steps[0][0] == ["python", os.path.join("/t", "blockliner_script.py")] and p.steps[0][2],
)
p = run_recipe.plan(recipe("python"), "print(1)", "/t", ".py", preferred="py -3", which=have("py", "python3"))
check("settings command wins, keeps its arguments", p.steps[0][0][:2] == ["py", "-3"])
p = run_recipe.plan(recipe("python"), "", "/t", ".py", which=have())
check("missing tool gives install hint", p.missing and "Install Python" in p.missing)

p = run_recipe.plan(recipe("cpp"), "int main(){}", "/t", ".cpp", which=have("clang++"))
check(
    "cpp compiles with clang++ then runs the exe",
    p.steps[0][0][0] == "clang++"
    and not p.steps[0][2]
    and p.steps[1][2]
    and p.steps[1][0] == [os.path.join("/t", "blockliner_program" + (".exe" if os.name == "nt" else ""))],
)
p = run_recipe.plan(recipe("java"), "public class Hello {}", "/t", ".java", which=have("javac", "java"))
check("java file named after the class", p.filename == "Hello.java" and p.steps[1][0][-1] == "Hello")
check(
    "describe",
    run_recipe.describe(recipe("go"), "a.go") == "go run a.go"
    and run_recipe.describe(recipe("cpp"), "a.cpp") == "g++ a.cpp -o ./output && ./output",
)
sys.exit(1 if fails else 0)
