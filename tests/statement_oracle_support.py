"""Observe statement effects through generated rpclpy nodes and their native APIs."""
from .native_statements import observe_statement


def observe(case):
    code, result = observe_statement(case.source, case.inputs, types=case.types,
                                     events=case.events, datatypes=case.datatypes)
    if result['error']:
        raise AssertionError(f"{case.id}: {result['error']}")
    return code, {'state': result['state'], 'events': result['events']}
