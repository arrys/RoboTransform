from __future__ import annotations

from robotransform.aadl.model import TypeReference
from robotransform.frontend.names import aadl_id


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


class TypeResolver:
    """Retain structured type shapes while resolving local classifiers."""

    def __init__(self, local_type_names):
        self.local_type_names = local_type_names

    def _scalar(self, robo_type: object) -> str:
        typename = str(robo_type)
        short_name = typename.split("::")[-1]
        if short_name in self.local_type_names:
            return aadl_id(short_name)
        return type_to_aadl_type(robo_type)

    def reference(self, robo_type: object) -> TypeReference | str:
        shape = self._shape(robo_type)
        if shape is not None:
            shape_name, payload = shape
            if shape_name == "sequence":
                element_type = self.reference(payload)
                return TypeReference(
                    name=str(element_type),
                    collection_kind="sequence",
                    element_type=element_type,
                    source=str(robo_type),
                )
            if shape_name == "product":
                element_types = [self.reference(part) for part in payload]
                return TypeReference(
                    name=str(element_types[0]) if element_types else self._scalar(robo_type),
                    collection_kind="product",
                    element_types=element_types,
                    source=str(robo_type),
                )
            if shape_name == "vector":
                base_type, size = payload
                element_type = self.reference(base_type)
                return TypeReference(
                    name=str(element_type),
                    collection_kind="vector",
                    element_type=element_type,
                    dimensions=[size],
                    source=str(robo_type),
                )
            if shape_name == "matrix":
                base_type, rows, columns = payload
                element_type = self.reference(base_type)
                return TypeReference(
                    name=str(element_type),
                    collection_kind="matrix",
                    element_type=element_type,
                    dimensions=[rows, columns],
                    source=str(robo_type),
                )
        return self._scalar(robo_type)

    def _shape(self, robo_type: object) -> tuple[str, object] | None:
        if robo_type is None:
            return None
        cls_name = robo_type.__class__.__name__
        if cls_name == "Type":
            return self._shape(getattr(robo_type, "source", None))
        if cls_name == "FunctionType":
            return self._shape(getattr(robo_type, "source", None))
        if cls_name == "ProductType":
            types = getattr(robo_type, "types", []) or []
            if len(types) > 1:
                return "product", types
            if len(types) == 1:
                return self._shape(types[0])
            return None
        if cls_name == "VectorType":
            return self._shape(getattr(robo_type, "source", None))
        if cls_name == "TypeRef":
            return self._shape(getattr(robo_type, "type", None))
        if cls_name == "SeqType":
            return "sequence", getattr(robo_type, "domain", None)
        if cls_name == "VectorDef":
            return "vector", (
                getattr(robo_type, "base", None),
                self._integer(getattr(robo_type, "size", None)),
            )
        if cls_name == "MatrixDef":
            return "matrix", (
                getattr(robo_type, "base", None),
                self._integer(getattr(robo_type, "rows", None)),
                self._integer(getattr(robo_type, "columns", None)),
            )
        return None

    def _integer(self, value: object) -> int | None:
        raw_value = getattr(value, "value", value)
        if isinstance(raw_value, int):
            return raw_value
        try:
            return int(str(raw_value))
        except (TypeError, ValueError):
            return None
