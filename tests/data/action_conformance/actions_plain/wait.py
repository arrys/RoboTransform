def execute(state, operations=None):
    variables = state["variables"]
    ports = state["ports"]
    operations = {} if operations is None else operations
    _v1 = 2
    _v2 = float(_v1)
    if _v2 < 0:
        raise ValueError('The duration must not be negative.')
    state["time"] += _v2
