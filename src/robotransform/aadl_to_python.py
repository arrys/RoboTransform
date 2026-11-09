"""Generate rpclpy nodes from the lossless AADL intermediate model."""
from __future__ import annotations

import hashlib
import json
import keyword
import re
import sys
from dataclasses import dataclass, fields, is_dataclass
from pathlib import Path
from typing import Iterable

from robotransform.aadl import AADLPackage, Action, ComponentType, TypeReference
from robotransform.aadl_io import load_aadl


@dataclass(frozen=True)
class PythonCodegenOptions:
    operation_placeholders: bool = False


TypeRegistry = dict[tuple[str, str], list[tuple[AADLPackage, ComponentType]]]


def generate_python_from_aadl(
    aadl_input: AADLPackage | Iterable[AADLPackage] | Path | str,
    options: PythonCodegenOptions | None = None,
) -> dict[str, str]:
    if isinstance(aadl_input, (Path, str)):
        packages = load_aadl(aadl_input)
    else:
        packages = [aadl_input] if isinstance(aadl_input, AADLPackage) else list(aadl_input)
    if not all(isinstance(package, AADLPackage) for package in packages):
        raise TypeError("Python generation accepts only an AADL model or model.aadl.json path.")
    names = [_module_name(package.name) for package in packages]
    if len(set(names)) != len(names):
        raise ValueError("AADL package names collide in generated Python modules.")
    from robotransform.rpclpy_codegen import generate

    return generate(packages, options or PythonCodegenOptions())



def _render_data_type(component_type: ComponentType, resolve_type=None, decorator="dataclass", builtin_prefix="") -> list[str]:
    lines = [
        "@" + decorator,
        f"class {_python_identifier(component_type.name)}:",
    ]
    if not component_type.data_fields:
        lines.append("    pass")
        return lines
    for data_field in component_type.data_fields:
        lines.append(f"    {_python_identifier(data_field.name)}: {_python_type(data_field.data_type, resolve_type, builtin_prefix)}")
    return lines


def _type_key(known: tuple[AADLPackage, ComponentType]) -> tuple[str, str, str]:
    return known[0].name, known[1].name, known[1].category


def _module_name(package_name: str) -> str:
    name = _python_identifier(package_name).lower()
    return "robo_" + name if name in sys.stdlib_module_names or name in {'rpclpy', 'redis'} else name


def _resolve_external_type(
    known_types: TypeRegistry,
    reference: str,
    category: str,
    package: AADLPackage | None = None,
) -> tuple[AADLPackage, ComponentType] | None:
    parts = str(reference).split("::")
    candidates = [item for item in known_types.get((parts[-1], category), [])
                  if item[0] is package or item[0].public_types.get(item[1].name) is item[1]]
    if len(parts) > 1:
        candidates = [item for item in candidates if item[0].name == parts[-2]]
    elif package is not None:
        local = [item for item in candidates if item[0] is package]
        candidates = local or candidates
    if len(candidates) != 1:
        return None
    known = candidates[0]
    visited = set()
    while known[1].category == "data" and known[1].extends and not known[1].data_fields:
        key = _type_key(known)
        if key in visited:
            raise ValueError(f"Cyclic AADL data classifier extension: {reference}")
        visited.add(key)
        parts = known[1].extends.split("::")
        parents = [item for item in known_types.get((parts[-1], "data"), [])
                   if item[0] is known[0] or item[0].public_types.get(item[1].name) is item[1]]
        if len(parts) > 1:
            parents = [item for item in parents if item[0].name == parts[-2]]
        else:
            local = [item for item in parents if item[0] is known[0]]
            parents = local or parents
        if len(parents) != 1:
            break
        known = parents[0]
    return known


def _python_identifier(value: str) -> str:
    clean = re.sub(r"\W", "_", str(value))
    if not clean or clean[0].isdigit():
        clean = f"_{clean}"
    if keyword.iskeyword(clean):
        clean += "_"
    return clean


def _action_key(action: Action) -> str:
    def semantic(value):
        if is_dataclass(value):
            return {"$type": type(value).__name__, **{
                item.name: semantic(getattr(value, item.name))
                for item in fields(value) if item.name not in {'text', 'source'}
            }}
        if isinstance(value, list):
            return [semantic(item) for item in value]
        return value
    return hashlib.sha256(json.dumps(semantic(action), sort_keys=True).encode()).hexdigest()[:20]


_PRIMITIVE_TYPES = {
    "Base_Types::Boolean": "bool",
    "Base_Types::Float": "float",
    "Base_Types::Float_32": "float",
    "Base_Types::Float_64": "float",
    "Base_Types::Integer": "int",
    "Base_Types::Integer_8": "int",
    "Base_Types::Integer_16": "int",
    "Base_Types::Integer_32": "int",
    "Base_Types::Integer_64": "int",
    "Base_Types::Natural": "int",
    "Base_Types::Unsigned_8": "int",
    "Base_Types::Unsigned_16": "int",
    "Base_Types::Unsigned_32": "int",
    "Base_Types::Unsigned_64": "int",
    "Base_Types::String": "str",
    "Base_Types::Character": "str",
}



def _python_type(aadl_type: TypeReference | str, resolve_type=None, builtin_prefix="") -> str:
    if isinstance(aadl_type, TypeReference):
        if aadl_type.collection_kind == "sequence":
            element_type = aadl_type.element_type or aadl_type.name
            return f"{builtin_prefix}list[{_python_type(element_type, resolve_type, builtin_prefix)}]"
        if aadl_type.collection_kind == "product":
            element_types = aadl_type.element_types or [aadl_type.name]
            return f"{builtin_prefix}tuple[{', '.join(_python_type(element_type, resolve_type, builtin_prefix) for element_type in element_types)}]"
        if aadl_type.collection_kind == "vector":
            element_type = aadl_type.element_type or aadl_type.name
            return f"{builtin_prefix}list[{_python_type(element_type, resolve_type, builtin_prefix)}]"
        if aadl_type.collection_kind == "matrix":
            element_type = aadl_type.element_type or aadl_type.name
            return f"{builtin_prefix}list[{builtin_prefix}list[{_python_type(element_type, resolve_type, builtin_prefix)}]]"
    type_name = str(aadl_type)
    if type_name in _PRIMITIVE_TYPES:
        return builtin_prefix + _PRIMITIVE_TYPES[type_name]
    if resolve_type is not None:
        return resolve_type(type_name)
    if "::" in type_name:
        type_name = type_name.split("::")[-1]
    return _python_identifier(type_name)


def _default_value(aadl_type: TypeReference | str) -> str:
    python_type = _python_type(aadl_type)
    return {
        "bool": "False",
        "float": "0.0",
        "int": "0",
        "str": "''",
    }.get(python_type, "None")
