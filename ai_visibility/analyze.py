"""Turn AI answers into visibility metrics."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from urllib.parse import urlparse

URL_RE = re.compile(r"https?://[^\s)\]>\"']+")


@dataclass
class Entity:
    name: str
    aliases: list[str] = field(default_factory=list)
    domain: str | None = None

    def patterns(self) -> list[re.Pattern]:
        names = [self.name, *self.aliases]
        return [re.compile(rf"(?<![\w-]){re.escape(n)}(?![\w-])", re.IGNORECASE) for n in names if n]

    def first_index(self, text: str) -> int | None:
        hits = [m.start() for p in self.patterns() for m in [p.search(text)] if m]
        if self.domain:
            i = text.lower().find(self.domain.lower())
            if i >= 0:
                hits.append(i)
        return min(hits) if hits else None


@dataclass
class Result:
    provider: str
    model: str
    prompt: str
    run: int
    mentioned: bool = False
    rank: int | None = None          # 1 = first tracked brand named in the answer
    cited: bool = False              # your domain appears in sources/links
    competitors: list[str] = field(default_factory=list)
    snippet: str = ""
    citations: list[str] = field(default_factory=list)
    score: int = 0
    error: str | None = None
    answer: str = ""


def normalize_domain(d: str | None) -> str | None:
    if not d:
        return None
    d = d.strip().lower()
    if "://" in d:
        d = urlparse(d).netloc
    d = d.split("/")[0]
    return d[4:] if d.startswith("www.") else d


def url_matches_domain(url: str, domain: str) -> bool:
    host = (urlparse(url).netloc or "").lower().split(":")[0]
    return host == domain or host.endswith("." + domain)


def analyze(text: str, citations: list[str], brand: Entity, competitors: list[Entity]) -> dict:
    """Score one answer. Returns fields for Result."""
    positions: list[tuple[int, str]] = []
    b_idx = brand.first_index(text)
    if b_idx is not None:
        positions.append((b_idx, brand.name))
    found_comp = []
    for c in competitors:
        i = c.first_index(text)
        if i is not None:
            positions.append((i, c.name))
            found_comp.append(c.name)
    positions.sort()

    mentioned = b_idx is not None
    rank = next((n + 1 for n, (_, name) in enumerate(positions) if name == brand.name), None)

    all_urls = list(dict.fromkeys([*citations, *URL_RE.findall(text)]))
    domain = normalize_domain(brand.domain)
    cited = bool(domain) and any(url_matches_domain(u, domain) for u in all_urls)

    snippet = ""
    if mentioned:
        start = max(0, b_idx - 80)
        end = min(len(text), b_idx + 160)
        snippet = ("..." if start else "") + " ".join(text[start:end].split()) + ("..." if end < len(text) else "")

    return {
        "mentioned": mentioned,
        "rank": rank,
        "cited": cited,
        "competitors": found_comp,
        "snippet": snippet,
        "citations": all_urls,
        "score": score(mentioned, rank, cited),
    }


def score(mentioned: bool, rank: int | None, cited: bool) -> int:
    """0-100 for one answer: mention 50, position up to 30, citation 20."""
    if not mentioned:
        return 20 if cited else 0
    pos = {1: 30, 2: 20, 3: 10}.get(rank or 99, 5)
    return 50 + pos + (20 if cited else 0)


@dataclass
class Summary:
    total: int
    answered: int
    visibility_score: float
    mention_rate: float
    citation_rate: float
    avg_rank: float | None
    share_of_voice: dict[str, float]
    by_provider: dict[str, dict]
    by_prompt: dict[str, dict]


def summarize(results: list[Result], brand: Entity, competitors: list[Entity]) -> Summary:
    ok = [r for r in results if not r.error]

    def stats(rs: list[Result]) -> dict:
        if not rs:
            return {"answers": 0, "score": 0.0, "mention_rate": 0.0, "citation_rate": 0.0, "avg_rank": None}
        ranks = [r.rank for r in rs if r.rank]
        return {
            "answers": len(rs),
            "score": round(sum(r.score for r in rs) / len(rs), 1),
            "mention_rate": round(100 * sum(r.mentioned for r in rs) / len(rs), 1),
            "citation_rate": round(100 * sum(r.cited for r in rs) / len(rs), 1),
            "avg_rank": round(sum(ranks) / len(ranks), 2) if ranks else None,
        }

    overall = stats(ok)

    counts = {brand.name: sum(r.mentioned for r in ok)}
    for c in competitors:
        counts[c.name] = sum(c.name in r.competitors for r in ok)
    total_mentions = sum(counts.values())
    sov = {k: round(100 * v / total_mentions, 1) if total_mentions else 0.0 for k, v in counts.items()}

    providers = list(dict.fromkeys(r.provider for r in results))
    prompts = list(dict.fromkeys(r.prompt for r in results))
    return Summary(
        total=len(results),
        answered=len(ok),
        visibility_score=overall["score"],
        mention_rate=overall["mention_rate"],
        citation_rate=overall["citation_rate"],
        avg_rank=overall["avg_rank"],
        share_of_voice=dict(sorted(sov.items(), key=lambda kv: -kv[1])),
        by_provider={p: stats([r for r in ok if r.provider == p]) for p in providers},
        by_prompt={q: stats([r for r in ok if r.prompt == q]) for q in prompts},
    )
