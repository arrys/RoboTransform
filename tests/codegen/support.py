"""Test-only client doubles and generated-project isolation; no execution semantics."""
import importlib
import json
import os
import pickle
import sys
import time
import types
from collections import deque

from robotransform.aadl_to_python import generate_python_from_aadl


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
        if '/output/' in event_key and message and message.get('knowledge') in self.values:
            self.outputs.append((event_key, pickle.loads(self.values[message['knowledge']]).value))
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


def load_generated(tmp_path, monkeypatch, model=None, real=False, port=6379, begin=True):
    if model is None:
        from .models import example_model
        model = example_model()
    output = generate_python_from_aadl(model)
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
            entry['config'][manager]['port'] = port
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
        app.Node.shutdown(node)


def inject(app, target, port_name, value):
    node = app.nodes[target]
    binding = next(item['property'] for item in node.config['eventIn']['properties']
                   if item['property']['targets'] == [port_name]
                   and '/input/' in item['property']['topic'])
    frame = getattr(app.knowledge, binding['class'])(binding['scope'])
    frame.value = value
    node.write_knowledge(frame)
    node.publish_event(binding['topic'], {'knowledge': frame.name})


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
