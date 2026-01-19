import io
from pathlib import Path
from typing import Dict, List, Optional, Union, TYPE_CHECKING

from robotransform.aadl import (
    AADLPackage, Subcomponent, Port, Mode, BehaviorSpecification, Connection,
    ThreadImplementation, ProcessImplementation, SystemImplementation,
    SubprogramImplementation, Parameter, SubprogramType, SubprogramCall
)
from robotransform.filters import render_component_impl
from robotransform.main import get_template, write_output

# if TYPE_CHECKING:
from robotransform.concepts import Package, StateMachineDef, ControllerDef, RoboticPlatformDef, Variable, Event, Node, Module

def robocart_package_to_aadl_full(rc_pkg: "Package") -> AADLPackage:
    aadl_pkg = AADLPackage(name=str(rc_pkg.name))
    subprogram_registry: Dict[str, SubprogramImplementation] = {}

    # ---- helpers ----
    def convert_variable(var: "Variable") -> Subcomponent:
        return Subcomponent(
            name=var.name,
            category="data",
            component_type=str(var.type)
        )

    def convert_event(ev: "Event") -> Port:
        return Port(
            name=ev.name,
            direction="in",
            port_category="event",
            data_type=str(ev.type) if getattr(ev, "type", None) else "boolean"
        )

    def convert_state(state_node: "Node") -> Mode:
        name = getattr(state_node, "name", "anonymous_state")
        return Mode(name=name)

    def convert_action_to_subprogram(action_name: str, parameters: Optional[List["Variable"]] = None):
        if parameters is None:
            parameters = []
        param_objs = [Parameter(name=p.name, type=p.type, parent=None) for p in parameters]
        sp_type = SubprogramType(name=action_name, parameters=param_objs)
        sp_impl = SubprogramImplementation(name=f"{action_name}_impl", type_name=action_name)
        subprogram_registry[sp_type.name] = sp_impl
        return sp_type, sp_impl

    def add_action_call_to_thread(thread: ThreadImplementation, sp_impl: SubprogramImplementation):
        call = SubprogramCall(subprogram=sp_impl.name)
        thread.subprogram_calls.append(call)

    def convert_state_actions(state_node: "Node") -> ThreadImplementation:
        name = getattr(state_node, "name", "anonymous_state")
        thread = ThreadImplementation(
            name=f"{name}_thread",
            type_name=f"{name}_ThreadType"
        )

        actions = getattr(state_node, "actions", [])
        for act in actions:
            sp_type, sp_impl = convert_action_to_subprogram(act)
            add_action_call_to_thread(thread, sp_impl)

        behavior = BehaviorSpecification()
        for t in getattr(state_node, "transitions", []):
            src = str(getattr(t, "source", ""))
            tgt = str(getattr(t, "target", ""))
            guard_expr = str(getattr(t, "condition", None)) if getattr(t, "condition", None) else None
            behavior.add_transition(src, tgt, guard_expr)
        thread.behavior = behavior

        for nested in getattr(state_node, "nodes", []):
            nested_thread = convert_state_actions(nested)
            thread.subcomponents[nested_thread.name] = nested_thread

        return thread

    def convert_state_machine(sm: "StateMachineDef") -> ProcessImplementation:
        modes = [convert_state(s) for s in getattr(sm, "nodes", [])]
        threads = {getattr(s, "name", f"state_{i}"): convert_state_actions(s)
                   for i, s in enumerate(getattr(sm, "nodes", []))}

        behavior = BehaviorSpecification()
        for t in getattr(sm, "transitions", []):
            src = str(getattr(t, "source", ""))
            tgt = str(getattr(t, "target", ""))
            guard_expr = str(getattr(t, "condition", None)) if getattr(t, "condition", None) else None
            behavior.add_transition(src, tgt, guard_expr)

        return ProcessImplementation(
            name=getattr(sm, "name", "anonymous_sm"),
            type_name=f"{getattr(sm, 'name', 'anonymous_sm')}Type",
            modes=modes,
            subcomponents=threads,
            behavior=behavior
        )

    def convert_controller(controller: "ControllerDef") -> SystemImplementation:
        sys_impl = SystemImplementation(
            name=getattr(controller, "name", "anonymous_controller"),
            type_name=f"{getattr(controller, 'name', 'anonymous_controller')}Type"
        )

        for sm_ref in getattr(controller, "machines", []):
            if sm_ref.__class__.__name__ in ["StateMachineDef", "StateMachine"]:
                proc_impl = convert_state_machine(sm_ref)
                sys_impl.subcomponents[proc_impl.name] = proc_impl

        for ev in getattr(controller, "events", []):
            ev_port = convert_event(ev)
            sys_impl.subcomponents[ev_port.name] = ev_port

        for var in getattr(controller, "variables", []):
            data_comp = convert_variable(var)
            sys_impl.subcomponents[data_comp.name] = data_comp

        for conn in getattr(controller, "connections", []):
            sys_impl.connections.append(Connection(
                name=f"{getattr(conn, 'source', 'src')}_{getattr(conn, 'target', 'tgt')}_conn",
                source=str(getattr(conn, "source", "")),
                destination=str(getattr(conn, "target", "")),
                bidirectional=getattr(conn, "bidirectional", False)
            ))

        return sys_impl

    def convert_robotic_platform(robot: "RoboticPlatformDef") -> SystemImplementation:
        sys_impl = SystemImplementation(
            name=getattr(robot, "name", "anonymous_robot"),
            type_name=f"{getattr(robot, 'name', 'anonymous_robot')}Type"
        )

        for ev in getattr(robot, "events", []):
            ev_port = convert_event(ev)
            sys_impl.subcomponents[ev_port.name] = ev_port

        for var in getattr(robot, "variables", []):
            data_comp = convert_variable(var)
            sys_impl.subcomponents[data_comp.name] = data_comp

        return sys_impl

    def convert_module(module: "Module") -> SystemImplementation:
        module_sys = SystemImplementation(
            name=getattr(module, "name", "anonymous_module"),
            type_name=f"{getattr(module, 'name', 'anonymous_module')}Type"
        )

        for ctl in getattr(module, "controllers", []):
            ctl_sys = convert_controller(ctl)
            module_sys.subcomponents[ctl_sys.name] = ctl_sys

        for conn in getattr(module, "connections", []):
            module_sys.connections.append(Connection(
                name=f"{getattr(conn, 'source', 'src')}_{getattr(conn, 'target', 'tgt')}_conn",
                source=str(getattr(conn, "source", "")),
                destination=str(getattr(conn, "target", "")),
                bidirectional=getattr(conn, "bidirectional", False)
            ))

        return module_sys

    # ---- top-level package conversion ----
    for ctl in getattr(rc_pkg, "controllers", []):
        sys_impl = convert_controller(ctl)
        aadl_pkg.public_implementations[sys_impl.name] = sys_impl

    for sm in getattr(rc_pkg, "machines", []):
        proc_impl = convert_state_machine(sm)
        aadl_pkg.public_implementations[proc_impl.name] = proc_impl

    for robot in getattr(rc_pkg, "robots", []):
        robot_impl = convert_robotic_platform(robot)
        aadl_pkg.public_implementations[robot_impl.name] = robot_impl

    for mod in getattr(rc_pkg, "modules", []):
        mod_sys = convert_module(mod)
        aadl_pkg.public_implementations[mod_sys.name] = mod_sys

    for sp in subprogram_registry.values():
        aadl_pkg.public_implementations[sp.name] = sp

    return aadl_pkg


def dump_aadl(rc_input: Union["Package", "Store"], output: Optional[Union[io.TextIOBase, Path, str]] = None,
              template_name: str = "aadl") -> str:
    # If a Store, render all packages inside it
    if hasattr(rc_input, "__iter__") and not isinstance(rc_input, Package):
        packages = []
        for pkg in rc_input.load().values():
            packages.append(robocart_package_to_aadl_full(pkg))
    else:
        packages = [robocart_package_to_aadl_full(rc_input)]

    template = get_template(template_name)
    data = template.render(packages=packages, render_component_impl=render_component_impl)
    return write_output(data, output)
