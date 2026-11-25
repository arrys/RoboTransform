"""Run the production compiler output with deterministic data fixtures."""
from robotransform.expressions.helpers import _EXPRESSION_FUNCTIONS
from tests.expressions.fixtures import run_expression


def evaluate(code, inputs):
    return run_expression(code, inputs, _EXPRESSION_FUNCTIONS)
