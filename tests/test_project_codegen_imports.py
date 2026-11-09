import json
import subprocess
import sys

import pytest

from robotransform.aadl import (
    AADLPackage,
    BehaviorSpecification,
    BehaviorState,
    ComponentType,
    DataField,
    Port,
    Subcomponent,
    SystemImplementation,
    ThreadImplementation,
    TypeReference,
)
from robotransform.aadl_to_python import generate_python_from_aadl
from robotransform.output import write_generated_files
from robotransform.robochart_to_aadl import generate_aadl_bundle


def test_message_reexports_can_import_local_data_without_a_cycle(tmp_path):
    project = AADLPackage('ProjectModel', public_types={
        'Payload': ComponentType('Payload', 'data', data_fields=[DataField('value', 'Base_Types::Integer')]),
        'Consumer': ComponentType('Consumer', 'thread', features={
            'items': Port('items', 'in', 'event_data', 'messages::Items'),
        }),
    })
    project.public_implementations['Consumer.impl'] = ThreadImplementation(
        name='Consumer.impl', type_name='Consumer',
        behavior=BehaviorSpecification(states=[BehaviorState('Ready', initial=True)]))
    messages = AADLPackage('messages', public_types={
        'Payload': ComponentType('Payload', 'data', extends='ProjectModel::Payload'),
        'Items': ComponentType('Items', 'data'),
    })
    write_generated_files(tmp_path, generate_python_from_aadl([project, messages]))
    script = (f'import sys; sys.path.insert(0, {str(tmp_path)!r}); '
              'from projectmodel import Payload; '
              'from messages import Payload as Alias; '
              'assert Alias is Payload; assert Payload(3).value == 3')
    result = subprocess.run([sys.executable, '-I', '-c', script], capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr


def test_set_message_classifiers_are_valid_aadl_identifiers():
    bundle = generate_aadl_bundle(
        'package P enumeration Skills { MOVE PROXIMITY } '
        'stm S { event active: Set(Skills) var selected: Set(Skills) = {} state Ready {} }')
    assert 'data SetOf_Skills' in bundle['messages.aadl']
    assert 'messages::SetOf_Skills' in bundle['P.aadl']
    assert 'SetType(' not in bundle['messages.aadl']


@pytest.mark.parametrize('declaration', [
    'record Payload { values : Set(int) }',
    'interface Operations { consume(values : Set(int)) [terminates] } '
    'stm Consumer { uses Operations state Ready {} }',
    'stm Consumer { event values : int * Seq(Set(int)) state Ready {} }',
    'stm Consumer { var values : int * Seq(Set(int)) state Ready {} }',
])
def test_message_classifiers_include_all_structured_type_uses(declaration):
    bundle = generate_aadl_bundle('package NestedMessages ' + declaration)
    assert 'data SetOf_int\n' in bundle['messages.aadl']
    assert 'messages::SetOf_int' in bundle['model.aadl.json']


@pytest.mark.parametrize('first_import', ['a', 'b'])
def test_record_annotations_preserve_package_identity_and_cycles(tmp_path, first_import):
    a = AADLPackage('A', public_types={
        'Payload': ComponentType('Payload', 'data', data_fields=[DataField('other', 'B::Payload')]),
        '_rc_b': ComponentType('_rc_b', 'data'),
        'Envelope': ComponentType('Envelope', 'data', data_fields=[
            DataField('items', TypeReference('Payload', collection_kind='sequence', element_type='B::Payload')),
            DataField('pair', TypeReference('Payload', collection_kind='product',
                                            element_types=['A::Payload', 'B::Payload'])),
        ]),
        'Consumer': ComponentType('Consumer', 'thread'),
    })
    a.public_implementations['Consumer.impl'] = ThreadImplementation(
        name='Consumer.impl', type_name='Consumer',
        behavior=BehaviorSpecification(states=[BehaviorState('Ready', initial=True)]))
    b = AADLPackage('B', public_types={
        'Payload': ComponentType('Payload', 'data', data_fields=[DataField('other', 'A::Payload')]),
    })
    write_generated_files(tmp_path, generate_python_from_aadl([a, b]))
    script = f'''
import sys
sys.path.insert(0, {str(tmp_path)!r})
import {first_import}
import a, b
from typing import get_type_hints
assert get_type_hints(a.Payload)['other'] is b.Payload
assert get_type_hints(b.Payload)['other'] is a.Payload
assert get_type_hints(a.Envelope)['items'] == list[b.Payload]
assert get_type_hints(a.Envelope)['pair'] == tuple[a.Payload, b.Payload]
assert a._rc_b is not b
'''
    result = subprocess.run([sys.executable, '-I', '-c', script], capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize('base, builtin', [
    ('Integer', 'int'), ('Boolean', 'bool'), ('Float_64', 'float'), ('String', 'str'),
])
def test_primitive_alias_chains_are_native_python_types(tmp_path, base, builtin):
    a = AADLPackage('A', public_types={
        'Value': ComponentType('Value', 'data', extends='Base_Types::' + base),
        'LocalAlias': ComponentType('LocalAlias', 'data', extends='Value'),
        'Packet': ComponentType('Packet', 'data', data_fields=[DataField('value', 'B::RemoteAlias')]),
        'Consumer': ComponentType('Consumer', 'thread'),
    })
    a.public_implementations['Consumer.impl'] = ThreadImplementation(
        name='Consumer.impl', type_name='Consumer',
        behavior=BehaviorSpecification(states=[BehaviorState('Ready', initial=True)]))
    b = AADLPackage('B', public_types={
        'RemoteAlias': ComponentType('RemoteAlias', 'data', extends='A::LocalAlias'),
        'Value': ComponentType('Value', 'data', extends='Base_Types::Boolean'),
        'LocalAlias': ComponentType('LocalAlias', 'data', extends='Value'),
    })
    write_generated_files(tmp_path, generate_python_from_aadl([a, b]))
    script = f'''
import sys
sys.path.insert(0, {str(tmp_path)!r})
import a, b
from typing import get_type_hints
assert a.Value is a.LocalAlias is b.RemoteAlias is {builtin}
assert b.Value is b.LocalAlias is bool
assert get_type_hints(a.Packet)['value'] is {builtin}
assert isinstance(a.Value(), {builtin})
'''
    result = subprocess.run([sys.executable, '-I', '-c', script], capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr


def test_architecture_resolves_equal_thread_names_in_their_own_packages():
    packages = []
    for name in ['A', 'B']:
        package = AADLPackage(name, public_types={
            'Root': ComponentType('Root', 'system'),
            'Worker': ComponentType('Worker', 'thread'),
        })
        package.public_implementations['Root.impl'] = SystemImplementation(
            name='Root.impl', type_name='Root', subcomponents={
                'worker': Subcomponent('worker', 'thread', 'Worker'),
            })
        package.public_implementations['Worker.impl'] = ThreadImplementation(
            name='Worker.impl', type_name='Worker', behavior=BehaviorSpecification(
                states=[BehaviorState(name + 'Ready', initial=True)]))
        packages.append(package)
    output = generate_python_from_aadl(packages)
    settings = json.loads(output['config.json'])
    assert set(settings) == {'a.Root.worker', 'b.Root.worker'}
    for name in ['A', 'B']:
        assert f"item.value = '{name}Ready'" in output[f'nodes/{name.lower()}_root_worker.py']


@pytest.mark.parametrize('name', ['Json', 'Time', 'Dataclasses', 'Functools', 'Rpclpy', 'Redis', 'Types'])
def test_model_packages_do_not_shadow_runtime_libraries(tmp_path, name):
    package = AADLPackage(name, public_types={
        'Payload': ComponentType('Payload', 'data', data_fields=[DataField('value', 'Base_Types::Integer')]),
        'Consumer': ComponentType('Consumer', 'thread'),
    })
    package.public_implementations['Consumer.impl'] = ThreadImplementation(
        name='Consumer.impl', type_name='Consumer',
        behavior=BehaviorSpecification(states=[BehaviorState('Ready', initial=True)]))
    output = generate_python_from_aadl(package)
    module = 'robo_' + name.lower()
    assert module + '.py' in output
    assert name.lower() + '.py' not in output
    write_generated_files(tmp_path, output)
    script = f'''
import sys
sys.path.insert(0, {str(tmp_path)!r})
import json, time, dataclasses, functools
from {module} import Payload
assert json.loads('{{"value": 3}}')['value'] == 3
assert callable(time.sleep) and callable(dataclasses.dataclass) and callable(functools.partial)
assert Payload(3).value == 3
'''
    result = subprocess.run([sys.executable, '-I', '-c', script], capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr


def test_records_cannot_shadow_the_dataclass_decorator(tmp_path):
    bundle = generate_aadl_bundle('''package DecoratorNames
      record dataclass { value : int }
      record _rc_dataclasses { value : int }
      record Payload { value : int }
      stm Consumer { state Ready {} }
    ''')
    model_path = tmp_path / 'model.aadl.json'
    model_path.write_text(bundle['model.aadl.json'], encoding='utf-8')
    write_generated_files(tmp_path, generate_python_from_aadl(model_path))
    script = f'''
import sys
sys.path.insert(0, {str(tmp_path)!r})
from decoratornames import dataclass, _rc_dataclasses, Payload
assert [cls(3).value for cls in [dataclass, _rc_dataclasses, Payload]] == [3, 3, 3]
'''
    result = subprocess.run([sys.executable, '-I', '-c', script], capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr


def test_model_records_cannot_shadow_builtin_annotations_or_aliases(tmp_path):
    package = AADLPackage('BuiltinNames', public_types={
        name: ComponentType(name, 'data') for name in ['int', 'bool', 'float', 'str', 'list', 'tuple', '_rc_builtins']
    })
    package.public_types['IntegerAlias'] = ComponentType('IntegerAlias', 'data', extends='Base_Types::Integer')
    package.public_types['Packet'] = ComponentType('Packet', 'data', data_fields=[
        DataField('number', 'Base_Types::Integer'),
        DataField('flag', 'Base_Types::Boolean'),
        DataField('text', 'Base_Types::String'),
        DataField('items', TypeReference('Base_Types::Integer', collection_kind='sequence')),
        DataField('pair', TypeReference('Base_Types::Integer', collection_kind='product',
                                        element_types=['Base_Types::Integer', 'Base_Types::Boolean'])),
        DataField('matrix', TypeReference('Base_Types::Float', collection_kind='matrix')),
    ])
    package.public_types['Consumer'] = ComponentType('Consumer', 'thread')
    package.public_implementations['Consumer.impl'] = ThreadImplementation(
        name='Consumer.impl', type_name='Consumer',
        behavior=BehaviorSpecification(states=[BehaviorState('Ready', initial=True)]))
    write_generated_files(tmp_path, generate_python_from_aadl(package))
    script = f'''
import sys
sys.path.insert(0, {str(tmp_path)!r})
import builtinnames as model
from typing import get_type_hints
assert model.int is not int and model.list is not list
assert model.IntegerAlias is int
assert get_type_hints(model.Packet) == {{
    'number': int, 'flag': bool, 'text': str, 'items': list[int],
    'pair': tuple[int, bool], 'matrix': list[list[float]],
}}
'''
    result = subprocess.run([sys.executable, '-I', '-c', script], capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr
