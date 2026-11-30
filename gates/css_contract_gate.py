#!/usr/bin/env python3
"""Gate 12: generated CSS contract gate.

Verifies every compiled system exposes the shared component contract, balanced
braces, no unresolved DTCG references, light and dark semantic scopes, logical
properties in component rules, and a focus-visible rule.
Exit 0 = pass, 1 = violations, 2 = environment error.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _core.common import ROOT, Result, emit, fail_environment

REQUIRED_SELECTORS = [
    ":root {", "[data-md-theme='light'] {", "[data-md-theme='dark'] {",
    ".md-surface {", ".md-signature {", ".md-button {", ".md-button:focus-visible {",
]
UNRESOLVED = re.compile(r"\{[a-zA-Z0-9_.-]+\}")
PHYSICAL = re.compile(r"\b(?:margin|padding|border|inset)-(?:left|right)\b|\bleft\s*:|\bright\s*:")


def run(generated_dir: Path) -> Result:
    result = Result("css-contract")
    css_files = sorted(generated_dir.glob("*.css"))
    result.checked_files = len(css_files)
    if not css_files:
        result.add(str(generated_dir.relative_to(ROOT)), 0, "no generated CSS found", "css/missing")
    for path in css_files:
        rel_path = str(path.relative_to(ROOT))
        text = path.read_text(encoding="utf-8")
        for selector in REQUIRED_SELECTORS:
            if selector not in text:
                result.add(rel_path, 0, f"missing required selector: {selector}", "css/contract")
        if text.count("{") != text.count("}"):
            result.add(rel_path, 0, "unbalanced CSS braces", "css/syntax")
        for match in UNRESOLVED.finditer(text):
            line = text.count("\n", 0, match.start()) + 1
            result.add(rel_path, line, f"unresolved DTCG reference: {match.group(0)}", "css/unresolved")
        for match in PHYSICAL.finditer(text):
            line = text.count("\n", 0, match.start()) + 1
            result.add(rel_path, line, f"physical directional property: {match.group(0)}", "css/physical")
        if "prefers-reduced-motion" not in text:
            result.add(rel_path, 0, "missing reduced-motion guard", "css/motion")
    result.metrics = {"css_files": len(css_files), "required_selectors": len(REQUIRED_SELECTORS)}
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", nargs="?", default="design_system/generated")
    args = parser.parse_args()
    target = (ROOT / args.target).resolve() if not Path(args.target).is_absolute() else Path(args.target).resolve()
    if not target.is_dir():
        return fail_environment(f"Not a directory: {target}")
    try:
        return emit(run(target))
    except OSError as exc:
        return fail_environment(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
