from __future__ import annotations

import ast
import re
import time
from dataclasses import dataclass, field
from typing import Any, Protocol

from robotransform.expressions.runtime import (
    _EXPRESSION_FUNCTIONS,
    _ExpressionEvaluator,
    _guard_parts,
    _normalize_expression,
    _set_item,
)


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
    kind: str = 'expression'
    parts: list[str] = field(default_factory=list)


@dataclass
class ActionSpec:
    text: str
    kind: str = 'comment'
    source: str | None = None
    condition: str | None = None
    then_actions: list[ActionSpec] = field(default_factory=list)
    else_actions: list[ActionSpec] = field(default_factory=list)
    nested_actions: list[ActionSpec] = field(default_factory=list)
    deadline: str | None = None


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
    guard: GuardSpec | str | None = None
    actions: list[ActionSpec | str] = field(default_factory=list)
    deadline: str | None = None
    resets: list[str] = field(default_factory=list)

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
        return [transition for transition in candidates if self._is_else(transition) and self._deadline_matches(transition)]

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
        transition_texts = set(transition.action_texts)
        for action in actions:
            if action.text not in transition_texts:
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

    def _apply_action(self, action: ActionSpec | str) -> None:
        if isinstance(action, str):
            return
        deadline = float(self._evaluate(action.deadline)) if action.deadline is not None else None
        started_at = self.clock.now()
        if action.kind == 'assignment':
            self._apply_assignment(action.text)
        elif action.kind == 'communication':
            self._apply_communication(action.text)
        elif action.kind == 'call':
            self._apply_call(action.text)
        elif action.kind == 'clock_reset':
            self._apply_clock_reset(action.text)
        elif action.kind == 'wait':
            self._apply_wait(action.text)
        elif action.kind == 'if' and action.condition is not None:
            branch = action.then_actions if self._evaluate(action.condition) else action.else_actions
            for branch_action in branch:
                self._apply_action(branch_action)
        elif action.kind == 'comment':
            for nested_action in action.nested_actions:
                self._apply_action(nested_action)
        elif action.kind == 'unsupported':
            raise NotImplementedError(f'The runtime does not support this action: {action.text}')
        if deadline is not None and self.clock.now() - started_at > deadline:
            raise TimeoutError('The action exceeded its deadline.')

    def _apply_assignment(self, text: str) -> None:
        if ':=' not in text:
            return
        left, right = text.rstrip(';').split(':=', 1)
        value = self._evaluate(right.strip())
        self._assign(ast.parse(left.strip(), mode='eval').body, value)

    def _assign(self, target: ast.AST, value: Any) -> None:
        if isinstance(target, ast.Name):
            setattr(self, target.id, value)
            return
        evaluator = _ExpressionEvaluator({**vars(self), 'since': self.since})
        if isinstance(target, ast.Attribute):
            setattr(evaluator.visit(target.value), target.attr, value)
            return
        if isinstance(target, ast.Subscript):
            _set_item(evaluator.visit(target.value), evaluator.visit(target.slice), value)
            return
        raise ValueError('The assignment target is not supported.')

    def _apply_communication(self, text: str) -> None:
        event_match = re.fullmatch(r'-- event ([A-Za-z_]\w*);', text.strip())
        if event_match:
            port = getattr(self, event_match.group(1), None)
            if isinstance(port, EventPort):
                port.send()
            return
        match = re.fullmatch(r'-- (send|receive|sync) ([A-Za-z_]\w*)[!?.](.*);', text.strip())
        if match is None:
            return
        operation, name, value_text = match.groups()
        port = getattr(self, name, None)
        if not isinstance(port, EventPort):
            return
        if operation == 'receive':
            target = value_text.strip()
            value = port.receive()
            if target.isidentifier():
                setattr(self, target, value)
        else:
            value = self._evaluate(value_text.strip()) if value_text.strip() else None
            port.send(value)

    def _apply_call(self, text: str) -> None:
        node = ast.parse(_normalize_expression(text.rstrip(';')), mode='eval').body
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Name):
            return
        operation = getattr(self, node.func.id, None)
        if callable(operation):
            evaluator = _ExpressionEvaluator(self._expression_names())
            operation(*(evaluator.visit(argument) for argument in node.args))

    def _apply_clock_reset(self, text: str) -> None:
        match = re.fullmatch(r'-- reset ([A-Za-z_]\w*);', text.strip())
        if match:
            self._clock_resets[match.group(1)] = self.clock.now()

    def _apply_wait(self, text: str) -> None:
        match = re.fullmatch(r'-- wait\((.*)\);', text.strip())
        if match:
            self.clock.sleep(float(self._evaluate(match.group(1))))

    def since(self, name: str) -> float:
        return self.clock.now() - self._clock_resets.get(name, 0.0)

    def since_entry(self, name: str) -> float:
        if name not in self._state_entry_times:
            raise ValueError(f'The state {name!r} has no entry time.')
        return self.clock.now() - self._state_entry_times[name]

    def _deadline_matches(self, transition: Transition) -> bool:
        if transition.deadline is None:
            return True
        deadline = float(self._evaluate(transition.deadline))
        return self.clock.now() - self._state_entered_at <= deadline

    def _guard_matches(self, guard: GuardSpec | str | None) -> bool:
        if guard is None:
            return True
        if isinstance(guard, str):
            return all(self._guard_part_matches(part) for part in _guard_parts(guard))
        parts = guard.parts or _guard_parts(guard.expression)
        return all(self._guard_part_matches(part) for part in parts)

    def _guard_part_matches(self, part: str) -> bool:
        if part.startswith('on dispatch '):
            port = getattr(self, part.removeprefix('on dispatch ').strip(), None)
            return isinstance(port, EventPort) and bool(port.queue)
        if part == 'else':
            return True
        return bool(self._evaluate(part))

    def _is_else(self, transition: Transition) -> bool:
        guard = transition.guard
        if isinstance(guard, GuardSpec):
            return guard.kind == 'else' or guard.expression == 'else'
        return guard == 'else'

    def _consume_dispatch_events(self, guard: GuardSpec | str | None) -> None:
        parts = guard.parts or _guard_parts(guard.expression) if isinstance(guard, GuardSpec) else _guard_parts(guard or '')
        for part in parts:
            if part and part.startswith('on dispatch '):
                port = getattr(self, part.removeprefix('on dispatch ').strip(), None)
                if isinstance(port, EventPort):
                    port.receive()

    def _evaluate(self, text: str) -> Any:
        return _ExpressionEvaluator(self._expression_names()).evaluate(_normalize_expression(text))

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
