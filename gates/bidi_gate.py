#!/usr/bin/env python3
"""Gate 8: BiDi / RTL integrity gate.

Checks authored Arabic/RTL surfaces for:
  * html dir + lang declarations on RTL documents
  * isolation of numeric/unit runs (bdi or unicode-isolate tokens)
  * absence of physical directional CSS (delegated but rechecked on RTL files)
  * absence of flippable arrow glyphs in RTL text
Exit 0 = pass, 1 = violations, 2 = environment error.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _core.common import ROOT, Result, emit, fail_environment, iter_text_files, rel

ARABIC = re.compile(r"[؀-ۿ]")
NUMBER_UNIT = re.compile(r"\b\d+(?:\.\d+)?\s*(?:mg|mcg|g|ml|kg|mmHg|bpm|mmol/L)\b", re.I)
PHYSICAL = re.compile(r"\b(?:margin|padding|border|inset)-(?:left|right)\b|\b(?:left|right)\s*:")
FLIPPABLE = re.compile(r"[←→⟶⟵]")


def run(targets: list[str]) -> Result:
    result = Result("bidi-integrity")
    for path in iter_text_files(targets):
        text = path.read_text(encoding="utf-8", errors="replace")
        if not ARABIC.search(text):
            continue
        result.checked_files += 1
        rel_path = rel(path)
        lower = text[:2000].lower()
        is_rtl_doc = bool(re.search(r'<html[^>]*\bdir="rtl"', lower))
        is_primary_arabic = bool(re.search(r'<html[^>]*\blang="(?:ar|ar-[a-z]+)"', lower))
        if path.suffix.lower() == ".html":
            if is_primary_arabic and not is_rtl_doc:
                result.add(rel_path, 0, "Arabic-primary HTML surface lacks dir='rtl'", "bidi/dir")
            if is_rtl_doc and not is_primary_arabic:
                result.add(rel_path, 0, "RTL HTML surface lacks lang='ar'", "bidi/lang")
        for lineno, line in enumerate(text.splitlines(), 1):
            if PHYSICAL.search(line) and "<" in line and "style" in line:
                result.add(rel_path, lineno, "physical directional style in RTL surface", "bidi/physical")
            if FLIPPABLE.search(line) and (is_rtl_doc or is_primary_arabic):
                result.add(rel_path, lineno, "flippable arrow glyph in RTL surface", "bidi/arrow")
            for match in NUMBER_UNIT.finditer(line):
                window = line[max(0, match.start() - 80):match.end() + 40]
                if ARABIC.search(window) and "<bdi" not in window and "⁨" not in window:
                    result.add(rel_path, lineno, f"numeric/unit run not isolated: {match.group(0)}", "bidi/isolation")
    result.metrics = {"rtl_surfaces": result.checked_files}
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("targets", nargs="*", default=["examples/golden-showcase", "docs"])
    args = parser.parse_args()
    try:
        return emit(run(args.targets))
    except (OSError, UnicodeError, FileNotFoundError) as exc:
        return fail_environment(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
