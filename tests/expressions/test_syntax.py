import ast

import pytest

from robotransform.expressions.syntax import (
    BinaryOp,
    Conditional,
    ExpressionSyntaxError,
    Quantifier,
    SetComprehension,
    expression_to_python_ast,
    expression_to_python_source,
    parse_expression,
)


def test_parse_expression_builds_project_ast():
    expression = parse_expression("1 + 2 * 3")

    assert isinstance(expression, BinaryOp)
    assert expression.op == "+"
    assert isinstance(expression.right, BinaryOp)
    assert expression.right.op == "*"


@pytest.mark.parametrize(
    ("source", "python_source"),
    [
        ("a == b", "a == b"),
        (r"left /\ right", "left and right"),
        (r"left \/ right", "left or right"),
        ("left => right", "not left or right"),
        ("left iff right", "left == right"),
        ("items cat more", "items + more"),
        ("2 ^ 3", "2 + 3"),
        ("<>", "[]"),
        ("<laserScanToMask(data)>", "[laserScanToMask(data)]"),
        ("f(1, x).value[2]", "f(1, x).value[2]"),
        ("if ready then value else fallback end", "value if ready else fallback"),
        ("{1, 2, 3}", "{1, 2, 3}"),
        ("{1 to 5}", "robo_set_range(1, 5)"),
        ("[1, 5)", "robo_range(1, 5, True, False)"),
        ("[|1, 2; 3, 4|]", "[[1, 2], [3, 4]]"),
        ("inverse(matrix)", "robo_inverse(matrix)"),
        ("since(timer)", "robo_since('timer')"),
        ("R(| field = value |)", "R(field=value)"),
    ],
)
def test_expression_to_python_source(source, python_source):
    assert expression_to_python_source(source) == python_source


def test_expression_to_python_ast_returns_python_expression():
    python_ast = expression_to_python_ast("a + 1")

    assert isinstance(python_ast, ast.Expression)
    assert isinstance(python_ast.body, ast.BinOp)
    compile(python_ast, "<expression>", "eval")


def test_parse_full_quantifier_expression():
    expression = parse_expression("forall x: int | x > 0 @ x in values")

    assert isinstance(expression, Quantifier)
    assert expression.kind == "forall"
    assert expression.variables[0].name == "x"
    assert expression.variables[0].type.name == "int"
    assert expression_to_python_source(expression) == "robo_forall([('x', 'int')], lambda x: x > 0, lambda x: x in values)"


def test_parse_quantifier_with_complex_type_text():
    expression = parse_expression("exists xs: Set(int), y: vector(real, 3) @ y in xs")

    assert isinstance(expression, Quantifier)
    assert expression.variables[0].type.name == "Set(int)"
    assert expression.variables[1].type.name == "vector(real,3)"


def test_parse_set_comprehension_expression():
    expression = parse_expression("{x: int | x > 0 @ x + 1}")

    assert isinstance(expression, SetComprehension)
    assert expression.variables[0].name == "x"
    assert expression_to_python_source(expression) == "robo_set_comprehension([('x', 'int')], lambda x: x > 0, lambda x: x + 1)"


def test_parse_lambda_and_let_expression():
    assert expression_to_python_source("lambda x: int @ x + 1") == "robo_lambda([('x', 'int')], None, lambda x: x + 1)"
    assert expression_to_python_source("let x == 1, y == 2 @ x + y") == "robo_let({'x': 1, 'y': 2}, lambda x, y: x + y)"


def test_parse_conditional_expression_builds_ast():
    expression = parse_expression("if ready then value else fallback end")

    assert isinstance(expression, Conditional)


def test_parse_expression_rejects_trailing_tokens():
    with pytest.raises(ExpressionSyntaxError):
        parse_expression("1 +")
