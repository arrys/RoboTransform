"""Parse statements through the frontend used by native rpclpy generation."""
import pytest
from textx.exceptions import TextXSyntaxError

from tests.statements.native import statement_actions


@pytest.mark.parametrize('source, expected', [
    ('adaptationCompleted', ['Send']),
    ('awaitingAdaptation = false', ['Assignment']),
    ('processedData ! outputData; dataToSend = false', ['Send', 'Assignment']),
    ('get_directions; directions?directions_var; spinConfig!directions_var', ['Send', 'Receive', 'Send']),
    ('modelScore[model] = modelScore[model] + 1', ['Assignment']),
    ('if dataToSend then processedData ! outputData; dataToSend = false else skip end', ['If']),
    ('switchModel(newModel_var)', ['CallOperation']),
    ('wait(2); #timer', ['Wait', 'ResetClock']),
])
def test_statements_lower_to_structured_actions(source, expected):
    assert [type(action).__name__ for action in statement_actions(source)] == expected


@pytest.mark.parametrize('source', ['if ready then end', '1'])
def test_invalid_statements_are_rejected_by_the_model_parser(source):
    with pytest.raises(TextXSyntaxError):
        statement_actions(source)
