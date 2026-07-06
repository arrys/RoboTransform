from __future__ import annotations

import re

_IDENTIFIER_RE = re.compile(r"[^0-9A-Za-z_]")


def aadl_id(value: object) -> str:
    if value is None:
        return "unnamed"
    text = str(value).replace("::", "_")
    text = _IDENTIFIER_RE.sub("_", text)
    if text and text[0].isdigit():
        text = f"n_{text}"
    return text or "unnamed"


def local_name(value: object) -> str:
    if value is None:
        return "unnamed"
    if hasattr(value, "parts"):
        parts = getattr(value, "parts")
        if parts:
            return str(parts[-1])
    return str(value).split("::")[-1]


def aadl_name(value: object) -> str:
    return aadl_id(local_name(value))


def aadl_qualified_name(value: object) -> str:
    if hasattr(value, "parts"):
        parts = getattr(value, "parts")
        return "::".join(aadl_id(part) for part in parts)
    return str(value)


def unique_name(base: str, existing: set[str]) -> str:
    name = base
    index = 1
    while name in existing:
        name = f"{base}_{index}"
        index += 1
    return name


def source_slice(node: object) -> str:
    current = node
    while current is not None:
        source = getattr(current, "_source_text", None)
        if source is not None:
            start = getattr(node, "_tx_position", None)
            end = getattr(node, "_tx_position_end", None)
            if start is not None and end is not None:
                return source[start:end].strip()
            return ""
        current = getattr(current, "parent", None)
    return ""
