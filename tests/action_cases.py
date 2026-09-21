"""Action witnesses with independently specified observable effects."""
from dataclasses import dataclass, field


@dataclass(frozen=True)
class ActionCase:
    id: str
    robochart: str
    inputs: dict = field(default_factory=dict)
    variables: dict = field(default_factory=dict)
    ports: dict = field(default_factory=dict)
    calls: list = field(default_factory=list)
    time: float = 0
    resets: dict = field(default_factory=dict)
    error: str | None = None


CASES = [
    ActionCase('skip', 'skip'),
    ActionCase('assignment', 'awaitingAdaptation = false',
               {'variables': {'awaitingAdaptation': True}}, {'awaitingAdaptation': False}),
    ActionCase('sequence_order', 'x = x + 1; y = x + 1',
               {'variables': {'x': 1, 'y': 0}}, {'x': 2, 'y': 3}),
    ActionCase('indexed_assignment', 'modelScore[model] = modelScore[model] + 1',
               {'variables': {'modelScore': [4, 8], 'model': 2}}, {'modelScore': [4, 9], 'model': 2}),
    ActionCase('invalid_index', 'items[0] = 9',
               {'variables': {'items': [1]}}, {'items': [1]}, error='IndexError'),
    ActionCase('completion_event', 'adaptationCompleted',
               {'ports': {'adaptationCompleted': []}}, ports={'adaptationCompleted': [None]}),
    ActionCase('send_keyword', 'send adaptationCompleted',
               {'ports': {'adaptationCompleted': []}}, ports={'adaptationCompleted': [None]}),
    ActionCase('navigation_output', 'processedData ! outputData; dataToSend = false',
               {'variables': {'outputData': [1, 2], 'dataToSend': True}, 'ports': {'processedData': []}},
               {'outputData': [1, 2], 'dataToSend': False}, {'processedData': [[1, 2]]}),
    ActionCase('navigation_receive_send', 'get_directions; directions?directions_var; spinConfig!directions_var',
               {'variables': {'directions_var': None},
                'ports': {'get_directions': [], 'directions': [[2, 8], [3, 9]], 'spinConfig': []}},
               {'directions_var': [2, 8]},
               {'get_directions': [None], 'directions': [[3, 9]], 'spinConfig': [[2, 8]]}),
    ActionCase('operation', 'switchModel(newModel_var)',
               {'variables': {'newModel_var': 2}, 'operations': ['switchModel']},
               {'newModel_var': 2}, calls=[['switchModel', [2]]]),
    ActionCase('unbound_operation', 'switchModel(2)', error='ValueError'),
    ActionCase('missing_port', 'missing', error='ValueError'),
    ActionCase('wait', 'wait(2)', time=2),
    ActionCase('negative_wait', 'wait(-1)', error='ValueError'),
    ActionCase('reset_clock', 'wait(2); #timer; wait(3)', time=5, resets={'timer': 2}),
    ActionCase('deadline_boundary', '(wait(1); wait(1)) <{2}', time=2),
    ActionCase('deadline_exceeded', '(wait(1); wait(2)) <{2}', time=3, error='TimeoutError'),
    ActionCase('untaken_branch', 'if false then missingOperation() end'),
    ActionCase('nested_branch', 'if true then if false then x = 1 else x = 2 end else x = 3 end',
               {'variables': {'x': 0}}, {'x': 2}),
]

for ready in (False, True):
    CASES.append(ActionCase(
        f'navigation_conditional_{ready}',
        'if dataToSend then processedData ! outputData; dataToSend = false else skip end',
        {'variables': {'dataToSend': ready, 'outputData': 7}, 'ports': {'processedData': []}},
        {'dataToSend': False, 'outputData': 7}, {'processedData': [7] if ready else []},
    ))
