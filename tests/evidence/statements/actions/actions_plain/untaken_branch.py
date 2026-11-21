def execute(state, operations=None):
    variables = state["variables"]
    ports = state["ports"]
    operations = {} if operations is None else operations
    _v1 = False
    if _v1:
        _v2 = operations.get('missingOperation')
        if not callable(_v2):
            raise ValueError('The operation is not bound.')
        _v2()
