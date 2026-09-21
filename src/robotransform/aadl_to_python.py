from __future__ import annotations

import hashlib
import json
import keyword
import re
from dataclasses import dataclass, fields, is_dataclass
from pathlib import Path
from typing import Iterable

from robotransform.aadl import (
    AADLPackage,
    Action,
    Assignment,
    BehaviorTransition,
    CallOperation,
    ComponentImplementation,
    ComponentType,
    ConditionGuard,
    ConnectionEndpoint,
    ElseGuard,
    Guard,
    If,
    Port,
    Receive,
    ResetClock,
    Send,
    Sequence,
    Skip,
    Subcomponent,
    SubprogramAccess,
    TypeReference,
    Wait,
)
from robotransform.aadl_io import load_aadl
from robotransform.expressions.compiler import compile_expression, compile_target
from robotransform.runtime_codegen import runtime_files


@dataclass(frozen=True)
class PythonCodegenOptions:
    runtime_module: str = "runtime"
    operation_placeholders: bool = False


TypeRegistry = dict[tuple[str, str], list[tuple[AADLPackage, ComponentType]]]
TypeBindings = dict[tuple[str, str, str], str]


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
    options = options or PythonCodegenOptions()
    if not options.runtime_module.isidentifier() or keyword.iskeyword(options.runtime_module):
        raise ValueError("The runtime module must be a Python identifier.")
    module_names = [_module_name(package.name) for package in packages]
    if len(set(module_names)) != len(module_names) or options.runtime_module in module_names:
        raise ValueError("AADL package names collide with each other or the runtime module.")
    known_types: TypeRegistry = {}
    for package in packages:
        for name, component_type in package.public_types.items():
            known_types.setdefault((name, component_type.category), []).append((package, component_type))
    output = runtime_files(options.runtime_module)
    for package in packages:
        output[f"{_module_name(package.name)}.py"] = _render_package(package, options, known_types)
    return output


def _render_package(
    package: AADLPackage,
    options: PythonCodegenOptions,
    known_types: TypeRegistry,
) -> str:
    type_bindings = _type_bindings(package, known_types)
    lines = [
        "from __future__ import annotations",
        "",
        "from dataclasses import dataclass",
        f"from {options.runtime_module} import ActionSpec, EventDataPort, EventPort, GuardSpec, Process, StateSpec, System, ThreadStateMachine, Transition",
    ]
    imports: dict[str, set[str]] = {}
    for type_name, category in _referenced_types(package):
        known = _resolve_external_type(known_types, type_name, category)
        if known is None or known[0] is package:
            continue
        imported_name = _python_identifier(known[1].name)
        binding = type_bindings[_type_key(known)]
        import_spec = imported_name if binding == imported_name else f"{imported_name} as {binding}"
        imports.setdefault(_module_name(known[0].name), set()).add(import_spec)
    for module_name, names in sorted(imports.items()):
        lines.append(f"from {module_name} import {', '.join(sorted(names))}")
    lines.extend(["", ""])
    for component_type in package.public_types.values():
        if component_type.category == "data":
            if component_type.extends and not component_type.data_fields:
                base = _resolve_external_type(known_types, component_type.extends, "data")
                if base is not None:
                    binding = type_bindings.get(_type_key(base), _python_identifier(base[1].name))
                    name = _python_identifier(component_type.name)
                    if name != binding:
                        lines.append(f"{name} = {binding}")
                    continue
            lines.extend(_render_data_type(component_type))
            lines.append("")
    for component_type in package.public_types.values():
        if component_type.category != "data":
            implementation = _find_implementation(package, component_type)
            lines.extend(_render_component(package, component_type, implementation, known_types, type_bindings, options))
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def _render_data_type(component_type: ComponentType) -> list[str]:
    lines = [
        "@dataclass",
        f"class {_python_identifier(component_type.name)}:",
    ]
    if not component_type.data_fields:
        lines.append("    pass")
        return lines
    for data_field in component_type.data_fields:
        lines.append(f"    {_python_identifier(data_field.name)}: {_python_type(data_field.data_type)}")
    return lines


def _render_component(
    package: AADLPackage,
    component_type: ComponentType,
    implementation: ComponentImplementation | None,
    known_types: TypeRegistry,
    type_bindings: TypeBindings,
    options: PythonCodegenOptions,
) -> list[str]:
    class_name = _python_identifier(component_type.name)
    base_class = {
        "system": "System",
        "process": "Process",
        "thread": "ThreadStateMachine",
    }.get(component_type.category, "object")
    subprograms = [feature for feature in component_type.features.values() if isinstance(feature, SubprogramAccess)]
    constructor_parameters = "self, operations: dict[str, object] | None = None" if subprograms else "self"
    lines = [f"class {class_name}({base_class}):", f"    def __init__({constructor_parameters}):"]
    if component_type.category == "thread" and implementation and implementation.behavior:
        initial_state = _initial_state(implementation)
        transitions = [_transition_literal(transition) for transition in implementation.behavior.transitions]
        lines.append(f"        super().__init__({initial_state!r}, [")
        for transition in transitions:
            lines.append(f"            {transition},")
        lines.append("        ], states=[")
        for state in implementation.behavior.states:
            entry_actions = ", ".join(_action_literal(action) for action in state.entry_actions)
            exit_actions = ", ".join(_action_literal(action) for action in state.exit_actions)
            during_actions = ", ".join(_action_literal(action) for action in state.during_actions)
            lines.append(
                f"            StateSpec(name={state.name!r}, entry_actions=[{entry_actions}], "
                f"exit_actions=[{exit_actions}], during_actions=[{during_actions}]),"
            )
        lines.append("        ])")
        data_types = {
            _python_identifier(item.name): _python_identifier(item.name)
            for item in package.public_types.values()
            if item.category == "data"
        }
        for name, category in _referenced_types(package):
            known = _resolve_external_type(known_types, name, category)
            if category == "data" and known:
                binding = type_bindings.get(_type_key(known), _python_identifier(known[1].name))
                data_types[_python_identifier(known[1].name)] = binding
        bindings = ", ".join(f"{name!r}: {binding}" for name, binding in sorted(data_types.items()))
        lines.append(f"        self._expression_types = {{{bindings}}}")
        operations = ", ".join(
            f"{feature.name!r}: self.{_python_identifier(feature.name)}" for feature in subprograms
        )
        lines.append(f"        self._expression_operations = {{{operations}}}")
        for variable in implementation.behavior.variables:
            lines.append(f"        self.{_python_identifier(variable.name)} = {_default_value(variable.data_type)}")
    elif base_class in {"Process", "System"}:
        lines.append("        super().__init__()")
    else:
        lines.append("        pass")
    if subprograms:
        lines.append("        self._operations = operations or {}")

    for feature in component_type.features.values():
        if isinstance(feature, Port):
            initializer = _port_initializer(package, feature, known_types, type_bindings)
            lines.append(f"        self.{_python_identifier(feature.name)} = {initializer}")

    if implementation:
        unresolved_subcomponents: set[str] = set()
        for subcomponent in implementation.subcomponents.values():
            initializer = _subcomponent_initializer(package, subcomponent, known_types, type_bindings)
            if initializer == "None":
                lines.append(
                    f"        # The subcomponent {subcomponent.name!r} is unresolved. "
                    f"The expected type is {subcomponent.category} {subcomponent.component_type!r}."
                )
            lines.append(f"        self.{_python_identifier(subcomponent.name)} = {initializer}")
            if initializer == "None":
                unresolved_subcomponents.add(subcomponent.name)
        for connection in implementation.connections:
            endpoint_components = {
                endpoint.component
                for endpoint in (connection.source, connection.destination)
                if endpoint.component
            }
            if endpoint_components & unresolved_subcomponents:
                unresolved = ", ".join(sorted(endpoint_components & unresolved_subcomponents))
                lines.append(
                    f"        # The connection {connection.name!r} is omitted because "
                    f"these subcomponents are unresolved: {unresolved}."
                )
                continue
            source = _endpoint_expression(connection.source)
            destination = _endpoint_expression(connection.destination)
            if source and destination:
                lines.append(f"        {destination} = {source}")
                if connection.bidirectional:
                    lines.append(f"        {source} = {destination}")

    if component_type.category == "thread" and implementation and implementation.behavior:
        lines.append("        self.enter_initial_state()")

    for feature in subprograms:
        parameters = [
            f"{_python_identifier(parameter.name)}: {_python_type(parameter.data_type)}" for parameter in feature.parameters
        ]
        signature = ", ".join(["self", *parameters])
        return_type = _python_type(feature.return_type) if feature.return_type else "None"
        message = f"The operation {feature.name!r} is not implemented."
        arguments = ", ".join(_python_identifier(parameter.name) for parameter in feature.parameters)
        lines.extend(["", f"    def {_python_identifier(feature.name)}({signature}) -> {return_type}:"])
        if options.operation_placeholders:
            lines.extend([
                f"        # <robotransform:operation name={feature.name!r}>",
                "        # Replace this statement with the operation implementation.",
                f"        raise NotImplementedError({message!r})",
                "        # </robotransform:operation>",
            ])
        else:
            lines.extend([
                f"        operation = self._operations.get({feature.name!r})",
                "        if not callable(operation):",
                f"            raise NotImplementedError({message!r})",
                f"        return operation({arguments})",
            ])

    return lines


def _subcomponent_initializer(
    package: AADLPackage,
    subcomponent: Subcomponent,
    known_types: TypeRegistry,
    type_bindings: TypeBindings,
) -> str:
    component_type = _local_component_type_name(subcomponent.component_type)
    resolved_type = package.public_types.get(component_type)
    known = _resolve_external_type(known_types, subcomponent.component_type, subcomponent.category)
    if resolved_type is None and known:
        resolved_type = known[1]
    if resolved_type is None or resolved_type.category != subcomponent.category:
        return "None"
    binding = (
        _python_identifier(component_type)
        if known is None or known[0] is package
        else type_bindings[_type_key(known)]
    )
    return f"{binding}()"


def _referenced_types(package: AADLPackage) -> set[tuple[str, str]]:
    names: set[tuple[str, str]] = set()
    for component_type in package.public_types.values():
        if component_type.extends:
            names.add((component_type.extends, component_type.category))
        for field in component_type.data_fields:
            names.add((str(field.data_type), "data"))
        for feature in component_type.features.values():
            if isinstance(feature, Port) and feature.data_type:
                names.add((str(feature.data_type), "data"))
            elif isinstance(feature, SubprogramAccess):
                names.update(
                    (str(parameter.data_type), "data")
                    for parameter in feature.parameters
                )
                if feature.return_type:
                    names.add((str(feature.return_type), "data"))
    for implementation in package.public_implementations.values():
        if implementation.behavior:
            names.update(
                (str(variable.data_type), "data")
                for variable in implementation.behavior.variables
            )
        names.update(
            (subcomponent.component_type, subcomponent.category)
            for subcomponent in implementation.subcomponents.values()
        )
    return names


def _type_key(known: tuple[AADLPackage, ComponentType]) -> tuple[str, str, str]:
    return known[0].name, known[1].name, known[1].category


def _type_bindings(package: AADLPackage, known_types: TypeRegistry) -> TypeBindings:
    resolved = {
        _type_key(known): known
        for reference, category in _referenced_types(package)
        if (known := _resolve_external_type(known_types, reference, category)) and known[0] is not package
    }
    name_counts: dict[str, int] = {}
    for _, component_type in resolved.values():
        name = _python_identifier(component_type.name)
        name_counts[name] = name_counts.get(name, 0) + 1
    return {
        key: (
            _python_identifier(component_type.name)
            if name_counts[_python_identifier(component_type.name)] == 1
            else _python_identifier(f"{source_package.name}_{component_type.name}")
        )
        for key, (source_package, component_type) in resolved.items()
    }


def _module_name(package_name: str) -> str:
    name = _python_identifier(package_name).lower()
    return "robo_types" if name == "types" else name


def _port_initializer(
    package: AADLPackage,
    port: Port,
    known_types: TypeRegistry,
    type_bindings: TypeBindings,
) -> str:
    if port.port_category != "event_data":
        return f"EventPort({port.name!r})"
    expected_type = _runtime_type_expression(package, port.data_type, known_types, type_bindings)
    return f"EventDataPort({port.name!r}, expected_type={expected_type})"


def _runtime_type_expression(
    package: AADLPackage,
    aadl_type: TypeReference | str | None,
    known_types: TypeRegistry,
    type_bindings: TypeBindings,
) -> str:
    if aadl_type is None:
        return "None"
    python_type = _python_type(aadl_type)
    if python_type in {"bool", "float", "int", "str"}:
        return python_type
    local_type = _local_component_type_name(str(aadl_type))
    component_type = package.public_types.get(local_type)
    known = _resolve_external_type(known_types, str(aadl_type), "data")
    if component_type is None and known:
        component_type = known[1]
    if component_type and component_type.category == "data":
        return (
            _python_identifier(local_type)
            if known is None or known[0] is package
            else type_bindings[_type_key(known)]
        )
    return "None"


def _local_component_type_name(component_type: str) -> str:
    return str(component_type).split("::")[-1]


def _resolve_external_type(
    known_types: TypeRegistry,
    reference: str,
    category: str,
) -> tuple[AADLPackage, ComponentType] | None:
    parts = str(reference).split("::")
    candidates = known_types.get((parts[-1], category), [])
    if len(parts) > 1:
        candidates = [item for item in candidates if item[0].name == parts[-2]]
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
        parents = known_types.get((parts[-1], "data"), [])
        if len(parts) > 1:
            parents = [item for item in parents if item[0].name == parts[-2]]
        if len(parents) != 1:
            break
        known = parents[0]
    return known


def _endpoint_expression(endpoint: ConnectionEndpoint | str) -> str:
    if isinstance(endpoint, ConnectionEndpoint):
        feature = _python_identifier(endpoint.feature)
        if endpoint.component:
            return f"self.{_python_identifier(endpoint.component)}.{feature}"
        return f"self.{feature}"
    parts = str(endpoint).split(".", 1)
    if len(parts) == 2:
        return f"self.{_python_identifier(parts[0])}.{_python_identifier(parts[1])}"
    return f"self.{_python_identifier(str(endpoint))}"


def _find_implementation(package: AADLPackage, component_type: ComponentType) -> ComponentImplementation | None:
    for implementation in package.public_implementations.values():
        if implementation.type_name == component_type.name:
            return implementation
    return None


def _initial_state(implementation: ComponentImplementation) -> str | None:
    if not implementation.behavior:
        return None
    if implementation.behavior.initial_state:
        return implementation.behavior.initial_state
    for state in implementation.behavior.states:
        if state.initial:
            return state.name
    return implementation.behavior.states[0].name if implementation.behavior.states else None


def _transition_literal(transition: BehaviorTransition) -> str:
    guard = _guard_literal(transition.guard)
    actions = [_action_literal(action) for action in transition.actions]
    return (
        "Transition("
        f"source={transition.source!r}, "
        f"destination={transition.destination!r}, "
        f"guard={guard}, "
        f"actions=[{', '.join(actions)}], "
        f"deadline={_expression_callable(transition.deadline)}, "
        f"resets={transition.resets!r}"
        ")"
    )


def _python_identifier(value: str) -> str:
    clean = re.sub(r"\W", "_", str(value))
    if not clean or clean[0].isdigit():
        clean = f"_{clean}"
    if keyword.iskeyword(clean):
        clean += "_"
    return clean


def _guard_literal(guard: Guard | None) -> str:
    if guard is None:
        return "None"
    if not isinstance(guard, (ConditionGuard, ElseGuard)):
        raise TypeError("Expected a structural guard.")
    predicates = []
    for event in guard.dispatch_events:
        if not event.isidentifier():
            raise ValueError(f"Invalid dispatch event: {event!r}")
        predicates.append(f"_ctx._has_event({event!r})")
    if isinstance(guard, ConditionGuard) and guard.condition is not None:
        predicates.append(_expression_value(guard.condition))
    predicate = ' and '.join(f'({item})' for item in predicates) or 'True'
    return (f"GuardSpec(expression={guard.to_expression()!r}, "
            f"predicate=lambda _ctx: {predicate}, otherwise={isinstance(guard, ElseGuard)!r}, "
            f"events={guard.dispatch_events!r})")


def _expression_value(source: str) -> str:
    return f"({compile_expression(source)})(_ctx._expression_names())"


def _expression_callable(source: str | None) -> str:
    return 'None' if source is None else f"lambda _ctx: {_expression_value(source)}"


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


def _action_literal(action: Action) -> str:
    effect = _action_effect(action)
    return (f"ActionSpec(text={action.to_aadl()!r}, source={action.source!r}, "
            f"effect=lambda _ctx: {effect}, key={_action_key(action)!r}, "
            f"deadline={_expression_callable(action.deadline)})")


def _action_effect(action: Action) -> str:
    if isinstance(action, Assignment):
        effect = f"({compile_target(action.target)})(_ctx, {_expression_value(action.value)})"
    elif isinstance(action, Send):
        value = 'None' if action.value is None else _expression_value(action.value)
        effect = f"_ctx._send({action.port!r}, {value})"
    elif isinstance(action, Receive):
        effect = f"_ctx._receive({action.port!r}, {compile_target(action.target)})"
    elif isinstance(action, CallOperation):
        arguments = ', '.join(_expression_value(arg) for arg in action.arguments)
        effect = f"_ctx._invoke({action.name.replace('::', '__')!r}, [{arguments}])"
    elif isinstance(action, Wait):
        effect = f"_ctx.clock.sleep(float({_expression_value(action.duration)}))"
    elif isinstance(action, ResetClock):
        effect = f"_ctx._reset_clock({action.name!r})"
    elif isinstance(action, If):
        then_actions = ', '.join(_action_literal(item) for item in action.then_actions)
        else_actions = ', '.join(_action_literal(item) for item in action.else_actions)
        effect = f"_ctx._apply_actions([{then_actions}] if {_expression_value(action.condition)} else [{else_actions}])"
    elif isinstance(action, Sequence):
        nested_actions = ', '.join(_action_literal(item) for item in action.actions)
        effect = f"_ctx._apply_actions([{nested_actions}])" if nested_actions else 'None'
    elif isinstance(action, Skip):
        effect = 'None'
    else:
        raise TypeError(f"Unsupported action type: {type(action).__name__}")
    return effect


def compile_action_function(actions: Iterable[Action], name: str = 'execute') -> str:
    """Emit an executable function with native control flow and no ActionSpec.

    The argument is a runtime ThreadStateMachine context. Leaf effects share the
    deployment generator's expression, assignment, port and operation lowering.
    Deadlines are evaluated before their action and checked after completion,
    matching ThreadStateMachine._apply_action (including partial effects).
    """
    if not name.isidentifier() or keyword.iskeyword(name):
        raise ValueError(f'Invalid action function name: {name!r}')
    lines = [f'def {name}(_ctx):']
    next_deadline = 0

    def emit(items, indent):
        nonlocal next_deadline
        items = list(items)
        if not items:
            lines.append(indent + 'pass')
        for action in items:
            deadline_id = next_deadline
            if action.deadline is not None:
                next_deadline += 1
                lines.append(indent + f'_deadline_{deadline_id} = float({_expression_value(action.deadline)})')
                lines.append(indent + f'_started_{deadline_id} = _ctx.clock.now()')
            if isinstance(action, If):
                lines.append(indent + f'if {_expression_value(action.condition)}:')
                emit(action.then_actions, indent + '    ')
                if action.else_actions:
                    lines.append(indent + 'else:')
                    emit(action.else_actions, indent + '    ')
            elif isinstance(action, Sequence):
                emit(action.actions, indent)
            elif isinstance(action, Skip):
                lines.append(indent + 'pass')
            else:
                lines.append(indent + _action_effect(action))
            if action.deadline is not None:
                lines.append(indent + f'if _ctx.clock.now() - _started_{deadline_id} > _deadline_{deadline_id}:')
                lines.append(indent + "    raise TimeoutError('The action exceeded its deadline.')")

    emit(actions, '    ')
    return '\n'.join(lines) + '\n'


def _python_type(aadl_type: TypeReference | str) -> str:
    if isinstance(aadl_type, TypeReference):
        if aadl_type.collection_kind == "sequence":
            element_type = aadl_type.element_type or aadl_type.name
            return f"list[{_python_type(element_type)}]"
        if aadl_type.collection_kind == "product":
            element_types = aadl_type.element_types or [aadl_type.name]
            return f"tuple[{', '.join(_python_type(element_type) for element_type in element_types)}]"
        if aadl_type.collection_kind == "vector":
            element_type = aadl_type.element_type or aadl_type.name
            return f"list[{_python_type(element_type)}]"
        if aadl_type.collection_kind == "matrix":
            element_type = aadl_type.element_type or aadl_type.name
            return f"list[list[{_python_type(element_type)}]]"
    type_name = str(aadl_type)
    mapping = {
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
    if type_name in mapping:
        return mapping[type_name]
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
