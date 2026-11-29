"""WCAG 2.2 contrast math shared by the contrast gate."""

from __future__ import annotations

import re
from typing import Any

REF = re.compile(r"\{([a-zA-Z0-9_.-]+)\}")


def hex_to_rgb(value: str) -> tuple[int, int, int] | None:
    value = value.strip()
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", value):
        return None
    return (
        int(value[1:3], 16),
        int(value[3:5], 16),
        int(value[5:7], 16),
    )


def relative_luminance(rgb: tuple[int, int, int]) -> float:
    def channel(c: int) -> float:
        s = c / 255.0
        return s / 12.92 if s <= 0.04045 else ((s + 0.055) / 1.055) ** 2.4

    r, g, b = (channel(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(a: tuple[int, int, int], b: tuple[int, int, int]) -> float:
    la, lb = relative_luminance(a), relative_luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def resolve_value(raw: str, flat: dict[str, str], stack: frozenset[str] = frozenset()) -> str:
    match = REF.fullmatch(raw.strip())
    if not match:
        return raw
    key = match.group(1)
    if key in stack or key not in flat:
        raise ValueError(f"Unresolved or cyclic token reference: {key}")
    return resolve_value(flat[key], flat, stack | {key})


def system_tokens(system: dict[str, Any]) -> tuple[dict[str, str], dict[str, dict[str, str]]]:
    """Return (resolved primitive flat map, semantic map per theme)."""
    flat: dict[str, str] = {}

    def walk(node: dict[str, Any], prefix: str = "") -> None:
        for key, value in node.items():
            if key.startswith("$"):
                continue
            path = f"{prefix}.{key}" if prefix else key
            if isinstance(value, dict) and "$value" in value:
                flat[path] = str(value["$value"])
            elif isinstance(value, dict):
                walk(value, path)

    walk(system["tokens"]["primitive"])
    resolved = {key: resolve_value(value, flat) for key, value in flat.items()}
    semantics: dict[str, dict[str, str]] = {}
    for theme in ("light", "dark"):
        semantics[theme] = {
            name: resolve_value(str(token.get("$value", token.get("value"))), resolved)
            for name, token in system["tokens"]["semantic"][theme].items()
        }
    return resolved, semantics
