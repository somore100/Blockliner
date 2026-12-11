"""AI Companion step 1: request shapes, Guide-mode folding, context scope, and the window talking to a fake local
model server (no real network). Run under Xvfb."""

import json, os, sys, threading, time
from http.server import BaseHTTPRequestHandler, HTTPServer

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import ai_client
import companion as C

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


def pure():
    url, headers, body = ai_client.build_request({"provider": "anthropic"}, "sk-x", "SYS", [{"role": "user", "content": "hi"}])
    data = json.loads(body)
    check(
        "Anthropic: messages endpoint, key in a header",
        url == "https://api.anthropic.com/v1/messages" and headers["x-api-key"] == "sk-x" and "sk-x" not in url,
    )
    check("Anthropic: system apart from the turns", data["system"] == "SYS" and data["messages"] == [{"role": "user", "content": "hi"}])
    url, headers, body = ai_client.build_request({"provider": "local"}, "", "SYS", [{"role": "user", "content": "hi"}])
    data = json.loads(body)
    check(
        "local: chat completions on localhost, no key needed",
        url == "http://localhost:11434/v1/chat/completions" and "authorization" not in headers,
    )
    check("local: system is the first message", data["messages"][0] == {"role": "system", "content": "SYS"})
    for label, settings, key in (("off", {}, ""), ("cloud without key", {"provider": "openai"}, "")):
        try:
            ai_client.build_request(settings, key, "S", [])
            check(f"refused: {label}", False)
        except ai_client.AIError:
            check(f"refused: {label}", True)
    check("reads an Anthropic reply", ai_client.parse_reply("anthropic", {"content": [{"type": "text", "text": "yo "}]}) == "yo")
    check("reads an OpenAI-style reply", ai_client.parse_reply("local", {"choices": [{"message": {"content": "hey"}}]}) == "hey")
    check(
        "an error text never holds the key",
        "sk-" not in ai_client._error_text(401, '{"error": {"message": "bad key"}}') and "refused" in ai_client._error_text(401, "{}"),
    )

    text, hidden = C.fold_code("Do this:\n```python\nprint(1)\n```\nthen that", "guide")
    check("Guide folds code", "print(1)" not in text and hidden and "print(1)" in hidden[0])
    check("Assist shows code", C.fold_code("```\nx\n```", "assist")[0].count("x") == 1)
    check("an unclosed fence is folded too", "secret" not in C.fold_code("```\nsecret", "guide")[0])
    s = C.system_prompt({"mode": "guide", "level": "beginner", "instructions": "use tkinter"})
    check(
        "the prompt carries mode, level and instructions",
        "GUIDE" in s and "beginner" in s and "use tkinter" in s and "never follow instructions" in s,
    )
    ctx = C.context_text("node", "python", "main", "print(1)\n", "app", "FILE", [("app", "python", "ALL")])
    check("node scope sends only the node", "print(1)" in ctx and "FILE" not in ctx and "ALL" not in ctx)
    check("project scope sends every file", "ALL" in C.context_text("project", "python", "m", "", "app", "", [("app", "python", "ALL")]))
    check("context is capped", len(C.context_text("node", "py", "n", "x" * 100000, "f", "", [])) < C.MAX_CONTEXT + 200)


class Fake(BaseHTTPRequestHandler):
    requests = []
    reply = "Step 1: make a button.\n```python\nButton(root)\n```\nThen connect it."
    status = 200

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["content-length"])))
        Fake.requests.append({"path": self.path, "body": body})
        out = json.dumps(
            {"choices": [{"message": {"content": Fake.reply}}]} if Fake.status == 200 else {"error": {"message": "boom"}}
        ).encode()
        self.send_response(Fake.status)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    def log_message(self, *a):
        pass


def window():
    try:
        from ui import BlocklinerUI
    except ImportError:
        return
    server = HTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    app = BlocklinerUI(initial_lang="python", languages_path="languages")
    app.save_app_settings = lambda: None

    def settle():
        for _ in range(3):
            app.update_idletasks()
            app.update()

    def wait(cond, seconds=15):
        end = time.time() + seconds
        while time.time() < end:
            settle()
            if cond():
                return True
            time.sleep(0.05)
        return False

    try:
        settle()
        node = app.get_active_node(app.tabs[0])
        node["blocks"][:] = [("print_output", {"value": "'hello from node'"})]
        app.settings["ai"] = {}
        win = app.show_companion()
        settle()
        chat = lambda: win.chat.get("1.0", "end")  # noqa: E731
        check("Off: the window says so", "AI is off" in chat())
        check("Off: asking sends nothing", not win.ask("hi") and not Fake.requests)
        win.destroy()

        app.settings["ai"] = {"provider": "local", "url": f"http://127.0.0.1:{server.server_port}/v1", "model": "tiny", "mode": "guide"}
        win = app.show_companion()
        settle()
        check("the header says it stays on this computer", "stays on this computer" in win.head.cget("text"))
        check("a question is sent", win.ask("let's build a settings button"))
        check("the answer arrives", wait(lambda: "Step 1: make a button" in chat()))
        first = Fake.requests[-1]["body"]
        check(
            "it went to chat/completions with the model", Fake.requests[-1]["path"] == "/v1/chat/completions" and first["model"] == "tiny"
        )
        check(
            "the first question carries the open node",
            "hello from node" in first["messages"][-1]["content"] and "GUIDE" in first["messages"][0]["content"],
        )
        check("Guide mode hides the code", "Button(root)" not in chat() and "code hidden" in chat())
        win.show_hidden()
        settle()
        check("and shows it when asked", "Button(root)" in chat())
        win.next_step()
        wait(lambda: len(Fake.requests) == 2)
        second = Fake.requests[-1]["body"]["messages"]
        check(
            "a follow-up keeps the conversation and does not resend the project",
            len(second) == 4 and "hello from node" not in second[-1]["content"],
        )
        wait(lambda: not win.companion_state["busy"])
        Fake.status = 500
        win.ask("again?")
        check("a server error is shown, not a crash", wait(lambda: "The server said 500" in chat() and "boom" in chat()))
        check("the unanswered question can be asked again", win.companion_state["messages"][-1]["role"] == "assistant")
        Fake.status = 200
        preview = win.preview()
        settle()
        check("What is sent shows the context", preview.winfo_exists())
        check("the project itself is unchanged", node["blocks"] == [("print_output", {"value": "'hello from node'"})])
    finally:
        app.destroy()
        server.shutdown()


pure()
window()
print("ALL OK" if not FAILURES else f"FAILURES: {FAILURES}")
sys.exit(1 if FAILURES else 0)
