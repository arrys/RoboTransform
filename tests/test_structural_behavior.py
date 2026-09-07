import json
from dataclasses import replace

import pytest

import robotransform
from robotransform.aadl import (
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
from robotransform.aadl_io import AADLModelError, dumps_aadl, loads_aadl
from robotransform.aadl_to_python import _action_key
from robotransform.robochart_to_aadl import generate_aadl_model
from tests.compiled_runtime import compiled_action, compiled_guard, compiled_transition, runtime_namespace


@pytest.fixture
def runtime():
    namespace = {}
    namespace.update(runtime_namespace())
    return namespace


def test_root_package_has_no_dynamic_exports():
    assert not hasattr(robotransform, '__getattr__')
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


def test_dispatch_gates_entire_boolean_condition(runtime):
    transition = compiled_transition(runtime, 'Idle', 'Done', guard=compiled_guard(
        runtime, ConditionGuard('ready or fallback', ['start']),
    ))
    machine = runtime['ThreadStateMachine']('Idle', [transition])
    machine.ready, machine.fallback = False, True
    machine.start = runtime['EventPort']('start')
    assert machine.enabled() == []
    machine.start.send()
    assert machine.enabled() == [transition]
    machine.step(transition)
    assert machine.start.queue == []


def test_else_guard_requires_its_dispatch_event(runtime):
    ordinary = compiled_transition(runtime, 'Idle', 'Active', guard=compiled_guard(runtime, ConditionGuard('ready')))
    fallback = compiled_transition(runtime, 'Idle', 'Stopped', guard=compiled_guard(runtime, ElseGuard(['cancel'])))
    machine = runtime['ThreadStateMachine']('Idle', [ordinary, fallback])
    machine.cancel = runtime['EventPort']('cancel')
    machine.ready = False
    assert machine.enabled() == []
    machine.cancel.send()
    assert machine.enabled() == [fallback]
    machine.ready = True
    assert machine.enabled() == [ordinary]
    machine.ready = False
    machine.step(fallback)
    assert machine.cancel.queue == []


def test_repeated_source_actions_are_not_deduplicated(runtime):
    model = generate_aadl_model('''package Counter
stm Counter {
  var count: int = 0
  initial i
  state Idle {}
  state Done {}
  transition init { from i to Idle }
  transition increment { from Idle to Done action count = count + 1; count = count + 1 }
}''')
    model = loads_aadl(dumps_aadl(model))
    actions = model[0].public_implementations['Counter.impl'].behavior.transitions[0].actions
    assert len(actions) == 2
    machine = runtime['ThreadStateMachine']('Idle', [])
    machine.count = 0
    machine._apply_action(compiled_action(runtime, Sequence(actions)))
    assert machine.count == 2


def test_sequence_deadline_applies_to_total_duration(runtime):
    machine = runtime['ThreadStateMachine']('Idle', [], clock=runtime['VirtualClock']())
    with pytest.raises(TimeoutError):
        machine._apply_action(compiled_action(runtime, Sequence([Wait('2'), Wait('2')], deadline='3')))


def test_metadata_does_not_change_execution_or_action_identity(runtime):
    action = Assignment('count', 'count + 1')
    relabeled = replace(action, text='-- send unrelated!99;', source='unrelated source')
    assert _action_key(action) == _action_key(relabeled)
    assert _action_key(Skip()) != _action_key(Sequence())
    machine = runtime['ThreadStateMachine']('Idle', [])
    machine.count = 0
    machine._apply_action(compiled_action(runtime, relabeled))
    assert machine.count == 1
