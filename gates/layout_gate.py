#!/usr/bin/env python3
"""Gate 5: Layout stability gate.

Checks media elements for explicit dimensions (width/height or aspect-ratio)
and checks DOM nesting depth against a 32-node budget.
Exit 0 = pass, 1 = violations, 2 = environment error.
"""

from __future__ import annotations

import argparse
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _core.common import ROOT, Result, emit, fail_environment, iter_text_files, rel

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
MAX_DEPTH = 32


class DOMChecker(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.depth = 0
        self.max_depth = 0
        self.stack: list[str] = []
        self.violations: list[tuple[int, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if tag in {"img", "video", "iframe", "svg", "canvas"}:
            if not (
                ("width" in attributes and "height" in attributes)
                or "aspect-ratio" in attributes
                or ("style" in attributes and "aspect-ratio" in (attributes["style"] or ""))
            ):
                self.violations.append((self.getpos()[0], f"<{tag}> lacks width+height or aspect-ratio"))
        if tag not in VOID:
            self.depth += 1
            self.stack.append(tag)
            self.max_depth = max(self.max_depth, self.depth)
            if self.depth > MAX_DEPTH:
                self.violations.append((self.getpos()[0], f"DOM nesting depth {self.depth} exceeds {MAX_DEPTH}"))

    def handle_endtag(self, tag: str) -> None:
        if tag in VOID:
            return
        if self.stack and self.stack[-1] == tag:
            self.stack.pop()
            self.depth -= 1


def run(targets: list[str]) -> Result:
    result = Result("layout-stability")
    for path in iter_text_files(targets):
        if path.suffix.lower() != ".html":
            continue
        result.checked_files += 1
        parser = DOMChecker()
        parser.feed(path.read_text(encoding="utf-8", errors="replace"))
        for line, message in parser.violations:
            result.add(rel(path), line, message, "layout/stability")
        result.metrics[rel(path)] = {"max_depth": parser.max_depth}
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("targets", nargs="*", default=["examples/golden-showcase", "docs/index.html"])
    args = parser.parse_args()
    try:
        return emit(run(args.targets))
    except (OSError, UnicodeError, FileNotFoundError) as exc:
        return fail_environment(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
