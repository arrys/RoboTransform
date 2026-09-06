"""Translation regression checks and reproducible cross-language handoff cases."""

import ast
import json
from pathlib import Path
from unittest.mock import patch

import pytest

from robotransform.expressions import syntax as ex

from .expression_cases import CASES
from .expression_support import evaluate


@pytest.mark.parametrize("case", CASES, ids=lambda c: c.id)
def test_translation(case):
    parsed = ex.parse_expression(case.robochart)
    assert ex.expression_to_python_source(parsed) == case.python
    assert parsed.to_python_source() == case.python
    tree = ex.expression_to_python_ast(parsed)
    compile(tree, "<case>", "eval")
    if case.id != "special_from":
        assert ast.unparse(ast.parse(case.python, mode="eval")) == case.python
        for inputs in case.inputs:
            assert evaluate(compile(tree, "<case>", "eval"), inputs) == evaluate(case.python, inputs)


@pytest.mark.parametrize("case", CASES, ids=lambda c: c.id)
def test_execution_matches_handwritten_python(case):
    for inputs in case.inputs:
        actual = evaluate(ex.expression_to_python_source(case.robochart), inputs)
        assert actual == evaluate(case.python, inputs)


def test_export_matches_review_baseline():
    from .export_expressions import rows

    baseline = Path(__file__).parent / "data" / "expression_conformance" / "cases.json"
    assert list(rows()) == json.loads(baseline.read_text(encoding="utf-8"))


@pytest.mark.parametrize("source", ["", "$", "1 +", "1 2", "(1", "f(,)", "a[]", "{1,}",
                                    "if true then 1 end", "forall x: @ true", "x as", "[1 2]",
                                    "R(| x 1 |)", "[|1;|]", "lambda x int @ x"])
def test_invalid_expressions(source):
    with pytest.raises(ex.ExpressionSyntaxError):
        ex.parse_expression(source)


def test_tokens_and_internal_ast_contracts():
    assert ex.tokenize_expression(" 12 2.5 's' true false x +") == [
        ex.Token("INT", 12, 1), ex.Token("FLOAT", 2.5, 4), ex.Token("STRING", "s", 8),
        ex.Token("BOOL", True, 12), ex.Token("BOOL", False, 17), ex.Token("ID", "x", 23),
        ex.Token("+", "+", 25), ex.Token("EOF", "", 26)]
    with pytest.raises(NotImplementedError):
        ex.Expr().to_python_ast()
    with pytest.raises(NotImplementedError):
        ex.ActionStmt().to_python_ast()
    assert ex.TypeLiteral("pkg::Color", "red").to_python_source() == "pkg__Color.red"
    assert ex.Name("").to_python_source() == "_"
    assert ex.Name("1-name").to_python_source() == "_1_name"
    assert ex._token_text(ex.Token("STRING", "a", 0)) == "'a'"
    for type_text in ("Set(int)", "vector(real,3)", "Map[int]", "T{int}", "T('a')", "T(true)"):
        parsed = ex.parse_expression(f"forall x: {type_text} @ true")
        assert parsed.variables[0].type.name


@pytest.mark.parametrize("source", ["skip;", "wait(2)", "#timer", "(skip; wait(1))", "skip <{2}",
                                    "if true then skip end", "send event", "event.value", "f()",
                                    "obj.child::value[0, 1] = 2", "obj[0] = 1"])
def test_shared_module_action_paths(source):
    parsed = ex.parse_action(source)
    assert parsed.to_python_source() == ex.action_to_python_source(parsed)
    compile(ex.action_to_python_ast(parsed), "<action>", "eval")


def test_action_defensive_paths():
    with pytest.raises(ex.ActionSyntaxError):
        ex.parse_action("1")
    with pytest.raises(ValueError, match="Unsupported target step"):
        ex.VariableTarget("x", (("invalid", None),)).to_python_ast()


@pytest.mark.parametrize("source, expected", [("a and b", "a and b"), ("a or b", "a or b")])
def test_aadl_boolean_operator_spellings(source, expected):
    assert ex.expression_to_python_source(source) == expected


def test_type_literal_branch_in_isolation():
    # The normal qualified-name parser consumes all '::' tokens, making this
    # branch unreachable from source. Isolate its AST contract without claiming
    # that the source parser supports it (see enum_literal_resolution).
    parser = ex.ExpressionParser("::red")
    with patch.object(parser, "parse_qualified_name", side_effect=["Color", "red"]):
        result = parser.parse_ref_or_record_or_type_literal()
    assert result == ex.TypeLiteral("Color", "red")
    assert result.to_python_source() == "Color.red"


@pytest.mark.parametrize("source, inputs, expected", [
    ("a / b", {"a": 7, "b": 2}, {"value": 3.5}),
    ("a / b", {"a": 1, "b": 0}, {"error": "ZeroDivisionError"}),
    ("a % b", {"a": -3, "b": 2}, {"value": 1}),
    ("forall x:int @ x > 0", {"domains": {"int": []}}, {"value": True}),
    ("exists x:int @ x > 0", {"domains": {"int": []}}, {"value": False}),
    ("exists1 x:int @ x > 0", {"domains": {"int": [1, 2]}}, {"value": False}),
    ("the x:int @ x", {"domains": {"int": [7]}}, {"value": 7}),
    ("the x:int @ x", {"domains": {"int": []}}, {"error": "ValueError"}),
    ("{x:int | x > 0 @ x + 1}", {}, {"value": {"type": "set", "items": [2, 3]}}),
    ("transpose(matrix)", {}, {"value": [[1, 3], [2, 4]]}),
    ("inverse(matrix)", {}, {"value": [[-2.0, 1.0], [1.5, -0.5]]}),
    ("since(timer)", {}, {"value": 7.5}),
    ("sinceEntry(pkg::state)", {}, {"value": 3.0}),
])
def test_independent_expected_results(source, inputs, expected):
    assert evaluate(ex.expression_to_python_source(source), inputs) == expected
