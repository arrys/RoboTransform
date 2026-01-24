from __future__ import annotations
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Union, Literal

ComponentCategory = Literal[
    "system", "process", "thread", "data", "processor", "bus", "device",
    "memory", "virtual_processor", "virtual_bus"
]

FeatureDirection = Literal["in", "out", "in out"]
FeatureCategory = Literal["port", "data_access", "subprogram_access"]
PortCategory = Literal["event", "event_data", "data"]


@dataclass
class PropertyAssociation:
    name: str
    value: Union[str, int, float, bool, List, Dict]
    applies_to: Optional[str] = None

    def to_aadl(self) -> str:
        target = f" ({self.applies_to})" if self.applies_to else ""
        return f"property {self.name} => {self.value}{target};"


@dataclass
class Mode:
    name: str
    initial: bool = False
    properties: List[PropertyAssociation] = field(default_factory=list)

    def to_aadl(self, indent: str = "") -> str:
        initial = "initial " if self.initial else ""
        lines = [f"{indent}{self.name}: {initial}mode;"]
        for prop in self.properties:
            lines.append(f"{indent}  {prop.to_aadl()}")
        return "\n".join(lines)


@dataclass
class Feature:
    name: str
    direction: FeatureDirection
    category: FeatureCategory
    properties: List[PropertyAssociation] = field(default_factory=list)

    def to_aadl(self, indent: str = "") -> str:
        lines = [f"{indent}{self.name}: {self.direction} {self.category};"]
        for p in self.properties:
            lines.append(f"{indent}  {p.to_aadl()}")
        return "\n".join(lines)


@dataclass
class Port(Feature):
    category: FeatureCategory = field(init=False, default="port")
    port_category: PortCategory = "data"
    data_type: Optional[str] = None

    def to_aadl(self, indent: str = "") -> str:
        port_type = "data port"
        if self.port_category == "event":
            port_type = "event port"
        elif self.port_category == "event_data":
            port_type = "event data port"
        dt = f" {self.data_type}" if self.data_type else ""
        lines = [f"{indent}{self.name}: {self.direction} {port_type}{dt};"]
        for p in self.properties:
            lines.append(f"{indent}  {p.to_aadl()}")
        return "\n".join(lines)


@dataclass
class Subcomponent:
    name: str
    category: ComponentCategory
    component_type: str
    component_implementation: Optional[str] = None
    properties: List[PropertyAssociation] = field(default_factory=list)

    def to_aadl(self, indent: str = "") -> str:
        impl_part = f".{self.component_implementation}" if self.component_implementation else ""
        lines = [f"{indent}{self.name}: {self.category} {self.component_type}{impl_part};"]
        for p in self.properties:
            lines.append(f"{indent}  {p.to_aadl()}")
        return "\n".join(lines)


@dataclass
class Connection:
    name: str
    source: str
    destination: str
    bidirectional: bool = False
    properties: List[PropertyAssociation] = field(default_factory=list)

    def to_aadl(self, indent: str = "") -> str:
        arrow = "<->" if self.bidirectional else "->"
        lines = [f"{indent}{self.name}: {self.source} {arrow} {self.destination};"]
        for p in self.properties:
            lines.append(f"{indent}  {p.to_aadl()}")
        return "\n".join(lines)


@dataclass
class ComponentType:
    name: str
    category: ComponentCategory
    features: Dict[str, Feature] = field(default_factory=dict)
    modes: List[Mode] = field(default_factory=list)
    properties: List[PropertyAssociation] = field(default_factory=list)

    def to_aadl(self, indent: str = "") -> str:
        lines = [f"{indent}{self.category} {self.name}"]
        if self.features:
            lines.append(f"{indent}  features")
            for f in self.features.values():
                lines.append(f.to_aadl(indent + "    "))
        if self.modes:
            lines.append(f"{indent}  modes")
            for m in self.modes:
                lines.append(m.to_aadl(indent + "    "))
        if self.properties:
            lines.append(f"{indent}  properties")
            for p in self.properties:
                lines.append(f"{indent}    {p.to_aadl()}")
        lines.append(f"{indent}end {self.name};")
        return "\n".join(lines)


@dataclass
class BehaviorGuard:
    expression: str

    def to_aadl(self) -> str:
        return f"-[{self.expression}]-" if self.expression else ""


@dataclass
class BehaviorState:
    name: str
    initial: bool = False
    final: bool = False


@dataclass
class BehaviorTransition:
    source: str
    destination: str
    guard: Optional[BehaviorGuard] = None

    def to_aadl(self) -> str:
        if self.guard and self.guard.expression:
            return f"{self.source} -[{self.guard.expression}]-> {self.destination};"
        return f"{self.source} -> {self.destination};"


@dataclass
class BehaviorSpecification:
    states: Dict[str, BehaviorState] = field(default_factory=dict)
    transitions: List[BehaviorTransition] = field(default_factory=list)

    def add_state(self, name: str, initial: bool = False, final: bool = False) -> None:
        self.states[name] = BehaviorState(name=name, initial=initial, final=final)

    def add_transition(self, source: str, destination: str, guard_expression: Optional[str] = None) -> None:
        self.transitions.append(
            BehaviorTransition(
                source=source,
                destination=destination,
                guard=BehaviorGuard(guard_expression) if guard_expression else None,
            )
        )

    def to_aadl(self, indent: str = "") -> str:
        lines = [f"{indent}annex behaviour_specification {{**", f"{indent}  mode transitions"]
        for t in self.transitions:
            lines.append(f"{indent}    {t.to_aadl()}")
        lines.append(f"{indent}**}};")
        return "\n".join(lines)


@dataclass
class Parameter:
    name: str
    direction: FeatureDirection
    data_type: str

    def to_aadl(self, indent: str = "") -> str:
        return f"{indent}parameter {self.name}: {self.data_type} {self.direction};"


@dataclass
class SubprogramType:
    name: str
    parameters: List[Parameter] = field(default_factory=list)
    properties: List[PropertyAssociation] = field(default_factory=list)

    def to_aadl(self, indent: str = "") -> str:
        lines = [f"{indent}subprogram type {self.name}"]
        for p in self.parameters:
            lines.append(p.to_aadl(indent + "  "))
        for prop in self.properties:
            lines.append(f"{indent}  {prop.to_aadl()}")
        return "\n".join(lines)


@dataclass
class SubprogramImplementation:
    name: str
    type_name: str
    behavior: Optional[BehaviorSpecification] = None
    properties: List[PropertyAssociation] = field(default_factory=list)

    def to_aadl(self, indent: str = "") -> str:
        lines = [f"{indent}subprogram implementation {self.name} for {self.type_name}"]
        for prop in self.properties:
            lines.append(f"{indent}  {prop.to_aadl()}")
        if self.behavior:
            lines.append(self.behavior.to_aadl(indent + "  "))
        lines.append(f"{indent}end {self.name};")
        return "\n".join(lines)


@dataclass
class SubprogramCall:
    subprogram: str
    arguments: Optional[Dict[str, str]] = None

    def to_aadl(self, indent: str = "") -> str:
        if self.arguments:
            args = ", ".join(f"{k} => {v}" for k, v in self.arguments.items())
            return f"{indent}call {self.subprogram}({args});"
        return f"{indent}call {self.subprogram};"


@dataclass
class ComponentImplementation:
    name: str
    category: str
    type_name: str
    subcomponents: Dict[str, Subcomponent] = field(default_factory=dict)
    connections: List['Connection'] = field(default_factory=list)
    modes: List['Mode'] = field(default_factory=list)
    properties: List['PropertyAssociation'] = field(default_factory=list)
    behavior: Optional['BehaviorSpecification'] = None
    subprogram_calls: List['SubprogramCall'] = field(default_factory=list)

    def to_aadl_header(self, indent: str = "") -> str:
        return f"{indent}{self.category} implementation {self.name} for {self.type_name}"

    def to_aadl(self, indent: str = "") -> str:
        lines = [self.to_aadl_header(indent)]
        if self.properties:
            lines.append(f"{indent}  properties")
            for p in self.properties:
                lines.append(f"{indent}    {p.to_aadl()}")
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
        for call in self.subprogram_calls:
            lines.append(call.to_aadl(indent + "  "))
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
class AADLPackage:
    name: str
    with_packages: List[str] = field(default_factory=list)
    public_types: Dict[str, ComponentType] = field(default_factory=dict)
    public_implementations: Dict[str, ComponentImplementation] = field(default_factory=dict)
    private_types: Dict[str, ComponentType] = field(default_factory=dict)
    private_implementations: Dict[str, ComponentImplementation] = field(default_factory=dict)
    properties: List[PropertyAssociation] = field(default_factory=list)

    def to_aadl(self) -> str:
        lines = [f"package {self.name}", "public"]
        if self.with_packages:
            lines.append(f"  with {', '.join(self.with_packages)};")
        for p in self.properties:
            lines.append(f"  {p.to_aadl()}")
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
