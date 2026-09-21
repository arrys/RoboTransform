def execute(state, operations=None):
    variables = state["variables"]
    ports = state["ports"]
    operations = {} if operations is None else operations
    _v1 = 2
    _v2 = float(_v1)
    _v3 = state["time"]
    _v4 = 1
    _v5 = float(_v4)
    if _v5 < 0:
        raise ValueError('The duration must not be negative.')
    state["time"] += _v5
    _v6 = 1
    _v7 = float(_v6)
    if _v7 < 0:
        raise ValueError('The duration must not be negative.')
    state["time"] += _v7
    if state["time"] - _v3 > _v2:
        raise TimeoutError('The action exceeded its deadline.')
