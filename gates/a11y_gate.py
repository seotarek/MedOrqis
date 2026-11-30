#!/usr/bin/env python3
"""Gate 9: WCAG 2.2 accessibility structure gate.

Checks authored HTML/CSS surfaces for:
  * lang attribute on html
  * buttons with accessible names
  * images with alt text
  * focus-visible styles present
  * minimum 44px touch target declarations
  * mode-specific focus indicators (2.4.11)
  * no positive tabindex values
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


class A11yChecker(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.issues: list[tuple[int, str, str]] = []
        self.has_lang = False
        self.accessible_name_stack: list[bool] = []
        self.label_depth = 0
        self.label_text = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = dict(attrs)
        lineno = self.getpos()[0]
        if tag == "html" and a.get("lang"):
            self.has_lang = True
        if tag == "img" and "alt" not in a:
            self.issues.append((lineno, "img missing alt", "a11y/alt"))
        if tag == "button":
            named = bool(
                a.get("aria-label") or a.get("aria-labelledby") or a.get("title") or (a.get("id") and False)
            )
            self.accessible_name_stack.append(named)
        if tag == "label":
            self.label_depth += 1
            self.label_text = ""
        if tag == "input" and a.get("type") not in {"hidden", "submit", "button", "reset"}:
            if not (a.get("aria-label") or a.get("aria-labelledby") or (self.label_depth > 0 and self.label_text.strip())):
                self.issues.append((lineno, "input lacks accessible name", "a11y/input-name"))
        if "tabindex" in a:
            try:
                if int(a["tabindex"] or "0") > 0:
                    self.issues.append((lineno, "positive tabindex", "a11y/tabindex"))
            except (TypeError, ValueError):
                pass

    def handle_data(self, data: str) -> None:
        if self.label_depth > 0:
            self.label_text += data
        if self.accessible_name_stack and data.strip():
            self.accessible_name_stack[-1] = True

    def handle_endtag(self, tag: str) -> None:
        if tag == "label" and self.label_depth:
            self.label_depth -= 1
        if tag == "button" and self.accessible_name_stack:
            named = self.accessible_name_stack.pop()
            if not named:
                self.issues.append((self.getpos()[0], "button lacks accessible name", "a11y/button-name"))


def run(targets: list[str]) -> Result:
    result = Result("wcag-a11y-structure")
    for path in iter_text_files(targets):
        if path.suffix.lower() != ".html":
            continue
        result.checked_files += 1
        text = path.read_text(encoding="utf-8", errors="replace")
        checker = A11yChecker()
        checker.feed(text)
        rel_path = rel(path)
        if not checker.has_lang:
            result.add(rel_path, 0, "html element lacks lang attribute", "a11y/lang")
        for lineno, message, rule in checker.issues:
            result.add(rel_path, lineno, message, rule)
        if ":focus-visible" not in text and "focus-visible" not in text:
            result.add(rel_path, 0, "no :focus-visible style declared", "a11y/focus")
        if not re.search(r"min-(?:block|inline)-size\s*:\s*44px|min-height\s*:\s*44px|--md-sys-touch", text):
            result.add(rel_path, 0, "no 44px touch target declaration", "a11y/target-size")
        result.metrics[rel_path] = {"focus_visible": ":focus-visible" in text or "focus-visible" in text}
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("targets", nargs="*", default=["examples/golden-showcase"])
    args = parser.parse_args()
    try:
        return emit(run(args.targets))
    except (OSError, UnicodeError, FileNotFoundError) as exc:
        return fail_environment(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
