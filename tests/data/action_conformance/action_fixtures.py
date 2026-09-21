"""Portable fixtures: all action semantics come from the supplied runtime."""
from copy import deepcopy


def run_plain_action(code, inputs):
    inputs = deepcopy(inputs)
    state = {'variables': inputs.get('variables', {}), 'ports': inputs.get('ports', {}),
             'time': 0.0, 'resets': {}}
    variable_names = list(state['variables'])
    calls = []
    operations = {}
    for name in inputs.get('operations', []):
        def operation(*args, operation_name=name):
            calls.append([operation_name, list(args)])
        operations[name] = operation
    namespace = {}
    exec(compile(code, '<plain action case>', 'exec'), namespace)
    execute = namespace['execute']
    error = None
    try:
        execute(state, operations)
    except Exception as exc:
        error = type(exc).__name__
    return {**state, 'variables': {name: state['variables'][name] for name in variable_names},
            'calls': calls, 'error': error}


def run_action(code, inputs, runtime):
    inputs = deepcopy(inputs)
    machine = runtime.ThreadStateMachine('Ready', [])
    variables = inputs.get('variables', {})
    ports = inputs.get('ports', {})
    calls = []
    for name, value in variables.items():
        setattr(machine, name, value)
    for name, queue in ports.items():
        setattr(machine, name, runtime.EventPort(name, queue))
    for name in inputs.get('operations', []):
        def operation(*args, operation_name=name):
            calls.append([operation_name, list(args)])
        setattr(machine, name, operation)
    # Compilation failures must fail the harness, not become expected runtime errors.
    namespace = {}
    exec(compile(code, '<action case>', 'exec'), namespace)
    execute = namespace['execute']
    error = None
    try:
        execute(machine)
    except Exception as exc:
        error = type(exc).__name__
    return {
        'variables': {name: getattr(machine, name) for name in variables},
        'ports': {name: getattr(machine, name).queue for name in ports},
        'calls': calls, 'time': machine.clock.now(),
        'resets': machine._clock_resets, 'error': error,
    }
