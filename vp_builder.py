#!/usr/bin/env python3
"""
Value Proposition Builder — command-line version.

Three commands:

  calc   Calculate value chains from your own numbers. No AI, no API key.
         python vp_builder.py calc --numbers examples/sample-numbers.json

  build  One-shot: brief (+ optional numbers) in, full value proposition pack out.
         python vp_builder.py build --brief examples/sample-brief.md \
                                    --numbers examples/sample-numbers.json \
                                    --out my-value-props.md

  chat   Interactive session that walks you through the steps, one persona at a time.
         python vp_builder.py chat --brief examples/sample-brief.md

`build` and `chat` need:  pip install -r requirements.txt
                          export ANTHROPIC_API_KEY="your-key-here"

Author: Zsofia Raffa — https://zsofisticated.com  (MIT License)
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

import value_calc

HERE = Path(__file__).resolve().parent
PROMPT_FILE = HERE / "value-proposition-builder-gem.md"
DEFAULT_MODEL = os.environ.get("VP_BUILDER_MODEL", "claude-sonnet-5-5")

BUILD_INSTRUCTION = (
    "Work in one pass: do not ask questions. Use the brief below as the user's answers to "
    "Steps 1–5. Where an answer is missing, do not guess — add it to 'Proof Gaps & Discovery "
    "Questions' and use [ADD: ...] placeholders. Produce the full OUTPUT FORMAT."
)


# ─── prompt helpers ──────────────────────────────────────────────────────────

def load_system_prompt(path: Path = PROMPT_FILE) -> str:
    """Return the text inside the code block under '## System Prompt'."""
    text = path.read_text(encoding="utf-8")
    section = text.split("## System Prompt", 1)[-1]
    match = re.search(r"```[^\n]*\n(.*?)\n```", section, re.DOTALL)
    if not match:
        raise ValueError(f"No system prompt code block found in {path}")
    return match.group(1).strip()


def build_user_message(brief: str, calc_block: str | None, one_shot: bool) -> str:
    parts = []
    if one_shot:
        parts.append(BUILD_INSTRUCTION)
    parts.append(f"BRIEF:\n\"\"\"\n{brief.strip()}\n\"\"\"")
    if calc_block:
        parts.append(calc_block)
    return "\n\n".join(parts)


# ─── API ─────────────────────────────────────────────────────────────────────

def _client():
    try:
        import anthropic
    except ImportError:
        sys.exit("Missing dependency. Run: pip install -r requirements.txt")
    if not os.environ.get("ANTHROPIC_API_KEY"):
        sys.exit('Set your API key first: export ANTHROPIC_API_KEY="your-key-here"\n'
                 "(The 'calc' command works without a key.)")
    return anthropic.Anthropic()


def ask(client, system: str, messages: list[dict], model: str, max_tokens: int = 8000) -> str:
    chunks = []
    with client.messages.stream(model=model, max_tokens=max_tokens, system=system,
                                messages=messages) as stream:
        for text in stream.text_stream:
            print(text, end="", flush=True)
            chunks.append(text)
    print()
    return "".join(chunks)


# ─── commands ────────────────────────────────────────────────────────────────

def _load_numbers(path: str | None) -> value_calc.CalculationReport | None:
    if not path:
        return None
    try:
        return value_calc.load(path)
    except (ValueError, value_calc.FormulaError) as exc:
        sys.exit(f"Problem in {path}: {exc}")


def cmd_calc(args) -> None:
    report = _load_numbers(args.numbers)
    md = report.to_markdown()
    print(md)
    if args.out:
        Path(args.out).write_text(md, encoding="utf-8")
        print(f"\nSaved to {args.out}", file=sys.stderr)


def cmd_build(args) -> None:
    brief = Path(args.brief).read_text(encoding="utf-8")
    report = _load_numbers(args.numbers)
    client = _client()
    message = build_user_message(brief, report.to_prompt_block() if report else None, one_shot=True)
    result = ask(client, load_system_prompt(), [{"role": "user", "content": message}], args.model)
    if report:
        result = result.rstrip() + "\n\n---\n\n" + report.to_markdown()
    if args.out:
        Path(args.out).write_text(result, encoding="utf-8")
        print(f"\nSaved to {args.out}", file=sys.stderr)


def cmd_chat(args) -> None:
    client = _client()
    system = load_system_prompt()
    report = _load_numbers(args.numbers)
    messages: list[dict] = []
    transcript: list[str] = []

    if args.brief:
        first = build_user_message(Path(args.brief).read_text(encoding="utf-8"),
                                   report.to_prompt_block() if report else None, one_shot=False)
    else:
        first = "Let's build value propositions. Start with Step 1."
        if report:
            first += "\n\n" + report.to_prompt_block()

    print("Value Proposition Builder — type your answers. Commands: /save FILE, /quit\n")
    user_text = first
    while True:
        messages.append({"role": "user", "content": user_text})
        transcript.append(f"**You:** {user_text}\n")
        print("─" * 60)
        reply = ask(client, system, messages, args.model)
        messages.append({"role": "assistant", "content": reply})
        transcript.append(f"**Builder:**\n\n{reply}\n")
        print("─" * 60)
        try:
            user_text = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        while user_text.startswith("/save"):
            path = user_text[5:].strip() or "value-proposition-session.md"
            Path(path).write_text("\n".join(transcript), encoding="utf-8")
            print(f"Saved to {path}")
            user_text = input("\nYou: ").strip()
        if user_text in ("/quit", "/exit", "/q"):
            break
        if not user_text:
            user_text = "Continue."


# ─── entry point ─────────────────────────────────────────────────────────────

def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description="Build persona and partner value propositions.")
    sub = p.add_subparsers(dest="command", required=True)

    c = sub.add_parser("calc", help="Calculate value chains from your numbers (no AI, no key)")
    c.add_argument("--numbers", "-n", required=True, help="JSON file with value chains")
    c.add_argument("--out", "-o", help="Save the result as Markdown")
    c.set_defaults(func=cmd_calc)

    b = sub.add_parser("build", help="One-shot: brief in, full value proposition pack out")
    b.add_argument("--brief", "-b", required=True, help="Markdown/text brief")
    b.add_argument("--numbers", "-n", help="JSON file with value chains (optional)")
    b.add_argument("--out", "-o", help="Save the result as Markdown")
    b.add_argument("--model", "-m", default=DEFAULT_MODEL, help=f"Claude model (default {DEFAULT_MODEL})")
    b.set_defaults(func=cmd_build)

    ch = sub.add_parser("chat", help="Interactive, step by step")
    ch.add_argument("--brief", "-b", help="Start from a brief (optional)")
    ch.add_argument("--numbers", "-n", help="JSON file with value chains (optional)")
    ch.add_argument("--model", "-m", default=DEFAULT_MODEL, help=f"Claude model (default {DEFAULT_MODEL})")
    ch.set_defaults(func=cmd_chat)

    args = p.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
