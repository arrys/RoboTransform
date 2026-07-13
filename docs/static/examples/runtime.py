from __future__ import annotations

import ast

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
class GuardSpec:
    expression: str
    kind: str = 'expression'
    parts: list[str] = field(default_factory=list)


@dataclass
class ActionSpec:
    text: str
    kind: str = 'comment'
    source: str | None = None


@dataclass
class Transition:
    source: str
    destination: str
    guard: GuardSpec | str | None = None
    actions: list[ActionSpec | str] = field(default_factory=list)

    @property
    def guard_text(self) -> str | None:
        if self.guard is None:
            return None
        if isinstance(self.guard, GuardSpec):
            return self.guard.expression
        return self.guard

    @property
    def action_texts(self) -> list[str]:
        return [action.text if isinstance(action, ActionSpec) else action for action in self.actions]


class ThreadStateMachine:
    def __init__(self, initial_state: str | None, transitions: list[Transition]):
        self.state = initial_state
        self.transitions = transitions

    def enabled(self) -> list[Transition]:
        return [transition for transition in self.transitions if transition.source == self.state]

    def step(self, transition: Transition) -> None:
        if transition not in self.enabled():
            raise ValueError(f'Transition {transition.source}->{transition.destination} is not enabled')
        for action in transition.actions:
            self._apply_action(action)
        self.state = transition.destination

    def _apply_action(self, action: ActionSpec | str) -> None:
        if isinstance(action, str):
            return
        if action.kind == 'assignment':
            self._apply_assignment(action.text)

    def _apply_assignment(self, text: str) -> None:
        if ':=' not in text:
            return
        left, right = text.rstrip(';').split(':=', 1)
        name = left.strip()
        value = self._literal_value(right.strip())
        if name.isidentifier():
            setattr(self, name, value)

    def _literal_value(self, text: str) -> Any:
        if text == 'true':
            return True
        if text == 'false':
            return False
        try:
            return ast.literal_eval(text)
        except (SyntaxError, ValueError):
            return text


class Process:
    pass


class System:
    pass
