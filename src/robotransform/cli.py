"""CLI for the two independently runnable transformation stages."""

import argparse
from pathlib import Path

from robotransform.codegen.api import PythonCodegenOptions, generate_python_from_aadl
from robotransform.output import write_generated_files


def _python_options(parser):
    operations = parser.add_mutually_exclusive_group()
    operations.add_argument("--operation-placeholders", action="store_true",
                        help="Generate editable operation regions; preserve existing bodies on regeneration.")
    operations.add_argument("--fully-generated", action="store_true",
                            help="Compile model-defined operations and reject unresolved operations.")
    parser.add_argument("--message-channels", action="store_true",
                        help="Use the rpclpy message manager for model port traffic.")


def main() -> None:
    parser = argparse.ArgumentParser(description="RoboChart -> AADL model -> Python.")
    commands = parser.add_subparsers(dest="stage", required=True)
    to_aadl = commands.add_parser("to-aadl", help="Convert RoboChart into an independently usable AADL bundle.")
    to_aadl.add_argument("path", type=Path)
    to_aadl.add_argument("--output", type=Path, required=True)
    to_aadl.add_argument("--strict-imports", action="store_true")
    backend = commands.add_parser("to-python", help="Generate Python from an exported AADL directory or model.aadl.json.")
    backend.add_argument("path", type=Path)
    backend.add_argument("--output", type=Path, required=True)
    _python_options(backend)
    args = parser.parse_args()
    if not args.path.is_file() and not (args.stage == "to-python" and args.path.is_dir()):
        parser.error(f"The input path is not a supported file or directory: {args.path.resolve()}.")
    input_errors = (OSError, ValueError, TypeError)
    if args.stage != "to-python":
        from textx.exceptions import TextXError

        input_errors = (*input_errors, TextXError)
    try:
        if args.stage == "to-python":
            generated = generate_python_from_aadl(args.path, PythonCodegenOptions(
                operation_placeholders=args.operation_placeholders, message_channels=args.message_channels,
                fully_generated=args.fully_generated))
        else:
            from robotransform.robochart.convert import generate_aadl_bundle

            generated = generate_aadl_bundle(args.path, strict_imports=args.strict_imports)
        write_generated_files(args.output, generated)
    except input_errors as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
