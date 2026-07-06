from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable

from robotransform.aadl import AADLPackage, BehaviorTransition, ComponentImplementation, ComponentType, Port, SubprogramAccess


@dataclass(frozen=True)
class PythonCodegenOptions:
    runtime_module: str = "runtime"


def generate_python_from_aadl(
    aadl_input: AADLPackage | Iterable[AADLPackage],
    options: PythonCodegenOptions | None = None,
) -> dict[str, str]:
    packages = [aadl_input] if isinstance(aadl_input, AADLPackage) else list(aadl_input)
    options = options or PythonCodegenOptions()
    output = {f"{options.runtime_module}.py": _render_runtime()}
    for package in packages:
        output[f"{_python_identifier(package.name).lower()}.py"] = _render_package(package, options)
    return output


def _render_runtime() -> str:
    return "\n".join(
        [
            "from __future__ import annotations",
            "",
            "from dataclasses import dataclass, field",
            "from typing import Any, Callable",
            "",
            "",
            "@dataclass",
            "class EventPort:",
            "    name: str",
            "    queue: list[Any] = field(default_factory=list)",
            "",
            "    def send(self, value: Any = None) -> None:",
            "        self.queue.append(value)",
            "",
            "    def receive(self) -> Any:",
            "        if not self.queue:",
            "            return None",
            "        return self.queue.pop(0)",
            "",
            "",
            "class EventDataPort(EventPort):",
            "    pass",
            "",
            "",
            "@dataclass",
            "class Transition:",
            "    source: str",
            "    destination: str",
            "    guard: str | None = None",
            "    actions: list[str] = field(default_factory=list)",
            "",
            "",
            "class ThreadStateMachine:",
            "    def __init__(self, initial_state: str | None, transitions: list[Transition]):",
            "        self.state = initial_state",
            "        self.transitions = transitions",
            "",
            "    def enabled(self) -> list[Transition]:",
            "        return [transition for transition in self.transitions if transition.source == self.state]",
            "",
            "    def step(self, transition: Transition) -> None:",
            "        if transition not in self.enabled():",
            "            raise ValueError(f'Transition {transition.source}->{transition.destination} is not enabled')",
            "        self.state = transition.destination",
            "",
            "",
            "class Process:",
            "    pass",
            "",
            "",
            "class System:",
            "    pass",
            "",
        ]
    )


def _render_package(package: AADLPackage, options: PythonCodegenOptions) -> str:
    lines = [
        "from __future__ import annotations",
        "",
        "from dataclasses import dataclass",
        f"from {options.runtime_module} import EventDataPort, EventPort, Process, System, ThreadStateMachine, Transition",
        "",
        "",
    ]
    for component_type in package.public_types.values():
        if component_type.category == "data":
            lines.extend(_render_data_type(component_type))
            lines.append("")
    for component_type in package.public_types.values():
        if component_type.category != "data":
            implementation = _find_implementation(package, component_type)
            lines.extend(_render_component(component_type, implementation))
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def _render_data_type(component_type: ComponentType) -> list[str]:
    return [
        "@dataclass",
        f"class {_python_identifier(component_type.name)}:",
        "    pass",
    ]


def _render_component(component_type: ComponentType, implementation: ComponentImplementation | None) -> list[str]:
    class_name = _python_identifier(component_type.name)
    base_class = {
        "system": "System",
        "process": "Process",
        "thread": "ThreadStateMachine",
    }.get(component_type.category, "object")
    lines = [f"class {class_name}({base_class}):", "    def __init__(self):"]
    if component_type.category == "thread" and implementation and implementation.behavior:
        initial_state = _initial_state(implementation)
        transitions = [_transition_literal(transition) for transition in implementation.behavior.transitions]
        lines.append(f"        super().__init__({initial_state!r}, [")
        for transition in transitions:
            lines.append(f"            {transition},")
        lines.append("        ])")
    elif base_class in {"Process", "System"}:
        lines.append("        super().__init__()")
    else:
        lines.append("        pass")

    for feature in component_type.features.values():
        if isinstance(feature, Port):
            port_class = "EventDataPort" if feature.port_category == "event_data" else "EventPort"
            lines.append(f"        self.{_python_identifier(feature.name)} = {port_class}({feature.name!r})")
        elif isinstance(feature, SubprogramAccess):
            lines.append(f"        self.{_python_identifier(feature.name)} = self.{_python_identifier(feature.name)}")

    if implementation:
        for subcomponent in implementation.subcomponents.values():
            lines.append(f"        self.{_python_identifier(subcomponent.name)} = None")

    subprograms = [feature for feature in component_type.features.values() if isinstance(feature, SubprogramAccess)]
    for feature in subprograms:
        lines.extend(["", f"    def {_python_identifier(feature.name)}(self, *args, **kwargs):", "        raise NotImplementedError"])

    return lines


def _find_implementation(package: AADLPackage, component_type: ComponentType) -> ComponentImplementation | None:
    for implementation in package.public_implementations.values():
        if implementation.type_name == component_type.name:
            return implementation
    return None


def _initial_state(implementation: ComponentImplementation) -> str | None:
    if not implementation.behavior:
        return None
    for state in implementation.behavior.states:
        if state.initial:
            return state.name
    return implementation.behavior.states[0].name if implementation.behavior.states else None


def _transition_literal(transition: BehaviorTransition) -> str:
    guard = transition.guard.expression if transition.guard else None
    return (
        "Transition("
        f"source={transition.source!r}, "
        f"destination={transition.destination!r}, "
        f"guard={guard!r}, "
        f"actions={transition.actions!r}"
        ")"
    )


def _python_identifier(value: str) -> str:
    clean = re.sub(r"\W", "_", str(value))
    if not clean or clean[0].isdigit():
        clean = f"_{clean}"
    return clean
