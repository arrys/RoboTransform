"""CLI for the two independently runnable transformation stages."""

import argparse
import sys
from pathlib import Path

from robotransform.aadl_to_python import PythonCodegenOptions, generate_python_from_aadl
from robotransform.output import write_generated_files


def _python_options(parser):
    parser.add_argument("--operation-placeholders", action="store_true",
                        help="Generate editable operation regions; preserve existing bodies on regeneration.")


def main() -> None:
    parser = argparse.ArgumentParser(description="RoboChart -> AADL model -> Python.")
    if len(sys.argv) > 1 and sys.argv[1] in {"to-aadl", "to-python", "--help", "-h"}:
        commands = parser.add_subparsers(dest="stage", required=True)
        frontend = commands.add_parser("to-aadl", help="Convert RoboChart into an independently usable AADL bundle.")
        frontend.add_argument("path", type=Path)
        frontend.add_argument("--output", type=Path, required=True)
        frontend.add_argument("--strict-imports", action="store_true")
        backend = commands.add_parser("to-python", help="Generate Python from model.aadl.json; no RoboChart source needed.")
        backend.add_argument("path", type=Path)
        backend.add_argument("--output", type=Path, required=True)
        _python_options(backend)
        args = parser.parse_args()
    else:
        parser.add_argument("path", type=Path, help="Path to a RoboChart .rct file.")
        parser.add_argument("--python", action="store_true", help="Run both stages and generate Python.")
        parser.add_argument("--output", type=Path)
        parser.add_argument("--strict-imports", action="store_true")
        _python_options(parser)
        args = parser.parse_args()
        args.stage = "pipeline" if args.python else "to-aadl"
        if args.operation_placeholders and not args.python:
            parser.error("The --operation-placeholders option requires --python.")
    if not args.path.is_file():
        parser.error(f"The input path does not exist or is not a file: {args.path.resolve()}.")
    input_errors = (OSError, ValueError, TypeError)
    if args.stage != "to-python":
        from textx.exceptions import TextXError

        input_errors = (*input_errors, TextXError)
    try:
        if args.stage == "to-python":
            generated = generate_python_from_aadl(args.path, PythonCodegenOptions(
                operation_placeholders=args.operation_placeholders))
        elif args.stage == "pipeline":
            from robotransform.pipeline import generate_python

            generated = generate_python(args.path, strict_imports=args.strict_imports,
                                        options=PythonCodegenOptions(operation_placeholders=args.operation_placeholders))
        else:
            from robotransform.robochart_to_aadl import generate_aadl_bundle

            generated = generate_aadl_bundle(args.path, strict_imports=args.strict_imports)
        if args.output:
            write_generated_files(args.output, generated)
        else:
            for filename, source in generated.items():
                print(f"# File: {filename}\n{source}")
    except input_errors as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
