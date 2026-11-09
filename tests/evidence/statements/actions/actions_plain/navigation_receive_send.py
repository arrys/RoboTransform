def execute(state, operations=None):
    variables = state["variables"]
    ports = state["ports"]
    operations = {} if operations is None else operations
    if 'get_directions' not in ports:
        raise ValueError("The event port 'get_directions' does not exist.")
    ports['get_directions'].append(None)
    if 'directions' not in ports:
        raise ValueError("The event port 'directions' does not exist.")
    _v1 = ports['directions'].pop(0) if ports['directions'] else None
    variables['directions_var'] = _v1
    _v2 = variables['directions_var']
    if 'spinConfig' not in ports:
        raise ValueError("The event port 'spinConfig' does not exist.")
    ports['spinConfig'].append(_v2)
