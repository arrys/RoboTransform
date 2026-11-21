"""Data fixtures and JSON encoding for expression replay; no language evaluator."""
import json
from dataclasses import asdict, is_dataclass
from functools import partial
from types import SimpleNamespace


def environment(inputs):
    names = {
        'pkg__Type': int, 'pkg__value': 7, 'Color__red': 'red', 'result': 3,
        'to': 4, 'from': 5, 'R': SimpleNamespace,
        'obj': SimpleNamespace(value=4, child=SimpleNamespace(value=5)),
        'items': [0, 1, 2], 'grid': {(0, 1): 9},
        'answer': lambda: 42, 'add': lambda a, b: a + b,
        'matrix': [[1, 2], [3, 4]],
        'robo_since': lambda name: {'timer': 7.5}[name],
        'robo_since_entry': lambda name: {'pkg::state': 3.0}[name],
    }
    names.update({k: v for k, v in inputs.items() if k not in {'domains', 'apply'}})
    return names


def encode(value):
    if isinstance(value, type):
        return {'type': 'type', 'name': value.__name__}
    if isinstance(value, set):
        return {'type': 'set', 'items': sorted((encode(v) for v in value), key=lambda v: json.dumps(v, sort_keys=True))}
    if isinstance(value, tuple):
        return {'type': 'tuple', 'items': [encode(v) for v in value]}
    if isinstance(value, SimpleNamespace):
        return {'type': 'record', 'fields': encode(vars(value))}
    if is_dataclass(value):
        return {'type': 'interval', **encode(asdict(value))}
    if isinstance(value, list):
        return [encode(v) for v in value]
    if isinstance(value, dict):
        return {k: encode(v) for k, v in value.items()}
    return value


def run_expression(code, inputs, helpers):
    try:
        if 'domains' in inputs:
            helpers = {**helpers, 'robo_quantified': partial(
                helpers['robo_quantified'], domain_provider=inputs['domains'].__getitem__)}
        function = eval(code, {'__builtins__': {}})
        value = function({**helpers, **environment(inputs)})
        if 'apply' in inputs:
            value = value(*inputs['apply'])
        return {'value': encode(value)}
    except (ArithmeticError, ValueError, TypeError, SyntaxError, NameError, KeyError, IndexError) as error:
        return {'error': type(error).__name__}
