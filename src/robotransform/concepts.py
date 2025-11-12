from typing import Type as ClassType, Any, List


class ControllerDef:
    def __init__(self, name, uses, provides, requires, connections, machines, events, operations, variables,
                 parent: Any):
        self.name = name
        self.uses = uses
        self.provides = provides
        self.requires = requires
        self.connections = connections
        self.machines = machines
        self.events = events
        self.operations = operations
        self.variables = variables

    def __repr__(self):
        use_count = len(self.uses)
        provide_count = len(self.provides)
        require_count = len(self.requires)
        connection_count = len(self.connections)
        machine_count = len(self.machines)
        event_count = len(self.events)
        operation_count = len(self.operations)
        variable_count = len(self.variables)
        return f"{self.name}: ({use_count} uses), ({provide_count} provides), ({require_count} requires), ({connection_count} connections), ({machine_count} machines, ({event_count} events), ({operation_count} operations), ({variable_count} variables)"


class RCPackage:
    def __init__(self, name, imports, controllers: List[ControllerDef], modules, functions, types, machines, interfaces,
                 robots, operations):
        self.name = name
        self.imports = imports
        self.controllers = controllers
        self.modules = modules
        self.functions = functions
        self.types = types
        self.machines = machines
        self.interfaces = interfaces
        self.robots = robots
        self.operations = operations

    def __repr__(self):
        import_count = len(self.imports)
        controller_count = len(self.controllers)
        module_count = len(self.modules)
        return f"{self.name}: ({import_count} imports), ({controller_count} controllers), ({module_count} modules)"


class QualifiedName:
    def __init__(self, parts: List[str], parent: Any):
        self.parts = parts

    def __repr__(self):
        return "".join(self.parts)


class StateMachineDef:
    def __init__(self, name, interfaces, provides, requires, variables, events, nodes, transitions, clocks,
                 parent: Any):
        self.name = name
        self.nodes = nodes
        self.transitions = transitions


class Transition:
    def __init__(self, name, source, target, trigger, reset, deadline, condition, action, parent: Any):
        self.name = name
        self.source = source
        self.target = target


class QualifiedNameWithWildcard:
    def __init__(self, name, parent: Any):
        self.name = name

    def __repr__(self):
        return str(self.name) + "::*"


class Import:
    def __init__(self, name, parent: Any):
        self.name = name

    def __repr__(self):
        return str(self.name)


class RelationType:
    def __init__(self, source, target, parent: Any):
        self.source = source
        self.target = target

    def __repr__(self):
        return f"{self.source} -> {self.target}"


class FunctionType:
    def __init__(self, source, target, parent: Any):
        self.source = source
        self.target = target

    def __repr__(self):
        return f"{self.source} -> {self.target}"


class ProductType:
    def __init__(self, types, parent: Any):
        self.types = types

    def __repr__(self):
        return f"{self.types}"


class Event:
    def __init__(self, name: str, broadcast: bool, event_type, parent: Any):
        self.name = name
        self.broadcast = broadcast
        self.type = event_type

    def __repr__(self):
        return f"Event: {self.name} {self.broadcast, self.type}"


def all_concepts() -> List[ClassType]:
    import inspect
    return [
        obj for _, obj in globals().items()
        if inspect.isclass(obj) and obj.__module__ == __name__
    ]
