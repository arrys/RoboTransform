def type_to_port(type: str) -> str:
    typename = str(type)
    data_types = {"int", "integer", "real", "float", "double", "string"}
    mixed_types = {"event_data", "event data"}

    if typename in data_types:
        return "data"
    if typename in mixed_types:
        return "event data"
    return "data"
