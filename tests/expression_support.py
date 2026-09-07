"""Run the production compiler output with deterministic data fixtures."""
from robotransform.runtime.expressions import _EXPRESSION_FUNCTIONS

from .expression_fixtures import run_expression


def evaluate(code, inputs):
    return run_expression(code, inputs, _EXPRESSION_FUNCTIONS)
