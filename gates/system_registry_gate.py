#!/usr/bin/env python3
"""Gate 15: system registration integrity gate.

A design system is only real when it is reachable from every runtime surface.
This gate enforces that every DTCG source has a compiled CSS, a button in both
showcases and the registry, a token path, an FSM state, a snapshot, a release
entry and documentation. It prevents partially wired systems from shipping.
Exit 0 = pass, 1 = violations, 2 = environment error.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _core.common import ROOT, Result, emit, fail_environment

def _load_surfaces() -> dict[str, callable]:
    main = (ROOT / "examples/golden-showcase/index.html").read_text(encoding="utf-8")
    registry = (ROOT / "examples/golden-showcase/tokens.html").read_text(encoding="utf-8")
    rtl = (ROOT / "examples/golden-showcase/ar.html").read_text(encoding="utf-8")
    fsm_data = json.loads((ROOT / "design_system/fsm/component-states.json").read_text(encoding="utf-8"))
    snap_data = json.loads((ROOT / "design_system/visual-snapshots.json").read_text(encoding="utf-8"))
    rel_data = json.loads((ROOT / "design_system/release.json").read_text(encoding="utf-8"))
    readme = (ROOT / "docs/design-system/README.md").read_text(encoding="utf-8")

    def fsm_has(system_id: str) -> bool:
        for machine in fsm_data.get("machines", []):
            if machine.get("name") == "system-switch":
                return system_id in machine.get("states", {})
        return False

    return {
        "generated CSS": lambda i: (ROOT / f"design_system/generated/{i}.css").exists(),
        "main showcase button": lambda i: f'data-system="{i}"' in main,
        "main showcase CSS map": lambda i: f"../../design_system/generated/{i}.css" in main,
        "main showcase FSM": lambda i: f"SELECT_{i.upper()}" in main or f"{i}: {{ SELECT:" in main,
        "registry button": lambda i: f'data-system="{i}"' in registry,
        "registry JSON path": lambda i: f"systems/{i}.json" in registry,
        "registry CSS path": lambda i: f"generated/{i}.css" in registry,
        "RTL showcase button": lambda i: f'data-system="{i}"' in rtl,
        "RTL showcase CSS": lambda i: f"generated/{i}.css" in rtl,
        "FSM state": fsm_has,
        "visual snapshot": lambda i: any(c.get("system") == i for c in snap_data.get("cases", [])),
        "release manifest": lambda i: i in rel_data.get("systems", {}),
        "README table": lambda i: f"`{i}`" in readme,
    }


def run(systems_dir: Path) -> Result:
    result = Result("system-registry")
    ids = sorted(p.stem for p in systems_dir.glob("*.json"))
    surfaces = _load_surfaces()
    result.checked_files = len(ids) * len(surfaces)
    for system_id in ids:
        for surface, check in surfaces.items():
            if not check(system_id):
                result.add(system_id, 0, f"missing from {surface}", "registry/incomplete")
    result.metrics = {
        "systems": len(ids),
        "surfaces_per_system": len(surfaces),
        "total_checks": len(ids) * len(surfaces),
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
    except (OSError, json.JSONDecodeError) as exc:
        return fail_environment(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
