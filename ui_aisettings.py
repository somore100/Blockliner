# Blockliner: ui_aisettings.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Settings > AI: provider, server, model, API key, what may be sent, and how the AI Companion should help.
The values live in ai_settings.py's shape; the key goes to the owner-only secrets file, never settings.json.
Nothing here sends anything; Tools > AI Companion... (ui_companion.py) is what uses these values, and only when you ask it."""

import os
import queue
import threading
import tkinter as tk
from tkinter import ttk

import ai_client
import ai_settings as A
import ext_storage
from ui_common import APP_SETTINGS_PATH, DARK_BG, DARK_BORDER, DARK_FG, DARK_PANEL


def ai_storage(app):
    store = getattr(app, "_ext_storage", None)
    return store if store is not None else ext_storage.ExtStorage(os.path.join(os.path.dirname(APP_SETTINGS_PATH), "extension_data"))


def _host(settings):
    return A.server_url(settings).rstrip("/").lower()


def _key_name(cid):
    return A.KEY_NAME if cid == "default" else f"{A.KEY_NAME}.{cid}"


def saved_key(store, settings, cid=None):
    """The key saved for a connection (the one in use when cid is None). A key is only handed out for the server it was
    saved for, so changing a connection's address never sends the old key somewhere new."""
    s = A.clean(settings)
    conn = next((c for c in s["connections"] if c["id"] == (cid or s["active"])), None)
    if conn is None:
        return ""
    bound = store.get_secret(A.STORAGE_ID, "server." + conn["id"])
    if bound and bound != _host({"connections": [conn], "active": conn["id"]}):
        return ""
    return store.get_secret(A.STORAGE_ID, _key_name(conn["id"])) or ""


def build_ai_page(app, page, add_row, add_help, open_over):
    """Fill the AI page; returns apply() -> "" when saved, or the reason it could not be."""
    current = A.clean(app.settings.get("ai"))
    store = ai_storage(app)
    entry_style = dict(
        bg=DARK_BG, fg=DARK_FG, insertbackground=DARK_FG, relief=tk.FLAT, highlightthickness=1, highlightbackground=DARK_BORDER
    )
    small = dict(bg=DARK_BG, fg=DARK_FG, relief=tk.FLAT, cursor="hand2", padx=6)
    conns = [dict(c) for c in current["connections"]]
    keys, dropped = {}, set()  # connection id -> key typed now / saved key to remove
    state = {"cur": next((i for i, c in enumerate(conns) if c["id"] == current["active"]), None), "loading": False}
    off_label = A.PROVIDERS[0][1]

    status = tk.Label(page, text="", bg=DARK_PANEL, fg="#4ec9b0", font=("Segoe UI", 9), anchor="w", justify=tk.LEFT, wraplength=460)
    status.pack(fill=tk.X, pady=(6, 10))

    row = add_row("Connection:")
    pick_var = tk.StringVar(master=page)
    pick_box = ttk.Combobox(row, textvariable=pick_var, state="readonly", width=26)
    pick_box.pack(side=tk.LEFT)
    row = add_row("")  # their own line: beside the box they were cut off
    add_btn = tk.Button(row, text="+ Add connection", **small)
    add_btn.pack(side=tk.LEFT)
    remove_btn = tk.Button(row, text="Remove connection", **small)
    remove_btn.pack(side=tk.LEFT, padx=(6, 0))
    add_help("Set up as many as you like. The one shown here when you Save is in use; the Companion can switch between them.")

    labels = {pid: label for pid, label, _u, _k in A.PROVIDERS}
    row = add_row("Provider:")
    provider_var = tk.StringVar(master=page)
    ttk.Combobox(row, textvariable=provider_var, values=list(labels.values()), state="readonly", width=40).pack(side=tk.LEFT)

    row = add_row("Name:")
    name_var = tk.StringVar(master=page)
    tk.Entry(row, textvariable=name_var, width=34, **entry_style).pack(side=tk.LEFT, ipady=3)

    row = add_row("Server address:")
    url_var = tk.StringVar(master=page)
    tk.Entry(row, textvariable=url_var, width=34, **entry_style).pack(side=tk.LEFT, ipady=3)
    add_help(
        "Leave empty for the provider's usual address. For another API or a local server, type where it listens (it usually ends in /v1)."
    )

    row = add_row("API key:")
    key_var = tk.StringVar(master=page)
    tk.Entry(row, textvariable=key_var, width=24, show="\u2022", **entry_style).pack(side=tk.LEFT, ipady=3)
    forget_btn = tk.Button(row, text="Remove", **small)
    forget_btn.pack(side=tk.LEFT, padx=(6, 0))
    key_note = tk.Label(row, text="", bg=DARK_PANEL, fg="#888888", font=("Segoe UI", 8))
    key_note.pack(side=tk.LEFT, padx=(6, 0))
    add_help(
        "Typed here, the key is kept in an owner-only file in Blockliner's data folder, never in a project, an export or a log. "
        "Leave the box empty to keep the saved key."
    )

    row = add_row("Model:")
    model_var = tk.StringVar(master=page)
    model_box = ttk.Combobox(row, textvariable=model_var, width=32)
    model_box.pack(side=tk.LEFT)
    row = add_row("")
    models_btn = tk.Button(row, text="Get models", **small)
    models_btn.pack(side=tk.LEFT)
    limit_btn = tk.Button(row, text="Limit the list...", **small)
    limit_btn.pack(side=tk.LEFT, padx=(6, 0))
    add_help("Get models asks the server for its list (your key goes to it). Limit... picks which of them are offered.")

    def kind():
        return next((pid for pid, label in labels.items() if label == provider_var.get()), "off")

    def conn():
        return conns[state["cur"]] if state["cur"] is not None else None

    def names():
        out = []
        for c in conns:
            name, n = c["name"], 2
            while name in out:
                name, n = f"{c['name']} {n}", n + 1
            out.append(name)
        return out

    def key_text(c):
        if c is None:
            return ""
        if c["id"] in dropped:
            return "will be removed on Save"
        return A.mask(saved_key(store, {"connections": [c], "active": c["id"]}))

    def keep():
        """What is in the boxes goes into the connection they show."""
        c = conn()
        if c is None:
            return
        c["name"] = " ".join(name_var.get().split())[: A.MAX_NAME] or A.short_label(c["provider"])
        c["url"], c["model"] = url_var.get().strip(), model_var.get().strip()
        if key_var.get().strip():
            keys[c["id"]] = key_var.get().strip()

    def show():
        c = conn()
        state["loading"] = True
        pick_box.config(values=[off_label] + names())
        pick_var.set(names()[state["cur"]] if c else off_label)
        provider_var.set(labels[c["provider"]] if c else off_label)
        name_var.set(c["name"] if c else "")
        url_var.set(c["url"] if c else "")
        model_var.set(c["model"] if c else "")
        model_box.config(values=A.offered(c) if c else [])
        key_var.set(keys.get(c["id"], "") if c else "")
        key_note.config(text=key_text(c))
        state["loading"] = False
        refresh()

    def new_connection(pid):
        used = {c["id"] for c in conns}
        cid = "default" if "default" not in used else next(f"c{n}" for n in range(2, 99) if f"c{n}" not in used)
        conns.append(A.clean_connection({"id": cid, "provider": pid}))
        if store.get_secret(A.STORAGE_ID, _key_name(cid)):
            dropped.add(cid)  # a key left over under this id belongs to a removed connection
        state["cur"] = len(conns) - 1

    def on_pick(_e=None):
        keep()
        label = pick_var.get()
        state["cur"] = names().index(label) if label in names() else None
        show()

    def on_provider(*_a):
        if state["loading"]:
            return
        pid, c = kind(), conn()
        if pid == "off":
            keep()
            state["cur"] = None
        elif c is None:
            new_connection(pid)
        elif c["provider"] != pid:
            default_name = c["name"] == A.short_label(c["provider"])
            c.update(provider=pid, url="", model="", models=[], allowed=[])
            if default_name:
                c["name"] = A.short_label(pid)
            url_var.set("")
            model_var.set("")
            name_var.set(c["name"])
            keep()
        else:
            return
        show()

    def on_add():
        if len(conns) >= A.MAX_CONNECTIONS:
            return
        keep()
        new_connection("local")
        show()

    def on_remove():
        c = conn()
        if c is None:
            return
        dropped.add(c["id"])
        keys.pop(c["id"], None)
        del conns[state["cur"]]
        state["cur"] = 0 if conns else None
        show()

    def forget_key():
        c = conn()
        if c is not None:
            dropped.add(c["id"])
            keys.pop(c["id"], None)
            key_var.set("")
            key_note.config(text="will be removed on Save")

    def get_models():
        keep()
        c = conn()
        if c is None:
            return False
        settings = {"connections": [dict(c)], "active": c["id"]}
        why = A.problem(c)
        if why:
            status.config(text=why)
            return False
        key = keys.get(c["id"]) or ("" if c["id"] in dropped else saved_key(store, settings))

        def done(found, error):
            if error:
                status.config(text=error)
                return
            c["models"] = found
            if conn() is c:
                model_box.config(values=A.offered(c))
            status.config(text=f"{len(found)} models. Pick one in the Model box.")

        status.config(text=f"Asking {A.server_url(settings)} for its models...")
        fetch_models(page, settings, key, done)
        return True

    def limit():
        keep()
        c = conn()
        if c is None or not c["models"]:
            status.config(text="Press Get models first, then choose which of them to offer.")
            return None

        def make():
            return limit_dialog(page, c, lambda: model_box.config(values=A.offered(c)))

        return open_over(make)

    pick_box.bind("<<ComboboxSelected>>", on_pick)
    add_btn.config(command=on_add)
    remove_btn.config(command=on_remove)
    forget_btn.config(command=forget_key)
    models_btn.config(command=get_models)
    limit_btn.config(command=limit)

    scopes = dict(A.SCOPES)
    row = add_row("May send:")
    scope_var = tk.StringVar(master=page, value=scopes[current["scope"]])
    ttk.Combobox(row, textvariable=scope_var, values=list(scopes.values()), state="readonly", width=34).pack(side=tk.LEFT)
    run_var = tk.BooleanVar(master=page, value=current["send_run_output"])
    tk.Checkbutton(
        page,
        text="Also send the output of the last run (it can contain paths and data)",
        variable=run_var,
        bg=DARK_PANEL,
        fg=DARK_FG,
        selectcolor=DARK_BG,
        activebackground=DARK_PANEL,
        activeforeground=DARK_FG,
        anchor="w",
    ).pack(fill=tk.X)
    add_help("Nothing is sent until you ask the AI something. Less context is cheaper, faster and more private.")

    modes = dict(A.MODES)
    row = add_row("Companion helps by:")
    mode_var = tk.StringVar(master=page, value=modes[current["mode"]])
    ttk.Combobox(row, textvariable=mode_var, values=list(modes.values()), state="readonly", width=40).pack(side=tk.LEFT)
    levels = dict(A.LEVELS)
    row = add_row("My experience:")
    level_var = tk.StringVar(master=page, value=levels[current["level"]])
    ttk.Combobox(row, textvariable=level_var, values=list(levels.values()), state="readonly", width=20).pack(side=tk.LEFT)

    tk.Label(page, text="Extra instructions for the AI", bg=DARK_PANEL, fg=DARK_FG, font=("Segoe UI", 9, "bold"), anchor="w").pack(
        fill=tk.X
    )
    text = tk.Text(page, height=4, bg=DARK_BG, fg=DARK_FG, insertbackground=DARK_FG, relief=tk.FLAT, font=("Segoe UI", 9), wrap=tk.WORD)
    text.insert("1.0", current["instructions"])
    text.pack(fill=tk.X, pady=(2, 0))
    add_help("Added to what Blockliner tells the model, e.g. \"explain in simple words\" or \"I use tkinter\".")

    tk.Button(
        page,
        text="Outside AI tools (MCP: Claude Code, ...)...",
        command=lambda: open_over(app.show_control_dialog),
        bg=DARK_BG,
        fg=DARK_FG,
        relief=tk.FLAT,
        cursor="hand2",
        anchor="w",
        padx=12,
        pady=4,
    ).pack(fill=tk.X, pady=(4, 2))
    add_help("Tools > AI Companion... uses these settings. Outside tools connect through the button above and do not use the key here.")

    def values():
        pick = lambda table, label: next((k for k, v in table if v == label), None)  # noqa: E731
        c = conn()
        return {
            "connections": [dict(x) for x in conns],
            "active": c["id"] if c else "",
            "scope": pick(A.SCOPES, scope_var.get()),
            "send_run_output": bool(run_var.get()),
            "mode": pick(A.MODES, mode_var.get()),
            "level": pick(A.LEVELS, level_var.get()),
            "instructions": text.get("1.0", "end-1c"),
        }

    def refresh(*_a):
        if state["loading"]:
            return
        v, c = values(), conn()
        has_key = False
        if c is not None:
            v["connections"][state["cur"]]["url"] = url_var.get().strip()
            v["connections"][state["cur"]]["provider"] = c["provider"]
            has_key = bool(key_var.get().strip()) or (c["id"] not in dropped and bool(saved_key(store, v)))
        status.config(text=A.summary(v, has_key))

    provider_var.trace_add("write", on_provider)
    for var in (url_var, scope_var, key_var):
        var.trace_add("write", refresh)
    show()

    def apply():
        keep()
        typed = values()
        for c in [typed] + typed["connections"]:
            why = A.problem(c)
            if why:
                return why
        cleaned = A.clean(typed)
        try:
            for cid in dropped:
                store.set_secret(A.STORAGE_ID, _key_name(cid), None)
                store.set_secret(A.STORAGE_ID, "server." + cid, None)
            for c in cleaned["connections"]:
                host = _host({"connections": [c], "active": c["id"]})
                if keys.get(c["id"]):
                    store.set_secret(A.STORAGE_ID, _key_name(c["id"]), keys[c["id"]])
                    store.set_secret(A.STORAGE_ID, "server." + c["id"], host)
                elif c["id"] not in dropped and store.get_secret(A.STORAGE_ID, _key_name(c["id"])):
                    if not store.get_secret(A.STORAGE_ID, "server." + c["id"]):  # a key from before: bind it where it was used
                        before = next((o for o in current["connections"] if o["id"] == c["id"]), c)
                        store.set_secret(A.STORAGE_ID, "server." + c["id"], _host({"connections": [before], "active": c["id"]}))
        except ext_storage.StorageError as e:
            return f"The key could not be saved: {e}"
        app.settings["ai"] = cleaned
        return ""

    page.ai_widgets = {
        "connection": pick_var,
        "provider": provider_var,
        "name": name_var,
        "url": url_var,
        "model": model_var,
        "model_box": model_box,
        "key": key_var,
        "key_note": key_note,
        "scope": scope_var,
        "status": status,
        "text": text,
        "pick": on_pick,
        "add": on_add,
        "remove": on_remove,
        "get_models": get_models,
        "limit": limit,
    }
    return apply


def fetch_models(widget, settings, key, done):
    """Ask the server for its models on a thread; done(list, error text) runs on the Tk thread."""
    inbox = queue.Queue()

    def work():
        try:
            inbox.put((ai_client.list_models(settings, key), ""))
        except ai_client.AIError as e:
            inbox.put(([], str(e)))
        except Exception as e:  # never let a thread die silently
            inbox.put(([], f"Something went wrong: {e}"))

    def poll():
        if not widget.winfo_exists():
            return
        try:
            found, error = inbox.get_nowait()
        except queue.Empty:
            widget.after(100, poll)
            return
        done(found, error)

    threading.Thread(target=work, daemon=True).start()
    widget.after(100, poll)


def limit_dialog(parent, connection, changed):
    """Pick which of a connection's models are offered (none ticked: all of them)."""
    win = tk.Toplevel(parent)
    win.title("Models to offer")
    win.configure(bg=DARK_PANEL)
    win.geometry("460x480")
    win.transient(parent.winfo_toplevel())
    tk.Label(
        win,
        text="Select the models you want offered. Select none to offer all.",
        bg=DARK_PANEL,
        fg=DARK_FG,
        font=("Segoe UI", 9),
        anchor="w",
    ).pack(fill=tk.X, padx=12, pady=(10, 4))
    find = tk.StringVar(master=win)
    tk.Entry(win, textvariable=find, bg=DARK_BG, fg=DARK_FG, insertbackground=DARK_FG, relief=tk.FLAT).pack(fill=tk.X, padx=12, ipady=3)
    box = tk.Listbox(win, bg=DARK_BG, fg=DARK_FG, selectmode=tk.MULTIPLE, relief=tk.FLAT, activestyle="none", exportselection=False)
    bottom = tk.Frame(win, bg=DARK_PANEL)
    bottom.pack(side=tk.BOTTOM, fill=tk.X, padx=12, pady=10)
    box.pack(fill=tk.BOTH, expand=True, padx=12, pady=6)
    chosen = set(connection["allowed"])

    def note():
        for i, name in enumerate(box.get(0, tk.END)):
            (chosen.add if box.selection_includes(i) else chosen.discard)(name)

    def fill(*_a):
        box.delete(0, tk.END)
        for name in connection["models"]:
            if find.get().lower() in name.lower():
                box.insert(tk.END, name)
                if name in chosen:
                    box.selection_set(tk.END)

    def ok():
        connection["allowed"] = [m for m in connection["models"] if m in chosen]
        changed()
        win.destroy()

    box.bind("<<ListboxSelect>>", lambda _e: note())
    find.trace_add("write", fill)
    flat = dict(bg=DARK_BG, fg=DARK_FG, relief=tk.FLAT, cursor="hand2", padx=12, pady=3)
    tk.Button(bottom, text="OK", command=ok, **flat).pack(side=tk.RIGHT)
    tk.Button(bottom, text="Cancel", command=win.destroy, **flat).pack(side=tk.RIGHT, padx=6)
    win.bind("<Escape>", lambda _e: win.destroy())
    fill()
    win.box, win.find, win.note, win.ok = box, find, note, ok
    return win
