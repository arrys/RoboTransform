"""Replay upstream scalar/sequence observations through the real translator."""

import csv
import json

import pytest

from tests.paths import FIXTURES
from tests.statements.native import observe_statement

with (FIXTURES / 'statements' / 'upstream.csv').open(newline='', encoding='utf-8') as stream:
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
    _, result = observe_statement(source, json.loads(case['inputs']))
    assert result['error'] is None
    state = {name: result['state'][name] for name in json.loads(case['observe'])}
    expected = json.loads(case['python_output'])['state']
    # Include a known wrong result to check that the comparison catches it.
    assert (state == expected) == (case['expected_status'] == 'pass')
