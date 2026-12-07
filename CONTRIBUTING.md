# Contributing

Thanks for helping! Bug reports, new AI engines and better scoring ideas are all welcome.

1. Fork the repo and create a branch.
2. Make your change. Keep the core free of required dependencies.
3. Run the tests: `python -m unittest discover -s tests -v`
4. Open a pull request describing what changed and why.

**Adding an AI engine:** if it has an OpenAI-compatible API, it already works through `"type": "openai"` with a `base_url`. Otherwise, add an `_ask_<name>` function in `ai_visibility/providers.py` that returns an `Answer`.
