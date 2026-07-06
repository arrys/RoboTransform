from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass
class EventPort:
    name: str
    queue: list[Any] = field(default_factory=list)

    def send(self, value: Any = None) -> None:
        self.queue.append(value)

    def receive(self) -> Any:
        if not self.queue:
            return None
        return self.queue.pop(0)


class EventDataPort(EventPort):
    pass


@dataclass
class Transition:
    source: str
    destination: str
    guard: str | None = None
    actions: list[str] = field(default_factory=list)


class ThreadStateMachine:
    def __init__(self, initial_state: str | None, transitions: list[Transition]):
        self.state = initial_state
        self.transitions = transitions

    def enabled(self) -> list[Transition]:
        return [transition for transition in self.transitions if transition.source == self.state]

    def step(self, transition: Transition) -> None:
        if transition not in self.enabled():
            raise ValueError(f'Transition {transition.source}->{transition.destination} is not enabled')
        self.state = transition.destination


class Process:
    pass


class System:
    pass
