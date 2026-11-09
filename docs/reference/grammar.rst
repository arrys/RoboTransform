RoboChart grammar
=================

The RoboChart grammar used by this project is defined in
``src/robotransform/frontend/robochart.tx`` and parsed with textX. This document gives a
focused overview of the main syntactic structures; the ``.tx`` file is the source of
truth.

Entry point
-----------

The top-level rule is ``Package``. A file contains a single package with zero or more
declarations:

.. code-block:: text

   Package:
     'package' name=QualifiedName?
       ( imports | interfaces | robots | types | controllers
       | machines | operations | functions | modules )* ;

Imports
-------

Imports allow a package to reference other RoboChart packages by name:

.. code-block:: text

   Import: 'import' name=QualifiedNameWithWildcard ;
   QualifiedName: parts+=ID['::'] ;

Modules and connections
-----------------------

Modules group controllers, state machines, and platforms, and declare explicit
connections between their events:

.. code-block:: text

   Module:
     'module' name=ID '{' (connections+=Connection | nodes+=ConnectionNode)* '}'
   Connection:
     'connection' source=QualifiedName 'on' event_source=QualifiedName
       'to' target=QualifiedName 'on' event_target=QualifiedName
       ('(' asynchronous?='_async' ')')? ('[' bidirectional?='mult' ']')?

Controllers and platforms
-------------------------

Controllers aggregate events, variables, machines, and connections. Robotic platforms
are similar but provide/require interfaces and operations:

.. code-block:: text

   ControllerDef:
     'controller' name=ID '{' (uses | provides | requires | events
       | machines | operations | connections | variables)* '}'
   RoboticPlatformDef:
     'robotic' 'platform' name=ID '{' (uses | provides | requires
       | variables | operations | events)* '}'

State machines, nodes, and transitions
--------------------------------------

State machines contain nodes and transitions. Nodes include states, initial markers,
junctions, and finals. Transitions may include triggers, conditions, and actions:

.. code-block:: text

   StateMachineDef:
     'stm' name=ID '{' (uses | provides | requires | variables
       | events | nodes | transitions | clocks)* '}'
   Node: State | Initial | Junction | Final | ProbabilisticJunction ;
   Transition:
     'transition' name=ID '{'
       'from' source=QualifiedName 'to' target=QualifiedName
       (trigger=Trigger)? (reset*=ClockReset '<{' deadline=Expression '}')?
       ('condition' condition=ConditionExpr)? ('action' action=Statement)?
     '}'

The ``State`` body can contain nested states and transitions. These are parsed as part
of the state's body content and are not lifted to the top-level ``StateMachineDef`` node
list.

Events and operations
---------------------

Events can be typed and may be marked as broadcast. Operations support parameters,
pre/postconditions, and internal nodes/transitions:

.. code-block:: text

   Event: broadcast?='_broadcast'? 'event' name=ID (':' type=Type)?;
   OperationDef:
     'operation' name=ID '(' (parameters+=Parameter[','])? ')' '{' ... '}'

Types and variables
-------------------

The grammar includes primitive, record, and enumeration types, along with composite
types like sets, sequences, vectors, and matrices:

.. code-block:: text

   Type: source=FunctionType ('<->' target=Type)?;
   RecordType: ('datatype' | 'record') name=ID '{' fields*=Field '}';
   Variable: name=ID ':' type=Type ('=' initial=Expression)?;

Expressions
-----------

Expressions cover quantifiers, logical connectives, arithmetic, tuples, sets, and
function calls. See ``robochart.tx`` for the full expression grammar.

The original language definitions are available as downloads:

- :download:`Xtext grammar <language/robochart.xtext>`
- :download:`Ecore metamodel <language/robochart.ecore>`
