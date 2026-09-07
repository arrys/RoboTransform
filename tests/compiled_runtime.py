"""Construct runtime fixtures from structural models through production generation."""
from robotransform.aadl_to_python import _action_literal, _expression_callable, _guard_literal


def compiled_action(namespace, action):
    return eval(_action_literal(action), namespace)


def compiled_guard(namespace, guard):
    return eval(_guard_literal(guard), namespace)


def compiled_transition(namespace, *args, **kwargs):
    if isinstance(kwargs.get('deadline'), str):
        kwargs['deadline'] = eval(_expression_callable(kwargs['deadline']), namespace)
    return namespace['Transition'](*args, **kwargs)


def runtime_namespace():
    from robotransform.runtime import components, expressions
    return {**vars(expressions), **vars(components)}
