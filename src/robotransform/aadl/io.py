"""Versioned, lossless interchange for the AADL intermediate model.

The readable AADL projection is intended for architecture tooling. This format
also retains the behavioral extensions and type shapes needed for execution.
Only explicitly registered AADL value types can cross the stage boundary.
"""
from __future__ import annotations

import json
import re
import types
from dataclasses import fields, is_dataclass
from pathlib import Path
from typing import Literal, Union, get_args, get_origin, get_type_hints

import robotransform.aadl.model as aadl
from robotransform.aadl.text import read_package

SCHEMA = "robotransform.aadl"
VERSION = 3
_TYPES = {
    cls.__name__: cls for cls in (
        aadl.AADLPackage, aadl.Mode, aadl.Port, aadl.SubprogramAccess,
        aadl.SubprogramParameter, aadl.TypeReference, aadl.DataField,
        aadl.Subcomponent, aadl.ConnectionEndpoint, aadl.Connection,
        aadl.ComponentType, aadl.ConditionGuard, aadl.ElseGuard, aadl.If, aadl.Sequence, aadl.Skip,
        aadl.BehaviorVariable, aadl.BehaviorState, aadl.BehaviorTransition,
        aadl.BehaviorSpecification, aadl.ComponentImplementation,
        aadl.ThreadImplementation, aadl.ProcessImplementation, aadl.SystemImplementation,
        aadl.Assignment, aadl.Send, aadl.Receive, aadl.CallOperation, aadl.Wait, aadl.ResetClock,
        aadl.OperationBody,
    )
}


class AADLModelError(ValueError):
    """An interchange document is invalid or uses an unsupported schema."""


def _encode(value):
    if is_dataclass(value):
        if type(value) not in _TYPES.values():
            raise AADLModelError(f"Not an AADL model value: {type(value).__name__}")
        return {"$type": type(value).__name__, **{f.name: _encode(getattr(value, f.name)) for f in fields(value)}}
    if isinstance(value, dict):
        return {key: _encode(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_encode(item) for item in value]
    if value is None or type(value) in (bool, int, float, str):
        return value
    raise AADLModelError(f"Not an AADL model value: {type(value).__name__}")


def _matches(value, annotation):
    if annotation is object:
        return True
    origin, args = get_origin(annotation), get_args(annotation)
    if origin in (Union, types.UnionType):
        return any(_matches(value, item) for item in args)
    if origin is Literal:
        return value in args
    if origin is list:
        return isinstance(value, list) and all(_matches(item, args[0]) for item in value)
    if origin is dict:
        return isinstance(value, dict) and all(_matches(k, args[0]) and _matches(v, args[1]) for k, v in value.items())
    return isinstance(value, annotation)


def _decode(value):
    if isinstance(value, list):
        return [_decode(item) for item in value]
    if not isinstance(value, dict):
        return value
    if "$type" not in value:
        return {key: _decode(item) for key, item in value.items()}
    cls = _TYPES.get(value["$type"])
    if cls is None:
        raise AADLModelError(f"Unknown AADL value type: {value['$type']!r}")
    expected = {f.name for f in fields(cls)}
    actual = value.keys() - {"$type"}
    # Older version 3 documents predate operation bodies and initial actions.
    for model_class, field, default in (
        (aadl.AADLPackage, "operations", {}),
        (aadl.BehaviorSpecification, "initial_actions", []),
    ):
        if cls is model_class and field not in actual:
            value = {**value, field: default}
            actual = actual | {field}
    if actual != expected:
        raise AADLModelError(f"Invalid {cls.__name__} fields: missing {expected - actual}, extra {actual - expected}")
    decoded = {key: _decode(item) for key, item in value.items() if key != "$type"}
    for name, annotation in get_type_hints(cls).items():
        if not _matches(decoded[name], annotation):
            raise AADLModelError(f"Invalid value for {cls.__name__}.{name}")
    instance = cls(**{f.name: decoded[f.name] for f in fields(cls) if f.init})
    for f in fields(cls):
        if not f.init and decoded[f.name] != getattr(instance, f.name):
            raise AADLModelError(f"Invalid fixed value for {cls.__name__}.{f.name}")
    return instance


def dumps_aadl(packages: list[aadl.AADLPackage]) -> str:
    """Serialize an AADL model deterministically, without Python/RoboChart objects."""
    if not all(isinstance(package, aadl.AADLPackage) for package in packages):
        raise AADLModelError("The stage boundary accepts only AADL packages.")
    return json.dumps({"schema": SCHEMA, "version": VERSION, "packages": _encode(packages)}, indent=2) + "\n"


def loads_aadl(source: str) -> list[aadl.AADLPackage]:
    """Read and validate an AADL interchange document. Never imports source models."""
    try:
        document = json.loads(source)
    except json.JSONDecodeError as error:
        raise AADLModelError(f"Invalid AADL model JSON: {error}") from error
    if (not isinstance(document, dict) or document.get("schema") != SCHEMA
            or type(document.get("version")) is not int or document["version"] != VERSION):
        raise AADLModelError(f"Expected {SCHEMA} schema version {VERSION}.")
    if set(document) != {"schema", "version", "packages"}:
        raise AADLModelError("Invalid AADL document fields.")
    packages = _decode(document["packages"])
    if not isinstance(packages, list) or not all(isinstance(item, aadl.AADLPackage) for item in packages):
        raise AADLModelError("Expected a list of AADL packages.")
    if len({package.name for package in packages}) != len(packages):
        raise AADLModelError("Duplicate AADL package names.")
    for package in packages:
        for implementation in (*package.public_implementations.values(), *package.private_implementations.values()):
            behavior = implementation.behavior
            if behavior is None:
                continue
            location = f"{package.name}::{implementation.name}"
            states = {state.name for state in behavior.states}
            if len(states) != len(behavior.states):
                raise AADLModelError(f"{location}: duplicate state names")
            if behavior.initial_state is not None and behavior.initial_state not in states:
                raise AADLModelError(f"{location}: unknown initial state {behavior.initial_state}")
            for transition in behavior.transitions:
                if transition.source not in states or transition.destination not in states:
                    raise AADLModelError(
                        f"{location}: transition {transition.source} -> {transition.destination} references an unknown state"
                    )
    return packages


def load_aadl(path: str | Path) -> list[aadl.AADLPackage]:
    return loads_aadl(Path(path).read_text(encoding="utf-8"))


_CODEGEN_PROPERTY_FILE = "RoboTransform_Codegen.aadl"
_PROPERTY_SET = "RoboTransform_Codegen"
_STRING = r'"(?:[^"\\]|\\.)*"'
_EXTRA_RECORD = re.compile(
    rf"\[\s*Location\s*=>\s*({_STRING});\s*Value_Kind\s*=>\s*({_STRING});"
    rf"\s*Text_Value\s*=>\s*({_STRING});\s*\]\s*(?:,\s*|$)"
)
_MISSING = object()


def _pointer(parts):
    return "/" + "/".join(str(part).replace("~", "~0").replace("/", "~1") for part in parts)


def _additional_values(projected, original, path):
    """Emit only values the textual projection does not supply."""
    if type(projected) is type(original) and projected == original:
        return
    if isinstance(original, dict):
        if not isinstance(projected, dict):
            yield _pointer(path), "record", ""
            projected = {}
        for key in sorted(projected.keys() - original.keys()):
            yield _pointer((*path, key)), "remove", ""
        for key, value in original.items():
            yield from _additional_values(projected.get(key, _MISSING), value, (*path, key))
        return
    if isinstance(original, list):
        if not isinstance(projected, list) or len(projected) > len(original):
            yield _pointer(path), "list", ""
            projected = []
        for index, value in enumerate(original):
            before = projected[index] if index < len(projected) else _MISSING
            yield from _additional_values(before, value, (*path, index))
        return
    kind = {type(None): "absent", bool: "boolean", int: "integer", float: "real", str: "string"}[type(original)]
    yield _pointer(path), kind, "" if original is None else str(original)


def _recognised_navigation(package):
    from .legitimate import render_navigation_legitimate
    from .navigation import render_navigation_thread

    return (render_navigation_legitimate(package) if package.name == "Adaptation_Legitimate"
            else render_navigation_thread(package)) is not None


def _without_display_metadata(value):
    if isinstance(value, dict):
        for key, child in value.items():
            value[key] = _without_display_metadata(child)
        kind = value.get("$type")
        if kind in {"BehaviorState", "BehaviorTransition"}:
            value["trace"] = {}
        if kind == "TypeReference":
            value["source"] = None
    elif isinstance(value, list):
        return [_without_display_metadata(item) for item in value]
    return value


def _render_codegen_properties(packages, files):
    extra = []
    profiles = []
    for package in packages:
        projected = _encode(read_package(files[f"{package.name}.aadl"]))
        original = _without_display_metadata(_encode(package))
        if _recognised_navigation(package):
            profiles.append(package.name)
            implementation = f"{package.name}.impl"
            # The executable Annex replaces the RoboChart-level transitions for this backend.
            original["public_implementations"][implementation]["behavior"] = (
                projected["public_implementations"][implementation]["behavior"]
            )
        extra.extend(_additional_values(projected, original, (package.name,)))
    order = ", ".join(json.dumps(package.name) for package in packages)
    profile_list = ", ".join(json.dumps(name) for name in profiles)
    records = ",\n".join(
        f"    [ Location => {json.dumps(path)}; Value_Kind => {json.dumps(kind)}; "
        f"Text_Value => {json.dumps(value)}; ]"
        for path, kind, value in extra
    )
    return (
        f"property set {_PROPERTY_SET} is\n"
        "  Format_Version: constant aadlinteger => 2;\n"
        "  Extra_Entry: type record (\n"
        "    Location: aadlstring;\n"
        "    Value_Kind: aadlstring;\n"
        "    Text_Value: aadlstring;\n"
        "  );\n"
        f"  Package_Order: constant list of aadlstring => ({order});\n"
        f"  Executable_Annexes: constant list of aadlstring => ({profile_list});\n"
        "  Extra_Data: constant list of RoboTransform_Codegen::Extra_Entry => (\n"
        f"{records}\n"
        "  );\n"
        f"end {_PROPERTY_SET};\n"
    )


def render_aadl_bundle(packages: list[aadl.AADLPackage]) -> dict[str, str]:
    """Render native declarations plus properties for code generation extensions."""
    result = {f"{package.name}.aadl": package.to_aadl() + "\n" for package in packages}
    if any(name.casefold() == _CODEGEN_PROPERTY_FILE.casefold() for name in result):
        raise AADLModelError("RoboTransform_Codegen is reserved for the code generation property set")
    result[_CODEGEN_PROPERTY_FILE] = _render_codegen_properties(packages, result)
    return result


def _property_items(source, name, item_type):
    match = re.search(rf"\b{name}:\s*constant list of {item_type}\s*=>\s*\((.*?)\n?\s*\);", source, re.S)
    if not match:
        raise AADLModelError(f"Missing {name} in the code generation property set")
    return match[1].strip()


def _name_properties(text, name):
    items = _property_items(text, name, "aadlstring")
    if items and not re.fullmatch(rf"{_STRING}(?:\s*,\s*{_STRING})*", items):
        raise AADLModelError(f"Invalid {name} property")
    return [json.loads(item) for item in re.findall(_STRING, items)]


def _apply_additional_value(models, pointer, kind, value):
    if not pointer.startswith("/"):
        raise ValueError(f"Invalid property location {pointer!r}")
    parts = [part.replace("~1", "/").replace("~0", "~") for part in pointer[1:].split("/")]
    if len(parts) < 2:
        raise ValueError(f"Invalid property location {pointer!r}")
    target = models
    for part in parts[:-1]:
        target = target[int(part) if isinstance(target, list) else part]
    if kind == "remove":
        del target[parts[-1]]
        return
    decode = {"absent": lambda _: None, "boolean": {"True": True, "False": False}.__getitem__,
              "integer": int, "real": float, "string": str, "record": lambda _: {}, "list": lambda _: []}
    entry = decode[kind](value)
    if isinstance(target, list):
        index = int(parts[-1])
        if index == len(target):
            target.append(entry)
        else:
            target[index] = entry
    else:
        target[parts[-1]] = entry


def load_aadl_bundle(path: Path) -> tuple[list[aadl.AADLPackage], dict[str, str]]:
    """Import AADL declarations and apply native code generation extensions."""
    properties = path / _CODEGEN_PROPERTY_FILE
    if not properties.is_file():
        raise AADLModelError(f"{path}: missing {_CODEGEN_PROPERTY_FILE}; re-export the bundle")
    text = properties.read_text(encoding="utf-8")
    if not re.search(r"\bFormat_Version:\s*constant aadlinteger\s*=>\s*2;", text):
        raise AADLModelError(f"{properties}: unsupported format; re-export the bundle")
    order = _name_properties(text, "Package_Order")
    executable = _name_properties(text, "Executable_Annexes")
    if (not order or len(order) != len(set(order)) or any(not re.fullmatch(r"\w+", name) for name in order)
            or not set(executable) <= set(order)):
        raise AADLModelError(f"{properties}: invalid package names")
    expected = {_CODEGEN_PROPERTY_FILE, *(f"{name}.aadl" for name in order)}
    if {file.name for file in path.glob("*.aadl")} != expected:
        raise AADLModelError(f"{path}: missing or unexpected AADL files")
    sources = {name: (path / f"{name}.aadl").read_text(encoding="utf-8") for name in order}
    models = {name: _encode(read_package(source)) for name, source in sources.items()}
    for name in order:
        if models[name]["name"] != name:
            raise AADLModelError(f"{name}.aadl: package declaration does not match the bundle")
    extra = re.search(
        rf"\bExtra_Data:\s*constant list of {re.escape(_PROPERTY_SET)}::Extra_Entry\s*=>\s*"
        rf"\((.*)\);\s*end {re.escape(_PROPERTY_SET)};\s*$",
        text, re.S,
    )
    if extra is None:
        raise AADLModelError(f"{properties}: missing Extra_Data property")
    items = extra[1].strip()
    offset = 0
    try:
        while offset < len(items):
            match = _EXTRA_RECORD.match(items, offset)
            if not match:
                raise ValueError("Invalid Extra_Data property record")
            _apply_additional_value(models, *(json.loads(item) for item in match.groups()))
            offset = match.end()
    except (ValueError, KeyError, TypeError, IndexError) as error:
        raise AADLModelError(f"{properties}: {error}") from error
    model = json.dumps({"schema": SCHEMA, "version": VERSION, "packages": list(models.values())})
    return loads_aadl(model), {name: sources[name] for name in executable}
