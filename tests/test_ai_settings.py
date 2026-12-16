# Blockliner: tests/test_ai_settings.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Settings > AI: values are checked, the key goes to the owner-only secrets file (never settings.json), Off sends nothing.
Run under Xvfb."""

import json, os, stat, sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import ai_settings as A

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


def pure():
    check("off by default", A.clean(None)["provider"] == "off" and A.stays_local({}))
    check("odd values fall back", A.clean({"provider": "x", "scope": 5, "url": "ftp://a", "model": "a\nb"}) == A.DEFAULTS)
    check(
        "a local server stays on this computer",
        A.stays_local({"provider": "local"}) and A.stays_local({"provider": "openai", "url": "http://127.0.0.1:8080/v1"}),
    )
    check("a cloud provider does not", not A.stays_local({"provider": "anthropic"}))
    check("the default address is used when none is typed", A.server_url({"provider": "anthropic"}) == "https://api.anthropic.com")
    check("a bad address is refused", "http" in A.problem({"url": "localhost:1"}))
    check("long instructions are refused", A.problem({"instructions": "x" * 3000}) != "")
    check("the summary says nothing is sent when off", "sends nothing" in A.summary({}, False))
    check(
        "and where it goes when on",
        "api.anthropic.com" in A.summary({"provider": "anthropic"}, False) and "No key" in A.summary({"provider": "anthropic"}, False),
    )
    check("a key is never shown whole", "sk-ant-secret" not in A.mask("sk-ant-secret-value"))
    old = A.clean({"provider": "anthropic", "model": "m1"})
    check("old one-provider settings become one connection, in use", old["active"] == "default" and len(old["connections"]) == 1)
    check("cleaning twice changes nothing", A.clean(old) == old)
    two = A.clean(
        {
            "connections": [
                {"id": "default", "provider": "openrouter", "models": ["a/b", "c/d"], "allowed": ["c/d"], "model": "a/b"},
                {"id": "c2", "provider": "local", "name": "Home"},
                {"id": "c3", "provider": "nope"},
            ],
            "active": "c2",
        }
    )
    check("several connections, the chosen one in use", [c["id"] for c in two["connections"]] == ["default", "c2"])
    check("what is read is the one in use", two["provider"] == "local" and A.server_url(two) == "http://localhost:11434/v1")
    check("limited models, and the chosen one", A.offered(two["connections"][0]) == ["a/b", "c/d"])
    for pid in ("gemini", "deepseek", "openrouter", "mistral", "groq"):
        check(f"{pid} has an https address", A.server_url({"provider": pid}).startswith("https://"))

    import ai_client

    url, headers, body = ai_client.build_request({"provider": "openrouter", "model": "a/b"}, "k", "S", [])
    check(
        "other providers speak chat completions",
        url == "https://openrouter.ai/api/v1/chat/completions" and "max_tokens" in json.loads(body),
    )
    url, _h, _b = ai_client.build_request({"provider": "custom", "url": "http://10.0.0.5:9000/v1", "model": "x"}, "", "S", [])
    check("any address works, without a key", url == "http://10.0.0.5:9000/v1/chat/completions")
    for bad in ({"provider": "custom", "model": "x"}, {"provider": "deepseek"}):
        try:
            ai_client.build_request(bad, "k", "S", [])
            check(f"refused: {bad}", False)
        except ai_client.AIError:
            check(f"refused without an address or model: {bad['provider']}", True)


def window():
    try:
        import tkinter as tk
        from tkinter import messagebox
        from ui import BlocklinerUI
        from ui_common import APP_SETTINGS_PATH
    except ImportError:
        return
    warned = []
    messagebox.showwarning = lambda *a, **k: warned.append(a) or "ok"
    app = BlocklinerUI(initial_lang="python", languages_path="languages")
    try:
        app.update()
        app.settings_dialog()
        app.update()
        dlg = [w for w in app.winfo_children() if isinstance(w, tk.Toplevel)][-1]

        def walk(w):
            for c in w.winfo_children():
                yield c
                yield from walk(c)

        [b for b in walk(dlg) if isinstance(b, tk.Button) and b.cget("text") == "AI"][0].invoke()
        app.update()
        page = next(w for w in walk(dlg) if hasattr(w, "ai_widgets"))
        ui = page.ai_widgets
        check("the page starts Off", "sends nothing" in ui["status"].cget("text"))
        ui["provider"].set(dict((p, l) for p, l, _u, _k in A.PROVIDERS)["anthropic"])
        app.update()
        check("the summary follows the choice", "api.anthropic.com" in ui["status"].cget("text"))
        ui["model"].set("claude-sonnet-5-5")
        ui["key"].set("sk-test-key-123456")
        ui["url"].set("not a url")
        save = [b for b in walk(dlg) if isinstance(b, tk.Button) and "Save" in str(b.cget("text"))][0]
        save.invoke()
        app.update()
        check("a bad address stops Save with a message", warned and dlg.winfo_exists())
        ui["url"].set("")
        save.invoke()
        app.update()
        ai = app.settings.get("ai")
        check("Save stores the AI settings", ai["provider"] == "anthropic" and ai["model"] == "claude-sonnet-5-5")
        text = open(APP_SETTINGS_PATH, encoding="utf-8").read()
        check("the key is not in the settings file", "sk-test-key" not in text and "sk-test-key" not in json.dumps(app.settings))
        from ui_aisettings import ai_storage

        store = ai_storage(app)
        check("the key is in the secrets storage", store.get_secret(A.STORAGE_ID, A.KEY_NAME) == "sk-test-key-123456")
        secrets = os.path.join(store._dir(A.STORAGE_ID), "secrets.json")
        if os.name != "nt":
            check("which only the owner can read", stat.S_IMODE(os.stat(secrets).st_mode) == 0o600)

        # ---- a second connection ----
        from ui_aisettings import saved_key

        first = app.settings["ai"]
        check("the saved key is given for its server", saved_key(store, first) == "sk-test-key-123456")
        moved = dict(first, connections=[dict(first["connections"][0], url="http://elsewhere.example/v1")])
        check("and not for another address", saved_key(store, moved) == "")

        app.settings_dialog()
        app.update()
        dlg = [w for w in app.winfo_children() if isinstance(w, tk.Toplevel)][-1]
        [b for b in walk(dlg) if isinstance(b, tk.Button) and b.cget("text") == "AI"][0].invoke()
        app.update()
        ui = next(w for w in walk(dlg) if hasattr(w, "ai_widgets")).ai_widgets
        check("the page shows the connection in use", ui["connection"].get() == "Anthropic")
        ui["add"]()
        ui["name"].set("Home")
        ui["key"].set("home-key")
        app.update()
        [b for b in walk(dlg) if isinstance(b, tk.Button) and "Save" in str(b.cget("text"))][0].invoke()
        app.update()
        ai = app.settings["ai"]
        check(
            "both are kept, the new one in use",
            [c["name"] for c in ai["connections"]] == ["Anthropic", "Home"] and ai["provider"] == "local",
        )
        check("each has its own key", saved_key(store, ai) == "home-key" and saved_key(store, ai, "default") == "sk-test-key-123456")
        check("no key in the settings", "home-key" not in json.dumps(app.settings))
    finally:
        app.destroy()


pure()
window()
print("ALL OK" if not FAILURES else f"FAILURES: {FAILURES}")
sys.exit(1 if FAILURES else 0)
