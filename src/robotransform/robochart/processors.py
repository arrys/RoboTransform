from robotransform.robochart.model import Variable


def flatten_variable_list(var_list_obj):
    for variable in var_list_obj.variables:
        variable.modifier = var_list_obj.modifier
    return var_list_obj.variables


def flatten_variables(owner):
    owner.variables = [
        variable
        for declaration in owner.variables
        for variable in (declaration if isinstance(declaration, list) else [declaration])
    ]
    return owner


def convert_variable_no_init(variable_no_init):
    return Variable(
        name=variable_no_init.name,
        type=variable_no_init.type,
        initial=None,
        parent=variable_no_init.parent
    )


processors = {
    "ControllerDef": flatten_variables,
    "Interface": flatten_variables,
    "OperationDef": flatten_variables,
    "RoboticPlatformDef": flatten_variables,
    "StateMachineDef": flatten_variables,
    "VariableList": flatten_variable_list,
    "VariableNoInit": convert_variable_no_init,
}
