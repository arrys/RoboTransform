"""Deployment tests; the opt-in integration test uses the actual RPIO library and Redis."""

import importlib
import os
import subprocess
import sys

import pytest

from robotransform.aadl.model import (
    AADLPackage,
    Assignment,
    BehaviorSpecification,
    BehaviorState,
    BehaviorTransition,
    BehaviorVariable,
    ComponentType,
    ConditionGuard,
    DataField,
    ElseGuard,
    If,
    Port,
    Receive,
    ResetClock,
    Send,
    ThreadImplementation,
    TypeReference,
    Wait,
)
from robotransform.codegen.api import PythonCodegenOptions, generate_python_from_aadl
from tests.codegen.models import example_model, implementation_selection_model, nested_model
from tests.codegen.support import check_native_exchange, inject, load_generated, stop, wait_until
from tests.paths import ROOT


def test_native_event_and_knowledge_exchange(tmp_path, monkeypatch):
    check_native_exchange(load_generated(tmp_path, monkeypatch))


@pytest.mark.parametrize('placement', ['root', 'threads', 'all'])
def test_private_implementations_preserve_native_behavior(tmp_path, monkeypatch, placement):
    model = example_model()
    expected = generate_python_from_aadl(model)
    for name, implementation in list(model.public_implementations.items()):
        if (placement == 'all' or (placement == 'root' and implementation.category == 'system')
                or (placement == 'threads' and implementation.category == 'thread')):
            model.private_implementations[name] = model.public_implementations.pop(name)
    assert generate_python_from_aadl(model) == expected
    check_native_exchange(load_generated(tmp_path, monkeypatch, model=model))


@pytest.mark.parametrize('placement', ['records', 'threads', 'both'])
def test_private_classifiers_preserve_local_native_behavior(tmp_path, monkeypatch, placement):
    model = example_model()
    expected = generate_python_from_aadl(model)
    for name, classifier in list(model.public_types.items()):
        if ((placement == 'both' and classifier.category in {'data', 'thread'})
                or (placement == 'records' and classifier.category == 'data')
                or (placement == 'threads' and classifier.category == 'thread')):
            model.private_types[name] = model.public_types.pop(name)
    assert generate_python_from_aadl(model) == expected
    check_native_exchange(load_generated(tmp_path, monkeypatch, model=model))


def test_private_classifier_cannot_be_used_by_another_package():
    model = implementation_selection_model('fast')
    worker = model.public_types.pop('Worker')
    private = AADLPackage('Private', private_types={'Worker': worker})
    model.public_implementations['Root.impl'].subcomponents['worker'].component_type = 'Private::Worker'
    with pytest.raises(ValueError, match='unresolved thread'):
        generate_python_from_aadl([model, private])


def test_duplicate_public_and_private_classifier_is_reported():
    model = example_model()
    model.private_types['Client'] = model.public_types['Client']
    with pytest.raises(ValueError, match='duplicate public/private classifiers'):
        generate_python_from_aadl(model)


@pytest.mark.parametrize('classifier, message', [
    (ComponentType('Broken', 'data', extends='Missing'), 'unresolved data base'),
    (ComponentType('Broken', 'data', extends='Packet', data_fields=[DataField('extra', 'Base_Types::Integer')]),
     'unsupported classifier inheritance'),
    (ComponentType('Broken', 'thread', extends='Client'), 'unsupported classifier inheritance'),
    (ComponentType('Broken', 'process', extends='Relay'), 'unsupported classifier inheritance'),
])
def test_unsupported_inheritance_cannot_silently_drop_model_information(classifier, message):
    model = example_model()
    model.public_types[classifier.name] = classifier
    with pytest.raises(ValueError, match=message):
        generate_python_from_aadl(model)


@pytest.mark.parametrize('scope', ['classifiers', 'fields', 'features', 'variables', 'states'])
def test_normalized_identifier_collisions_are_reported(scope):
    model = example_model()
    if scope == 'classifiers':
        for name in ['class', 'class_']:
            model.public_types[name] = ComponentType(name, 'data')
    elif scope == 'fields':
        model.public_types['Inner'].data_fields = [
            DataField(name, 'Base_Types::Integer') for name in ['class', 'class_']]
    elif scope == 'features':
        model.public_types['Client'].features.update({name: Port(name, 'in', 'event') for name in ['class', 'class_']})
    elif scope == 'variables':
        model.public_implementations['Client.impl'].behavior.variables.extend(
            BehaviorVariable(name, 'Base_Types::Integer') for name in ['class', 'class_'])
    else:
        model.public_implementations['Client.impl'].behavior.states.extend(
            BehaviorState(name) for name in ['class', 'class_'])
    with pytest.raises(ValueError, match='Python identifier collision.*' + scope):
        generate_python_from_aadl(model)


@pytest.mark.parametrize('case, message', [
    ('send_missing', 'send references undeclared port'),
    ('receive_missing', 'receive references undeclared port'),
    ('dispatch_missing', 'receive references undeclared port'),
    ('send_input', 'cannot send'),
    ('receive_output', 'cannot receive'),
])
def test_invalid_event_references_are_reported_before_deployment(case, message):
    model = example_model()
    behavior = model.public_implementations['Client.impl'].behavior
    if case == 'send_missing':
        behavior.states[0].entry_actions.append(Send('missing'))
    elif case == 'receive_missing':
        behavior.states[0].entry_actions.append(Receive('missing', 'result'))
    elif case == 'dispatch_missing':
        behavior.transitions.append(BehaviorTransition('Start', 'Start', ConditionGuard(dispatch_events=['missing'])))
    elif case == 'send_input':
        behavior.states[0].entry_actions.append(Send('reply', '1'))
    else:
        behavior.states[0].entry_actions.append(Receive('request', 'result'))
    with pytest.raises(ValueError, match=message):
        generate_python_from_aadl(model)


@pytest.mark.parametrize('reverse', [False, True])
def test_explicit_component_implementation_is_independent_of_insertion_order(reverse):
    output = generate_python_from_aadl(implementation_selection_model('fast', reverse))
    assert "item.value = 'fast'" in output['nodes/selection_root_worker.py']
    assert "item.value = 'slow'" not in output['nodes/selection_root_worker.py']


@pytest.mark.parametrize('selection, message', [(None, 'ambiguous implementation'), ('missing', 'missing implementation')])
def test_missing_or_ambiguous_implementation_is_reported(selection, message):
    with pytest.raises(ValueError, match=message):
        generate_python_from_aadl(implementation_selection_model(selection))


@pytest.mark.parametrize("message_channels", [False, True], ids=["event", "message"])
def test_output_contains_no_custom_execution_runtime(message_channels):
    output = generate_python_from_aadl(example_model(), PythonCodegenOptions(message_channels=message_channels))
    forbidden = ('NodeSupport', 'ThreadStateMachine', 'StateMachineNode', 'EventPort', 'threading',
                 '_next_callback', 'connect_ports', 'build_nodes', 'def encode(', 'def decode(', 'pickle.',
                 'while not self.stopping', 'Condition(', 'queue', 'rpclpy_backend',
                 'import redis\n', 'from redis ', '.message_manager.publish(', '.event_manager.publish(')
    for name, source in output.items():
        if name.endswith('.py'):
            compile(source, name, 'exec')
            for marker in forbidden:
                assert marker not in source, (name, marker)
    assert not any(name.startswith('runtime/') for name in output)
    assert 'class Client(Node):' in output['nodes/redisexample_root_client.py']
    assert 'def register_callbacks(self):' in output['nodes/redisexample_root_client.py']
    if message_channels:
        assert 'self.publish_message(' in output['nodes/redisexample_root_client.py']


def test_native_callbacks_preserve_entry_exit_and_guard_priority(tmp_path, monkeypatch):
    app = load_generated(tmp_path, monkeypatch, model=nested_model())
    try:
        probe = app.nodes['Probe']
        wait_until(app, lambda: probe.var_counter == 11)
        inject(app, 'Probe', 'go', 1)
        wait_until(app, lambda: probe._phase == 'Finished')
        assert probe.var_counter == 111212
    finally:
        stop(app)


def test_receive_continuation_leaves_the_native_listener_available(tmp_path, monkeypatch):
    model = example_model()
    root = model.public_implementations['Root.impl']
    root.connections = [connection for connection in root.connections if connection.name != 'reply']
    app = load_generated(tmp_path, monkeypatch, model=model)
    try:
        wait_until(app, lambda: app.nodes['knowledge'].var_stored == 7)
        assert app.nodes['client']._awaiting == 'reply'
        inject(app, 'recorder', 'packet', importlib.import_module('redisexample').Packet(None))
        wait_until(app, lambda: app.nodes['recorder']._phase == 'Finished')
        inject(app, 'client', 'reply', 99)
        wait_until(app, lambda: app.nodes['client'].var_result == 99)
        assert app.nodes['client'].var_count == 1
    finally:
        stop(app)


def test_receive_inside_conditional_resumes_without_replaying_actions(tmp_path, monkeypatch):
    model = example_model()
    actions = model.public_implementations['Client.impl'].behavior.states[0].entry_actions
    actions[:] = [If('count == 0', [actions[1], actions[2], actions[0]],
                     [Assignment('count', '999')]), actions[3]]
    check_native_exchange(load_generated(tmp_path, monkeypatch, model=model))


def test_reserved_dispatch_keeps_its_value_while_waiting_for_another_port(tmp_path, monkeypatch):
    model = nested_model()
    model.public_types['Probe'].features['release'] = Port('release', 'in', 'event')
    behavior = model.public_implementations['Probe.impl'].behavior
    behavior.transitions[0].actions.insert(0, Receive('release', 'released'))
    behavior.transitions.append(BehaviorTransition(
        'Finished', 'Finished', ConditionGuard(dispatch_events=['go']),
        [Receive('go', 'next_value')]))
    app = load_generated(tmp_path, monkeypatch, model=model)
    try:
        probe = app.nodes['Probe']
        inject(app, 'Probe', 'go', 1)
        wait_until(app, lambda: probe._awaiting == 'release')
        inject(app, 'Probe', 'go', 2)
        inject(app, 'Probe', 'go', 3)
        inject(app, 'Probe', 'release', None)
        wait_until(app, lambda: probe.var_next_value == 3)
        assert probe.var_value == 1
    finally:
        stop(app)


def test_record_and_indexed_updates_write_back_native_knowledge(tmp_path, monkeypatch):
    model = example_model()
    behavior = model.public_implementations['Recorder.impl'].behavior
    behavior.variables.append(BehaviorVariable('numbers', TypeReference('Base_Types::Integer', collection_kind='sequence')))
    behavior.states[0].entry_actions.append(Assignment('numbers', '<1, 2>'))
    behavior.transitions[0].actions.extend([Assignment('saved.inner.number', '22'), Assignment('numbers[2]', '9')])
    app = load_generated(tmp_path, monkeypatch, model=model)
    try:
        data = importlib.import_module('redisexample')
        inject(app, 'recorder', 'packet', data.Packet(data.Inner(19)))
        wait_until(app, lambda: app.nodes['recorder']._phase == 'Finished')
        assert app.nodes['recorder'].var_saved.inner.number == 22
        assert app.nodes['recorder'].var_numbers == [1, 9]
    finally:
        stop(app)


def test_record_constructors_resolve_message_reexports(tmp_path, monkeypatch):
    model = example_model()
    aliases = AADLPackage('Messages')
    aliases.public_types['Packet'] = ComponentType(name='Packet', category='data', extends='RedisExample::Packet')
    aliases.public_types['Inner'] = ComponentType(name='Inner', category='data', extends='RedisExample::Inner')
    behavior = model.public_implementations['Client.impl'].behavior
    behavior.states[0].entry_actions.insert(0, Assignment('constructed', 'Packet (| inner = Inner (| number = 19 |) |)'))
    app = load_generated(tmp_path, monkeypatch, model=[model, aliases])
    try:
        wait_until(app, lambda: app.nodes['client'].var_result == 8)
        assert app.nodes['client'].var_constructed.inner.number == 19
    finally:
        stop(app)


def test_automatic_cycles_use_native_events_without_python_recursion(tmp_path, monkeypatch):
    model = AADLPackage('RedisExample')
    model.public_types['Counter'] = ComponentType(name='Counter', category='thread')
    model.public_implementations['Counter.impl'] = ThreadImplementation(
        name='Counter.impl', type_name='Counter', behavior=BehaviorSpecification(
            variables=[BehaviorVariable('count', 'Base_Types::Integer')],
            states=[BehaviorState('Loop', initial=True), BehaviorState('Done')],
            transitions=[BehaviorTransition('Loop', 'Loop', ConditionGuard(condition='count < 2000'),
                                            [Assignment('count', 'count + 1')]),
                         BehaviorTransition('Loop', 'Done', ElseGuard())]))
    app = load_generated(tmp_path, monkeypatch, model=model)
    try:
        wait_until(app, lambda: app.nodes['Counter']._phase == 'Done')
        assert app.nodes['Counter'].var_count == 2000
    finally:
        stop(app)


@pytest.mark.parametrize('feature', ['wait', 'clock', 'deadline', 'during', 'since'])
def test_unsupported_timing_is_reported_without_a_fallback(feature):
    model = example_model()
    behavior = model.public_implementations['Client.impl'].behavior
    if feature == 'wait':
        behavior.states[0].entry_actions.append(Wait('1'))
    elif feature == 'clock':
        behavior.states[0].entry_actions.append(ResetClock('timer'))
    elif feature == 'deadline':
        behavior.states[0].entry_actions.append(Assignment('count', '1', deadline='1'))
    elif feature == 'during':
        behavior.states[0].during_actions.append(Assignment('count', '1'))
    else:
        behavior.states[0].entry_actions.append(Assignment('count', 'since(timer)'))
    with pytest.raises(ValueError, match=r'rpclpy.*(timer|scheduling)'):
        generate_python_from_aadl(model, PythonCodegenOptions())


def test_unresolved_architecture_is_reported():
    model = example_model()
    model.public_implementations['Root.impl'].subcomponents['client'].component_type = 'MissingClient'
    with pytest.raises(ValueError, match='unresolved thread'):
        generate_python_from_aadl(model, PythonCodegenOptions())


def test_rpclpy_is_the_only_generator():
    output = generate_python_from_aadl(example_model())
    assert 'rpio_knowledge.py' in output
    assert not any(name.startswith('runtime/') for name in output)


@pytest.mark.skipif(
    not (os.environ.get('ROBOTRANSFORM_SMOKE_REDIS_HOST') or os.environ.get('ROBOTRANSFORM_RPCLPY_PATH')),
    reason='Requires real rpclpy and Redis',
)
@pytest.mark.parametrize('scenario', ['exchange', 'payload-free-event'])
@pytest.mark.parametrize('channel', ['event', 'message'])
def test_real_rpclpy_redis(tmp_path, scenario, channel):
    env = dict(os.environ)
    paths = [env.get('ROBOTRANSFORM_RPCLPY_PATH'), str(ROOT), str(ROOT / 'src'), env.get('PYTHONPATH')]
    env['PYTHONPATH'] = os.pathsep.join(path for path in paths if path)
    code = '''
import os
import sys
import pytest
from pathlib import Path
from tests.codegen.support import check_native_exchange, check_native_payload_free_event, load_generated
directory, port = Path(sys.argv[1]), int(sys.argv[2])
host = os.environ.get('ROBOTRANSFORM_SMOKE_REDIS_HOST', '127.0.0.1')
message_channels = sys.argv[4] == 'message'
with pytest.MonkeyPatch.context() as patch:
    if sys.argv[3] == 'exchange':
        check_native_exchange(load_generated(directory, patch, real=True, host=host, port=port,
                                             message_channels=message_channels))
    else:
        check_native_payload_free_event(directory, patch, port, message_channels, host=host)
'''
    result = subprocess.run([sys.executable, '-c', code, str(tmp_path),
                             env.get('ROBOTRANSFORM_REDIS_PORT', '6379'), scenario, channel],
                            env=env, capture_output=True, text=True, timeout=40)
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize('options', [{'backend': 'rpclpy'}, {'runtime_module': 'support'}])
def test_removed_generator_options_are_rejected(options):
    with pytest.raises(TypeError):
        PythonCodegenOptions(**options)
