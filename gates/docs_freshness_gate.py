#!/usr/bin/env python3
"""Gate 14: documentation freshness gate.

Catches stale human-readable copy that disagrees with machine-readable truth:
system counts, gate counts, and system names. This class of drift was found in
the browser after the source files were already correct.
Exit 0 = pass, 1 = violations, 2 = environment error.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _core.common import ROOT, Result, emit, fail_environment

ORCHESTRATOR = ROOT / "gates/run_all_gates.py"
SYSTEMS_DIR = ROOT / "design_system/systems"
RELEASE = ROOT / "design_system/release.json"
HTML_DOCS = [
    "index.html", "docs/index.html", "examples/golden-showcase/index.html",
    "examples/golden-showcase/ar.html", "examples/golden-showcase/tokens.html",
    "docs/design-system/README.md",
]

# Stale phrases that have appeared in the repo and must not return.
STALE_PATTERNS = [
    re.compile(r"(?:أربعة|خمسة|ستة)\s+أنظمة\s+تصميم"),
    re.compile(r"\b(?:THREE|Three|three)\s+DETERMINISTIC\s+SYSTEMS\b", re.I),
    re.compile(r"\b(?:FOUR|Four|four)\s+DTCG\s+SYSTEMS\b", re.I),
    re.compile(r"\b(?:SIX|Six|six)\s+DETERMINISTIC\s+GATES\b", re.I),
    re.compile(r"\b(?:TEN|Ten|ten)\s+DETERMINISTIC\s+GATES\b", re.I),
    re.compile(r"\b(?:ELEVEN|Eleven|eleven)\s+DETERMINISTIC\s+GATES\b", re.I),
    re.compile(r"\b(?:TWELVE|Twelve|twelve)\s+DETERMINISTIC\s+GATES\b", re.I),
]
NUMBER_WORDS = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five",
                6: "six", 7: "seven", 8: "eight", 9: "nine", 10: "ten",
                11: "eleven", 12: "twelve", 13: "thirteen", 14: "fourteen",
                15: "fifteen", 16: "sixteen", 17: "seventeen", 18: "eighteen", 19: "nineteen"}


def run(docs: list[Path]) -> Result:
    result = Result("docs-freshness")
    systems = {p.stem for p in SYSTEMS_DIR.glob("*.json")}
    system_count = len(systems)
    release = json.loads(RELEASE.read_text(encoding="utf-8"))
    gate_count = release["gates"]["count"]
    result.checked_files = len(docs)
    for path in docs:
        if not path.exists():
            result.add(str(path.relative_to(ROOT)), 0, "document does not exist", "docs/missing")
            continue
        text = path.read_text(encoding="utf-8")
        rel_path = str(path.relative_to(ROOT))
        for pattern in STALE_PATTERNS:
            for match in pattern.finditer(text):
                line = text.count("\n", 0, match.start()) + 1
                result.add(rel_path, line, f"stale copy: {match.group(0)}", "docs/stale")
        # Any spelled-out numeric before a systems phrase must match reality.
        system_phrases = re.compile(
            r"\b(?:DTCG\s+systems|design\s+systems|deterministic\s+systems|أنظمة\s+تصميم)\b", re.I
        )
        for match in system_phrases.finditer(text):
            window = text[max(0, match.start()-24):match.start()].lower()
            # Arabic number words precede the phrase with a space; English ones
            # are adjacent. A 24-char window covers both without crossing into
            # a neighbouring clause such as "and fourteen deterministic gates".
            for value, word in NUMBER_WORDS.items():
                if re.search(rf"\b{word}\b", window) and value != system_count:
                    line = text.count("\n", 0, match.start()) + 1
                    result.add(rel_path, line, f"wrong system count near '{match.group(0)}': '{word}'", "docs/count")
                    break
        # Any spelled-out numeric before "gates" must match the orchestrator.
        for match in re.finditer(r"\bgates\b", text, re.I):
            window = text[max(0, match.start()-24):match.start()].lower()
            for value, word in NUMBER_WORDS.items():
                if re.search(rf"\b{word}\b", window) and value != gate_count:
                    line = text.count("\n", 0, match.start()) + 1
                    result.add(rel_path, line, f"wrong gate count near 'gates': '{word}'", "docs/count")
                    break
    result.metrics = {
        "docs_checked": len(docs),
        "system_count": system_count,
        "gate_count": gate_count,
    }
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    args = parser.parse_args()
    docs = [ROOT / rel for rel in HTML_DOCS]
    try:
        return emit(run(docs))
    except (OSError, KeyError, ValueError, json.JSONDecodeError) as exc:
        return fail_environment(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
