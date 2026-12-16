# Blockliner: ai_settings.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""The AI page of Settings (pure, no Tk): which model provider Blockliner may use, how much of a project may be sent,
and extra instructions. See docs/ai-companion.md (step 0 of its roadmap).

Several connections can be set up (say Claude, OpenRouter and a local model), one of them in use. A connection is
{"id", "name", "provider", "url", "model", "models" (the list the server gave), "allowed" (empty: all of them)}.
clean() also copies the connection in use into "provider", "url" and "model" ("off" and empty when none is), which is
what the rest of Blockliner reads.

What is stored where:
  * everything except the keys: the app settings, under "ai" (never in a project file);
  * each connection's API key: the owner-only secrets file of the app's own storage id STORAGE_ID (the same place extension keys go),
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
    ("openai", "OpenAI (ChatGPT)", "https://api.openai.com/v1", True),
    ("gemini", "Google Gemini", "https://generativelanguage.googleapis.com/v1beta/openai", True),
    ("deepseek", "DeepSeek", "https://api.deepseek.com/v1", True),
    ("openrouter", "OpenRouter", "https://openrouter.ai/api/v1", True),
    ("mistral", "Mistral", "https://api.mistral.ai/v1", True),
    ("groq", "Groq", "https://api.groq.com/openai/v1", True),
    ("local", "Local model (Ollama, llama.cpp, LM Studio)", "http://localhost:11434/v1", False),
    ("custom", "Other OpenAI-compatible API (any address)", "", False),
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
MAX_NAME = 40
MAX_CONNECTIONS = 10  # each takes up to two secrets (ext_storage.MAX_SECRETS)
MAX_MODELS = 2000

DEFAULTS = {
    "provider": "off",
    "url": "",
    "model": "",
    "scope": "node",
    "send_run_output": False,
    "mode": "guide",
    "level": "some",
    "instructions": "",
    "connections": [],
    "active": "",
}
_URL = re.compile(r"https?://[^\s]+")


def _ids(table):
    return [row[0] for row in table]


def provider(pid):
    return next((p for p in PROVIDERS if p[0] == pid), PROVIDERS[0])


def _model_name(value):
    return value.strip() if isinstance(value, str) and len(value) <= MAX_MODEL and "\n" not in value else ""


def _url(value):
    if isinstance(value, str) and len(value) <= MAX_URL and (not value.strip() or _URL.fullmatch(value.strip())):
        return value.strip()
    return ""


def _model_list(value):
    names = [_model_name(m) for m in value[:MAX_MODELS]] if isinstance(value, list) else []
    return list(dict.fromkeys(n for n in names if n))


def clean_connection(raw):
    """One connection with every value checked, or None when it has no usable provider."""
    if not isinstance(raw, dict) or raw.get("provider") not in _ids(PROVIDERS)[1:]:
        return None
    cid = raw.get("id")
    name = raw.get("name")
    name = " ".join(name.split())[:MAX_NAME] if isinstance(name, str) else ""
    return {
        "id": cid if isinstance(cid, str) and re.fullmatch(r"[a-z0-9_-]{1,32}", cid) else "default",
        "name": name or short_label(raw["provider"]),
        "provider": raw["provider"],
        "url": _url(raw.get("url")),
        "model": _model_name(raw.get("model")),
        "models": _model_list(raw.get("models")),
        "allowed": _model_list(raw.get("allowed")),
    }


def short_label(pid):
    return provider(pid)[1].split(" (")[0]


def offered(connection):
    """The models to offer for a connection: all the server listed, or only the allowed ones; the chosen one too."""
    names = list(connection.get("allowed") or connection.get("models") or [])
    if connection.get("model") and connection["model"] not in names:
        names.insert(0, connection["model"])
    return names


def clean(raw):
    """The stored AI settings with every value checked; anything odd falls back to its default."""
    raw = raw if isinstance(raw, dict) else {}
    out = dict(DEFAULTS)
    for key, table in (("scope", SCOPES), ("mode", MODES), ("level", LEVELS)):
        if raw.get(key) in _ids(table):
            out[key] = raw[key]
    if isinstance(raw.get("connections"), list):
        found = [clean_connection(c) for c in raw["connections"][:MAX_CONNECTIONS]]
        out["connections"] = list({c["id"]: c for c in found if c}.values())
        active = raw.get("active")
    else:  # settings from when there was one provider: it becomes the one connection
        one = clean_connection(dict(raw, id="default"))
        out["connections"] = [one] if one else []
        active = "default"
    used = next((c for c in out["connections"] if c["id"] == active), None)
    out["active"] = used["id"] if used else ""
    if used:
        out.update(provider=used["provider"], url=used["url"], model=used["model"])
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
