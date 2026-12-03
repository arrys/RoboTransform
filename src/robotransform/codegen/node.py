"""Compile one component's behavior into native rpclpy callbacks."""
from __future__ import annotations

import ast
import hashlib
import json
from dataclasses import fields, is_dataclass

from robotransform.aadl.model import (
    Action,
    Assignment,
    CallOperation,
    ConditionGuard,
    ElseGuard,
    If,
    Port,
    Receive,
    ResetClock,
    Send,
    Sequence,
    Skip,
    SubprogramAccess,
    TypeReference,
    Wait,
)
from robotransform.codegen.names import _frame, _validate_identifiers
from robotransform.codegen.names import _python_identifier as _id
from robotransform.codegen.operations import OperationCompiler
from robotransform.codegen.types import _default_value
from robotransform.expressions.compiler import compile_expression, parse_assignment_target
from robotransform.expressions.helpers import _EXPRESSION_FUNCTIONS

_CLOCK_HELPERS = {"robo_since": "_since", "robo_since_entry": "_since_entry"}


def _action_key(action: Action) -> str:
    def semantic(value):
        if is_dataclass(value):
            return {"$type": type(value).__name__, **{
                item.name: semantic(getattr(value, item.name))
                for item in fields(value) if item.name not in {'text', 'source'}
            }}
        if isinstance(value, list):
            return [semantic(item) for item in value]
        return value
    return hashlib.sha256(json.dumps(semantic(action), sort_keys=True).encode()).hexdigest()[:20]


def _walk(actions):
    for action in actions:
        yield action
        if isinstance(action, Sequence):
            yield from _walk(action.actions)
        elif isinstance(action, If):
            yield from _walk(action.then_actions)
            yield from _walk(action.else_actions)


def _active(phase, state):
    return f"({phase} == {state!r} or {phase}.startswith({(state + '__')!r}))"


class NodeCompiler:
    def __init__(self, package, classifier, implementation, data_names, options, navigation_routines=(), *,
                 operation_catalog=None, operation_scope=None):
        self.package = package
        self.classifier = classifier
        self.behavior = implementation.behavior
        self.data_names = data_names
        self.options = options
        self.navigation_routines = navigation_routines
        self.port_channel = "message" if options.message_channels else "event"
        self.methods = []
        self.sequence = 0
        context = package.name + '::' + classifier.name
        _validate_identifiers([var.name for var in self.behavior.variables], context + ' variables')
        _validate_identifiers([state.name for state in self.behavior.states], context + ' states')
        self.variables = {var.name: var.data_type for var in self.behavior.variables}
        self.ports = {name: port for name, port in classifier.features.items() if isinstance(port, Port)}
        self.operations = {name: feature for name, feature in classifier.features.items() if isinstance(feature, SubprogramAccess)}
        self.generated_operations = (OperationCompiler(self, operation_catalog or {}, operation_scope or package.name)
                                     if options.fully_generated else None)
        self.timed_guards = set()
        all_actions = list(self.behavior.initial_actions)
        all_actions.extend(action for state in self.behavior.states
                           for action in (*state.entry_actions, *state.exit_actions, *state.during_actions))
        all_actions.extend(action for transition in self.behavior.transitions for action in transition.actions)
        for action in _walk(all_actions):
            if isinstance(action, (Assignment, Receive)):
                target = parse_assignment_target(action.target)
                if isinstance(target, ast.Name):
                    self.variables.setdefault(target.id, None)
                    if isinstance(action, Receive) and self.variables[target.id] is None:
                        port = self.ports.get(action.port)
                        data_type = port.data_type if port else None
                        if isinstance(data_type, TypeReference) and data_type.collection_kind == "sequence":
                            self.variables[target.id] = data_type
        _validate_identifiers(self.variables, context + ' variables')
        self.during_states = {state.name: state for state in self.behavior.states if state.during_actions}
        for name in self.during_states:
            if not options.fully_generated:
                self.unsupported("during actions require fully generated scheduling")
            if any(state.name.startswith(name + "__") for state in self.behavior.states):
                self.unsupported(f"during actions on composite state {name!r} are unsupported")
        for transition in self.behavior.transitions:
            if transition.deadline is not None:
                self.unsupported("transition deadlines are unsupported by generated scheduling")
            if transition.resets and not options.fully_generated:
                self.unsupported("clock resets require fully generated timer support")
            if isinstance(transition.guard, ConditionGuard) and transition.guard.condition:
                _, reads_clock = self.expression(transition.guard.condition, guard=True)
                if reads_clock:
                    self.timed_guards.add(id(transition))
            for name in transition.guard.dispatch_events if transition.guard else []:
                self.require_port(name, 'receive')
        for action in _walk(all_actions):
            if action.deadline is not None:
                self.unsupported("action deadlines are unsupported by generated scheduling")
            if isinstance(action, (Wait, ResetClock)) and not options.fully_generated:
                self.unsupported("waits and clock resets require fully generated timer support")
            if isinstance(action, (Send, Receive)):
                self.require_port(action.port, 'send' if isinstance(action, Send) else 'receive')

    def unsupported(self, reason):
        raise ValueError(f"rpclpy: {self.package.name}::{self.classifier.name}: {reason}.")

    def require_port(self, name, action):
        port = self.ports.get(name)
        if port is None:
            self.unsupported(f"{action} references undeclared port {name!r}")
        allowed = {'out', 'in out'} if action == 'send' else {'in', 'in out'}
        if port.direction not in allowed:
            self.unsupported(f"cannot {action} on {port.direction!r} port {name!r}")

    def frame(self, name, kind="Port"):
        return _frame(self.package, self.classifier.name, name, kind)

    def read(self, cls):
        return f"self.read_knowledge(lambda: knowledge.{cls}(self._scope))"

    def expression(self, source, owner=None, local_names=None, *, guard=False):
        compiler = self
        operation_scope = local_names is not None
        local_names = local_names or {}
        compiled = ast.parse(compile_expression(source), mode="eval").body
        environment = compiled.args.args[0].arg
        reads_clock = False

        class Names(ast.NodeTransformer):
            def visit_Call(self, node):
                nonlocal reads_clock
                func = node.func
                if (isinstance(func, ast.Subscript) and isinstance(func.value, ast.Name)
                        and func.value.id == environment and isinstance(func.slice, ast.Constant)
                        and func.slice.value in _CLOCK_HELPERS):
                    if not compiler.options.fully_generated or operation_scope:
                        compiler.unsupported("clock expressions require fully generated state-machine timer support")
                    reads_clock = True
                    method = _CLOCK_HELPERS[func.slice.value]
                    if method == "_since_entry":
                        state = node.args[0].value.replace("::", "__")
                        names = [item.name for item in compiler.behavior.states]
                        matches = [name for name in names if name.endswith("__" + state)]
                        if state not in names:
                            if len(matches) != 1:
                                compiler.unsupported(f"unknown or ambiguous state clock {state!r}")
                            state = matches[0]
                        node.args = [ast.Constant(state)]
                    else:
                        node.args = [ast.Constant(node.args[0].value.rsplit("::", 1)[-1])]
                    node.func = ast.Attribute(value=ast.Name(id="self", ctx=ast.Load()), attr=method, ctx=ast.Load())
                    return node
                if (compiler.generated_operations is not None and isinstance(func, ast.Subscript)
                        and isinstance(func.value, ast.Name) and func.value.id == environment
                        and isinstance(func.slice, ast.Constant)):
                    name = func.slice.value
                    if name not in compiler.data_names and name not in _EXPRESSION_FUNCTIONS and name not in {
                        "boolean", "int", "real", "string", *(binding for binding, _ in compiler.navigation_routines),
                    }:
                        compiler.unsupported(f"unresolved function {name!r} in expression")
                return self.generic_visit(node)

            def visit_Subscript(self, node):
                if isinstance(node.value, ast.Name) and node.value.id == environment and isinstance(node.slice, ast.Constant):
                    name = node.slice.value
                    if name in {"since", "sinceEntry", "robo_since", "robo_since_entry"}:
                        compiler.unsupported("clock expressions require an rpclpy timer API")
                    if name in local_names:
                        replacement = local_names[name]
                    elif name in compiler.variables:
                        replacement = "_owner" if name == owner else f"self.var_{_id(name)}"
                    elif name in compiler.data_names:
                        replacement = compiler.data_names[name]
                    elif name in _EXPRESSION_FUNCTIONS:
                        replacement = f"_functions[{name!r}]"
                    elif name in {"boolean", "int", "real", "string"}:
                        replacement = {"boolean": "bool", "int": "int", "real": "float", "string": "str"}[name]
                    elif name in compiler.operations:
                        replacement = f"self.op_{_id(name)}"
                    else:
                        replacement = f"self.config['Constants'][{name!r}]"
                    return ast.parse(replacement, mode="eval").body
                return self.generic_visit(node)

        expression = ast.unparse(ast.fix_missing_locations(Names().visit(compiled.body)))
        return (expression, reads_clock) if guard else expression

    def assignment(self, target, value, local_names=None):
        local_names = local_names or {}
        expression = parse_assignment_target(target)
        if isinstance(expression, ast.Name):
            variable = local_names.get(expression.id, f"self.var_{_id(expression.id)}")
            return [f"{variable} = {value}"]
        root = expression
        while isinstance(root, (ast.Attribute, ast.Subscript)):
            root = root.value
        # Save the whole object so rpclpy stores changes to its fields or items.
        local = root.id in local_names
        receiver = self.expression(expression.value, owner=None if local else root.id, local_names=local_names)
        if isinstance(expression, ast.Attribute):
            mutation = f"{receiver}.{_id(expression.attr)} = {value}"
        else:
            index = self.expression(expression.slice, local_names=local_names)
            mutation = f"_set_item({receiver}, {index}, {value})"
        if local:
            return [mutation]
        return [f"_owner = self.var_{_id(root.id)}", mutation, f"self.var_{_id(root.id)} = _owner"]

    def send(self, action, local_names=None):
        self.require_port(action.port, "send")
        index = list(self.ports).index(action.port)
        topic = f"self.config[{self.port_channel + 'Out'!r}]['properties'][{index}]['property']['topic']"
        body = []
        payload = "{}"
        if action.value is not None or self.ports[action.port].port_category != "event":
            cls = self.frame(action.port)
            value = "None" if action.value is None else self.expression(action.value, local_names=local_names)
            body.extend([f"_output = knowledge.{cls}(self._scope)", f"_output.value = {value}",
                         "self.write_knowledge(_output)"])
            payload = "{'knowledge': _output.name}"
        if self.options.message_channels:
            body.append(f"self.message_manager.publish({topic}, _event_json.dumps({payload}))")
        else:
            body.append(f"self.publish_event({topic}, {payload})")
        return body

    def method(self, name, body, arguments="self"):
        self.methods.extend(["", f"    def {name}({arguments}):", *["        " + line for line in (body or ["pass"])]])

    def continuation(self, actions, tail, *, during=False):
        """Compile receives into event continuations, without blocking a listener."""
        actions = list(actions)
        name = f"continue_{self.sequence}"
        self.sequence += 1
        body = []
        for index, action in enumerate(actions):
            remaining = actions[index + 1:]
            if isinstance(action, Sequence):
                nested = self.continuation([*action.actions, *remaining], tail, during=during)
                body.append(f"return self.{nested}()")
                break
            if isinstance(action, If) or (isinstance(action, tuple) and action[0] == "branch"):
                if isinstance(action, If):
                    condition = self.expression(action.condition)
                    yes, no = action.then_actions, action.else_actions
                else:
                    _, condition, yes, no = action
                yes_name = self.continuation([*yes, *remaining], tail, during=during)
                no_name = self.continuation([*no, *remaining], tail, during=during)
                body.extend([f"if {condition}:", f"    return self.{yes_name}()", f"return self.{no_name}()"])
                break
            if isinstance(action, Receive):
                resume = f"receive_{self.sequence}"
                self.sequence += 1
                next_name = self.continuation(remaining, tail, during=during)
                cls = self.frame(action.port, "Input")
                if during:
                    self.method(resume, [
                        f"_input = {self.read(cls)}", "if not _input.pending:",
                        f"    self._during_resume = self.{resume}", "    return",
                        "_input.pending = False", "self.write_knowledge(_input)",
                        *self.assignment(action.target, "_input.value"),
                        f"return self._queue_during(self.{next_name})",
                    ])
                    body.append(f"return self.{resume}()")
                    break
                resume_body = [f"_input = {self.read(cls)}", "if not (_input.pending or _input.reserved):", "    return",
                               "if _input.reserved:",
                               "    value = _input.reserved_value",
                               "    _input.reserved = False",
                               "    _input.reserved_value = None",
                               "else:",
                               "    value = _input.value",
                               "    _input.pending = False",
                               "self.write_knowledge(_input)",
                               "self._awaiting = None", "self._resume = None",
                               *self.assignment(action.target, "value"), f"return self.{next_name}()"]
                self.method(resume, resume_body)
                body.extend([f"self._awaiting = {action.port!r}", f"self._resume = self.{resume}", f"return self.{resume}()"])
                break
            if isinstance(action, Wait):
                next_name = self.continuation(remaining, tail, during=during)
                delay = self.expression(action.duration)
                if during:
                    body.append(f"return self._schedule_during({delay}, self.{next_name})")
                else:
                    body.append(f"return self._schedule('_wait', {delay}, self.{next_name})")
                break
            if isinstance(action, tuple) and action[0] == "code":
                body.extend(action[1])
            elif isinstance(action, Assignment):
                body.extend(self.assignment(action.target, self.expression(action.value)))
            elif isinstance(action, Send):
                body.extend(self.send(action))
            elif isinstance(action, ResetClock):
                body.append(f"self._reset_clock({action.name!r})")
            elif isinstance(action, CallOperation):
                if self.generated_operations is not None:
                    next_name = self.continuation(remaining, tail, during=during)
                    operation = self.generated_operations.call(action)
                    flag = ", during=True" if during else ""
                    body.append(f"return self._run_operation({operation}, self.{next_name}{flag})")
                    break
                else:
                    args = ", ".join(self.expression(arg) for arg in action.arguments)
                    local_name = action.name.rsplit("::", 1)[-1]
                    name = local_name if local_name in self.operations else action.name.replace("::", "__")
                    body.append(f"self.op_{_id(name)}({args})")
            elif not isinstance(action, Skip):
                self.unsupported(f"unsupported action {type(action).__name__}")
            if during and remaining:
                next_name = self.continuation(remaining, tail, during=True)
                body.append(f"return self._queue_during(self.{next_name})")
                break
        else:
            body.extend(tail)
        self.method(name, body)
        return name

    def render(self, bindings, class_name):
        behavior = self.behavior
        states = sorted(behavior.states, key=lambda state: state.name.count("__"))
        initial = behavior.initial_state or next((state.name for state in states if state.initial), None)
        if initial is None:
            initial = states[0].name if states else None
        if initial is None:
            self.unsupported("a node requires an initial workflow position")
        phase_class = self.frame("position", "Control")
        output = ["from __future__ import annotations", "", "from functools import partial",
                  "from rpclpy.node import Node", "import rpio_knowledge as knowledge",
                  "from rpio_expressions import _EXPRESSION_FUNCTIONS as _functions, _set_item"]
        if self.options.message_channels or any(binding["payload_optional"] for binding in bindings):
            output.insert(2, "import json as _event_json")
        output.extend(f"import {name}" for name in sorted({value.split('.')[0] for value in self.data_names.values()}))
        if self.navigation_routines:
            output.extend(["import messages as _navigation_types", "from rpio_navigation import NavigationSubprograms"])
        if self.options.fully_generated:
            output.append("from rpio_timing import TimedNode")
        bases = "TimedNode, Node" if self.options.fully_generated else "Node"
        arguments = "self, config" if self.options.fully_generated else "self, config, operations=None"
        output.extend(["", f"class {class_name}({bases}):", f"    def __init__({arguments}):",
                       "        super().__init__(config=config)", "        self._scope = config['Scope']",
                       "        self._awaiting = None", "        self._resume = None", "        self._begun = False"])
        if not self.options.fully_generated:
            output.append("        self._operations = operations or {}")
        if self.navigation_routines:
            output.extend([
                "        navigation = NavigationSubprograms(_navigation_types, config['Navigation_Config'])",
                f"        for name, method in {self.navigation_routines!r}:",
                "            self.config['Constants'].setdefault(name, getattr(navigation, method))",
            ])
        for name in self.variables:
            cls = self.frame(name, "Variable")
            output.extend(["", "    @property", f"    def var_{_id(name)}(self):",
                           f"        return {self.read(cls)}.value", "",
                           f"    @var_{_id(name)}.setter", f"    def var_{_id(name)}(self, value):",
                           f"        item = knowledge.{cls}(self._scope)", "        item.value = value",
                           "        self.write_knowledge(item)"])
        output.extend(["", "    @property", "    def _phase(self):", f"        return {self.read(phase_class)}.value",
                       "", "    @_phase.setter", "    def _phase(self, value):",
                       f"        item = knowledge.{phase_class}(self._scope)", "        item.value = value",
                       "        self.write_knowledge(item)",
                       "        self.publish_event(self._scope + '/phase', {'state': value})"])
        init = [f"self.var_{_id(name)} = {_default_value(data_type) if data_type else 'None'}" for name, data_type in self.variables.items()]
        init.extend(f"self.write_knowledge(knowledge.{self.frame(name, 'Input')}(self._scope))" for name in self.ports)
        init.extend([f"item = knowledge.{phase_class}(self._scope)", f"item.value = {initial!r}", "self.write_knowledge(item)"])
        self.method("initialize", init)
        initial_actions = list(behavior.initial_actions)
        if self.options.fully_generated:
            initial_actions.append(("code", [f"self._entered_phase(None, {initial!r})"]))
        initial_actions.extend(action for state in states
                               if state.name == initial or initial.startswith(state.name + "__")
                               for action in state.entry_actions)
        initial_method = self.continuation(initial_actions, [f"self.publish_event(self._scope + '/continue/{initial}')"])
        self.method("begin", ["self.publish_event(self._scope + '/begin')"])
        self.method("on_begin", ["if self._begun:", "    return", "self._begun = True",
                                  *(["self._initialize_time()"] if self.options.fully_generated else []),
                                 f"return self.{initial_method}()"], "self, message")
        ordered = sorted(enumerate(behavior.transitions), key=lambda item: isinstance(item[1].guard, ElseGuard))
        callbacks = {}
        for index, transition in ordered:
            keys = {_action_key(action) for action in transition.actions}
            actions = []
            if self.options.fully_generated:
                actions.append(("code", ["self._cancel_guard_check()"]))
            if self.during_states:
                actions.append(("code", ["self._cancel_during()"]))
            events = transition.guard.dispatch_events if transition.guard else []
            for name in events:
                actions.append(("code", [f"item = {self.read(self.frame(name, 'Input'))}", "item.pending = False",
                                         "item.reserved = True", "item.reserved_value = item.value",
                                         "self.write_knowledge(item)"]))
            for state in reversed(states):
                if not (transition.destination == state.name or transition.destination.startswith(state.name + "__")):
                    remaining = [action for action in state.exit_actions if _action_key(action) not in keys]
                    if remaining:
                        actions.append(("branch", _active("self._phase", state.name), remaining, []))
            steps = list(transition.actions)
            reentered = self.during_states.get(transition.source) if transition.source == transition.destination else None
            if reentered:
                # The flattened representation omits exit/entry actions on direct self-transitions.
                trigger_receive = bool(steps and isinstance(steps[0], Receive) and steps[0].port in events
                                       and steps[0].role is None)
                steps[int(trigger_receive):int(trigger_receive)] = [
                    action for action in reentered.exit_actions if _action_key(action) not in keys
                ]
                steps.extend(action for action in reentered.entry_actions if _action_key(action) not in keys)
            if self.options.fully_generated:
                entry_index = next((i for i, action in enumerate(steps) if action.role == "entry"), len(steps))
                resets = {action.name for action in steps if isinstance(action, ResetClock)}
                previous = repr(transition.source.rpartition("__")[0]) if reentered else "self._phase"
                steps[entry_index:entry_index] = [
                    *(ResetClock(clock) for clock in transition.resets if clock not in resets),
                    ("code", [f"self._entered_phase({previous}, {transition.destination!r})"]),
                ]
            actions.extend(steps)
            actions.append(("code", ["self._previous_phase = self._phase", f"self._phase = {transition.destination!r}"]))
            for state in states:
                if transition.destination == state.name or transition.destination.startswith(state.name + "__"):
                    remaining = [action for action in state.entry_actions if _action_key(action) not in keys]
                    if remaining:
                        actions.append(("branch", "not " + _active("self._previous_phase", state.name), remaining, []))
            tail = []
            for name in events:
                tail.extend([f"item = {self.read(self.frame(name, 'Input'))}", "item.reserved = False",
                             "item.reserved_value = None", "self.write_knowledge(item)"])
            tail.append(f"self.publish_event(self._scope + '/continue/{transition.destination}')")
            callbacks[index] = self.continuation(actions, tail)
        for state in states:
            busy = "self._wait is not None or " if self.options.fully_generated else ""
            body = [f"if {busy}self._awaiting is not None or self._phase != {state.name!r}:", "    return"]
            timed_dispatch = []
            for index, transition in ordered:
                if state.name != transition.source and not state.name.startswith(transition.source + "__"):
                    continue
                terms = []
                if transition.guard:
                    terms.extend(f"{self.read(self.frame(name, 'Input'))}.pending" for name in transition.guard.dispatch_events)
                if isinstance(transition.guard, ConditionGuard) and transition.guard.condition:
                    if id(transition) in self.timed_guards:
                        timed_dispatch.append(" and ".join(terms) or "True")
                    terms.append(self.expression(transition.guard.condition))
                condition = " and ".join(f"({term})" for term in terms) or "True"
                body.extend([f"if {condition}:", f"    return self.{callbacks[index]}()"])
            if timed_dispatch:
                body.extend([f"if {' or '.join(f'({terms})' for terms in timed_dispatch)}:",
                             f"    self._schedule('_guard_check', 0.01, partial(self.on_continue_{_id(state.name)}, None))"])
            if state.name in self.during_states:
                start = self.continuation(state.during_actions, ["return self._queue_during()"], during=True)
                body.append(f"return self._continue_during(self.{start})")
            self.method("on_continue_" + _id(state.name), body, "self, message")
        for index, binding in enumerate(bindings):
            read_value = f"value = self.read_knowledge(lambda: knowledge.{binding['class']}(scope)).value"
            if binding["payload_optional"]:
                body = ["value = None", "if _event_json.loads(message).get('knowledge'):", f"    {read_value}"]
            else:
                body = [read_value]
            for target in binding["targets"]:
                cls = self.frame(target, "Input")
                body.extend([f"incoming = {self.read(cls)}", "incoming.value = value",
                             "incoming.pending = True", "self.write_knowledge(incoming)"])
            body.extend([f"if self._awaiting in {binding['targets']!r}:", "    return self._resume()"])
            body.extend(["if self._begun and self._awaiting is None:", "    self.publish_event(self._scope + '/continue/' + self._phase)"])
            self.method(f"on_input_{index}", body, "self, message, scope")
        registrations = ["self.register_event_callback(self._scope + '/begin', self.on_begin)"]
        if self.options.fully_generated:
            registrations.append("self.register_event_callback(self._scope + '/timer', self._on_timer)")
        registrations.extend(f"self.register_event_callback(self._scope + '/continue/{state.name}', self.on_continue_{_id(state.name)})" for state in states)
        if self.options.message_channels and bindings:
            # Forward messages to the event listener so only one listener changes state.
            self.method("_forward_port_message", [
                "try:",
                "    payload = _event_json.loads(message)",
                "except (TypeError, ValueError):",
                "    self.logger.warning('Ignoring a model message that is not valid JSON')",
                "    return",
                "if not isinstance(payload, dict) or (requires_knowledge and not payload.get('knowledge')):",
                "    self.logger.warning('Ignoring an invalid model message envelope')",
                "    return",
                "self.publish_event(topic, payload)",
            ], "self, message, topic, requires_knowledge")
        for index, binding in enumerate(bindings):
            config = f"self.config[{self.port_channel + 'In'!r}]['properties'][{index}]['property']"
            topic = f"{config}['topic']"
            callback = f"partial(self.on_input_{index}, scope={config}['scope'])"
            if self.options.message_channels:
                relay_topic = f"self._scope + '/message/{index}'"
                forward = f"partial(self._forward_port_message, topic={relay_topic}, requires_knowledge={not binding['payload_optional']!r})"
                registrations.append(f"self.register_message_callback({topic}, {forward})")
                topic = relay_topic
            registrations.append(f"self.register_event_callback({topic}, {callback})")
        self.method("register_callbacks", registrations)
        for name in self.operations:
            if self.generated_operations is not None:
                self.generated_operations.resolve(name)
                continue
            if self.options.operation_placeholders:
                body = [f"# <robotransform:operation name={name!r}>",
                        f"raise NotImplementedError({('Implement operation ' + name)!r})",
                        "# </robotransform:operation>"]
            else:
                body = [f"return self._operations[{name!r}](*arguments)"]
            self.method("op_" + _id(name), body, "self, *arguments")
        output.extend(self.methods)
        return "\n".join(output) + "\n"
