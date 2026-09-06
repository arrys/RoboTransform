from unittest.mock import patch

import pytest

from robotransform.aadl import Assignment
from robotransform.expressions import compile_expression, evaluate_expression
from robotransform.runtime_codegen import render_runtime
from tests.compiled_runtime import compiled_action


@pytest.fixture(scope='module')
def runtime():
    namespace = {}
    exec(render_runtime(), namespace)
    return namespace

def test_clocks(runtime):
    with pytest.raises(ValueError, match='negative'):
        runtime['VirtualClock']().advance(-1)
    clock = runtime['MonotonicClock']()
    with patch('time.monotonic', return_value=12.5), patch('time.sleep') as sleep:
        assert clock.now() == 12.5
        clock.sleep(0.25)
        sleep.assert_called_once_with(0.25)

def test_deployment_executes_without_parser(runtime):
    source = render_runtime()
    for removed in ('import ast', '_ExpressionEvaluator', 'eval(', 'tokenize_expression'):
        assert removed not in source
    action = compiled_action(runtime, text='misleading display text', kind='assignment',
                             operation=Assignment('values[2]', 'values[1] + 3'))
    machine = runtime['ThreadStateMachine'](None, [])
    machine.values = [4, 0]
    with patch('ast.parse', side_effect=AssertionError('runtime parsed an expression')):
        machine._apply_action(action)
    assert machine.values == [4, 7]

@pytest.mark.parametrize('text', ['{x:int | true}', 'forall x:int | true @ x', 'the x:int | true @ x'])
def test_compiler_requires_finite_domains(text):
    with pytest.raises(ValueError, match='finite domain'):
        compile_expression(text)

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

def test_assignment_to_indexed_attribute(runtime):
    machine = runtime['ThreadStateMachine'](None, [])
    machine.values = [type('Item', (), {'value': 0})()]
    action = compiled_action(runtime, text='', kind='assignment',
                             operation=Assignment('values[1].value', '9'))
    machine._apply_action(action)
    assert machine.values[0].value == 9

def test_helper_edges(runtime):
    for name in ('_head', '_last'):
        with pytest.raises(IndexError, match='empty'):
            runtime[name]([])
    nested = [[0, 1], [2, 3]]
    runtime['_set_item'](nested, (2, 1), 9)
    assert nested == [[0, 1], [9, 3]]
    assert runtime['_transpose']([]) == []
