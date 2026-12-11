"""Settings > AI: provider, server, model, API key, what may be sent, and how the AI Companion should help.
The values live in ai_settings.py's shape; the key goes to the owner-only secrets file, never settings.json.
Nothing here sends anything; Tools > AI Companion... (ui_companion.py) is what uses these values, and only when you ask it."""

import os
import tkinter as tk
from tkinter import ttk

import ai_settings as A
import ext_storage
from ui_common import APP_SETTINGS_PATH, DARK_BG, DARK_BORDER, DARK_FG, DARK_PANEL


def ai_storage(app):
    store = getattr(app, "_ext_storage", None)
    return store if store is not None else ext_storage.ExtStorage(os.path.join(os.path.dirname(APP_SETTINGS_PATH), "extension_data"))


def build_ai_page(app, page, add_row, add_help, open_over):
    """Fill the AI page; returns apply() -> "" when saved, or the reason it could not be."""
    current = A.clean(app.settings.get("ai"))
    store = ai_storage(app)
    saved_key = store.get_secret(A.STORAGE_ID, A.KEY_NAME) or ""
    entry_style = dict(
        bg=DARK_BG, fg=DARK_FG, insertbackground=DARK_FG, relief=tk.FLAT, highlightthickness=1, highlightbackground=DARK_BORDER
    )

    status = tk.Label(page, text="", bg=DARK_PANEL, fg="#4ec9b0", font=("Segoe UI", 9), anchor="w", justify=tk.LEFT, wraplength=460)
    status.pack(fill=tk.X, pady=(6, 10))

    labels = {pid: label for pid, label, _u, _k in A.PROVIDERS}
    row = add_row("Provider:")
    provider_var = tk.StringVar(master=page, value=labels[current["provider"]])
    ttk.Combobox(row, textvariable=provider_var, values=list(labels.values()), state="readonly", width=40).pack(side=tk.LEFT)

    row = add_row("Server address:")
    url_var = tk.StringVar(master=page, value=current["url"])
    tk.Entry(row, textvariable=url_var, width=34, **entry_style).pack(side=tk.LEFT, ipady=3)
    add_help("Leave empty for the provider's usual address. For a local model this is where its server listens.")

    row = add_row("Model:")
    model_var = tk.StringVar(master=page, value=current["model"])
    tk.Entry(row, textvariable=model_var, width=34, **entry_style).pack(side=tk.LEFT, ipady=3)

    row = add_row("API key:")
    key_var = tk.StringVar(master=page)
    key_entry = tk.Entry(row, textvariable=key_var, width=24, show="•", **entry_style)
    key_entry.pack(side=tk.LEFT, ipady=3)
    remove = {"key": False}
    key_note = tk.Label(row, text=A.mask(saved_key), bg=DARK_PANEL, fg="#888888", font=("Segoe UI", 8))

    def forget_key():
        remove["key"] = True
        key_var.set("")
        key_note.config(text="will be removed on Save")

    tk.Button(row, text="Remove", command=forget_key, bg=DARK_BG, fg=DARK_FG, relief=tk.FLAT, cursor="hand2", padx=6).pack(
        side=tk.LEFT, padx=(6, 0)
    )
    key_note.pack(side=tk.LEFT, padx=(6, 0))
    add_help(
        "Typed here, the key is kept in an owner-only file in Blockliner's data folder, never in a project, an export or a log. "
        "Leave the box empty to keep the saved key."
    )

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
        return {
            "provider": next((pid for pid, label in labels.items() if label == provider_var.get()), "off"),
            "url": url_var.get(),
            "model": model_var.get(),
            "scope": pick(A.SCOPES, scope_var.get()),
            "send_run_output": bool(run_var.get()),
            "mode": pick(A.MODES, mode_var.get()),
            "level": pick(A.LEVELS, level_var.get()),
            "instructions": text.get("1.0", "end-1c"),
        }

    def refresh(*_a):
        has_key = bool(key_var.get().strip()) or (bool(saved_key) and not remove["key"])
        status.config(text=A.summary(values(), has_key))

    for var in (provider_var, url_var, scope_var):
        var.trace_add("write", refresh)
    refresh()

    def apply():
        typed = values()
        why = A.problem(typed)
        if why:
            return why
        try:
            new_key = key_var.get().strip()
            if new_key:
                store.set_secret(A.STORAGE_ID, A.KEY_NAME, new_key)
            elif remove["key"]:
                store.set_secret(A.STORAGE_ID, A.KEY_NAME, None)
        except ext_storage.StorageError as e:
            return f"The key could not be saved: {e}"
        app.settings["ai"] = A.clean(typed)
        return ""

    page.ai_widgets = {
        "provider": provider_var,
        "url": url_var,
        "model": model_var,
        "key": key_var,
        "scope": scope_var,
        "status": status,
        "text": text,
    }
    return apply
