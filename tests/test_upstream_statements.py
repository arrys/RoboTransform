"""Replay upstream scalar/sequence observations through the real translator."""
import csv
import json
from pathlib import Path

import pytest

from robotransform.runtime import components

from .action_fixtures import run_action
from .export_actions import compile_statement


with (Path(__file__).parent / 'data' / 'statement_cases.csv').open(newline='', encoding='utf-8') as stream:
    CASES = [row for row in csv.DictReader(stream)
             if row['feature'] in {
                 'assignment', 'sequence', 'conditional', 'conditional_threshold',
                 'boolean_sequence', 'bounded_scan', 'sequence_index',
                 'sequence_concat', 'nested_sequence_read', 'sequence_size',
             }]


@pytest.mark.parametrize('case', CASES, ids=lambda case: case['id'])
def test_upstream_statement_observation(case):
    source = case['robochart']
    if case['iteration']:
        iteration = json.loads(case['iteration'])
        index = iteration['index']
        source = '; '.join(
            f"{index} = {step}; " + source.replace('{{index}}', index)
            for step in range(1, iteration['count'] + 1)
        ) or 'skip'
    result = run_action(compile_statement(source), {'variables': json.loads(case['inputs'])}, components)
    assert result['error'] is None
    state = {name: result['variables'][name] for name in json.loads(case['observe'])}
    expected = json.loads(case['python_output'])['state']
    # Deliberately wrong observations are negative controls, not translator bugs.
    assert (state == expected) == (case['expected_status'] == 'pass')
