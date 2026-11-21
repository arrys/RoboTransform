"""CLI for the two independently runnable transformation stages."""

import argparse
from pathlib import Path

from robotransform.codegen.api import PythonCodegenOptions, generate_python_from_aadl
from robotransform.output import write_generated_files


def _python_options(parser):
    parser.add_argument("--operation-placeholders", action="store_true",
                        help="Generate editable operation regions; preserve existing bodies on regeneration.")
    parser.add_argument("--message-channels", action="store_true",
                        help="Use the rpclpy message manager for model port traffic.")


def main() -> None:
    parser = argparse.ArgumentParser(description="RoboChart -> AADL model -> Python.")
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
    if not args.path.is_file():
        parser.error(f"The input path does not exist or is not a file: {args.path.resolve()}.")
    input_errors = (OSError, ValueError, TypeError)
    if args.stage != "to-python":
        from textx.exceptions import TextXError

        input_errors = (*input_errors, TextXError)
    try:
        if args.stage == "to-python":
            generated = generate_python_from_aadl(args.path, PythonCodegenOptions(
                operation_placeholders=args.operation_placeholders, message_channels=args.message_channels))
        else:
            from robotransform.frontend.convert import generate_aadl_bundle

            generated = generate_aadl_bundle(args.path, strict_imports=args.strict_imports)
        write_generated_files(args.output, generated)
    except input_errors as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
