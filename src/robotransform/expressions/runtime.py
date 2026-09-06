from __future__ import annotations

import ast
import itertools
import operator
from dataclasses import dataclass
from typing import Any, Callable, ClassVar

from .syntax import expression_to_python_ast, tokenize_expression


class _FiniteDomains(ast.NodeTransformer):
    """Lower finite quantification from the shared AST, never from regex text."""

    def visit_Call(self, node):
        self.generic_visit(node)
        if not isinstance(node.func, ast.Name):
            return node
        name = node.func.id
        if name not in {'robo_forall', 'robo_exists', 'robo_exists1', 'robo_the', 'robo_set_comprehension'}:
            return node
        declarations, predicate, body = node.args
        names = [item.elts[0].value for item in declarations.elts]
        conditions = []

        def conjuncts(value):
            if isinstance(value, ast.BoolOp) and isinstance(value.op, ast.And):
                for child in value.values:
                    conjuncts(child)
            else:
                conditions.append(value)

        if isinstance(predicate, ast.Lambda):
            conjuncts(predicate.body)
        domains = {}
        for condition in conditions:
            if (isinstance(condition, ast.Compare) and isinstance(condition.left, ast.Name)
                    and len(condition.ops) == 1 and isinstance(condition.ops[0], ast.In)):
                domains.setdefault(condition.left.id, condition.comparators[0])
        if any(variable not in domains for variable in names):
            raise ValueError('Each quantified variable must have a finite domain (x in values).')
        arguments = ast.arguments(posonlyargs=[], args=[ast.arg(arg=n) for n in names],
                                  kwonlyargs=[], kw_defaults=[], defaults=[])
        if isinstance(body, ast.Constant) and body.value is None:
            result = ast.Name(id=names[0], ctx=ast.Load()) if len(names) == 1 else ast.Tuple(
                elts=[ast.Name(id=n, ctx=ast.Load()) for n in names], ctx=ast.Load())
            body = ast.Lambda(args=arguments, body=result)
        args = [ast.List(elts=[domains[n] for n in names], ctx=ast.Load()), predicate, body]
        if name == 'robo_the':
            helper = '_definite_description'
        elif name == 'robo_set_comprehension':
            helper = '_set_comprehension'
        else:
            helper = '_quantifier'
            args.insert(0, ast.Constant(name.removeprefix('robo_')))
        return ast.Call(func=ast.Name(id=helper, ctx=ast.Load()), args=args, keywords=[])


def _normalize_expression(text: str) -> str:
    tree = _FiniteDomains().visit(expression_to_python_ast(text))
    return ast.unparse(ast.fix_missing_locations(tree))


def evaluate_expression(text: str, names: dict[str, Any] | None = None) -> Any:
    """Evaluate a RoboChart/BA expression with explicit name bindings.

    Finite quantifiers require membership bounds. Sequence indexing follows
    RoboChart's one-based runtime convention. No model parser is involved.
    """
    return _ExpressionEvaluator({**_EXPRESSION_FUNCTIONS, **(names or {})}).evaluate(_normalize_expression(text))


def _guard_parts(text: str) -> list[str]:
    depth = 0
    start = 0
    parts = []
    for token in tokenize_expression(text):
        if token.kind in {'(', '[', '{', '[|', '(|'}:
            depth += 1
        elif token.kind in {')', ']', '}', '|]', '|)'}:
            depth -= 1
        elif token.kind == '/\\' and depth == 0:
            parts.append(text[start:token.position].strip())
            start = token.position + (3 if text[token.position:].startswith('and') else 2)
    parts.append(text[start:].strip())
    return parts

@dataclass(frozen=True)
class _Interval:
    start: Any
    end: Any
    left_closed: bool
    right_closed: bool

    def __contains__(self, value: Any) -> bool:
        left = value >= self.start if self.left_closed else value > self.start
        right = self.end is None or (value <= self.end if self.right_closed else value < self.end)
        return left and right


class _ExpressionEvaluator:
    _binary: ClassVar[dict[type[ast.operator], Callable[[Any, Any], Any]]] = {
        ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
        ast.Div: operator.truediv, ast.Mod: operator.mod, ast.Pow: operator.pow,
        ast.BitXor: operator.add,
    }
    _compare: ClassVar[dict[type[ast.cmpop], Callable[[Any, Any], bool]]] = {
        ast.Eq: operator.eq, ast.NotEq: operator.ne, ast.Lt: operator.lt,
        ast.LtE: operator.le, ast.Gt: operator.gt, ast.GtE: operator.ge,
        ast.In: lambda left, right: left in right, ast.NotIn: lambda left, right: left not in right,
    }

    def __init__(self, names: dict[str, Any]):
        self.names = names

    def evaluate(self, text: str) -> Any:
        return self.visit(ast.parse(text, mode='eval').body)

    def visit(self, node: ast.AST) -> Any:
        if isinstance(node, ast.Constant):
            return node.value
        if isinstance(node, ast.Name):
            if node.id not in self.names:
                raise NameError(f'The name {node.id!r} has no value.')
            return self.names[node.id]
        if isinstance(node, ast.Attribute):
            return getattr(self.visit(node.value), node.attr)
        if isinstance(node, ast.Subscript):
            return _get_item(self.visit(node.value), self.visit(node.slice))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            function = self.names.get(node.func.id)
            if callable(function) and all(keyword.arg is not None for keyword in node.keywords):
                args = [self.visit(argument) for argument in node.args]
                kwargs = {keyword.arg: self.visit(keyword.value) for keyword in node.keywords}
                return function(*args, **kwargs)
        if isinstance(node, ast.Lambda):
            parameter_names = [argument.arg for argument in node.args.args]
            def function(*values: Any) -> Any:
                if len(values) != len(parameter_names):
                    raise TypeError('The lambda has an incorrect number of arguments.')
                names = {**self.names, **dict(zip(parameter_names, values, strict=True))}
                return _ExpressionEvaluator(names).visit(node.body)
            return function
        if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
            values = []
            for item in node.elts:
                if isinstance(item, ast.Starred):
                    values.extend(self.visit(item.value))
                else:
                    values.append(self.visit(item))
            if isinstance(node, ast.List):
                return values
            return set(values) if isinstance(node, ast.Set) else tuple(values)
        if isinstance(node, ast.Dict):
            return {self.visit(key): self.visit(value) for key, value in zip(node.keys, node.values, strict=True)}
        if isinstance(node, ast.UnaryOp):
            value = self.visit(node.operand)
            if isinstance(node.op, ast.Not):
                return not value
            if isinstance(node.op, ast.USub):
                return -value
        if isinstance(node, ast.BinOp) and type(node.op) in self._binary:
            return self._binary[type(node.op)](self.visit(node.left), self.visit(node.right))
        if isinstance(node, ast.BoolOp):
            for item in node.values:
                value = self.visit(item)
                if isinstance(node.op, ast.And) and not value:
                    return value
                if isinstance(node.op, ast.Or) and value:
                    return value
            return value
        if isinstance(node, ast.IfExp):
            branch = node.body if self.visit(node.test) else node.orelse
            return self.visit(branch)
        if isinstance(node, ast.Compare):
            left = self.visit(node.left)
            for operation, comparator in zip(node.ops, node.comparators, strict=True):
                right = self.visit(comparator)
                if not self._compare[type(operation)](left, right):
                    return False
                left = right
            return True
        raise ValueError(f'The expression contains an unsupported item: {type(node).__name__}.')


def _head(value: Any) -> Any:
    if not value:
        raise IndexError('The sequence is empty.')
    return value[0]


def _sequence_index(index: Any) -> Any:
    if isinstance(index, int) and not isinstance(index, bool):
        if index < 1:
            raise IndexError('The sequence index must be greater than zero.')
        return index - 1
    return index


def _get_item(value: Any, index: Any) -> Any:
    indices = index if isinstance(index, tuple) else (index,)
    result = value
    for item in indices:
        result = result[_sequence_index(item) if isinstance(result, (list, tuple, str)) else item]
    return result


def _set_item(value: Any, index: Any, new_value: Any) -> None:
    indices = index if isinstance(index, tuple) else (index,)
    target = value
    for item in indices[:-1]:
        target = target[_sequence_index(item) if isinstance(target, (list, tuple, str)) else item]
    last = indices[-1]
    target[_sequence_index(last) if isinstance(target, (list, tuple, str)) else last] = new_value


def _last(value: Any) -> Any:
    if not value:
        raise IndexError('The sequence is empty.')
    return value[-1]


def _map_sequence(function: Callable[[Any], Any], value: Any) -> list[Any]:
    return [function(item) for item in value]


def _filter_sequence(function: Callable[[Any], bool], value: Any) -> list[Any]:
    return [item for item in value if function(item)]


def _fold_sequence(function: Callable[[Any, Any], Any], value: Any, initial: Any) -> Any:
    result = initial
    for item in value:
        result = function(result, item)
    return result


def _set_range(start: int, end: int) -> set[int]:
    step = 1 if start <= end else -1
    return set(range(start, end + step, step))


def _set_comprehension(
    domains: list[Any],
    condition: Callable[..., bool],
    result: Callable[..., Any],
) -> set[Any]:
    return {result(*values) for values in itertools.product(*domains) if condition(*values)}


def _if_expression(condition: Any, if_value: Callable[[], Any], else_value: Callable[[], Any]) -> Any:
    return if_value() if condition else else_value()


def _cast(value: Any, target_type: type[Any]) -> Any:
    return target_type(value)


def _is_type(value: Any, target_type: type[Any]) -> bool:
    return isinstance(value, target_type)


def _let_expression(values: dict[str, Any], body: Callable[..., Any]) -> Any:
    return body(*values.values())


def _restricted_lambda(_variables, predicate, body):
    def call(*args):
        if not predicate(*args):
            raise ValueError('Argument outside lambda domain.')
        return body(*args)
    return call


def _quantifier(
    kind: str,
    domains: list[Any],
    condition: Callable[..., bool],
    predicate: Callable[..., bool],
) -> bool:
    results = [bool(predicate(*values)) for values in itertools.product(*domains) if condition(*values)]
    if kind == 'forall':
        return all(results)
    if kind == 'exists':
        return any(results)
    return sum(results) == 1


def _definite_description(
    domains: list[Any],
    condition: Callable[..., bool],
    result: Callable[..., Any],
) -> Any:
    matches = [values for values in itertools.product(*domains) if condition(*values)]
    if len(matches) != 1:
        raise ValueError(f'The definite description has {len(matches)} matches instead of one.')
    return result(*matches[0])


def _interval(start: Any, end: Any, left_closed: bool, right_closed: bool) -> _Interval:
    return _Interval(start, end, left_closed, right_closed)


def _transpose(matrix: list[list[Any]]) -> list[list[Any]]:
    if not matrix:
        return []
    return [list(column) for column in zip(*matrix, strict=True)]


def _inverse(matrix: list[list[float]]) -> list[list[float]]:
    size = len(matrix)
    if not size or any(len(row) != size for row in matrix):
        raise ValueError('The matrix must be nonempty and square.')
    work = [list(map(float, row)) + [float(index == row_index) for index in range(size)]
            for row_index, row in enumerate(matrix)]
    for column in range(size):
        pivot = max(range(column, size), key=lambda row: abs(work[row][column]))
        if work[pivot][column] == 0:
            raise ValueError('The matrix must not be singular.')
        work[column], work[pivot] = work[pivot], work[column]
        divisor = work[column][column]
        work[column] = [value / divisor for value in work[column]]
        for row in range(size):
            if row == column:
                continue
            factor = work[row][column]
            work[row] = [value - factor * pivot_value
                         for value, pivot_value in zip(work[row], work[column], strict=True)]
    return [row[size:] for row in work]


_EXPRESSION_FUNCTIONS = {
    'robo_as': _cast,
    'robo_inverse': _inverse,
    'robo_transpose': _transpose,
    'robo_range': _interval,
    'robo_set_range': _set_range,
    'robo_let': _let_expression,
    'robo_lambda': _restricted_lambda,
    'isinstance': isinstance,
    'boolean': bool,
    'int': int,
    'real': float,
    'string': str,
    '_cast': _cast,
    '_definite_description': _definite_description,
    '_if_expression': _if_expression,
    '_interval': _interval,
    '_is_type': _is_type,
    '_let_expression': _let_expression,
    '_quantifier': _quantifier,
    '_set_comprehension': _set_comprehension,
    '_set_range': _set_range,
    'abs': abs,
    'size': len,
    'head': _head,
    'inverse': _inverse,
    'tail': lambda value: value[1:],
    'transpose': _transpose,
    'front': lambda value: value[:-1],
    'last': _last,
    'mapSeq': _map_sequence,
    'round': round,
    'filter': _filter_sequence,
    'foldSeq': _fold_sequence,
    'zipSeqs': lambda left, right: list(zip(left, right, strict=True)),
}


