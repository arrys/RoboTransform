def execute(state, operations=None):
    variables = state["variables"]
    ports = state["ports"]
    operations = {} if operations is None else operations
    _v1 = 9
    _v2 = variables['items']
    _v3 = 0
    if isinstance(_v2, (list, tuple, str)):
        if isinstance(_v3, int) and not isinstance(_v3, bool):
            if _v3 < 1:
                raise IndexError('The sequence index must be greater than zero.')
            _v3 -= 1
    _v2[_v3] = _v1
