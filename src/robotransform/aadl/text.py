"""Read the structural declarations emitted by RoboTransform."""

import re

from . import model as aadl

_NAME = r"\w+(?:::\w+)?"
_CATEGORY = r"system|process|thread|data|processor|bus|device|memory|virtual_processor|virtual_bus"
_CLASSIFIER = re.compile(rf"({_CATEGORY})(?: (implementation))? ({_NAME})(?:\.(\w+))?(?: extends ({_NAME}))?")
_PORT = re.compile(rf"(\w+): (in out|in|out) (event data|event|data) port(?: (.+))?;")
_ACCESS = re.compile(rf"(\w+): (provides|requires) (data|subprogram) access(?: (.+))?;")
_SUBCOMPONENT = re.compile(rf"(\w+): ({_CATEGORY}|subprogram) ({_NAME})(?:\.(\w+))?;")
_CONNECTION = re.compile(r"(\w+): (\w+) ([\w.]+) (<->|->) ([\w.]+);")
_MODE = re.compile(r"(\w+): (initial )?mode;")


def read_package(source):
    """Import the supported textual projection, including annex states and edges."""
    lines = iter(line.strip() for line in source.splitlines())
    header = re.fullmatch(r"package (\w+)", next(lines, ""))
    if header is None:
        raise ValueError("Expected a generated AADL package declaration")
    package = aadl.AADLPackage(header[1])
    visibility = "public"
    for line in lines:
        if not line or line.startswith("--"):
            continue
        if line == f"end {package.name};":
            return package
        if line in {"public", "private"}:
            visibility = line
        elif line.startswith("with "):
            package.with_packages.extend(line[5:-1].split(", "))
        elif line.startswith("subprogram "):
            # Lowered by the navigation Annex compiler using the parameter directions.
            end = f"end {line.split()[1]};"
            for item in lines:
                if item == end:
                    break
        elif match := _CLASSIFIER.fullmatch(line):
            category, implementation, name, suffix, extends = match.groups()
            if implementation:
                cls = {"system": aadl.SystemImplementation, "process": aadl.ProcessImplementation,
                       "thread": aadl.ThreadImplementation}.get(category)
                name_with_suffix = f"{name}.{suffix}"
                item = cls(name_with_suffix, name) if cls else aadl.ComponentImplementation(name_with_suffix, category, name)
                getattr(package, f"{visibility}_implementations")[item.name] = item
            else:
                item = aadl.ComponentType(name, category, extends=extends)
                getattr(package, f"{visibility}_types")[item.name] = item
            _read_classifier(lines, item)
        elif line.startswith("data "):
            # Legacy projections can use RoboChart type expressions as data names.
            name = line.removeprefix("data ")
            item = aadl.ComponentType(name, "data")
            getattr(package, f"{visibility}_types")[name] = item
            _read_classifier(lines, item)
        else:
            raise ValueError(f"{package.name}: unexpected declaration {line!r}")
    raise ValueError(f"{package.name}: missing end declaration")


def _read_classifier(lines, item):
    section = None
    for line in lines:
        if not line or line.startswith("--"):
            continue
        if line == f"end {item.name};":
            return
        if line in {"features", "subcomponents", "connections", "modes", "properties"}:
            section = line
        elif line == "annex behavior_specification {**":
            item.behavior = _read_annex(lines)
        elif section == "properties":
            continue
        elif section == "features" and (match := _PORT.fullmatch(line)):
            name, direction, kind, classifier = match.groups()
            item.features[name] = aadl.Port(name, direction, kind.replace(" ", "_"), classifier)
        elif section == "features" and (match := _ACCESS.fullmatch(line)):
            name, direction, kind, classifier = match.groups()
            if kind == "data":
                item.data_fields.append(aadl.DataField(name, classifier, direction))
            else:
                item.features[name] = aadl.SubprogramAccess(name, direction, classifier)
        elif section == "subcomponents" and (match := _SUBCOMPONENT.fullmatch(line)):
            name, kind, classifier, implementation = match.groups()
            if kind != "subprogram":
                item.subcomponents[name] = aadl.Subcomponent(name, kind, classifier, implementation)
        elif section == "connections" and (match := _CONNECTION.fullmatch(line)):
            name, kind, source, arrow, destination = match.groups()
            item.connections.append(aadl.Connection(name, _endpoint(source), _endpoint(destination), arrow == "<->", kind))
        elif section == "modes" and (match := _MODE.fullmatch(line)):
            item.modes.append(aadl.Mode(match[1], bool(match[2])))
        else:
            raise ValueError(f"{item.name}: unsupported {section} declaration {line!r}")
    raise ValueError(f"{item.name}: missing end declaration")


def _endpoint(text):
    component, _, feature = text.rpartition(".")
    return aadl.ConnectionEndpoint(feature, component or None)


def _read_annex(lines):
    section = None
    model = aadl.BehaviorSpecification()
    for line in lines:
        if line == "**};":
            return model
        if line in {"variables", "states", "transitions"}:
            section = line
        elif section in {"variables", "states"} and line and not line.startswith("--"):
            names, value = line.removesuffix(";").split(": ", 1)
            for name in names.split(", "):
                if section == "variables":
                    model.variables.append(aadl.BehaviorVariable(name, value))
                else:
                    flags = value.split()
                    initial = "initial" in flags
                    model.states.append(aadl.BehaviorState(name, initial, "final" in flags))
                    if initial:
                        model.initial_state = name
        elif section == "transitions" and (match := re.match(r"\w+: (\w+) -\[(.*?)\]-> (\w+)", line)):
            source, guard, destination = match.groups()
            dispatch = []
            while guard.startswith("on dispatch "):
                event, _, guard = guard.removeprefix("on dispatch ").partition(" and ")
                dispatch.append(event)
            condition = (aadl.ElseGuard(dispatch) if guard == "else" else
                         aadl.ConditionGuard(guard or None, dispatch) if guard or dispatch else None)
            model.transitions.append(aadl.BehaviorTransition(source, destination, condition))
    raise ValueError("Unterminated Behaviour Annex")
