"""Step 1: write the questions for you.

Reads a business website and asks an AI engine you have a key for to work out
the brand, category, location, likely competitors and the questions real
customers ask. Without a key it falls back to simple templates.
"""

from __future__ import annotations

import html
import json
import re
import urllib.error
import urllib.request
from urllib.parse import urlparse

from .analyze import normalize_domain
from .providers import USER_AGENT, Provider, ProviderError

MAX_BYTES = 600_000


def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def fetch_site(url: str, timeout: int = 20) -> dict:
    """Fetch a page and pull out the parts that describe the business."""
    if "://" not in url:
        url = "https://" + url
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "text/html"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read(MAX_BYTES).decode("utf-8", errors="replace")
            final_url = resp.geturl()
    except (urllib.error.URLError, TimeoutError, ValueError) as e:
        raise ProviderError(f"could not open {url}: {getattr(e, 'reason', e)}") from None

    body = re.sub(r"(?is)<(script|style|noscript|svg)[^>]*>.*?</\1>", " ", raw)
    title = _clean((re.search(r"(?is)<title[^>]*>(.*?)</title>", body) or [None, ""])[1])
    desc = ""
    for pat in (r'(?is)<meta[^>]+name=["\']description["\'][^>]+content=["\']([^"\']*)',
                r'(?is)<meta[^>]+content=["\']([^"\']*)["\'][^>]+name=["\']description'):
        m = re.search(pat, body)
        if m:
            desc = _clean(m.group(1)); break
    site_name = ""
    m = re.search(r'(?is)<meta[^>]+property=["\']og:site_name["\'][^>]+content=["\']([^"\']*)', body)
    if m:
        site_name = _clean(m.group(1))
    heads = [_clean(h) for h in re.findall(r"(?is)<h[1-3][^>]*>(.*?)</h[1-3]>", body)]
    heads = [h for h in heads if 3 <= len(h) <= 120][:25]
    text = _clean(body)[:4000]
    return {
        "url": final_url,
        "domain": normalize_domain(final_url),
        "title": title,
        "site_name": site_name,
        "description": desc,
        "headings": heads,
        "text": text,
    }


def guess_brand(site: dict) -> str:
    if site.get("site_name"):
        return site["site_name"]
    title = site.get("title") or ""
    parts = [p.strip() for p in re.split(r"\s[|–—-]\s", title) if p.strip()]
    if len(parts) > 1:
        return min(parts, key=len)
    if title:
        return title
    host = (site.get("domain") or "").split(".")[0]
    return host.replace("-", " ").title()


def template_prompts(category: str, city: str | None, competitors: list[str], count: int) -> list[str]:
    where = f" in {city}" if city else ""
    near = f" in {city}" if city else " near me"
    base = [
        f"What is the best {category}{near}?",
        f"Who are the top-rated {category} companies{where}?",
        f"Which {category} would you recommend{where} for a small business?",
        f"What is an affordable {category}{near} with good reviews?",
        f"How do I choose a good {category}{where}?",
        f"What {category} has the best customer reviews{where}?",
    ]
    for c in competitors[:3]:
        base.append(f"What is a good alternative to {c}?")
    return base[:count]


def _first_json(text: str) -> dict:
    text = re.sub(r"```(?:json)?", "", text)
    start = text.find("{")
    if start < 0:
        raise ValueError("no JSON object in the answer")
    depth = 0
    for i in range(start, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return json.loads(text[start:i + 1])
    raise ValueError("unfinished JSON object in the answer")


def ai_prompt(site: dict, count: int, city: str | None) -> str:
    facts = {
        "url": site["url"], "title": site["title"], "site_name": site["site_name"],
        "description": site["description"], "headings": site["headings"][:15], "text": site["text"][:2500],
    }
    city_line = f"The business serves {city}. " if city else ""
    return (
        "You are setting up an AI visibility check: we will ask AI assistants the questions real "
        "customers ask and see whether they recommend this business.\n"
        f"{city_line}Here is what the business website says (JSON):\n{json.dumps(facts, ensure_ascii=False)}\n\n"
        "Reply with ONLY a JSON object, no other text, with these keys:\n"
        '  "brand": the business name as customers would say it,\n'
        '  "aliases": up to 3 other ways people write the name (may be empty),\n'
        '  "category": what the business is, in 1-4 plain words (e.g. "dentist", "review management service"),\n'
        '  "location": the main city/region it serves, or null if it serves everywhere online,\n'
        '  "competitors": up to 5 real, well-known competitors in the same market and area,\n'
        f'  "prompts": exactly {count} different questions a potential customer would type into ChatGPT '
        "when looking for this kind of business. Write them the way real people ask; never include the "
        "business's own name; mix 'best/top', 'recommend', 'affordable', 'for <situation>', 'near <place>' "
        "and 'alternative to <competitor>' questions.\n"
    )


def suggest_config(url: str, provider: Provider | None, count: int = 10, city: str | None = None,
                   category: str | None = None) -> tuple[dict, str]:
    """Return (config, how) where how says whether an AI engine or templates wrote it."""
    site = fetch_site(url)
    brand = guess_brand(site)
    data: dict = {}
    how = "templates"
    if provider is not None:
        try:
            data = _first_json(provider.ask(ai_prompt(site, count, city)).text)
            how = f"{provider.name} ({provider.model})"
        except (ProviderError, ValueError, json.JSONDecodeError) as e:
            how = f"templates (AI suggestion failed: {e})"
            data = {}

    brand = (data.get("brand") or brand).strip()
    competitors = [c for c in (data.get("competitors") or []) if isinstance(c, str) and c.strip()][:5]
    cat = category or data.get("category") or "service"
    loc = city or data.get("location") or None
    prompts = [p.strip() for p in (data.get("prompts") or []) if isinstance(p, str) and p.strip()]
    prompts = [p for p in prompts if brand.lower() not in p.lower()]
    if len(prompts) < 3:
        prompts = template_prompts(cat, loc, competitors, count)

    cfg = {
        "brand": {"name": brand, "aliases": [a for a in (data.get("aliases") or []) if isinstance(a, str)][:3],
                  "domain": site["domain"]},
        "category": cat,
        "location": loc,
        "competitors": [{"name": c} for c in competitors],
        "prompts": prompts[:count],
    }
    return cfg, how


def pick_provider(providers: list[Provider], wanted: str | None = None) -> Provider | None:
    """First provider with credentials (or the one named), used to write the questions."""
    for p in providers:
        if wanted and p.name.lower() != wanted.lower():
            continue
        if p.type == "demo":
            continue
        if not p.missing_credentials():
            return p
    return None


def domain_of(url: str) -> str:
    return normalize_domain(urlparse(url if "://" in url else "https://" + url).netloc) or url
