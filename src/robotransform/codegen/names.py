"""Naming rules shared by native node and data generation."""
import keyword
import re
import sys


def _python_identifier(value: str) -> str:
    clean = re.sub(r"\W", "_", str(value))
    if not clean or clean[0].isdigit():
        clean = f"_{clean}"
    if keyword.iskeyword(clean):
        clean += "_"
    return clean


def _module_name(package_name: str) -> str:
    name = _python_identifier(package_name).lower()
    return "robo_" + name if name in sys.stdlib_module_names or name in {'rpclpy', 'redis'} else name


def _frame(package, classifier, field, kind="Port"):
    return _python_identifier(f"{kind}_{package.name}_{classifier}_{field}")


def _validate_identifiers(names, context):
    seen = {}
    for name in names:
        identifier = _python_identifier(name)
        if identifier in seen:
            raise ValueError(f"rpclpy: Python identifier collision in {context}: "
                             f"{seen[identifier]!r} and {name!r} become {identifier!r}.")
        seen[identifier] = name
