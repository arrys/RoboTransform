"""Independent effect assertions and portable production-runtime replay."""
import ast
import json
import shutil
import subprocess
import sys

import pytest

from robotransform.aadl import Assignment, Sequence, Wait
from robotransform.aadl_to_python import _action_literal, compile_action_function
from robotransform.plain_actions import compile_plain_action_function
from robotransform.runtime import components

from .action_cases import CASES
from .action_fixtures import run_action, run_plain_action
from .export_actions import compile_statement, export, statement_actions


@pytest.mark.parametrize('case', CASES, ids=lambda case: case.id)
def test_statement_effects(case):
    assert run_action(compile_statement(case.robochart), case.inputs, components) == {
        'variables': case.variables, 'ports': case.ports, 'calls': case.calls,
        'time': case.time, 'resets': case.resets, 'error': case.error,
    }


@pytest.mark.parametrize('case', CASES, ids=lambda case: case.id)
def test_plain_statement_effects(case):
    code = compile_plain_action_function(statement_actions(case.robochart))
    assert not any(isinstance(node, (ast.Import, ast.ImportFrom)) for node in ast.walk(ast.parse(code)))
    assert run_plain_action(code, case.inputs) == {
        'variables': case.variables, 'ports': case.ports, 'calls': case.calls,
        'time': case.time, 'resets': case.resets, 'error': case.error,
    }
    assert run_plain_action(code, case.inputs) == run_action(compile_statement(case.robochart), case.inputs, components)


@pytest.mark.parametrize('case', CASES, ids=lambda case: case.id)
def test_compiled_function_matches_deployment_actions(case):
    code = compile_statement(case.robochart)
    tree = ast.parse(code)
    assert isinstance(tree.body[0], ast.FunctionDef)
    assert 'ActionSpec' not in code
    assert '_apply_action' not in code
    actions = ', '.join(_action_literal(action) for action in statement_actions(case.robochart))
    reference = (
        'def execute(_ctx):\n'
        '    from robotransform.runtime.components import ActionSpec\n'
        f'    _ctx._apply_actions([{actions}])\n'
    )
    assert run_action(code, case.inputs, components) == run_action(reference, case.inputs, components)


def test_nested_deadlines_keep_distinct_start_times():
    code = compile_action_function([
        Sequence(actions=[Wait('1'), Wait('2', deadline='2')], deadline='2'),
    ])
    result = run_action(code, {}, components)
    assert result['time'] == 3
    assert result['error'] == 'TimeoutError'


def test_empty_function_is_executable():
    assert run_action(compile_action_function([]), {}, components)['error'] is None


@pytest.mark.parametrize('name', ['class', 'bad-name', ''])
def test_invalid_function_names(name):
    with pytest.raises(ValueError, match='Invalid action function name'):
        compile_action_function([], name)


def test_portable_replay_and_mismatch_detection(tmp_path):
    records = export(tmp_path)
    for row in records:
        assert (tmp_path / 'actions' / f"{row['id']}.py").read_text(encoding='utf-8') == row['python']
        assert (tmp_path / 'actions_plain' / f"{row['id']}.py").read_text(encoding='utf-8') == row['python_plain']
    command = [sys.executable, '-I', str(tmp_path / 'run_cases.py')]
    result = subprocess.run(command, cwd=tmp_path, capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr
    assert f'Matched {len(CASES)} action cases.' in result.stdout
    records[0]['python_output']['time'] = 999
    (tmp_path / 'cases.json').write_text(json.dumps(records), encoding='utf-8')
    result = subprocess.run(command, cwd=tmp_path, capture_output=True, text=True)
    assert result.returncode == 1
    assert 'skip' in result.stdout


def test_plain_replay_without_runtime(tmp_path):
    export(tmp_path)
    shutil.rmtree(tmp_path / 'runtime')
    result = subprocess.run([sys.executable, '-I', str(tmp_path / 'run_cases.py'), '--plain-only'],
                            cwd=tmp_path, capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize('source, inputs', [
    ('x = if false then items[0] else 7 end', {'variables': {'x': 0, 'items': [1]}}),
    (r'x = false /\ items[0] > 0', {'variables': {'x': True, 'items': [1]}}),
    (r'x = true \/ items[0] > 0', {'variables': {'x': False, 'items': [1]}}),
    ('items[3] = 1', {'variables': {'items': [1, 2]}}),
    ('matrix[2, 1] = matrix[1, 2]', {'variables': {'matrix': [[1, 2], [3, 4]]}}),
    ('input?x', {'variables': {'x': 1}, 'ports': {'input': []}}),
    ('(wait(1); wait(2) <{2}) <{2}', {}),
])
def test_plain_edge_cases_match_runtime(source, inputs):
    plain = compile_plain_action_function(statement_actions(source))
    assert run_plain_action(plain, inputs) == run_action(compile_statement(source), inputs, components)


def test_plain_unsupported_expression_fails_compilation():
    with pytest.raises(ValueError, match='Unsupported expression'):
        compile_plain_action_function([Assignment('x', 'forall n:int @ true')])
