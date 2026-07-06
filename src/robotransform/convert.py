from __future__ import annotations

import io
import re
from pathlib import Path
from typing import Optional, Union, Tuple

from robotransform.aadl import (
    AADLPackage,
    ComponentType,
    Connection as AADLConnection,
    Port,
    BehaviorState,
    BehaviorSpecification,
    BehaviorTransition,
    BehaviorGuard,
    BehaviorVariable,
    SubprogramAccess,
    Subcomponent,
    ProcessImplementation,
    ThreadImplementation,
    SystemImplementation,
)
from robotransform.filters import type_to_aadl_type
from robotransform.utils import get_template, Store
from robotransform.concepts import Package, StateMachineDef, ControllerDef, RoboticPlatformDef, Variable, Event, Module

_IDENTIFIER_RE = re.compile(r"[^0-9A-Za-z_]")


def _aadl_id(value: object) -> str:
    if value is None:
        return "unnamed"
    text = str(value)
    text = text.replace("::", "_")
    text = _IDENTIFIER_RE.sub("_", text)
    if text and text[0].isdigit():
        text = f"n_{text}"
    return text or "unnamed"


def _local_name(value: object) -> str:
    if value is None:
        return "unnamed"
    if hasattr(value, "parts"):
        parts = getattr(value, "parts")
        if parts:
            return str(parts[-1])
    text = str(value)
    return text.split("::")[-1]


def _aadl_name(value: object) -> str:
    return _aadl_id(_local_name(value))


def _aadl_qualified_name(value: object) -> str:
    if hasattr(value, "parts"):
        parts = getattr(value, "parts")
        return "::".join(_aadl_id(part) for part in parts)
    return str(value)


def _unique_name(base: str, existing: set[str]) -> str:
    name = base
    index = 1
    while name in existing:
        name = f"{base}_{index}"
        index += 1
    return name


def _source_slice(node: object) -> str:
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


def _message_type_name(type_ref: Optional[str]) -> Optional[str]:
    if not type_ref or "::" not in type_ref:
        return None
    package, name = type_ref.split("::", 1)
    if package != "messages":
        return None
    return name


def _collect_message_types(packages: list[AADLPackage]) -> set[str]:
    names: set[str] = set()
    for pkg in packages:
        for comp in pkg.public_types.values():
            for feature in comp.features.values():
                if isinstance(feature, Port):
                    msg_name = _message_type_name(feature.data_type)
                    if msg_name:
                        names.add(msg_name)
        for impl in pkg.public_implementations.values():
            if impl.behavior:
                for variable in impl.behavior.variables:
                    msg_name = _message_type_name(variable.data_type)
                    if msg_name:
                        names.add(msg_name)
            for sub in impl.subcomponents.values():
                if sub.category != "data":
                    continue
                msg_name = _message_type_name(sub.component_type)
                if msg_name:
                    names.add(msg_name)
    return names


def _collect_defined_message_types(robo_packages: list[Package]) -> set[str]:
    names: set[str] = set()
    for pkg in robo_packages:
        for record in getattr(pkg, "types", []):
            names.add(str(getattr(record, "name", "")))
    return names


def _render_messages(robo_packages: list[Package], aadl_packages: list[AADLPackage]) -> str:
    used_types = _collect_message_types(aadl_packages)
    defined_types = _collect_defined_message_types(robo_packages)
    extra_types = sorted(used_types - defined_types)
    template = get_template("messages")
    data = template.render(packages=robo_packages, extra_types=extra_types)
    return data


def robocart_package_to_aadl_full(rc_pkg: "Package") -> AADLPackage:
    aadl_pkg = AADLPackage(
        name=_aadl_name(rc_pkg.name),
        with_packages=["Base_Types", "messages"],
    )

    # ---- registries ----
    def register_type(comp_type: ComponentType) -> ComponentType:
        return aadl_pkg.public_types.setdefault(comp_type.name, comp_type)

    def register_impl(comp_impl):
        return aadl_pkg.public_implementations.setdefault(comp_impl.name, comp_impl)

    local_type_names = {str(getattr(t, "name", "")) for t in getattr(rc_pkg, "types", [])}

    # ---- helpers ----
    def resolve_type(robo_type: object) -> str:
        typename = str(robo_type)
        short_name = typename.split("::")[-1]
        if short_name in local_type_names:
            return _aadl_id(short_name)
        return type_to_aadl_type(robo_type)

    def convert_event(ev: "Event") -> Port:
        data_type = resolve_type(ev.type) if getattr(ev, "type", None) else None
        port_category = "event_data" if data_type else "event"
        return Port(
            name=_aadl_id(ev.name),
            direction="in out",
            port_category=port_category,
            data_type=data_type,
        )

    def convert_variable(var: "Variable") -> Subcomponent:
        return Subcomponent(
            name=_aadl_id(var.name),
            category="data",
            component_type=resolve_type(var.type),
        )

    def convert_behavior_variable(var: "Variable") -> BehaviorVariable:
        return BehaviorVariable(
            name=_aadl_id(var.name),
            data_type=resolve_type(var.type),
        )

    def convert_operation_feature(operation, direction: str = "provides") -> SubprogramAccess:
        wrapped = getattr(operation, "operation", operation)
        name = getattr(wrapped, "name", "operation")
        return SubprogramAccess(name=_aadl_id(name), direction=direction)

    def transition_guard(transition) -> Optional[str]:
        parts: list[str] = []
        trigger = getattr(transition, "trigger", None)
        communication = getattr(trigger, "trigger", None) if trigger else None
        if communication:
            parts.append(f"on dispatch {_aadl_name(getattr(communication, 'event', ''))}")
        condition = getattr(transition, "condition", None)
        condition_expr = _condition_to_aadl(condition)
        if condition_expr:
            parts.append(condition_expr)
        return " and ".join(parts) if parts else None

    def _expression_to_aadl(expression) -> str:
        if expression is None:
            return ""
        cls_name = expression.__class__.__name__
        if isinstance(expression, str):
            return expression.strip()
        if cls_name == "Expression":
            return _expression_to_aadl(getattr(expression, "expression", None))
        if cls_name == "Iff":
            values = [getattr(expression, "left", None), *(getattr(expression, "right", []) or [])]
            return " iff ".join(_expression_to_aadl(value) for value in values if value is not None)
        if cls_name == "Implies":
            values = [getattr(expression, "left", None), *(getattr(expression, "right", []) or [])]
            return " => ".join(_expression_to_aadl(value) for value in values if value is not None)
        if cls_name == "Or":
            values = [getattr(expression, "left", None), *(getattr(expression, "right", []) or [])]
            return " \\/ ".join(_expression_to_aadl(value) for value in values if value is not None)
        if cls_name == "And":
            values = [getattr(expression, "left", None), *(getattr(expression, "right", []) or [])]
            return " /\\ ".join(_expression_to_aadl(value) for value in values if value is not None)
        if cls_name == "Not":
            inner = _expression_to_aadl(getattr(expression, "exp", None))
            return f"not {inner}" if expression.__dict__.get("not", False) else inner
        if cls_name == "Comp":
            left = _expression_to_aadl(getattr(expression, "left", None))
            comparisons = getattr(expression, "comp", []) or []
            for comparison in comparisons:
                left = f"{left} {_expression_to_aadl(comparison)}"
            return left
        if cls_name == "Comparison":
            operator = getattr(expression, "operator", "")
            if operator == "in":
                return f"in {_expression_to_aadl(getattr(expression, 'set', None))}"
            return f"{operator} {_expression_to_aadl(getattr(expression, 'right', None))}"
        if cls_name in {"DefiniteDescription", "LetExpression", "IfExpression", "TypedExpression"}:
            for attr in ("expression", "left"):
                value = getattr(expression, attr, None)
                if value is not None:
                    return _expression_to_aadl(value)
        if cls_name in {"PlusMinus", "MultDivMod", "CatExp"}:
            rendered = _expression_to_aadl(getattr(expression, "expression", None))
            right = getattr(expression, "right", []) or []
            if right:
                rendered = " ".join([rendered, *[_expression_to_aadl(item) for item in right]])
            return rendered
        if cls_name == "RangeAndParExp":
            rendered = _source_slice(expression)
            if rendered:
                return rendered
            start = getattr(expression, "delimiter_start", "")
            end = getattr(expression, "delimiter_end", "")
            range_start = _expression_to_aadl(getattr(expression, "range_start", None))
            range_end = getattr(expression, "range_end", None)
            if range_end is None:
                return f"{start}{range_start}{end}"
            return f"{start}{range_start}, {_expression_to_aadl(range_end)}{end}"
        if cls_name == "Neg":
            return _expression_to_aadl(getattr(expression, "expression", None))
        if cls_name == "Selection":
            rendered = _expression_to_aadl(getattr(expression, "expression", None))
            for member in getattr(expression, "member", []) or []:
                rendered = f"{rendered}.{_aadl_name(member)}"
            return rendered
        if cls_name == "ArrayExp":
            rendered = _expression_to_aadl(getattr(expression, "expression", None))
            parameters = getattr(expression, "parameters", []) or []
            if parameters:
                rendered = f"{rendered}[{', '.join(_expression_to_aadl(param) for param in parameters)}]"
            return rendered
        if cls_name == "CallExp":
            rendered = _expression_to_aadl(getattr(expression, "expression", None))
            args = getattr(expression, "args", []) or []
            if args:
                rendered = f"{rendered}({', '.join(_expression_to_aadl(arg) for arg in args)})"
            return rendered
        if cls_name == "QualifiedName":
            return _aadl_qualified_name(expression)
        if cls_name == "VariableReference":
            return _aadl_name(getattr(expression, "name", ""))
        if hasattr(expression, "value"):
            value = getattr(expression, "value")
            if value is None and hasattr(expression, "expression"):
                nested_expression = getattr(expression, "expression")
                if nested_expression is not None:
                    return _expression_to_aadl(nested_expression)
                rendered = _source_slice(expression)
                if rendered:
                    return rendered
            if isinstance(value, bool):
                return str(value).lower()
            return str(value)
        if expression.__class__.__name__ == "RefExp":
            ref = getattr(expression, "ref", None) or getattr(expression, "unknown", "")
            return _aadl_name(ref)
        if hasattr(expression, "name") and not isinstance(getattr(expression, "name"), list):
            return _aadl_name(getattr(expression, "name"))
        if hasattr(expression, "parts"):
            return _aadl_qualified_name(expression)
        return str(expression)

    def _condition_to_aadl(condition) -> Optional[str]:
        if not condition:
            return None
        if condition.__class__.__name__ == "Else":
            return "else"
        return _expression_to_aadl(getattr(condition, "expression", condition))

    def _communication_to_action(communication) -> str:
        event = _aadl_name(getattr(communication, "event", "event"))
        comm_type = getattr(communication, "type", None)
        if comm_type:
            cls_name = comm_type.__class__.__name__
            if cls_name == "InputType":
                return f"-- receive {event}?{_aadl_name(getattr(comm_type, 'parameter', ''))};"
            if cls_name == "OutputType":
                return f"-- send {event}!{_expression_to_aadl(getattr(comm_type, 'value', None))};"
            if cls_name == "SyncType":
                return f"-- sync {event}.{_expression_to_aadl(getattr(comm_type, 'value', None))};"
        return f"-- event {event};"

    def _variable_selection_to_aadl(selection) -> str:
        reference = _expression_to_aadl(getattr(selection, "reference", ""))
        member = getattr(selection, "member", None)
        if member:
            reference = ".".join([reference, *[_aadl_name(part) for part in member]])
        parameters = getattr(selection, "parameters", None)
        if parameters:
            rendered = ", ".join(_expression_to_aadl(param) for param in parameters)
            reference = f"{reference}[{rendered}]"
        return reference

    def _statement_to_actions(statement) -> list[str]:
        if not statement:
            return []
        cls_name = statement.__class__.__name__
        if cls_name == "Statement":
            actions: list[str] = []
            for item in getattr(statement, "statements", []) or []:
                actions.extend(_statement_to_actions(item))
            return actions
        if cls_name == "EndStatement":
            for attr in ("statement", "stmt", "action", "communication", "operation", "left"):
                value = getattr(statement, attr, None)
                if value is not None:
                    actions = _statement_to_actions(value)
                    if getattr(statement, "deadline", None):
                        actions.append(f"-- action deadline: {_expression_to_aadl(getattr(statement, 'deadline'))};")
                    return actions
            return []
        if cls_name == "BasicStatement":
            for attr in ("if_stmt", "assignment", "communication", "skip", "call", "stmt", "wait", "clock_reset"):
                value = getattr(statement, attr, None)
                if value is not None:
                    return _statement_to_actions(value)
            return []
        if cls_name == "Assignment":
            left = _variable_selection_to_aadl(getattr(statement, "left", ""))
            right = _expression_to_aadl(getattr(statement, "right", ""))
            return [f"{left} := {right};"]
        if cls_name == "CommunicationStmt":
            return [_communication_to_action(getattr(statement, "communication", None))]
        if cls_name == "Call":
            operation = _aadl_name(getattr(statement, "operation", "operation"))
            args = ", ".join(_expression_to_aadl(arg) for arg in getattr(statement, "args", []) or [])
            return [f"{operation}({args});"]
        if cls_name == "Skip":
            return ["null;"]
        if cls_name == "Wait":
            return [f"-- wait({_expression_to_aadl(getattr(statement, 'duration', None))});"]
        if cls_name == "ClockReset":
            return [f"-- reset {_aadl_name(getattr(statement, 'clock', ''))};"]
        if cls_name == "IfStmt":
            return [f"-- if {_expression_to_aadl(getattr(statement, 'expression', None))} then ... end;"]
        if hasattr(statement, "communication"):
            return [_communication_to_action(getattr(statement, "communication"))]
        return [f"-- unsupported action: {cls_name};"]

    def _communication_to_source(communication) -> str:
        event = _aadl_name(getattr(communication, "event", "event"))
        comm_type = getattr(communication, "type", None)
        if comm_type:
            cls_name = comm_type.__class__.__name__
            if cls_name == "InputType":
                return f"{event}?{_aadl_name(getattr(comm_type, 'parameter', ''))}"
            if cls_name == "OutputType":
                return f"{event}!{_call_to_source(getattr(comm_type, 'value', None))}"
            if cls_name == "SyncType":
                return f"{event}.{_call_to_source(getattr(comm_type, 'value', None))}"
        return event

    def _call_to_source(call) -> str:
        if not call:
            return ""
        expression = getattr(call, "expression", None)
        args = getattr(call, "args", []) or []
        name = _expression_to_aadl(expression)
        if args:
            return f"{name}({', '.join(_expression_to_aadl(arg) for arg in args)})"
        return name

    def _statement_to_source(statement) -> str:
        if not statement:
            return ""
        cls_name = statement.__class__.__name__
        if cls_name == "Statement":
            return "; ".join(_statement_to_source(item) for item in getattr(statement, "statements", []) or [])
        if cls_name == "EndStatement":
            value = getattr(statement, "statement", None)
            rendered = _statement_to_source(value)
            if getattr(statement, "deadline", None):
                return f"{rendered} <{{{_expression_to_aadl(getattr(statement, 'deadline'))}}}"
            return rendered
        if cls_name == "BasicStatement":
            for attr in ("if_stmt", "assignment", "communication", "skip", "call", "stmt", "wait", "clock_reset"):
                value = getattr(statement, attr, None)
                if value is not None:
                    return _statement_to_source(value)
            return ""
        if cls_name == "CommunicationStmt":
            return _communication_to_source(getattr(statement, "communication", None))
        if cls_name == "Assignment":
            return f"{_variable_selection_to_aadl(getattr(statement, 'left', ''))} := {_expression_to_aadl(getattr(statement, 'right', ''))}"
        if cls_name == "Call":
            args = ", ".join(_expression_to_aadl(arg) for arg in getattr(statement, "args", []) or [])
            return f"{_aadl_name(getattr(statement, 'operation', 'operation'))}({args})"
        if cls_name == "Skip":
            return "skip"
        if cls_name == "Wait":
            return f"wait({_expression_to_aadl(getattr(statement, 'duration', None))})"
        if cls_name == "ClockReset":
            return f"#{_aadl_name(getattr(statement, 'clock', ''))}"
        return ""

    def _body_action_texts(state, keyword: str) -> list[str]:
        action_nodes = getattr(state, "actions", []) or []
        structured_actions: list[str] = []
        for action_node in action_nodes:
            node_name = action_node.__class__.__name__
            if keyword == "entry" and node_name != "EntryAction":
                continue
            if keyword == "exit" and node_name != "ExitAction":
                continue
            if keyword == "during" and node_name != "DuringAction":
                continue
            rendered = _statement_to_source(getattr(action_node, "action", None))
            if rendered:
                structured_actions.append(f"-- {keyword}: {rendered};")
        if structured_actions:
            return structured_actions

        body = getattr(state, "body", None)
        if isinstance(body, list):
            elements = body
        else:
            elements = getattr(body, "elements", []) if body else []
        texts = [element for element in elements if isinstance(element, str)]
        actions: list[str] = []
        for text in texts:
            for line in text.splitlines():
                stripped = line.strip()
                prefix = f"{keyword} "
                if stripped.startswith(prefix):
                    actions.append(f"-- {keyword}: {stripped[len(prefix):]};")
        return actions

    def _state_action_map(sm: "StateMachineDef", keyword: str) -> dict[str, list[str]]:
        actions: dict[str, list[str]] = {}
        for node in getattr(sm, "nodes", []) or []:
            if node.__class__.__name__ != "State":
                continue
            name = _aadl_name(getattr(node, "name", ""))
            action_texts = _body_action_texts(node, keyword)
            if action_texts:
                actions[name] = action_texts
        return actions

    def ensure_thread(sm: "StateMachineDef") -> ThreadImplementation:
        type_name = _aadl_name(sm.name)
        impl_name = f"{type_name}.impl"
        if impl_name in aadl_pkg.public_implementations:
            return aadl_pkg.public_implementations[impl_name]

        thread_type = ComponentType(name=type_name, category="thread")
        for ev in getattr(sm, "events", []):
            port = convert_event(ev)
            thread_type.features.setdefault(port.name, port)
        register_type(thread_type)

        thread_impl = ThreadImplementation(name=impl_name, type_name=type_name)

        nodes = list(getattr(sm, "nodes", []) or [])
        state_names: list[str] = []
        initial_names: set[str] = set()
        final_names: set[str] = set()
        junction_names: set[str] = set()
        for idx, node in enumerate(nodes):
            node_type = node.__class__.__name__
            if node_type == "State":
                raw_name = getattr(node, "name", f"state_{idx}")
                state_names.append(_aadl_name(raw_name))
            elif node_type == "Initial":
                initial_names.add(_aadl_name(getattr(node, "name", "")))
            elif node_type == "Final":
                final_names.add(_aadl_name(getattr(node, "name", "")))
            elif node_type in {"Junction", "ProbabilisticJunction"}:
                junction_names.add(_aadl_name(getattr(node, "name", "")))

        behavior_state_names = [*state_names, *sorted(junction_names)]
        behavior_state_name_set = set(behavior_state_names)
        terminal_state_name_set = behavior_state_name_set | final_names
        initial_targets: set[str] = set()
        entry_actions = _state_action_map(sm, "entry")
        exit_actions = _state_action_map(sm, "exit")
        transitions: list[BehaviorTransition] = []
        for t in getattr(sm, "transitions", []):
            src = _aadl_name(getattr(t, "source", ""))
            dst = _aadl_name(getattr(t, "target", ""))
            if src in initial_names and dst in behavior_state_name_set:
                initial_targets.add(dst)
            if src in behavior_state_name_set and dst in terminal_state_name_set:
                guard_expr = transition_guard(t)
                guard = BehaviorGuard(guard_expr) if guard_expr else None
                actions = []
                actions.extend(exit_actions.get(src, []))
                actions.extend(_statement_to_actions(getattr(t, "action", None)))
                if getattr(t, "deadline", None):
                    actions.append(f"-- transition deadline: {_expression_to_aadl(getattr(t, 'deadline'))};")
                for reset in getattr(t, "reset", []) or []:
                    actions.append(f"-- reset {_aadl_name(getattr(reset, 'clock', ''))};")
                actions.extend(entry_actions.get(dst, []))
                transitions.append(BehaviorTransition(source=src, destination=dst, guard=guard, actions=actions))

        behavior = BehaviorSpecification()
        for var in getattr(sm, "variables", []):
            behavior.variables.append(convert_behavior_variable(var))
        for state_name in behavior_state_names:
            behavior.states.append(BehaviorState(name=state_name, initial=state_name in initial_targets))
        if behavior.states and not any(s.initial for s in behavior.states):
            behavior.states[0].initial = True
        for final_name in final_names:
            behavior.states.append(BehaviorState(name=final_name, final=True))
        behavior.transitions.extend(transitions)
        thread_impl.behavior = behavior

        register_impl(thread_impl)
        return thread_impl

    def connection_endpoint(component, event, subcomponents: set[str]) -> str:
        component_name = _aadl_name(component)
        event_name = _aadl_name(event)
        if component_name in subcomponents:
            return f"{component_name}.{event_name}"
        return event_name

    def convert_connection(conn, subcomponents: set[str]) -> AADLConnection:
        src = _aadl_name(getattr(conn, "source", ""))
        dst = _aadl_name(getattr(conn, "target", ""))
        src_evt = _aadl_name(getattr(conn, "event_source", ""))
        dst_evt = _aadl_name(getattr(conn, "event_target", ""))
        name = _aadl_id(f"{src}_{src_evt}_to_{dst}_{dst_evt}")
        return AADLConnection(
            name=name,
            source=connection_endpoint(conn.source, conn.event_source, subcomponents),
            destination=connection_endpoint(conn.target, conn.event_target, subcomponents),
            bidirectional=getattr(conn, "bidirectional", False),
        )

    def ensure_controller(controller: "ControllerDef") -> ProcessImplementation:
        type_name = _aadl_name(controller.name)
        impl_name = f"{type_name}.impl"
        if impl_name in aadl_pkg.public_implementations:
            return aadl_pkg.public_implementations[impl_name]

        proc_type = ComponentType(name=type_name, category="process")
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
                sub_name = _aadl_name(getattr(sm, "name", "process"))
                sub_name = _unique_name(sub_name, subcomponent_names)
                subcomponent_names.add(sub_name)
                port_subcomponents.add(sub_name)
                proc_impl.subcomponents[sub_name] = Subcomponent(
                    name=sub_name,
                    category="thread",
                    component_type=thread_impl.type_name,
                    component_implementation="impl",
                )
            elif sm.__class__.__name__ == "StateMachineRef":
                sub_name = _aadl_name(getattr(sm, "name", "process_ref"))
                sub_name = _unique_name(sub_name, subcomponent_names)
                subcomponent_names.add(sub_name)
                port_subcomponents.add(sub_name)
                proc_impl.subcomponents[sub_name] = Subcomponent(
                    name=sub_name,
                    category="thread",
                    component_type=_aadl_qualified_name(getattr(sm, "ref", "")),
                )

        for var in getattr(controller, "variables", []):
            data_sub = convert_variable(var)
            data_sub.name = _unique_name(data_sub.name, subcomponent_names)
            subcomponent_names.add(data_sub.name)
            proc_impl.subcomponents[data_sub.name] = data_sub

        for conn in getattr(controller, "connections", []):
            proc_impl.connections.append(convert_connection(conn, port_subcomponents))

        register_impl(proc_impl)
        return proc_impl

    def ensure_robotic_platform(platform: "RoboticPlatformDef") -> SystemImplementation:
        type_name = _aadl_name(platform.name)
        impl_name = f"{type_name}.impl"
        if impl_name in aadl_pkg.public_implementations:
            return aadl_pkg.public_implementations[impl_name]

        sys_type = ComponentType(name=type_name, category="system")
        for ev in getattr(platform, "events", []):
            port = convert_event(ev)
            sys_type.features.setdefault(port.name, port)
        register_type(sys_type)

        sys_impl = SystemImplementation(name=impl_name, type_name=type_name)
        subcomponent_names = set()

        for var in getattr(platform, "variables", []):
            data_sub = convert_variable(var)
            data_sub.name = _unique_name(data_sub.name, subcomponent_names)
            subcomponent_names.add(data_sub.name)
            sys_impl.subcomponents[data_sub.name] = data_sub

        register_impl(sys_impl)
        return sys_impl

    def ensure_module(module: "Module") -> SystemImplementation:
        type_name = _aadl_name(module.name)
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
                sub_name = _aadl_name(getattr(node, "name", "controller"))
                sub_name = _unique_name(sub_name, subcomponent_names)
                subcomponent_names.add(sub_name)
                port_subcomponents.add(sub_name)
                module_impl.subcomponents[sub_name] = Subcomponent(
                    name=sub_name,
                    category="process",
                    component_type=controller_impl.type_name,
                    component_implementation="impl",
                )
            elif node_type == "ControllerRef":
                sub_name = _aadl_name(getattr(node, "name", "controller_ref"))
                sub_name = _unique_name(sub_name, subcomponent_names)
                subcomponent_names.add(sub_name)
                port_subcomponents.add(sub_name)
                module_impl.subcomponents[sub_name] = Subcomponent(
                    name=sub_name,
                    category="process",
                    component_type=_aadl_qualified_name(getattr(node, "ref", "")),
                )
            elif node_type == "StateMachineDef":
                thread_impl = ensure_thread(node)
                sub_name = _aadl_name(getattr(node, "name", "process"))
                sub_name = _unique_name(sub_name, subcomponent_names)
                subcomponent_names.add(sub_name)
                port_subcomponents.add(sub_name)
                module_impl.subcomponents[sub_name] = Subcomponent(
                    name=sub_name,
                    category="thread",
                    component_type=thread_impl.type_name,
                    component_implementation="impl",
                )
            elif node_type == "StateMachineRef":
                sub_name = _aadl_name(getattr(node, "name", "process_ref"))
                sub_name = _unique_name(sub_name, subcomponent_names)
                subcomponent_names.add(sub_name)
                port_subcomponents.add(sub_name)
                module_impl.subcomponents[sub_name] = Subcomponent(
                    name=sub_name,
                    category="thread",
                    component_type=_aadl_qualified_name(getattr(node, "ref", "")),
                )
            elif node_type == "RoboticPlatformDef":
                platform_impl = ensure_robotic_platform(node)
                sub_name = _aadl_name(getattr(node, "name", "platform"))
                sub_name = _unique_name(sub_name, subcomponent_names)
                subcomponent_names.add(sub_name)
                port_subcomponents.add(sub_name)
                module_impl.subcomponents[sub_name] = Subcomponent(
                    name=sub_name,
                    category="system",
                    component_type=platform_impl.type_name,
                    component_implementation="impl",
                )
            elif node_type == "RoboticPlatformRef":
                sub_name = _aadl_name(getattr(node, "name", "platform_ref"))
                sub_name = _unique_name(sub_name, subcomponent_names)
                subcomponent_names.add(sub_name)
                port_subcomponents.add(sub_name)
                module_impl.subcomponents[sub_name] = Subcomponent(
                    name=sub_name,
                    category="system",
                    component_type=_aadl_qualified_name(getattr(node, "ref", "")),
                )

        for conn in getattr(module, "connections", []):
            module_impl.connections.append(convert_connection(conn, port_subcomponents))

        register_impl(module_impl)
        return module_impl

    # ---- top-level package conversion ----
    for record in getattr(rc_pkg, "types", []):
        data_name = _aadl_name(getattr(record, "name", "data"))
        register_type(ComponentType(name=data_name, category="data"))

    for ctl in getattr(rc_pkg, "controllers", []):
        ensure_controller(ctl)

    for sm in getattr(rc_pkg, "machines", []):
        if isinstance(sm, StateMachineDef) or sm.__class__.__name__ == "StateMachineDef":
            ensure_thread(sm)

    for robot in getattr(rc_pkg, "robots", []):
        ensure_robotic_platform(robot)

    for mod in getattr(rc_pkg, "modules", []):
        ensure_module(mod)

    return aadl_pkg


def _aadl_packages_from_input(rc_input: Union[Package, Store]) -> tuple[list[Package], list[AADLPackage]]:
    if hasattr(rc_input, "__iter__") and not isinstance(rc_input, Package):
        robo_packages = list(rc_input.load().values())
        packages = [robocart_package_to_aadl_full(pkg) for pkg in robo_packages]
    else:
        robo_packages = [rc_input]
        packages = [robocart_package_to_aadl_full(rc_input)]
    return robo_packages, packages


def generate_aadl_model(rc_input: Union[Package, Store]) -> list[AADLPackage]:
    _, packages = _aadl_packages_from_input(rc_input)
    return packages


def generate_logical_aadl(rc_input: Union[Package, Store]) -> str:
    packages = generate_aadl_model(rc_input)
    return get_template("logical").render(packages=packages)


def generate_messages_aadl(rc_input: Union[Package, Store]) -> str:
    robo_packages, packages = _aadl_packages_from_input(rc_input)
    return _render_messages(robo_packages, packages)


def generate_aadl(rc_input: Union[Package, Store]) -> Tuple[str, str]:
    robo_packages, packages = _aadl_packages_from_input(rc_input)
    return _render_messages(robo_packages, packages), get_template("logical").render(packages=packages)
