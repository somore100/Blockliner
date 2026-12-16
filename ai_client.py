# Blockliner: ai_client.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Talks to the model provider chosen in Settings > AI (standard library only, no Tk).

Two request shapes cover all the providers in ai_settings.PROVIDERS:
  * Anthropic Messages API (POST {base}/v1/messages, x-api-key header);
  * OpenAI-style chat completions (POST {base}/chat/completions), which OpenAI, Gemini, DeepSeek, OpenRouter, Mistral,
    Groq, Ollama, llama.cpp, LM Studio and most other services speak.
list_models() asks the same server which models it has (GET .../models).

build_request() and parse_reply() are pure (tested without a network); send() does one blocking HTTP call and is meant
to run on a background thread. The API key is only ever put in a request header, never in a URL, a log line or an error
message.
"""

import json
import urllib.error
import urllib.request

import ai_settings as A

ANTHROPIC_VERSION = "2023-06-01"
DEFAULT_MODELS = {"anthropic": "claude-sonnet-5-5", "openai": "gpt-4o-mini", "local": "llama3.2"}
MAX_TOKENS = 1024
TIMEOUT = 120


class AIError(Exception):
    """A message for the user (never contains the key)."""


def model_for(settings):
    s = A.clean(settings)
    return s["model"] or DEFAULT_MODELS.get(s["provider"], "")


def _headers(provider, key):
    headers = {"content-type": "application/json", "user-agent": "Blockliner"}
    if provider == "anthropic":
        headers.update({"x-api-key": key, "anthropic-version": ANTHROPIC_VERSION})
    elif key:
        headers["authorization"] = "Bearer " + key
    return headers


def _base(settings, key):
    """(cleaned settings, server address), or AIError when nothing may be sent yet."""
    s = A.clean(settings)
    if s["provider"] == "off":
        raise AIError("AI is off. Choose a provider in Settings > AI.")
    base = A.server_url(s).rstrip("/")
    if not base:
        raise AIError("There is no server address yet. Add it in Settings > AI.")
    if A.provider(s["provider"])[3] and not key:
        raise AIError("There is no API key yet. Add it in Settings > AI.")
    return s, base


def build_request(settings, key, system, messages, max_tokens=MAX_TOKENS):
    """(url, headers, body bytes) for one chat turn. messages = [{"role": "user"|"assistant", "content": str}]."""
    s, base = _base(settings, key)
    if not model_for(s):
        raise AIError("No model is chosen yet. Press Get models in Settings > AI, or type a model name.")
    turns = [{"role": m["role"], "content": m["content"]} for m in messages if m.get("role") in ("user", "assistant")]
    if s["provider"] == "anthropic":
        url = base + "/v1/messages"
        body = {"model": model_for(s), "max_tokens": max_tokens, "system": system, "messages": turns}
    else:
        url = base + "/chat/completions"
        limit = "max_completion_tokens" if s["provider"] == "openai" else "max_tokens"  # OpenAI's newer models insist
        body = {"model": model_for(s), limit: max_tokens, "messages": [{"role": "system", "content": system}] + turns}
    return url, _headers(s["provider"], key), json.dumps(body).encode("utf-8")


def parse_reply(provider, data):
    """The reply text from a decoded JSON answer, or raise AIError."""
    try:
        if provider == "anthropic":
            return "".join(part.get("text", "") for part in data["content"] if part.get("type") == "text").strip()
        return (data["choices"][0]["message"]["content"] or "").strip()
    except (KeyError, IndexError, TypeError, AttributeError):
        raise AIError("The server answered in a shape Blockliner does not understand.")


def _error_text(code, raw):
    try:
        data = json.loads(raw)
        err = data.get("error")
        detail = err.get("message") if isinstance(err, dict) else (err if isinstance(err, str) else "")
    except (ValueError, AttributeError):
        detail = ""
    hint = {
        401: "The API key was refused.",
        403: "Access was refused.",
        404: "Wrong address or model name.",
        429: "Too many requests or no credit left.",
    }
    return " ".join(x for x in (f"The server said {code}.", hint.get(code, ""), (detail or "")[:300]) if x)


def send(settings, key, system, messages, opener=None, timeout=TIMEOUT):
    """One blocking chat turn; returns the reply text or raises AIError."""
    url, headers, body = build_request(settings, key, system, messages)
    request = urllib.request.Request(url, data=body, headers=headers, method="POST")
    return parse_reply(A.clean(settings)["provider"], _call(request, settings, opener, timeout))


def list_models(settings, key, opener=None, timeout=30):
    """The model names the server offers, sorted (one blocking call), or AIError."""
    s, base = _base(settings, key)
    url = base + ("/v1/models?limit=1000" if s["provider"] == "anthropic" else "/models")
    data = _call(urllib.request.Request(url, headers=_headers(s["provider"], key), method="GET"), s, opener, timeout)
    try:
        names = {str(m["id"]).removeprefix("models/") for m in data["data"]}  # Gemini prefixes "models/"
    except (KeyError, TypeError, AttributeError):
        raise AIError("The server's model list is in a shape Blockliner does not understand.")
    return sorted(names, key=str.lower)[: A.MAX_MODELS]


def _call(request, settings, opener, timeout):
    """The decoded JSON answer of one request, or AIError."""
    try:
        with (opener or urllib.request.urlopen)(request, timeout=timeout) as response:
            data = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise AIError(_error_text(e.code, e.read().decode("utf-8", "replace")))
    except urllib.error.URLError as e:
        raise AIError(f"Could not reach {A.server_url(settings)}: {getattr(e, 'reason', e)}.")
    except (TimeoutError, OSError) as e:
        raise AIError(f"No answer from {A.server_url(settings)}: {e}.")
    except ValueError:
        raise AIError("The server's answer was not JSON.")
    return data
