import pytest

from robotransform.expressions import compile_expression, evaluate_expression, helpers


@pytest.mark.parametrize('text', ['{x:int | true}', 'forall x:int | true @ x', 'the x:int | true @ x'])
def test_compiler_preserves_unbounded_declarations(text):
    translated = compile_expression(text)
    compile(translated, '<typed expression>', 'eval')
    assert "[('x', 'int')]" in translated

@pytest.mark.parametrize(('source', 'expected'), [
    ('false and (1 / 0 > 0)', False),
    ('true or (1 / 0 > 0)', True),
    ('"true and false"', 'true and false'),
    ('{}', set()),
    ('values[1]', 3),
    ('filter(values, {x:int | x > 3})', [5]),
    ('filter(lambda x:int @ x > 3, values)', [5]),
    ('forall x:int | x in {1,2} @ x > 0', True),
])
def test_native_expression_semantics(source, expected):
    assert evaluate_expression(source, {'values': [3, 5]}) == expected

def test_helper_edges():
    for function in (helpers._head, helpers._last):
        with pytest.raises(IndexError, match='empty'):
            function([])
    nested = [[0, 1], [2, 3]]
    helpers._set_item(nested, (2, 1), 9)
    assert nested == [[0, 1], [9, 3]]
    assert helpers._transpose([]) == []
