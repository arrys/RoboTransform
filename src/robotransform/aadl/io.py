"""Versioned, lossless interchange for the AADL intermediate model.

The readable AADL projection is intended for architecture tooling. This format
also retains the behavioral extensions and type shapes needed for execution.
Only explicitly registered AADL value types can cross the stage boundary.
"""
from __future__ import annotations

import json
import types
from dataclasses import fields, is_dataclass
from pathlib import Path
from typing import Literal, Union, get_args, get_origin, get_type_hints

import robotransform.aadl.model as aadl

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
