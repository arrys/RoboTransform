"""Rule-by-rule translation audit of docs/static/models/robochart.xtext.

These are syntax/translation witnesses, not a proof of model-level semantics.
"""
import ast
from pathlib import Path

import pytest

from robotransform.expressions import compile_expression, evaluate_expression, parse_expression

RULE_CASES = {
    'Expression': ['forall x:int @ true', 'exists x:int @ true', 'exists1 x:int @ true'],
    'LambdaExp': ['lambda x:int @ x', 'lambda x:int | x > 0 @ x'],
    'Iff': ['true iff false'],
    'Implies': ['true => false'],
    'Or': [r'true \/ false'],
    'And': [r'true /\ false'],
    'Not': ['not true'],
    'Comp': ['a == b', 'a != b', 'a > b', 'a >= b', 'a < b', 'a <= b', 'a in b'],
    'DefiniteDescription': ['the x:int @ x', 'the x:int | x > 0 @ x'],
    'Declaration': ['let x == 1, y == 2 @ x + y'],
    'LetExpression': ['let x == 1 @ x'],
    'IfExpression': ['if true then 1 else 2 end'],
    'TypedExpression': ['x as int', 'x is int'],
    'PlusMinus': ['a + b', 'a - b'],
    'MultDivMod': ['a * b', 'a / b', 'a % b'],
    'CatExp': ['a cat b', 'a ^ b'],
    'Neg': ['-a'],
    'Selection': ['a.b'],
    'ArrayExp': ['a[1]', 'a[1,2]'],
    'CallExp': ['f()', 'f(1,2)'],
    'RecordExp': ['R(| x = 1 |)'],
    'FieldDefinition': ['R(| x = 1, y = 2 |)'],
    'Atomic': ['result', 'to', 'from', '1', '1.5', '"hello"', 'true', 'false',
               'Color::red', '<>', '<1,2>', '{}', '{1,2}', '{1 to 3}',
               '{x:int}', '{x:int | x > 0}', '{x:int @ x}', '{x:int | x > 0 @ x}',
               '(| |)', '(|1,2|)'],
    'Row': ['[|1,2|]'],
    'VectorOrMatrixExp': ['[|1,2;3,4|]', 'inverse(a)', 'transpose(a)'],
    'RefExp': ['value'],
    'StateClockExp': ['sinceEntry(pkg::state)'],
    'ClockExp': ['since(timer)'],
    'RangeAndParExp': ['[1,2]', '[1,2)', '(1,2]', '(1,2)', '(1)'],
}

TYPE_FORMS = ['int', 'pkg::T', 'Set(int)', 'Seq(int)', '?T', '(int)',
              'int*boolean', 'int -> boolean', 'int <-> boolean',
              'vector(real,3)', 'matrix(real,2,3)',
              'Seq(Set(pkg::T))', '(int -> boolean) -> Seq(int)']


@pytest.mark.parametrize('rule,source', [(rule, source) for rule, cases in RULE_CASES.items() for source in cases])
def test_original_expression_rule_translates(rule, source):
    grammar = (Path(__file__).parents[1] / 'docs/static/models/robochart.xtext').read_text()
    assert rule + ':' in grammar or rule + ' returns ' in grammar
    code = compile_expression(source)
    compile(code, '<grammar witness>', 'eval')


@pytest.mark.parametrize('type_name', TYPE_FORMS)
def test_original_type_forms_preserved(type_name):
    source = f'forall x:{type_name} @ true'
    parsed = parse_expression(source)
    assert parsed.variables[0].type.name == type_name
    assert repr(type_name) in compile_expression(source)
    for operator in ('is', 'as'):
        code = compile_expression(f'x {operator} {type_name}')
        compile(code, '<typed expression>', 'eval')
        if type_name not in {'int', 'pkg::T'}:
            assert repr(type_name) in code


def test_compound_type_resolution_uses_exact_declared_type():
    seen = []

    def resolve(name):
        seen.append(name)
        return list

    assert evaluate_expression('x is Seq(int)', {'x': [1], 'robo_type': resolve})
    assert seen == ['Seq(int)']


@pytest.mark.parametrize('source,expected', [
    ('x is int and true', True),
    ('x is int == true', True),
    ('1 + /* a comment */ 2 // trailing comment', 3),
    ('(lambda class:int @ class + 1)(2)', 3),
    ('let class == 2 @ class + 1', 3),
    ('forall class:int | class in {1,2} @ class > 0', True),
    ('(lambda ^from:int @ ^from + 1)(2)', 3),
    ('R(| class = 3 |).class', 3),
])
def test_grammar_compositions_preserve_meaning(source, expected):
    from types import SimpleNamespace

    assert evaluate_expression(source, {'x': 1, 'R': SimpleNamespace}) == expected


def test_python_keyword_binding_does_not_capture_existing_names():
    source = '(lambda _bound_class:int @ (lambda class:int @ class + _bound_class)(2))(3)'
    assert evaluate_expression(source) == 5
    ast.parse(compile_expression(source), mode='eval')


def test_unclosed_type_is_rejected():
    with pytest.raises(ValueError, match='Unclosed type'):
        parse_expression('forall x:Set(int @ true')
