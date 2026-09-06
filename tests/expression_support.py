"""Finite, deterministic TEST runtime. These helpers are not production semantics."""

import json
from itertools import product
from types import SimpleNamespace


def encode(value):
    if isinstance(value, set):
        return {"type": "set", "items": sorted((encode(v) for v in value), key=lambda v: json.dumps(v, sort_keys=True))}
    if isinstance(value, tuple):
        return {"type": "tuple", "items": [encode(v) for v in value]}
    if isinstance(value, SimpleNamespace):
        return {"type": "record", "fields": encode(vars(value))}
    if isinstance(value, list):
        return [encode(v) for v in value]
    if isinstance(value, dict):
        return {k: encode(v) for k, v in value.items()}
    return value


def environment(inputs):
    domains = inputs.get("domains", {"int": [-1, 0, 1, 2]})

    def bindings(variables, predicate):
        return [values for values in product(*(domains[t] for _, t in variables))
                if predicate is None or predicate(*values)]

    def quantify(kind, variables, predicate, body):
        values = [bool(body(*v)) for v in bindings(variables, predicate)]
        return {"forall": lambda: all(values), "exists": lambda: any(values),
                "exists1": lambda: sum(values) == 1}[kind]()

    def the(variables, predicate, body):
        values = bindings(variables, predicate)
        if len(values) != 1:
            raise ValueError("Definite description requires exactly one binding")
        return body(*values[0])

    def restricted_lambda(_variables, predicate, body):
        def call(*args):
            if not predicate(*args):
                raise ValueError("Argument outside lambda domain")
            return body(*args)
        return call

    def comprehension(variables, predicate, body):
        return {body(*v) if body else v[0] if len(v) == 1 else v for v in bindings(variables, predicate)}

    def inverse(matrix):
        (a, b), (c, d) = matrix
        determinant = a * d - b * c
        return [[d / determinant, -b / determinant], [-c / determinant, a / determinant]]

    env = {
        "__builtins__": {}, "int": int, "isinstance": isinstance,
        "pkg__Type": int, "pkg__value": 7, "Color__red": "red", "result": 3, "to": 4, "from": 5, "real": float,
        "R": SimpleNamespace, "obj": SimpleNamespace(value=4, child=SimpleNamespace(value=5)),
        "items": [0, 1, 2], "grid": {(0, 1): 9}, "answer": lambda: 42, "add": lambda a, b: a + b,
        "matrix": [[1, 2], [3, 4]],
        "robo_let": lambda declarations, body: body(**declarations),
        "robo_as": lambda value, target: target(value),
        "robo_set_range": lambda a, b: set(range(a, b + 1)),
        "robo_range": lambda a, b, lc, rc: {"start": a, "end": b, "left_closed": lc, "right_closed": rc},
        "robo_lambda": restricted_lambda, "robo_the": the, "robo_set_comprehension": comprehension,
        "robo_transpose": lambda matrix: [list(row) for row in zip(*matrix, strict=True)],
        "robo_inverse": inverse,
        "robo_since": lambda name: {"timer": 7.5}[name],
        "robo_since_entry": lambda name: {"pkg::state": 3.0}[name],
    }
    for kind in ("forall", "exists", "exists1"):
        env["robo_" + kind] = lambda vs, p, b, kind=kind: quantify(kind, vs, p, b)
    env.update({k: v for k, v in inputs.items() if k not in {"domains", "apply"}})
    return env


def evaluate(code, inputs):
    try:
        value = eval(code, environment(inputs))
        if "apply" in inputs:
            value = value(*inputs["apply"])
        if value is float:
            value = {"type": "type", "name": "float"}
        return {"value": encode(value)}
    except (ArithmeticError, ValueError, TypeError, SyntaxError, NameError, KeyError, IndexError) as error:
        return {"error": type(error).__name__}
