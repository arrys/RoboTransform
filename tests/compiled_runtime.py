"""Construct runtime test fixtures through the production generation stage."""
from robotransform.aadl import BehaviorAction, BehaviorGuard
from robotransform.aadl_to_python import _action_literal, _expression_callable, _guard_literal


def compiled_action(namespace, *args, **kwargs):
    return eval(_action_literal(BehaviorAction(*args, **kwargs)), namespace)


def compiled_guard(namespace, *args, **kwargs):
    return eval(_guard_literal(BehaviorGuard(*args, **kwargs)), namespace)


def compiled_transition(namespace, *args, **kwargs):
    values = list(args)
    if len(values) > 2 and isinstance(values[2], str):
        values[2] = compiled_guard(namespace, values[2])
    if isinstance(kwargs.get('guard'), str):
        kwargs['guard'] = compiled_guard(namespace, kwargs['guard'])
    if isinstance(kwargs.get('deadline'), str):
        kwargs['deadline'] = eval(_expression_callable(kwargs['deadline']), namespace)
    return namespace['Transition'](*values, **kwargs)
