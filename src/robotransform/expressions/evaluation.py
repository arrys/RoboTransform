"""Convenience evaluation through the same compiler used by code generation."""
from __future__ import annotations

from functools import lru_cache
from typing import Any

from robotransform.expressions.compiler import compile_expression
from robotransform.expressions.helpers import _EXPRESSION_FUNCTIONS


@lru_cache(maxsize=256)
def _compiled(source: str):
    return eval(compile_expression(source), {"__builtins__": {}})


def evaluate_expression(source: str, names: dict[str, Any] | None = None) -> Any:
    return _compiled(source)({**_EXPRESSION_FUNCTIONS, **(names or {})})
