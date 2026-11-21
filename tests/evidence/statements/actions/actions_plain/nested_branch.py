def execute(state, operations=None):
    variables = state["variables"]
    ports = state["ports"]
    operations = {} if operations is None else operations
    _v1 = True
    if _v1:
        _v2 = False
        if _v2:
            _v3 = 1
            variables['x'] = _v3
        else:
            _v4 = 2
            variables['x'] = _v4
    else:
        _v5 = 3
        variables['x'] = _v5
