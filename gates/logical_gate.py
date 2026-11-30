#!/usr/bin/env python3
"""Gate 2: Directional neutrality gate.

Bans physical CSS directional properties in authored design-system CSS and
generated CSS. Allows them only in declarations whose property begins with
`--` (custom properties) and in SVG viewBox / tabular data attributes.
Exit 0 = pass, 1 = violations, 2 = environment error.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _core.common import ROOT, Result, emit, fail_environment, iter_text_files, rel

# Physical directional CSS properties and value keywords.
BANNED_PROPS = re.compile(
    r"(?:^|[;{]\s*)"
    r"(margin-(?:left|right)|padding-(?:left|right)|border-(?:left|right)(?:-[\w-]+)?|"
    r"inset-(?:left|right)|(?:left|right)\s*:|float\s*:|text-align\s*:\s*(?:left|right)|"
    r"border-top-left-radius|border-top-right-radius|border-bottom-left-radius|border-bottom-right-radius|"
    r"transform-origin\s*:\s*(?:left|right)|background-position\s*:\s*(?:left|right))"
)
COMMENT_OR_STRING = re.compile(r"/\*.*?\*/|'(?:\\.|[^'])*'|\"(?:\\.|[^\"])*\"", re.S)


def strip_noncode(text: str) -> str:
    """Blank comments and strings while preserving line positions."""
    def repl(m: re.Match[str]) -> str:
        return re.sub(r"[^\n]", " ", m.group(0))
    return COMMENT_OR_STRING.sub(repl, text)


def run(targets: list[str]) -> Result:
    result = Result("logical-properties")
    files = iter_text_files(targets)
    result.checked_files = len(files)
    declaration_count = 0
    for path in files:
        original = path.read_text(encoding="utf-8", errors="replace")
        clean = strip_noncode(original)
        # Only CSS-like declarations. Skip token JSON keys unless they look like CSS.
        for match in BANNED_PROPS.finditer(clean):
            line = clean.count("\n", 0, match.start()) + 1
            snippet = clean[match.start():match.start() + 60].strip().split("\n")[0]
            if snippet.startswith("--"):
                continue
            result.add(rel(path), line, f"Physical directional declaration: {snippet[:52]}", "logical/physical-property")
        declaration_count += len(re.findall(r"[a-z-]+\s*:\s*[^;]+;", clean))
    result.metrics = {"declarations_scanned": declaration_count}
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
