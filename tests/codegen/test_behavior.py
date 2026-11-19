import json
from dataclasses import replace

import pytest

import robotransform
from robotransform.aadl.io import AADLModelError, dumps_aadl, loads_aadl
from robotransform.aadl.model import (
    AADLPackage,
    Assignment,
    BehaviorSpecification,
    BehaviorState,
    BehaviorTransition,
    CallOperation,
    ConditionGuard,
    ElseGuard,
    If,
    Receive,
    ResetClock,
    Send,
    Sequence,
    Skip,
    ThreadImplementation,
    Wait,
)
from robotransform.codegen.node import _action_key
from robotransform.frontend.convert import generate_aadl_model


def test_root_package_exposes_only_rpio_compatibility_api():
    assert set(robotransform.__all__) == {
        'MapleKStore', 'PythonCodegenOptions', 'generate_logical_aadl',
        'generate_messages_aadl', 'generate_python', 'write_output',
    }
    assert not hasattr(robotransform, 'generate_aadl_model')


def model_with_actions():
    actions = [
        Assignment('x', '1'), Send('out', 'x'), Receive('input', 'x'),
        CallOperation('record', ['x']), Wait('1'), ResetClock('timer'),
        If('ready', [Skip()], [Sequence([Assignment('x', '2')])]),
    ]
    package = AADLPackage('Example')
    package.public_implementations['Example.impl'] = ThreadImplementation(
        name='Example.impl', type_name='Example', behavior=BehaviorSpecification(
            states=[BehaviorState('Idle', initial=True), BehaviorState('Done')],
            transitions=[
                BehaviorTransition('Idle', 'Done', ConditionGuard('ready', ['start']), actions),
                BehaviorTransition('Idle', 'Done', ElseGuard(['cancel'])),
            ],
        ),
    )
    return package


def test_all_action_and_guard_variants_roundtrip():
    model = model_with_actions()
    assert loads_aadl(dumps_aadl([model])) == [model]


def test_previous_model_version_is_rejected():
    document = json.loads(dumps_aadl([model_with_actions()]))
    document['version'] = 2
    with pytest.raises(AADLModelError):
        loads_aadl(json.dumps(document))


def test_frontend_builds_else_guard_with_explicit_trigger():
    model = generate_aadl_model('''package Choice
stm Choice {
  event cancel
  initial i
  state Idle {}
  state Done {}
  transition init { from i to Idle }
  transition fallback { from Idle to Done trigger cancel condition else }
}''')
    guard = model[0].public_implementations['Choice.impl'].behavior.transitions[0].guard
    assert guard == ElseGuard(['cancel'])


@pytest.mark.parametrize('field', ['kind', 'operation', 'nested_actions'])
def test_old_action_wrapper_fields_are_rejected(field):
    document = json.loads(dumps_aadl([model_with_actions()]))
    action = document['packages'][0]['public_implementations']['Example.impl']['behavior']['transitions'][0]['actions'][0]
    action[field] = None
    with pytest.raises(AADLModelError, match='Invalid Assignment fields'):
        loads_aadl(json.dumps(document))


def test_else_guard_cannot_carry_an_expression():
    with pytest.raises(TypeError):
        ElseGuard(condition='ready')
    with pytest.raises(TypeError):
        Assignment('x', '1', then_actions=[Skip()])


def test_display_metadata_does_not_change_action_identity():
    action = Assignment('count', 'count + 1')
    relabeled = replace(action, text='-- send unrelated!99;', source='unrelated source')
    assert _action_key(action) == _action_key(relabeled)
    assert _action_key(Skip()) != _action_key(Sequence())
