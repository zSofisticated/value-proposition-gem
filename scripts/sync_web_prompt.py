#!/usr/bin/env python3
"""Copy the system prompt from value-proposition-builder-gem.md into web/index.html.

Run this after editing the prompt, so the web demo and the CLI stay identical:
    python scripts/sync_web_prompt.py
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from vp_builder import load_system_prompt  # noqa: E402

html_path = ROOT / "web" / "index.html"
html = html_path.read_text(encoding="utf-8")
new_line = "const SYSTEM_PROMPT = " + json.dumps(load_system_prompt(), ensure_ascii=False) + ";"
html, n = re.subn(r"^const SYSTEM_PROMPT = .*;$", lambda _: new_line, html, count=1, flags=re.M)
if n != 1:
    sys.exit("Could not find the 'const SYSTEM_PROMPT = ...;' line in web/index.html")
html_path.write_text(html, encoding="utf-8")
print("web/index.html updated with the current system prompt.")
