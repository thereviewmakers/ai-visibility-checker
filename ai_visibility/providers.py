"""Clients for the AI engines we ask.

Everything except Claude uses the Python standard library, so the tool
installs with zero required dependencies. Claude uses the official
`anthropic` SDK (optional extra: pip install "ai-visibility-checker[anthropic]").
"""

from __future__ import annotations

import json
import os
import random
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

from . import __version__

USER_AGENT = f"ai-visibility-checker/{__version__}"


class ProviderError(Exception):
    """A provider could not answer (bad key, rate limit, refusal, network...)."""


@dataclass
class Answer:
    text: str
    citations: list[str] = field(default_factory=list)
    model: str = ""


@dataclass
class Provider:
    name: str
    type: str  # "openai" | "anthropic" | "gemini" | "demo"
    model: str
    api_key_env: str | None = None
    base_url: str | None = None
    web_search: bool = False

    # ---- availability -------------------------------------------------
    def default_key_env(self) -> str | None:
        return {
            "openai": "OPENAI_API_KEY",
            "anthropic": "ANTHROPIC_API_KEY",
            "gemini": "GEMINI_API_KEY",
        }.get(self.type)

    def key_env(self) -> str | None:
        return self.api_key_env or self.default_key_env()

    def missing_credentials(self) -> str | None:
        """Return a human message if we know credentials are missing."""
        if self.type == "demo":
            return None
        if self.type == "anthropic":
            # The SDK also accepts ANTHROPIC_AUTH_TOKEN or an `ant auth login` profile.
            if (
                os.environ.get(self.key_env() or "")
                or os.environ.get("ANTHROPIC_AUTH_TOKEN")
                or (Path.home() / ".config" / "anthropic").exists()
            ):
                return None
            return "run `ant auth login` or set ANTHROPIC_API_KEY"
        env = self.key_env()
        if self.base_url and _is_local(self.base_url):
            return None  # local servers (Ollama, a self-hosted gateway) may not need a key
        if env and not os.environ.get(env):
            return f"set {env}"
        return None

    # ---- asking -------------------------------------------------------
    def ask(self, prompt: str) -> Answer:
        if self.type == "openai":
            return _ask_openai_compatible(self, prompt)
        if self.type == "anthropic":
            return _ask_anthropic(self, prompt)
        if self.type == "gemini":
            return _ask_gemini(self, prompt)
        if self.type == "demo":
            return _ask_demo(self, prompt)
        raise ProviderError(f"unknown provider type '{self.type}'")


def _is_local(url: str) -> bool:
    return any(h in url for h in ("localhost", "127.0.0.1", "[::1]"))


# ---------------------------------------------------------------------------
# HTTP helper (stdlib only)
# ---------------------------------------------------------------------------

def _error_message(detail: str) -> str:
    try:
        err = json.loads(detail).get("error", {})
        if isinstance(err, dict) and err.get("message"):
            return str(err["message"])[:300]
    except ValueError:
        pass
    return detail[:300]


def _post_json(url: str, payload: dict, headers: dict, timeout: int = 180, retries: int = 2) -> dict:
    body = json.dumps(payload).encode()
    hdrs = {"Content-Type": "application/json", "User-Agent": USER_AGENT, **headers}
    for attempt in range(retries + 1):
        req = urllib.request.Request(url, data=body, headers=hdrs, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode())
        except urllib.error.HTTPError as e:
            detail = e.read().decode(errors="replace")[:2000]
            if e.code in (429, 500, 502, 503, 504) and attempt < retries:
                time.sleep(2 ** attempt * 2)
                continue
            if e.code == 401 or "API_KEY_INVALID" in detail or "invalid_api_key" in detail:
                raise ProviderError("API key not valid - check the key you set (it may be a placeholder or have a typo)") from None
            if e.code == 403:
                raise ProviderError(f"access denied by the provider: {_error_message(detail)}") from None
            raise ProviderError(f"HTTP {e.code}: {detail}") from None
        except urllib.error.URLError as e:
            if attempt < retries:
                time.sleep(2)
                continue
            raise ProviderError(f"network error: {e.reason}") from None
    raise ProviderError("request failed")


# ---------------------------------------------------------------------------
# OpenAI-compatible: OpenAI, Perplexity, OpenRouter, Groq, Ollama, OmniRoute...
# ---------------------------------------------------------------------------

def _ask_openai_compatible(p: Provider, prompt: str) -> Answer:
    base = (p.base_url or "https://api.openai.com/v1").rstrip("/")
    headers = {}
    key = os.environ.get(p.key_env() or "")
    if key:
        headers["Authorization"] = f"Bearer {key}"
    data = _post_json(
        f"{base}/chat/completions",
        {"model": p.model, "messages": [{"role": "user", "content": prompt}]},
        headers,
    )
    try:
        text = data["choices"][0]["message"]["content"] or ""
    except (KeyError, IndexError, TypeError):
        raise ProviderError(f"unexpected response: {str(data)[:200]}") from None

    citations: list[str] = []
    # Perplexity returns sources in `citations` and/or `search_results`.
    for c in data.get("citations") or []:
        if isinstance(c, str):
            citations.append(c)
    for r in data.get("search_results") or []:
        if isinstance(r, dict) and r.get("url"):
            citations.append(r["url"])
    return Answer(text=text, citations=_dedupe(citations), model=data.get("model", p.model))


# ---------------------------------------------------------------------------
# Claude (official Anthropic SDK)
# ---------------------------------------------------------------------------

_FALLBACK_MODELS = {"claude-fable-5-2", "claude-fable-5-1", "claude-opus-5-5", "claude-opus-5", "claude-sonnet-5-5"}


def _ask_anthropic(p: Provider, prompt: str) -> Answer:
    try:
        import anthropic
    except ImportError:
        raise ProviderError('Claude needs the SDK: pip install "ai-visibility-checker[anthropic]"') from None

    key = os.environ.get(p.api_key_env) if p.api_key_env else None
    client = anthropic.Anthropic(api_key=key, base_url=p.base_url) if (key or p.base_url) else anthropic.Anthropic()
    params = dict(
        model=p.model,
        max_tokens=16000,
        messages=[{"role": "user", "content": prompt}],
    )
    try:
        if p.model in _FALLBACK_MODELS and not p.base_url:
            # Server-side fallback: if the model declines, the API retries on a
            # suitable model inside the same call.
            try:
                resp = client.beta.messages.create(
                    **params,
                    betas=["server-side-fallback-2026-07-01"],
                    fallbacks="default",
                )
            except TypeError:  # older SDK without `fallbacks`
                resp = client.messages.create(**params)
        else:
            resp = client.messages.create(**params)
    except anthropic.AuthenticationError:
        raise ProviderError("authentication failed - run `ant auth login` or set ANTHROPIC_API_KEY") from None
    except anthropic.NotFoundError:
        raise ProviderError(f"model '{p.model}' not found") from None
    except anthropic.RateLimitError:
        raise ProviderError("rate limited - try again later or lower --concurrency") from None
    except anthropic.APIStatusError as e:
        raise ProviderError(f"API error {e.status_code}: {e.message}") from None
    except anthropic.APIConnectionError:
        raise ProviderError("network error") from None

    if resp.stop_reason == "refusal":
        raise ProviderError("the model declined to answer this prompt")
    text = "".join(b.text for b in resp.content if b.type == "text")
    return Answer(text=text, model=resp.model)


# ---------------------------------------------------------------------------
# Google Gemini (REST)
# ---------------------------------------------------------------------------

def _ask_gemini(p: Provider, prompt: str) -> Answer:
    base = (p.base_url or "https://generativelanguage.googleapis.com/v1beta").rstrip("/")
    payload: dict = {"contents": [{"role": "user", "parts": [{"text": prompt}]}]}
    if p.web_search:
        payload["tools"] = [{"google_search": {}}]
    data = _post_json(
        f"{base}/models/{p.model}:generateContent",
        payload,
        {"x-goog-api-key": os.environ.get(p.key_env() or "", "")},
    )
    try:
        cand = data["candidates"][0]
    except (KeyError, IndexError, TypeError):
        raise ProviderError(f"no answer returned: {str(data)[:200]}") from None
    parts = (cand.get("content") or {}).get("parts") or []
    text = "".join(part.get("text", "") for part in parts)
    citations = [
        ch["web"]["uri"]
        for ch in (cand.get("groundingMetadata") or {}).get("groundingChunks") or []
        if isinstance(ch, dict) and ch.get("web", {}).get("uri")
    ]
    return Answer(text=text, citations=_dedupe(citations), model=p.model)


# ---------------------------------------------------------------------------
# Demo provider: canned answers so anyone can try the tool with no API keys
# ---------------------------------------------------------------------------

def _ask_demo(p: Provider, prompt: str) -> Answer:
    rnd = random.Random(f"{p.name}|{p.model}|{prompt}")
    brand, *others = DEMO_BRANDS
    others = others[:]
    rnd.shuffle(others)
    picks = others[:3]
    if rnd.random() < 0.6:  # mention the brand in ~60% of answers, at a random rank
        picks.insert(rnd.randrange(3), brand)
        picks = picks[:3]
    lines = [f"Here are some good options for: {prompt}", ""]
    for i, b in enumerate(picks, 1):
        lines.append(f"{i}. **{b}** - {rnd.choice(DEMO_BLURBS)}")
    cites = [f"https://{re.sub(r'[^a-z0-9]', '', b.lower())}.com/" for b in picks if rnd.random() < 0.5]
    time.sleep(0.05)
    return Answer(text="\n".join(lines), citations=cites, model="demo")


DEMO_BRANDS = ["YourBrand", "CompetitorOne", "CompetitorTwo", "OtherTool", "BigCorp Suite"]


def set_demo_names(brand: str, competitors: list[str]) -> None:
    """Make demo answers use the names from the user's config."""
    extra = ["OtherTool", "BigCorp Suite"]
    DEMO_BRANDS[:] = [brand, *competitors, *extra]
DEMO_BLURBS = [
    "popular with small teams and easy to set up.",
    "strong reporting and a generous free plan.",
    "best for enterprises that need integrations.",
    "affordable, with good reviews for support.",
]


def _dedupe(items: list[str]) -> list[str]:
    seen, out = set(), []
    for x in items:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out
