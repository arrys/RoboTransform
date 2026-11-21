def execute(state, operations=None):
    variables = state["variables"]
    ports = state["ports"]
    operations = {} if operations is None else operations
    _v1 = 1
    _v2 = -_v1
    _v3 = float(_v2)
    if _v3 < 0:
        raise ValueError('The duration must not be negative.')
    state["time"] += _v3
