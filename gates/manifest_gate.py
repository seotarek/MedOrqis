#!/usr/bin/env python3
"""Gate 18: generated artifact manifest integrity gate.

Validates that generated/manifest.json is complete, current, and
cryptographically consistent with the CSS files on disk. Prevents stale or
tampered compiled artifacts from shipping.
Exit 0 = pass, 1 = violations, 2 = environment error.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _core.common import ROOT, Result, emit, fail_environment

MANIFEST = ROOT / "design_system/generated/manifest.json"
GENERATED = ROOT / "design_system/generated"
SYSTEMS = ROOT / "design_system/systems"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run() -> Result:
    result = Result("manifest-integrity")
    result.checked_files = 1
    if not MANIFEST.exists():
        result.add("design_system/generated/manifest.json", 0, "manifest missing", "manifest/missing")
        return result
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    systems = sorted(p.stem for p in SYSTEMS.glob("*.json"))
    manifest_ids = [s.get("id") for s in data.get("systems", [])]
    if manifest_ids != systems:
        result.add("design_system/generated/manifest.json", 0,
                   f"system list mismatch: manifest={manifest_ids} disk={systems}", "manifest/systems")
    seen_outputs = set()
    for entry in data.get("systems", []):
        sid = entry.get("id", "?")
        out = ROOT / str(entry.get("output", ""))
        src = ROOT / str(entry.get("source", ""))
        if not out.exists():
            result.add(f"design_system/generated/{sid}.css", 0, "output missing", "manifest/output")
            continue
        if not src.exists():
            result.add(str(src.relative_to(ROOT)), 0, "source missing", "manifest/source")
        actual = sha256(out)
        if entry.get("sha256") != actual:
            result.add(str(out.relative_to(ROOT)), 0, "sha256 mismatch; recompile", "manifest/hash")
        seen_outputs.add(out.name)
    for css in GENERATED.glob("*.css"):
        if css.name not in seen_outputs:
            result.add(str(css.relative_to(ROOT)), 0, "CSS file not in manifest", "manifest/orphan")
    rel = data.get("release")
    release_file = ROOT / "design_system/release.json"
    if release_file.exists():
        expected = json.loads(release_file.read_text(encoding="utf-8")).get("release")
        if rel != expected:
            result.add("design_system/generated/manifest.json", 0,
                       f"release mismatch: manifest={rel} release.json={expected}", "manifest/release")
    result.metrics = {"systems": len(systems), "manifest_entries": len(manifest_ids)}
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    try:
        return emit(run())
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        return fail_environment(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
