def execute(state, operations=None):
    variables = state["variables"]
    ports = state["ports"]
    operations = {} if operations is None else operations
    if 'missing' not in ports:
        raise ValueError("The event port 'missing' does not exist.")
    ports['missing'].append(None)
