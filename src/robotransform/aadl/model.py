from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from typing import Dict, List, Literal, Optional, Union

ComponentCategory = Literal[
    "system", "process", "thread", "data", "processor", "bus", "device",
    "memory", "virtual_processor", "virtual_bus"
]

FeatureDirection = Literal["in", "out", "in out"]
PortCategory = Literal["event", "event_data", "data"]
SubprogramAccessDirection = Literal["requires", "provides"]
TypeCollectionKind = Literal["scalar", "sequence", "vector", "matrix", "product"]


def _port_name(name: str) -> str:
    # AADL reserves stop for a thread's outgoing stop signal.
    return "rc_stop" if name.lower() == "stop" else name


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
        return f"{indent}{_port_name(self.name)}: {self.direction} {port_type}{dt};"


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
            return f"{self.component}.{_port_name(self.feature)}"
        return _port_name(self.feature)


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


def _annex_actions(
    actions: list[Action], names: dict[str, str], calls: dict[tuple[str, int], str],
) -> list[str] | None:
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
                result.append(f"{_port_name(port)}!")
            case Send(port=port, value=value):
                expression = _annex_expression(value, names)
                if expression is None:
                    return None
                result.append(f"{_port_name(port)}!({expression})")
            case Receive(port=port, target=target) if re.fullmatch(identifier, target):
                result.append(f"{_port_name(port)}?({names.get(target.lower(), target)})")
            case CallOperation(name=name, arguments=arguments) if (name, len(arguments)) in calls:
                rendered = [_annex_expression(argument, names) for argument in arguments]
                if any(argument is None for argument in rendered):
                    return None
                result.append(f"{calls[name, len(arguments)]}!({', '.join(rendered)})")
            case Sequence(actions=children):
                rendered = _annex_actions(children, names, calls)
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
        calls: dict[tuple[str, int], str] | None = None,
    ) -> str:
        expression = ""
        if self.guard:
            events = self.guard.dispatch_events
            if events:
                expression = "on dispatch " + " and ".join(map(_port_name, events))
            elif isinstance(self.guard, ElseGuard):
                expression = "otherwise"
            else:
                expression = self.guard.condition or ""
        expression = expression.replace("/\\", " and ").replace("\\/", " or ").replace("==", "=")
        for original, replacement in (variable_names or {}).items():
            expression = re.sub(rf"\b{re.escape(original)}\b", replacement, expression, flags=re.IGNORECASE)
        guard = f" -[{expression}]-> "
        names = {original.lower(): replacement for original, replacement in (variable_names or {}).items()}
        actions = _annex_actions(self.actions, names, calls or {})
        block = " { " + "; ".join(actions) + " }" if actions else ""
        return f"{indent}{name}: {self.source}{guard}{self.destination}{block};"


@dataclass
class BehaviorSpecification:
    variables: List[BehaviorVariable] = field(default_factory=list)
    states: List[BehaviorState] = field(default_factory=list)
    transitions: List[BehaviorTransition] = field(default_factory=list)
    initial_state: Optional[str] = None
    initial_actions: List[Action] = field(default_factory=list)

    def _startup_actions(self, initial: str | None) -> list[Action]:
        return [
            *self.initial_actions,
            *(action for state in self.states if initial == state.name or (initial or "").startswith(state.name + "__")
              for action in state.entry_actions),
        ]

    def to_aadl(
        self, indent: str = "", component_type: ComponentType | None = None,
        calls: dict[tuple[str, int], str] | None = None,
    ) -> str:
        lines = [f"{indent}annex behavior_specification {{**"]
        state_names = {state.name.lower() for state in self.states}
        variables = {variable.name.lower(): variable for variable in self.variables}
        if component_type:
            for transition in self.transitions:
                for action in _annex_sequence(transition.actions):
                    if not isinstance(action, Receive):
                        continue
                    port = component_type.features.get(action.port)
                    if isinstance(port, Port) and port.data_type and re.fullmatch(r"[a-zA-Z]\w*", action.target):
                        data_type = sequence_payload_classifier(port.data_type) or port.data_type
                        variables.setdefault(action.target.lower(), BehaviorVariable(action.target, data_type))
        variable_names = {
            variable.name: f"var_{variable.name}" if variable.name.lower() in state_names else variable.name
            for variable in variables.values()
        }
        if variables:
            lines.append(f"{indent}  variables")
            for variable in variables.values():
                lines.append(f"{indent}    {variable_names[variable.name]}: {variable.data_type};")
            lines.append("")
        states, transitions = self._annex_graph()
        initial = self.initial_state or next((state.name for state in states if state.initial), None)
        defaults = {"Base_Types::Boolean": "false", "Base_Types::Integer": "0", "Base_Types::Float": "0.0"}
        initialization = [
            Assignment(variable.name, defaults[str(variable.data_type)])
            for variable in self.variables if str(variable.data_type) in defaults
        ]
        if calls:
            startup = self._startup_actions(initial)
            names = {original.lower(): replacement for original, replacement in variable_names.items()}
            has_call = any(isinstance(action, CallOperation) and (action.name, len(action.arguments)) in calls
                           for action in _annex_sequence(startup))
            if has_call and _annex_actions(startup, names, calls) is not None:
                initialization.extend(startup)
        if initial and initialization:
            used_names = {state.name.lower() for state in states} | set(variables)
            name = "initialise_variables"
            while name in used_names:
                name += "_state"
            states = [BehaviorState(name, initial=True), *(replace(state, initial=False) for state in states)]
            transitions.insert(0, ("initialise_values", BehaviorTransition(name, initial, actions=initialization)))
        if states:
            complete_states = {
                transition.source
                for _, transition in transitions
                if transition.guard and transition.guard.dispatch_events
            }
            sources = {transition.source for _, transition in transitions}
            complete_states.update(state.name for state in states if state.name not in sources)
            lines.append(f"{indent}  states")
            for state in states:
                lines.append(state.to_aadl(indent + "    ", state.name in complete_states))
            lines.append("")
        if transitions:
            lines.append(f"{indent}  transitions")
        for name, transition in transitions:
            lines.append(transition.to_aadl(indent + "    ", name, variable_names, calls))
        lines.append(f"{indent}**}};")
        return "\n".join(lines)

    def _annex_graph(self) -> tuple[list[BehaviorState], list[tuple[str, BehaviorTransition]]]:
        # A dispatch condition can name ports, while a value guard belongs on an execution transition.
        guarded = {
            (transition.source, tuple(transition.guard.dispatch_events))
            for transition in self.transitions
            if isinstance(transition.guard, ConditionGuard) and transition.guard.condition
            and transition.guard.dispatch_events
        }
        states = list(self.states)
        transitions = []
        dispatch_states = {}
        dispatch_receives = {}
        for key in guarded:
            receives = [
                (transition.actions[0].port, transition.actions[0].target)
                if transition.actions and isinstance(transition.actions[0], Receive)
                and transition.actions[0].port in key[1] else None
                for transition in self.transitions
                if transition.source == key[0] and transition.guard and tuple(transition.guard.dispatch_events) == key[1]
            ]
            if receives[0] is not None and all(receive == receives[0] for receive in receives):
                dispatch_receives[key] = Receive(*receives[0])

        used_names = {state.name.lower() for state in states} | {variable.name.lower() for variable in self.variables}
        fallbacks = {}
        for index, transition in enumerate(self.transitions):
            guard = transition.guard
            key = (transition.source, tuple(guard.dispatch_events) if guard else ())
            if key not in guarded:
                transitions.append((f"t{index}", transition))
                continue
            if key not in dispatch_states:
                state_index = len(states)
                while (name := f"dispatch_guard_{state_index}") in used_names:
                    state_index += 1
                used_names.add(name)
                states.append(BehaviorState(name))
                dispatch_states[key] = name
                actions = [dispatch_receives[key]] if key in dispatch_receives else []
                transitions.append((f"dispatch_{index}", BehaviorTransition(
                    transition.source, name, ConditionGuard(dispatch_events=list(key[1])), actions,
                )))
                fallbacks[key] = (f"fallback_{index}", BehaviorTransition(name, transition.source, ElseGuard()))
            if isinstance(guard, ElseGuard) or not guard.condition:
                fallbacks.pop(key, None)
            actions = transition.actions[1:] if key in dispatch_receives else transition.actions
            transitions.append((f"t{index}", replace(
                transition, source=dispatch_states[key], guard=replace(guard, dispatch_events=[]), actions=actions,
            )))
        return states, [*transitions, *fallbacks.values()]


def _annex_sequence(actions: list[Action]):
    for action in actions:
        if isinstance(action, Sequence):
            yield from _annex_sequence(action.actions)
        else:
            yield action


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

    def to_aadl(
        self, indent: str = "", component_type: ComponentType | None = None,
        subprograms: dict[tuple[str, int], tuple[str, str]] | None = None,
    ) -> str:
        lines = [self.to_aadl_header(indent)]
        if self.subcomponents or subprograms:
            lines.append(f"{indent}  subcomponents")
            for s in self.subcomponents.values():
                lines.append(s.to_aadl(indent + "    "))
            for name, classifier in (subprograms or {}).values():
                lines.append(f"{indent}    {name}: subprogram {classifier};")
        if self.connections:
            lines.append(f"{indent}  connections")
            for c in self.connections:
                lines.append(c.to_aadl(indent + "    "))
        if self.modes:
            lines.append(f"{indent}  modes")
            for m in self.modes:
                lines.append(m.to_aadl(indent + "    "))
        if self.behavior:
            calls = {key: name for key, (name, _) in (subprograms or {}).items()}
            lines.append(self.behavior.to_aadl(indent + "  ", component_type, calls))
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

    def _operation_body(self, name: str, owner: str | None) -> OperationBody | None:
        seen = set()
        while True:
            if name.startswith(self.name + "::"):
                name = name.removeprefix(self.name + "::")
                owner = None
            scoped = f"{owner}::{name}" if owner else name
            key = scoped if scoped in self.operations else name
            if key in seen:
                return None
            seen.add(key)
            operation = self.operations.get(key)
            if not isinstance(operation, str):
                return operation
            owner, _, _ = key.rpartition("::")
            name = operation

    def _operation_subprograms(self):
        declarations = []
        instances = {}
        types = self.public_types | self.private_types
        implementations = self.public_implementations | self.private_implementations
        classifiers = {name.lower() for name in types}
        owners = {}
        for implementation in implementations.values():
            if implementation.category == "process":
                for part in implementation.subcomponents.values():
                    if part.category == "thread":
                        thread = part.component_type.removeprefix(self.name + "::")
                        owners.setdefault(thread, set()).add(implementation.type_name)

        for implementation in implementations.values():
            behavior = implementation.behavior
            if implementation.category != "thread" or behavior is None:
                continue
            thread_owners = owners.get(implementation.type_name, set())
            owner, = thread_owners if len(thread_owners) == 1 else (None,)
            component_type = types.get(implementation.type_name)
            used_names = {name.lower() for name in implementation.subcomponents}
            used_names.update(item.name.lower() for item in [*behavior.states, *behavior.variables])
            if component_type:
                used_names.update(name.lower() for name in component_type.features)
            calls = {}
            initial = behavior.initial_state or next((state.name for state in behavior.states if state.initial), None)
            sequences = [behavior._startup_actions(initial), *(edge.actions for edge in behavior.transitions)]
            for actions in sequences:
                for action in _annex_sequence(actions):
                    if not isinstance(action, CallOperation):
                        continue
                    key = (action.name, len(action.arguments))
                    if (key in calls or action.deadline is not None
                            or (len(thread_owners) > 1 and "::" not in action.name)
                            or any(_annex_expression(argument, {}) is None for argument in action.arguments)):
                        continue
                    operation = self._operation_body(action.name, owner)
                    if not operation or len(operation.parameters) != len(action.arguments):
                        continue
                    if any(
                        not re.fullmatch(r"\w+(?:::\w+)?", str(parameter.data_type))
                        or (isinstance(parameter.data_type, TypeReference)
                            and parameter.data_type.collection_kind != "scalar")
                        for parameter in operation.parameters
                    ):
                        continue
                    instance = action.name.rsplit("::", 1)[-1]
                    while instance.lower() in used_names:
                        instance += "_call"
                    used_names.add(instance.lower())
                    classifier = f"{implementation.name.replace('.', '_')}_{instance}_operation"
                    while classifier.lower() in classifiers:
                        classifier += "_type"
                    classifiers.add(classifier.lower())
                    lines = [f"  subprogram {classifier}"]
                    if operation.parameters:
                        lines.append("    features")
                        lines.extend(f"      {p.name}: in parameter {p.data_type};" for p in operation.parameters)
                    declarations.extend([*lines, f"  end {classifier};"])
                    calls[key] = (instance, classifier)
            if calls:
                instances[implementation.name] = calls
        return declarations, instances

    def to_aadl(self) -> str:
        if self.name == "Adaptation_Legitimate":
            from .legitimate import render_navigation_legitimate

            annex_package = render_navigation_legitimate(self)
            if annex_package is not None:
                return annex_package
        if self.name in {"Adaptation_Analyse", "Adaptation_Monitor", "Adaptation_Plan", "Adaptation_Execute", "Adaptation_Knowledge"}:
            from .navigation import render_navigation_thread

            annex_package = render_navigation_thread(self)
            if annex_package is not None:
                return annex_package
        lines = [f"package {self.name}", "public"]
        if self.with_packages:
            lines.append(f"  with {', '.join(self.with_packages)};")
        declarations, subprograms = self._operation_subprograms()
        lines.extend(declarations)
        for t in self.public_types.values():
            lines.append(t.to_aadl("  "))
        for i in self.public_implementations.values():
            lines.append(i.to_aadl("  ", self.public_types.get(i.type_name), subprograms.get(i.name)))
        if self.private_types or self.private_implementations:
            lines.append("private")
            for t in self.private_types.values():
                lines.append(t.to_aadl("  "))
            for i in self.private_implementations.values():
                component_type = self.private_types.get(i.type_name) or self.public_types.get(i.type_name)
                lines.append(i.to_aadl("  ", component_type, subprograms.get(i.name)))
        lines.append(f"end {self.name};")
        return "\n".join(lines)
