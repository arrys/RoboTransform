"""Run from the repository root: python -m tests.export_expressions --output DIR."""

import argparse
import csv
import json
from pathlib import Path

from robotransform.expressions import expression_to_python_ast, expression_to_python_source

from .expression_cases import CASES
from .expression_support import evaluate


def rows():
    for case in CASES:
        translated = expression_to_python_source(case.robochart)
        for index, inputs in enumerate(case.inputs):
            yield {
                "id": f"{case.id}/{index:03d}", "feature": case.id,
                "robochart": case.robochart, "python": translated,
                "inputs": inputs, "python_output": evaluate(translated, inputs),
                "ast_output": evaluate(compile(expression_to_python_ast(case.robochart), "<case>", "eval"), inputs),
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
    print(f"Exported {len(records)} input/output rows for {len(CASES)} expressions to {args.output}")


if __name__ == "__main__":
    main()
