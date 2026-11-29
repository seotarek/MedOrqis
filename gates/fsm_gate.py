#!/usr/bin/env python3
"""Gate 3: FSM integrity gate.

Verifies graph reachability, absence of terminal deadlocks, required async
states, double-submission locks, feedback states, and terminal cycle closure.
Exit 0 = pass, 1 = violations, 2 = environment error.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import deque
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _core.common import ROOT, Result, emit, fail_environment


def analyse(machine: dict[str, object]) -> tuple[list[str], dict[str, object]]:
    problems: list[str] = []
    states: dict[str, dict[str, object]] = machine["states"]
    initial = str(machine["initial"])
    if initial not in states:
        problems.append(f"initial state '{initial}' is not defined")
        return problems, {}

    edges: dict[str, set[str]] = {name: set() for name in states}
    for name, spec in states.items():
        for event, target in spec.get("on", {}).items():
            if target not in states:
                problems.append(f"state '{name}' event '{event}' targets undefined state '{target}'")
            else:
                edges[name].add(target)

    # Forward reachability from initial.
    seen = {initial}
    queue = deque([initial])
    while queue:
        node = queue.popleft()
        for nxt in edges[node]:
            if nxt not in seen:
                seen.add(nxt)
                queue.append(nxt)
    unreachable = sorted(set(states) - seen)
    if unreachable:
        problems.append(f"unreachable states: {', '.join(unreachable)}")

    # Every reachable state must have an outgoing transition (no deadlocks).
    for name in sorted(seen):
        if not edges[name]:
            problems.append(f"deadlock: state '{name}' has no outgoing transition")

    inv = machine.get("invariants", {})
    for required in inv.get("requiresAsyncStates", []):
        if required not in states:
            problems.append(f"required async state '{required}' is missing")
        elif not states[required].get("isAsync"):
            problems.append(f"state '{required}' must declare isAsync: true")
    for locked in inv.get("requiresDoubleSubmitLock", []):
        if locked in states and states[locked].get("allowClick") is not False:
            problems.append(f"state '{locked}' must set allowClick: false (double-submit lock)")
    for fb in inv.get("requiresFeedbackStates", []):
        if fb not in states:
            problems.append(f"required feedback state '{fb}' is missing")

    # Every async state must have both success and failure exits.
    for name, spec in states.items():
        if spec.get("isAsync") and len(edges.get(name, set())) < 2:
            problems.append(f"async state '{name}' needs both success and failure exits")

    metrics = {
        "states": len(states),
        "transitions": sum(len(v) for v in edges.values()),
        "reachable": len(seen),
        "async_states": sum(1 for s in states.values() if s.get("isAsync")),
        "locked_states": sum(1 for s in states.values() if s.get("allowClick") is False),
    }
    return problems, metrics


def run(spec_path: Path) -> Result:
    result = Result("fsm-integrity")
    data = json.loads(spec_path.read_text(encoding="utf-8"))
    result.checked_files = 1
    all_metrics: dict[str, object] = {}
    for machine in data["machines"]:
        problems, metrics = analyse(machine)
        all_metrics[str(machine["name"])] = metrics
        for problem in problems:
            result.add(str(spec_path.relative_to(ROOT)), 0, f"{machine['name']}: {problem}", "fsm/integrity")
    result.metrics = {"machines": len(data["machines"]), "details": all_metrics}
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", nargs="?", default="design_system/fsm/component-states.json")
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
