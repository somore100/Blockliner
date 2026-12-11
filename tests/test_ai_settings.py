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
    finally:
        app.destroy()


pure()
window()
print("ALL OK" if not FAILURES else f"FAILURES: {FAILURES}")
sys.exit(1 if FAILURES else 0)
