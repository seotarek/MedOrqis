#!/usr/bin/env python3
"""Gate 16: motion and theme contract gate.

Ensures compiled CSS honors the declared motion contract and theme semantics:
- :root declares color-scheme so native UI follows the active theme.
- A reduced-motion guard exists and sets every transition/animation to none/0.
- Systems that declare zero duration tokens must not emit non-zero durations.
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

DURATION = re.compile(r"--md-t-duration-[a-z0-9-]+:\s*([0-9.]+m?s)")
NONZERO = re.compile(r"(?<!\w)([1-9][0-9]*m?s)\b")


def run(generated_dir: Path, systems_dir: Path) -> Result:
    result = Result("motion-theme")
    css_files = sorted(generated_dir.glob("*.css"))
    result.checked_files = len(css_files)
    for path in css_files:
        rel = str(path.relative_to(ROOT))
        text = path.read_text(encoding="utf-8")
        if "color-scheme:" not in text:
            result.add(rel, 0, "missing color-scheme declaration", "theme/colorscheme")
        if "prefers-reduced-motion" not in text:
            result.add(rel, 0, "missing prefers-reduced-motion guard", "motion/guard")
        # Guard must neutralize motion.
        guard_match = re.search(
            r"@media\s*\(prefers-reduced-motion:\s*reduce\)\s*\{(.*?)\}\s*\}", text, re.S
        )
        if guard_match:
            guard = guard_match.group(1)
            if "transition-duration: 0ms" not in guard and "transition: none" not in guard:
                result.add(rel, 0, "reduced-motion guard does not neutralize transitions", "motion/reduced")
            if "animation-duration: 0ms" not in guard and "animation: none" not in guard:
                result.add(rel, 0, "reduced-motion guard does not neutralize animations", "motion/reduced")
        # Zero-motion systems must emit only 0ms duration tokens.
        src = systems_dir / path.name.replace(".css", ".json")
        if src.exists():
            data = json.loads(src.read_text(encoding="utf-8"))
            durations = data.get("tokens", {}).get("primitive", {}).get("duration", {})
            declared_zero = all(
                str(t.get("$value", "")).strip() == "0ms" for t in durations.values()
            )
            if declared_zero:
                for m in DURATION.finditer(text):
                    if m.group(1) != "0ms":
                        line = text.count("\n", 0, m.start()) + 1
                        result.add(rel, line, f"zero-motion system emits non-zero duration: {m.group(0)}", "motion/zero")
    result.metrics = {"css_files": len(css_files)}
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", nargs="?", default="design_system/generated")
    parser.add_argument("--systems", default="design_system/systems")
    args = parser.parse_args()
    gen = (ROOT / args.target).resolve()
    sys_dir = (ROOT / args.systems).resolve()
    if not gen.is_dir():
        return fail_environment(f"Not a directory: {gen}")
    if not sys_dir.is_dir():
        return fail_environment(f"Not a directory: {sys_dir}")
    try:
        return emit(run(gen, sys_dir))
    except (OSError, json.JSONDecodeError) as exc:
        return fail_environment(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
