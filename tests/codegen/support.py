"""Test-only client doubles and generated-project isolation; no execution semantics."""
import importlib
import json
import os
import pickle
import sys
import time
import types
from collections import deque

from robotransform.aadl.model import Port, Send
from robotransform.codegen.api import PythonCodegenOptions, generate_python_from_aadl


class FakeNode:
    """Test double for rpclpy's native event delivery and pickled knowledge APIs."""
    subscriptions = None
    values = None
    events = None
    outputs = None

    def __init__(self, config):
        self.config = config
        self.registrations = []
        self.running = False

    def register_event_callback(self, event_key, callback):
        self.registrations.append((event_key, callback))

    def start(self):
        self.running = True
        for topic, callback in self.registrations:
            self.subscriptions.setdefault(topic, []).append(callback)

    def shutdown(self):
        for topic, callback in self.registrations:
            if callback in self.subscriptions.get(topic, []):
                self.subscriptions[topic].remove(callback)
        self.running = False

    def publish_event(self, event_key, message=None):
        assert self.running
        if '/output/' in event_key:
            key = (message or {}).get('knowledge')
            value = pickle.loads(self.values[key]).value if key is not None else None
            self.outputs.append((event_key, value))
        payload = json.dumps({**(message or {}), 'uid': 'test', 'timestamp': 'test'})
        for callback in tuple(self.subscriptions.get(event_key, [])):
            self.events.append((callback, payload))

    def write_knowledge(self, instance):
        assert not isinstance(instance, str), 'Use the native object knowledge API'
        instance.uid = 'test'
        instance.timestamp = 'test'
        self.values[instance.name] = pickle.dumps(instance)

    def read_knowledge(self, cls):
        assert callable(cls), 'Use the native object knowledge API'
        return pickle.loads(self.values[cls().name])


def load_generated(tmp_path, monkeypatch, model=None, real=False, port=6379, begin=True, message_channels=False, *,
                   host='127.0.0.1'):
    if model is None:
        from tests.codegen.models import example_model
        model = example_model()
    output = generate_python_from_aadl(model, PythonCodegenOptions(message_channels=message_channels))

    return start_generated(tmp_path, monkeypatch, output, real=real, host=host, port=port, begin=begin)


def start_generated(tmp_path, monkeypatch, output, *, real=False, host='127.0.0.1', port=6379, begin=True):
    for name, content in output.items():
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding='utf-8')
    if not real:
        FakeNode.subscriptions, FakeNode.values, FakeNode.events = {}, {}, deque()
        FakeNode.outputs = []
        fake = types.ModuleType('rpclpy.node')
        fake.Node = FakeNode
        monkeypatch.setitem(sys.modules, 'rpclpy', types.ModuleType('rpclpy'))
        monkeypatch.setitem(sys.modules, 'rpclpy.node', fake)
    for name in list(sys.modules):
        if name.split('.')[0] in {item.split('/')[0].removesuffix('.py') for item in output if item.endswith('.py')}:
            monkeypatch.delitem(sys.modules, name)
    monkeypatch.syspath_prepend(str(tmp_path))
    settings = json.loads(output['config.json'])
    unique = 'native-rpio-' + os.urandom(8).hex()

    def relocate(value):
        if isinstance(value, dict):
            return {key: relocate(item) for key, item in value.items()}
        if isinstance(value, list):
            return [relocate(item) for item in value]
        if isinstance(value, str):
            return value.replace('robotransform/', unique + '/')
        return value

    settings = relocate(settings)
    nodes = {}
    for path, entry in settings.items():
        for manager in ('Knowledge_Config', 'Event_Manager_Config', 'Message_Manager_Config'):
            entry['config'][manager].update(host=host, port=port)
        module = importlib.import_module(entry['module'])
        nodes[path.rsplit('.', 1)[-1]] = getattr(module, entry['class'])(entry['config'])
    knowledge = importlib.import_module('rpio_knowledge')
    from rpclpy.node import Node
    for node in nodes.values():
        node.register_callbacks()
        node.initialize()
    for node in nodes.values():
        Node.start(node)
    if begin:
        for node in nodes.values():
            node.begin()
    return types.SimpleNamespace(nodes=nodes, knowledge=knowledge, real=real, output=output, Node=Node)


def drain(app):
    if app.real:
        return
    for _ in range(10000):
        if not FakeNode.events:
            return
        callback, message = FakeNode.events.popleft()
        callback(message)
    raise AssertionError('The modeled internal event flow did not settle')


def wait_until(app, predicate):
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline:
        drain(app)
        if predicate():
            return
        time.sleep(0.01)
    raise AssertionError('Native rpclpy callbacks did not produce the expected result')


def stop(app):
    for node in reversed(list(app.nodes.values())):
        node.shutdown()


def inject(app, target, port_name, value):
    node = app.nodes[target]
    message_channels = 'messageIn' in node.config
    channel = 'messageIn' if message_channels else 'eventIn'
    binding = next(item['property'] for item in node.config[channel]['properties']
                   if item['property']['targets'] == [port_name]
                   and '/input/' in item['property']['topic'])
    payload = {}
    if value is not None or not binding['payload_optional']:
        frame = getattr(app.knowledge, binding['class'])(binding['scope'])
        frame.value = value
        node.write_knowledge(frame)
        payload['knowledge'] = frame.name
    if message_channels:
        node.publish_message(binding['topic'], payload)
    else:
        node.publish_event(binding['topic'], payload)


def check_native_exchange(app):
    try:
        wait_until(app, lambda: app.nodes['observer1']._phase == app.nodes['observer2']._phase == 'Finished')
        assert app.nodes['client'].var_count == 1
        assert app.nodes['client'].var_result == app.nodes['observer1'].var_seen == app.nodes['observer2'].var_seen == 8
        assert app.nodes['knowledge'].var_stored == 7
        client = app.nodes['client']
        if 'messageOut' in client.config:
            request = next(item['property']['topic'] for item in client.config['messageOut']['properties']
                           if item['property']['name'] == 'request')
            assert request in client.message_manager.publish_topics
            assert request not in client.event_manager.publish_topics
            knowledge_node = app.nodes['knowledge']
            assert request in knowledge_node.message_manager.subscribe_topics
            assert request not in knowledge_node.event_manager.subscribe_topics
            assert client.config['Scope'] + '/begin' in client.event_manager.publish_topics
        inject(app, 'knowledge', 'request', 21)
        wait_until(app, lambda: app.nodes['knowledge'].var_stored == 21)
        data = importlib.import_module('redisexample')
        packet = data.Packet(data.Inner(19))
        inject(app, 'recorder', 'packet', packet)
        wait_until(app, lambda: app.nodes['recorder']._phase == 'Finished')
        assert app.nodes['recorder'].var_saved == packet
        # These values catch changes that would lose Python types during storage.
        app.nodes['recorder'].var_saved = {(1, 2): [{3, 4}, None]}
        assert app.nodes['recorder'].var_saved == {(1, 2): [{3, 4}, None]}
    finally:
        stop(app)


def check_native_payload_free_event(tmp_path, monkeypatch, port, message_channels, *, host='127.0.0.1'):
    from tests.codegen.models import nested_model

    model = nested_model()
    features = model.public_types['Probe'].features
    features['go'] = Port('go', 'in', 'event')
    features['done'] = Port('done', 'out', 'event')
    behavior = model.public_implementations['Probe.impl'].behavior
    behavior.transitions[2].guard.condition = 'true'
    behavior.states[-1].entry_actions.append(Send('done'))
    app = load_generated(tmp_path, monkeypatch, model=model, real=True, host=host, port=port, begin=False,
                         message_channels=message_channels)
    try:
        probe = app.nodes['Probe']
        received = []
        channel = 'message' if message_channels else 'event'
        output = next(entry['property']['topic'] for entry in probe.config[channel + 'Out']['properties']
                      if entry['property']['name'] == 'done')
        register = probe.register_message_callback if message_channels else probe.register_event_callback
        register(output, received.append)
        probe.begin()
        wait_until(app, lambda: probe.var_counter == 11)
        if message_channels:
            topic = probe.config['messageIn']['properties'][0]['property']['topic']
            probe.message_manager.publish(topic, 'null')
            probe.message_manager.publish(topic, 'invalid JSON')
        inject(app, 'Probe', 'go', None)
        wait_until(app, lambda: bool(received))
        assert probe._phase == 'Finished'
        assert probe.var_value is None
        payload = json.loads(received[0])
        assert 'knowledge' not in payload
        assert payload.get('uid')
        assert payload.get('timestamp')
    finally:
        stop(app)
