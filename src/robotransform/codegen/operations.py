"""Lower synchronous model operations into generated node methods."""
import ast
from collections import defaultdict
from graphlib import CycleError, TopologicalSorter

from robotransform.aadl.model import Assignment, CallOperation, ConditionGuard, ElseGuard, If, Send, Sequence, Skip, Wait
from robotransform.codegen.names import _python_identifier as _id
from robotransform.codegen.names import _validate_identifiers
from robotransform.codegen.types import _default_value
from robotransform.expressions.compiler import parse_assignment_target


class OperationCompiler:
    def __init__(self, node, catalog, scope):
        self.node = node
        self.catalog = catalog
        self.scope = scope
        self.methods = {}
        self.active = set()

    def _lookup(self, name, scope):
        candidates = [f"{scope}::{name}"]
        while "::" in scope:
            scope = scope.rsplit("::", 1)[0]
            candidates.append(f"{scope}::{name}")
        candidates.append(name)
        return next((key for key in candidates if key in self.catalog), None)

    def resolve(self, name, scope=None):
        aliases = set()
        reference = name
        scope = scope or self.scope
        while (key := self._lookup(reference, scope)) is not None:
            if key in aliases or key in self.active:
                self.node.unsupported(f"recursive operation or alias {key!r}")
            operation = self.catalog[key]
            if not isinstance(operation, str):
                break
            aliases.add(key)
            scope, reference = key.rsplit("::", 1)[0], operation
        else:
            self.node.unsupported(f"unresolved operation {name!r} (lookup failed for {reference!r})")

        if key not in self.methods:
            method = f"_model_operation_{len(self.methods)}"
            self.methods[key] = method
            self.active.add(key)
            try:
                self._render(key, method, operation)
            finally:
                self.active.remove(key)
        return self.methods[key], len(operation.parameters)

    def call(self, action, scope=None, local_names=None):
        method, arity = self.resolve(action.name, scope)
        if len(action.arguments) != arity:
            self.node.unsupported(f"operation {action.name!r} expects {arity} arguments, got {len(action.arguments)}")
        arguments = ", ".join(self.node.expression(arg, local_names=local_names) for arg in action.arguments)
        return f"self.{method}({arguments})"

    def _actions(self, actions, scope, local_names, operation):
        lines = []
        for action in actions:
            if action.deadline is not None:
                self.node.unsupported(f"operation {operation!r} uses an action deadline")
            if isinstance(action, Sequence):
                lines.extend(self._actions(action.actions, scope, local_names, operation))
            elif isinstance(action, If):
                condition = self.node.expression(action.condition, local_names=local_names)
                yes = self._actions(action.then_actions, scope, local_names, operation)
                no = self._actions(action.else_actions, scope, local_names, operation)
                lines.extend([f"if {condition}:", *["    " + line for line in (yes or ["pass"])]])
                if no:
                    lines.extend(["else:", *["    " + line for line in no]])
            elif isinstance(action, Assignment):
                target = parse_assignment_target(action.target)
                while isinstance(target, (ast.Attribute, ast.Subscript)):
                    target = target.value
                if target.id not in local_names and target.id not in self.node.variables:
                    self.node.unsupported(f"operation {operation!r} assigns undeclared variable {target.id!r}")
                value = self.node.expression(action.value, local_names=local_names)
                lines.extend(self.node.assignment(action.target, value, local_names))
            elif isinstance(action, Send):
                lines.extend(self.node.send(action, local_names))
            elif isinstance(action, CallOperation):
                lines.append("yield from " + self.call(action, scope, local_names))
            elif isinstance(action, Wait):
                lines.append("yield " + self.node.expression(action.duration, local_names=local_names))
            elif not isinstance(action, Skip):
                self.node.unsupported(f"operation {operation!r} uses unsupported action {type(action).__name__}")
        return lines

    def _render(self, key, method, operation):
        if operation.unsupported:
            self.node.unsupported(f"operation {key!r} uses unsupported features: {', '.join(operation.unsupported)}")
        behavior = operation.behavior
        states = {state.name: state for state in behavior.states}
        initial = behavior.initial_state
        if len(states) != len(behavior.states) or initial not in states:
            self.node.unsupported(f"operation {key!r} requires unique states and a valid initial state")

        graph = TopologicalSorter()
        graph.add(initial)
        transitions = defaultdict(list)
        for transition in behavior.transitions:
            source, destination = transition.source, transition.destination
            if source not in states or destination not in states or states[source].final:
                self.node.unsupported(f"operation {key!r} has an invalid transition {source} -> {destination}")
            if transition.deadline is not None or transition.resets or (transition.guard and transition.guard.dispatch_events):
                self.node.unsupported(f"operation {key!r} uses a timed or event-triggered transition")
            graph.add(destination, source)
            transitions[source].append(transition)
        try:
            list(graph.static_order())
        except CycleError:
            self.node.unsupported(f"operation {key!r} has cyclic control flow")
        for state in states.values():
            if state.during_actions or (not state.final and not transitions[state.name]):
                self.node.unsupported(f"operation {key!r} has a during action or a non-final dead end at {state.name!r}")

        scope = key.rsplit("::", 1)[0]
        names = [parameter.name for parameter in operation.parameters] + [var.name for var in behavior.variables]
        _validate_identifiers(names, f"operation {key} variables and parameters")
        local_names = {name: f"_local_{_id(name)}" for name in names}

        def actions(items):
            return self._actions(items, scope, local_names, key)

        body = ["yield from ()"]  # Keep operations with no waits compatible with the same continuation protocol.
        body.extend(f"{local_names[var.name]} = {_default_value(var.data_type)}" for var in behavior.variables)
        for variable, value in operation.initial_values.items():
            if variable not in local_names:
                self.node.unsupported(f"operation {key!r} initializes undeclared variable {variable!r}")
            body.append(f"{local_names[variable]} = {self.node.expression(value, local_names=local_names)}")
        body.extend(actions(behavior.initial_actions))
        body.extend(actions(states[initial].entry_actions))
        body.extend([f"_state = {initial!r}", "while True:"])
        for state in states.values():
            body.append(f"    if _state == {state.name!r}:")
            if state.final:
                body.append("        return")
                continue
            outgoing = sorted(transitions[state.name], key=lambda item: isinstance(item.guard, ElseGuard))
            for transition in outgoing:
                guard = transition.guard
                condition = (self.node.expression(guard.condition, local_names=local_names)
                             if isinstance(guard, ConditionGuard) and guard.condition else "True")
                body.append(f"        if {condition}:")
                # The RoboChart converter already expands entry and exit actions into transitions.
                steps = list(transition.actions)
                if not any(item.role == "exit" for item in steps):
                    steps = state.exit_actions + steps
                if not any(item.role == "entry" for item in steps):
                    steps.extend(states[transition.destination].entry_actions)
                body.extend("            " + line for line in actions(steps))
                body.extend([f"            _state = {transition.destination!r}", "            continue"])
            error = f"Operation {key} could not leave state {state.name}."
            body.append(f"        raise RuntimeError({error!r})")
        parameters = ["self", *(local_names[parameter.name] for parameter in operation.parameters)]
        self.node.method(method, body, ", ".join(parameters))
