"""Run from the repository root: python -m tests.export_expressions --output DIR."""

import argparse
import csv
import json
from pathlib import Path

from robotransform.expressions import compile_expression
from robotransform.output import write_generated_files
from robotransform.runtime_codegen import runtime_files

from .expression_cases import PRODUCTION_CASES
from .expression_support import evaluate


def rows():
    for case in PRODUCTION_CASES:
        try:
            translated = compile_expression(case.robochart)
            rejection = None
        except (ValueError, TypeError) as error:
            translated = None
            rejection = {"error": type(error).__name__, "phase": "compile"}
        for index, inputs in enumerate(case.inputs):
            yield {
                "id": f"{case.id}/{index:03d}", "feature": case.id,
                "robochart": case.robochart, "python": translated,
                "inputs": inputs,
                "python_output": rejection if rejection is not None else evaluate(translated, inputs),
            }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    records = list(rows())
    (args.output / "cases.json").write_text(json.dumps(records, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    with (args.output / "cases.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(records[0]))
        writer.writeheader()
        for row in records:
            writer.writerow({k: json.dumps(v, sort_keys=True) if isinstance(v, (dict, list)) else v for k, v in row.items()})
    support = Path(__file__).parent
    files = runtime_files()
    files['run_cases.py'] = (support / 'run_expression_cases.py').read_text(encoding='utf-8')
    files['expression_fixtures.py'] = (support / 'expression_fixtures.py').read_text(encoding='utf-8')
    write_generated_files(args.output, files)
    print(f"Exported {len(records)} input/output rows for {len(PRODUCTION_CASES)} expressions to {args.output}")


if __name__ == "__main__":
    main()
