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
    ("evidence-freshness", "evidence_gate.py", []),
    ("manifest-integrity", "manifest_gate.py", []),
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
    deferred = []  # gates that must run after evidence is written
    for name, script, default_args in GATES:
        if args.target:
            scan_gates = {
                "contrast_gate.py", "token_gate.py", "logical_gate.py",
                "antislop_gate.py", "bidi_gate.py", "layout_gate.py",
                "a11y_gate.py", "security_gate.py",
            }
            gate_args = [args.target] if script in scan_gates else default_args
        else:
            gate_args = default_args
        if script == "evidence_gate.py":
            deferred.append((name, script, gate_args))
        else:
            jobs.append((name, script, gate_args))

    with ThreadPoolExecutor(max_workers=max(1, len(jobs))) as pool:
        results = list(pool.map(lambda j: run_gate(*j), jobs))

    def _write_evidence(results: list[dict]) -> dict:
        passed = sum(1 for r in results if r["exit_code"] == 0)
        failed_count = len(results) - passed
        evidence = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "summary": {
                "gates": len(results),
                "passed": passed,
                "failed": failed_count,
                "status": "ALL_GATES_PASSED" if failed_count == 0 else "GATES_FAILED",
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
            pass
        return evidence

    # Write provisional evidence including deferred placeholders so that
    # evidence-freshness validates against the full expected registry.
    provisional = results + [{
        "name": n, "exit_code": 0, "status": "PENDING",
        "report": {"status": "PENDING", "gate": n, "findings": [], "metrics": {}},
    } for n, _, _ in deferred]
    order = [n for n, _, _ in GATES]
    provisional.sort(key=lambda r: order.index(r["name"]) if r["name"] in order else 999)
    evidence = _write_evidence(provisional)
    for job in deferred:
        dr = run_gate(*job)
        # Replace placeholder with real result.
        for i, r in enumerate(results):
            pass
        provisional = [r for r in provisional if r["name"] != job[0]] + [dr]
        # Keep original ordering.
        order = [n for n, _, _ in GATES]
        provisional.sort(key=lambda r: order.index(r["name"]) if r["name"] in order else 999)
        results = [r for r in provisional if r.get("status") != "PENDING"]
        evidence = _write_evidence(provisional)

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
        print(f"RESULT: {evidence['summary']['status']} ({evidence['summary']['passed']}/{len(results)} gates passed)")
        print(f"Evidence: {EVIDENCE.relative_to(ROOT)}/last_run.json")
        print("=" * 68)

    return 0 if evidence["summary"]["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
