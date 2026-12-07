"""Command line interface: `ai-visibility init` and `ai-visibility check`."""

from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from . import __version__, report
from .analyze import Entity, Result, analyze, summarize
from .keys import cmd_setup, load_saved_keys
from .providers import Provider, ProviderError, set_demo_names

DEFAULT_PROVIDERS = [
    {"name": "ChatGPT", "type": "openai", "model": "gpt-4.1-mini"},
    {"name": "Claude", "type": "anthropic", "model": "claude-opus-5-5"},
    {"name": "Gemini", "type": "gemini", "model": "gemini-flash-latest", "web_search": True},
    {"name": "Perplexity", "type": "openai", "model": "sonar",
     "base_url": "https://api.perplexity.ai", "api_key_env": "PERPLEXITY_API_KEY"},
]

STARTER_CONFIG = {
    "brand": {"name": "YourBrand", "aliases": ["Your Brand"], "domain": "yourbrand.com"},
    "competitors": [
        {"name": "CompetitorOne", "domain": "competitorone.com"},
        {"name": "CompetitorTwo"},
    ],
    "prompts": [
        "What are the best tools for <your category>?",
        "What is a good alternative to CompetitorOne?",
        "Which <your category> tool is best for small businesses?",
    ],
    "providers": DEFAULT_PROVIDERS,
}


def _entity(x) -> Entity:
    if isinstance(x, str):
        return Entity(name=x)
    return Entity(name=x["name"], aliases=x.get("aliases", []), domain=x.get("domain"))


def load_config(args) -> dict:
    cfg: dict = {}
    if args.config:
        path = Path(args.config)
        if not path.exists():
            sys.exit(f"Config file not found: {path}. Create one with: ai-visibility init")
        cfg = json.loads(path.read_text(encoding="utf-8"))
    if args.brand:
        cfg["brand"] = {"name": args.brand, "aliases": cfg.get("brand", {}).get("aliases", []), "domain": args.domain}
    elif args.domain and "brand" in cfg:
        cfg["brand"]["domain"] = args.domain
    if args.competitor:
        cfg["competitors"] = args.competitor
    if args.prompt:
        cfg["prompts"] = args.prompt
    cfg.setdefault("competitors", [])
    cfg.setdefault("providers", DEFAULT_PROVIDERS)
    if "brand" not in cfg or not cfg.get("prompts"):
        sys.exit("Need a brand and at least one prompt. Use --config, or --brand and --prompt. Try: ai-visibility init")
    return cfg


def cmd_init(args) -> int:
    path = Path(args.output)
    if path.exists() and not args.force:
        print(f"{path} already exists (use --force to overwrite).")
        return 1
    path.write_text(json.dumps(STARTER_CONFIG, indent=2) + "\n", encoding="utf-8")
    print(f"Created {path}. Edit your brand, competitors and prompts, then run:")
    print(f"  ai-visibility check --config {path}")
    return 0


def cmd_check(args) -> int:
    load_saved_keys()
    cfg = load_config(args)
    brand = _entity(cfg["brand"])
    competitors = [_entity(c) for c in cfg["competitors"]]
    prompts: list[str] = cfg["prompts"]

    if args.demo:
        set_demo_names(brand.name, [c.name for c in competitors])
        providers = [Provider(name=n, type="demo", model="demo") for n in ("ChatGPT", "Claude", "Gemini", "Perplexity")]
    else:
        providers = [Provider(**p) for p in cfg["providers"]]
        if args.only:
            wanted = {o.lower() for o in args.only}
            providers = [p for p in providers if p.name.lower() in wanted]
        ready = []
        for p in providers:
            why = p.missing_credentials()
            if why:
                print(f"  skipping {p.name}: {why}", file=sys.stderr)
            else:
                ready.append(p)
        providers = ready
        if not providers:
            print("No AI engines are set up. Run `ai-visibility setup` to save an API key, or try --demo.", file=sys.stderr)
            return 2

    jobs = [(p, q, run) for run in range(1, args.runs + 1) for q in prompts for p in providers]
    print(f"  Asking {len(providers)} AI engine(s) {len(prompts)} prompt(s) x {args.runs} run(s) = {len(jobs)} questions...", file=sys.stderr)

    def work(job) -> Result:
        p, q, run = job
        r = Result(provider=p.name, model=p.model, prompt=q, run=run)
        try:
            ans = p.ask(q)
            r.model = ans.model or p.model
            r.answer = ans.text
            for k, v in analyze(ans.text, ans.citations, brand, competitors).items():
                setattr(r, k, v)
        except ProviderError as e:
            r.error = str(e)
        return r

    results: list[Result] = []
    with ThreadPoolExecutor(max_workers=max(1, args.concurrency)) as pool:
        futures = [pool.submit(work, j) for j in jobs]
        for i, f in enumerate(as_completed(futures), 1):
            results.append(f.result())
            print(f"\r  {i}/{len(jobs)} done", end="", file=sys.stderr, flush=True)
    print("", file=sys.stderr)

    key = {(p.name, q, run): n for n, (p, q, run) in enumerate(jobs)}
    results.sort(key=lambda r: key.get((r.provider, r.prompt, r.run), 0))

    summary = summarize(results, brand, competitors)
    print(report.terminal(brand.name, summary, results))

    if args.markdown:
        Path(args.markdown).write_text(report.markdown(brand.name, summary, results), encoding="utf-8")
        print(f"  Markdown report saved to {args.markdown}")
    if args.json:
        Path(args.json).write_text(report.to_json(brand.name, summary, results), encoding="utf-8")
        print(f"  JSON saved to {args.json}")
    if args.csv:
        report.to_csv(args.csv, results)
        print(f"  CSV saved to {args.csv}")

    if summary.answered == 0:
        return 2
    if args.min_score is not None and summary.visibility_score < args.min_score:
        print(f"  Visibility score {summary.visibility_score} is below --min-score {args.min_score}", file=sys.stderr)
        return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="ai-visibility",
        description="Check whether ChatGPT, Claude, Gemini and Perplexity mention your brand.",
    )
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("setup", help="save your API keys once (hidden input)")
    s.set_defaults(func=cmd_setup)

    i = sub.add_parser("init", help="create a starter config file")
    i.add_argument("-o", "--output", default="visibility.json")
    i.add_argument("--force", action="store_true")
    i.set_defaults(func=cmd_init)

    c = sub.add_parser("check", help="ask the AI engines and score your visibility")
    c.add_argument("-c", "--config", help="path to a config JSON file")
    c.add_argument("--brand", help="brand name (overrides config)")
    c.add_argument("--domain", help="your website domain, e.g. yourbrand.com")
    c.add_argument("--competitor", action="append", help="competitor name (repeatable)")
    c.add_argument("--prompt", action="append", help="question to ask (repeatable)")
    c.add_argument("--only", action="append", help="only use this engine by name (repeatable)")
    c.add_argument("--runs", type=int, default=1, help="ask each question N times (answers vary)")
    c.add_argument("--concurrency", type=int, default=4)
    c.add_argument("--demo", action="store_true", help="use fake answers, no API keys needed")
    c.add_argument("--markdown", "--md", help="save a Markdown report")
    c.add_argument("--json", help="save raw results as JSON")
    c.add_argument("--csv", help="save results as CSV")
    c.add_argument("--min-score", type=float, help="exit with code 1 if the score is lower (for CI)")
    c.set_defaults(func=cmd_check)

    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
