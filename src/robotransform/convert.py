from __future__ import annotations

from typing import TypeAlias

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
from robotransform.aadl_behavior import BehaviorRenderer
from robotransform.aadl_messages import render_messages
from robotransform.filters import type_to_aadl_type
from robotransform.utils import get_template, Store
from robotransform.concepts import Package, StateMachineDef, ControllerDef, RoboticPlatformDef, Variable, Event, Module
from robotransform.names import aadl_id, aadl_name, aadl_qualified_name, unique_name

RoboChartInput: TypeAlias = Package | Store


def robocart_package_to_aadl_full(rc_pkg: Package) -> AADLPackage:
    aadl_pkg = AADLPackage(
        name=aadl_name(rc_pkg.name),
        with_packages=["Base_Types", "messages"],
    )
    behavior_renderer = BehaviorRenderer()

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
        return SubprogramAccess(name=aadl_id(name), direction=direction)

    def transition_guard(transition: object) -> str | None:
        parts: list[str] = []
        trigger = getattr(transition, "trigger", None)
        communication = getattr(trigger, "trigger", None) if trigger else None
        if communication:
            parts.append(f"on dispatch {aadl_name(getattr(communication, 'event', ''))}")
        condition = getattr(transition, "condition", None)
        condition_expr = behavior_renderer.condition_to_aadl(condition)
        if condition_expr:
            parts.append(condition_expr)
        return " and ".join(parts) if parts else None

    def ensure_thread(sm: StateMachineDef) -> ThreadImplementation:
        type_name = aadl_name(sm.name)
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
                state_names.append(aadl_name(raw_name))
            elif node_type == "Initial":
                initial_names.add(aadl_name(getattr(node, "name", "")))
            elif node_type == "Final":
                final_names.add(aadl_name(getattr(node, "name", "")))
            elif node_type in {"Junction", "ProbabilisticJunction"}:
                junction_names.add(aadl_name(getattr(node, "name", "")))

        behavior_state_names = [*state_names, *sorted(junction_names)]
        behavior_state_name_set = set(behavior_state_names)
        terminal_state_name_set = behavior_state_name_set | final_names
        initial_targets: set[str] = set()
        entry_actions = behavior_renderer.state_action_map(sm, "entry")
        exit_actions = behavior_renderer.state_action_map(sm, "exit")
        transitions: list[BehaviorTransition] = []
        for t in getattr(sm, "transitions", []):
            src = aadl_name(getattr(t, "source", ""))
            dst = aadl_name(getattr(t, "target", ""))
            if src in initial_names and dst in behavior_state_name_set:
                initial_targets.add(dst)
            if src in behavior_state_name_set and dst in terminal_state_name_set:
                guard_expr = transition_guard(t)
                guard = BehaviorGuard(guard_expr) if guard_expr else None
                actions = []
                actions.extend(exit_actions.get(src, []))
                actions.extend(behavior_renderer.statement_to_actions(getattr(t, "action", None)))
                if getattr(t, "deadline", None):
                    deadline = behavior_renderer.expression_to_aadl(getattr(t, "deadline"))
                    actions.append(f"-- transition deadline: {deadline};")
                for reset in getattr(t, "reset", []) or []:
                    actions.append(f"-- reset {aadl_name(getattr(reset, 'clock', ''))};")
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

    def connection_endpoint(component: object, event: object, subcomponents: set[str]) -> str:
        component_name = aadl_name(component)
        event_name = aadl_name(event)
        if component_name in subcomponents:
            return f"{component_name}.{event_name}"
        return event_name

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
                    component_type=aadl_qualified_name(getattr(sm, "ref", "")),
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

    def ensure_robotic_platform(platform: RoboticPlatformDef) -> SystemImplementation:
        type_name = aadl_name(platform.name)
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
                    component_type=aadl_qualified_name(getattr(node, "ref", "")),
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
                    component_type=aadl_qualified_name(getattr(node, "ref", "")),
                )
            elif node_type == "RoboticPlatformDef":
                platform_impl = ensure_robotic_platform(node)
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
                    component_type=aadl_qualified_name(getattr(node, "ref", "")),
                )

        for conn in getattr(module, "connections", []):
            module_impl.connections.append(convert_connection(conn, port_subcomponents))

        register_impl(module_impl)
        return module_impl

    # ---- top-level package conversion ----
    for record in getattr(rc_pkg, "types", []):
        data_name = aadl_name(getattr(record, "name", "data"))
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


def _aadl_packages_from_input(rc_input: RoboChartInput) -> tuple[list[Package], list[AADLPackage]]:
    if isinstance(rc_input, Store):
        robo_packages = list(rc_input.load().values())
        packages = [robocart_package_to_aadl_full(pkg) for pkg in robo_packages]
    else:
        robo_packages = [rc_input]
        packages = [robocart_package_to_aadl_full(rc_input)]
    return robo_packages, packages


def generate_aadl_model(rc_input: RoboChartInput) -> list[AADLPackage]:
    _, packages = _aadl_packages_from_input(rc_input)
    return packages


def generate_logical_aadl(rc_input: RoboChartInput) -> str:
    packages = generate_aadl_model(rc_input)
    return get_template("logical").render(packages=packages)


def generate_messages_aadl(rc_input: RoboChartInput) -> str:
    robo_packages, packages = _aadl_packages_from_input(rc_input)
    return render_messages(robo_packages, packages)


def generate_aadl(rc_input: RoboChartInput) -> tuple[str, str]:
    robo_packages, packages = _aadl_packages_from_input(rc_input)
    return render_messages(robo_packages, packages), get_template("logical").render(packages=packages)
