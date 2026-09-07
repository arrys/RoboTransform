from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Callable, Protocol

from robotransform.expressions.helpers import _EXPRESSION_FUNCTIONS, _set_item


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


@dataclass
class EventDataPort(EventPort):
    expected_type: type[Any] | None = None

    def send(self, value: Any = None) -> None:
        if self.expected_type is not None and not isinstance(value, self.expected_type):
            type_name = self.expected_type.__name__
            raise TypeError(f'The value for port {self.name!r} must have type {type_name}.')
        super().send(value)


class Clock(Protocol):
    def now(self) -> float: ...

    def sleep(self, duration: float) -> None: ...


@dataclass
class VirtualClock:
    current_time: float = 0.0

    def now(self) -> float:
        return self.current_time

    def advance(self, duration: float) -> None:
        if duration < 0:
            raise ValueError('The duration must not be negative.')
        self.current_time += duration

    def sleep(self, duration: float) -> None:
        self.advance(duration)


class MonotonicClock:
    def now(self) -> float:
        return time.monotonic()

    def sleep(self, duration: float) -> None:
        time.sleep(duration)


@dataclass
class GuardSpec:
    expression: str
    predicate: Callable[[Any], bool]
    otherwise: bool = False
    events: list[str] = field(default_factory=list)

    def __post_init__(self):
        if not callable(self.predicate):
            raise TypeError('A guard requires a compiled predicate.')


@dataclass
class ActionSpec:
    text: str
    effect: Callable[[Any], Any]
    key: str
    source: str | None = None
    deadline: Callable[[Any], float] | None = None

    def __post_init__(self):
        if not callable(self.effect):
            raise TypeError('An action requires a compiled effect.')


@dataclass
class StateSpec:
    name: str
    entry_actions: list[ActionSpec] = field(default_factory=list)
    exit_actions: list[ActionSpec] = field(default_factory=list)
    during_actions: list[ActionSpec] = field(default_factory=list)


@dataclass
class Transition:
    source: str
    destination: str
    guard: GuardSpec | None = None
    actions: list[ActionSpec] = field(default_factory=list)
    deadline: Callable[[Any], float] | None = None
    resets: list[str] = field(default_factory=list)

    @property
    def guard_text(self) -> str | None:
        if self.guard is None:
            return None
        return self.guard.expression

    @property
    def action_texts(self) -> list[str]:
        return [action.text for action in self.actions]


class ThreadStateMachine:
    def __init__(
        self,
        initial_state: str | None,
        transitions: list[Transition],
        clock: Clock | None = None,
        states: list[StateSpec] | None = None,
    ):
        self.state = initial_state
        self.transitions = transitions
        self.states = states or []
        self.clock = clock or VirtualClock()
        self._state_entered_at = self.clock.now()
        clock_names = {name for transition in transitions for name in transition.resets}
        self._clock_resets = {name: self.clock.now() for name in clock_names}
        self._state_entry_times = {name: self.clock.now() for name in self._active_state_names()}
        self._initial_state_entered = False

    def enabled(self) -> list[Transition]:
        candidates = [transition for transition in self.transitions if self._source_matches(transition.source)]
        matched = [
            transition for transition in candidates
            if not self._is_else(transition) and self._guard_matches(transition.guard) and self._deadline_matches(transition)
        ]
        if matched:
            return matched
        return [transition for transition in candidates
                if self._is_else(transition) and self._guard_matches(transition.guard) and self._deadline_matches(transition)]

    def step(self, transition: Transition) -> None:
        if transition not in self.enabled():
            raise ValueError('The transition is not enabled.')
        self._consume_dispatch_events(transition.guard)
        previous_states = self._active_state_specs()
        next_states = self._state_specs_for(transition.destination)
        next_names = {state.name for state in next_states}
        for state in reversed(previous_states):
            if state.name not in next_names:
                self._apply_missing_actions(state.exit_actions, transition)
        for action in transition.actions:
            self._apply_action(action)
        previous_names = {state.name for state in previous_states}
        self.state = transition.destination
        self._state_entered_at = self.clock.now()
        for state in next_states:
            if state.name not in previous_names:
                self._state_entry_times[state.name] = self._state_entered_at
                self._apply_missing_actions(state.entry_actions, transition)

    def _source_matches(self, source: str) -> bool:
        return self.state == source or bool(self.state and self.state.startswith(f"{source}__"))

    def _apply_missing_actions(self, actions: list[ActionSpec], transition: Transition) -> None:
        transition_keys = {action.key for action in transition.actions}
        for action in actions:
            if action.key not in transition_keys:
                self._apply_action(action)

    def enter_initial_state(self) -> None:
        if self._initial_state_entered or self.state is None:
            return
        for state in self._active_state_specs():
            for action in state.entry_actions:
                self._apply_action(action)
        self._initial_state_entered = True

    def run_during(self) -> None:
        if self.state is None:
            return
        for state in self._active_state_specs():
            for action in state.during_actions:
                self._apply_action(action)

    def _active_state_specs(self) -> list[StateSpec]:
        return self._state_specs_for(self.state)

    def _state_specs_for(self, state_name: str | None) -> list[StateSpec]:
        active_states = [
            state for state in self.states
            if state_name and (state.name == state_name or state_name.startswith(f'{state.name}__'))
        ]
        active_states.sort(key=lambda state: state.name.count('__'))
        return active_states

    def _active_state_names(self) -> set[str]:
        return {state.name for state in self._active_state_specs()}

    def _apply_action(self, action: ActionSpec) -> None:
        deadline = float(action.deadline(self)) if action.deadline is not None else None
        started_at = self.clock.now()
        action.effect(self)
        if deadline is not None and self.clock.now() - started_at > deadline:
            raise TimeoutError('The action exceeded its deadline.')

    def _apply_actions(self, actions: list[ActionSpec]) -> None:
        for action in actions:
            self._apply_action(action)

    def _set_variable(self, name: str, value: Any) -> None:
        setattr(self, name, value)

    @staticmethod
    def _set_attribute(receiver: Any, name: str, value: Any) -> None:
        setattr(receiver, name, value)

    @staticmethod
    def _set_item(receiver: Any, index: Any, value: Any) -> None:
        _set_item(receiver, index, value)

    def _port(self, name: str) -> EventPort:
        port = getattr(self, name, None)
        if not isinstance(port, EventPort):
            raise ValueError(f'The event port {name!r} does not exist.')
        return port

    def _send(self, name: str, value: Any = None) -> None:
        self._port(name).send(value)

    def _receive(self, name: str, setter: Callable) -> None:
        value = self._port(name).receive()
        setter(self, value)

    def _reset_clock(self, name: str) -> None:
        self._clock_resets[name] = self.clock.now()

    def _invoke(self, name: str, arguments: list[Any]) -> Any:
        operation = self._expression_names().get(name, getattr(self, name, None))
        if not callable(operation):
            raise ValueError(f'The operation {name!r} is not bound.')
        return operation(*arguments)

    def since(self, name: str) -> float:
        return self.clock.now() - self._clock_resets.get(name, 0.0)

    def since_entry(self, name: str) -> float:
        if name not in self._state_entry_times:
            raise ValueError(f'The state {name!r} has no entry time.')
        return self.clock.now() - self._state_entry_times[name]

    def _deadline_matches(self, transition: Transition) -> bool:
        if transition.deadline is None:
            return True
        deadline = float(transition.deadline(self))
        return self.clock.now() - self._state_entered_at <= deadline

    def _guard_matches(self, guard: GuardSpec | None) -> bool:
        return guard is None or bool(guard.predicate(self))

    def _has_event(self, name: str) -> bool:
        port = getattr(self, name, None)
        return isinstance(port, EventPort) and bool(port.queue)

    def _is_else(self, transition: Transition) -> bool:
        return transition.guard is not None and transition.guard.otherwise

    def _consume_dispatch_events(self, guard: GuardSpec | None) -> None:
        for name in guard.events if guard else []:
            self._port(name).receive()

    def _expression_names(self) -> dict[str, Any]:
        clocks = {name: name for name in self._clock_resets}
        types = getattr(self, '_expression_types', {})
        operations = getattr(self, '_expression_operations', {})
        states = {state.name: state.name for state in self.states}
        primitives = {'boolean': bool, 'int': int, 'real': float, 'string': str}
        return {
            **_EXPRESSION_FUNCTIONS, **primitives, **types, **operations, **vars(self), **clocks, **states,
            'since': self.since, 'sinceEntry': self.since_entry,
            'robo_since': self.since, 'robo_since_entry': self.since_entry,
        }


class Process:
    pass


class System:
    pass
