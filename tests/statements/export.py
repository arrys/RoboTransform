"""Export observations from the sole rpclpy generator: python -m tests.statements.export --output DIR."""
import argparse
import csv
import json
from pathlib import Path

from tests.statements.cases import CASES
from tests.statements.native import observe_statement


def rows():
    for case in CASES:
        try:
            code, result = observe_statement(case.robochart, case.inputs.get('variables', {}),
                                             ports=case.inputs.get('ports', {}),
                                             operations=case.inputs.get('operations', []))
            status = 'pass'
        except ValueError as error:
            code, result, status = '', {'error': str(error)}, 'unsupported'
        yield {'id': case.id, 'robochart': case.robochart, 'backend': 'rpclpy', 'status': status,
               'python': code, 'inputs': case.inputs, 'python_output': result}


def export(output):
    records = list(rows())
    output.mkdir(parents=True, exist_ok=True)
    (output / 'cases.json').write_text(json.dumps(records, indent=2, sort_keys=True) + '\n', encoding='utf-8')
    with (output / 'cases.csv').open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(records[0]))
        writer.writeheader()
        for row in records:
            writer.writerow({key: json.dumps(value, sort_keys=True) if isinstance(value, dict) else value
                             for key, value in row.items()})
    return records


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    print(f'Exported {len(export(args.output))} rpclpy action observations to {args.output}')
