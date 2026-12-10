"""The AI page of Settings (pure, no Tk): which model provider Blockliner may use, how much of a project may be sent,
and extra instructions. See docs/ai-companion.md (step 0 of its roadmap).

What is stored where:
  * everything except the key: the app settings, under "ai" (never in a project file);
  * the API key: the owner-only secrets file of the app's own storage id STORAGE_ID (the same place extension keys go),
    never in settings.json, a project, an export, a log or a feedback report.

Nothing here talks to the network. Off is the default: no provider, nothing is ever sent.
"""

import re

STORAGE_ID = "blockliner/ai"
KEY_NAME = "api_key"

# id, label, default server URL (empty: the provider's own), needs a key
PROVIDERS = (
    ("off", "Off (nothing is sent anywhere)", "", False),
    ("anthropic", "Anthropic (Claude)", "https://api.anthropic.com", True),
    ("openai", "OpenAI-compatible server", "https://api.openai.com/v1", True),
    ("local", "Local model (Ollama, llama.cpp, LM Studio)", "http://localhost:11434/v1", False),
)
SCOPES = (
    ("node", "Only the node I am working on"),
    ("file", "The open file"),
    ("project", "The whole project"),
)
MODES = (
    ("guide", "Guide: explain what to do, no code"),
    ("assist", "Assist: syntax and small snippets, as proposals"),
    ("demonstrate", "Demonstrate: complete examples when asked"),
)
LEVELS = (("beginner", "Beginner"), ("some", "Some experience"), ("experienced", "Experienced"))
MAX_INSTRUCTIONS = 2000
MAX_MODEL = 120
MAX_URL = 300

DEFAULTS = {
    "provider": "off",
    "url": "",
    "model": "",
    "scope": "node",
    "send_run_output": False,
    "mode": "guide",
    "level": "some",
    "instructions": "",
}
_URL = re.compile(r"https?://[^\s]+")


def _ids(table):
    return [row[0] for row in table]


def provider(pid):
    return next((p for p in PROVIDERS if p[0] == pid), PROVIDERS[0])


def clean(raw):
    """The stored AI settings with every value checked; anything odd falls back to its default."""
    raw = raw if isinstance(raw, dict) else {}
    out = dict(DEFAULTS)
    for key, table in (("provider", PROVIDERS), ("scope", SCOPES), ("mode", MODES), ("level", LEVELS)):
        if raw.get(key) in _ids(table):
            out[key] = raw[key]
    url = raw.get("url")
    if isinstance(url, str) and len(url) <= MAX_URL and (not url.strip() or _URL.fullmatch(url.strip())):
        out["url"] = url.strip()
    model = raw.get("model")
    if isinstance(model, str) and len(model) <= MAX_MODEL and "\n" not in model:
        out["model"] = model.strip()
    text = raw.get("instructions")
    if isinstance(text, str):
        out["instructions"] = text.strip()[:MAX_INSTRUCTIONS]
    out["send_run_output"] = raw.get("send_run_output") is True
    return out


def problem(values):
    """Why the typed values can't be saved ("" when fine)."""
    url = (values.get("url") or "").strip()
    if url and (len(url) > MAX_URL or not _URL.fullmatch(url)):
        return "The server address must start with http:// or https:// and have no spaces."
    model = values.get("model") or ""
    if len(model) > MAX_MODEL or "\n" in model:
        return f"The model name is one line of at most {MAX_MODEL} characters."
    if len(values.get("instructions") or "") > MAX_INSTRUCTIONS:
        return f"The extra instructions are limited to {MAX_INSTRUCTIONS} characters."
    return ""


def server_url(settings):
    """The address requests would go to: what was typed, else the provider's default."""
    s = clean(settings)
    return s["url"] or provider(s["provider"])[2]


def stays_local(settings):
    """True when requests would not leave this computer (provider off, or a localhost address)."""
    s = clean(settings)
    if s["provider"] == "off":
        return True
    host = re.sub(r"^https?://", "", server_url(s)).split("/")[0].split(":")[0].lower()
    return host in ("localhost", "127.0.0.1", "::1", "[::1]") or host.endswith(".localhost")


def summary(settings, has_key):
    """One line saying what is set up, for the Settings page."""
    s = clean(settings)
    if s["provider"] == "off":
        return "AI is off: Blockliner sends nothing anywhere."
    pid, label, _url, needs_key = provider(s["provider"])
    where = "stays on this computer" if stays_local(s) else f"goes to {server_url(s)}"
    scope = {"node": "the node you are working on", "file": "the open file", "project": "the whole project"}[s["scope"]]
    key = "" if not needs_key else (" Key saved." if has_key else " No key yet.")
    return f"{label}. When you ask, it sends {scope}, which {where}.{key}"


def mask(key):
    """How a saved key is shown: never the key itself."""
    if not key:
        return ""
    return "saved (" + key[:3] + "..." + key[-2:] + ")" if len(key) > 8 else "saved"
