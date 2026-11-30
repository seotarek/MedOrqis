#!/usr/bin/env python3
"""Gate 11: visual regression specification gate.

Validates that every declared snapshot case references a real showcase page,
a compiled CSS file for its system, and selectors that exist in the page.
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

SPEC = ROOT / "design_system/visual-snapshots.json"


def run(spec_path: Path) -> Result:
    result = Result("visual-regression-spec")
    data = json.loads(spec_path.read_text(encoding="utf-8"))
    result.checked_files = 1
    ids: set[str] = set()
    for case in data["cases"]:
        rel_path = str(spec_path.relative_to(ROOT))
        cid = str(case.get("id", ""))
        if cid in ids:
            result.add(rel_path, 0, f"duplicate case id: {cid}", "visual/duplicate")
        ids.add(cid)
        url = ROOT / str(case.get("url", ""))
        if not url.is_file():
            result.add(rel_path, 0, f"{cid}: missing page {case.get('url')}", "visual/page")
            continue
        css = ROOT / "design_system/generated" / f"{case.get('system')}.css"
        if not css.is_file():
            result.add(rel_path, 0, f"{cid}: missing compiled CSS {css.name}", "visual/css")
        text = url.read_text(encoding="utf-8", errors="replace")
        for selector in case.get("selectors", []):
            token = selector.lstrip("#.")
            if selector.startswith("#") and f'id="{token}"' not in text:
                result.add(rel_path, 0, f"{cid}: missing id selector {selector}", "visual/selector")
            elif selector.startswith(".") and not re.search(rf'class="[^"]*\b{re.escape(token)}\b', text):
                result.add(rel_path, 0, f"{cid}: missing class selector {selector}", "visual/selector")
    result.metrics = {"cases": len(data["cases"]), "systems": sorted({c["system"] for c in data["cases"]})}
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", nargs="?", default=str(SPEC))
    args = parser.parse_args()
    path = (ROOT / args.target).resolve() if not Path(args.target).is_absolute() else Path(args.target).resolve()
    if not path.is_file():
        return fail_environment(f"Not a file: {path}")
    try:
        return emit(run(path))
    except (KeyError, ValueError, json.JSONDecodeError) as exc:
        return fail_environment(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
