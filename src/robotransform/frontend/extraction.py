from __future__ import annotations

import ast
from dataclasses import dataclass, field, fields, is_dataclass
from pathlib import Path
from typing import Iterator

from robotransform.expressions import expression_to_python_source
from robotransform.frontend.model import Expression, Function, Package
from robotransform.frontend.names import source_slice
from robotransform.frontend.parser import parse_robochart


@dataclass(frozen=True)
class SourceReference:
    path: Path | None
    start: int
    end: int
    line: int
    column: int
    end_line: int
    end_column: int


@dataclass(frozen=True)
class ExtractedExpression:
    source: str
    python_source: str | None
    location: SourceReference
    owner: tuple[str, ...]
    translation_error: str | None = None
    context: str | None = None
    node: Expression | None = field(repr=False, compare=False, default=None)


@dataclass(frozen=True)
class ExtractedFunction:
    name: str
    parameters: tuple[str, ...]
    return_type: str
    source: str
    python_source: str
    location: SourceReference
    preconditions: tuple[ExtractedExpression, ...]
    postconditions: tuple[ExtractedExpression, ...]
    owner: tuple[str, ...]
    node: Function = field(repr=False, compare=False, default=None)


@dataclass(frozen=True)
class RoboChartExtraction:
    functions: tuple[ExtractedFunction, ...]
    expressions: tuple[ExtractedExpression, ...]


def extract_robochart(source: Package | Path | str) -> RoboChartExtraction:
    """Extract reusable functions and expression roots with exact source provenance."""
    model = source if isinstance(source, Package) else parse_robochart(source)
    source_text = _source_text(model)
    source_path = _source_path(model)
    extracted_expressions: dict[int, ExtractedExpression] = {}

    for node in _walk(model):
        if isinstance(node, Expression) and source_slice(node) not in {"precondition", "postcondition"}:
            extracted_expressions[id(node)] = _extract_expression(node, source_text, source_path)
    ordered_expressions = tuple(sorted(extracted_expressions.values(), key=lambda item: item.location.start))
    extracted_functions = tuple(
        _extract_function(node, source_text, source_path, extracted_expressions)
        for node in _walk(model)
        if isinstance(node, Function)
    )
    return RoboChartExtraction(extracted_functions, ordered_expressions)


def _extract_expression(node: Expression, text: str, path: Path | None) -> ExtractedExpression:
    source = source_slice(node)
    try:
        python_source = expression_to_python_source(source)
        error = None
    except (SyntaxError, ValueError) as exception:
        python_source = None
        error = str(exception)
    return ExtractedExpression(
        source=source,
        python_source=python_source,
        location=_location(node, text, path),
        owner=_owner(node),
        translation_error=error,
        node=node,
        context=_action_context(node),
    )


def _action_context(node: Expression) -> str | None:
    current = getattr(node, "parent", None)
    while current is not None:
        if isinstance(current, Expression):
            return None
        if current.__class__.__name__ in {"EntryAction", "ExitAction", "DuringAction"}:
            return source_slice(current).rstrip()
        current = getattr(current, "parent", None)
    return None


def _extract_function(
    node: Function,
    text: str,
    path: Path | None,
    expressions: dict[int, ExtractedExpression],
) -> ExtractedFunction:
    contracts = sorted(
        (expression for expression in expressions.values() if expression.node.parent is node),
        key=lambda expression: expression.location.start,
    )
    preconditions = tuple(contract for contract in contracts if _contract_kind(contract, text) == "precondition")
    postconditions = tuple(contract for contract in contracts if _contract_kind(contract, text) == "postcondition")
    parameters = tuple(parameter.name for parameter in node.parameters)
    python_source = _function_to_python(node.name, parameters, preconditions, postconditions)
    return ExtractedFunction(
        node.name,
        parameters,
        str(node.type),
        source_slice(node),
        python_source,
        _location(node, text, path),
        preconditions,
        postconditions,
        _owner(node),
        node,
    )


def _contract_kind(expression: ExtractedExpression, text: str) -> str | None:
    line_start = text.rfind("\n", 0, expression.location.start) + 1
    prefix = text[line_start:expression.location.start]
    if "precondition" in prefix:
        return "precondition"
    if "postcondition" in prefix:
        return "postcondition"
    return None


def _function_to_python(
    name: str,
    parameters: tuple[str, ...],
    preconditions: tuple[ExtractedExpression, ...],
    postconditions: tuple[ExtractedExpression, ...],
) -> str:
    lines = [f"def {name}({', '.join(parameters)}):"]
    for contract in preconditions:
        if contract.python_source is not None:
            lines.append(f"    assert {contract.python_source}, {contract.source!r}")
        else:
            lines.append(f"    # untranslated precondition: {contract.translation_error}")
    result = _result_expression(postconditions)
    if result is not None:
        lines.append(f"    return {result}")
    else:
        for contract in postconditions:
            translation = contract.python_source or f"<untranslated: {contract.translation_error}>"
            lines.append(f"    # postcondition: {translation}")
        lines.append("    raise NotImplementedError")
    return "\n".join(lines)


def _result_expression(postconditions: tuple[ExtractedExpression, ...]) -> str | None:
    if len(postconditions) != 1 or postconditions[0].python_source is None:
        return None
    expression = ast.parse(postconditions[0].python_source, mode="eval").body
    if (
        isinstance(expression, ast.Compare)
        and isinstance(expression.left, ast.Name)
        and expression.left.id == "result"
        and len(expression.ops) == 1
        and isinstance(expression.ops[0], ast.Eq)
    ):
        return ast.unparse(expression.comparators[0])
    return None


def _walk(root: object) -> Iterator[object]:
    seen: set[int] = set()
    stack = [root]
    while stack:
        value = stack.pop()
        if value is None or isinstance(value, (str, bytes, int, float, bool, Path)) or id(value) in seen:
            continue
        seen.add(id(value))
        yield value
        if isinstance(value, dict):
            stack.extend(reversed(tuple(value.values())))
        elif isinstance(value, (list, tuple, set)):
            stack.extend(reversed(tuple(value)))
        elif is_dataclass(value):
            stack.extend(
                getattr(value, item.name)
                for item in reversed(fields(value))
                if item.name != "parent"
            )
        elif hasattr(value, "__dict__"):
            stack.extend(
                child
                for name, child in reversed(tuple(vars(value).items()))
                if name != "parent" and not name.startswith("_tx_")
            )


def _location(node: object, text: str, path: Path | None) -> SourceReference:
    raw_start = int(getattr(node, "_tx_position", 0))
    raw_end = int(getattr(node, "_tx_position_end", raw_start))
    raw = text[raw_start:raw_end]
    start = raw_start + len(raw) - len(raw.lstrip())
    end = raw_end - (len(raw) - len(raw.rstrip()))
    return _reference(text, path, start, end)


def _reference(text: str, path: Path | None, start: int, end: int) -> SourceReference:
    line, column = _line_column(text, start)
    end_line, end_column = _line_column(text, end)
    return SourceReference(path, start, end, line, column, end_line, end_column)


def _line_column(text: str, offset: int) -> tuple[int, int]:
    line = text.count("\n", 0, offset) + 1
    last_newline = text.rfind("\n", 0, offset)
    return line, offset - last_newline


def _owner(node: object) -> tuple[str, ...]:
    parts: list[str] = []
    current = getattr(node, "parent", None)
    while current is not None:
        name = getattr(current, "name", None)
        if name is not None:
            parts.append(str(name))
        current = getattr(current, "parent", None)
    return tuple(reversed(parts))


def _source_text(model: Package) -> str:
    return str(getattr(model, "_source_text", ""))


def _source_path(model: Package) -> Path | None:
    value = getattr(model, "_source_path", None)
    return Path(value) if value is not None else None
