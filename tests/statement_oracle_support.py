"""Execute compiled statements and record state plus ordered output events."""
from copy import deepcopy
from types import SimpleNamespace

from robotransform.runtime.components import EventPort, ThreadStateMachine

from .export_actions import compile_statement


def decode(value):
    if isinstance(value, dict):
        return SimpleNamespace(**{key: decode(item) for key, item in value.items()})
    if isinstance(value, list):
        return [decode(item) for item in value]
    return value


def encode(value):
    if isinstance(value, SimpleNamespace):
        return {key: encode(item) for key, item in vars(value).items()}
    if isinstance(value, list):
        return [encode(item) for item in value]
    return value


def observe(case):
    machine = ThreadStateMachine('Ready', [])
    for name, value in deepcopy(case.inputs).items():
        setattr(machine, name, decode(value))
    trace = []

    class RecordingPort(EventPort):
        def send(self, value=None):
            event = {'event': self.name}
            if case.events[self.name] is not None:
                event['value'] = deepcopy(encode(value))
            trace.append(event)
            super().send(value)

    for name in case.events:
        setattr(machine, name, RecordingPort(name))
    code = compile_statement(case.source)
    namespace = {}
    exec(compile(code, '<statement oracle>', 'exec'), namespace)
    namespace['execute'](machine)
    return code, {'state': {name: encode(getattr(machine, name)) for name in case.inputs}, 'events': trace}
