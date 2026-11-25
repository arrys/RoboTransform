import pytest

from robotransform.expressions import evaluate_expression
from robotransform.robochart.behavior import BehaviorRenderer
from robotransform.robochart.parser import parse_robochart


@pytest.mark.parametrize('type_name, source, expected', [
    ('Skills', 'Skills::PROXIMITY', 2),
    ('Seq(Skills)', '< Skills :: PROXIMITY >', [2]),
    ('Set(Skills)', '{ Skills::MOVE, Skills::PROXIMITY }', {1, 2}),
])
def test_qualified_enum_references_in_full_models(type_name, source, expected):
    model = parse_robochart(
        'package P enumeration Skills { MOVE PROXIMITY } '
        'stm S { var selected: ' + type_name + ' = ' + source + ' state Ready {} }')
    expression = model.machines[0].variables[0].initial
    rendered = BehaviorRenderer().expression_to_aadl(expression)
    assert evaluate_expression(rendered, {'Skills__MOVE': 1, 'Skills__PROXIMITY': 2}) == expected
