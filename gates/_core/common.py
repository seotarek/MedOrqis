"""Common utilities shared by all MedOrqis gates.

No third-party dependencies. Fail closed on tool/environment errors (exit 2).
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

ROOT = Path(__file__).resolve().parents[2]
TEXT_EXT = {".html", ".css", ".js", ".ts", ".jsx", ".tsx", ".py", ".json", ".md", ".svg"}


@dataclass
class Finding:
    file: str
    line: int
    message: str
    rule: str


@dataclass
class Result:
    gate: str
    findings: list[Finding] = field(default_factory=list)
    checked_files: int = 0
    metrics: dict[str, object] = field(default_factory=dict)

    def add(self, file: str, line: int, message: str, rule: str) -> None:
        self.findings.append(Finding(file, line, message, rule))

    def ok(self) -> bool:
        return not self.findings

    def to_dict(self) -> dict[str, object]:
        return {
            "gate": self.gate,
            "status": "PASS" if self.ok() else "FAIL",
            "checked_files": self.checked_files,
            "metrics": self.metrics,
            "findings": [
                {"file": f.file, "line": f.line, "rule": f.rule, "message": f.message}
                for f in self.findings
            ],
        }


def iter_text_files(targets: Iterable[str]) -> list[Path]:
    files: list[Path] = []
    for raw in targets:
        path = (ROOT / raw).resolve() if not Path(raw).is_absolute() else Path(raw).resolve()
        if path.is_file():
            if path.suffix.lower() in TEXT_EXT:
                files.append(path)
        elif path.is_dir():
            files.extend(
                p for p in sorted(path.rglob("*"))
                if p.is_file()
                and p.suffix.lower() in TEXT_EXT
                and not any(part in {".git", ".venv", "node_modules", "__pycache__"} for part in p.parts)
            )
        else:
            raise FileNotFoundError(f"Gate target not found: {path}")
    return sorted(set(files))


def rel(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def emit(result: Result) -> int:
    print(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))
    return 0 if result.ok() else 1


def fail_environment(message: str) -> int:
    print(json.dumps({"status": "ERROR", "error": message}, ensure_ascii=False), file=sys.stderr)
    return 2
