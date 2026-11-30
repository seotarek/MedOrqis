#!/usr/bin/env python3
"""Gate 13: release manifest integrity gate.

Validates that the declared release manifest matches the actual systems and
gate count, semantic versions are well-formed, changelog is ordered, and the
declared gate count equals the orchestrator registry.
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

SEMVER = re.compile(r"^\d+\.\d+\.\d+$")
RELEASE = ROOT / "design_system/release.json"
ORCHESTRATOR = ROOT / "gates/run_all_gates.py"


def run(release_path: Path) -> Result:
    result = Result("release-manifest")
    data = json.loads(release_path.read_text(encoding="utf-8"))
    result.checked_files = 2
    rel_path = str(release_path.relative_to(ROOT))
    if not SEMVER.fullmatch(str(data.get("release", ""))):
        result.add(rel_path, 0, "release version is not valid semver", "release/version")
    declared = set(data.get("systems", {}))
    actual = {p.stem for p in (ROOT / "design_system/systems").glob("*.json")}
    if declared != actual:
        result.add(rel_path, 0, f"system mismatch: declared={sorted(declared)} actual={sorted(actual)}", "release/systems")
    for name, meta in data.get("systems", {}).items():
        if not SEMVER.fullmatch(str(meta.get("version", ""))):
            result.add(rel_path, 0, f"{name}: invalid semver", "release/system-version")
        if meta.get("status") not in {"stable", "beta", "experimental"}:
            result.add(rel_path, 0, f"{name}: invalid status", "release/status")

    # Read the gate count from the orchestrator registry.
    source = ORCHESTRATOR.read_text(encoding="utf-8")
    match = re.search(r"GATES\s*=\s*\[(.*?)\n\]", source, re.S)
    actual_gates = len(re.findall(r'^\s*\(', match.group(1), re.M)) if match else 0
    declared_gates = int(data.get("gates", {}).get("count", -1))
    if actual_gates != declared_gates:
        result.add(rel_path, 0, f"gate count mismatch: declared={declared_gates} actual={actual_gates}", "release/gates")

    versions = [str(c.get("version", "")) for c in data.get("changelog", [])]
    def semver_key(v: str) -> tuple[int, int, int]:
        parts = v.split(".")
        return tuple(int(p) for p in (parts + ["0", "0", "0"])[:3]) if all(
            p.isdigit() for p in (parts + ["0"])[:3]
        ) else (0, 0, 0)
    if versions != sorted(versions, key=semver_key, reverse=True):
        result.add(rel_path, 0, "changelog is not in descending version order", "release/changelog")
    if versions and versions[0] != data.get("release"):
        result.add(rel_path, 0, "latest changelog entry does not match release", "release/changelog")
    result.metrics = {
        "release": data.get("release"),
        "systems": len(declared),
        "declared_gates": declared_gates,
        "actual_gates": actual_gates,
        "changelog_entries": len(versions),
    }
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", nargs="?", default=str(RELEASE))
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
