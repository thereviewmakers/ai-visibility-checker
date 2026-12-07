"""Step 2: "Why not me?"

Looks at the answers where you were NOT mentioned and explains why: which
brands the AI recommended instead, which websites it relied on, and which
questions you are missing from. Turns that into a short to-do list.
Rule-based and free: no extra AI calls.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field

from .analyze import Entity, Result, normalize_domain

# Websites AI assistants commonly rely on, and what to do about each.
SOURCE_HINTS = {
    "google.com": "Google Business Profile: keep it complete and collect fresh Google reviews",
    "maps.google.com": "Google Business Profile: keep it complete and collect fresh Google reviews",
    "yelp.com": "Yelp: claim the listing and collect reviews",
    "trustpilot.com": "Trustpilot: claim your profile and invite customers to review",
    "g2.com": "G2: create a profile and gather verified reviews",
    "capterra.com": "Capterra: list your product and collect reviews",
    "getapp.com": "GetApp: list your product and collect reviews",
    "softwareadvice.com": "Software Advice: list your product",
    "tripadvisor.com": "Tripadvisor: claim the listing and collect reviews",
    "bbb.org": "BBB: get accredited and respond to reviews",
    "facebook.com": "Facebook: keep your page complete and collect recommendations",
    "linkedin.com": "LinkedIn: keep your company page complete and active",
    "reddit.com": "Reddit: take part (helpfully) in threads where people ask for recommendations",
    "youtube.com": "YouTube: publish short videos answering these questions",
    "wikipedia.org": "Wikipedia: only if you meet its notability rules; otherwise focus on press coverage",
    "healthgrades.com": "Healthgrades: claim your profile and collect patient reviews",
    "zocdoc.com": "Zocdoc: list your practice",
    "angi.com": "Angi: claim your profile and collect reviews",
    "thumbtack.com": "Thumbtack: create a profile and collect reviews",
    "clutch.co": "Clutch: create an agency profile and collect client reviews",
    "producthunt.com": "Product Hunt: launch or update your product page",
    "alternativeto.net": "AlternativeTo: list your product next to the tools you replace",
}

_GENERIC = {
    "here", "pros", "cons", "pricing", "price", "features", "key features", "best for", "overview", "summary",
    "conclusion", "note", "tips", "why", "how", "what", "considerations", "factors", "option", "options",
    "cost", "location", "reviews", "ratings", "services", "specialties", "website", "contact", "hours",
    "insurance", "experience", "reputation", "recommendation", "recommendations", "final thoughts",
}
_LIST_ITEM = re.compile(
    r"^\s*(?:\d+[.)]|[-*•])\s+(?:\*\*|__)?([A-Z0-9][^\n*_:–—|()]{1,60}?)(?:\*\*|__)?\s*(?:[:–—|(-]|$)", re.M)


def names_in_answer(text: str) -> list[str]:
    """Brand-like names from list items ('1. **Acme Dental** - ...')."""
    out = []
    for m in _LIST_ITEM.finditer(text or ""):
        name = m.group(1).strip(" .,'\"")
        words = name.split()
        if not (1 <= len(words) <= 6) or name.lower() in _GENERIC or name.lower().rstrip("s") in _GENERIC:
            continue
        if sum(w[:1].isupper() or w[:1].isdigit() for w in words) < max(1, len(words) // 2):
            continue  # a sentence, not a name
        out.append(name)
    return list(dict.fromkeys(out))


def _brand_like(name: str) -> bool:
    """An untracked name counts only if it looks like a brand, not a heading like 'Budget'."""
    words = name.split()
    if len(words) >= 2:
        return True
    w = words[0]
    return any(c.isupper() for c in w[1:]) or any(c.isdigit() for c in w) or "." in w


@dataclass
class Insights:
    missed: int = 0
    answered: int = 0
    instead: list[tuple[str, int]] = field(default_factory=list)
    sources: list[tuple[str, int]] = field(default_factory=list)
    missed_prompts: list[str] = field(default_factory=list)
    actions: list[str] = field(default_factory=list)
    no_source_data: bool = False


def build(results: list[Result], brand: Entity, competitors: list[Entity]) -> Insights:
    ok = [r for r in results if not r.error]
    ins = Insights(answered=len(ok))
    if not ok:
        return ins
    missed = [r for r in ok if not r.mentioned]
    ins.missed = len(missed)

    own = {n.lower() for n in [brand.name, *brand.aliases]}
    tracked = {c.name.lower(): c.name for c in competitors}

    instead = Counter()
    for r in missed:
        names = set(r.competitors)
        for n in names_in_answer(r.answer):
            if n.lower() in own or any(o in n.lower() for o in own):
                continue
            if n.lower() in tracked:
                names.add(tracked[n.lower()])
            elif _brand_like(n):
                names.add(n)
        instead.update(names)
    ins.instead = instead.most_common(8)

    my_domain = normalize_domain(brand.domain) if brand.domain else None
    sources = Counter()
    for r in ok:
        for d in {normalize_domain(u) for u in r.citations}:
            if d and d != my_domain and not (my_domain and d.endswith("." + my_domain)):
                sources[d] += 1
    ins.sources = sources.most_common(8)
    ins.no_source_data = not any(r.citations for r in ok)

    by_prompt: dict[str, list[Result]] = {}
    for r in ok:
        by_prompt.setdefault(r.prompt, []).append(r)
    ins.missed_prompts = [q for q, rs in by_prompt.items() if not any(x.mentioned for x in rs)]

    ins.actions = _actions(ins, ok, brand)
    return ins


def _source_hint(domain: str) -> str | None:
    for key, hint in SOURCE_HINTS.items():
        if domain == key or domain.endswith("." + key):
            return hint
    return None


def _actions(ins: Insights, ok: list[Result], brand: Entity) -> list[str]:
    acts: list[str] = []
    for q in ins.missed_prompts[:3]:
        acts.append(f'Publish a clear page that answers "{q}", and name {brand.name} in the first paragraph.')
    for d, n in ins.sources[:3]:
        hint = _source_hint(d)
        acts.append(f"{hint} (AI used {d} in {n} answer{'s' if n != 1 else ''})." if hint
                    else f"Get featured on {d}: AI used it as a source in {n} answer{'s' if n != 1 else ''}. "
                         "Pitch a guest post, a listing or a comparison.")
    if ins.instead:
        top, n = ins.instead[0]
        acts.append(f"AI recommended {top} instead in {n} answer{'s' if n != 1 else ''}: publish an honest "
                    f'"{brand.name} vs {top}" page and collect more reviews on '
                    + ("the sites above." if ins.sources else "Google and the review sites your customers use."))
    mentioned = [r for r in ok if r.mentioned]
    if mentioned and not any(r.cited for r in mentioned) and not ins.no_source_data:
        acts.append("AI mentions you but never links to your site: add an FAQ page and clear facts "
                    "(services, prices, locations) that are easy to quote.")
    ranks = [r.rank for r in mentioned if r.rank]
    if ranks and sum(ranks) / len(ranks) > 2:
        acts.append("You're named, but not near the top: show proof AI can repeat (review counts, ratings, "
                    "awards, years in business) on your homepage and profiles.")
    if ins.no_source_data:
        acts.append("Add Perplexity or Gemini (with web search) to see which websites AI relies on.")
    return acts[:7]
