"""Action expectations exercised through generated rpclpy nodes only."""
import pytest

from tests.statements.cases import CASES
from tests.statements.export import export
from tests.statements.native import observe_statement

SUPPORTED = [case for case in CASES if case.id not in {
    'navigation_receive_send', 'unbound_operation', 'missing_port', 'wait', 'negative_wait',
    'reset_clock', 'deadline_boundary', 'deadline_exceeded'}]


@pytest.mark.parametrize('case', SUPPORTED, ids=lambda case: case.id)
def test_native_action_effects(case):
    _, result = observe_statement(case.robochart, case.inputs.get('variables', {}),
                                  ports=case.inputs.get('ports', {}), operations=case.inputs.get('operations', []))
    assert result['state'] == case.variables
    assert result['calls'] == case.calls
    assert result['error'] == case.error
    for port, values in case.ports.items():
        assert result['ports'][port] == values


def test_export_identifies_native_unsupported_profiles(tmp_path):
    records = export(tmp_path)
    assert len(records) == len(CASES)
    assert all(row['backend'] == 'rpclpy' for row in records)
    assert next(row for row in records if row['id'] == 'wait')['status'] == 'unsupported'
    assert next(row for row in records if row['id'] == 'assignment')['status'] == 'pass'
    assert all('python_plain' not in row for row in records)


@pytest.mark.parametrize('target', ['numbers[indexes[1]]', 'numbers[numbersIndex]', 'numbers[1 + indexes[1] - 1]'])
def test_native_assignment_uses_structured_targets(target):
    _, result = observe_statement(f'{target} = 9', {
        'numbers': [1, 2], 'indexes': [2], 'numbersIndex': 2,
    })
    assert result['error'] is None
    assert result['state'] == {'numbers': [1, 9], 'indexes': [2], 'numbersIndex': 2}


def test_native_expression_respects_compiler_environment_name():
    _, result = observe_statement('answer = _env + 1', {'_env': 4, 'answer': 0})
    assert result['error'] is None
    assert result['state']['answer'] == 5
