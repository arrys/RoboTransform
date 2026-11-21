def execute(state, operations=None):
    variables = state["variables"]
    ports = state["ports"]
    operations = {} if operations is None else operations
    _v1 = 2
    _v2 = float(_v1)
    if _v2 < 0:
        raise ValueError('The duration must not be negative.')
    state["time"] += _v2
    state["resets"]['timer'] = state["time"]
    _v3 = 3
    _v4 = float(_v3)
    if _v4 < 0:
        raise ValueError('The duration must not be negative.')
    state["time"] += _v4
