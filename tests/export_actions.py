"""Export production Actions/Statements: python -m tests.export_actions --output DIR."""
import argparse
import csv
import json
from pathlib import Path

from robotransform.aadl_behavior import BehaviorRenderer
from robotransform.aadl_to_python import compile_action_function
from robotransform.output import write_generated_files
from robotransform.plain_actions import compile_plain_action_function
from robotransform.runtime import components
from robotransform.runtime_codegen import runtime_files
from robotransform.utils import parse_robochart

from .action_cases import CASES
from .action_fixtures import run_action, run_plain_action


def statement_actions(source):
    model = parse_robochart(
        'package ActionHarness stm Harness { state Ready {} state Done {} '
        'transition t { from Ready to Done action ' + source + ' } }'
    )
    return BehaviorRenderer().statement_to_actions(model.machines[0].transitions[0].action)


def compile_statement(source):
    return compile_action_function(statement_actions(source))


def rows():
    for case in CASES:
        code = compile_statement(case.robochart)
        plain_code = compile_plain_action_function(statement_actions(case.robochart))
        yield {'id': case.id, 'robochart': case.robochart, 'python': code,
               'inputs': case.inputs, 'python_output': run_action(code, case.inputs, components),
               'python_plain': plain_code, 'python_plain_output': run_plain_action(plain_code, case.inputs)}


def export(output):
    records = list(rows())
    output.mkdir(parents=True, exist_ok=True)
    (output / 'cases.json').write_text(json.dumps(records, indent=2, sort_keys=True) + '\n', encoding='utf-8')
    with (output / 'cases.csv').open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(records[0]))
        writer.writeheader()
        for row in records:
            writer.writerow({k: json.dumps(v, sort_keys=True) if isinstance(v, dict) else v for k, v in row.items()})
    support = Path(__file__).parent
    files = runtime_files()
    for row in records:
        files[f"actions/{row['id']}.py"] = row['python']
        files[f"actions_plain/{row['id']}.py"] = row['python_plain']
    files['action_fixtures.py'] = (support / 'action_fixtures.py').read_text(encoding='utf-8')
    files['run_cases.py'] = (support / 'run_action_cases.py').read_text(encoding='utf-8')
    write_generated_files(output, files)
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    print(f'Exported {len(export(args.output))} action cases to {args.output}')


if __name__ == '__main__':
    main()
