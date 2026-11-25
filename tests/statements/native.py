"""Observe statements compiled into the sole production rpclpy generator."""
import sys
from copy import deepcopy
from dataclasses import fields, is_dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from robotransform.aadl.model import (
    AADLPackage,
    BehaviorSpecification,
    BehaviorState,
    BehaviorVariable,
    ComponentType,
    DataField,
    Port,
    SubprogramAccess,
    ThreadImplementation,
)
from robotransform.robochart.behavior import BehaviorRenderer
from robotransform.robochart.parser import parse_robochart
from tests.codegen.support import FakeNode, drain, inject, load_generated, stop


def statement_actions(source):
    model = parse_robochart(
        'package StatementHarness stm Harness { state Ready {} state Done {} '
        'transition t { from Ready to Done action ' + source + ' } }')
    return BehaviorRenderer().statement_to_actions(model.machines[0].transitions[0].action)


class _Imports:
    """Small reversible import scope so exporters do not depend on pytest."""
    def __init__(self):
        self.original = {}
        self.paths = list(sys.path)

    def setitem(self, mapping, key, value):
        self.original.setdefault(key, (key in mapping, mapping.get(key)))
        mapping[key] = value

    def delitem(self, mapping, key):
        self.original.setdefault(key, (key in mapping, mapping.get(key)))
        mapping.pop(key, None)

    def syspath_prepend(self, path):
        sys.path.insert(0, path)

    def close(self):
        roots = {'nodes', 'statementharness', 'rpio_knowledge', 'rpio_expressions', 'rpclpy'}
        for name in list(sys.modules):
            if name.split('.')[0] in roots:
                sys.modules.pop(name, None)
        for name, (present, value) in self.original.items():
            if present:
                sys.modules[name] = value
        sys.path[:] = self.paths


def encode(value):
    if is_dataclass(value):
        return {field.name: encode(getattr(value, field.name)) for field in fields(value)}
    if isinstance(value, SimpleNamespace):
        return {key: encode(item) for key, item in vars(value).items()}
    if isinstance(value, list):
        return [encode(item) for item in value]
    if isinstance(value, dict):
        return {key: encode(item) for key, item in value.items()}
    return value


def observe_statement(source, inputs, *, types=None, events=None, datatypes=None, ports=None, operations=None):
    variables = deepcopy(inputs)
    events = dict(events or {})
    ports = ports or {}
    for name, values in ports.items():
        if len(values) > 1:
            raise ValueError('rpclpy knowledge is latest-value storage; FIFO input fixtures are unsupported.')
        events.setdefault(name, 'int' if values and values[0] is not None else None)
    package = AADLPackage('StatementHarness')
    for name, record_fields in (datatypes or {}).items():
        package.public_types[name] = ComponentType(name, 'data', data_fields=[
            DataField(field, data_type) for field, data_type in record_fields])
    features = {name: Port(name, 'in out', 'event_data' if data_type else 'event', data_type)
                for name, data_type in events.items()}
    features.update({name: SubprogramAccess(name) for name in (operations or [])})
    package.public_types['Harness'] = ComponentType('Harness', 'thread', features=features)
    package.public_implementations['Harness.impl'] = ThreadImplementation(
        name='Harness.impl', type_name='Harness', behavior=BehaviorSpecification(
            variables=[BehaviorVariable(name, (types or {}).get(name, 'Base_Types::Integer')) for name in variables],
            states=[BehaviorState('Ready', initial=True, entry_actions=statement_actions(source))]))
    patch = _Imports()
    try:
        with TemporaryDirectory(dir=Path.cwd()) as directory:
            app = load_generated(Path(directory), patch, model=package, begin=False)
            node = app.nodes['Harness']
            calls = []
            for name in operations or []:
                def operation(*arguments, operation_name=name):
                    calls.append([operation_name, list(arguments)])
                node._operations[name] = operation
            for name, value in variables.items():
                if isinstance(value, dict) and (types or {}).get(name) in (datatypes or {}):
                    import statementharness
                    value = getattr(statementharness, types[name])(**value)
                setattr(node, 'var_' + name, value)
            for name, values in ports.items():
                if values:
                    inject(app, 'Harness', name, values[0])
            node.begin()
            error = None
            try:
                drain(app)
                if node._awaiting:
                    raise ValueError('Statement is awaiting an input not supplied by the fixture.')
            except Exception as exception:
                error = type(exception).__name__
            state = {name: encode(getattr(node, 'var_' + name)) for name in variables}
            trace = []
            output_ports = {name: [] for name in events}
            for topic, value in FakeNode.outputs:
                name = topic.rsplit('/', 1)[-1]
                output_ports[name].append(encode(value))
                event = {'event': name}
                if events[name] is not None:
                    event['value'] = encode(value)
                trace.append(event)
            code = next(value for name, value in app.output.items() if name.startswith('nodes/') and name != 'nodes/__init__.py')
            stop(app)
            return code, {'state': state, 'events': trace, 'ports': output_ports, 'calls': calls, 'error': error}
    finally:
        patch.close()


def observe_oracle(case):
    code, result = observe_statement(case.source, case.inputs, types=case.types,
                                     events=case.events, datatypes=case.datatypes)
    if result['error']:
        raise AssertionError(f"{case.id}: {result['error']}")
    return code, {'state': result['state'], 'events': result['events']}
