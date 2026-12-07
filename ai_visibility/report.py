"""Write results to the terminal, Markdown, JSON and CSV."""

from __future__ import annotations

import csv
import json
from dataclasses import asdict
from datetime import datetime, timezone

from .analyze import Result, Summary
from .insights import Insights

# Change these two lines to your own repo and site before publishing.
REPO_URL = "https://github.com/thereviewmakers/ai-visibility-checker"
SITE_URL = "https://thereviewmakers.com/ai-visibility-checker/"


def _bar(pct: float, width: int = 20) -> str:
    filled = round(width * pct / 100)
    return "█" * filled + "░" * (width - filled)


def _rank(r: float | None) -> str:
    return "-" if r is None else f"#{r:g}"


def terminal(brand: str, s: Summary, results: list[Result], ins: Insights | None = None) -> str:
    out = []
    out.append("")
    out.append(f"  AI visibility for: {brand}")
    out.append(f"  {s.answered}/{s.total} answers collected")
    out.append("")
    if s.answered == 0:
        out.append("  No answers were collected, so there is no score yet. See the errors below.")
        out.append("")
        for r in {(r.provider, r.error) for r in results if r.error}:
            out.append(f"    - {r[0]}: {r[1]}")
        out.append("")
        return "\n".join(out)
    out.append(f"  Visibility score  {_bar(s.visibility_score)} {s.visibility_score:5.1f} / 100")
    out.append(f"  Mentioned in      {_bar(s.mention_rate)} {s.mention_rate:5.1f} %")
    out.append(f"  Site cited in     {_bar(s.citation_rate)} {s.citation_rate:5.1f} %")
    out.append(f"  Average position  {_rank(s.avg_rank)}")
    out.append("")
    out.append("  By AI engine")
    w = max([len(p) for p in s.by_provider] + [6])
    for p, st in s.by_provider.items():
        out.append(f"    {p:<{w}}  score {st['score']:5.1f}  mentioned {st['mention_rate']:5.1f}%  cited {st['citation_rate']:5.1f}%  pos {_rank(st['avg_rank'])}")
    out.append("")
    out.append("  Share of voice")
    for name, pct in s.share_of_voice.items():
        out.append(f"    {name[:24]:<24} {_bar(pct, 15)} {pct:5.1f}%")
    missing = [q for q, st in s.by_prompt.items() if st["answers"] and st["mention_rate"] == 0]
    if missing:
        out.append("")
        out.append("  Prompts where you were never mentioned (content opportunities):")
        for q in missing:
            out.append(f"    - {q}")
    if ins and ins.missed:
        out.append("")
        out.append(f"  Why not you? (not mentioned in {ins.missed} of {ins.answered} answers)")
        if ins.instead:
            out.append("    AI recommended instead: " + ", ".join(f"{n} ({c})" for n, c in ins.instead[:5]))
        if ins.sources:
            out.append("    Websites AI relied on:  " + ", ".join(f"{d} ({c})" for d, c in ins.sources[:5]))
        out.append("")
        out.append("  What to do next")
        for i, a in enumerate(ins.actions, 1):
            out.append(f"    {i}. {a}")
    errors = [r for r in results if r.error]
    if errors:
        out.append("")
        out.append(f"  {len(errors)} request(s) failed:")
        for r in {(r.provider, r.error) for r in errors}:
            out.append(f"    - {r[0]}: {r[1]}")
    out.append("")
    return "\n".join(out)


def markdown(brand: str, s: Summary, results: list[Result], ins: Insights | None = None) -> str:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    md = [f"# AI visibility report: {brand}", "", f"_Generated {now}. {s.answered} of {s.total} answers collected._", ""]
    md += [
        "| Metric | Value |",
        "|---|---|",
        f"| Visibility score | **{s.visibility_score} / 100** |",
        f"| Mentioned in | {s.mention_rate}% of answers |",
        f"| Your site cited in | {s.citation_rate}% of answers |",
        f"| Average position | {_rank(s.avg_rank)} |",
        "",
        "## By AI engine",
        "",
        "| Engine | Score | Mentioned | Cited | Avg position |",
        "|---|---|---|---|---|",
    ]
    for p, st in s.by_provider.items():
        md.append(f"| {p} | {st['score']} | {st['mention_rate']}% | {st['citation_rate']}% | {_rank(st['avg_rank'])} |")
    md += ["", "## Share of voice", "", "| Brand | Share |", "|---|---|"]
    for name, pct in s.share_of_voice.items():
        md.append(f"| {name} | {pct}% |")
    md += ["", "## By prompt", "", "| Prompt | Score | Mentioned | Avg position |", "|---|---|---|---|"]
    for q, st in s.by_prompt.items():
        md.append(f"| {q} | {st['score']} | {st['mention_rate']}% | {_rank(st['avg_rank'])} |")
    if ins and ins.missed:
        md += ["", "## Why not you?", "", f"Not mentioned in **{ins.missed} of {ins.answered}** answers.", ""]
        if ins.instead:
            md += ["**AI recommended instead**", "", "| Brand | Answers |", "|---|---|"]
            md += [f"| {n} | {c} |" for n, c in ins.instead]
            md.append("")
        if ins.sources:
            md += ["**Websites AI relied on**", "", "| Website | Answers |", "|---|---|"]
            md += [f"| {d} | {c} |" for d, c in ins.sources]
            md.append("")
        md += ["### What to do next", ""] + [f"{i}. {a}" for i, a in enumerate(ins.actions, 1)]
    md += ["", "## Answers", ""]
    for r in results:
        status = "error" if r.error else ("mentioned" if r.mentioned else "not mentioned")
        md.append(f"<details><summary><b>{r.provider}</b> · run {r.run} · {r.prompt} · {status}</summary>\n")
        if r.error:
            md.append(f"Error: {r.error}\n")
        else:
            if r.competitors:
                md.append(f"Competitors named: {', '.join(r.competitors)}\n")
            md.append("```text\n" + r.answer.strip()[:4000] + "\n```\n")
            if r.citations:
                md.append("Sources: " + ", ".join(r.citations[:10]) + "\n")
        md.append("</details>\n")
    md += ["---", f"Generated with [AI Visibility Checker]({REPO_URL}). Check any brand free online at [thereviewmakers.com/ai-visibility-checker]({SITE_URL}).", ""]
    return "\n".join(md)


def to_json(brand: str, s: Summary, results: list[Result], ins: Insights | None = None) -> str:
    return json.dumps({"brand": brand, "summary": asdict(s), "insights": asdict(ins) if ins else None,
                       "results": [asdict(r) for r in results]}, indent=2)


def to_csv(path: str, results: list[Result]) -> None:
    cols = ["provider", "model", "prompt", "run", "mentioned", "rank", "cited", "score", "competitors", "error", "snippet"]
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for r in results:
            d = asdict(r)
            d["competitors"] = "; ".join(r.competitors)
            w.writerow([d[c] for c in cols])
