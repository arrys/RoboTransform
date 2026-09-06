"""Public API; stages are loaded independently on demand."""

from importlib import import_module

_EXPORTS = {
    'write_generated_files': 'robotransform.output',
    'AADLModelError': 'robotransform.aadl_io',
    'dumps_aadl': 'robotransform.aadl_io',
    'loads_aadl': 'robotransform.aadl_io',
    'load_aadl': 'robotransform.aadl_io',
    'ExtractedExpression': 'robotransform.extraction',
    'ExtractedFunction': 'robotransform.extraction',
    'MapleKStore': 'robotransform.utils',
    'MissingImportError': 'robotransform.utils',
    'PythonCodegenOptions': 'robotransform.aadl_to_python',
    'RoboChartExtraction': 'robotransform.extraction',
    'SourceReference': 'robotransform.extraction',
    'Store': 'robotransform.utils',
    'action_to_python_ast': 'robotransform.expressions',
    'action_to_python_source': 'robotransform.expressions',
    'expression_to_python_ast': 'robotransform.expressions',
    'expression_to_python_source': 'robotransform.expressions',
    'extract_robochart': 'robotransform.extraction',
    'find_missing_imports': 'robotransform.utils',
    'generate_aadl': 'robotransform.robochart_to_aadl',
    'generate_aadl_bundle': 'robotransform.robochart_to_aadl',
    'generate_aadl_files': 'robotransform.robochart_to_aadl',
    'generate_aadl_model': 'robotransform.robochart_to_aadl',
    'generate_aadl_trace_files': 'robotransform.robochart_to_aadl',
    'generate_logical_aadl': 'robotransform.robochart_to_aadl',
    'generate_messages_aadl': 'robotransform.robochart_to_aadl',
    'generate_python': 'robotransform.pipeline',
    'generate_python_from_aadl': 'robotransform.aadl_to_python',
    'parse_action': 'robotransform.expressions',
    'parse_expression': 'robotransform.expressions',
    'parse_robochart': 'robotransform.utils',
    'write_output': 'robotransform.utils',
}

__all__ = tuple(_EXPORTS)


def __getattr__(name):
    if name not in _EXPORTS:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    value = getattr(import_module(_EXPORTS[name]), name)
    globals()[name] = value
    return value
