from __future__ import annotations

import json
import re
from pathlib import Path
from typing import TypeAlias

from robotransform.aadl import (
    AADLPackage,
    BehaviorAction,
    BehaviorGuard,
    BehaviorSpecification,
    BehaviorState,
    BehaviorTransition,
    BehaviorVariable,
    ComponentType,
    ConnectionEndpoint,
    DataField,
    Port,
    ProcessImplementation,
    Subcomponent,
    SubprogramAccess,
    SubprogramParameter,
    SystemImplementation,
    ThreadImplementation,
    TypeReference,
)
from robotransform.aadl import (
    Connection as AADLConnection,
)
from robotransform.aadl_behavior import BehaviorRenderer
from robotransform.aadl_messages import render_messages
from robotransform.codegen import PythonCodegenOptions, generate_python_from_aadl
from robotransform.concepts import (
    ControllerDef,
    Event,
    Interface,
    Module,
    Package,
    RoboticPlatformDef,
    StateMachineDef,
    Variable,
)
from robotransform.filters import type_to_aadl_type
from robotransform.names import aadl_id, aadl_name, aadl_qualified_name, unique_name
from robotransform.utils import Store, get_template, parse_robochart

RoboChartInput: TypeAlias = Package | Store | Path | str


def _source_trace(node: object) -> dict[str, object]:
    root = node
    while getattr(root, "parent", None) is not None:
        root = root.parent
    text = str(getattr(root, "_source_text", ""))
    start = int(getattr(node, "_tx_position", 0))
    end = int(getattr(node, "_tx_position_end", start))
    line = text.count("\n", 0, start) + 1
    line_start = text.rfind("\n", 0, start) + 1
    path = getattr(root, "_source_path", None)
    return {
        "source_file": Path(path).name if path else None,
        "source_line": line,
        "source_column": start - line_start + 1,
        "source_start": start,
        "source_end": end,
    }


def robocart_package_to_aadl_full(
    rc_pkg: Package,
    interfaces: dict[str, Interface] | None = None,
    available_packages: set[str] | None = None,
) -> AADLPackage:
    imported_packages = [
        aadl_id(str(import_.name).split("::", 1)[0])
        for import_ in getattr(rc_pkg, "imports", [])
        if available_packages is None or str(import_.name).split("::", 1)[0] in available_packages
    ]
    aadl_pkg = AADLPackage(
        name=aadl_name(rc_pkg.name),
        with_packages=list(dict.fromkeys(["Base_Types", "messages", *imported_packages])),
    )
    behavior_renderer = BehaviorRenderer()
    interfaces = interfaces or {str(interface.name): interface for interface in rc_pkg.interfaces}

    # ---- registries ----
    def register_type(comp_type: ComponentType) -> ComponentType:
        return aadl_pkg.public_types.setdefault(comp_type.name, comp_type)

    def register_impl(comp_impl: ProcessImplementation | ThreadImplementation | SystemImplementation) -> ProcessImplementation | ThreadImplementation | SystemImplementation:
        return aadl_pkg.public_implementations.setdefault(comp_impl.name, comp_impl)

    local_type_names = {str(getattr(t, "name", "")) for t in getattr(rc_pkg, "types", [])}

    # ---- helpers ----
    def resolve_type(robo_type: object) -> str:
        typename = str(robo_type)
        short_name = typename.split("::")[-1]
        if short_name in local_type_names:
            return aadl_id(short_name)
        return type_to_aadl_type(robo_type)

    def reference_classifier(reference: object) -> str:
        parts = list(getattr(reference, "parts", []) or [])
        if len(parts) == 1 and parts[0] in imported_packages:
            return f"{aadl_id(parts[0])}::{aadl_id(parts[0])}"
        return aadl_qualified_name(reference)

    def resolve_type_reference(robo_type: object) -> TypeReference | str:
        shape = type_shape(robo_type)
        if shape is not None:
            shape_name, payload = shape
            if shape_name == "sequence":
                element_type = resolve_type_reference(payload)
                return TypeReference(
                    name=str(element_type),
                    collection_kind="sequence",
                    element_type=element_type,
                    source=str(robo_type),
                )
            if shape_name == "product":
                element_types = [resolve_type_reference(part) for part in payload]
                return TypeReference(
                    name=str(element_types[0]) if element_types else resolve_type(robo_type),
                    collection_kind="product",
                    element_types=element_types,
                    source=str(robo_type),
                )
            if shape_name == "vector":
                base_type, size = payload
                element_type = resolve_type_reference(base_type)
                return TypeReference(
                    name=str(element_type),
                    collection_kind="vector",
                    element_type=element_type,
                    dimensions=[size],
                    source=str(robo_type),
                )
            if shape_name == "matrix":
                base_type, rows, columns = payload
                element_type = resolve_type_reference(base_type)
                return TypeReference(
                    name=str(element_type),
                    collection_kind="matrix",
                    element_type=element_type,
                    dimensions=[rows, columns],
                    source=str(robo_type),
                )
        return resolve_type(robo_type)

    def type_shape(robo_type: object) -> tuple[str, object] | None:
        if robo_type is None:
            return None
        cls_name = robo_type.__class__.__name__
        if cls_name == "Type":
            return type_shape(getattr(robo_type, "source", None))
        if cls_name == "FunctionType":
            return type_shape(getattr(robo_type, "source", None))
        if cls_name == "ProductType":
            types = getattr(robo_type, "types", []) or []
            if len(types) > 1:
                return "product", types
            if len(types) == 1:
                return type_shape(types[0])
            return None
        if cls_name == "VectorType":
            return type_shape(getattr(robo_type, "source", None))
        if cls_name == "TypeRef":
            return type_shape(getattr(robo_type, "type", None))
        if cls_name == "SeqType":
            return "sequence", getattr(robo_type, "domain", None)
        if cls_name == "VectorDef":
            return "vector", (
                getattr(robo_type, "base", None),
                atomic_integer(getattr(robo_type, "size", None)),
            )
        if cls_name == "MatrixDef":
            return "matrix", (
                getattr(robo_type, "base", None),
                atomic_integer(getattr(robo_type, "rows", None)),
                atomic_integer(getattr(robo_type, "columns", None)),
            )
        return None

    def atomic_integer(value: object) -> int | None:
        raw_value = getattr(value, "value", value)
        if isinstance(raw_value, int):
            return raw_value
        try:
            return int(str(raw_value))
        except (TypeError, ValueError):
            return None

    def convert_event(ev: Event) -> Port:
        data_type = resolve_type(ev.type) if getattr(ev, "type", None) else None
        port_category = "event_data" if data_type else "event"
        return Port(
            name=aadl_id(ev.name),
            direction="in out",
            port_category=port_category,
            data_type=data_type,
        )

    def convert_variable(var: Variable) -> Subcomponent:
        return Subcomponent(
            name=aadl_id(var.name),
            category="data",
            component_type=resolve_type(var.type),
        )

    def convert_behavior_variable(var: Variable) -> BehaviorVariable:
        return BehaviorVariable(
            name=aadl_id(var.name),
            data_type=resolve_type(var.type),
        )

    def convert_operation_feature(operation, direction: str = "provides") -> SubprogramAccess:
        wrapped = getattr(operation, "operation", operation)
        name = getattr(wrapped, "name", "operation")
        parameters = [
            SubprogramParameter(name=aadl_id(parameter.name), data_type=resolve_type(parameter.type))
            for parameter in getattr(wrapped, "parameters", []) or []
        ]
        return SubprogramAccess(name=aadl_id(name), direction=direction, parameters=parameters)

    def add_interface_features(component: ComponentType, owner: object) -> None:
        references = [
            *(getattr(owner, "uses", []) or []),
            *(getattr(owner, "provides", []) or []),
            *(getattr(owner, "requires", []) or []),
        ]
        for reference in references:
            interface = interfaces.get(str(reference).split("::")[-1])
            if interface is None:
                continue
            for event in interface.events:
                port = convert_event(event)
                component.features.setdefault(port.name, port)
            for operation in interface.operations:
                feature = convert_operation_feature(operation)
                component.features.setdefault(feature.name, feature)

    def transition_guard(transition: object) -> BehaviorGuard | None:
        parts: list[str] = []
        trigger = getattr(transition, "trigger", None)
        communication = getattr(trigger, "trigger", None) if trigger else None
        if communication:
            parts.append(f"on dispatch {aadl_name(getattr(communication, 'event', ''))}")
        condition = getattr(transition, "condition", None)
        condition_expr = behavior_renderer.condition_to_aadl(condition)
        if condition_expr:
            parts.append(condition_expr)
        if not parts:
            return None
        if len(parts) > 1:
            return BehaviorGuard(" and ".join(parts), "compound", parts)
        if communication:
            return BehaviorGuard(parts[0], "dispatch", parts)
        if condition_expr == "else":
            return BehaviorGuard(parts[0], "else", parts)
        return BehaviorGuard(parts[0], "condition", parts)

    def ensure_thread(sm: StateMachineDef) -> ThreadImplementation:
        type_name = aadl_name(sm.name)
        impl_name = f"{type_name}.impl"
        if impl_name in aadl_pkg.public_implementations:
            return aadl_pkg.public_implementations[impl_name]

        thread_type = ComponentType(name=type_name, category="thread")
        add_interface_features(thread_type, sm)
        for ev in getattr(sm, "events", []):
            port = convert_event(ev)
            thread_type.features.setdefault(port.name, port)
        register_type(thread_type)

        thread_impl = ThreadImplementation(name=impl_name, type_name=type_name)

        def scoped_name(path: tuple[str, ...]) -> str:
            return aadl_name("__".join(path))

        def local_name(value: object) -> str:
            return aadl_name(value)

        nodes = list(getattr(sm, "nodes", []) or [])
        state_names: list[str] = []
        final_names: set[str] = set()
        junction_names: set[str] = set()
        initial_names_by_context: dict[tuple[str, ...], set[str]] = {}
        local_targets_by_context: dict[tuple[str, ...], dict[str, str]] = {}
        state_lineage: dict[str, tuple[str, ...]] = {}
        state_paths: dict[str, tuple[str, ...]] = {}
        state_nodes: dict[str, object] = {}
        entry_actions: dict[str, list[BehaviorAction]] = {}
        exit_actions: dict[str, list[BehaviorAction]] = {}
        during_actions: dict[str, list[BehaviorAction]] = {}
        all_transitions: list[tuple[object, tuple[str, ...]]] = []

        def register_local(context: tuple[str, ...], raw_name: object, flattened_name: str) -> None:
            local_targets_by_context.setdefault(context, {})[local_name(raw_name)] = flattened_name

        def collect_nodes(current_nodes: list[object], context: tuple[str, ...]) -> None:
            for idx, node in enumerate(current_nodes):
                node_type = node.__class__.__name__
                if node_type == "State":
                    raw_name = str(getattr(node, "name", f"state_{idx}"))
                    flat_name = scoped_name((*context, raw_name))
                    state_names.append(flat_name)
                    register_local(context, raw_name, flat_name)
                    state_lineage[flat_name] = (*[scoped_name(context[:i]) for i in range(1, len(context) + 1)], flat_name)
                    state_paths[flat_name] = (*context, raw_name)
                    state_nodes[flat_name] = node
                    entry = behavior_renderer.body_action_texts(node, "entry")
                    if entry:
                        entry_actions[flat_name] = entry
                    exit = behavior_renderer.body_action_texts(node, "exit")
                    if exit:
                        exit_actions[flat_name] = exit
                    during = behavior_renderer.body_action_texts(node, "during")
                    if during:
                        during_actions[flat_name] = during
                    nested_context = (*context, raw_name)
                    collect_nodes(list(getattr(node, "nodes", []) or []), nested_context)
                    for transition in getattr(node, "transitions", []) or []:
                        all_transitions.append((transition, nested_context))
                elif node_type == "Initial":
                    initial_names_by_context.setdefault(context, set()).add(local_name(getattr(node, "name", "")))
                elif node_type == "Final":
                    raw_name = getattr(node, "name", "")
                    flat_name = scoped_name((*context, str(raw_name)))
                    final_names.add(flat_name)
                    register_local(context, raw_name, flat_name)
                    state_lineage[flat_name] = (*[scoped_name(context[:i]) for i in range(1, len(context) + 1)], flat_name)
                    state_paths[flat_name] = (*context, str(raw_name))
                    state_nodes[flat_name] = node
                elif node_type in {"Junction", "ProbabilisticJunction"}:
                    raw_name = getattr(node, "name", "")
                    flat_name = scoped_name((*context, str(raw_name)))
                    junction_names.add(flat_name)
                    register_local(context, raw_name, flat_name)
                    state_lineage[flat_name] = (*[scoped_name(context[:i]) for i in range(1, len(context) + 1)], flat_name)
                    state_paths[flat_name] = (*context, str(raw_name))
                    state_nodes[flat_name] = node

        def resolve_transition_endpoint(value: object, context: tuple[str, ...]) -> str:
            name = local_name(value)
            for size in range(len(context), -1, -1):
                targets = local_targets_by_context.get(context[:size], {})
                if name in targets:
                    return targets[name]
            return name

        def transition_actions(source: str, destination: str, transition: object) -> list[BehaviorAction]:
            actions: list[BehaviorAction] = []
            source_lineage = state_lineage.get(source, (source,))
            destination_lineage = state_lineage.get(destination, (destination,))
            common = 0
            for left, right in zip(source_lineage, destination_lineage, strict=False):
                if left != right:
                    break
                common += 1
            for state_name in reversed(source_lineage[common:]):
                actions.extend(exit_actions.get(state_name, []))
            actions.extend(behavior_renderer.statement_to_actions(getattr(transition, "action", None)))
            for state_name in destination_lineage[common:]:
                actions.extend(entry_actions.get(state_name, []))
            return unique_actions(actions)

        def unique_actions(actions: list[BehaviorAction]) -> list[BehaviorAction]:
            unique: list[BehaviorAction] = []
            seen: set[tuple[str, str, str | None]] = set()
            for action in actions:
                key = (action.kind, action.to_aadl(), action.deadline)
                if key in seen:
                    continue
                seen.add(key)
                unique.append(action)
            return unique

        collect_nodes(nodes, ())
        all_transitions.extend((transition, ()) for transition in getattr(sm, "transitions", []) or [])

        behavior_state_names = [*state_names, *sorted(junction_names)]
        behavior_state_name_set = set(behavior_state_names)
        terminal_state_name_set = behavior_state_name_set | final_names
        initial_targets: set[str] = set()
        root_initial_targets: list[str] = []
        nested_initial_targets: dict[str, str] = {}
        transitions: list[BehaviorTransition] = []

        for transition, context in all_transitions:
            raw_source = local_name(getattr(transition, "source", ""))
            if raw_source not in initial_names_by_context.get(context, set()):
                continue
            destination = resolve_transition_endpoint(getattr(transition, "target", ""), context)
            initial_targets.add(destination)
            if context:
                nested_initial_targets[scoped_name(context)] = destination
            else:
                root_initial_targets.append(destination)

        def initial_leaf(state_name: str) -> str:
            seen: set[str] = set()
            while state_name in nested_initial_targets and state_name not in seen:
                seen.add(state_name)
                state_name = nested_initial_targets[state_name]
            return state_name

        for t, context in all_transitions:
            src = resolve_transition_endpoint(getattr(t, "source", ""), context)
            dst = resolve_transition_endpoint(getattr(t, "target", ""), context)
            dst = initial_leaf(dst)
            if src in behavior_state_name_set and dst in terminal_state_name_set:
                source_path = state_paths.get(src, (src,))
                target_path = state_paths.get(dst, (dst,))
                common_depth = 0
                for source_part, target_part in zip(source_path, target_path, strict=False):
                    if source_part != target_part:
                        break
                    common_depth += 1
                guard = transition_guard(t)
                actions = transition_actions(src, dst, t)
                deadline = None
                if getattr(t, "deadline", None):
                    deadline = behavior_renderer.expression_to_aadl(t.deadline)
                    actions.append(BehaviorAction(f"-- transition deadline: {deadline};", "deadline"))
                resets = []
                entry_index = next(
                    (index for index, action in enumerate(actions) if action.text.startswith("-- entry:")),
                    len(actions),
                )
                for reset in getattr(t, "reset", []) or []:
                    clock_name = aadl_name(getattr(reset, "clock", ""))
                    resets.append(clock_name)
                    actions.insert(entry_index, BehaviorAction(f"-- reset {clock_name};", "clock_reset"))
                    entry_index += 1
                transitions.append(
                    BehaviorTransition(
                        source=src,
                        destination=dst,
                        guard=guard,
                        actions=actions,
                        deadline=deadline,
                        resets=resets,
                        trace={
                            **_source_trace(t),
                            "kind": "transition",
                            "scope": list(context),
                            "source_state": list(source_path),
                            "target_state": list(target_path),
                            "source_depth": len(source_path) - 1,
                            "target_depth": len(target_path) - 1,
                            "depth_change": len(target_path) - len(source_path),
                            "common_ancestor": list(source_path[:common_depth]),
                            "exited_states": [
                                list(source_path[:depth])
                                for depth in range(len(source_path), common_depth, -1)
                            ],
                            "entered_states": [
                                list(target_path[:depth])
                                for depth in range(common_depth + 1, len(target_path) + 1)
                            ],
                        },
                    )
                )

        behavior = BehaviorSpecification()
        if root_initial_targets:
            behavior.initial_state = initial_leaf(root_initial_targets[0])
        for var in getattr(sm, "variables", []):
            behavior_variable = convert_behavior_variable(var)
            classifier = behavior_variable.data_type.split("::")[-1]
            feature_names = {name.lower() for name in thread_type.features}
            if classifier.lower() in feature_names:
                alias = aadl_id(f"{type_name}_{classifier}")
                register_type(ComponentType(
                    name=alias,
                    category="data",
                    extends=behavior_variable.data_type,
                ))
                behavior_variable.data_type = alias
            behavior.variables.append(behavior_variable)
        for state_name in behavior_state_names:
            behavior.states.append(BehaviorState(
                name=state_name,
                initial=state_name in initial_targets,
                entry_actions=entry_actions.get(state_name, []),
                exit_actions=exit_actions.get(state_name, []),
                during_actions=during_actions.get(state_name, []),
                trace={
                    **_source_trace(state_nodes[state_name]),
                    "kind": "state",
                    "aadl_name": state_name,
                    "robochart_path": list(state_paths[state_name]),
                    "parent": state_paths[state_name][-2] if len(state_paths[state_name]) > 1 else None,
                    "parent_path": list(state_paths[state_name][:-1]),
                    "ancestors": list(state_paths[state_name][:-1]),
                    "nesting_depth": len(state_paths[state_name]) - 1,
                },
            ))
        if behavior.states and not any(s.initial for s in behavior.states):
            behavior.states[0].initial = True
        for final_name in final_names:
            behavior.states.append(BehaviorState(
                name=final_name,
                final=True,
                trace={
                    **_source_trace(state_nodes[final_name]),
                    "kind": "state",
                    "aadl_name": final_name,
                    "robochart_path": list(state_paths[final_name]),
                    "parent": state_paths[final_name][-2] if len(state_paths[final_name]) > 1 else None,
                    "parent_path": list(state_paths[final_name][:-1]),
                    "ancestors": list(state_paths[final_name][:-1]),
                    "nesting_depth": len(state_paths[final_name]) - 1,
                },
            ))
        behavior.transitions.extend(transitions)
        thread_impl.behavior = behavior

        register_impl(thread_impl)
        return thread_impl

    def connection_endpoint(component: object, event: object, subcomponents: set[str]) -> ConnectionEndpoint:
        component_name = aadl_name(component)
        event_name = aadl_name(event)
        if component_name in subcomponents:
            return ConnectionEndpoint(component=component_name, feature=event_name)
        return ConnectionEndpoint(feature=event_name)

    def convert_connection(conn: object, subcomponents: set[str]) -> AADLConnection:
        src = aadl_name(getattr(conn, "source", ""))
        dst = aadl_name(getattr(conn, "target", ""))
        src_evt = aadl_name(getattr(conn, "event_source", ""))
        dst_evt = aadl_name(getattr(conn, "event_target", ""))
        name = aadl_id(f"{src}_{src_evt}_to_{dst}_{dst_evt}")
        return AADLConnection(
            name=name,
            source=connection_endpoint(conn.source, conn.event_source, subcomponents),
            destination=connection_endpoint(conn.target, conn.event_target, subcomponents),
            bidirectional=getattr(conn, "bidirectional", False),
        )

    def ensure_controller(controller: ControllerDef) -> ProcessImplementation:
        type_name = aadl_name(controller.name)
        impl_name = f"{type_name}.impl"
        if impl_name in aadl_pkg.public_implementations:
            return aadl_pkg.public_implementations[impl_name]

        proc_type = ComponentType(name=type_name, category="process")
        add_interface_features(proc_type, controller)
        for ev in getattr(controller, "events", []):
            port = convert_event(ev)
            proc_type.features.setdefault(port.name, port)
        for op in getattr(controller, "operations", []):
            feature = convert_operation_feature(op)
            proc_type.features.setdefault(feature.name, feature)
        register_type(proc_type)

        proc_impl = ProcessImplementation(name=impl_name, type_name=type_name)
        subcomponent_names = set()
        port_subcomponents = set()

        for sm in getattr(controller, "machines", []):
            if isinstance(sm, StateMachineDef) or sm.__class__.__name__ == "StateMachineDef":
                thread_impl = ensure_thread(sm)
                sub_name = aadl_name(getattr(sm, "name", "process"))
                sub_name = unique_name(sub_name, subcomponent_names)
                subcomponent_names.add(sub_name)
                port_subcomponents.add(sub_name)
                proc_impl.subcomponents[sub_name] = Subcomponent(
                    name=sub_name,
                    category="thread",
                    component_type=thread_impl.type_name,
                    component_implementation="impl",
                )
            elif sm.__class__.__name__ == "StateMachineRef":
                sub_name = aadl_name(getattr(sm, "name", "process_ref"))
                sub_name = unique_name(sub_name, subcomponent_names)
                subcomponent_names.add(sub_name)
                port_subcomponents.add(sub_name)
                proc_impl.subcomponents[sub_name] = Subcomponent(
                    name=sub_name,
                    category="thread",
                    component_type=reference_classifier(getattr(sm, "ref", "")),
                )

        for var in getattr(controller, "variables", []):
            data_sub = convert_variable(var)
            data_sub.name = unique_name(data_sub.name, subcomponent_names)
            subcomponent_names.add(data_sub.name)
            proc_impl.subcomponents[data_sub.name] = data_sub

        for conn in getattr(controller, "connections", []):
            proc_impl.connections.append(convert_connection(conn, port_subcomponents))

        register_impl(proc_impl)
        return proc_impl

    def ensure_robotic_platform(
        platform: RoboticPlatformDef,
        type_name: str | None = None,
    ) -> SystemImplementation:
        type_name = type_name or aadl_name(platform.name)
        impl_name = f"{type_name}.impl"
        if impl_name in aadl_pkg.public_implementations:
            return aadl_pkg.public_implementations[impl_name]

        sys_type = ComponentType(name=type_name, category="system")
        add_interface_features(sys_type, platform)
        for ev in getattr(platform, "events", []):
            port = convert_event(ev)
            sys_type.features.setdefault(port.name, port)
        for operation in getattr(platform, "operations", []):
            feature = convert_operation_feature(operation)
            sys_type.features.setdefault(feature.name, feature)
        register_type(sys_type)

        sys_impl = SystemImplementation(name=impl_name, type_name=type_name)
        subcomponent_names = set()

        for var in getattr(platform, "variables", []):
            data_sub = convert_variable(var)
            data_sub.name = unique_name(data_sub.name, subcomponent_names)
            subcomponent_names.add(data_sub.name)
            sys_impl.subcomponents[data_sub.name] = data_sub

        register_impl(sys_impl)
        return sys_impl

    def ensure_module(module: Module) -> SystemImplementation:
        type_name = aadl_name(module.name)
        impl_name = f"{type_name}.impl"
        if impl_name in aadl_pkg.public_implementations:
            return aadl_pkg.public_implementations[impl_name]

        module_type = ComponentType(name=type_name, category="system")
        register_type(module_type)

        module_impl = SystemImplementation(name=impl_name, type_name=type_name)
        subcomponent_names = set()
        port_subcomponents = set()

        for node in getattr(module, "nodes", []):
            node_type = node.__class__.__name__
            if node_type == "ControllerDef":
                controller_impl = ensure_controller(node)
                sub_name = aadl_name(getattr(node, "name", "controller"))
                sub_name = unique_name(sub_name, subcomponent_names)
                subcomponent_names.add(sub_name)
                port_subcomponents.add(sub_name)
                module_impl.subcomponents[sub_name] = Subcomponent(
                    name=sub_name,
                    category="process",
                    component_type=controller_impl.type_name,
                    component_implementation="impl",
                )
            elif node_type == "ControllerRef":
                sub_name = aadl_name(getattr(node, "name", "controller_ref"))
                sub_name = unique_name(sub_name, subcomponent_names)
                subcomponent_names.add(sub_name)
                port_subcomponents.add(sub_name)
                module_impl.subcomponents[sub_name] = Subcomponent(
                    name=sub_name,
                    category="process",
                    component_type=reference_classifier(getattr(node, "ref", "")),
                )
            elif node_type == "StateMachineDef":
                thread_impl = ensure_thread(node)
                sub_name = aadl_name(getattr(node, "name", "process"))
                sub_name = unique_name(sub_name, subcomponent_names)
                subcomponent_names.add(sub_name)
                port_subcomponents.add(sub_name)
                module_impl.subcomponents[sub_name] = Subcomponent(
                    name=sub_name,
                    category="thread",
                    component_type=thread_impl.type_name,
                    component_implementation="impl",
                )
            elif node_type == "StateMachineRef":
                sub_name = aadl_name(getattr(node, "name", "process_ref"))
                sub_name = unique_name(sub_name, subcomponent_names)
                subcomponent_names.add(sub_name)
                port_subcomponents.add(sub_name)
                module_impl.subcomponents[sub_name] = Subcomponent(
                    name=sub_name,
                    category="thread",
                    component_type=reference_classifier(getattr(node, "ref", "")),
                )
            elif node_type == "RoboticPlatformDef":
                platform_name = aadl_name(getattr(node, "name", "platform"))
                platform_type = f"{platform_name}_Platform" if platform_name == type_name else platform_name
                platform_impl = ensure_robotic_platform(node, platform_type)
                sub_name = aadl_name(getattr(node, "name", "platform"))
                sub_name = unique_name(sub_name, subcomponent_names)
                subcomponent_names.add(sub_name)
                port_subcomponents.add(sub_name)
                module_impl.subcomponents[sub_name] = Subcomponent(
                    name=sub_name,
                    category="system",
                    component_type=platform_impl.type_name,
                    component_implementation="impl",
                )
            elif node_type == "RoboticPlatformRef":
                sub_name = aadl_name(getattr(node, "name", "platform_ref"))
                sub_name = unique_name(sub_name, subcomponent_names)
                subcomponent_names.add(sub_name)
                port_subcomponents.add(sub_name)
                module_impl.subcomponents[sub_name] = Subcomponent(
                    name=sub_name,
                    category="system",
                    component_type=reference_classifier(getattr(node, "ref", "")),
                )

        for conn in getattr(module, "connections", []):
            module_impl.connections.append(convert_connection(conn, port_subcomponents))

        register_impl(module_impl)
        return module_impl

    # ---- top-level package conversion ----
    for record in getattr(rc_pkg, "types", []):
        data_name = aadl_name(getattr(record, "name", "data"))
        data_fields = [
            DataField(
                name=aadl_id(getattr(field, "name", "field")),
                data_type=resolve_type_reference(getattr(field, "type", "")),
            )
            for field in getattr(record, "fields", []) or []
        ]
        register_type(ComponentType(name=data_name, category="data", data_fields=data_fields))

    for ctl in getattr(rc_pkg, "controllers", []):
        ensure_controller(ctl)

    for sm in getattr(rc_pkg, "machines", []):
        if isinstance(sm, StateMachineDef) or sm.__class__.__name__ == "StateMachineDef":
            ensure_thread(sm)

    for robot in getattr(rc_pkg, "robots", []):
        ensure_robotic_platform(robot)

    for mod in getattr(rc_pkg, "modules", []):
        ensure_module(mod)

    rendered_elements = "\n".join(
        element.to_aadl()
        for collection in (
            aadl_pkg.public_types,
            aadl_pkg.public_implementations,
            aadl_pkg.private_types,
            aadl_pkg.private_implementations,
        )
        for element in collection.values()
    )
    aadl_pkg.with_packages = [
        package
        for package in aadl_pkg.with_packages
        if re.search(rf"(?<![A-Za-z0-9_]){re.escape(package)}::", rendered_elements)
    ]

    return aadl_pkg


def _aadl_packages_from_input(
    rc_input: RoboChartInput,
    strict_imports: bool = False,
) -> tuple[list[Package], list[AADLPackage]]:
    if isinstance(rc_input, Path):
        rc_input = Store((rc_input,))
    elif isinstance(rc_input, str):
        rc_input = parse_robochart(rc_input)
    if isinstance(rc_input, Store):
        robo_packages = list(rc_input.load(strict_imports=strict_imports).values())
        available_packages = {str(package.name) for package in robo_packages}
        interfaces = {
            str(interface.name): interface
            for package in robo_packages
            for interface in package.interfaces
        }
        packages = [
            robocart_package_to_aadl_full(pkg, interfaces, available_packages)
            for pkg in robo_packages
        ]
    else:
        robo_packages = [rc_input]
        packages = [robocart_package_to_aadl_full(rc_input)]
    return robo_packages, packages


def generate_aadl_model(rc_input: RoboChartInput, *, strict_imports: bool = False) -> list[AADLPackage]:
    _, packages = _aadl_packages_from_input(rc_input, strict_imports)
    return packages


def generate_logical_aadl(rc_input: RoboChartInput, *, strict_imports: bool = False) -> str:
    packages = generate_aadl_model(rc_input, strict_imports=strict_imports)
    return get_template("logical").render(packages=packages)


def generate_messages_aadl(rc_input: RoboChartInput, *, strict_imports: bool = False) -> str:
    robo_packages, packages = _aadl_packages_from_input(rc_input, strict_imports)
    return render_messages(robo_packages, packages)


def generate_aadl(rc_input: RoboChartInput, *, strict_imports: bool = False) -> tuple[str, str]:
    robo_packages, packages = _aadl_packages_from_input(rc_input, strict_imports)
    return render_messages(robo_packages, packages), get_template("logical").render(packages=packages)


def generate_aadl_files(rc_input: RoboChartInput, *, strict_imports: bool = False) -> dict[str, str]:
    """Generate independently loadable AADL model units for tools such as OSATE."""
    robo_packages, packages = _aadl_packages_from_input(rc_input, strict_imports)
    output = {"messages.aadl": render_messages(robo_packages, packages)}
    output.update(
        {
            f"{package.name}.aadl": get_template("logical").render(packages=[package])
            for package in packages
        }
    )
    return output


def _package_trace(package: AADLPackage) -> dict[str, object]:
    elements: dict[str, object] = {}
    state_machines: dict[str, object] = {}
    for implementation in package.public_implementations.values():
        behavior = implementation.behavior
        if behavior is None:
            continue
        prefix = f"{package.name}::{implementation.name}"
        depths = [int(state.trace.get("nesting_depth", 0)) for state in behavior.states if state.trace]
        depth_counts = {str(depth): depths.count(depth) for depth in sorted(set(depths))}
        state_machines[prefix] = {
            "state_count": len(depths),
            "transition_count": sum(bool(transition.trace) for transition in behavior.transitions),
            "max_nesting_depth": max(depths, default=0),
            "states_by_depth": depth_counts,
        }
        for state in behavior.states:
            if state.trace:
                elements[f"{prefix}.{state.name}"] = state.trace
        for index, transition in enumerate(behavior.transitions):
            if transition.trace:
                elements[f"{prefix}.t{index}"] = transition.trace
    return {
        "schema_version": 2,
        "aadl_file": f"{package.name}.aadl",
        "package": package.name,
        "state_machines": state_machines,
        "elements": elements,
    }


def generate_aadl_trace_files(rc_input: RoboChartInput, *, strict_imports: bool = False) -> dict[str, str]:
    """Generate JSON sidecars mapping AADL behavior elements to RoboChart source."""
    packages = generate_aadl_model(rc_input, strict_imports=strict_imports)
    return {
        f"{package.name}.trace.json": json.dumps(_package_trace(package), indent=2) + "\n"
        for package in packages
        if any(implementation.behavior for implementation in package.public_implementations.values())
    }


def generate_aadl_bundle(rc_input: RoboChartInput, *, strict_imports: bool = False) -> dict[str, str]:
    """Generate split AADL model units together with RoboChart trace sidecars."""
    robo_packages, packages = _aadl_packages_from_input(rc_input, strict_imports)
    output = {"messages.aadl": render_messages(robo_packages, packages)}
    output.update({
        f"{package.name}.aadl": get_template("logical").render(packages=[package])
        for package in packages
    })
    output.update({
        f"{package.name}.trace.json": json.dumps(_package_trace(package), indent=2) + "\n"
        for package in packages
        if any(implementation.behavior for implementation in package.public_implementations.values())
    })
    return output


def generate_python(
    rc_input: RoboChartInput,
    *,
    strict_imports: bool = False,
    options: PythonCodegenOptions | None = None,
) -> dict[str, str]:
    return generate_python_from_aadl(
        generate_aadl_model(rc_input, strict_imports=strict_imports),
        options=options,
    )


def generate_dot(rc_input: RoboChartInput, *, strict_imports: bool = False) -> dict[str, str]:
    """Generate Graphviz DOT diagrams for RoboChart state machines."""
    from robotransform.dot import generate_dot_from_aadl

    return generate_dot_from_aadl(generate_aadl_model(rc_input, strict_imports=strict_imports))
