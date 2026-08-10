from __future__ import annotations

import ast
import re
from dataclasses import dataclass, field, fields, is_dataclass
from pathlib import Path
from typing import Iterator

from robotransform.concepts import Expression, Function, Package
from robotransform.expressions import expression_to_python_source
from robotransform.names import source_slice
from robotransform.utils import parse_robochart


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
    for expression in _extract_raw_action_expressions(model, source_text, source_path):
        if not any(
            existing.location.start == expression.location.start and existing.location.end == expression.location.end
            for existing in extracted_expressions.values()
        ):
            extracted_expressions[-expression.location.start] = expression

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
    )


def _extract_raw_action_expressions(
    model: Package,
    text: str,
    path: Path | None,
) -> Iterator[ExtractedExpression]:
    pattern = re.compile(r"(?m)^(?P<indent>[^\S\r\n]*)(?P<kind>entry|during|exit|action)\b(?P<action>[^\r\n]*)")
    assignment = re.compile(r"(?P<target>[A-Za-z_]\w*(?:\.[A-Za-z_]\w*|\[[^]]+\])*)\s*=\s*(?P<value>.+?)\s*;?$")
    for match in pattern.finditer(text):
        block_end = _action_block_end(text, match)
        context = text[match.start("kind"):block_end].rstrip()
        action_start = match.start("action")
        for statement_match in re.finditer(r"[^;\r\n]+", text[action_start:block_end]):
            raw_statement = statement_match.group()
            statement = raw_statement.strip()
            if not statement or statement.startswith("//"):
                continue
            statement_start = action_start + statement_match.start() + len(raw_statement) - len(raw_statement.lstrip())
            assignment_match = assignment.fullmatch(statement)
            value = assignment_match.group("value") if assignment_match else _communication_value(statement)
            if value is None:
                continue
            source = value.strip()
            value_in_statement = statement.find(value) + len(value) - len(value.lstrip())
            start = statement_start + value_in_statement
            end = start + len(source)
            yield _raw_expression(model, text, path, source, start, end, context)


def _action_block_end(text: str, match: re.Match[str]) -> int:
    if match.group("action").strip():
        return match.end()
    base_indent = len(match.group("indent").expandtabs(4))
    position = match.end()
    for line in text[position:].splitlines(keepends=True):
        stripped = line.strip()
        leading = line[: len(line) - len(line.lstrip(" \t"))]
        indent = len(leading.expandtabs(4))
        if stripped and not stripped.startswith("//") and indent <= base_indent:
            break
        position += len(line)
    return position


def _communication_value(statement: str) -> str | None:
    match = re.fullmatch(r"[A-Za-z_]\w*\s*!\s*(.+)", statement)
    if match is None:
        return None
    value = match.group(1).strip()
    if value.startswith("(") and value.endswith(")"):
        return value[1:-1].strip()
    return value


def _raw_expression(
    model: Package,
    text: str,
    path: Path | None,
    source: str,
    start: int,
    end: int,
    context: str,
) -> ExtractedExpression:
    try:
        python_source = expression_to_python_source(source)
        error = None
    except (SyntaxError, ValueError) as exception:
        python_source = None
        error = str(exception)
    return ExtractedExpression(
        source=source,
        python_source=python_source,
        location=_reference(text, path, start, end),
        owner=_owner_at_offset(model, start),
        translation_error=error,
        context=context,
    )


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


def _owner_at_offset(model: Package, offset: int) -> tuple[str, ...]:
    candidates = [
        node
        for node in _walk(model)
        if getattr(node, "_tx_position", -1) <= offset <= getattr(node, "_tx_position_end", -1)
        and getattr(node, "name", None) is not None
    ]
    if not candidates:
        return (str(model.name),)
    node = min(candidates, key=lambda candidate: candidate._tx_position_end - candidate._tx_position)
    return (*_owner(node), str(node.name))


def _source_text(model: Package) -> str:
    return str(getattr(model, "_source_text", ""))


def _source_path(model: Package) -> Path | None:
    value = getattr(model, "_source_path", None)
    return Path(value) if value is not None else None
