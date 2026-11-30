#!/usr/bin/env python3
"""MedOrqis deterministic gate orchestrator.

Runs all six gates in parallel via subprocess, collects real exit codes,
writes an evidence report, and fails closed if any gate fails or errors.

Usage:
    python3 gates/run_all_gates.py [target]
    python3 gates/run_all_gates.py --json
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GATES_DIR = ROOT / "gates"
EVIDENCE = GATES_DIR / "evidence"

GATES = [
    ("contrast", "contrast_gate.py", ["design_system/systems"]),
    ("dtcg-token-integrity", "token_gate.py", ["design_system/systems"]),
    ("logical-properties", "logical_gate.py", ["design_system", "examples/golden-showcase"]),
    ("fsm-integrity", "fsm_gate.py", ["design_system/fsm/component-states.json"]),
    ("anti-slop", "antislop_gate.py", ["design_system", "examples/golden-showcase"]),
    ("bidi-integrity", "bidi_gate.py", ["examples/golden-showcase"]),
    ("layout-stability", "layout_gate.py", ["examples/golden-showcase"]),
    ("wcag-a11y-structure", "a11y_gate.py", ["examples/golden-showcase"]),
    ("security-sast", "security_gate.py", ["design_system", "examples/golden-showcase"]),
    ("performance-budget", "performance_gate.py", []),
    ("visual-regression-spec", "visual_gate.py", []),
    ("css-contract", "css_contract_gate.py", ["design_system/generated"]),
    ("release-manifest", "release_gate.py", []),
    ("docs-freshness", "docs_freshness_gate.py", []),
    ("system-registry", "system_registry_gate.py", ["design_system/systems"]),
    ("motion-theme", "motion_theme_gate.py", ["design_system/generated"]),
]


def run_gate(name: str, script: str, args: list[str]) -> dict[str, object]:
    proc = subprocess.run(
        [sys.executable, str(GATES_DIR / script), *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=120,
    )
    stdout = proc.stdout.strip()
    try:
        payload = json.loads(stdout)
    except json.JSONDecodeError:
        payload = {"status": "ERROR", "error": stdout[:400] or proc.stderr[:400]}
    return {
        "name": name,
        "exit_code": proc.returncode,
        "status": "PASS" if proc.returncode == 0 else ("ERROR" if proc.returncode == 2 else "FAIL"),
        "report": payload,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", nargs="?", help="optional target override for file-based gates")
    parser.add_argument("--json", action="store_true", help="print JSON evidence only")
    args = parser.parse_args()

    jobs = []
    for name, script, default_args in GATES:
        if args.target:
            # Only source-scanning gates accept a user target. Structural,
            # contract and manifest gates must always inspect their own truth.
            scan_gates = {
                "contrast_gate.py", "token_gate.py", "logical_gate.py",
                "antislop_gate.py", "bidi_gate.py", "layout_gate.py",
                "a11y_gate.py", "security_gate.py",
            }
            gate_args = [args.target] if script in scan_gates else default_args
        else:
            gate_args = default_args
        jobs.append((name, script, gate_args))

    with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
        results = list(pool.map(lambda j: run_gate(*j), jobs))

    passed = sum(1 for r in results if r["exit_code"] == 0)
    failed = len(results) - passed
    evidence = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "summary": {
            "gates": len(results),
            "passed": passed,
            "failed": failed,
            "status": "ALL_GATES_PASSED" if failed == 0 else "GATES_FAILED",
        },
        "results": results,
    }
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    (EVIDENCE / "last_run.json").write_text(
        json.dumps(evidence, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    try:
        from junit import emit_junit
        emit_junit(evidence, EVIDENCE / "junit.xml")
    except (ImportError, OSError):
        pass  # JUnit is additive evidence; never fail a gate run over reporting.

    if args.json:
        print(json.dumps(evidence, indent=2, ensure_ascii=False))
    else:
        print("=" * 68)
        print("MEDORQIS DETERMINISTIC GATE SUITE")
        print("=" * 68)
        for r in results:
            payload = r["report"]
            findings = len(payload.get("findings", [])) if isinstance(payload, dict) else 0
            print(f"[{str(r['status']):5s}] {r['name']:<20s} exit={r['exit_code']} findings={findings}")
        print("-" * 68)
        print(f"RESULT: {evidence['summary']['status']} ({passed}/{len(results)} gates passed)")
        print(f"Evidence: {EVIDENCE.relative_to(ROOT)}/last_run.json")
        print("=" * 68)

    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
