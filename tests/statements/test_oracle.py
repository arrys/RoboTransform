"""Independent effects for the expanded statement oracle campaign."""
import csv
import json

import pytest

from tests.statements.export_oracle import export
from tests.statements.native import observe_oracle as observe
from tests.statements.oracle_cases import CASES


@pytest.mark.parametrize('case', CASES, ids=lambda case: case.id)
def test_statement_observation(case):
    _, output = observe(case)
    assert output == {'state': case.expected, 'events': case.expected_events}


def test_statement_export_records_real_translator_outputs(tmp_path):
    records = export(tmp_path)
    with (tmp_path / 'statement_cases.csv').open(newline='', encoding='utf-8') as stream:
        exported = list(csv.DictReader(stream))
    assert len(exported) == len(CASES) == len(records)
    assert len({row['id'] for row in exported}) == len(records)
    for case, row in zip(CASES, exported, strict=True):
        code, observation = observe(case)
        assert row['python'] == code
        assert json.loads(row['python_output']) == observation
    # Read only the reports for the backend under test.
    assert all('class Harness(Node):' in row['python'] for row in exported)
