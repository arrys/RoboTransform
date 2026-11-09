from __future__ import annotations

from robotransform.names import aadl_id


def type_to_aadl_type(_type) -> str:
    """Resolve scalar classifiers; collection shapes are handled by the frontend."""
    typename = str(_type)
    if typename.startswith('Set(') and typename.endswith(')'):
        return f"messages::SetOf_{aadl_id(typename[4:-1])}"
    mapping = {
        "boolean": "Base_Types::Boolean",
        "int"    : "Base_Types::Integer",
        "nat"    : "Base_Types::Natural",
        "real"   : "Base_Types::Float",
    }
    return mapping.get(typename, f"messages::{typename}")
