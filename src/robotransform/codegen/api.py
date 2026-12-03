"""Public Python-generation API; accepts only the portable AADL model."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from robotransform.aadl.io import load_aadl, load_aadl_bundle
from robotransform.aadl.model import AADLPackage
from robotransform.codegen.generator import generate
from robotransform.codegen.names import _module_name
from robotransform.codegen.validation import validate_python_bundle


@dataclass(frozen=True)
class PythonCodegenOptions:
    operation_placeholders: bool = False
    message_channels: bool = False
    fully_generated: bool = False

    def __post_init__(self):
        if self.fully_generated and self.operation_placeholders:
            raise ValueError("rpclpy: fully generated mode cannot use operation placeholders.")


def generate_python_from_aadl(
    aadl_input: AADLPackage | Iterable[AADLPackage] | Path | str,
    options: PythonCodegenOptions | None = None,
) -> dict[str, str]:
    sources = None
    if isinstance(aadl_input, (Path, str)):
        path = Path(aadl_input)
        if path.is_dir():
            packages, sources = load_aadl_bundle(path)
        else:
            packages = load_aadl(path)
    else:
        packages = [aadl_input] if isinstance(aadl_input, AADLPackage) else list(aadl_input)
    if not all(isinstance(package, AADLPackage) for package in packages):
        raise TypeError("Python generation accepts only an AADL model, an exported AADL directory, or a model.aadl.json path.")
    names = [_module_name(package.name) for package in packages]
    if len(set(names)) != len(names):
        raise ValueError("AADL package names collide in generated Python modules.")
    output = generate(packages, options or PythonCodegenOptions(), aadl_sources=sources)
    validate_python_bundle(output)
    return output
