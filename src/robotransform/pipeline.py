"""Composition of the two transformations; neither stage depends on this module."""
from __future__ import annotations

from robotransform.aadl_to_python import PythonCodegenOptions, generate_python_from_aadl
from robotransform.robochart_to_aadl import RoboChartInput, generate_aadl_model


def generate_python(
    rc_input: RoboChartInput, *, strict_imports: bool = False,
    options: PythonCodegenOptions | None = None,
) -> dict[str, str]:
    model = generate_aadl_model(rc_input, strict_imports=strict_imports)
    return generate_python_from_aadl(model, options=options)
