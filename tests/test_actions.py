import ast

import pytest

from robotransform.expressions import (
    ActionSyntaxError,
    action_to_python_ast,
    action_to_python_source,
    parse_action,
)


@pytest.mark.parametrize(
    ("source", "python_source"),
    [
        ("adaptationCompleted", "robo_send(adaptationCompleted)"),
        ("awaitingAdaptation = false", "robo_assign('awaitingAdaptation', False)"),
        (
            "processedData ! outputData; dataToSend = false",
            "robo_seq([robo_send(processedData, outputData), robo_assign('dataToSend', False)])",
        ),
        (
            "get_directions; directions?directions_var; spinConfig!directions_var",
            "robo_seq([robo_send(get_directions), robo_receive(directions, directions_var), robo_send(spinConfig, directions_var)])",
        ),
        (
            "modelScore[model] = modelScore[model] + 1",
            "robo_assign('modelScore[model]', modelScore[model] + 1)",
        ),
        (
            "if dataToSend then processedData ! outputData; dataToSend = false else skip end",
            "robo_if(dataToSend, lambda: robo_seq([robo_send(processedData, outputData), robo_assign('dataToSend', False)]), lambda: robo_skip())",
        ),
        ("switchModel(newModel_var)", "switchModel(newModel_var)"),
    ],
)
def test_action_to_python_source(source, python_source):
    assert action_to_python_source(source) == python_source


def test_action_to_python_ast_returns_python_expression():
    python_ast = action_to_python_ast("processedData ! outputData; dataToSend = false")

    assert isinstance(python_ast, ast.Expression)
    compile(python_ast, "<action>", "eval")


def test_parse_action_rejects_invalid_statement():
    with pytest.raises(ActionSyntaxError):
        parse_action("if ready then end")
