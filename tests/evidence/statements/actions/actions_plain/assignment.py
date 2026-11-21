def execute(state, operations=None):
    variables = state["variables"]
    ports = state["ports"]
    operations = {} if operations is None else operations
    _v1 = False
    variables['awaitingAdaptation'] = _v1
