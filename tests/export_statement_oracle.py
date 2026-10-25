"""Export translator observations for RoboTool/FDR: python -m tests.export_statement_oracle --output DIR."""
import argparse
import csv
import json
from pathlib import Path

from .statement_oracle_cases import CASES
from .statement_oracle_support import observe


def rows():
    for case in CASES:
        code, output = observe(case)
        yield {
            'id': case.id, 'feature': case.id.split('/')[0], 'robochart': case.source,
            'python': code, 'inputs': case.inputs, 'types': case.types,
            'observe': list(case.inputs), 'python_output': output,
            'events': case.events, 'datatypes': case.datatypes, 'domains': case.domains,
            'expected_status': 'pass',
        }


def export(output):
    records = list(rows())
    output.mkdir(parents=True, exist_ok=True)
    (output / 'cases.csv').write_text('id,feature,robochart,inputs,python_output\n', encoding='utf-8')
    with (output / 'statement_cases.csv').open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(records[0]))
        writer.writeheader()
        for row in records:
            writer.writerow({key: json.dumps(value, sort_keys=True) if isinstance(value, (dict, list)) else value
                             for key, value in row.items()})
    return records


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    print(f'Exported {len(export(args.output))} statement observations to {args.output}')
