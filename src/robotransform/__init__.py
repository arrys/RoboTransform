__all__ = (
    "Store",
    "MapleKStore",
    "generate_aadl",
    "generate_aadl_model",
    "generate_messages_aadl",
    "generate_logical_aadl",
    "generate_python_from_aadl",
    "parse_expression",
    "parse_action",
    "expression_to_python_ast",
    "action_to_python_ast",
    "expression_to_python_source",
    "action_to_python_source",
    "write_output",
)


def __getattr__(name: str):
    if name in {"Store", "MapleKStore", "write_output"}:
        from robotransform import utils

        return getattr(utils, name)
    if name in {"generate_aadl", "generate_aadl_model", "generate_messages_aadl", "generate_logical_aadl"}:
        from robotransform import convert

        return getattr(convert, name)
    if name in {"generate_python_from_aadl"}:
        from robotransform import codegen

        return getattr(codegen, name)
    if name in {
        "parse_expression",
        "parse_action",
        "expression_to_python_ast",
        "action_to_python_ast",
        "expression_to_python_source",
        "action_to_python_source",
    }:
        from robotransform import expressions

        return getattr(expressions, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
