"""Definition of meta model 'robochart'."""
from functools import partial
import pyecore.ecore as Ecore
from pyecore.ecore import *


name = 'robochart'
nsURI = 'http://www.robocalc.circus/RoboChart'
nsPrefix = 'robochart'

eClass = EPackage(name=name, nsURI=nsURI, nsPrefix=nsPrefix)

eClassifiers = {}
getEClassifier = partial(Ecore.getEClassifier, searchspace=eClassifiers)
VariableModifier = EEnum('VariableModifier', literals=['VAR', 'CONST'])

CommunicationType = EEnum('CommunicationType', literals=['SIMPLE', 'INPUT', 'OUTPUT', 'SYNC'])


class BasicPackage(EObject, metaclass=MetaEClass):

    name = EAttribute(eType=EString, unique=True, derived=False, changeable=True)
    imports = EReference(ordered=False, unique=True, containment=True, derived=False, upper=-1)

    def __init__(self, *, name=None, imports=None):
        # if kwargs:
        #    raise AttributeError('unexpected arguments: {}'.format(kwargs))

        super().__init__()

        if name is not None:
            self.name = name

        if imports:
            self.imports.extend(imports)


class Import(EObject, metaclass=MetaEClass):

    importedNamespace = EAttribute(eType=EString, unique=True, derived=False, changeable=True)

    def __init__(self, *, importedNamespace=None):
        # if kwargs:
        #    raise AttributeError('unexpected arguments: {}'.format(kwargs))

        super().__init__()

        if importedNamespace is not None:
            self.importedNamespace = importedNamespace


@abstract
class NamedElement(EObject, metaclass=MetaEClass):

    name = EAttribute(eType=EString, unique=True, derived=False, changeable=True)

    def __init__(self, *, name=None):
        # if kwargs:
        #    raise AttributeError('unexpected arguments: {}'.format(kwargs))

        super().__init__()

        if name is not None:
            self.name = name


@abstract
class Type(EObject, metaclass=MetaEClass):
    """Types"""

    def __init__(self):
        # if kwargs:
        #    raise AttributeError('unexpected arguments: {}'.format(kwargs))

        super().__init__()


class VariableList(EObject, metaclass=MetaEClass):
    """Variables"""
    modifier = EAttribute(eType=VariableModifier, unique=True, derived=False, changeable=True)
    vars = EReference(ordered=False, unique=True, containment=True, derived=False, upper=-1)

    def __init__(self, *, modifier=None, vars=None):
        # if kwargs:
        #    raise AttributeError('unexpected arguments: {}'.format(kwargs))

        super().__init__()

        if modifier is not None:
            self.modifier = modifier

        if vars:
            self.vars.extend(vars)


@abstract
class Reference(EObject, metaclass=MetaEClass):
    """The Reference class identifies reference constructs"""

    def __init__(self):
        # if kwargs:
        #    raise AttributeError('unexpected arguments: {}'.format(kwargs))

        super().__init__()


@abstract
class BasicContext(EObject, metaclass=MetaEClass):

    variableList = EReference(ordered=False, unique=True, containment=True, derived=False, upper=-1)
    operations = EReference(ordered=False, unique=True, containment=True, derived=False, upper=-1)
    events = EReference(ordered=False, unique=True, containment=True, derived=False, upper=-1)
    clocks = EReference(ordered=False, unique=True, containment=True, derived=False, upper=-1)

    def __init__(self, *, variableList=None, operations=None, events=None, clocks=None):
        # if kwargs:
        #    raise AttributeError('unexpected arguments: {}'.format(kwargs))

        super().__init__()

        if variableList:
            self.variableList.extend(variableList)

        if operations:
            self.operations.extend(operations)

        if events:
            self.events.extend(events)

        if clocks:
            self.clocks.extend(clocks)


@abstract
class NodeContainer(EObject, metaclass=MetaEClass):

    nodes = EReference(ordered=False, unique=True, containment=True, derived=False, upper=-1)
    transitions = EReference(ordered=False, unique=True, containment=True, derived=False, upper=-1)

    def __init__(self, *, nodes=None, transitions=None):
        # if kwargs:
        #    raise AttributeError('unexpected arguments: {}'.format(kwargs))

        super().__init__()

        if nodes:
            self.nodes.extend(nodes)

        if transitions:
            self.transitions.extend(transitions)


class Communication(EObject, metaclass=MetaEClass):

    _type = EAttribute(eType=CommunicationType, unique=True, derived=False, changeable=True)
    event = EReference(ordered=True, unique=True, containment=False, derived=False)
    _from = EReference(ordered=True, unique=True, containment=False, derived=False)
    _predicate = EReference(ordered=True, unique=True, containment=True, derived=False)
    parameter = EReference(ordered=True, unique=True, containment=False, derived=False)
    value = EReference(ordered=True, unique=True, containment=True, derived=False)

    def __init__(self, *, event=None, _from=None, _predicate=None, parameter=None, value=None, _type=None):
        # if kwargs:
        #    raise AttributeError('unexpected arguments: {}'.format(kwargs))

        super().__init__()

        if _type is not None:
            self._type = _type

        if event is not None:
            self.event = event

        if _from is not None:
            self._from = _from

        if _predicate is not None:
            self._predicate = _predicate

        if parameter is not None:
            self.parameter = parameter

        if value is not None:
            self.value = value


@abstract
class Action(EObject, metaclass=MetaEClass):
    """Actions"""
    action = EReference(ordered=True, unique=True, containment=True, derived=False)

    def __init__(self, *, action=None):
        # if kwargs:
        #    raise AttributeError('unexpected arguments: {}'.format(kwargs))

        super().__init__()

        if action is not None:
            self.action = action


class Connection(EObject, metaclass=MetaEClass):

    async_ = EAttribute(eType=EBoolean, unique=True, derived=False, changeable=True)
    bidirec = EAttribute(eType=EBoolean, unique=True, derived=False, changeable=True)
    from_ = EReference(ordered=True, unique=True, containment=False, derived=False)
    to = EReference(ordered=True, unique=True, containment=False, derived=False)
    efrom = EReference(ordered=True, unique=True, containment=False, derived=False)
    eto = EReference(ordered=True, unique=True, containment=False, derived=False)

    def __init__(self, *, from_=None, to=None, efrom=None, eto=None, async_=None, bidirec=None):
        # if kwargs:
        #    raise AttributeError('unexpected arguments: {}'.format(kwargs))

        super().__init__()

        if async_ is not None:
            self.async_ = async_

        if bidirec is not None:
            self.bidirec = bidirec

        if from_ is not None:
            self.from_ = from_

        if to is not None:
            self.to = to

        if efrom is not None:
            self.efrom = efrom

        if eto is not None:
            self.eto = eto


@abstract
class Statement(EObject, metaclass=MetaEClass):
    """Statements"""

    def __init__(self):
        # if kwargs:
        #    raise AttributeError('unexpected arguments: {}'.format(kwargs))

        super().__init__()


@abstract
class Expression(EObject, metaclass=MetaEClass):
    """Expression"""

    def __init__(self):
        # if kwargs:
        #    raise AttributeError('unexpected arguments: {}'.format(kwargs))

        super().__init__()


@abstract
class Assignable(EObject, metaclass=MetaEClass):
    """Assignable"""

    def __init__(self):
        # if kwargs:
        #    raise AttributeError('unexpected arguments: {}'.format(kwargs))

        super().__init__()


@abstract
class ConnectionNode(EObject, metaclass=MetaEClass):

    def __init__(self):
        # if kwargs:
        #    raise AttributeError('unexpected arguments: {}'.format(kwargs))

        super().__init__()


@abstract
class NamedExpression(EObject, metaclass=MetaEClass):

    def __init__(self):
        # if kwargs:
        #    raise AttributeError('unexpected arguments: {}'.format(kwargs))

        super().__init__()


class FieldDefinition(EObject, metaclass=MetaEClass):

    field = EReference(ordered=True, unique=True, containment=False, derived=False)
    value = EReference(ordered=True, unique=True, containment=True, derived=False)

    def __init__(self, *, field=None, value=None):
        # if kwargs:
        #    raise AttributeError('unexpected arguments: {}'.format(kwargs))

        super().__init__()

        if field is not None:
            self.field = field

        if value is not None:
            self.value = value


class RCPackage(BasicPackage):

    interfaces = EReference(ordered=False, unique=True, containment=True, derived=False, upper=-1)
    robots = EReference(ordered=False, unique=True, containment=True, derived=False, upper=-1)
    types = EReference(ordered=False, unique=True, containment=True, derived=False, upper=-1)
    machines = EReference(ordered=False, unique=True, containment=True, derived=False, upper=-1)
    controllers = EReference(ordered=False, unique=True, containment=True, derived=False, upper=-1)
    modules = EReference(ordered=False, unique=True, containment=True, derived=False, upper=-1)
    operations = EReference(ordered=False, unique=True, containment=True, derived=False, upper=-1)
    functions = EReference(ordered=False, unique=True, containment=True, derived=False, upper=-1)

    def __init__(self, *, interfaces=None, robots=None, types=None, machines=None, controllers=None, modules=None, operations=None, functions=None, **kwargs):

        super().__init__(**kwargs)

        if interfaces:
            self.interfaces.extend(interfaces)

        if robots:
            self.robots.extend(robots)

        if types:
            self.types.extend(types)

        if machines:
            self.machines.extend(machines)

        if controllers:
            self.controllers.extend(controllers)

        if modules:
            self.modules.extend(modules)

        if operations:
            self.operations.extend(operations)

        if functions:
            self.functions.extend(functions)


@abstract
class TypeDecl(NamedElement):
    """Definition of type declarations"""

    def __init__(self, **kwargs):

        super().__init__(**kwargs)


@abstract
class TypedNamedElement(NamedElement):

    type = EReference(ordered=True, unique=True, containment=True, derived=False)

    def __init__(self, *, type=None, **kwargs):

        super().__init__(**kwargs)

        if type is not None:
            self.type = type


class ProductType(Type):
    """The order of types in a product type is important. It seems ecore ignores the
ordered attribute, but I decided to keep it here for documentation purposes."""
    types = EReference(ordered=True, unique=True, containment=True, derived=False, upper=-1)

    def __init__(self, *, types=None, **kwargs):

        super().__init__(**kwargs)

        if types:
            self.types.extend(types)


class RelationType(Type):

    domain = EReference(ordered=True, unique=True, containment=True, derived=False)
    range = EReference(ordered=True, unique=True, containment=True, derived=False)

    def __init__(self, *, domain=None, range=None, **kwargs):

        super().__init__(**kwargs)

        if domain is not None:
            self.domain = domain

        if range is not None:
            self.range = range


class SetType(Type):

    domain = EReference(ordered=True, unique=True, containment=True, derived=False)

    def __init__(self, *, domain=None, **kwargs):

        super().__init__(**kwargs)

        if domain is not None:
            self.domain = domain


class TypeRef(Type):

    ref = EReference(ordered=True, unique=True, containment=False, derived=False)

    def __init__(self, *, ref=None, **kwargs):

        super().__init__(**kwargs)

        if ref is not None:
            self.ref = ref


class AnyType(Type):
    """The class AnyType represents generics"""
    identifier = EAttribute(eType=EString, unique=True, derived=False, changeable=True)

    def __init__(self, *, identifier=None, **kwargs):

        super().__init__(**kwargs)

        if identifier is not None:
            self.identifier = identifier


class Event(NamedElement):
    """Events"""
    broadcast = EAttribute(eType=EBoolean, unique=True, derived=False, changeable=True)
    type = EReference(ordered=True, unique=True, containment=True, derived=False)

    def __init__(self, *, type=None, broadcast=None, **kwargs):

        super().__init__(**kwargs)

        if broadcast is not None:
            self.broadcast = broadcast

        if type is not None:
            self.type = type


class OperationSig(NamedElement):
    """Operations"""
    terminates = EAttribute(eType=EBoolean, unique=True, derived=False, changeable=True)
    parameters = EReference(ordered=True, unique=True, containment=True, derived=False, upper=-1)
    preconditions = EReference(ordered=False, unique=True,
                               containment=True, derived=False, upper=-1)
    postconditions = EReference(ordered=False, unique=True,
                                containment=True, derived=False, upper=-1)

    def __init__(self, *, terminates=None, parameters=None, preconditions=None, postconditions=None, **kwargs):

        super().__init__(**kwargs)

        if terminates is not None:
            self.terminates = terminates

        if parameters:
            self.parameters.extend(parameters)

        if preconditions:
            self.preconditions.extend(preconditions)

        if postconditions:
            self.postconditions.extend(postconditions)


@abstract
class Context(BasicContext):

    pInterfaces = EReference(ordered=False, unique=False,
                             containment=False, derived=False, upper=-1)
    rInterfaces = EReference(ordered=False, unique=False,
                             containment=False, derived=False, upper=-1)
    interfaces = EReference(ordered=False, unique=False, containment=False, derived=False, upper=-1)

    def __init__(self, *, pInterfaces=None, rInterfaces=None, interfaces=None, **kwargs):

        super().__init__(**kwargs)

        if pInterfaces:
            self.pInterfaces.extend(pInterfaces)

        if rInterfaces:
            self.rInterfaces.extend(rInterfaces)

        if interfaces:
            self.interfaces.extend(interfaces)


class Clock(NamedElement):

    def __init__(self, **kwargs):

        super().__init__(**kwargs)


@abstract
class Node(NamedElement):

    def __init__(self, **kwargs):

        super().__init__(**kwargs)


class Transition(NamedElement):

    source = EReference(ordered=True, unique=True, containment=False, derived=False)
    target = EReference(ordered=True, unique=True, containment=False, derived=False)
    trigger = EReference(ordered=True, unique=True, containment=True, derived=False)
    deadline = EReference(ordered=True, unique=True, containment=True, derived=False)
    condition = EReference(ordered=True, unique=True, containment=True, derived=False)
    action = EReference(ordered=True, unique=True, containment=True, derived=False)
    probability = EReference(ordered=True, unique=True, containment=True, derived=False)
    reset = EReference(ordered=True, unique=True, containment=True, derived=False, upper=-1)

    def __init__(self, *, source=None, target=None, trigger=None, deadline=None, condition=None, action=None, probability=None, reset=None, **kwargs):

        super().__init__(**kwargs)

        if source is not None:
            self.source = source

        if target is not None:
            self.target = target

        if trigger is not None:
            self.trigger = trigger

        if deadline is not None:
            self.deadline = deadline

        if condition is not None:
            self.condition = condition

        if action is not None:
            self.action = action

        if probability is not None:
            self.probability = probability

        if reset:
            self.reset.extend(reset)


class EntryAction(Action):

    def __init__(self, **kwargs):

        super().__init__(**kwargs)


class DuringAction(Action):

    def __init__(self, **kwargs):

        super().__init__(**kwargs)


class ExitAction(Action):

    def __init__(self, **kwargs):

        super().__init__(**kwargs)


class RCModule(NamedElement):
    """Modules"""
    connections = EReference(ordered=False, unique=True, containment=True, derived=False, upper=-1)
    nodes = EReference(ordered=False, unique=True, containment=True, derived=False, upper=-1)

    def __init__(self, *, connections=None, nodes=None, **kwargs):

        super().__init__(**kwargs)

        if connections:
            self.connections.extend(connections)

        if nodes:
            self.nodes.extend(nodes)


class TimedStatement(Statement):

    stmt = EReference(ordered=True, unique=True, containment=True, derived=False)
    deadline = EReference(ordered=True, unique=True, containment=True, derived=False)

    def __init__(self, *, stmt=None, deadline=None, **kwargs):

        super().__init__(**kwargs)

        if stmt is not None:
            self.stmt = stmt

        if deadline is not None:
            self.deadline = deadline


class Wait(Statement):

    duration = EReference(ordered=True, unique=True, containment=True, derived=False)

    def __init__(self, *, duration=None, **kwargs):

        super().__init__(**kwargs)

        if duration is not None:
            self.duration = duration


class Skip(Statement):

    def __init__(self, **kwargs):

        super().__init__(**kwargs)


class IfStmt(Statement):
    """The else branch of an if statement is now optional"""
    expression = EReference(ordered=True, unique=True, containment=True, derived=False)
    then = EReference(ordered=True, unique=True, containment=True, derived=False)
    else_ = EReference(ordered=True, unique=True, containment=True, derived=False)

    def __init__(self, *, expression=None, then=None, else_=None, **kwargs):

        super().__init__(**kwargs)

        if expression is not None:
            self.expression = expression

        if then is not None:
            self.then = then

        if else_ is not None:
            self.else_ = else_


class Assignment(Statement):

    left = EReference(ordered=True, unique=True, containment=True, derived=False)
    right = EReference(ordered=True, unique=True, containment=True, derived=False)

    def __init__(self, *, left=None, right=None, **kwargs):

        super().__init__(**kwargs)

        if left is not None:
            self.left = left

        if right is not None:
            self.right = right


class CommunicationStmt(Statement):

    communication = EReference(ordered=True, unique=True, containment=True, derived=False)

    def __init__(self, *, communication=None, **kwargs):

        super().__init__(**kwargs)

        if communication is not None:
            self.communication = communication


class SeqStatement(Statement):

    statements = EReference(ordered=True, unique=True, containment=True, derived=False, upper=-1)

    def __init__(self, *, statements=None, **kwargs):

        super().__init__(**kwargs)

        if statements:
            self.statements.extend(statements)


class ParStmt(Statement):

    stmt = EReference(ordered=True, unique=True, containment=True, derived=False)

    def __init__(self, *, stmt=None, **kwargs):

        super().__init__(**kwargs)

        if stmt is not None:
            self.stmt = stmt


class Call(Statement):

    operation = EReference(ordered=True, unique=True, containment=False, derived=False)
    args = EReference(ordered=True, unique=True, containment=True, derived=False, upper=-1)

    def __init__(self, *, operation=None, args=None, **kwargs):

        super().__init__(**kwargs)

        if operation is not None:
            self.operation = operation

        if args:
            self.args.extend(args)


class ClockReset(Statement):

    clock = EReference(ordered=True, unique=True, containment=False, derived=False)

    def __init__(self, *, clock=None, **kwargs):

        super().__init__(**kwargs)

        if clock is not None:
            self.clock = clock


class ResultExp(Expression):

    def __init__(self, **kwargs):

        super().__init__(**kwargs)


class ArrayExp(Expression):

    value = EReference(ordered=True, unique=True, containment=True, derived=False)
    parameters = EReference(ordered=False, unique=True, containment=True, derived=False, upper=-1)

    def __init__(self, *, value=None, parameters=None, **kwargs):

        super().__init__(**kwargs)

        if value is not None:
            self.value = value

        if parameters:
            self.parameters.extend(parameters)


class ClockExp(Expression):

    clock = EReference(ordered=True, unique=True, containment=False, derived=False)

    def __init__(self, *, clock=None, **kwargs):

        super().__init__(**kwargs)

        if clock is not None:
            self.clock = clock


class StateClockExp(Expression):

    state = EReference(ordered=True, unique=True, containment=False, derived=False)

    def __init__(self, *, state=None, **kwargs):

        super().__init__(**kwargs)

        if state is not None:
            self.state = state


@abstract
class BinaryExpression(Expression):

    left = EReference(ordered=True, unique=True, containment=True, derived=False)
    right = EReference(ordered=True, unique=True, containment=True, derived=False)

    def __init__(self, *, left=None, right=None, **kwargs):

        super().__init__(**kwargs)

        if left is not None:
            self.left = left

        if right is not None:
            self.right = right


@abstract
class QuantifierExpression(Expression):

    variables = EReference(ordered=False, unique=True, containment=True, derived=False, upper=-1)
    suchthat = EReference(ordered=True, unique=True, containment=True, derived=False)
    predicate = EReference(ordered=True, unique=True, containment=True, derived=False)

    def __init__(self, *, variables=None, suchthat=None, predicate=None, **kwargs):

        super().__init__(**kwargs)

        if variables:
            self.variables.extend(variables)

        if suchthat is not None:
            self.suchthat = suchthat

        if predicate is not None:
            self.predicate = predicate


class LambdaExp(Expression):

    variables = EReference(ordered=False, unique=True, containment=True, derived=False, upper=-1)
    suchthat = EReference(ordered=True, unique=True, containment=True, derived=False)
    expression = EReference(ordered=True, unique=True, containment=True, derived=False)

    def __init__(self, *, variables=None, suchthat=None, expression=None, **kwargs):

        super().__init__(**kwargs)

        if variables:
            self.variables.extend(variables)

        if suchthat is not None:
            self.suchthat = suchthat

        if expression is not None:
            self.expression = expression


class IfExpression(Expression):

    condition = EReference(ordered=True, unique=True, containment=True, derived=False)
    ifexp = EReference(ordered=True, unique=True, containment=True, derived=False)
    elseexp = EReference(ordered=True, unique=True, containment=True, derived=False)

    def __init__(self, *, condition=None, ifexp=None, elseexp=None, **kwargs):

        super().__init__(**kwargs)

        if condition is not None:
            self.condition = condition

        if ifexp is not None:
            self.ifexp = ifexp

        if elseexp is not None:
            self.elseexp = elseexp


class LetExpression(Expression):

    declarations = EReference(ordered=False, unique=True, containment=True, derived=False, upper=-1)
    expression = EReference(ordered=True, unique=True, containment=True, derived=False)

    def __init__(self, *, declarations=None, expression=None, **kwargs):

        super().__init__(**kwargs)

        if declarations:
            self.declarations.extend(declarations)

        if expression is not None:
            self.expression = expression


class Not(Expression):

    exp = EReference(ordered=True, unique=True, containment=True, derived=False)

    def __init__(self, *, exp=None, **kwargs):

        super().__init__(**kwargs)

        if exp is not None:
            self.exp = exp


class InExp(Expression):

    member = EReference(ordered=True, unique=True, containment=True, derived=False)
    set = EReference(ordered=True, unique=True, containment=True, derived=False)

    def __init__(self, *, member=None, set=None, **kwargs):

        super().__init__(**kwargs)

        if member is not None:
            self.member = member

        if set is not None:
            self.set = set


class TypeExp(Expression):

    type = EReference(ordered=True, unique=True, containment=True, derived=False)

    def __init__(self, *, type=None, **kwargs):

        super().__init__(**kwargs)

        if type is not None:
            self.type = type


class Neg(Expression):

    exp = EReference(ordered=True, unique=True, containment=True, derived=False)

    def __init__(self, *, exp=None, **kwargs):

        super().__init__(**kwargs)

        if exp is not None:
            self.exp = exp


class Selection(Expression):

    receiver = EReference(ordered=True, unique=True, containment=True, derived=False)
    member = EReference(ordered=True, unique=True, containment=False, derived=False)

    def __init__(self, *, receiver=None, member=None, **kwargs):

        super().__init__(**kwargs)

        if receiver is not None:
            self.receiver = receiver

        if member is not None:
            self.member = member


class IntegerExp(Expression):

    value = EAttribute(eType=EInt, unique=True, derived=False, changeable=True)

    def __init__(self, *, value=None, **kwargs):

        super().__init__(**kwargs)

        if value is not None:
            self.value = value


class FloatExp(Expression):

    value = EAttribute(eType=EFloat, unique=True, derived=False, changeable=True)

    def __init__(self, *, value=None, **kwargs):

        super().__init__(**kwargs)

        if value is not None:
            self.value = value


class StringExp(Expression):

    value = EAttribute(eType=EString, unique=True, derived=False, changeable=True)

    def __init__(self, *, value=None, **kwargs):

        super().__init__(**kwargs)

        if value is not None:
            self.value = value


class BooleanExp(Expression):

    value = EAttribute(eType=EString, unique=True, derived=False, changeable=True)

    def __init__(self, *, value=None, **kwargs):

        super().__init__(**kwargs)

        if value is not None:
            self.value = value


class VarExp(Expression):

    value = EReference(ordered=True, unique=True, containment=False, derived=False)

    def __init__(self, *, value=None, **kwargs):

        super().__init__(**kwargs)

        if value is not None:
            self.value = value


class RefExp(Expression):

    ref = EReference(ordered=True, unique=True, containment=False, derived=False)

    def __init__(self, *, ref=None, **kwargs):

        super().__init__(**kwargs)

        if ref is not None:
            self.ref = ref


class ToExp(Expression):

    def __init__(self, **kwargs):

        super().__init__(**kwargs)


class FromExp(Expression):

    def __init__(self, **kwargs):

        super().__init__(**kwargs)


class IdExp(Expression):

    def __init__(self, **kwargs):

        super().__init__(**kwargs)


class AsExp(Expression):

    exp = EReference(ordered=True, unique=True, containment=True, derived=False)
    type = EReference(ordered=True, unique=True, containment=True, derived=False)

    def __init__(self, *, exp=None, type=None, **kwargs):

        super().__init__(**kwargs)

        if exp is not None:
            self.exp = exp

        if type is not None:
            self.type = type


class IsExp(Expression):

    exp = EReference(ordered=True, unique=True, containment=True, derived=False)
    type = EReference(ordered=True, unique=True, containment=True, derived=False)

    def __init__(self, *, exp=None, type=None, **kwargs):

        super().__init__(**kwargs)

        if exp is not None:
            self.exp = exp

        if type is not None:
            self.type = type


class EnumExp(Expression):

    type = EReference(ordered=True, unique=True, containment=False, derived=False)
    literal = EReference(ordered=True, unique=True, containment=False, derived=False)

    def __init__(self, *, type=None, literal=None, **kwargs):

        super().__init__(**kwargs)

        if type is not None:
            self.type = type

        if literal is not None:
            self.literal = literal


class ParExp(Expression):

    exp = EReference(ordered=True, unique=True, containment=True, derived=False)

    def __init__(self, *, exp=None, **kwargs):

        super().__init__(**kwargs)

        if exp is not None:
            self.exp = exp


class SeqExp(Expression):

    values = EReference(ordered=True, unique=True, containment=True, derived=False, upper=-1)

    def __init__(self, *, values=None, **kwargs):

        super().__init__(**kwargs)

        if values:
            self.values.extend(values)


class SetExp(Expression):

    values = EReference(ordered=False, unique=True, containment=True, derived=False, upper=-1)

    def __init__(self, *, values=None, **kwargs):

        super().__init__(**kwargs)

        if values:
            self.values.extend(values)


class SetComp(Expression):

    variables = EReference(ordered=False, unique=True, containment=True, derived=False, upper=-1)
    predicate = EReference(ordered=True, unique=True, containment=True, derived=False)
    expression = EReference(ordered=True, unique=True, containment=True, derived=False)

    def __init__(self, *, variables=None, predicate=None, expression=None, **kwargs):

        super().__init__(**kwargs)

        if variables:
            self.variables.extend(variables)

        if predicate is not None:
            self.predicate = predicate

        if expression is not None:
            self.expression = expression


class SetRange(Expression):

    start = EReference(ordered=True, unique=True, containment=True, derived=False)
    end = EReference(ordered=True, unique=True, containment=True, derived=False)

    def __init__(self, *, start=None, end=None, **kwargs):

        super().__init__(**kwargs)

        if start is not None:
            self.start = start

        if end is not None:
            self.end = end


class TupleExp(Expression):

    values = EReference(ordered=True, unique=True, containment=True, derived=False, upper=-1)

    def __init__(self, *, values=None, **kwargs):

        super().__init__(**kwargs)

        if values:
            self.values.extend(values)


class RangeExp(Expression):

    linterval = EAttribute(eType=EString, unique=True, derived=False, changeable=True)
    rinterval = EAttribute(eType=EString, unique=True, derived=False, changeable=True)
    lrange = EReference(ordered=True, unique=True, containment=True, derived=False)
    rrange = EReference(ordered=True, unique=True, containment=True, derived=False)

    def __init__(self, *, linterval=None, lrange=None, rrange=None, rinterval=None, **kwargs):

        super().__init__(**kwargs)

        if linterval is not None:
            self.linterval = linterval

        if rinterval is not None:
            self.rinterval = rinterval

        if lrange is not None:
            self.lrange = lrange

        if rrange is not None:
            self.rrange = rrange


class CallExp(Expression):

    function = EReference(ordered=True, unique=True, containment=True, derived=False)
    args = EReference(ordered=True, unique=True, containment=True, derived=False, upper=-1)

    def __init__(self, *, function=None, args=None, **kwargs):

        super().__init__(**kwargs)

        if function is not None:
            self.function = function

        if args:
            self.args.extend(args)


class ElseExp(Expression):

    def __init__(self, **kwargs):

        super().__init__(**kwargs)


class VarSelection(Assignable):

    receiver = EReference(ordered=True, unique=True, containment=True, derived=False)
    member = EReference(ordered=True, unique=True, containment=False, derived=False)

    def __init__(self, *, receiver=None, member=None, **kwargs):

        super().__init__(**kwargs)

        if receiver is not None:
            self.receiver = receiver

        if member is not None:
            self.member = member


class ArrayAssignable(Assignable):

    value = EReference(ordered=True, unique=True, containment=True, derived=False)
    parameters = EReference(ordered=False, unique=True, containment=True, derived=False, upper=-1)

    def __init__(self, *, value=None, parameters=None, **kwargs):

        super().__init__(**kwargs)

        if value is not None:
            self.value = value

        if parameters:
            self.parameters.extend(parameters)


class VarRef(Assignable):

    name = EReference(ordered=True, unique=True, containment=False, derived=False)

    def __init__(self, *, name=None, **kwargs):

        super().__init__(**kwargs)

        if name is not None:
            self.name = name


class WaitingCondition(NamedElement):

    expression = EReference(ordered=True, unique=True, containment=False, derived=False)
    transitions = EReference(ordered=True, unique=True, containment=False, derived=False, upper=-1)

    def __init__(self, *, expression=None, transitions=None, **kwargs):

        super().__init__(**kwargs)

        if expression is not None:
            self.expression = expression

        if transitions:
            self.transitions.extend(transitions)


class WaitingConditionRef(Expression):

    ref = EReference(ordered=True, unique=True, containment=False, derived=False)

    def __init__(self, *, ref=None, **kwargs):

        super().__init__(**kwargs)

        if ref is not None:
            self.ref = ref


class VectorType(Type):

    base = EReference(ordered=True, unique=True, containment=True, derived=False)
    size = EReference(ordered=True, unique=True, containment=True, derived=False)

    def __init__(self, *, base=None, size=None, **kwargs):

        super().__init__(**kwargs)

        if base is not None:
            self.base = base

        if size is not None:
            self.size = size


class MatrixType(Type):

    base = EReference(ordered=True, unique=True, containment=True, derived=False)
    rows = EReference(ordered=True, unique=True, containment=True, derived=False)
    columns = EReference(ordered=True, unique=True, containment=True, derived=False)

    def __init__(self, *, base=None, rows=None, columns=None, **kwargs):

        super().__init__(**kwargs)

        if base is not None:
            self.base = base

        if rows is not None:
            self.rows = rows

        if columns is not None:
            self.columns = columns


class RecordExp(Expression):

    definitions = EReference(ordered=True, unique=True, containment=True, derived=False, upper=-1)
    record = EReference(ordered=True, unique=True, containment=False, derived=False)

    def __init__(self, *, definitions=None, record=None, **kwargs):

        super().__init__(**kwargs)

        if definitions:
            self.definitions.extend(definitions)

        if record is not None:
            self.record = record


class VectorExp(Expression):

    values = EReference(ordered=True, unique=True, containment=True, derived=False, upper=-1)

    def __init__(self, *, values=None, **kwargs):

        super().__init__(**kwargs)

        if values:
            self.values.extend(values)


class MatrixExp(Expression):

    values = EReference(ordered=True, unique=True, containment=True, derived=False, upper=-1)

    def __init__(self, *, values=None, **kwargs):

        super().__init__(**kwargs)

        if values:
            self.values.extend(values)


class InverseExp(Expression):

    value = EReference(ordered=True, unique=True, containment=True, derived=False)

    def __init__(self, *, value=None, **kwargs):

        super().__init__(**kwargs)

        if value is not None:
            self.value = value


class TransposeExp(Expression):

    value = EReference(ordered=True, unique=True, containment=True, derived=False)

    def __init__(self, *, value=None, **kwargs):

        super().__init__(**kwargs)

        if value is not None:
            self.value = value


class PrimitiveType(TypeDecl):
    """Primitive Types"""

    def __init__(self, **kwargs):

        super().__init__(**kwargs)


class RecordType(TypeDecl):
    """Record Types"""
    fields = EReference(ordered=False, unique=True, containment=True, derived=False, upper=-1)

    def __init__(self, *, fields=None, **kwargs):

        super().__init__(**kwargs)

        if fields:
            self.fields.extend(fields)


@abstract
class Member(TypedNamedElement):

    def __init__(self, **kwargs):

        super().__init__(**kwargs)


class Enumeration(TypeDecl):
    """Enumeration Types"""
    literals = EReference(ordered=False, unique=True, containment=True, derived=False, upper=-1)

    def __init__(self, *, literals=None, **kwargs):

        super().__init__(**kwargs)

        if literals:
            self.literals.extend(literals)


class NameType(TypeDecl):
    """Named Types"""
    type = EReference(ordered=True, unique=True, containment=True, derived=False)

    def __init__(self, *, type=None, **kwargs):

        super().__init__(**kwargs)

        if type is not None:
            self.type = type


class FunctionType(RelationType):

    def __init__(self, **kwargs):

        super().__init__(**kwargs)


class SeqType(SetType):

    def __init__(self, **kwargs):

        super().__init__(**kwargs)


@abstract
class Operation(NamedElement, ConnectionNode):

    def __init__(self, **kwargs):

        super().__init__(**kwargs)


class Interface(NamedElement, BasicContext):
    """Interfaces"""

    def __init__(self, **kwargs):

        super().__init__(**kwargs)


@abstract
class RoboticPlatform(NamedElement, ConnectionNode):
    """Robotic Platforms"""

    def __init__(self, **kwargs):

        super().__init__(**kwargs)


@abstract
class StateMachine(NamedElement, ConnectionNode):
    """State Machines"""

    def __init__(self, **kwargs):

        super().__init__(**kwargs)


class Junction(Node):

    def __init__(self, **kwargs):

        super().__init__(**kwargs)


@abstract
class Controller(NamedElement, ConnectionNode):
    """Controllers"""

    def __init__(self, **kwargs):

        super().__init__(**kwargs)


class Iff(BinaryExpression):

    def __init__(self, **kwargs):

        super().__init__(**kwargs)


class Implies(BinaryExpression):

    def __init__(self, **kwargs):

        super().__init__(**kwargs)


class Or(BinaryExpression):

    def __init__(self, **kwargs):

        super().__init__(**kwargs)


class Forall(QuantifierExpression):

    def __init__(self, **kwargs):

        super().__init__(**kwargs)


class Exists(QuantifierExpression):

    unique = EAttribute(eType=EBoolean, unique=True, derived=False, changeable=True)

    def __init__(self, *, unique=None, **kwargs):

        super().__init__(**kwargs)

        if unique is not None:
            self.unique = unique


class DefiniteDescription(LambdaExp):

    def __init__(self, **kwargs):

        super().__init__(**kwargs)


class Declaration(NamedElement, NamedExpression):

    value = EReference(ordered=True, unique=True, containment=True, derived=False)

    def __init__(self, *, value=None, **kwargs):

        super().__init__(**kwargs)

        if value is not None:
            self.value = value


class And(BinaryExpression):

    def __init__(self, **kwargs):

        super().__init__(**kwargs)


class Equals(BinaryExpression):

    def __init__(self, **kwargs):

        super().__init__(**kwargs)


class Different(BinaryExpression):

    def __init__(self, **kwargs):

        super().__init__(**kwargs)


class GreaterThan(BinaryExpression):

    def __init__(self, **kwargs):

        super().__init__(**kwargs)


class GreaterOrEqual(BinaryExpression):

    def __init__(self, **kwargs):

        super().__init__(**kwargs)


class LessThan(BinaryExpression):

    def __init__(self, **kwargs):

        super().__init__(**kwargs)


class LessOrEqual(BinaryExpression):

    def __init__(self, **kwargs):

        super().__init__(**kwargs)


class Plus(BinaryExpression):

    def __init__(self, **kwargs):

        super().__init__(**kwargs)


class Minus(BinaryExpression):

    def __init__(self, **kwargs):

        super().__init__(**kwargs)


class Modulus(BinaryExpression):

    def __init__(self, **kwargs):

        super().__init__(**kwargs)


class Mult(BinaryExpression):

    def __init__(self, **kwargs):

        super().__init__(**kwargs)


class Div(BinaryExpression):

    def __init__(self, **kwargs):

        super().__init__(**kwargs)


class Cat(BinaryExpression):

    def __init__(self, **kwargs):

        super().__init__(**kwargs)


@abstract
class Mutable(NamedElement, NamedExpression):

    def __init__(self, **kwargs):

        super().__init__(**kwargs)


class Literal(TypeDecl, NamedExpression):

    types = EReference(ordered=False, unique=True, containment=True, derived=False, upper=-1)

    def __init__(self, *, types=None, **kwargs):

        super().__init__(**kwargs)

        if types:
            self.types.extend(types)


class Function(TypedNamedElement, NamedExpression):
    """Functions"""
    parameters = EReference(ordered=True, unique=True, containment=True, derived=False, upper=-1)
    preconditions = EReference(ordered=False, unique=True,
                               containment=True, derived=False, upper=-1)
    postconditions = EReference(ordered=False, unique=True,
                                containment=True, derived=False, upper=-1)

    def __init__(self, *, parameters=None, preconditions=None, postconditions=None, **kwargs):

        super().__init__(**kwargs)

        if parameters:
            self.parameters.extend(parameters)

        if preconditions:
            self.preconditions.extend(preconditions)

        if postconditions:
            self.postconditions.extend(postconditions)


class StateMachineBody(Context, NodeContainer):

    def __init__(self, **kwargs):

        super().__init__(**kwargs)


class Initial(Junction):

    def __init__(self, **kwargs):

        super().__init__(**kwargs)


class State(Node, NodeContainer):

    actions = EReference(ordered=False, unique=True, containment=True, derived=False, upper=-1)

    def __init__(self, *, actions=None, **kwargs):

        super().__init__(**kwargs)

        if actions:
            self.actions.extend(actions)


class ProbabilisticJunction(Junction):

    def __init__(self, **kwargs):

        super().__init__(**kwargs)


class ControllerRef(Controller):

    ref = EReference(ordered=True, unique=True, containment=False, derived=False)

    def __init__(self, *, ref=None, **kwargs):

        super().__init__(**kwargs)

        if ref is not None:
            self.ref = ref


class Field(Member, NamedExpression):

    def __init__(self, **kwargs):

        super().__init__(**kwargs)


class OperationRef(Operation, Reference):

    ref = EReference(ordered=True, unique=True, containment=False, derived=False)

    def __init__(self, *, ref=None, **kwargs):

        super().__init__(**kwargs)

        if ref is not None:
            self.ref = ref


class RoboticPlatformRef(RoboticPlatform, Reference):

    ref = EReference(ordered=True, unique=True, containment=False, derived=False)

    def __init__(self, *, ref=None, **kwargs):

        super().__init__(**kwargs)

        if ref is not None:
            self.ref = ref


class StateMachineRef(StateMachine, Reference):

    ref = EReference(ordered=True, unique=True, containment=False, derived=False)

    def __init__(self, *, ref=None, **kwargs):

        super().__init__(**kwargs)

        if ref is not None:
            self.ref = ref


class Final(State):
    """Semantically, Final is a state, but in the metamodel that would
include nodes, transitions and actions. For this reason, I'm keeping
it as a node."""

    def __init__(self, **kwargs):

        super().__init__(**kwargs)


class Variable(TypedNamedElement, Member, Mutable):

    _modifier = EAttribute(eType=VariableModifier, unique=True, derived=True,
                           changeable=True, name='modifier', transient=True)
    initial = EReference(ordered=True, unique=True, containment=True, derived=False)

    @property
    def modifier(self):
        raise NotImplementedError('Missing implementation for modifier')

    @modifier.setter
    def modifier(self, value):
        raise NotImplementedError('Missing implementation for modifier')

    def __init__(self, *, initial=None, modifier=None, **kwargs):

        super().__init__(**kwargs)

        if modifier is not None:
            self.modifier = modifier

        if initial is not None:
            self.initial = initial


class RoboticPlatformDef(Context, RoboticPlatform):

    def __init__(self, **kwargs):

        super().__init__(**kwargs)


class ControllerDef(Context, Controller):

    machines = EReference(ordered=False, unique=True, containment=True, derived=False, upper=-1)
    lOperations = EReference(ordered=False, unique=True, containment=True, derived=False, upper=-1)
    connections = EReference(ordered=False, unique=True, containment=True, derived=False, upper=-1)

    def __init__(self, *, machines=None, lOperations=None, connections=None, **kwargs):

        super().__init__(**kwargs)

        if machines:
            self.machines.extend(machines)

        if lOperations:
            self.lOperations.extend(lOperations)

        if connections:
            self.connections.extend(connections)


class Parameter(Variable):

    def __init__(self, **kwargs):

        super().__init__(**kwargs)


class StateMachineDef(StateMachineBody, StateMachine):

    def __init__(self, **kwargs):

        super().__init__(**kwargs)


class OperationDef(Operation, OperationSig, StateMachineBody):

    def __init__(self, **kwargs):

        super().__init__(**kwargs)
