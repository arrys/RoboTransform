"""Expression runtime helpers. No parser, AST interpreter, eval, or compiler."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable


class DomainEvaluationError(ValueError):
    """Translation succeeded, but evaluation needs a declared type's domain."""


class TypeResolutionError(ValueError):
    """Evaluation needs the model's interpretation of a compound type."""


def _unresolved_type(name):
    raise TypeResolutionError(f'Evaluation requires a type provider for {name!r}.')


def _declared_domain(type_name):
    if type_name == 'boolean':
        return (False, True)
    raise DomainEvaluationError(f'Evaluation requires a domain provider for declared type {type_name!r}.')


def _typed_quantified(kind, declarations, condition, result, bounds, *, domain_provider=_declared_domain):
    """Evaluate typed binders without inventing a finite universe for a type.

    A provider must supply the domain intended by the calling model. Supplying
    finite integer samples is a test interpretation, not all mathematical integers.
    Membership bounds retain the original predicate and may depend on earlier binders.
    """
    def bindings(prefix=()):
        index = len(prefix)
        if index == len(declarations):
            if condition is None or condition(*prefix):
                yield prefix
            return
        _, type_name = declarations[index]
        bound = bounds[index]
        domain = domain_provider(type_name) if bound is None else bound(*prefix)
        for value in domain:
            # Python bool is an int subclass; RoboChart keeps these types distinct.
            if type_name == 'int' and type(value) is not int:
                continue
            if type_name == 'boolean' and type(value) is not bool:
                continue
            yield from bindings((*prefix, value))

    values = bindings()
    if kind == 'forall':
        return all(result(*value) for value in values)
    if kind == 'exists':
        return any(result(*value) for value in values)
    if kind == 'exists1':
        matches = 0
        for value in values:
            if result(*value):
                matches += 1
                if matches > 1:
                    return False
        return matches == 1
    if kind == 'set_comprehension':
        return {result(*value) for value in values}
    if kind == 'the':
        first = next(values, None)
        if first is None or next(values, None) is not None:
            raise ValueError('The definite description must have exactly one match.')
        return result(*first)
    raise ValueError(f'Unknown quantified expression: {kind}')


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
    # RoboChart integer ranges are inclusive and empty when start > end.
    return set(range(start, end + 1))


def _cast(value: Any, target_type: type[Any]) -> Any:
    return target_type(value)


def _let_expression(values: dict[str, Any], body: Callable[..., Any]) -> Any:
    return body(*values.values())


def _restricted_lambda(variables, predicate, body):
    def call(*args):
        if len(args) != len(variables):
            raise TypeError(f'Expected {len(variables)} arguments, got {len(args)}.')
        if predicate is not None and not predicate(*args):
            raise ValueError('Argument outside lambda domain.')
        return body(*args)
    call.declarations = tuple(variables)
    return call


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
    'getattr': getattr,
    'robo_type': _unresolved_type,
    'robo_quantified': _typed_quantified,
    'robo_get_item': _get_item,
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
