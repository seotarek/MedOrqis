#!/usr/bin/env python3
"""Gate 17: evidence freshness and integrity gate.

Ensures committed gate evidence is not stale or fabricated: every gate in the
orchestrator must appear in last_run.json and junit.xml, counts must match,
and evidence status must reflect the recorded findings. This prevents a green
badge from being carried across a changed gate registry.
Exit 0 = pass, 1 = violations, 2 = environment error.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _core.common import ROOT, Result, emit, fail_environment

ORCHESTRATOR = ROOT / "gates/run_all_gates.py"
EVIDENCE_JSON = ROOT / "gates/evidence/last_run.json"
EVIDENCE_JUNIT = ROOT / "gates/evidence/junit.xml"


def _orchestrator_gates() -> list[str]:
    src = ORCHESTRATOR.read_text(encoding="utf-8")
    m = re.search(r"GATES\s*=\s*\[(.*?)\n\]", src, re.S)
    if not m:
        return []
    return re.findall(r'^\s*\("([^"]+)"', m.group(1), re.M)


def run() -> Result:
    result = Result("evidence-freshness")
    expected = _orchestrator_gates()
    result.checked_files = 3
    if not EVIDENCE_JSON.exists():
        result.add(str(EVIDENCE_JSON.relative_to(ROOT)), 0, "missing last_run.json; run gates", "evidence/missing")
        return result
    if not EVIDENCE_JUNIT.exists():
        result.add(str(EVIDENCE_JUNIT.relative_to(ROOT)), 0, "missing junit.xml; run gates", "evidence/missing")
        return result

    data = json.loads(EVIDENCE_JSON.read_text(encoding="utf-8"))
    reported = [r.get("name") for r in data.get("results", [])]
    if reported != expected:
        result.add("gates/evidence/last_run.json", 0,
                   f"gate list mismatch: expected {expected}, got {reported}", "evidence/registry")
    summary = data.get("summary", {})
    if summary.get("gates") != len(expected):
        result.add("gates/evidence/last_run.json", 0, "summary.gates does not match orchestrator", "evidence/count")
    if summary.get("status") == "ALL_GATES_PASSED" and summary.get("failed", 1) != 0:
        result.add("gates/evidence/last_run.json", 0, "status says PASSED but failed != 0", "evidence/inconsistent")
    for r in data.get("results", []):
        if r.get("status") == "PASS" and r.get("exit_code") != 0:
            result.add("gates/evidence/last_run.json", 0, f"{r.get('name')}: PASS with non-zero exit", "evidence/inconsistent")

    tree = ET.parse(EVIDENCE_JUNIT)
    root = tree.getroot()
    suites = root.findall("testsuite")
    junit_names = [s.attrib.get("name") for s in suites]
    if junit_names != expected:
        result.add("gates/evidence/junit.xml", 0, "JUnit suite names do not match orchestrator", "evidence/registry")
    if int(root.attrib.get("tests", -1)) != len(expected):
        result.add("gates/evidence/junit.xml", 0, "JUnit tests count mismatch", "evidence/count")

    result.metrics = {"expected_gates": len(expected), "json_gates": len(reported), "junit_suites": len(suites)}
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    try:
        return emit(run())
    except (OSError, json.JSONDecodeError, ET.ParseError, ValueError) as exc:
        return fail_environment(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
