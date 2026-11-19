"""RoboChart → AADL → Python."""

from importlib import import_module

_RPIO_EXPORTS = {
    "MapleKStore": ".frontend.parser",
    "PythonCodegenOptions": ".codegen.api",
    "generate_logical_aadl": ".frontend.convert",
    "generate_messages_aadl": ".frontend.convert",
    "generate_python": ".pipeline",
    "write_output": ".output",
}
__all__ = tuple(_RPIO_EXPORTS)


def __getattr__(name: str):
    if name not in _RPIO_EXPORTS:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    value = getattr(import_module(_RPIO_EXPORTS[name], __name__), name)
    globals()[name] = value
    return value
