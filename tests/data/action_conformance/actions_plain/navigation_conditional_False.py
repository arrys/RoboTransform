def execute(state, operations=None):
    variables = state["variables"]
    ports = state["ports"]
    operations = {} if operations is None else operations
    _v1 = variables['dataToSend']
    if _v1:
        _v2 = variables['outputData']
        if 'processedData' not in ports:
            raise ValueError("The event port 'processedData' does not exist.")
        ports['processedData'].append(_v2)
        _v3 = False
        variables['dataToSend'] = _v3
    else:
        pass
