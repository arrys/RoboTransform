from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, List, Literal, Optional, Union

ComponentCategory = Literal[
    "system", "process", "thread", "data", "processor", "bus", "device",
    "memory", "virtual_processor", "virtual_bus"
]

FeatureDirection = Literal["in", "out", "in out"]
PortCategory = Literal["event", "event_data", "data"]
SubprogramAccessDirection = Literal["requires", "provides"]
TypeCollectionKind = Literal["scalar", "sequence", "vector", "matrix", "product"]


@dataclass
class Mode:
    name: str
    initial: bool = False

    def to_aadl(self, indent: str = "") -> str:
        initial = "initial " if self.initial else ""
        lines = [f"{indent}{self.name}: {initial}mode;"]
        return "\n".join(lines)


@dataclass
class Port:
    name: str
    direction: FeatureDirection
    port_category: PortCategory = "data"
    data_type: Optional[Union["TypeReference", str]] = None

    def to_aadl(self, indent: str = "") -> str:
        port_type = "data port"
        if self.port_category == "event":
            port_type = "event port"
        elif self.port_category == "event_data":
            port_type = "event data port"
        data_type = sequence_payload_classifier(self.data_type) or self.data_type
        dt = f" {data_type}" if data_type else ""
        return f"{indent}{self.name}: {self.direction} {port_type}{dt};"


@dataclass
class SubprogramAccess:
    name: str
    direction: SubprogramAccessDirection = "provides"
    subprogram_type: Optional[str] = None
    parameters: List["SubprogramParameter"] = field(default_factory=list)
    return_type: Optional[Union["TypeReference", str]] = None

    def to_aadl(self, indent: str = "") -> str:
        subprogram_type = f" {self.subprogram_type}" if self.subprogram_type else ""
        return f"{indent}{self.name}: {self.direction} subprogram access{subprogram_type};"


@dataclass
class SubprogramParameter:
    name: str
    data_type: Union["TypeReference", str]


Feature = Union[Port, SubprogramAccess]


@dataclass
class TypeReference:
    name: str
    collection_kind: TypeCollectionKind = "scalar"
    element_type: Optional[Union["TypeReference", str]] = None
    element_types: List[Union["TypeReference", str]] = field(default_factory=list)
    dimensions: List[Optional[int]] = field(default_factory=list)
    source: Optional[str] = None

    def to_aadl(self) -> str:
        return self.name

    def __str__(self) -> str:
        return self.to_aadl()


def sequence_payload_classifier(type_ref: TypeReference | str | None) -> str | None:
    """Name opaque sequence payloads used by the navigation Behaviour Annex."""
    if isinstance(type_ref, TypeReference) and type_ref.collection_kind == "sequence":
        return {
            "messages::BoolLidarMask": "messages::BoolLidarMaskHistory",
            "messages::LaserScan": "messages::LaserScanHistory",
        }.get(str(type_ref.element_type))
    return None


@dataclass
class DataField:
    name: str
    data_type: Union[TypeReference, str]
    access: str = "provides"

    def to_aadl(self, indent: str = "") -> str:
        return f"{indent}{self.name}: {self.access} data access {self.data_type};"


@dataclass
class Subcomponent:
    name: str
    category: ComponentCategory
    component_type: Union[TypeReference, str]
    component_implementation: Optional[str] = None

    def to_aadl(self, indent: str = "") -> str:
        impl_part = f".{self.component_implementation}" if self.component_implementation else ""
        return f"{indent}{self.name}: {self.category} {self.component_type}{impl_part};"


@dataclass
class ConnectionEndpoint:
    feature: str
    component: Optional[str] = None

    def to_aadl(self) -> str:
        if self.component:
            return f"{self.component}.{self.feature}"
        return self.feature


@dataclass
class Connection:
    name: str
    source: Union[ConnectionEndpoint, str]
    destination: Union[ConnectionEndpoint, str]
    bidirectional: bool = False
    kind: str = "port"

    def to_aadl(self, indent: str = "") -> str:
        arrow = "<->" if self.bidirectional else "->"
        return (
            f"{indent}{self.name}: {self.kind} {_endpoint_to_aadl(self.source)} "
            f"{arrow} {_endpoint_to_aadl(self.destination)};"
        )


@dataclass
class ComponentType:
    name: str
    category: ComponentCategory
    features: Dict[str, Feature] = field(default_factory=dict)
    data_fields: List[DataField] = field(default_factory=list)
    modes: List[Mode] = field(default_factory=list)
    extends: Optional[str] = None

    def to_aadl(self, indent: str = "") -> str:
        extension = f" extends {self.extends}" if self.extends else ""
        lines = [f"{indent}{self.category} {self.name}{extension}"]
        if self.features or self.data_fields:
            lines.append(f"{indent}  features")
            for f in self.features.values():
                lines.append(f.to_aadl(indent + "    "))
            for data_field in self.data_fields:
                lines.append(data_field.to_aadl(indent + "    "))
        if self.modes:
            lines.append(f"{indent}  modes")
            for m in self.modes:
                lines.append(m.to_aadl(indent + "    "))
        lines.append(f"{indent}end {self.name};")
        return "\n".join(lines)


@dataclass
class ConditionGuard:
    condition: Optional[str] = None
    dispatch_events: List[str] = field(default_factory=list)

    def to_expression(self) -> str:
        parts = [f"on dispatch {event}" for event in self.dispatch_events]
        if self.condition is not None:
            parts.append(f"({self.condition})" if parts else self.condition)
        return " and ".join(parts)


@dataclass
class ElseGuard:
    dispatch_events: List[str] = field(default_factory=list)

    def to_expression(self) -> str:
        return " and ".join([*(f"on dispatch {event}" for event in self.dispatch_events), "else"])


Guard = Union[ConditionGuard, ElseGuard]


@dataclass(kw_only=True)
class ActionMetadata:
    text: str = ""
    source: Optional[str] = None
    deadline: Optional[str] = None
    role: Optional[Literal["entry", "exit", "during"]] = None

    def to_aadl(self) -> str:
        return self.text or _render_action(self)


@dataclass
class Assignment(ActionMetadata):
    target: str
    value: str


@dataclass
class Send(ActionMetadata):
    port: str
    value: Optional[str] = None


@dataclass
class Receive(ActionMetadata):
    port: str
    target: str


@dataclass
class CallOperation(ActionMetadata):
    name: str
    arguments: List[str] = field(default_factory=list)


@dataclass
class Wait(ActionMetadata):
    duration: str


@dataclass
class ResetClock(ActionMetadata):
    name: str


@dataclass
class If(ActionMetadata):
    condition: str
    then_actions: List["Action"] = field(default_factory=list)
    else_actions: List["Action"] = field(default_factory=list)


@dataclass
class Sequence(ActionMetadata):
    actions: List["Action"] = field(default_factory=list)


@dataclass
class Skip(ActionMetadata):
    pass


Action = Union[Assignment, Send, Receive, CallOperation, Wait, ResetClock, If, Sequence, Skip]


def _render_action(action: Action) -> str:
    match action:
        case Assignment(target=target, value=value):
            return f"{target} := {value};"
        case Send(port=port, value=None):
            return f"-- event {port};"
        case Send(port=port, value=value):
            return f"-- send {port}!{value};"
        case Receive(port=port, target=target):
            return f"-- receive {port}?{target};"
        case CallOperation(name=name, arguments=arguments):
            return f"{name}({', '.join(arguments)});"
        case Wait(duration=duration):
            return f"-- wait({duration});"
        case ResetClock(name=name):
            return f"-- reset {name};"
        case If(condition=condition):
            return f"-- if {condition} then ... end;"
        case Sequence(actions=actions):
            return " ".join(item.to_aadl() for item in actions)
        case Skip():
            return "null;"
    raise TypeError(f"Unsupported action: {type(action).__name__}")


def _annex_expression(expression: str, names: dict[str, str]) -> str | None:
    # RoboChart collection and timing expressions need their original semantics.
    term = r"(?:[a-zA-Z][a-zA-Z0-9_]*|[0-9]+(?:\.[0-9]+)?)"
    if not re.fullmatch(rf"{term}(?:\s*[-+*/]\s*{term})*", expression.strip()):
        return None
    return re.sub(r"[a-zA-Z][a-zA-Z0-9_]*", lambda match: names.get(match[0].lower(), match[0]), expression)


def _annex_actions(actions: list[Action], names: dict[str, str]) -> list[str] | None:
    identifier = r"[a-zA-Z][a-zA-Z0-9_]*"
    result = []
    for action in actions:
        if action.deadline is not None:
            return None
        match action:
            case Assignment(target=target, value=value) if re.fullmatch(identifier, target):
                expression = _annex_expression(value, names)
                if expression is None:
                    return None
                result.append(f"{names.get(target.lower(), target)} := {expression}")
            case Send(port=port, value=None):
                result.append(f"{port}!")
            case Send(port=port, value=value):
                expression = _annex_expression(value, names)
                if expression is None:
                    return None
                result.append(f"{port}!({expression})")
            case Receive(port=port, target=target) if re.fullmatch(identifier, target):
                result.append(f"{port}?({names.get(target.lower(), target)})")
            case Sequence(actions=children):
                rendered = _annex_actions(children, names)
                if rendered is None:
                    return None
                result.extend(rendered)
            case _:
                return None
    return result


@dataclass
class BehaviorVariable:
    name: str
    data_type: Union[TypeReference, str]

    def to_aadl(self, indent: str = "") -> str:
        return f"{indent}{self.name}: {self.data_type};"


@dataclass
class BehaviorState:
    name: str
    initial: bool = False
    final: bool = False
    entry_actions: List[Action] = field(default_factory=list)
    exit_actions: List[Action] = field(default_factory=list)
    during_actions: List[Action] = field(default_factory=list)
    trace: dict[str, object] = field(default_factory=dict)

    def to_aadl(self, indent: str = "", complete: bool = False) -> str:
        qualifiers = []
        if self.initial:
            qualifiers.append("initial")
        if self.final:
            qualifiers.append("final")
        elif complete:
            qualifiers.append("complete")
        qualifier = f"{' '.join(qualifiers)} " if qualifiers else ""
        return f"{indent}{self.name}: {qualifier}state;"


@dataclass
class BehaviorTransition:
    source: str
    destination: str
    guard: Optional[Guard] = None
    actions: List[Action] = field(default_factory=list)
    deadline: Optional[str] = None
    resets: List[str] = field(default_factory=list)
    trace: dict[str, object] = field(default_factory=dict)

    def to_aadl(
        self,
        indent: str = "",
        name: str = "transition",
        variable_names: dict[str, str] | None = None,
    ) -> str:
        expression = self.guard.to_expression() if self.guard else ""
        expression = expression.replace("/\\", " and ").replace("\\/", " or ")
        for original, replacement in (variable_names or {}).items():
            expression = re.sub(rf"\b{re.escape(original)}\b", replacement, expression, flags=re.IGNORECASE)
        guard = f" -[{expression}]-> "
        names = {original.lower(): replacement for original, replacement in (variable_names or {}).items()}
        actions = _annex_actions(self.actions, names)
        block = " { " + "; ".join(actions) + " }" if actions else ""
        return f"{indent}{name}: {self.source}{guard}{self.destination}{block};"


@dataclass
class BehaviorSpecification:
    variables: List[BehaviorVariable] = field(default_factory=list)
    states: List[BehaviorState] = field(default_factory=list)
    transitions: List[BehaviorTransition] = field(default_factory=list)
    initial_state: Optional[str] = None
    initial_actions: List[Action] = field(default_factory=list)

    def to_aadl(self, indent: str = "") -> str:
        lines = [f"{indent}annex behavior_specification {{**"]
        state_names = {state.name.lower() for state in self.states}
        variable_names = {
            variable.name: f"var_{variable.name}" if variable.name.lower() in state_names else variable.name
            for variable in self.variables
        }
        if self.variables:
            lines.append(f"{indent}  variables")
            for variable in self.variables:
                lines.append(f"{indent}    {variable_names[variable.name]}: {variable.data_type};")
            lines.append("")
        if self.states:
            complete_states = {
                transition.source
                for transition in self.transitions
                if transition.guard and transition.guard.dispatch_events
            }
            if not self.transitions:
                complete_states.update(state.name for state in self.states if state.initial)
            lines.append(f"{indent}  states")
            for state in self.states:
                lines.append(state.to_aadl(indent + "    ", state.name in complete_states))
            lines.append("")
        if self.transitions:
            lines.append(f"{indent}  transitions")
        for index, transition in enumerate(self.transitions):
            lines.append(transition.to_aadl(indent + "    ", f"t{index}", variable_names))
        lines.append(f"{indent}**}};")
        return "\n".join(lines)


def _endpoint_to_aadl(endpoint: ConnectionEndpoint | str) -> str:
    if isinstance(endpoint, ConnectionEndpoint):
        return endpoint.to_aadl()
    return endpoint


@dataclass
class ComponentImplementation:
    name: str
    category: str
    type_name: str
    subcomponents: Dict[str, Subcomponent] = field(default_factory=dict)
    connections: List['Connection'] = field(default_factory=list)
    modes: List['Mode'] = field(default_factory=list)
    behavior: Optional['BehaviorSpecification'] = None

    def to_aadl_header(self, indent: str = "") -> str:
        return f"{indent}{self.category} implementation {self.name}"

    def to_aadl(self, indent: str = "") -> str:
        lines = [self.to_aadl_header(indent)]
        if self.subcomponents:
            lines.append(f"{indent}  subcomponents")
            for s in self.subcomponents.values():
                lines.append(s.to_aadl(indent + "    "))
        if self.connections:
            lines.append(f"{indent}  connections")
            for c in self.connections:
                lines.append(c.to_aadl(indent + "    "))
        if self.modes:
            lines.append(f"{indent}  modes")
            for m in self.modes:
                lines.append(m.to_aadl(indent + "    "))
        if self.behavior:
            lines.append(self.behavior.to_aadl(indent + "  "))
        lines.append(f"{indent}end {self.name};")
        return "\n".join(lines)


@dataclass
class ThreadImplementation(ComponentImplementation):
    category: str = field(init=False, default="thread")

@dataclass
class ProcessImplementation(ComponentImplementation):
    category: str = field(init=False, default="process")

@dataclass
class SystemImplementation(ComponentImplementation):
    category: str = field(init=False, default="system")


@dataclass
class OperationBody:
    parameters: List[SubprogramParameter]
    behavior: BehaviorSpecification
    initial_values: Dict[str, str] = field(default_factory=dict)
    unsupported: List[str] = field(default_factory=list)


@dataclass
class AADLPackage:
    name: str
    with_packages: List[str] = field(default_factory=list)
    public_types: Dict[str, ComponentType] = field(default_factory=dict)
    public_implementations: Dict[str, ComponentImplementation] = field(default_factory=dict)
    private_types: Dict[str, ComponentType] = field(default_factory=dict)
    private_implementations: Dict[str, ComponentImplementation] = field(default_factory=dict)
    operations: Dict[str, Union[OperationBody, str]] = field(default_factory=dict)

    def to_aadl(self) -> str:
        from robotransform.aadl.io import embed_aadl_model

        return embed_aadl_model(self, self._render_aadl())

    def _render_aadl(self) -> str:
        if self.name == "Adaptation_Legitimate":
            from .legitimate import render_navigation_legitimate

            annex_package = render_navigation_legitimate(self)
            if annex_package is not None:
                return annex_package
        if self.name in {"Adaptation_Analyse", "Adaptation_Monitor", "Adaptation_Plan"}:
            from .navigation import render_navigation_thread

            annex_package = render_navigation_thread(self)
            if annex_package is not None:
                return annex_package
        lines = [f"package {self.name}", "public"]
        if self.with_packages:
            lines.append(f"  with {', '.join(self.with_packages)};")
        for t in self.public_types.values():
            lines.append(t.to_aadl("  "))
        for i in self.public_implementations.values():
            lines.append(i.to_aadl("  "))
        if self.private_types or self.private_implementations:
            lines.append("private")
            for t in self.private_types.values():
                lines.append(t.to_aadl("  "))
            for i in self.private_implementations.values():
                lines.append(i.to_aadl("  "))
        lines.append(f"end {self.name};")
        return "\n".join(lines)
