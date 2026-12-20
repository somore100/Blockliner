# Blockliner: ui_companion.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Tools > AI Companion...: a chat window that helps you build things yourself (step 1 of docs/ai-companion.md).

It reads the open project (as much as Settings > AI allows), asks the provider chosen there, and shows the answer. It
never changes the project. In Guide mode code in an answer is folded away until you ask for it. The request runs on a
background thread, so a slow model never freezes the window. Nothing is sent until you press Send or Next step."""

import ui_stacking
import queue
import threading
import tkinter as tk
from tkinter import ttk

import ai_client
import ai_settings as A
import companion as C
import line_check
import portable
from ui_common import DARK_ACCENT, DARK_BG, DARK_FG, DARK_PANEL

POLL_MS = 100


class CompanionMixin:
    def companion_on(self):
        """True when a provider is chosen in Settings > AI. The "Ask the AI Companion" buttons only show then."""
        return A.clean(self.settings.get("ai"))["provider"] != "off"

    # ---- "Ask about this" (step 2) ----------------------------------------------
    def ask_companion(self, question, shown):
        """Open the Companion and ask. While it is still answering, the question waits in the box for Send."""
        win = self.show_companion()
        if win.companion_state["busy"]:
            win.entry.delete("1.0", tk.END)
            win.entry.insert("1.0", question)
            win.note("Still answering the last question. Your new question is in the box below: press Send when this one is done.\n")
            return False
        return win.ask(question, shown)

    def ask_companion_about_error(self, view):
        """From the run window: the end of the error output (or of all output when nothing went to stderr)."""
        text = view.err_text.strip() or view.contents()[-C.MAX_ERROR :]
        question, shown = C.about_error(view.win.title().replace("Program Output - ", "") or "Run", text)
        return self.ask_companion(question, shown)

    def ask_companion_about_line(self, number):
        """From the line-check bubble: the flagged line and what the check said about it."""
        check = self.__dict__.get("_lc_results", {}).get(number)
        if check is None:
            return False
        line = self.code_text.get(f"{number}.0", f"{number}.end")
        question, shown = C.about_line(number, line, line_check.describe(check))
        return self.ask_companion(question, shown)

    # ---- what may be sent ---------------------------------------------------
    def companion_context(self, settings):
        s = A.clean(settings)
        self.sync_active_tab_state()
        tab = self.tabs[self.active_tab_index]
        lang = tab.get("language")
        node = self.get_active_node(tab) or {}
        node_code = ""
        try:
            with self._language_scope(lang):
                node_code = "".join(self.render_block_list(node.get("blocks") or [], lang))
        except Exception:
            node_code = ""

        def file_code(t):
            try:
                with self._language_scope(t.get("language")):
                    return portable.strip_portable(
                        self.generate_code_for_tab(t, t.get("language")), self.get_comment_token(t.get("language"))
                    )
            except Exception:
                return ""

        files = [(t.get("title"), t.get("language"), file_code(t)) for t in self.tabs] if s["scope"] == "project" else []
        run_output = None
        if s["send_run_output"]:
            views = [v for v in self.__dict__.get("_run_views", []) if getattr(v, "win", None) is not None]
            try:
                run_output = views[-1].contents() if views else None
            except tk.TclError:
                run_output = None
        return C.context_text(
            s["scope"],
            lang,
            node.get("name", "?"),
            node_code,
            tab.get("title"),
            file_code(tab) if s["scope"] == "file" else "",
            files,
            run_output,
        )

    # ---- the window -----------------------------------------------------------
    def show_companion(self):
        existing = self.__dict__.get("_companion_win")
        if existing is not None and existing.winfo_exists():
            ui_stacking.bring_forward(self, existing)
            return existing
        win = tk.Toplevel(self)
        self._companion_win = win
        win.title("AI Companion")
        win.configure(bg=DARK_PANEL)
        win.geometry("600x640")
        win.minsize(440, 420)
        state = {"messages": [], "busy": False, "hidden": [], "inbox": queue.Queue(), "context": None, "job": None}
        win.companion_state = state

        head = tk.Label(win, text="", bg=DARK_PANEL, fg="#aaaaaa", font=("Segoe UI", 9), anchor="w", justify=tk.LEFT, wraplength=560)
        head.pack(fill=tk.X, padx=12, pady=(10, 4))
        chat = tk.Text(win, bg=DARK_BG, fg=DARK_FG, font=("Segoe UI", 10), relief=tk.FLAT, wrap=tk.WORD, padx=10, pady=8, state=tk.DISABLED)
        chat.pack(fill=tk.BOTH, expand=True, padx=12)
        chat.tag_config("you", foreground="#9cdcfe", font=("Segoe UI", 10, "bold"))
        chat.tag_config("ai", foreground="#4ec9b0", font=("Segoe UI", 10, "bold"))
        chat.tag_config("note", foreground="#888888", font=("Segoe UI", 9, "italic"))
        chat.tag_config("err", foreground="#f48771")
        chat.tag_config("code", font=("Consolas", 9), background="#2d2d30")

        tools = tk.Frame(win, bg=DARK_PANEL)
        tools.pack(fill=tk.X, padx=12, pady=4)
        entry = tk.Text(
            win, height=3, bg=DARK_BG, fg=DARK_FG, insertbackground=DARK_FG, relief=tk.FLAT, font=("Segoe UI", 10), wrap=tk.WORD
        )
        entry.pack(fill=tk.X, padx=12)
        bottom = tk.Frame(win, bg=DARK_PANEL)
        bottom.pack(fill=tk.X, padx=12, pady=(4, 10))

        # ---- which connection and model (both can be changed between questions) ----
        pickers = tk.Frame(win, bg=DARK_PANEL)
        conn_var, model_var = tk.StringVar(master=win), tk.StringVar(master=win)
        conn_box = ttk.Combobox(pickers, textvariable=conn_var, state="readonly", width=18)
        model_box = ttk.Combobox(pickers, textvariable=model_var, width=30)
        list_btn = tk.Button(pickers, text="Get models", bg=DARK_BG, fg=DARK_FG, relief=tk.FLAT, cursor="hand2", padx=8)
        conn_box.pack(side=tk.LEFT)
        model_box.pack(side=tk.LEFT, padx=6, fill=tk.X, expand=True)
        list_btn.pack(side=tk.LEFT)

        def used_connection(s):
            return next((c for c in s["connections"] if c["id"] == s["active"]), None)

        def fill_pickers():
            s = settings()
            c = used_connection(s)
            if c is None:
                pickers.pack_forget()
                return
            pickers.pack(fill=tk.X, padx=12, pady=(0, 4), before=chat)
            conn_box.config(values=[x["name"] for x in s["connections"]])
            conn_box.current([x["id"] for x in s["connections"]].index(c["id"]))
            model_box.config(values=A.offered(c))
            model_var.set(ai_client.model_for(s))

        def set_pickers(on):
            conn_box.config(state="readonly" if on else "disabled")
            model_box.config(state="normal" if on else "disabled")
            list_btn.config(state=tk.NORMAL if on else tk.DISABLED)

        def store(s):
            self.settings["ai"] = A.clean(s)
            self.save_app_settings()
            refresh_head()
            fill_pickers()

        def use_connection(index):
            s = settings()
            if state["busy"] or not 0 <= index < len(s["connections"]):
                return False
            before = A.server_url(s)
            s["active"] = s["connections"][index]["id"]
            after = A.server_url(A.clean(s))
            store(s)
            if state["messages"] and after != before:
                # the earlier turns carry project text that was sent to one server: they don't follow to another
                on_new()
                add(f"New conversation: the earlier one went to {before}.\n", "note")
            return True

        def use_model(name=None):
            s = settings()
            c = used_connection(s)
            name = (model_var.get() if name is None else name).strip()
            if state["busy"] or c is None or not name or name == c["model"]:
                return False
            c["model"] = name
            store(s)
            return True

        def filter_models(event=None):
            c = used_connection(settings())
            if c is None or (event is not None and event.keysym in ("Up", "Down", "Return", "Escape", "Tab")):
                return
            typed = model_var.get().lower()
            model_box.config(values=[m for m in A.offered(c) if typed in m.lower()] or A.offered(c))

        def get_models():
            from ui_aisettings import ai_storage, fetch_models, saved_key

            s = settings()
            c = used_connection(s)
            if c is None:
                return False

            def done(found, error):
                if error:
                    add(error + "\n", "err")
                    return
                now = settings()
                for x in now["connections"]:
                    if x["id"] == c["id"]:
                        x["models"] = found
                store(now)
                add(f"{len(found)} models from {c['name']}: pick one in the model box.\n", "note")

            add(f"Asking {A.server_url(s)} for its models...\n", "note")
            fetch_models(win, s, saved_key(ai_storage(self), s), done)
            return True

        conn_box.bind("<<ComboboxSelected>>", lambda _e: use_connection(conn_box.current()))
        model_box.bind("<<ComboboxSelected>>", lambda _e: use_model())
        model_box.bind("<Return>", lambda _e: use_model())
        model_box.bind("<FocusOut>", lambda _e: use_model())
        model_box.bind("<KeyRelease>", filter_models)
        list_btn.config(command=get_models)

        def add(text, tag=None):
            chat.config(state=tk.NORMAL)
            chat.insert(tk.END, text, tag or ())
            chat.config(state=tk.DISABLED)
            chat.see(tk.END)

        def settings():
            return A.clean(self.settings.get("ai"))

        def refresh_head():
            s = settings()
            from ui_aisettings import ai_storage, saved_key

            has_key = bool(saved_key(ai_storage(self), s))
            mode = dict(A.MODES)[s["mode"]].split(":")[0]
            head.config(
                text=A.summary(s, has_key)
                + ("" if s["provider"] == "off" else f"  Model: {ai_client.model_for(s)}.  Mode: {mode}. Never changes your project.")
            )

        def ask(question, shown=None):
            if state["busy"] or not question.strip():
                return False
            s = settings()
            if s["provider"] == "off":
                add("AI is off. Choose a provider in Settings > AI (Tools > Settings > AI).\n", "err")
                return False
            if not state["messages"]:
                state["context"] = self.companion_context(s)
                add(f"(sent with this question: {C.size_label(state['context'])} of your project, see \"What is sent\")\n", "note")
                content = C.first_message(question, state["context"])
            else:
                content = question
            state["messages"].append({"role": "user", "content": content})
            add("You: ", "you")
            add((shown or question).strip() + "\n\n")
            state["busy"] = True
            send_btn.config(state=tk.DISABLED)
            next_btn.config(state=tk.DISABLED)
            add("thinking...\n", "note")
            from ui_aisettings import ai_storage, saved_key

            key = saved_key(ai_storage(self), s)
            set_pickers(False)
            messages = list(state["messages"])
            system = C.system_prompt(s)

            def work():
                try:
                    state["inbox"].put(("ok", ai_client.send(s, key, system, messages)))
                except ai_client.AIError as e:
                    state["inbox"].put(("err", str(e)))
                except Exception as e:  # never let a thread die silently
                    state["inbox"].put(("err", f"Something went wrong: {e}"))

            threading.Thread(target=work, daemon=True).start()
            return True

        def drop_thinking():
            chat.config(state=tk.NORMAL)
            found = chat.search("thinking...", "end-1c", backwards=True)
            if found:
                chat.delete(found, f"{found} lineend +1c")
            chat.config(state=tk.DISABLED)

        def poll():
            state["job"] = None
            if not win.winfo_exists():
                return
            try:
                kind, payload = state["inbox"].get_nowait()
            except queue.Empty:
                state["job"] = win.after(POLL_MS, poll)
                return
            drop_thinking()
            state["busy"] = False
            set_pickers(True)
            send_btn.config(state=tk.NORMAL)
            next_btn.config(state=tk.NORMAL)
            if kind == "ok":
                state["messages"].append({"role": "assistant", "content": payload})
                text, hidden = C.fold_code(payload, settings()["mode"])
                state["hidden"].extend(hidden)
                add("Companion: ", "ai")
                add(text.strip() + "\n\n")
                show_btn.config(state=tk.NORMAL if state["hidden"] else tk.DISABLED)
            else:
                state["messages"].pop()  # the question was not answered: it can be asked again
                add(payload + "\n\n", "err")
            state["job"] = win.after(POLL_MS, poll)

        def on_send(_e=None):
            question = entry.get("1.0", "end-1c")
            if ask(question):
                entry.delete("1.0", tk.END)
            return "break"

        def on_next():
            ask(C.NEXT_STEP, shown="Next step, please.")

        def on_show_hidden():
            for code in state["hidden"]:
                add(code.strip() + "\n", "code")
            add("\n")
            state["hidden"].clear()
            show_btn.config(state=tk.DISABLED)

        def on_new():
            if state["busy"]:
                return
            state["messages"].clear()
            state["hidden"].clear()
            state["context"] = None
            chat.config(state=tk.NORMAL)
            chat.delete("1.0", tk.END)
            chat.config(state=tk.DISABLED)
            intro()

        def on_preview():
            s = settings()
            text = state["context"] or self.companion_context(s)
            top = tk.Toplevel(win)
            top.title("What is sent")
            top.configure(bg=DARK_PANEL)
            top.geometry("620x480")
            where = "stays on this computer" if A.stays_local(s) else f"goes to {A.server_url(s)}"
            tk.Label(
                top,
                text=f"{C.size_label(text)}, {where}. Sent once, with the first question of a conversation. Change it in Settings > AI.",
                bg=DARK_PANEL,
                fg=DARK_FG,
                wraplength=580,
                justify=tk.LEFT,
            ).pack(fill=tk.X, padx=10, pady=8)
            box = tk.Text(top, bg=DARK_BG, fg=DARK_FG, font=("Consolas", 9), relief=tk.FLAT, wrap=tk.NONE)
            box.insert("1.0", text)
            box.config(state=tk.DISABLED)
            box.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 10))
            top.bind("<Escape>", lambda _e: top.destroy())
            return top

        flat = dict(bg=DARK_BG, fg=DARK_FG, relief=tk.FLAT, cursor="hand2", padx=10, pady=3, font=("Segoe UI", 9))
        next_btn = tk.Button(tools, text="Next step", command=on_next, **flat)
        next_btn.pack(side=tk.LEFT)
        show_btn = tk.Button(tools, text="Show hidden code", command=on_show_hidden, state=tk.DISABLED, **flat)
        show_btn.pack(side=tk.LEFT, padx=6)
        tk.Button(tools, text="What is sent", command=on_preview, **flat).pack(side=tk.LEFT)
        tk.Button(tools, text="New conversation", command=on_new, **flat).pack(side=tk.RIGHT)
        send_btn = tk.Button(bottom, text="Send  (Ctrl+Enter)", command=on_send, **dict(flat, bg=DARK_ACCENT, fg="white"))
        send_btn.pack(side=tk.RIGHT)
        tk.Label(
            bottom,
            text="Ask what to build next, why something fails, or what a function does.",
            bg=DARK_PANEL,
            fg="#888888",
            font=("Segoe UI", 8),
        ).pack(side=tk.LEFT)
        entry.bind("<Control-Return>", on_send)
        win.bind("<Escape>", lambda _e: win.destroy())

        def intro():
            refresh_head()
            s = settings()
            if s["provider"] == "off":
                add("AI is off, so nothing is sent anywhere. To use the Companion choose a provider in Tools > Settings > AI ", "note")
                add("(a local model such as Ollama keeps everything on this computer).\n\n", "note")
            else:
                add('Tell me what you want to build, e.g. "a settings button". I will help you do it step by step; ', "note")
                add("I never change your project myself.\n\n", "note")

        intro()
        entry.focus_set()
        state["job"] = win.after(POLL_MS, poll)
        win.ask, win.next_step, win.show_hidden, win.new_conversation, win.preview = ask, on_next, on_show_hidden, on_new, on_preview
        win.chat, win.head, win.entry = chat, head, entry
        win.note = lambda text: add(text, "note")
        win.use_connection, win.use_model, win.get_models = use_connection, use_model, get_models
        # the StringVars are kept here: one that nothing refers to is dropped, and its box goes blank
        win.pickers = {"connection": conn_box, "connection_var": conn_var, "model": model_box, "model_var": model_var}
        fill_pickers()
        return win
