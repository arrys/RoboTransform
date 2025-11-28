from robotransform.concepts import Variable


def flatten_product_type(product_type):
    product_type.types = list(product_type.types)
    return product_type


def flatten_function_type(function_type):
    current = function_type
    linear = []

    while current is not None:
        linear.append(current.source)
        current = current.target

    function_type.source_chain = linear[:-1]
    function_type.final_target = linear[-1]
    return function_type


def flatten_variable_list(var_list_obj):
    flat_vars = []
    for variable in var_list_obj.variables:
        variable.modifier = var_list_obj.modifier
        flat_vars.append(variable)
    assert(len(flat_vars) == 1) # TODO Is this always the case?
    return flat_vars[0]


def convert_variable_no_init(variable_no_init):
    return Variable(
        name=variable_no_init.name,
        type=variable_no_init.type,
        initial=None,
        parent=variable_no_init.parent
    )
