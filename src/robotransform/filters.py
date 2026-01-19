from typing import Set


def type_to_port(_type) -> str:
    # TODO this is wrong
    if str(_type) in {"event", }:
        return "event"
    return "data"

def type_to_aadl_type(_type) -> str:
    typename = str(_type)
    # Boolean,
    # Character,
    # Float, Float_32, Float_64,
    # Integer, Integer_8, Integer_16, Integer_32, Integer_64,
    # Natural,
    # String,
    # Unsigned_8, Unsigned_16, Unsigned_32, Unsigned_64
    mapping = {
        "boolean": "Base_Types::Boolean",
        "nat"    : "Base_Types::Natural",
        "real"   : "Base_Types::Float",
    }
    # TODO Seq -> Array[...]
    # TODO Matrix to Array[Array[...]]
    # REASON: AADL does not support variable length arrays
    # TODO Very hacky, not correct
    if typename.startswith("[") and typename.endswith("]"):
        typename = typename[1:-1]
    elif "*" in typename:
        typename = typename.split("*")[0]
    return mapping.get(typename, f"messages::{typename}")

def aadl_case_fix(identifier: str) -> str:
    return identifier


def render_component_impl(impl, indent: str = "", visited: Set[int] = None) -> str:
    if visited is None:
        visited = set()

    # stop infinite recursion
    if id(impl) in visited:
        return f"{indent}-- skipped {impl.name} (already visited) --"
    visited.add(id(impl))

    lines = [f"{indent}{impl.category} implementation {impl.name} for {impl.type_name}"]

    for p in getattr(impl, "properties", []):
        lines.append(f"{indent}  {p.to_aadl() if hasattr(p, 'to_aadl') else f'property {p.name} => {p.value};'}")

    # Modes
    for m in getattr(impl, "modes", []):
        lines.append(f"{indent}  mode {m.name};")

    # Subcomponents (recursively)
    for sub in getattr(impl, "subcomponents", {}).values():
        lines.append(render_component_impl(sub, indent + "  ", visited))

    # Connections
    for conn in getattr(impl, "connections", []):
        arrow = "<->" if getattr(conn, "bidirectional", False) else "->"
        lines.append(f"{indent}  connection {conn.name}: {conn.source} {arrow} {conn.destination};")

    # Behavior annex
    if getattr(impl, "behavior", None):
        lines.append(f"{indent}  annex behaviour_specification {{**")
        for t in impl.behavior.transitions:
            guard_str = f"-[{t.guard.expression}]-" if t.guard else ""
            lines.append(f"{indent}    {t.source} {guard_str}-> {t.destination};")
        lines.append(f"{indent}  **}};")

    # Subprogram calls
    for call in getattr(impl, "subprogram_calls", []):
        args_str = ""
        if getattr(call, "arguments", None):
            args_str = ", ".join(f"{k} => {v}" for k, v in call.arguments.items())
            args_str = f"({args_str})"
        lines.append(f"{indent}  call {call.subprogram}{args_str};")

    return "\n".join(lines)
