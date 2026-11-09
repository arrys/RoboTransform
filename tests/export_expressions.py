"""Run from the repository root: python -m tests.export_expressions --output DIR."""

import argparse
import csv
import json
from importlib.resources import files as package_files
from pathlib import Path

from robotransform.expressions import compile_expression
from robotransform.output import write_generated_files

from .expression_cases import PRODUCTION_CASES
from .expression_support import evaluate


def rows():
    for case in PRODUCTION_CASES:
        translated = compile_expression(case.robochart)
        for index, inputs in enumerate(case.inputs):
            yield {
                "id": f"{case.id}/{index:03d}", "feature": case.id,
                "robochart": case.robochart, "python": translated,
                "inputs": inputs,
                "python_output": evaluate(translated, inputs),
            }


def comparison_rows(records):
    """The CSV handoff contains executable translations with comparison values."""
    return [row for row in records if row['python'] and 'value' in row['python_output']]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    records = list(rows())
    comparisons = comparison_rows(records)
    (args.output / "cases.json").write_text(json.dumps(records, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    with (args.output / "cases.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(records[0]))
        writer.writeheader()
        for row in comparisons:
            writer.writerow({k: json.dumps(v, sort_keys=True) if isinstance(v, (dict, list)) else v for k, v in row.items()})
    support = Path(__file__).parent
    files = {'expression_helpers.py': package_files('robotransform.expressions').joinpath('helpers.py').read_text(encoding='utf-8')}
    files['run_cases.py'] = (support / 'run_expression_cases.py').read_text(encoding='utf-8')
    files['expression_fixtures.py'] = (support / 'expression_fixtures.py').read_text(encoding='utf-8')
    write_generated_files(args.output, files)
    print(f"Exported {len(records)} input/output rows for {len(PRODUCTION_CASES)} expressions to {args.output}")
    print(f"CSV contains {len(comparisons)} successful comparison rows; omitted {len(records) - len(comparisons)} rows without values.")


if __name__ == "__main__":
    main()
