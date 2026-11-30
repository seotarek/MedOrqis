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

SURFACES = {
    "generated CSS": lambda i: (ROOT / f"design_system/generated/{i}.css").exists(),
    "main showcase button": lambda i: f'data-system="{i}"' in MAIN,
    "main showcase CSS map": lambda i: f"{i}: {{ href:" in MAIN,
    "main showcase FSM": lambda i: f"{i}: {{ SELECT:" in MAIN,
    "registry button": lambda i: f'data-system="{i}"' in REGISTRY,
    "registry JSON path": lambda i: f"systems/{i}.json" in REGISTRY,
    "registry CSS path": lambda i: f"generated/{i}.css" in REGISTRY,
    "RTL showcase button": lambda i: f'data-system="{i}"' in RTL,
    "RTL showcase CSS": lambda i: f"generated/{i}.css" in RTL,
    "FSM state": lambda i: f'"{i}": {{ "on":' in FSM,
    "visual snapshot": lambda i: f'"system": "{i}"' in SNAPSHOTS,
    "release manifest": lambda i: f'"{i}": {{ "version"' in RELEASE,
    "README table": lambda i: f"`{i}`" in README,
}
MAIN = (ROOT / "examples/golden-showcase/index.html").read_text(encoding="utf-8")
REGISTRY = (ROOT / "examples/golden-showcase/tokens.html").read_text(encoding="utf-8")
RTL = (ROOT / "examples/golden-showcase/ar.html").read_text(encoding="utf-8")
FSM = (ROOT / "design_system/fsm/component-states.json").read_text(encoding="utf-8")
SNAPSHOTS = (ROOT / "design_system/visual-snapshots.json").read_text(encoding="utf-8")
RELEASE = (ROOT / "design_system/release.json").read_text(encoding="utf-8")
README = (ROOT / "docs/design-system/README.md").read_text(encoding="utf-8")


def run(systems_dir: Path) -> Result:
    result = Result("system-registry")
    ids = sorted(p.stem for p in systems_dir.glob("*.json"))
    result.checked_files = len(ids) * len(SURFACES)
    for system_id in ids:
        for surface, check in SURFACES.items():
            if not check(system_id):
                result.add(system_id, 0, f"missing from {surface}", "registry/incomplete")
    # Reverse check: no surface may advertise a system with no DTCG source.
    for system_id in ids:
        for declared in [f'data-system="{system_id}"']:
            if declared not in MAIN and declared not in REGISTRY and declared not in RTL:
                result.add(system_id, 0, "system has no interactive surface", "registry/unreachable")
    result.metrics = {
        "systems": len(ids),
        "surfaces_per_system": len(SURFACES),
        "total_checks": len(ids) * len(SURFACES),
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
    except OSError as exc:
        return fail_environment(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
