"""Translation regression checks and reproducible cross-language handoff cases."""

import ast
import json
from pathlib import Path
from unittest.mock import patch

import pytest

from robotransform.expressions import compile_expression, evaluate_expression, expression_to_python_source
from robotransform.expressions import syntax as ex

from .expression_cases import CASES, PRODUCTION_CASES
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


@pytest.mark.parametrize("case", PRODUCTION_CASES, ids=lambda c: c.id)
def test_production_python_is_executable_or_explicitly_rejected(case):
    baseline = Path(__file__).parent / 'data' / 'expression_conformance' / 'cases.json'
    exported = [row for row in json.loads(baseline.read_text(encoding='utf-8')) if row['feature'] == case.id]
    assert len(exported) == len(case.inputs)
    for row in exported:
        if row['python'] is None:
            with pytest.raises(ValueError):
                compile_expression(case.robochart)
        else:
            compile(row['python'], '<production expression>', 'eval')
            assert evaluate(row['python'], row['inputs']) == row['python_output']


@pytest.mark.parametrize(('source', 'inputs', 'expected'), [
    ('items[1]', {}, {'value': 0}),
    ('items[0]', {}, {'error': 'IndexError'}),
    ('matrix[2, 1]', {}, {'value': 3}),
    ('{3 to 1}', {}, {'value': {'type': 'set', 'items': [1, 2, 3]}}),
    ('from', {}, {'value': 5}),
    ('forall x:int | x in domain @ x > 0', {'domain': []}, {'value': True}),
    ('the x:int | x in domain @ x', {'domain': [7]}, {'value': 7}),
])
def test_production_profile_has_independent_expected_results(source, inputs, expected):
    assert evaluate(compile_expression(source), inputs) == expected


def test_public_source_translation_uses_production_indexing():
    assert expression_to_python_source('items[1]') == 'robo_get_item(items, 1)'
    assert evaluate_expression('items[1]', {'items': [10, 20]}) == 10
    with pytest.raises(ValueError, match='finite domain'):
        expression_to_python_source('forall x:int @ true')


def test_export_matches_review_baseline():
    from .export_expressions import rows

    baseline = Path(__file__).parent / "data" / "expression_conformance" / "cases.json"
    assert list(rows()) == json.loads(baseline.read_text(encoding="utf-8"))


def test_bounded_quantifiers_match_the_independent_historical_results():
    from .export_expressions import rows

    path = Path(__file__).parent / 'data' / 'expression_conformance' / 'historical' / 'cases.json'
    historical = {row['id']: row for row in json.loads(path.read_text(encoding='utf-8'))}
    for row in rows():
        if row['feature'].endswith('_bounded'):
            original_id = row['id'].replace('_bounded/', '/')
            assert row['python_output'] == historical[original_id]['python_output']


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
    ("forall x:int | x in domain @ x > 0", {"domain": []}, {"value": True}),
    ("exists x:int | x in domain @ x > 0", {"domain": []}, {"value": False}),
    ("exists1 x:int | x in domain @ x > 0", {"domain": [1, 2]}, {"value": False}),
    ("the x:int | x in domain @ x", {"domain": [7]}, {"value": 7}),
    ("the x:int | x in domain @ x", {"domain": []}, {"error": "ValueError"}),
    ("{x:int | x in domain /\\ x > 0 @ x + 1}", {"domain": [-1, 0, 1, 2]}, {"value": {"type": "set", "items": [2, 3]}}),
    ("transpose(matrix)", {}, {"value": [[1, 3], [2, 4]]}),
    ("inverse(matrix)", {}, {"value": [[-2.0, 1.0], [1.5, -0.5]]}),
    ("since(timer)", {}, {"value": 7.5}),
    ("sinceEntry(pkg::state)", {}, {"value": 3.0}),
])
def test_independent_expected_results(source, inputs, expected):
    actual = evaluate(compile_expression(source), inputs)
    if source == "inverse(matrix)":
        for row, expected_row in zip(actual["value"], expected["value"], strict=True):
            assert row == pytest.approx(expected_row)
    else:
        assert actual == expected
