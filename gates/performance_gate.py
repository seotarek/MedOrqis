#!/usr/bin/env python3
"""Gate 10: interface performance budget gate.

Enforces deterministic budgets on generated CSS and showcase pages:
  * generated CSS <= 24 KB per system
  * total generated CSS <= 96 KB
  * no external font/stylesheet requests in showcase pages
  * no @import chains in generated CSS
Exit 0 = pass, 1 = violations, 2 = environment error.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _core.common import ROOT, Result, emit, fail_environment, iter_text_files, rel

MAX_SYSTEM_CSS = 24 * 1024
MAX_TOTAL_CSS = 96 * 1024


def run(generated_dir: Path, showcase_dir: Path) -> Result:
    result = Result("performance-budget")
    sizes: dict[str, int] = {}
    total = 0
    css_files = sorted(generated_dir.glob("*.css"))
    result.checked_files = len(css_files)
    for path in css_files:
        size = path.stat().st_size
        sizes[rel(path)] = size
        total += size
        if size > MAX_SYSTEM_CSS:
            result.add(rel(path), 0, f"CSS {size} B exceeds {MAX_SYSTEM_CSS} B budget", "perf/css-size")
        text = path.read_text(encoding="utf-8")
        if "@import" in text:
            result.add(rel(path), 0, "@import chain in generated CSS", "perf/import")
    if total > MAX_TOTAL_CSS:
        result.add(str(generated_dir.relative_to(ROOT)), 0, f"total CSS {total} B exceeds {MAX_TOTAL_CSS} B", "perf/total-css")

    for path in iter_text_files([str(showcase_dir.relative_to(ROOT))]):
        if path.suffix.lower() != ".html":
            continue
        text = path.read_text(encoding="utf-8")
        for match in re.finditer(r"(?:href|src)=[\"'](https?://[^\"']+)", text):
            result.add(rel(path), 0, f"external request blocks offline use: {match.group(1)}", "perf/external")
    result.metrics = {
        "css_files": len(css_files),
        "sizes_bytes": sizes,
        "total_bytes": total,
        "max_system_css_bytes": MAX_SYSTEM_CSS,
        "max_total_css_bytes": MAX_TOTAL_CSS,
    }
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--generated", default="design_system/generated")
    parser.add_argument("--showcase", default="examples/golden-showcase")
    args = parser.parse_args()
    generated = (ROOT / args.generated).resolve()
    showcase = (ROOT / args.showcase).resolve()
    if not generated.is_dir() or not showcase.is_dir():
        return fail_environment("generated or showcase directory not found")
    try:
        return emit(run(generated, showcase))
    except (OSError, UnicodeError) as exc:
        return fail_environment(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
