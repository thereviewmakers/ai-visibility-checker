"""Can AI crawlers read your site? Free, read-only, no API keys.

Reads the public robots.txt and llms.txt. It answers one question per bot: may
it fetch your homepage? It cannot see firewall or CDN rules, which can block a
bot even when robots.txt allows it.
"""

from __future__ import annotations

import json
import re
import sys
import urllib.error
import urllib.request
from urllib.parse import urlparse

from .providers import USER_AGENT

# (robots.txt name, who runs it, what it is for)
BOTS = [
    ("OAI-SearchBot", "OpenAI", "ChatGPT search"),
    ("ChatGPT-User", "OpenAI", "pages a ChatGPT user asks for"),
    ("GPTBot", "OpenAI", "model training"),
    ("Claude-SearchBot", "Anthropic", "Claude search"),
    ("Claude-User", "Anthropic", "pages a Claude user asks for"),
    ("ClaudeBot", "Anthropic", "model training"),
    ("PerplexityBot", "Perplexity", "Perplexity search"),
    ("Googlebot", "Google", "Google Search, including AI Overviews"),
    ("Google-Extended", "Google", "Gemini training and grounding"),
    ("CCBot", "Common Crawl", "open dataset used for training"),
]


def parse_robots(text: str) -> list[tuple[set[str], list[tuple[str, str]]]]:
    """Split robots.txt into groups of (bot names, [(allow|disallow, path)])."""
    groups: list[tuple[set[str], list[tuple[str, str]]]] = []
    in_agents = False
    for line in text.lstrip("\ufeff").splitlines():
        line = line.split("#", 1)[0].strip()
        if ":" not in line:
            continue
        key, value = (p.strip() for p in line.split(":", 1))
        key = key.lower()
        if key == "user-agent":
            if not in_agents:
                groups.append((set(), []))
            groups[-1][0].add(value.lower())
            in_agents = True
        elif key in ("allow", "disallow"):
            in_agents = False
            if groups and value:  # an empty Disallow means "nothing is blocked"
                groups[-1][1].append((key, value))
    return groups


def _matches(pattern: str, path: str) -> bool:
    end = pattern.endswith("$")
    body = re.escape(pattern[:-1] if end else pattern).replace(r"\*", ".*")
    return re.match(body + ("$" if end else ""), path) is not None


def is_allowed(robots: str, bot: str, path: str = "/") -> bool:
    """Longest matching rule wins, Allow wins ties, and a bot's own group beats '*'."""
    groups = parse_robots(robots)
    own = [rules for names, rules in groups if bot.lower() in names]
    rules = [r for g in (own or [rules for names, rules in groups if "*" in names]) for r in g]
    hits = [(len(p), kind == "allow") for kind, p in rules if _matches(p, path)]
    return max(hits)[1] if hits else True


def _get(url: str, timeout: int = 10) -> tuple[int, str, str]:
    """Return (status, content type, text). Status 0 means the site did not answer."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.headers.get("Content-Type", ""), r.read(500_000).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, "", ""
    except (OSError, ValueError):
        return 0, "", ""


def _is_text(ctype: str, body: str) -> bool:
    """Many sites answer a missing file with an HTML page and status 200."""
    return bool(body.strip()) and "html" not in ctype.lower() and not body.lstrip().startswith("<")


def audit(site: str) -> dict:
    parts = urlparse(site if "://" in site else "https://" + site)
    base = f"{parts.scheme}://{parts.netloc}"
    status, ctype, robots = _get(base + "/robots.txt")
    found = status == 200 and _is_text(ctype, robots)
    # No file (4xx) means no restrictions. No answer or a server error means we don't know.
    known = found or status == 200 or 400 <= status < 500
    l_status, l_ctype, llms = _get(base + "/llms.txt")
    return {
        "site": base,
        "robots_txt": "found" if found else ("not found" if known else "could not be read"),
        "llms_txt": l_status == 200 and _is_text(l_ctype, llms),
        "bots": [{"bot": b, "company": c, "used_for": u,
                  "allowed": (is_allowed(robots, b) if found else True) if known else None}
                 for b, c, u in BOTS],
    }


def cmd_crawlers(args) -> int:
    a = audit(args.site)
    if args.json:
        print(json.dumps(a, indent=2))
    else:
        print(f"\n  Can AI crawlers read {a['site']}?\n")
        word = {True: "allowed", False: "BLOCKED", None: "unknown"}
        for b in a["bots"]:
            print(f"    {word[b['allowed']]:<8} {b['bot']:<17} {b['company']}: {b['used_for']}")
        print(f"\n  robots.txt: {a['robots_txt']}")
        print(f"  llms.txt:   {'found' if a['llms_txt'] else 'not found'} (optional; Google Search does not use it)")
        print("\n  This checks robots.txt only. A firewall or CDN can still block bots.")
        print("  To see whether AI recommends you: ai-visibility check --url " + urlparse(a["site"]).netloc + "\n")
    if any(b["allowed"] is None for b in a["bots"]):
        print("  robots.txt could not be read, so the result is unknown.", file=sys.stderr)
        return 2
    return 1 if any(b["allowed"] is False for b in a["bots"]) and args.strict else 0
