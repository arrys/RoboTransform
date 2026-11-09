"""Compile models to ordinary rpclpy nodes. No execution adapter is deployed."""
from __future__ import annotations

import ast
import json
from collections import defaultdict
from importlib.resources import files

from robotransform.aadl import (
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
    Wait,
)
from robotransform.expressions.compiler import compile_expression, parse_assignment_target
from robotransform.expressions.helpers import _EXPRESSION_FUNCTIONS


def _id(name):
    from robotransform.aadl_to_python import _python_identifier
    return _python_identifier(name)


def _validate_identifiers(names, context):
    seen = {}
    for name in names:
        identifier = _id(name)
        if identifier in seen:
            raise ValueError(f"rpclpy: Python identifier collision in {context}: "
                             f"{seen[identifier]!r} and {name!r} become {identifier!r}.")
        seen[identifier] = name


def _walk(actions):
    for action in actions:
        yield action
        if isinstance(action, Sequence):
            yield from _walk(action.actions)
        elif isinstance(action, If):
            yield from _walk(action.then_actions)
            yield from _walk(action.else_actions)


def _implementation(package, classifier, selection=None):
    candidates = [item for item in (*package.public_implementations.values(), *package.private_implementations.values())
                  if item.type_name == classifier.name and item.category == classifier.category]
    if selection is not None:
        expected = classifier.name + '.' + selection
        candidates = [item for item in candidates if item.name == expected]
        if not candidates:
            raise ValueError(f"rpclpy: missing implementation {package.name}::{expected}.")
    if len(candidates) > 1:
        raise ValueError(f"rpclpy: ambiguous implementation for {package.name}::{classifier.name}; "
                         "select an implementation explicitly.")
    return candidates[0] if candidates else None


def _frame(package, classifier, field, kind="Port"):
    return _id(f"{kind}_{package.name}_{classifier}_{field}")


def _active(phase, state):
    return f"({phase} == {state!r} or {phase}.startswith({(state + '__')!r}))"


class _NodeCompiler:
    def __init__(self, package, classifier, implementation, data_names, options):
        self.package = package
        self.classifier = classifier
        self.behavior = implementation.behavior
        self.data_names = data_names
        self.options = options
        self.methods = []
        self.sequence = 0
        context = package.name + '::' + classifier.name
        _validate_identifiers([var.name for var in self.behavior.variables], context + ' variables')
        _validate_identifiers([state.name for state in self.behavior.states], context + ' states')
        self.variables = {var.name: var.data_type for var in self.behavior.variables}
        self.ports = {name: port for name, port in classifier.features.items() if isinstance(port, Port)}
        self.operations = {name: feature for name, feature in classifier.features.items() if isinstance(feature, SubprogramAccess)}
        all_actions = [action for state in self.behavior.states
                       for action in (*state.entry_actions, *state.exit_actions, *state.during_actions)]
        all_actions.extend(action for transition in self.behavior.transitions for action in transition.actions)
        for action in _walk(all_actions):
            if isinstance(action, (Assignment, Receive)):
                target = parse_assignment_target(action.target)
                if isinstance(target, ast.Name):
                    self.variables.setdefault(target.id, None)
        _validate_identifiers(self.variables, context + ' variables')
        for state in self.behavior.states:
            if state.during_actions:
                self.unsupported("during actions require a scheduling API absent from this rpclpy client")
        for transition in self.behavior.transitions:
            if transition.deadline is not None or transition.resets:
                self.unsupported("transition deadlines and clocks require an rpclpy timer API")
            if isinstance(transition.guard, ConditionGuard) and transition.guard.condition:
                self.expression(transition.guard.condition)
            for name in transition.guard.dispatch_events if transition.guard else []:
                self.require_port(name, 'receive')
        for action in _walk(all_actions):
            if isinstance(action, (Wait, ResetClock)) or action.deadline is not None:
                self.unsupported("waits, clocks and action deadlines require an rpclpy timer API")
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

    def expression(self, source, owner=None):
        compiler = self
        compiled = ast.parse(compile_expression(source), mode="eval").body
        environment = compiled.args.args[0].arg

        class Names(ast.NodeTransformer):
            def visit_Subscript(self, node):
                if isinstance(node.value, ast.Name) and node.value.id == environment and isinstance(node.slice, ast.Constant):
                    name = node.slice.value
                    if name in {"since", "sinceEntry", "robo_since", "robo_since_entry"}:
                        compiler.unsupported("clock expressions require an rpclpy timer API")
                    if name in compiler.variables:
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

        return ast.unparse(ast.fix_missing_locations(Names().visit(compiled.body)))

    def assignment(self, target, value):
        expression = parse_assignment_target(target)
        if isinstance(expression, ast.Name):
            return [f"self.var_{_id(expression.id)} = {value}"]
        root = expression
        while isinstance(root, (ast.Attribute, ast.Subscript)):
            root = root.value
        # Native knowledge returns objects: mutate, then persist the owning value.
        receiver = self.expression(expression.value, owner=root.id)
        if isinstance(expression, ast.Attribute):
            mutation = f"{receiver}.{_id(expression.attr)} = {value}"
        else:
            index = self.expression(expression.slice)
            mutation = f"_set_item({receiver}, {index}, {value})"
        return [f"_owner = self.var_{_id(root.id)}", mutation, f"self.var_{_id(root.id)} = _owner"]

    def method(self, name, body, arguments="self"):
        self.methods.extend(["", f"    def {name}({arguments}):", *["        " + line for line in (body or ["pass"])]])

    def continuation(self, actions, tail):
        """Compile receives into event continuations, without blocking a listener."""
        actions = list(actions)
        name = f"continue_{self.sequence}"
        self.sequence += 1
        body = []
        for index, action in enumerate(actions):
            remaining = actions[index + 1:]
            if isinstance(action, Sequence):
                nested = self.continuation([*action.actions, *remaining], tail)
                body.append(f"return self.{nested}()")
                break
            if isinstance(action, If) or (isinstance(action, tuple) and action[0] == "branch"):
                if isinstance(action, If):
                    condition = self.expression(action.condition)
                    yes, no = action.then_actions, action.else_actions
                else:
                    _, condition, yes, no = action
                yes_name = self.continuation([*yes, *remaining], tail)
                no_name = self.continuation([*no, *remaining], tail)
                body.extend([f"if {condition}:", f"    return self.{yes_name}()", f"return self.{no_name}()"])
                break
            if isinstance(action, Receive):
                resume = f"receive_{self.sequence}"
                self.sequence += 1
                next_name = self.continuation(remaining, tail)
                cls = self.frame(action.port, "Input")
                resume_body = [f"_input = {self.read(cls)}", "if not (_input.pending or _input.reserved):", "    return",
                               "_input.pending = False", "_input.reserved = False", "self.write_knowledge(_input)",
                               "self._awaiting = None", "self._resume = None",
                               *self.assignment(action.target, "_input.value"), f"return self.{next_name}()"]
                self.method(resume, resume_body)
                body.extend([f"self._awaiting = {action.port!r}", f"self._resume = self.{resume}", f"return self.{resume}()"])
                break
            if isinstance(action, tuple) and action[0] == "code":
                body.extend(action[1])
            elif isinstance(action, Assignment):
                body.extend(self.assignment(action.target, self.expression(action.value)))
            elif isinstance(action, Send):
                cls = self.frame(action.port)
                value = "None" if action.value is None else self.expression(action.value)
                body.extend([f"_output = knowledge.{cls}(self._scope)", f"_output.value = {value}",
                             "self.write_knowledge(_output)",
                             f"self.publish_event(self.config['eventOut']['properties'][{list(self.ports).index(action.port)}]['property']['topic'], {{'knowledge': _output.name}})"])
            elif isinstance(action, CallOperation):
                args = ", ".join(self.expression(arg) for arg in action.arguments)
                body.append(f"self.op_{_id(action.name.replace('::', '__'))}({args})")
            elif not isinstance(action, Skip):
                self.unsupported(f"unsupported action {type(action).__name__}")
        else:
            body.extend(tail)
        self.method(name, body)
        return name

    def render(self, bindings, class_name):
        from robotransform.aadl_to_python import _action_key, _default_value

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
        output.extend(f"import {name}" for name in sorted({value.split('.')[0] for value in self.data_names.values()}))
        output.extend(["", f"class {class_name}(Node):", "    def __init__(self, config, operations=None):",
                       "        super().__init__(config=config)", "        self._scope = config['Scope']",
                       "        self._operations = operations or {}",
                       "        self._awaiting = None", "        self._resume = None", "        self._begun = False"])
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
        initial_actions = [action for state in states if state.name == initial or initial.startswith(state.name + "__")
                           for action in state.entry_actions]
        initial_method = self.continuation(initial_actions, [f"self.publish_event(self._scope + '/continue/{initial}')"])
        self.method("begin", ["self.publish_event(self._scope + '/begin')"])
        self.method("on_begin", ["if self._begun:", "    return", "self._begun = True",
                                 f"return self.{initial_method}()"], "self, message")
        ordered = sorted(enumerate(behavior.transitions), key=lambda item: isinstance(item[1].guard, ElseGuard))
        callbacks = {}
        for index, transition in ordered:
            keys = {_action_key(action) for action in transition.actions}
            actions = []
            events = transition.guard.dispatch_events if transition.guard else []
            for name in events:
                actions.append(("code", [f"item = {self.read(self.frame(name, 'Input'))}", "item.pending = False",
                                         "item.reserved = True", "self.write_knowledge(item)"]))
            for state in reversed(states):
                if not (transition.destination == state.name or transition.destination.startswith(state.name + "__")):
                    remaining = [action for action in state.exit_actions if _action_key(action) not in keys]
                    if remaining:
                        actions.append(("branch", _active("self._phase", state.name), remaining, []))
            actions.extend(transition.actions)
            actions.append(("code", ["self._previous_phase = self._phase", f"self._phase = {transition.destination!r}"]))
            for state in states:
                if transition.destination == state.name or transition.destination.startswith(state.name + "__"):
                    remaining = [action for action in state.entry_actions if _action_key(action) not in keys]
                    if remaining:
                        actions.append(("branch", "not " + _active("self._previous_phase", state.name), remaining, []))
            tail = []
            for name in events:
                tail.extend([f"item = {self.read(self.frame(name, 'Input'))}", "item.reserved = False", "self.write_knowledge(item)"])
            tail.append(f"self.publish_event(self._scope + '/continue/{transition.destination}')")
            callbacks[index] = self.continuation(actions, tail)
        for state in states:
            body = [f"if self._awaiting is not None or self._phase != {state.name!r}:", "    return"]
            for index, transition in ordered:
                if state.name != transition.source and not state.name.startswith(transition.source + "__"):
                    continue
                terms = []
                if transition.guard:
                    terms.extend(f"{self.read(self.frame(name, 'Input'))}.pending" for name in transition.guard.dispatch_events)
                if isinstance(transition.guard, ConditionGuard) and transition.guard.condition:
                    terms.append(self.expression(transition.guard.condition))
                condition = " and ".join(f"({term})" for term in terms) or "True"
                body.extend([f"if {condition}:", f"    return self.{callbacks[index]}()"])
            self.method("on_continue_" + _id(state.name), body, "self, message")
        for index, binding in enumerate(bindings):
            body = [f"item = self.read_knowledge(lambda: knowledge.{binding['class']}(scope))"]
            for target in binding["targets"]:
                cls = self.frame(target, "Input")
                body.extend([f"incoming = knowledge.{cls}(self._scope)", "incoming.value = item.value",
                             "incoming.pending = True", "self.write_knowledge(incoming)"])
            body.extend([f"if self._awaiting in {binding['targets']!r}:", "    return self._resume()"])
            body.extend(["if self._begun and self._awaiting is None:", "    self.publish_event(self._scope + '/continue/' + self._phase)"])
            self.method(f"on_input_{index}", body, "self, message, scope")
        registrations = ["self.register_event_callback(self._scope + '/begin', self.on_begin)"]
        registrations.extend(f"self.register_event_callback(self._scope + '/continue/{state.name}', self.on_continue_{_id(state.name)})" for state in states)
        registrations.extend(f"self.register_event_callback(self.config['eventIn']['properties'][{index}]['property']['topic'], partial(self.on_input_{index}, scope=self.config['eventIn']['properties'][{index}]['property']['scope']))"
                             for index in range(len(bindings)))
        self.method("register_callbacks", registrations)
        for name in self.operations:
            if self.options.operation_placeholders:
                body = [f"# <robotransform:operation name={name!r}>",
                        f"raise NotImplementedError({('Implement operation ' + name)!r})",
                        "# </robotransform:operation>"]
            else:
                body = [f"return self._operations[{name!r}](*arguments)"]
            self.method("op_" + _id(name), body, "self, *arguments")
        output.extend(self.methods)
        return "\n".join(output) + "\n"


def generate(packages, options):
    from robotransform.aadl_to_python import _PRIMITIVE_TYPES, _module_name, _render_data_type, _resolve_external_type

    known = defaultdict(list)
    classifiers = {}
    for package in packages:
        duplicates = package.public_types.keys() & package.private_types.keys()
        if duplicates:
            raise ValueError(f"rpclpy: duplicate public/private classifiers in {package.name}: {sorted(duplicates)}.")
        classifiers[package.name] = package.public_types | package.private_types
        _validate_identifiers([item.name for item in classifiers[package.name].values()], package.name + ' classifiers')
        for name, classifier in classifiers[package.name].items():
            context = package.name + '::' + classifier.name
            _validate_identifiers(classifier.features, context + ' features')
            _validate_identifiers([item.name for item in classifier.data_fields], context + ' fields')
            if classifier.extends and (classifier.category != 'data' or classifier.data_fields):
                raise ValueError(f"rpclpy: unsupported classifier inheritance at {package.name}::{classifier.name}; "
                                 "only data aliases without added fields are supported.")
            known[(name, classifier.category)].append((package, classifier))
    output = {"nodes/__init__.py": "", "rpio_expressions.py": files("robotransform.expressions").joinpath("helpers.py").read_text(encoding="utf-8")}
    data_names = {}
    for package in packages:
        module = _module_name(package.name)
        if module in {'main', 'nodes', 'rpio_expressions', 'rpio_knowledge'}:
            raise ValueError(f"rpclpy: reserved generated module name {module!r}.")
        aliases = []
        type_imports = {}
        used_names = {_id(name) for name in classifiers[package.name]}
        dataclasses_alias = '_rc_dataclasses'
        while dataclasses_alias in used_names:
            dataclasses_alias += '_'
        used_names.add(dataclasses_alias)
        builtins_alias = '_rc_builtins'
        while builtins_alias in used_names:
            builtins_alias += '_'
        used_names.add(builtins_alias)
        lines = ["from __future__ import annotations", f"import dataclasses as {dataclasses_alias}",
                 f"import builtins as {builtins_alias}", ""]

        def resolve_field_type(reference, package=package, type_imports=type_imports, used_names=used_names):
            local = classifiers[package.name].get(reference)
            if local is not None and local.category == 'data':
                return _id(local.name)
            resolved = _resolve_external_type(known, reference, 'data', package)
            if resolved is None:
                return _id(reference.split('::')[-1])
            owner, data_type = resolved
            if owner is package:
                return _id(data_type.name)
            owner_module = _module_name(owner.name)
            if owner_module not in type_imports:
                alias = '_rc_' + owner_module
                while alias in used_names:
                    alias += '_'
                used_names.add(alias)
                type_imports[owner_module] = alias
            return type_imports[owner_module] + '.' + _id(data_type.name)

        for classifier in classifiers[package.name].values():
            if classifier.category == "data":
                if classifier.extends and not classifier.data_fields:
                    base = _resolve_external_type(known, classifier.extends, "data", package)
                    terminal = base[1].extends if base else classifier.extends
                    if terminal and terminal not in _PRIMITIVE_TYPES and (base is None or not base[1].data_fields):
                        raise ValueError(f"rpclpy: unresolved data base {terminal!r} for {package.name}::{classifier.name}.")
                    if terminal in _PRIMITIVE_TYPES:
                        aliases.append(f"{_id(classifier.name)} = {builtins_alias}.{_PRIMITIVE_TYPES[terminal]}")
                    elif base and base[0] is not package:
                        aliases.append(f"from {_module_name(base[0].name)} import {_id(base[1].name)} as {_id(classifier.name)}")
                    elif base and base[1].name != classifier.name:
                        aliases.append(f"{_id(classifier.name)} = {_id(base[1].name)}")
                    else:
                        lines.extend(_render_data_type(classifier, resolve_field_type, dataclasses_alias + '.dataclass', builtins_alias + '.'))
                else:
                    lines.extend(_render_data_type(classifier, resolve_field_type, dataclasses_alias + '.dataclass', builtins_alias + '.'))
                lines.append("")
                data_names[(package.name, classifier.name)] = f"{module}.{_id(classifier.name)}"
        # Deferred annotations allow mutually referring records. Import modules
        # after class definitions so those references do not create class cycles.
        imports = [f'import {name} as {alias}' for name, alias in type_imports.items()]
        output[module + ".py"] = "\n".join([*lines, *aliases, *imports]) + "\n"
    contained = set()
    for package in packages:
        for impl in (*package.public_implementations.values(), *package.private_implementations.values()):
            for child in impl.subcomponents.values():
                resolved = _resolve_external_type(known, child.component_type, child.category, package)
                if resolved:
                    contained.add((resolved[0].name, resolved[1].name, child.category))
    candidates = [(package, classifier) for package in packages for classifier in package.public_types.values()
                  if classifier.category in {"system", "process", "thread"}
                  and (package.name, classifier.name, classifier.category) not in contained]
    roots = [item for item in candidates if item[1].category == "system"]
    roots = roots or [item for item in candidates if item[1].category == "process"] or candidates
    instances, ports, edges = {}, {}, defaultdict(set)

    def visit(package, classifier, path, ancestors, selection=None):
        implementation = _implementation(package, classifier, selection)
        key = package.name, classifier.name, implementation.name if implementation else None
        if key in ancestors:
            raise ValueError(f"rpclpy: recursive component architecture at {path}.")
        instances[path] = package, classifier, implementation
        for name, feature in classifier.features.items():
            if isinstance(feature, Port):
                ports[(path, name)] = package, classifier, feature
        if implementation:
            for name, child in implementation.subcomponents.items():
                resolved = _resolve_external_type(known, child.component_type, child.category, package)
                if not resolved:
                    raise ValueError(f"rpclpy: unresolved {child.category} {child.component_type!r} at {path}.{name}.")
                visit(*resolved, path + "." + name, [*ancestors, key], child.component_implementation)
            for connection in implementation.connections:
                def endpoint(value):
                    if isinstance(value, str):
                        if '.' in value:
                            component, feature = value.split('.', 1)
                            return path + '.' + component, feature
                        return path, value
                    return (path + "." + value.component if value.component else path, value.feature)
                source, target = endpoint(connection.source), endpoint(connection.destination)
                edges[source].add(target)
                if connection.bidirectional:
                    edges[target].add(source)

    for package, classifier in roots:
        visit(package, classifier, _module_name(package.name) + "." + _id(classifier.name), [])
    for source, destinations in edges.items():
        if source not in ports or any(target not in ports for target in destinations):
            raise ValueError(f"rpclpy: unresolved connection endpoint at {source}.")
    namespace = "robotransform"
    config = {}
    knowledge_classes = set()
    launcher = ["import json", "import time", "from pathlib import Path", "from rpclpy.node import Node"]
    constructors = []
    for path, (package, classifier, implementation) in instances.items():
        for name in classifier.features:
            if (path, name) in ports:
                knowledge_classes.add(_frame(package, classifier.name, name))
        if classifier.category != "thread":
            continue
        if not implementation or implementation.behavior is None:
            raise ValueError(f"rpclpy: missing behavior implementation at {path}.")
        names = {}
        # Message packages reexport record types. Treat those aliases as the same
        # constructor rather than incorrectly interpreting them as missing constants.
        for name in {name for _, name in data_names}:
            canonical = {}
            candidates = known[(name, "data")]
            local = [item for item in candidates if item[0] is package]
            for owner, candidate in local or candidates:
                resolved = _resolve_external_type(known, owner.name + "::" + candidate.name, "data", package)
                if resolved:
                    canonical[(resolved[0].name, resolved[1].name)] = resolved
            if len(canonical) == 1:
                owner, candidate = next(iter(canonical.values()))
                names[name] = _module_name(owner.name) + "." + _id(candidate.name)
        compiler = _NodeCompiler(package, classifier, implementation, names, options)
        bindings = []
        targets = {endpoint for endpoint in ports if endpoint[0] == path}
        for source in ports:
            pending, seen, destinations = [source], set(), []
            while pending:
                current = pending.pop()
                if current in seen:
                    continue
                seen.add(current)
                if current in targets and current != source:
                    destinations.append(current[1])
                pending.extend(edges[current])
            if destinations:
                source_package, source_type, _ = ports[source]
                bindings.append({"topic": namespace + "/" + source[0] + "/output/" + source[1],
                                 "scope": namespace + "/" + source[0],
                                 "class": _frame(source_package, source_type.name, source[1]),
                                 "targets": sorted(set(destinations))})
        for name, feature in compiler.ports.items():
            if feature.direction in {"in", "in out"}:
                bindings.append({"topic": namespace + "/" + path + "/input/" + name,
                                 "scope": namespace + "/" + path, "class": compiler.frame(name), "targets": [name]})
        identifier = _id(path.replace(".", "_"))
        module = "nodes." + identifier.lower()
        class_name = _id(classifier.name)
        filename = module.replace(".", "/") + ".py"
        if filename in output:
            raise ValueError(f"rpclpy: generated node filename collision: {filename}.")
        output[filename] = compiler.render(bindings, class_name)
        knowledge_classes.add(compiler.frame("position", "Control"))
        knowledge_classes.update(compiler.frame(name, "Input") for name in compiler.ports)
        knowledge_classes.update(compiler.frame(name, "Variable") for name in compiler.variables)
        node_config = {
            "Scope": namespace + "/" + path,
            "Logger_Config": {"log_level": "INFO", "logger_type": "terminal", "terminal": {},
                              "format": "%(asctime)s [%(levelname)s] %(name)s: %(message)s"},
            "Event_Manager_Config": {"protocol": "redis", "host": "127.0.0.1", "port": 6379},
            "Message_Manager_Config": {"protocol": "redis", "host": "127.0.0.1", "port": 6379},
            "Knowledge_Config": {"knowledge_type": "redis", "host": "127.0.0.1", "port": 6379, "db": 0},
            "eventIn": {"properties": [{"property": {"type": "event", "name": f"input_{index}", **binding}}
                                       for index, binding in enumerate(bindings)]},
            "eventOut": {"properties": [{"property": {"type": "event", "name": name,
                                         "class": compiler.frame(name),
                                         "topic": namespace + "/" + path + "/output/" + name}}
                                        for name in compiler.ports]},
            "knowledgeIn": {"properties": [{"property": {"type": "data", "name": name,
                                            "class": compiler.frame(name, 'Variable')}}
                                           for name in compiler.variables]},
            "knowledgeOut": {"properties": [{"property": {"type": "data", "name": name,
                                             "class": compiler.frame(name, 'Variable')}}
                                            for name in compiler.variables]},
            "Constants": {},
        }
        config[path] = {"module": module, "class": class_name, "config": node_config}
        launcher.append(f"from {module} import {class_name} as {identifier}")
        constructors.append(f"{identifier}(settings[{path!r}]['config'])")
    if not config:
        raise ValueError("rpclpy: no executable nodes were found in the architecture.")
    knowledge = ['"""Named objects serialized by rpclpy.write_knowledge/read_knowledge."""']
    for name in sorted(knowledge_classes):
        knowledge.extend(["", f"class {name}:", f"    name = {name!r}", "",
                          "    def __init__(self, scope=''):", "        self.name = scope + '/' + type(self).name",
                          "        self.value = None", "        self.pending = False", "        self.reserved = False"])
    output["rpio_knowledge.py"] = "\n".join(knowledge) + "\n"
    output["config.json"] = json.dumps(config, indent=2) + "\n"
    launcher.extend(["", "def main():", "    settings = json.loads(Path(__file__).with_name('config.json').read_text())",
                     "    nodes = []", "    try:",
                     *["        nodes.append(" + entry + ")" for entry in constructors],
                     "        for node in nodes:", "            node.register_callbacks()",
                     "            node.initialize()", "        for node in nodes:", "            Node.start(node)",
                     "        for node in nodes:", "            node.begin()", "        while True:",
                     "            time.sleep(1)", "    finally:", "        for node in reversed(nodes):",
                     "            Node.shutdown(node)", "", "if __name__ == '__main__':", "    main()"])
    output["main.py"] = "\n".join(launcher) + "\n"
    output["requirements.txt"] = "rpclpy>=1.0.1\n"
    return output
