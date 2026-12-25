<div align="center">

# AI Visibility Checker

**Find out if ChatGPT, Claude, Gemini and Perplexity recommend your brand, and where you rank against competitors.**

Free, open-source, and runs on your own API keys. No sign-up. By [The Review Makers](https://thereviewmakers.com/).

**Not a developer? [Use the free online AI Visibility Checker →](https://thereviewmakers.com/ai-visibility-checker/)**

[![CI](https://github.com/thereviewmakers/ai-visibility-checker/actions/workflows/ci.yml/badge.svg)](https://github.com/thereviewmakers/ai-visibility-checker/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](https://github.com/thereviewmakers/ai-visibility-checker/blob/main/LICENSE)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)
![Zero dependencies](https://img.shields.io/badge/dependencies-0-brightgreen)

[Online version](https://thereviewmakers.com/ai-visibility-checker/) · [Quick start](#quick-start) · [How scoring works](#how-scoring-works) · [Use in CI](#run-it-automatically-with-github-actions) · [FAQ](#faq) · [About](#about)

<a href="https://www.youtube.com/watch?v=udYElQu6gj0" title="Watch the 90-second video">
  <img src="https://img.youtube.com/vi/udYElQu6gj0/maxresdefault.jpg" alt="Video: Does ChatGPT recommend your business? Free AI Visibility Checker" width="720">
</a>

▶️ **[Watch the 90-second video](https://www.youtube.com/watch?v=udYElQu6gj0)**

</div>

---

More people now ask an AI assistant instead of Google: *"What's the best CRM for a small team?"* If the AI doesn't name you, you don't exist for that buyer.

**AI Visibility Checker** asks the major AI engines the questions your customers ask, then tells you:

- **Are you mentioned?** In what % of answers, per engine
- **Where do you rank?** 1st, 2nd or 5th among the brands named
- **Is your website cited** as a source?
- **Share of voice** against your competitors
- **Which questions you're missing from**, so you know what content to write next

```text
  AI visibility for: YourBrand
  32/32 answers collected

  Visibility score  █████████░░░░░░░░░░░  45.6 / 100
  Mentioned in      ███████████░░░░░░░░░  56.2 %
  Site cited in     █████░░░░░░░░░░░░░░░  25.0 %
  Average position  #1.78

  By AI engine
    ChatGPT     score  57.5  mentioned  75.0%  cited  25.0%  pos #2
    Claude      score  60.0  mentioned  75.0%  cited  25.0%  pos #1.67
    Gemini      score  40.0  mentioned  50.0%  cited  25.0%  pos #2
    Perplexity  score  25.0  mentioned  25.0%  cited  25.0%  pos #1

  Share of voice
    CompetitorOne            ██████░░░░░░░░░  36.7%
    CompetitorTwo            █████░░░░░░░░░░  33.3%
    YourBrand                ████░░░░░░░░░░░  30.0%
```

## New in 0.2: questions written for you, and "Why not me?"

```bash
ai-visibility check --url yourbrand.com
```

1. **Questions written for you.** It reads your website, works out what you do and where, names likely competitors, and writes the questions real customers ask AI. Or save them to a file first and edit: `ai-visibility suggest yourbrand.com`
2. **"Why not me?"** For every answer that skipped you, it shows which brands the AI recommended instead, which websites it relied on (review sites, directories, articles), and a short to-do list: pages to publish, listings to claim, comparisons to write.

```text
  Why not you? (not mentioned in 6 of 6 answers)
    AI recommended instead: Reputation.com (4), Podium (4), BirdEye (3)

  What to do next
    1. Publish a clear page that answers "What is the best reputation management service for local businesses?" ...
    2. AI recommended Reputation.com instead in 4 answers: publish an honest "You vs Reputation.com" page ...
```

## Free check: can AI crawlers read your site?

```bash
ai-visibility crawlers yourbrand.com
```

No API key needed. It reads your public `robots.txt` and shows whether the crawlers behind ChatGPT, Claude, Perplexity and Google may open your homepage, and what each one is used for. It also looks for `llms.txt`, which is optional. It can't see firewall or CDN rules, which can block bots separately.

### Run it as a GitHub Action

```yaml
- uses: thereviewmakers/ai-visibility-checker@v0.3.0
  with:
    site: yourbrand.com
    strict: "true"   # optional: fail the job if an AI crawler is blocked
```

## Use it in your own Python code

```python
from ai_visibility.crawlers import audit, is_allowed

result = audit("yourbrand.com")
blocked = [b["bot"] for b in result["bots"] if b["allowed"] is False]
print(blocked)

# Test a robots.txt before you publish it
print(is_allowed("User-agent: GPTBot\nDisallow: /", "GPTBot"))  # False
```

`allowed` is `True`, `False`, or `None` when the site's `robots.txt` could not be read.

## Features

- **4 AI engines out of the box:** ChatGPT (OpenAI), Claude (Anthropic), Gemini (Google, with Google Search grounding) and Perplexity (with sources)
- **Any OpenAI-compatible API:** OpenRouter, Groq, Together, a local Ollama model, or a self-hosted gateway
- **Zero required dependencies:** pure Python standard library. Claude support uses the official SDK as an optional extra.
- **Reports in Markdown, JSON and CSV:** share with your team or load into a spreadsheet
- **Repeat runs** (`--runs 3`), because AI answers vary from one ask to the next
- **CI-ready:** `--min-score` fails the build when visibility drops
- **Demo mode:** try it in 10 seconds with no API keys

## Quick start

> Prefer not to install anything? Run a check in your browser with the **[free online version](https://thereviewmakers.com/ai-visibility-checker/)**.

```bash
pip install "ai-visibility-checker[anthropic]"
```

On a Mac, `pip` often isn't available or is blocked. Use [pipx](https://pipx.pypa.io) instead:

```bash
brew install pipx && pipx ensurepath
pipx install "ai-visibility-checker[anthropic]"
```

**1. Try it with no API keys:**

```bash
ai-visibility init
ai-visibility check --config visibility.json --demo
```

**2. Add your keys.** The easiest way is to save them once. They stay hidden while you paste, and then work in every terminal window:

```bash
ai-visibility setup
```

Or set them as environment variables. Engines without a key are skipped.

```bash
export OPENAI_API_KEY=...        # ChatGPT
export ANTHROPIC_API_KEY=...     # Claude (or run `ant auth login`)
export GEMINI_API_KEY=...        # Gemini (free key at aistudio.google.com)
export PERPLEXITY_API_KEY=...    # Perplexity
```

**3. Edit `visibility.json`** with your brand, competitors and the questions your customers ask. Then run:

```bash
ai-visibility check --config visibility.json --runs 3 --md report.md
```

Or skip the config file for a one-off check:

```bash
ai-visibility check --brand "YourBrand" --domain yourbrand.com \
  --competitor CompetitorOne --competitor CompetitorTwo \
  --prompt "What are the best tools for <your category>?"
```

## Configuration

```json
{
  "brand": { "name": "YourBrand", "aliases": ["Your Brand"], "domain": "yourbrand.com" },
  "competitors": [
    { "name": "CompetitorOne", "domain": "competitorone.com" },
    "CompetitorTwo"
  ],
  "prompts": [
    "What are the best tools for <your category>?",
    "What is a good alternative to CompetitorOne?"
  ],
  "providers": [
    { "name": "ChatGPT",    "type": "openai",    "model": "gpt-4.1-mini" },
    { "name": "Claude",     "type": "anthropic", "model": "claude-opus-5-5" },
    { "name": "Gemini",     "type": "gemini",    "model": "gemini-flash-latest", "web_search": true },
    { "name": "Perplexity", "type": "openai",    "model": "sonar",
      "base_url": "https://api.perplexity.ai", "api_key_env": "PERPLEXITY_API_KEY" }
  ]
}
```

| Field | What it does |
|---|---|
| `brand.name` / `aliases` | Names that count as a mention (case-insensitive, whole words only) |
| `brand.domain` | Your site; a link or source on this domain counts as a citation |
| `competitors` | Brands to compare against, for rank and share of voice |
| `prompts` | The questions to ask. Write them the way real customers would. |
| `providers` | Which engines and models to use. Change `model` to whatever you want to test. |

### Add any OpenAI-compatible engine

```json
{ "name": "Llama via OpenRouter", "type": "openai", "model": "meta-llama/llama-3.3-70b-instruct",
  "base_url": "https://openrouter.ai/api/v1", "api_key_env": "OPENROUTER_API_KEY" }
```

```json
{ "name": "Local Ollama", "type": "openai", "model": "llama3.1", "base_url": "http://localhost:11434/v1" }
```

## How scoring works

Each answer gets a score from 0 to 100:

| Signal | Points |
|---|---|
| Your brand is mentioned | 50 |
| Position among tracked brands: 1st / 2nd / 3rd / lower | +30 / +20 / +10 / +5 |
| Your domain is cited as a source or link | +20 |
| Not mentioned, but your site is cited | 20 |

The **visibility score** is the average across all answers. **Share of voice** is your mentions divided by all tracked brand mentions.

> API answers can differ from what people see in the ChatGPT or Gemini apps, which add their own search and personalization. Treat the score as a trend to track over time, not an exact replica of one user's screen.

## All options

```text
ai-visibility crawlers SITE [--json] [--strict]
ai-visibility suggest URL [-o FILE] [--count N] [--city CITY] [--category WHAT]
ai-visibility check [-c CONFIG] [--url URL] [--brand NAME] [--domain DOMAIN]
                    [--competitor NAME ...] [--prompt TEXT ...] [--only ENGINE ...]
                    [--runs N] [--concurrency N] [--demo]
                    [--markdown FILE] [--json FILE] [--csv FILE] [--min-score N]
```

## Run it automatically with GitHub Actions

Track your AI visibility every week and get a report as a build artifact:

```yaml
name: AI visibility
on:
  schedule: [{ cron: "0 8 * * 1" }]   # every Monday
  workflow_dispatch:

jobs:
  check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v5
      - uses: actions/setup-python@v6
        with: { python-version: "3.12" }
      - run: pip install "ai-visibility-checker[anthropic]"
      - run: ai-visibility check -c visibility.json --runs 3 --md report.md --min-score 40
        env:
          OPENAI_API_KEY: ${{ secrets.OPENAI_API_KEY }}
          ANTHROPIC_API_KEY: ${{ secrets.ANTHROPIC_API_KEY }}
          GEMINI_API_KEY: ${{ secrets.GEMINI_API_KEY }}
          PERPLEXITY_API_KEY: ${{ secrets.PERPLEXITY_API_KEY }}
      - uses: actions/upload-artifact@v4
        if: always()
        with: { name: ai-visibility-report, path: report.md }
```

## FAQ

**What is AI visibility / GEO?**
Generative Engine Optimization (GEO), also called AI SEO or LLM SEO, is the work of getting your brand mentioned and cited in AI-generated answers. You can't improve it without measuring it, and this tool measures it.

**How much does a check cost?**
You pay each AI provider for the tokens used. A run of 10 prompts across 4 engines is usually a few cents with small models. Gemini has a free tier.

**Do I need all four API keys?**
No. Engines without a key are skipped.

**How do I get mentioned more?**
Look at the "prompts where you were never mentioned" list in your report. Publish clear pages that answer those questions, get listed in comparison articles and directories the AI engines cite, and keep your brand name consistent everywhere.

**Is my data sent anywhere else?**
No. Your prompts go only to the AI providers you configure, using your own keys. No telemetry.

## About

AI Visibility Checker is built and maintained by **[The Review Makers](https://thereviewmakers.com/)**. We help businesses build trust, improve their online reputation, manage reviews and boost their digital visibility, including in AI search.

Want help getting your brand recommended by AI assistants? **[Try the free online checker →](https://thereviewmakers.com/ai-visibility-checker/)** · **[Visit The Review Makers →](https://thereviewmakers.com/)**

## Roadmap

- [ ] Sentiment of each mention (positive / neutral / negative)
- [x] Auto-generate prompts from your website
- [x] "Why not me?" insights and to-do list
- [ ] HTML report with charts
- [x] Publish to PyPI

Ideas and pull requests are welcome. See [CONTRIBUTING.md](https://github.com/thereviewmakers/ai-visibility-checker/blob/main/CONTRIBUTING.md).

## Development

```bash
git clone https://github.com/thereviewmakers/ai-visibility-checker
cd ai-visibility-checker
python -m unittest discover -s tests -v
python -m ai_visibility.cli check -c examples/visibility.example.json --demo
```

## License

[MIT](https://github.com/thereviewmakers/ai-visibility-checker/blob/main/LICENSE). Free for personal and commercial use.

If this tool helped you, please **star the repo**. It helps others find it.
