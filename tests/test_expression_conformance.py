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
def test_every_catalogue_expression_translates(case):
    baseline = Path(__file__).parent / 'data' / 'expression_conformance' / 'cases.json'
    exported = [row for row in json.loads(baseline.read_text(encoding='utf-8')) if row['feature'] == case.id]
    assert len(exported) == len(case.inputs)
    for row in exported:
        assert row['python'] == compile_expression(case.robochart)
        compile(row['python'], '<production expression>', 'eval')
        assert evaluate(row['python'], row['inputs']) == row['python_output']


@pytest.mark.parametrize(('source', 'inputs', 'expected'), [
    ('items[1]', {}, {'value': 0}),
    ('items[0]', {}, {'error': 'IndexError'}),
    ('matrix[2, 1]', {}, {'value': 3}),
    ('{3 to 1}', {}, {'value': {'type': 'set', 'items': []}}),
    ('from', {}, {'value': 5}),
    ('forall x:int | x in domain @ x > 0', {'domain': []}, {'value': True}),
    ('the x:int | x in domain @ x', {'domain': [7]}, {'value': 7}),
])
def test_production_profile_has_independent_expected_results(source, inputs, expected):
    assert evaluate(compile_expression(source), inputs) == expected


@pytest.mark.parametrize('start', [-3, 0, 2, 7])
@pytest.mark.parametrize('end', [-3, 0, 2, 7])
def test_set_range_matches_robochart_bounds(start, end):
    expected = {value for value in [-3, -2, -1, 0, 1, 2, 3, 4, 5, 6, 7]
                if start <= value <= end}
    assert evaluate_expression('{a to b}', {'a': start, 'b': end}) == expected


def test_public_source_translation_uses_production_indexing():
    assert expression_to_python_source('items[1]') == 'robo_get_item(items, 1)'
    assert evaluate_expression('items[1]', {'items': [10, 20]}) == 10
    assert "[('x', 'int')]" in expression_to_python_source('forall x:int @ true')


def test_export_matches_review_baseline():
    from .export_expressions import rows

    baseline = Path(__file__).parent / "data" / "expression_conformance" / "cases.json"
    assert list(rows()) == json.loads(baseline.read_text(encoding="utf-8"))


# Explicit semantic expectations, independent of the exporter and runtime.
# Columns correspond to [], [-2, -1], [0], [1], [-1, 0, 1, 2].
BOUNDED_EXPECTED = {
    'forall_False': [True, False, False, True, False],
    'forall_True': [True, True, True, True, False],
    'exists_False': [False, False, False, True, True],
    'exists_True': [False, False, False, True, True],
    'exists1_False': [False, False, False, True, True],
    'exists1_True': [False, False, False, True, True],
    'multiple_variables': [True, False, True, True, False],
    'the_False': [ValueError, ValueError, 0, 1, ValueError],
    'the_True': [ValueError, ValueError, ValueError, 1, ValueError],
    'comprehension_False_False': [[], [-1, -2], [0], [1], [-1, 0, 1, 2]],
    'comprehension_False_True': [[], [-1, 0], [1], [2], [0, 1, 2, 3]],
    'comprehension_True_False': [[], [], [], [1], [1, 2]],
    'comprehension_True_True': [[], [], [], [2], [2, 3]],
}


@pytest.mark.parametrize('case', [c for c in PRODUCTION_CASES if c.id.endswith('_bounded')],
                         ids=lambda c: c.id)
def test_bounded_quantifiers_have_independent_expected_results(case):
    expected_values = BOUNDED_EXPECTED[case.id.removesuffix('_bounded')]
    code = compile_expression(case.robochart)
    for inputs, value in zip(case.inputs, expected_values, strict=True):
        if value is ValueError:
            expected = {'error': 'ValueError'}
        elif isinstance(value, list):
            expected = {'value': {'type': 'set', 'items': value}}
        else:
            expected = {'value': value}
        assert evaluate(code, inputs) == expected


@pytest.mark.parametrize('case', [c for c in PRODUCTION_CASES if c.id in BOUNDED_EXPECTED],
                         ids=lambda c: c.id)
def test_declared_domains_match_independent_bounded_results(case):
    for inputs, value in zip(case.inputs, BOUNDED_EXPECTED[case.id], strict=True):
        expected = ({'error': 'ValueError'} if value is ValueError else
                    {'value': {'type': 'set', 'items': value}} if isinstance(value, list) else
                    {'value': value})
        assert evaluate(compile_expression(case.robochart), inputs) == expected


@pytest.mark.parametrize('source', [
    'forall x:pkg::T @ true',
    'exists x:Set(int) @ true',
    'exists1 x:vector(real,3) @ true',
    'the x:pkg::T @ x',
    '{x:pkg::T}',
    'lambda x:pkg::T @ x',
])
def test_translation_retains_declared_types_without_resolving_them(source):
    parsed = ex.parse_expression(source)
    translated = compile_expression(source)
    compile(translated, '<typed expression>', 'eval')
    assert repr(parsed.variables[0].type.name) in translated


def test_typed_domain_evaluation_and_lexical_scope():
    from robotransform.runtime.expressions import DomainEvaluationError

    code = compile_expression('forall x:int @ x > 0')
    assert "[('x', 'int')]" in code
    with pytest.raises(DomainEvaluationError, match="declared type 'int'"):
        evaluate_expression('forall x:int @ x > 0')
    assert evaluate_expression('forall b:boolean @ b or not b') is True
    assert evaluate_expression('exists x:int | x in {1,2} @ x == 1 or 1 / 0 > 0') is True
    assert evaluate_expression('forall x:int | x in {1,2} @ false and 1 / 0 > 0') is False
    assert evaluate_expression('{x:int, y:int | x in {1,2} and y in {x} @ (|x,y|)}') == {(1, 1), (2, 2)}
    assert evaluate_expression('forall x:int | x in {1,2} @ exists x:int | x in {3} @ x == 3') is True
    assert evaluate_expression('{x:int | x in values}', {'values': [True, 1, 2.5]}) == {1}
    function = evaluate_expression('lambda x:pkg::T @ x')
    assert function.declarations == (('x', 'pkg::T'),)
    assert function('value') == 'value'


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
