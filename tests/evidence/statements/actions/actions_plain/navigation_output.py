def execute(state, operations=None):
    variables = state["variables"]
    ports = state["ports"]
    operations = {} if operations is None else operations
    _v1 = variables['outputData']
    if 'processedData' not in ports:
        raise ValueError("The event port 'processedData' does not exist.")
    ports['processedData'].append(_v1)
    _v2 = False
    variables['dataToSend'] = _v2
