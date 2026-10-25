"""Statement witnesses with independent expectations and finite oracle types."""
from dataclasses import dataclass, field


@dataclass(frozen=True)
class StatementCase:
    id: str
    source: str
    inputs: dict
    types: dict
    expected: dict
    events: dict = field(default_factory=dict)
    expected_events: list = field(default_factory=list)
    datatypes: dict = field(default_factory=dict)
    domains: dict = field(default_factory=dict)


CASES = []


def add(name, source, inputs, types, expected, **context):
    CASES.append(StatementCase(name, source, inputs, types, expected, **context))


# Descending, equal and ascending bounds, including negative endpoints.
for a in (-3, 0, 2, 7):
    for b in (-3, 0, 2, 7):
        add(f'range_assignment/c{len(CASES):02d}', 'found = a in {a to b}',
            {'a': a, 'b': b, 'found': False}, {'a': 'int', 'b': 'int', 'found': 'boolean'},
            {'a': a, 'b': b, 'found': a <= b})
for q in (-2, -1, 0, 1, 2):
    add(f'range_membership/c{q + 2}', 'found = q in {-1 to 1}',
        {'q': q, 'found': False}, {'q': 'int', 'found': 'boolean'},
        {'q': q, 'found': -1 <= q <= 1})

for x in (-2, 0, 2):
    add(f'no_else/c{x + 2}', 'if x > 0 then y = x end',
        {'x': x, 'y': 7}, {'x': 'int', 'y': 'int'}, {'x': x, 'y': x if x > 0 else 7})
    add(f'nested_branch/c{x + 2}',
        'if x < 0 then y = -1 else if x == 0 then y = 0 else y = 1 end end',
        {'x': x, 'y': 7}, {'x': 'int', 'y': 'int'}, {'x': x, 'y': (x > 0) - (x < 0)})
for left in (False, True):
    for right in (False, True):
        add(f'boolean_update/c{int(left)}{int(right)}',
            r'flag = left /\ not right; left = not left; right = left \/ right',
            {'left': left, 'right': right, 'flag': False},
            {'left': 'boolean', 'right': 'boolean', 'flag': 'boolean'},
            {'left': not left, 'right': not left or right, 'flag': left and not right})

add('assignment_order/swap', 'tmp = x; x = y; y = tmp',
    {'x': -2, 'y': 3, 'tmp': 0}, {'x': 'int', 'y': 'int', 'tmp': 'int'},
    {'x': 3, 'y': -2, 'tmp': -2})
add('assignment_order/repeated', 'x = x + 1; x = x * 2; y = x - y',
    {'x': -2, 'y': 3}, {'x': 'int', 'y': 'int'}, {'x': -2, 'y': -5})
add('assignment_order/grouped', '(x = 2; (y = x + 1; x = y + 1)); y = x + y',
    {'x': 0, 'y': 0}, {'x': 'int', 'y': 'int'}, {'x': 4, 'y': 7})
add('assignment_order/skip', 'skip; x = x + 1; skip; x = x + 1',
    {'x': 0}, {'x': 'int'}, {'x': 2})

for index in (1, 2, 3):
    before = [-1, 0, 1]
    after = before.copy()
    after[index - 1] += 1
    add(f'indexed_write/c{index}', f'items[{index}] = items[{index}] + 1; picked = items[{index}]',
        {'items': before, 'picked': 0}, {'items': 'Seq(int)', 'picked': 'int'},
        {'items': after, 'picked': after[index - 1]},
        domains={'sequence_length': 3})
add('indexed_write/dependent', 'items[1] = items[2]; items[2] = items[1] + 1',
    {'items': [1, 2]}, {'items': 'Seq(int)'}, {'items': [2, 3]},
    domains={'sequence_length': 2})
for flag in (False, True):
    add(f'conditional_write/c{int(flag)}',
        'if flag then items[1] = 7 else items[2] = 8 end',
        {'flag': flag, 'items': [1, 2]}, {'flag': 'boolean', 'items': 'Seq(int)'},
        {'flag': flag, 'items': [7, 2] if flag else [1, 8]},
        domains={'sequence_length': 2})
for source, result, name in [('items = <>', [], 'empty'), ('items = items ^ <3>', [1, 2, 3], 'append')]:
    add(f'sequence_replace/{name}', source, {'items': [1, 2]}, {'items': 'Seq(int)'},
        {'items': result}, domains={'values': {'Seq(int)': [[1, 2], result]}})
add('sequence_replace/guarded_append', 'if size(items) < 3 then items = items ^ <1> end',
    {'items': [0]}, {'items': 'Seq(int)'}, {'items': [0, 1]}, domains={'sequence_length': 3})

for flag in (False, True):
    add(f'conditional_event/c{int(flag)}', 'if flag then sent ! x else ignored end; done',
        {'flag': flag, 'x': 3}, {'flag': 'boolean', 'x': 'int'}, {'flag': flag, 'x': 3},
        events={'sent': 'int', 'ignored': None, 'done': None},
        expected_events=([{'event': 'sent', 'value': 3}] if flag else [{'event': 'ignored'}]) + [{'event': 'done'}])
add('event_values/before_after', 'sent ! x; x = x + 1; sent ! x; done',
    {'x': 2}, {'x': 'int'}, {'x': 3}, events={'sent': 'int', 'done': None},
    expected_events=[{'event': 'sent', 'value': 2}, {'event': 'sent', 'value': 3}, {'event': 'done'}])
add('event_values/interleaved', 'first; second; first', {'marker': 0}, {'marker': 'int'}, {'marker': 0},
    events={'first': None, 'second': None},
    expected_events=[{'event': 'first'}, {'event': 'second'}, {'event': 'first'}])

for x in (-1, 2):
    old = {'value': x, 'other': 4}
    new = {'value': x + 1, 'other': 4}
    add(f'record_field/c{x + 1}', 'box.value = box.value + 1; picked = box.other',
        {'box': old, 'picked': 0}, {'box': 'Box', 'picked': 'int'}, {'box': new, 'picked': 4},
        datatypes={'Box': [['value', 'int'], ['other', 'int']]})
