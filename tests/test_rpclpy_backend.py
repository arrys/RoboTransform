"""Deployment tests; the opt-in integration test uses the actual RPIO library and Redis."""
import importlib
import os
import subprocess
import sys
from pathlib import Path

import pytest

from robotransform.aadl import (
    AADLPackage,
    Assignment,
    BehaviorSpecification,
    BehaviorState,
    BehaviorTransition,
    BehaviorVariable,
    ComponentType,
    ConditionGuard,
    Connection,
    ConnectionEndpoint,
    DataField,
    ElseGuard,
    If,
    Port,
    ProcessImplementation,
    Receive,
    ResetClock,
    Send,
    Subcomponent,
    SystemImplementation,
    ThreadImplementation,
    TypeReference,
    Wait,
)
from robotransform.aadl_to_python import PythonCodegenOptions, generate_python_from_aadl

from .rpclpy_support import inject, stop, wait_until
from .rpclpy_support import load_generated as _load_generated


def example_model():
    package = AADLPackage("RedisExample")
    package.public_types["Inner"] = ComponentType(name="Inner", category="data", data_fields=[
        DataField("number", "Base_Types::Integer")])
    package.public_types["Packet"] = ComponentType(name="Packet", category="data", data_fields=[
        DataField("inner", "Inner")])

    def thread(name, ports, variables, states, transitions):
        package.public_types[name] = ComponentType(name=name, category="thread", features={
            port: Port(port, direction, "event_data", "Base_Types::Integer")
            for port, direction in ports.items()
        })
        package.public_implementations[name + ".impl"] = ThreadImplementation(
            name=name + ".impl", type_name=name,
            behavior=BehaviorSpecification(
                variables=[BehaviorVariable(variable, "Base_Types::Integer") for variable in variables],
                states=states, transitions=transitions))

    thread("Client", {"request": "out", "reply": "in", "done": "out"},
           ["count", "result"],
           [BehaviorState("Start", initial=True, entry_actions=[
               Assignment("count", "count + 1"), Send("request", "7"),
               Receive("reply", "result"), Send("done", "result")])], [])
    thread("Knowledge", {"request": "in", "reply": "out"}, ["stored"],
           [BehaviorState("Wait", initial=True)],
           [BehaviorTransition("Wait", "Wait", ConditionGuard(dispatch_events=["request"]),
                               [Receive("request", "stored"), Send("reply", "stored + 1")])])
    thread("Observer", {"done": "in"}, ["seen"],
           [BehaviorState("Wait", initial=True), BehaviorState("Finished")],
           [BehaviorTransition("Wait", "Finished", ConditionGuard(dispatch_events=["done"]),
                               [Receive("done", "seen")])])
    package.public_types["Recorder"] = ComponentType(name="Recorder", category="thread", features={
        "packet": Port("packet", "in", "event_data", "Packet")})
    package.public_implementations["Recorder.impl"] = ThreadImplementation(
        name="Recorder.impl", type_name="Recorder", behavior=BehaviorSpecification(
            variables=[BehaviorVariable("saved", "Packet")],
            states=[BehaviorState("Wait", initial=True), BehaviorState("Finished")],
            transitions=[BehaviorTransition("Wait", "Finished", ConditionGuard(dispatch_events=["packet"]),
                                            [Receive("packet", "saved")])]))
    package.public_types["Root"] = ComponentType(name="Root", category="system", features={
        "request": Port("request", "in", "event_data", "Base_Types::Integer"),
        "done": Port("done", "out", "event_data", "Base_Types::Integer"),
        "packet": Port("packet", "in", "event_data", "Packet"),
    })
    package.public_types["Relay"] = ComponentType(name="Relay", category="process", features={
        "incoming": Port("incoming", "in", "event_data", "Base_Types::Integer"),
        "outgoing": Port("outgoing", "out", "event_data", "Base_Types::Integer"),
    })
    package.public_implementations["Relay.impl"] = ProcessImplementation(
        name="Relay.impl", type_name="Relay", connections=[
            Connection("through", ConnectionEndpoint("incoming"), ConnectionEndpoint("outgoing"))])
    package.public_implementations["Root.impl"] = SystemImplementation(
        name="Root.impl", type_name="Root", subcomponents={
            name: Subcomponent(name, "thread", classifier)
            for name, classifier in [("client", "Client"), ("knowledge", "Knowledge"),
                                     ("observer1", "Observer"), ("observer2", "Observer"), ("recorder", "Recorder")]
        }, connections=[
            Connection("record", ConnectionEndpoint("packet"), ConnectionEndpoint("packet", "recorder")),
            Connection("external", ConnectionEndpoint("request"), ConnectionEndpoint("request", "knowledge")),
            Connection("export", ConnectionEndpoint("done", "client"), ConnectionEndpoint("done")),
            Connection("request", ConnectionEndpoint("request", "client"), ConnectionEndpoint("request", "knowledge")),
            Connection("reply", ConnectionEndpoint("reply", "knowledge"), ConnectionEndpoint("reply", "client")),
            Connection("first", ConnectionEndpoint("done", "client"), ConnectionEndpoint("done", "observer1")),
            Connection("relay", ConnectionEndpoint("done", "client"), ConnectionEndpoint("incoming", "relay")),
            Connection("second", ConnectionEndpoint("outgoing", "relay"), ConnectionEndpoint("done", "observer2")),
        ])
    package.public_implementations["Root.impl"].subcomponents["relay"] = Subcomponent("relay", "process", "Relay")
    return package


def nested_model():
    model = AADLPackage("RedisExample")
    model.public_types["Probe"] = ComponentType(name="Probe", category="thread", features={
        "go": Port("go", "in", "event_data", "Base_Types::Integer")})
    duplicate_entry = Assignment("counter", "counter + 10000")
    model.public_implementations["Probe.impl"] = ThreadImplementation(
        name="Probe.impl", type_name="Probe", behavior=BehaviorSpecification(
            variables=[BehaviorVariable("counter", "Base_Types::Integer"),
                       BehaviorVariable("value", "Base_Types::Integer")],
            initial_state="Parent__Waiting", states=[
                BehaviorState("Parent", entry_actions=[Assignment("counter", "counter + 1")],
                              exit_actions=[Assignment("counter", "counter + 1000")]),
                BehaviorState("Parent__Waiting", entry_actions=[Assignment("counter", "counter + 10")],
                              exit_actions=[Assignment("counter", "counter + 100")]),
                BehaviorState("Parent__Done", entry_actions=[duplicate_entry],
                              exit_actions=[Assignment("counter", "counter + 100")]),
                BehaviorState("Finished", entry_actions=[Assignment("counter", "counter + 1")]),
            ], transitions=[
                BehaviorTransition("Parent__Waiting", "Parent__Done", ConditionGuard(dispatch_events=["go"]),
                                   [Receive("go", "value"), duplicate_entry]),
                BehaviorTransition("Parent__Done", "Finished", ElseGuard(),
                                   [Assignment("counter", "999999")]),
                BehaviorTransition("Parent__Done", "Finished", ConditionGuard(condition="value > 0"),
                                   [Assignment("counter", "counter + 100000")]),
            ]))
    return model




def load_generated(tmp_path, monkeypatch, model=None, **kwargs):
    return _load_generated(tmp_path, monkeypatch, model=model or example_model(), **kwargs)


def check_native_exchange(app):
    try:
        wait_until(app, lambda: app.nodes['observer1']._phase == app.nodes['observer2']._phase == 'Finished')
        assert app.nodes['client'].var_count == 1
        assert app.nodes['client'].var_result == app.nodes['observer1'].var_seen == app.nodes['observer2'].var_seen == 8
        assert app.nodes['knowledge'].var_stored == 7
        inject(app, 'knowledge', 'request', 21)
        wait_until(app, lambda: app.nodes['knowledge'].var_stored == 21)
        data = importlib.import_module('redisexample')
        packet = data.Packet(data.Inner(19))
        inject(app, 'recorder', 'packet', packet)
        wait_until(app, lambda: app.nodes['recorder']._phase == 'Finished')
        assert app.nodes['recorder'].var_saved == packet
        # Native rpclpy serialization also preserves sets, tuples and non-string map keys.
        app.nodes['recorder'].var_saved = {(1, 2): [{3, 4}, None]}
        assert app.nodes['recorder'].var_saved == {(1, 2): [{3, 4}, None]}
    finally:
        stop(app)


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


def implementation_selection_model(selection, reverse=False):
    package = AADLPackage('Selection', public_types={
        'Root': ComponentType('Root', 'system'), 'Worker': ComponentType('Worker', 'thread'),
    })
    package.public_implementations['Root.impl'] = SystemImplementation(
        name='Root.impl', type_name='Root', subcomponents={
            'worker': Subcomponent('worker', 'thread', 'Worker', selection),
        })
    for name in (['fast', 'slow'] if reverse else ['slow', 'fast']):
        package.public_implementations['Worker.' + name] = ThreadImplementation(
            name='Worker.' + name, type_name='Worker', behavior=BehaviorSpecification(
                states=[BehaviorState(name, initial=True)]))
    return package


@pytest.mark.parametrize('reverse', [False, True])
def test_explicit_component_implementation_is_independent_of_insertion_order(reverse):
    output = generate_python_from_aadl(implementation_selection_model('fast', reverse))
    assert "item.value = 'fast'" in output['nodes/selection_root_worker.py']
    assert "item.value = 'slow'" not in output['nodes/selection_root_worker.py']


@pytest.mark.parametrize('selection, message', [(None, 'ambiguous implementation'), ('missing', 'missing implementation')])
def test_missing_or_ambiguous_implementation_is_reported(selection, message):
    with pytest.raises(ValueError, match=message):
        generate_python_from_aadl(implementation_selection_model(selection))


def test_output_contains_no_custom_execution_runtime():
    output = generate_python_from_aadl(example_model(), PythonCodegenOptions())
    forbidden = ('NodeSupport', 'ThreadStateMachine', 'StateMachineNode', 'EventPort', 'threading',
                 '_next_callback', 'connect_ports', 'build_nodes', 'def encode(', 'def decode(', 'pickle.',
                 'while not self.stopping', 'Condition(', 'queue', 'rpclpy_backend')
    for name, source in output.items():
        if name.endswith('.py'):
            compile(source, name, 'exec')
            for marker in forbidden:
                assert marker not in source, (name, marker)
    assert not any(name.startswith('runtime/') for name in output)
    assert 'class Client(Node):' in output['nodes/redisexample_root_client.py']
    assert 'def register_callbacks(self):' in output['nodes/redisexample_root_client.py']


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


@pytest.mark.skipif(not os.environ.get('ROBOTRANSFORM_RPCLPY_PATH'), reason='Requires a real rpclpy checkout and Redis')
def test_real_rpclpy_redis(tmp_path):
    env = dict(os.environ)
    env['PYTHONPATH'] = os.pathsep.join([env['ROBOTRANSFORM_RPCLPY_PATH'], str(Path(__file__).resolve().parents[1]),
                                       str(Path(__file__).resolve().parents[1] / 'src')])
    code = '''
import sys
import pytest
from pathlib import Path
from tests.test_rpclpy_backend import load_generated, check_native_exchange
with pytest.MonkeyPatch.context() as patch:
    app = load_generated(Path(sys.argv[1]), patch, real=True, port=int(sys.argv[2]))
    check_native_exchange(app)
print('Native rpclpy callbacks and native object knowledge passed against Redis.')
'''
    result = subprocess.run([sys.executable, '-c', code, str(tmp_path), env.get('ROBOTRANSFORM_REDIS_PORT', '6379')],
                            env=env, capture_output=True, text=True, timeout=40)
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize('options', [{'backend': 'rpclpy'}, {'runtime_module': 'support'}])
def test_removed_generator_options_are_rejected(options):
    with pytest.raises(TypeError):
        PythonCodegenOptions(**options)
