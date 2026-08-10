#!/usr/bin/env python3

import argparse
from pathlib import Path

import arklog

from robotransform.codegen import PythonCodegenOptions
from robotransform.convert import generate_aadl, generate_python
from robotransform.utils import MissingImportError


def _write_python(output: Path, files: dict[str, str]) -> None:
    output.mkdir(parents=True, exist_ok=True)
    for filename, source in files.items():
        (output / filename).write_text(source, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="RoboTransform CLI.")
    parser.add_argument(
        "path",
        type=Path,
        help="Path to an RCT file.",
    )
    parser.add_argument("--python", action="store_true", help="Generate Python files.")
    parser.add_argument(
        "--operation-placeholders",
        action="store_true",
        help="Generate editable placeholder regions for operation implementations.",
    )
    parser.add_argument("--output", type=Path, help="Directory for generated Python files.")
    parser.add_argument(
        "--strict-imports",
        action="store_true",
        help="Stop if a RoboChart import does not exist.",
    )
    args = parser.parse_args()

    if not args.path.exists():
        parser.error(f"The input path does not exist: {args.path.resolve()}.")
    if args.output and not args.python:
        parser.error("The --output option requires --python.")
    if args.operation_placeholders and not args.python:
        parser.error("The --operation-placeholders option requires --python.")
    try:
        if args.python:
            files = generate_python(
                args.path,
                strict_imports=args.strict_imports,
                options=PythonCodegenOptions(operation_placeholders=args.operation_placeholders),
            )
            if args.output:
                _write_python(args.output, files)
            else:
                for filename, source in files.items():
                    print(f"# File: {filename}\n{source}")
            return
        messages, logical = generate_aadl(args.path, strict_imports=args.strict_imports)
        arklog.info(messages)
        arklog.info(logical)
    except MissingImportError as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
