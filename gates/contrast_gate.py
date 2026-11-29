#!/usr/bin/env python3
"""Gate 1: WCAG 2.2 contrast gate over compiled DTCG systems.

Text pairs require AAA (7:1); UI component pairs require AA (4.5:1).
The gate recomputes relative luminance from source-of-truth JSON.
Exit 0 = pass, 1 = violations, 2 = environment/tool error.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _core.common import ROOT, Result, emit, fail_environment
from _core.contrast import contrast_ratio, hex_to_rgb, system_tokens

MIN_TEXT = 7.0
MIN_UI = 4.5


def run(systems_dir: Path) -> Result:
    result = Result("contrast")
    ratios: list[dict[str, object]] = []
    for src in sorted(systems_dir.glob("*.json")):
        system = json.loads(src.read_text(encoding="utf-8"))
        _, semantics = system_tokens(system)
        result.checked_files += 1
        for pair in system["contrastPairs"]:
            minimum = MIN_TEXT if pair["tier"] == "text" else MIN_UI
            for theme in pair["themes"]:
                bg = hex_to_rgb(semantics[theme][pair["bg"]])
                fg = hex_to_rgb(semantics[theme][pair["fg"]])
                if bg is None or fg is None:
                    result.add(
                        str(src.relative_to(ROOT)),
                        0,
                        f"{pair['name']} [{theme}] uses non-hex token value",
                        "contrast/non-hex",
                    )
                    continue
                ratio = round(contrast_ratio(bg, fg), 3)
                entry = {
                    "system": system["id"],
                    "pair": pair["name"],
                    "theme": theme,
                    "tier": pair["tier"],
                    "ratio": ratio,
                    "minimum": minimum,
                    "pass": ratio >= minimum,
                }
                ratios.append(entry)
                if ratio < minimum:
                    result.add(
                        str(src.relative_to(ROOT)),
                        0,
                        f"{pair['name']} [{theme}] = {ratio}:1, below {minimum}:1",
                        f"contrast/{pair['tier']}",
                    )
    result.metrics = {
        "pairs_checked": len(ratios),
        "minimum_text": MIN_TEXT,
        "minimum_ui": MIN_UI,
        "ratios": ratios,
    }
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", nargs="?", default="design_system/systems")
    args = parser.parse_args()
    target = (ROOT / args.target).resolve() if not Path(args.target).is_absolute() else Path(args.target).resolve()
    if not target.is_dir():
        return fail_environment(f"Not a directory: {target}")
    try:
        return emit(run(target))
    except (KeyError, ValueError, json.JSONDecodeError) as exc:
        return fail_environment(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
