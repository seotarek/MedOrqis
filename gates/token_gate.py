#!/usr/bin/env python3
"""Gate 7: DTCG token integrity gate.

Validates each MedOrqis system has primitive/semantic tiers, all semantic
tokens resolve to primitives in both themes, light/dark keys are symmetric,
no semantic token is a raw hex literal, and every declared contrast pair
references defined semantic tokens.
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
from _core.contrast import REF, system_tokens

REQUIRED_SEMANTIC = {"canvas", "panel", "subtle", "text", "text-muted", "border", "accent", "accent-text", "warning", "danger"}


def run(systems_dir: Path) -> Result:
    result = Result("dtcg-token-integrity")
    metrics: dict[str, object] = {}
    for src in sorted(systems_dir.glob("*.json")):
        rel_path = str(src.relative_to(ROOT))
        system = json.loads(src.read_text(encoding="utf-8"))
        result.checked_files += 1
        tokens = system.get("tokens", {})
        primitives = tokens.get("primitive", {})
        semantics = tokens.get("semantic", {})
        if not primitives or not semantics:
            result.add(rel_path, 0, "missing primitive or semantic tier", "token/tiers")
            continue
        light, dark = semantics.get("light", {}), semantics.get("dark", {})
        if set(light) != set(dark):
            missing = sorted(set(light) ^ set(dark))
            result.add(rel_path, 0, f"theme key asymmetry: {missing}", "token/theme-symmetry")
        for required in sorted(REQUIRED_SEMANTIC - set(light)):
            result.add(rel_path, 0, f"missing required semantic token: {required}", "token/required")
        flat, _ = system_tokens(system)
        for theme in ("light", "dark"):
            for name, token in semantics.get(theme, {}).items():
                raw = str(token.get("$value", token.get("value", "")))
                if re.fullmatch(r"#[0-9a-fA-F]{6}", raw):
                    result.add(rel_path, 0, f"{theme}.{name} is a raw hex in semantic tier", "token/raw-hex")
                if not REF.fullmatch(raw):
                    result.add(rel_path, 0, f"{theme}.{name} is not a DTCG reference", "token/reference")
                match = REF.fullmatch(raw)
                if match and match.group(1) not in flat:
                    result.add(rel_path, 0, f"{theme}.{name} references missing primitive", "token/reference")
        for pair in system.get("contrastPairs", []):
            for key in ("bg", "fg"):
                for theme in pair.get("themes", []):
                    if pair[key] not in semantics.get(theme, {}):
                        result.add(rel_path, 0, f"{pair['name']} [{theme}] uses undefined {key} token", "token/pair")
        metrics[system.get("id", src.stem)] = {
            "primitives": len(flat),
            "semantic_keys": len(light),
            "pairs": len(system.get("contrastPairs", [])),
        }
    result.metrics = {"systems": metrics}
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
