#!/usr/bin/env python3
"""Gate 6: Zero-trust security / SAST gate (stdlib only, fail-closed).

Detects dangerous JS sinks, SQL string interpolation, command injection,
prototype pollution patterns, and credential exposure in authored code.
Exit 0 = pass, 1 = violations, 2 = environment error.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _core.common import ROOT, Result, emit, fail_environment, iter_text_files, rel

PATTERNS: list[tuple[str, re.Pattern[str], set[str]]] = [
    ("dom-xss/innerHTML", re.compile(r"\.innerHTML\s*="), {".js", ".ts", ".jsx", ".tsx", ".html"}),
    ("dom-xss/eval", re.compile(r"\beval\s*\("), {".js", ".ts", ".jsx", ".tsx", ".html"}),
    ("dom-xss/function", re.compile(r"\bnew\s+Function\s*\("), {".js", ".ts", ".jsx", ".tsx"}),
    ("sql/injection", re.compile(r"(?:SELECT|INSERT|UPDATE|DELETE).*(?:%s|f['\"]|\+\s*\w+)", re.I), {".py", ".js", ".ts"}),
    ("command-injection", re.compile(r"(?:os\.system|subprocess\.(?:call|run|Popen))\([^)]*(?:shell\s*=\s*True|\+)"), {".py"}),
    ("prototype-pollution", re.compile(r"__proto__|Object\.assign\s*\(\s*\{\s*\}|constructor\s*\["), {".js", ".ts", ".html"}),
    ("ssrf", re.compile(r"(?:fetch|http\.get|requests\.get)\s*\(\s*(?:req\.|request\.|params\.)"), {".js", ".ts", ".py"}),
    ("credential-exposure", re.compile(r"(?:ghp_[A-Za-z0-9]{20,}|AKIA[A-Z0-9]{16}|sk-[A-Za-z0-9]{20,})"), None),
]

ALLOWLIST_FILE = ROOT / "gates" / "security_baseline.json"


def load_allowlist() -> set[tuple[str, str, int]]:
    if not ALLOWLIST_FILE.exists():
        return set()
    data = __import__("json").loads(ALLOWLIST_FILE.read_text(encoding="utf-8"))
    return {(str(x["file"]), str(x["rule"]), int(x["line"])) for x in data.get("allowlist", [])}


def run(targets: list[str]) -> Result:
    result = Result("security-sast")
    allowlist = load_allowlist()
    for path in iter_text_files(targets):
        if path.suffix.lower() not in {".py", ".js", ".ts", ".jsx", ".tsx", ".html"}:
            continue
        result.checked_files += 1
        for lineno, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            for rule, pattern, exts in PATTERNS:
                if exts is not None and path.suffix.lower() not in exts:
                    continue
                if pattern.search(line) and (rel(path), rule, lineno) not in allowlist:
                    result.add(rel(path), lineno, f"{rule}: potential injection sink", rule)
    result.metrics = {"patterns": len(PATTERNS), "allowlisted": len(allowlist)}
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("targets", nargs="*", default=["design_system", "examples/golden-showcase"])
    args = parser.parse_args()
    try:
        return emit(run(args.targets))
    except (OSError, UnicodeError, ValueError, FileNotFoundError) as exc:
        return fail_environment(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
