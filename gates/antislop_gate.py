#!/usr/bin/env python3
"""Gate 4: Anti-slop defense.

Detects AI-generic gradients, raw emoji controls, untokenized hex colors in
component CSS, and placeholder lorem text in authored surfaces.
Exit 0 = pass, 1 = violations, 2 = environment error.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _core.common import ROOT, Result, emit, fail_environment, iter_text_files, rel

AI_GRADIENT = re.compile(r"linear-gradient\([^)]*(?:6366f1|8b5cf6|a855f7|ec4899|4f46e5|7c3aed)", re.I)
EMOJI = re.compile(r"[\U0001F300-\U0001FAFF☀-➿]")
RAW_HEX = re.compile(r"#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})\b")
LOREM = re.compile(r"lorem ipsum", re.I)
FONT_STACK_GENERIC = re.compile(r"font-family\s*:\s*(?:Arial|Inter)\s*;", re.I)


def run(targets: list[str]) -> Result:
    result = Result("anti-slop")
    seen_hex = 0
    for path in iter_text_files(targets):
        text = path.read_text(encoding="utf-8", errors="replace")
        # Token source files are the only place raw hex is permitted.
        token_source = (
            rel(path).startswith("design_system/systems/")
            or rel(path).startswith("design_system/generated/")
            or rel(path).startswith("core/tokens/")
        )
        for lineno, line in enumerate(text.splitlines(), 1):
            if AI_GRADIENT.search(line):
                result.add(rel(path), lineno, "AI-generic indigo/purple gradient", "antislop/gradient")
            if EMOJI.search(line) and path.suffix in {".html", ".css", ".js"}:
                result.add(rel(path), lineno, "raw emoji used as UI control", "antislop/emoji")
            if LOREM.search(line):
                result.add(rel(path), lineno, "placeholder lorem ipsum text", "antislop/placeholder")
            if FONT_STACK_GENERIC.search(line):
                result.add(rel(path), lineno, "generic font stack; use design-system token", "antislop/font")
            if not token_source and RAW_HEX.search(line):
                seen_hex += 1
                result.add(rel(path), lineno, "hardcoded hex color outside token source", "antislop/hardcoded-color")
    result.metrics = {"hardcoded_hex_outside_tokens": seen_hex}
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("targets", nargs="*", default=["design_system", "examples/golden-showcase"])
    args = parser.parse_args()
    try:
        return emit(run(args.targets))
    except (OSError, UnicodeError, FileNotFoundError) as exc:
        return fail_environment(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
