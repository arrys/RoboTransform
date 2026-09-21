def execute(state, operations=None):
    variables = state["variables"]
    ports = state["ports"]
    operations = {} if operations is None else operations
    if 'adaptationCompleted' not in ports:
        raise ValueError("The event port 'adaptationCompleted' does not exist.")
    ports['adaptationCompleted'].append(None)
