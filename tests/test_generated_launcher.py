"""Check resource cleanup across generated application startup failures."""
import json
import sys
import types

import pytest

from robotransform.aadl_to_python import generate_python_from_aadl

from .test_rpclpy_backend import example_model


@pytest.mark.parametrize('failure', ['construct', 'register', 'initialize', 'start', 'begin', 'sleep'])
def test_launcher_shuts_down_constructed_nodes_on_startup_failure(tmp_path, monkeypatch, failure):
    output = generate_python_from_aadl(example_model())
    settings = json.loads(output['config.json'])
    (tmp_path / 'config.json').write_text(output['config.json'], encoding='utf-8')
    paths = list(settings)
    created, stopped = [], []

    def step(stage, path):
        if failure == stage and path == paths[1]:
            raise RuntimeError(failure)

    class Node:
        def __init__(self, config):
            self.path = config['Scope'].removeprefix('robotransform/')
            step('construct', self.path)
            created.append(self.path)

        def register_callbacks(self):
            step('register', self.path)

        def initialize(self):
            step('initialize', self.path)

        def start(self):
            step('start', self.path)

        def begin(self):
            step('begin', self.path)

        def shutdown(self):
            stopped.append(self.path)

    client = types.ModuleType('rpclpy.node')
    client.Node = Node
    monkeypatch.setitem(sys.modules, 'rpclpy', types.ModuleType('rpclpy'))
    monkeypatch.setitem(sys.modules, 'rpclpy.node', client)
    monkeypatch.setitem(sys.modules, 'nodes', types.ModuleType('nodes'))
    for entry in settings.values():
        module = types.ModuleType(entry['module'])
        setattr(module, entry['class'], Node)
        monkeypatch.setitem(sys.modules, entry['module'], module)
    namespace = {'__name__': 'generated_launcher', '__file__': str(tmp_path / 'main.py')}
    exec(compile(output['main.py'], 'main.py', 'exec'), namespace)

    def sleep(_seconds):
        raise RuntimeError('sleep')

    monkeypatch.setattr(namespace['time'], 'sleep', sleep)
    with pytest.raises(RuntimeError, match=failure):
        namespace['main']()
    assert created == (paths[:1] if failure == 'construct' else paths)
    assert stopped == list(reversed(created))
