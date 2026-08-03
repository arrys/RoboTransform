from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable

from robotransform.aadl import (
    AADLPackage,
    BehaviorAction,
    BehaviorTransition,
    ComponentImplementation,
    ComponentType,
    ConnectionEndpoint,
    Port,
    Subcomponent,
    SubprogramAccess,
    TypeReference,
)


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
            "import ast",
            "import operator",
            "import re",
            "import time",
            "",
            "from dataclasses import dataclass, field",
            "from typing import Any, Callable, Protocol",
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
            "@dataclass",
            "class EventDataPort(EventPort):",
            "    expected_type: type[Any] | None = None",
            "",
            "    def send(self, value: Any = None) -> None:",
            "        if self.expected_type is not None and not isinstance(value, self.expected_type):",
            "            type_name = self.expected_type.__name__",
            "            raise TypeError(f'The value for port {self.name!r} must have type {type_name}.')",
            "        super().send(value)",
            "",
            "",
            "class Clock(Protocol):",
            "    def now(self) -> float: ...",
            "",
            "    def sleep(self, duration: float) -> None: ...",
            "",
            "",
            "@dataclass",
            "class VirtualClock:",
            "    current_time: float = 0.0",
            "",
            "    def now(self) -> float:",
            "        return self.current_time",
            "",
            "    def advance(self, duration: float) -> None:",
            "        if duration < 0:",
            "            raise ValueError('The duration must not be negative.')",
            "        self.current_time += duration",
            "",
            "    def sleep(self, duration: float) -> None:",
            "        self.advance(duration)",
            "",
            "",
            "class MonotonicClock:",
            "    def now(self) -> float:",
            "        return time.monotonic()",
            "",
            "    def sleep(self, duration: float) -> None:",
            "        time.sleep(duration)",
            "",
            "",
            "@dataclass",
            "class GuardSpec:",
            "    expression: str",
            "    kind: str = 'expression'",
            "    parts: list[str] = field(default_factory=list)",
            "",
            "",
            "@dataclass",
            "class ActionSpec:",
            "    text: str",
            "    kind: str = 'comment'",
            "    source: str | None = None",
            "    condition: str | None = None",
            "    then_actions: list[ActionSpec] = field(default_factory=list)",
            "    else_actions: list[ActionSpec] = field(default_factory=list)",
            "    nested_actions: list[ActionSpec] = field(default_factory=list)",
            "    deadline: str | None = None",
            "",
            "",
            "@dataclass",
            "class StateSpec:",
            "    name: str",
            "    entry_actions: list[ActionSpec] = field(default_factory=list)",
            "    exit_actions: list[ActionSpec] = field(default_factory=list)",
            "    during_actions: list[ActionSpec] = field(default_factory=list)",
            "",
            "",
            "@dataclass",
            "class Transition:",
            "    source: str",
            "    destination: str",
            "    guard: GuardSpec | str | None = None",
            "    actions: list[ActionSpec | str] = field(default_factory=list)",
            "    deadline: str | None = None",
            "    resets: list[str] = field(default_factory=list)",
            "",
            "    @property",
            "    def guard_text(self) -> str | None:",
            "        if self.guard is None:",
            "            return None",
            "        if isinstance(self.guard, GuardSpec):",
            "            return self.guard.expression",
            "        return self.guard",
            "",
            "    @property",
            "    def action_texts(self) -> list[str]:",
            "        return [action.text if isinstance(action, ActionSpec) else action for action in self.actions]",
            "",
            "",
            "class ThreadStateMachine:",
            "    def __init__(",
            "        self,",
            "        initial_state: str | None,",
            "        transitions: list[Transition],",
            "        clock: Clock | None = None,",
            "        states: list[StateSpec] | None = None,",
            "    ):",
            "        self.state = initial_state",
            "        self.transitions = transitions",
            "        self.states = states or []",
            "        self.clock = clock or VirtualClock()",
            "        self._state_entered_at = self.clock.now()",
            "        clock_names = {name for transition in transitions for name in transition.resets}",
            "        self._clock_resets = {name: self.clock.now() for name in clock_names}",
            "        self._initial_state_entered = False",
            "",
            "    def enabled(self) -> list[Transition]:",
            "        candidates = [transition for transition in self.transitions if transition.source == self.state]",
            "        matched = [",
            "            transition for transition in candidates",
            "            if not self._is_else(transition) and self._guard_matches(transition.guard) and self._deadline_matches(transition)",
            "        ]",
            "        if matched:",
            "            return matched",
            "        return [transition for transition in candidates if self._is_else(transition) and self._deadline_matches(transition)]",
            "",
            "    def step(self, transition: Transition) -> None:",
            "        if transition not in self.enabled():",
            "            raise ValueError('The transition is not enabled.')",
            "        self._consume_dispatch_events(transition.guard)",
            "        for action in transition.actions:",
            "            self._apply_action(action)",
            "        self.state = transition.destination",
            "        self._state_entered_at = self.clock.now()",
            "",
            "    def enter_initial_state(self) -> None:",
            "        if self._initial_state_entered or self.state is None:",
            "            return",
            "        for state in self._active_state_specs():",
            "            for action in state.entry_actions:",
            "                self._apply_action(action)",
            "        self._initial_state_entered = True",
            "",
            "    def run_during(self) -> None:",
            "        if self.state is None:",
            "            return",
            "        for state in self._active_state_specs():",
            "            for action in state.during_actions:",
            "                self._apply_action(action)",
            "",
            "    def _active_state_specs(self) -> list[StateSpec]:",
            "        active_states = [",
            "            state for state in self.states",
            "            if state.name == self.state or self.state.startswith(f'{state.name}__')",
            "        ]",
            "        active_states.sort(key=lambda state: state.name.count('__'))",
            "        return active_states",
            "",
            "    def _apply_action(self, action: ActionSpec | str) -> None:",
            "        if isinstance(action, str):",
            "            return",
            "        deadline = float(self._evaluate(action.deadline)) if action.deadline is not None else None",
            "        started_at = self.clock.now()",
            "        if action.kind == 'assignment':",
            "            self._apply_assignment(action.text)",
            "        elif action.kind == 'communication':",
            "            self._apply_communication(action.text)",
            "        elif action.kind == 'call':",
            "            self._apply_call(action.text)",
            "        elif action.kind == 'clock_reset':",
            "            self._apply_clock_reset(action.text)",
            "        elif action.kind == 'wait':",
            "            self._apply_wait(action.text)",
            "        elif action.kind == 'if' and action.condition is not None:",
            "            branch = action.then_actions if self._evaluate(action.condition) else action.else_actions",
            "            for branch_action in branch:",
            "                self._apply_action(branch_action)",
            "        elif action.kind == 'comment':",
            "            for nested_action in action.nested_actions:",
            "                self._apply_action(nested_action)",
            "        if deadline is not None and self.clock.now() - started_at > deadline:",
            "            raise TimeoutError('The action exceeded its deadline.')",
            "",
            "    def _apply_assignment(self, text: str) -> None:",
            "        if ':=' not in text:",
            "            return",
            "        left, right = text.rstrip(';').split(':=', 1)",
            "        value = self._evaluate(right.strip())",
            "        self._assign(ast.parse(left.strip(), mode='eval').body, value)",
            "",
            "    def _assign(self, target: ast.AST, value: Any) -> None:",
            "        if isinstance(target, ast.Name):",
            "            setattr(self, target.id, value)",
            "            return",
            "        evaluator = _ExpressionEvaluator({**vars(self), 'since': self.since})",
            "        if isinstance(target, ast.Attribute):",
            "            setattr(evaluator.visit(target.value), target.attr, value)",
            "            return",
            "        if isinstance(target, ast.Subscript):",
            "            evaluator.visit(target.value)[evaluator.visit(target.slice)] = value",
            "            return",
            "        raise ValueError('The assignment target is not supported.')",
            "",
            "    def _apply_communication(self, text: str) -> None:",
            "        event_match = re.fullmatch(r'-- event ([A-Za-z_]\\w*);', text.strip())",
            "        if event_match:",
            "            port = getattr(self, event_match.group(1), None)",
            "            if isinstance(port, EventPort):",
            "                port.send()",
            "            return",
            "        match = re.fullmatch(r'-- (send|receive|sync) ([A-Za-z_]\\w*)[!?.](.*);', text.strip())",
            "        if match is None:",
            "            return",
            "        operation, name, value_text = match.groups()",
            "        port = getattr(self, name, None)",
            "        if not isinstance(port, EventPort):",
            "            return",
            "        if operation == 'receive':",
            "            target = value_text.strip()",
            "            value = port.receive()",
            "            if target.isidentifier():",
            "                setattr(self, target, value)",
            "        else:",
            "            value = self._evaluate(value_text.strip()) if value_text.strip() else None",
            "            port.send(value)",
            "",
            "    def _apply_call(self, text: str) -> None:",
            "        node = ast.parse(text.rstrip(';'), mode='eval').body",
            "        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Name):",
            "            return",
            "        operation = getattr(self, node.func.id, None)",
            "        if callable(operation):",
            "            evaluator = _ExpressionEvaluator(vars(self))",
            "            operation(*(evaluator.visit(argument) for argument in node.args))",
            "",
            "    def _apply_clock_reset(self, text: str) -> None:",
            "        match = re.fullmatch(r'-- reset ([A-Za-z_]\\w*);', text.strip())",
            "        if match:",
            "            self._clock_resets[match.group(1)] = self.clock.now()",
            "",
            "    def _apply_wait(self, text: str) -> None:",
            "        match = re.fullmatch(r'-- wait\\((.*)\\);', text.strip())",
            "        if match:",
            "            self.clock.sleep(float(self._evaluate(match.group(1))))",
            "",
            "    def since(self, name: str) -> float:",
            "        return self.clock.now() - self._clock_resets.get(name, 0.0)",
            "",
            "    def _deadline_matches(self, transition: Transition) -> bool:",
            "        if transition.deadline is None:",
            "            return True",
            "        deadline = float(self._evaluate(transition.deadline))",
            "        return self.clock.now() - self._state_entered_at <= deadline",
            "",
            "    def _guard_matches(self, guard: GuardSpec | str | None) -> bool:",
            "        if guard is None:",
            "            return True",
            "        if isinstance(guard, str):",
            "            return bool(self._evaluate(guard))",
            "        parts = guard.parts or [guard.expression]",
            "        return all(self._guard_part_matches(part) for part in parts)",
            "",
            "    def _guard_part_matches(self, part: str) -> bool:",
            "        if part.startswith('on dispatch '):",
            "            port = getattr(self, part.removeprefix('on dispatch ').strip(), None)",
            "            return isinstance(port, EventPort) and bool(port.queue)",
            "        if part == 'else':",
            "            return True",
            "        return bool(self._evaluate(part))",
            "",
            "    def _is_else(self, transition: Transition) -> bool:",
            "        guard = transition.guard",
            "        if isinstance(guard, GuardSpec):",
            "            return guard.kind == 'else' or guard.expression == 'else'",
            "        return guard == 'else'",
            "",
            "    def _consume_dispatch_events(self, guard: GuardSpec | str | None) -> None:",
            "        parts = guard.parts or [guard.expression] if isinstance(guard, GuardSpec) else [guard]",
            "        for part in parts:",
            "            if part and part.startswith('on dispatch '):",
            "                port = getattr(self, part.removeprefix('on dispatch ').strip(), None)",
            "                if isinstance(port, EventPort):",
            "                    port.receive()",
            "",
            "    def _evaluate(self, text: str) -> Any:",
            "        expression = re.sub(r'\\b(true|false)\\b', lambda match: match.group(1).title(), text)",
            "        expression = _normalize_sequences(expression)",
            "        expression = _normalize_lambdas(expression)",
            "        expression = _normalize_logic(expression)",
            "        clocks = {name: name for name in self._clock_resets}",
            "        names = {**_COLLECTION_FUNCTIONS, **vars(self), **clocks, 'since': self.since}",
            "        return _ExpressionEvaluator(names).evaluate(expression)",
            "",
            "",
            "def _normalize_sequences(text: str) -> str:",
            "    result: list[str] = []",
            "    index = 0",
            "    while index < len(text):",
            "        if text[index] != '<' or not _is_sequence_start(text, index):",
            "            result.append(text[index])",
            "            index += 1",
            "            continue",
            "        end = _sequence_end(text, index + 1)",
            "        if end is None:",
            "            result.append(text[index])",
            "            index += 1",
            "            continue",
            "        result.extend(('[', _normalize_sequences(text[index + 1:end]), ']'))",
            "        index = end + 1",
            "    return ''.join(result)",
            "",
            "",
            "def _is_sequence_start(text: str, index: int) -> bool:",
            "    prefix = text[:index].rstrip()",
            "    return not prefix or prefix[-1] in '([{,=^!:@'",
            "",
            "",
            "def _sequence_end(text: str, start: int) -> int | None:",
            "    depth = 0",
            "    for index in range(start, len(text)):",
            "        if text[index] in '([{':",
            "            depth += 1",
            "        elif text[index] in ')]}':",
            "            depth -= 1",
            "        elif text[index] == '>' and depth == 0:",
            "            return index",
            "    return None",
            "",
            "",
            "def _normalize_lambdas(text: str) -> str:",
            "    match = re.search(r'\\blambda\\s+(.+?)\\s*@\\s*', text)",
            "    if match is None:",
            "        return text",
            "    declarations = match.group(1).split(',')",
            "    names = [declaration.split(':', 1)[0].strip() for declaration in declarations]",
            "    body_end = _top_level_comma(text, match.end())",
            "    body = _normalize_lambdas(text[match.end():body_end])",
            "    normalized = f\"lambda {', '.join(names)}: {body}\"",
            "    return text[:match.start()] + normalized + _normalize_lambdas(text[body_end:])",
            "",
            "",
            "def _top_level_comma(text: str, start: int) -> int:",
            "    depth = 0",
            "    for index in range(start, len(text)):",
            "        if text[index] in '([{':",
            "            depth += 1",
            "        elif text[index] in ')]}':",
            "            depth -= 1",
            "        elif text[index] == ',' and depth == 0:",
            "            return index",
            "    return len(text)",
            "",
            "",
            "def _normalize_logic(text: str) -> str:",
            "    text = _normalize_groups(text)",
            "    equivalence = _split_top_level(text, ' iff ')",
            "    if len(equivalence) > 1:",
            "        return ' == '.join(f'({_normalize_logic(part)})' for part in equivalence)",
            "    implication = _split_top_level(text, '=>')",
            "    if len(implication) > 1:",
            "        result = _normalize_logic(implication[-1])",
            "        for part in reversed(implication[:-1]):",
            "            result = f'(not ({_normalize_logic(part)}) or ({result}))'",
            "        return result",
            "    text = text.replace(r'\\/', ' or ').replace('/\\\\', ' and ')",
            "    return re.sub(r'\\bcat\\b', '+', text)",
            "",
            "",
            "def _normalize_groups(text: str) -> str:",
            "    pairs = {'(': ')', '[': ']', '{': '}'}",
            "    result: list[str] = []",
            "    index = 0",
            "    while index < len(text):",
            "        opening = text[index]",
            "        if opening not in pairs:",
            "            result.append(opening)",
            "            index += 1",
            "            continue",
            "        closing = pairs[opening]",
            "        depth = 1",
            "        end = index + 1",
            "        while end < len(text) and depth:",
            "            depth += text[end] == opening",
            "            depth -= text[end] == closing",
            "            end += 1",
            "        if depth:",
            "            raise ValueError('The expression has an unmatched bracket.')",
            "        result.extend((opening, _normalize_logic(text[index + 1:end - 1]), closing))",
            "        index = end",
            "    return ''.join(result)",
            "",
            "",
            "def _split_top_level(text: str, operator_text: str) -> list[str]:",
            "    parts: list[str] = []",
            "    start = 0",
            "    depth = 0",
            "    index = 0",
            "    while index < len(text):",
            "        character = text[index]",
            "        if character in '([{':",
            "            depth += 1",
            "        elif character in ')]}':",
            "            depth -= 1",
            "        elif depth == 0 and text.startswith(operator_text, index):",
            "            parts.append(text[start:index].strip())",
            "            index += len(operator_text)",
            "            start = index",
            "            continue",
            "        index += 1",
            "    parts.append(text[start:].strip())",
            "    return parts",
            "",
            "",
            "class _ExpressionEvaluator:",
            "    _binary = {",
            "        ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,",
            "        ast.Div: operator.truediv, ast.Mod: operator.mod, ast.Pow: operator.pow,",
            "        ast.BitXor: operator.add,",
            "    }",
            "    _compare = {",
            "        ast.Eq: operator.eq, ast.NotEq: operator.ne, ast.Lt: operator.lt,",
            "        ast.LtE: operator.le, ast.Gt: operator.gt, ast.GtE: operator.ge,",
            "        ast.In: lambda left, right: left in right, ast.NotIn: lambda left, right: left not in right,",
            "    }",
            "",
            "    def __init__(self, names: dict[str, Any]):",
            "        self.names = names",
            "",
            "    def evaluate(self, text: str) -> Any:",
            "        return self.visit(ast.parse(text, mode='eval').body)",
            "",
            "    def visit(self, node: ast.AST) -> Any:",
            "        if isinstance(node, ast.Constant):",
            "            return node.value",
            "        if isinstance(node, ast.Name):",
            "            if node.id not in self.names:",
            "                raise NameError(f'The name {node.id!r} has no value.')",
            "            return self.names[node.id]",
            "        if isinstance(node, ast.Attribute):",
            "            return getattr(self.visit(node.value), node.attr)",
            "        if isinstance(node, ast.Subscript):",
            "            return self.visit(node.value)[self.visit(node.slice)]",
            "        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):",
            "            function = self.names.get(node.func.id)",
            "            if callable(function) and not node.keywords:",
            "                return function(*(self.visit(argument) for argument in node.args))",
            "        if isinstance(node, ast.Lambda):",
            "            parameter_names = [argument.arg for argument in node.args.args]",
            "            def function(*values: Any) -> Any:",
            "                if len(values) != len(parameter_names):",
            "                    raise TypeError('The lambda has an incorrect number of arguments.')",
            "                names = {**self.names, **dict(zip(parameter_names, values, strict=True))}",
            "                return _ExpressionEvaluator(names).visit(node.body)",
            "            return function",
            "        if isinstance(node, (ast.List, ast.Tuple)):",
            "            values = [self.visit(item) for item in node.elts]",
            "            return values if isinstance(node, ast.List) else tuple(values)",
            "        if isinstance(node, ast.UnaryOp):",
            "            value = self.visit(node.operand)",
            "            if isinstance(node.op, ast.Not):",
            "                return not value",
            "            if isinstance(node.op, ast.USub):",
            "                return -value",
            "        if isinstance(node, ast.BinOp) and type(node.op) in self._binary:",
            "            return self._binary[type(node.op)](self.visit(node.left), self.visit(node.right))",
            "        if isinstance(node, ast.BoolOp):",
            "            values = [bool(self.visit(value)) for value in node.values]",
            "            return all(values) if isinstance(node.op, ast.And) else any(values)",
            "        if isinstance(node, ast.Compare):",
            "            left = self.visit(node.left)",
            "            for operation, comparator in zip(node.ops, node.comparators, strict=True):",
            "                right = self.visit(comparator)",
            "                if not self._compare[type(operation)](left, right):",
            "                    return False",
            "                left = right",
            "            return True",
            "        raise ValueError(f'The expression contains an unsupported item: {type(node).__name__}.')",
            "",
            "",
            "def _head(value: Any) -> Any:",
            "    if not value:",
            "        raise IndexError('The sequence is empty.')",
            "    return value[0]",
            "",
            "",
            "def _last(value: Any) -> Any:",
            "    if not value:",
            "        raise IndexError('The sequence is empty.')",
            "    return value[-1]",
            "",
            "",
            "def _map_sequence(function: Callable[[Any], Any], value: Any) -> list[Any]:",
            "    return [function(item) for item in value]",
            "",
            "",
            "def _filter_sequence(function: Callable[[Any], bool], value: Any) -> list[Any]:",
            "    return [item for item in value if function(item)]",
            "",
            "",
            "def _fold_sequence(function: Callable[[Any, Any], Any], value: Any, initial: Any) -> Any:",
            "    result = initial",
            "    for item in value:",
            "        result = function(result, item)",
            "    return result",
            "",
            "",
            "_COLLECTION_FUNCTIONS = {",
            "    'size': len,",
            "    'head': _head,",
            "    'tail': lambda value: value[1:],",
            "    'front': lambda value: value[:-1],",
            "    'last': _last,",
            "    'mapSeq': _map_sequence,",
            "    'filter': _filter_sequence,",
            "    'foldSeq': _fold_sequence,",
            "    'zipSeqs': lambda left, right: list(zip(left, right, strict=True)),",
            "}",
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
        f"from {options.runtime_module} import ActionSpec, EventDataPort, EventPort, GuardSpec, Process, StateSpec, System, ThreadStateMachine, Transition",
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
            lines.extend(_render_component(package, component_type, implementation))
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def _render_data_type(component_type: ComponentType) -> list[str]:
    lines = [
        "@dataclass",
        f"class {_python_identifier(component_type.name)}:",
    ]
    if not component_type.data_fields:
        lines.append("    pass")
        return lines
    for data_field in component_type.data_fields:
        lines.append(f"    {_python_identifier(data_field.name)}: {_python_type(data_field.data_type)}")
    return lines


def _render_component(package: AADLPackage, component_type: ComponentType, implementation: ComponentImplementation | None) -> list[str]:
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
        lines.append("        ], states=[")
        for state in implementation.behavior.states:
            entry_actions = ", ".join(_action_literal(action) for action in state.entry_actions)
            exit_actions = ", ".join(_action_literal(action) for action in state.exit_actions)
            during_actions = ", ".join(_action_literal(action) for action in state.during_actions)
            lines.append(
                f"            StateSpec(name={state.name!r}, entry_actions=[{entry_actions}], "
                f"exit_actions=[{exit_actions}], during_actions=[{during_actions}]),"
            )
        lines.append("        ])")
        for variable in implementation.behavior.variables:
            lines.append(f"        self.{_python_identifier(variable.name)} = {_default_value(variable.data_type)}")
    elif base_class in {"Process", "System"}:
        lines.append("        super().__init__()")
    else:
        lines.append("        pass")

    for feature in component_type.features.values():
        if isinstance(feature, Port):
            initializer = _port_initializer(package, feature)
            lines.append(f"        self.{_python_identifier(feature.name)} = {initializer}")

    if implementation:
        for subcomponent in implementation.subcomponents.values():
            initializer = _subcomponent_initializer(package, subcomponent)
            lines.append(f"        self.{_python_identifier(subcomponent.name)} = {initializer}")
        for connection in implementation.connections:
            source = _endpoint_expression(connection.source)
            destination = _endpoint_expression(connection.destination)
            if source and destination:
                lines.append(f"        {destination} = {source}")
                if connection.bidirectional:
                    lines.append(f"        {source} = {destination}")

    if component_type.category == "thread" and implementation and implementation.behavior:
        lines.append("        self.enter_initial_state()")

    subprograms = [feature for feature in component_type.features.values() if isinstance(feature, SubprogramAccess)]
    for feature in subprograms:
        parameters = [
            f"{_python_identifier(parameter.name)}: {_python_type(parameter.data_type)}" for parameter in feature.parameters
        ]
        signature = ", ".join(["self", *parameters])
        return_type = _python_type(feature.return_type) if feature.return_type else "None"
        message = f"The operation {feature.name!r} is not implemented."
        lines.extend([
            "",
            f"    def {_python_identifier(feature.name)}({signature}) -> {return_type}:",
            f"        raise NotImplementedError({message!r})",
        ])

    return lines


def _subcomponent_initializer(package: AADLPackage, subcomponent: Subcomponent) -> str:
    component_type = _local_component_type_name(subcomponent.component_type)
    if component_type not in package.public_types:
        return "None"
    if package.public_types[component_type].category == "data":
        return "None"
    return f"{_python_identifier(component_type)}()"


def _port_initializer(package: AADLPackage, port: Port) -> str:
    if port.port_category != "event_data":
        return f"EventPort({port.name!r})"
    expected_type = _runtime_type_expression(package, port.data_type)
    return f"EventDataPort({port.name!r}, expected_type={expected_type})"


def _runtime_type_expression(package: AADLPackage, aadl_type: TypeReference | str | None) -> str:
    if aadl_type is None:
        return "None"
    python_type = _python_type(aadl_type)
    if python_type in {"bool", "float", "int", "str"}:
        return python_type
    local_type = _local_component_type_name(str(aadl_type))
    component_type = package.public_types.get(local_type)
    if component_type and component_type.category == "data":
        return _python_identifier(local_type)
    return "None"


def _local_component_type_name(component_type: str) -> str:
    return str(component_type).split("::")[-1]


def _endpoint_expression(endpoint: ConnectionEndpoint | str) -> str:
    if isinstance(endpoint, ConnectionEndpoint):
        feature = _python_identifier(endpoint.feature)
        if endpoint.component:
            return f"self.{_python_identifier(endpoint.component)}.{feature}"
        return f"self.{feature}"
    parts = str(endpoint).split(".", 1)
    if len(parts) == 2:
        return f"self.{_python_identifier(parts[0])}.{_python_identifier(parts[1])}"
    return f"self.{_python_identifier(str(endpoint))}"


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
    guard = _guard_literal(transition.guard)
    actions = [_action_literal(action) for action in transition.actions]
    return (
        "Transition("
        f"source={transition.source!r}, "
        f"destination={transition.destination!r}, "
        f"guard={guard}, "
        f"actions=[{', '.join(actions)}], "
        f"deadline={transition.deadline!r}, "
        f"resets={transition.resets!r}"
        ")"
    )


def _python_identifier(value: str) -> str:
    clean = re.sub(r"\W", "_", str(value))
    if not clean or clean[0].isdigit():
        clean = f"_{clean}"
    return clean


def _action_text(action: BehaviorAction | str) -> str:
    if isinstance(action, BehaviorAction):
        return action.to_aadl()
    return action


def _guard_literal(guard) -> str:
    if guard is None:
        return "None"
    parts = getattr(guard, "parts", []) or []
    return (
        "GuardSpec("
        f"expression={guard.expression!r}, "
        f"kind={getattr(guard, 'kind', 'expression')!r}, "
        f"parts={parts!r}"
        ")"
    )


def _action_literal(action: BehaviorAction | str) -> str:
    if isinstance(action, BehaviorAction):
        then_actions = ", ".join(_action_literal(item) for item in action.then_actions)
        else_actions = ", ".join(_action_literal(item) for item in action.else_actions)
        nested_actions = ", ".join(_action_literal(item) for item in action.nested_actions)
        return (
            "ActionSpec("
            f"text={action.to_aadl()!r}, "
            f"kind={action.kind!r}, "
            f"source={action.source!r}, "
            f"condition={action.condition!r}, "
            f"then_actions=[{then_actions}], "
            f"else_actions=[{else_actions}], "
            f"nested_actions=[{nested_actions}], "
            f"deadline={action.deadline!r}"
            ")"
        )
    return f"ActionSpec(text={action!r})"


def _python_type(aadl_type: TypeReference | str) -> str:
    if isinstance(aadl_type, TypeReference):
        if aadl_type.collection_kind == "sequence":
            element_type = aadl_type.element_type or aadl_type.name
            return f"list[{_python_type(element_type)}]"
        if aadl_type.collection_kind == "product":
            element_types = aadl_type.element_types or [aadl_type.name]
            return f"tuple[{', '.join(_python_type(element_type) for element_type in element_types)}]"
        if aadl_type.collection_kind == "vector":
            element_type = aadl_type.element_type or aadl_type.name
            return f"list[{_python_type(element_type)}]"
        if aadl_type.collection_kind == "matrix":
            element_type = aadl_type.element_type or aadl_type.name
            return f"list[list[{_python_type(element_type)}]]"
    type_name = str(aadl_type)
    mapping = {
        "Base_Types::Boolean": "bool",
        "Base_Types::Float": "float",
        "Base_Types::Float_32": "float",
        "Base_Types::Float_64": "float",
        "Base_Types::Integer": "int",
        "Base_Types::Integer_8": "int",
        "Base_Types::Integer_16": "int",
        "Base_Types::Integer_32": "int",
        "Base_Types::Integer_64": "int",
        "Base_Types::Natural": "int",
        "Base_Types::Unsigned_8": "int",
        "Base_Types::Unsigned_16": "int",
        "Base_Types::Unsigned_32": "int",
        "Base_Types::Unsigned_64": "int",
        "Base_Types::String": "str",
        "Base_Types::Character": "str",
    }
    if type_name in mapping:
        return mapping[type_name]
    if "::" in type_name:
        type_name = type_name.split("::")[-1]
    return _python_identifier(type_name)


def _default_value(aadl_type: TypeReference | str) -> str:
    python_type = _python_type(aadl_type)
    return {
        "bool": "False",
        "float": "0.0",
        "int": "0",
        "str": "''",
    }.get(python_type, "None")
