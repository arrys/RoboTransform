
from robotransform.ecore.robochart import getEClassifier, eClassifiers
from robotransform.ecore.robochart import name, nsURI, nsPrefix, eClass
from robotransform.ecore.robochart import BasicPackage, RCPackage, Import, NamedElement, TypeDecl, PrimitiveType, RecordType, Field, TypedNamedElement, Member, Enumeration, Literal, NameType, Type, ProductType, RelationType, FunctionType, SetType, SeqType, TypeRef, AnyType, VariableList, VariableModifier, Variable, Event, Function, Parameter, OperationSig, Operation, OperationDef, Reference, OperationRef, Interface, BasicContext, RoboticPlatform, RoboticPlatformDef, Context, RoboticPlatformRef, StateMachine, StateMachineDef, StateMachineRef, StateMachineBody, Clock, NodeContainer, Node, Junction, Initial, State, Final, ProbabilisticJunction, Transition, Communication, CommunicationType, Action, EntryAction, DuringAction, ExitAction, Controller, ControllerDef, Connection, ControllerRef, RCModule, Statement, TimedStatement, Wait, Skip, IfStmt, Assignment, CommunicationStmt, SeqStatement, ParStmt, Call, ClockReset, Expression, ResultExp, ArrayExp, ClockExp, StateClockExp, BinaryExpression, Iff, Implies, Or, QuantifierExpression, Forall, Exists, LambdaExp, DefiniteDescription, IfExpression, Declaration, LetExpression, And, Not, InExp, TypeExp, Equals, Different, GreaterThan, GreaterOrEqual, LessThan, LessOrEqual, Plus, Minus, Modulus, Mult, Div, Cat, Neg, Selection, IntegerExp, FloatExp, StringExp, BooleanExp, VarExp, RefExp, ToExp, FromExp, IdExp, AsExp, IsExp, EnumExp, ParExp, SeqExp, SetExp, SetComp, SetRange, TupleExp, RangeExp, CallExp, ElseExp, Assignable, VarSelection, ArrayAssignable, VarRef, ConnectionNode, NamedExpression, WaitingCondition, WaitingConditionRef, VectorType, MatrixType, RecordExp, FieldDefinition, Mutable, VectorExp, MatrixExp, InverseExp, TransposeExp


from robotransform.ecore import robochart

__all__ = ['BasicPackage', 'RCPackage', 'Import', 'NamedElement', 'TypeDecl', 'PrimitiveType', 'RecordType', 'Field', 'TypedNamedElement', 'Member', 'Enumeration', 'Literal', 'NameType', 'Type', 'ProductType', 'RelationType', 'FunctionType', 'SetType', 'SeqType', 'TypeRef', 'AnyType', 'VariableList', 'VariableModifier', 'Variable', 'Event', 'Function', 'Parameter', 'OperationSig', 'Operation', 'OperationDef', 'Reference', 'OperationRef', 'Interface', 'BasicContext', 'RoboticPlatform', 'RoboticPlatformDef', 'Context', 'RoboticPlatformRef', 'StateMachine', 'StateMachineDef', 'StateMachineRef', 'StateMachineBody', 'Clock', 'NodeContainer', 'Node', 'Junction', 'Initial', 'State', 'Final', 'ProbabilisticJunction', 'Transition', 'Communication', 'CommunicationType', 'Action', 'EntryAction', 'DuringAction', 'ExitAction', 'Controller', 'ControllerDef', 'Connection', 'ControllerRef', 'RCModule', 'Statement', 'TimedStatement', 'Wait', 'Skip', 'IfStmt', 'Assignment', 'CommunicationStmt',
           'SeqStatement', 'ParStmt', 'Call', 'ClockReset', 'Expression', 'ResultExp', 'ArrayExp', 'ClockExp', 'StateClockExp', 'BinaryExpression', 'Iff', 'Implies', 'Or', 'QuantifierExpression', 'Forall', 'Exists', 'LambdaExp', 'DefiniteDescription', 'IfExpression', 'Declaration', 'LetExpression', 'And', 'Not', 'InExp', 'TypeExp', 'Equals', 'Different', 'GreaterThan', 'GreaterOrEqual', 'LessThan', 'LessOrEqual', 'Plus', 'Minus', 'Modulus', 'Mult', 'Div', 'Cat', 'Neg', 'Selection', 'IntegerExp', 'FloatExp', 'StringExp', 'BooleanExp', 'VarExp', 'RefExp', 'ToExp', 'FromExp', 'IdExp', 'AsExp', 'IsExp', 'EnumExp', 'ParExp', 'SeqExp', 'SetExp', 'SetComp', 'SetRange', 'TupleExp', 'RangeExp', 'CallExp', 'ElseExp', 'Assignable', 'VarSelection', 'ArrayAssignable', 'VarRef', 'ConnectionNode', 'NamedExpression', 'WaitingCondition', 'WaitingConditionRef', 'VectorType', 'MatrixType', 'RecordExp', 'FieldDefinition', 'Mutable', 'VectorExp', 'MatrixExp', 'InverseExp', 'TransposeExp']

eSubpackages = []
eSuperPackage = None
robochart.eSubpackages = eSubpackages
robochart.eSuperPackage = eSuperPackage

BasicPackage.imports.eType = Import
RCPackage.interfaces.eType = Interface
RCPackage.robots.eType = RoboticPlatformDef
RCPackage.types.eType = TypeDecl
RCPackage.machines.eType = StateMachineDef
RCPackage.controllers.eType = ControllerDef
RCPackage.modules.eType = RCModule
RCPackage.operations.eType = OperationDef
RCPackage.functions.eType = Function
RecordType.fields.eType = Field
TypedNamedElement.type.eType = Type
Enumeration.literals.eType = Literal
Literal.types.eType = Type
NameType.type.eType = Type
ProductType.types.eType = Type
RelationType.domain.eType = Type
RelationType.range.eType = Type
SetType.domain.eType = Type
TypeRef.ref.eType = TypeDecl
VariableList.vars.eType = Variable
Variable.initial.eType = Expression
Event.type.eType = Type
Function.parameters.eType = Parameter
Function.preconditions.eType = Expression
Function.postconditions.eType = Expression
OperationSig.parameters.eType = Parameter
OperationSig.preconditions.eType = Expression
OperationSig.postconditions.eType = Expression
OperationRef.ref.eType = OperationDef
BasicContext.variableList.eType = VariableList
BasicContext.operations.eType = OperationSig
BasicContext.events.eType = Event
BasicContext.clocks.eType = Clock
Context.pInterfaces.eType = Interface
Context.rInterfaces.eType = Interface
Context.interfaces.eType = Interface
RoboticPlatformRef.ref.eType = RoboticPlatformDef
StateMachineRef.ref.eType = StateMachineDef
NodeContainer.nodes.eType = Node
NodeContainer.transitions.eType = Transition
State.actions.eType = Action
Transition.source.eType = Node
Transition.target.eType = Node
Transition.trigger.eType = Communication
Transition.deadline.eType = Expression
Transition.condition.eType = Expression
Transition.action.eType = Statement
Transition.probability.eType = Expression
Transition.reset.eType = ClockReset
Communication.event.eType = Event
Communication._from.eType = Variable
Communication._predicate.eType = Expression
Communication.parameter.eType = Variable
Communication.value.eType = Expression
Action.action.eType = Statement
ControllerDef.machines.eType = StateMachine
ControllerDef.lOperations.eType = Operation
ControllerDef.connections.eType = Connection
Connection.from_.eType = ConnectionNode
Connection.to.eType = ConnectionNode
Connection.efrom.eType = Event
Connection.eto.eType = Event
ControllerRef.ref.eType = ControllerDef
RCModule.connections.eType = Connection
RCModule.nodes.eType = ConnectionNode
TimedStatement.stmt.eType = Statement
TimedStatement.deadline.eType = Expression
Wait.duration.eType = Expression
IfStmt.expression.eType = Expression
IfStmt.then.eType = Statement
IfStmt.else_.eType = Statement
Assignment.left.eType = Assignable
Assignment.right.eType = Expression
CommunicationStmt.communication.eType = Communication
SeqStatement.statements.eType = Statement
ParStmt.stmt.eType = Statement
Call.operation.eType = OperationSig
Call.args.eType = Expression
ClockReset.clock.eType = Clock
ArrayExp.value.eType = Expression
ArrayExp.parameters.eType = Expression
ClockExp.clock.eType = Clock
StateClockExp.state.eType = State
BinaryExpression.left.eType = Expression
BinaryExpression.right.eType = Expression
QuantifierExpression.variables.eType = Variable
QuantifierExpression.suchthat.eType = Expression
QuantifierExpression.predicate.eType = Expression
LambdaExp.variables.eType = Variable
LambdaExp.suchthat.eType = Expression
LambdaExp.expression.eType = Expression
IfExpression.condition.eType = Expression
IfExpression.ifexp.eType = Expression
IfExpression.elseexp.eType = Expression
Declaration.value.eType = Expression
LetExpression.declarations.eType = Declaration
LetExpression.expression.eType = Expression
Not.exp.eType = Expression
InExp.member.eType = Expression
InExp.set.eType = Expression
TypeExp.type.eType = Type
Neg.exp.eType = Expression
Selection.receiver.eType = Expression
Selection.member.eType = Member
VarExp.value.eType = Variable
RefExp.ref.eType = NamedExpression
AsExp.exp.eType = Expression
AsExp.type.eType = Type
IsExp.exp.eType = Expression
IsExp.type.eType = Type
EnumExp.type.eType = Enumeration
EnumExp.literal.eType = Literal
ParExp.exp.eType = Expression
SeqExp.values.eType = Expression
SetExp.values.eType = Expression
SetComp.variables.eType = Variable
SetComp.predicate.eType = Expression
SetComp.expression.eType = Expression
SetRange.start.eType = Expression
SetRange.end.eType = Expression
TupleExp.values.eType = Expression
RangeExp.lrange.eType = Expression
RangeExp.rrange.eType = Expression
CallExp.function.eType = Expression
CallExp.args.eType = Expression
VarSelection.receiver.eType = Assignable
VarSelection.member.eType = Member
ArrayAssignable.value.eType = Assignable
ArrayAssignable.parameters.eType = Expression
VarRef.name.eType = Mutable
WaitingCondition.expression.eType = Expression
WaitingCondition.transitions.eType = Transition
WaitingConditionRef.ref.eType = WaitingCondition
VectorType.base.eType = Type
VectorType.size.eType = Expression
MatrixType.base.eType = Type
MatrixType.rows.eType = Expression
MatrixType.columns.eType = Expression
RecordExp.definitions.eType = FieldDefinition
RecordExp.record.eType = RecordType
FieldDefinition.field.eType = Field
FieldDefinition.value.eType = Expression
VectorExp.values.eType = Expression
MatrixExp.values.eType = VectorExp
InverseExp.value.eType = Expression
TransposeExp.value.eType = Expression

otherClassifiers = [VariableModifier, CommunicationType]

for classif in otherClassifiers:
    eClassifiers[classif.name] = classif
    classif.ePackage = eClass

for classif in eClassifiers.values():
    eClass.eClassifiers.append(classif.eClass)

for subpack in eSubpackages:
    eClass.eSubpackages.append(subpack.eClass)
