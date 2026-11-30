"""JUnit XML emitter for MedOrqis gate evidence.

Converts the gate orchestrator's JSON evidence into JUnit XML so GitHub Actions
renders gate outcomes as test results. No third-party dependencies.
"""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any


def emit_junit(evidence: dict[str, Any], output: Path) -> None:
    results = evidence.get("results", [])
    lines: list[str] = []
    lines.append('<?xml version="1.0" encoding="UTF-8"?>')
    lines.append(
        f'<testsuites name="medorqis-gates" tests="{len(results)}" '
        f'failures="{sum(1 for r in results if r.get("status") == "FAIL")}" '
        f'errors="{sum(1 for r in results if r.get("status") == "ERROR")}">'
    )
    for result in results:
        name = html.escape(str(result.get("name", "gate")))
        status = result.get("status", "UNKNOWN")
        report = result.get("report") or {}
        findings = report.get("findings", []) if isinstance(report, dict) else []
        lines.append(
            f'<testsuite name="{name}" tests="{max(1, len(findings))}" '
            f'failures="{len(findings) if status != "PASS" else 0}" errors="0">'
        )
        if findings:
            for finding in findings:
                message = html.escape(
                    f"{finding.get('rule', '')}: {finding.get('message', '')} "
                    f"({finding.get('file', '')}:{finding.get('line', '')})"
                )
                lines.append(f'  <testcase name="{html.escape(str(finding.get("rule", "finding")))}">')
                lines.append(f'    <failure message="{message}" />')
                lines.append('  </testcase>')
        else:
            lines.append(f'  <testcase name="{name}" />')
        lines.append('</testsuite>')
    lines.append('</testsuites>')
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    evidence_path = Path("gates/evidence/last_run.json")
    evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
    emit_junit(evidence, evidence_path.with_name("junit.xml"))
    print(f"Wrote {evidence_path.with_name('junit.xml')}")


if __name__ == "__main__":
    main()
