"""Save API keys once, so every terminal window can use them.

Keys are stored in ~/.config/ai-visibility/keys.env, readable only by you.
Environment variables you set yourself always win over the saved file.
"""

from __future__ import annotations

import getpass
import os
from pathlib import Path

KEYS = [
    ("GEMINI_API_KEY", "Gemini (free key: aistudio.google.com)"),
    ("OPENAI_API_KEY", "ChatGPT / OpenAI (platform.openai.com)"),
    ("PERPLEXITY_API_KEY", "Perplexity"),
    ("ANTHROPIC_API_KEY", "Claude / Anthropic (console.anthropic.com)"),
]


def keys_file() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "ai-visibility" / "keys.env"


def read_saved() -> dict[str, str]:
    path = keys_file()
    if not path.exists():
        return {}
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        out[k.strip()] = clean(v)
    return out


def load_saved_keys() -> None:
    """Put saved keys into the environment, without overriding ones already set."""
    for k, v in read_saved().items():
        if v and not os.environ.get(k):
            os.environ[k] = v


def clean(value: str) -> str:
    v = value.strip().strip('"').strip("'").strip()
    if v.startswith("export "):
        v = v.split("=", 1)[-1].strip()
    return v


def write_saved(values: dict[str, str]) -> Path:
    path = keys_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = ["# API keys for ai-visibility. Keep this file private."]
    lines += [f"{k}={v}" for k, v in values.items() if v]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    os.chmod(path, 0o600)
    return path


def mask(v: str) -> str:
    return v[:4] + "…" + v[-2:] if len(v) > 8 else "set"


def cmd_setup(args) -> int:
    saved = read_saved()
    print("Paste each API key and press Enter. Press Enter alone to skip.")
    print("What you paste stays hidden on screen.\n")
    for env, label in KEYS:
        current = saved.get(env)
        hint = f" [saved: {mask(current)}, Enter keeps it]" if current else ""
        try:
            value = clean(getpass.getpass(f"  {label}{hint}: "))
        except (EOFError, KeyboardInterrupt):
            print("\nCancelled, nothing changed.")
            return 1
        if value:
            if " " in value or len(value) < 20:
                print("    That doesn't look like a key (too short or has spaces), skipped.")
                continue
            saved[env] = value
            print(f"    Saved {mask(value)}")
    if not any(saved.values()):
        print("\nNo keys saved. You can still try: ai-visibility check ... --demo")
        return 1
    path = write_saved(saved)
    print(f"\nKeys saved to {path} (only you can read it).")
    print("They now work in every terminal window. Run `ai-visibility setup` again to change them.")
    return 0
