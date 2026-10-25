Design And Transformation Coverage
##################################

RoboTransform uses AADL as the canonical intermediate representation between
RoboChart parsing and executable code generation. The implemented pipeline is:

.. code-block:: text

   RoboChart (.rct) -> AADL model objects -> AADL text
                                      \----> Python source

The first stage translates RoboChart into an in-memory AADL model
(``AADLPackage`` objects). The same model is then rendered either as AADL text
or as Python source. Python generation therefore consumes AADL, not RoboChart
directly.

Design Reasons
==============

AADL is used as the boundary between modelling and code generation for several
practical reasons.

Explicit architecture
  RoboChart is centred on controllers and timed state machines. AADL gives the
  generated model explicit architectural structure: systems, processes,
  threads, data, ports, subcomponents, and connections. This makes the result
  inspectable with AADL tooling before any code is generated.

Separation of concerns
  RoboChart parsing, import resolution, naming, type approximation, and
  behavioural mapping happen in the RoboChart-to-AADL stage. Python generation
  only has to understand the smaller AADL model classes. This keeps the code
  generator independent from textX parser details and RoboChart grammar changes.

Stable intermediate API
  ``AADLPackage`` and the related classes in ``src/robotransform/aadl.py`` form
  a small typed model that can be tested directly. Tests can construct AADL
  packages without parsing RoboChart, which keeps AADL-to-Python failures
  separate from parser or RoboChart mapping failures.

Conservative semantics
  AADL can express architecture and much of the state-machine shape, but it
  does not directly preserve every RoboChart CSP/tock-CSP timing and refusal
  semantic. The converter therefore renders supported behaviour as AADL
  Behavior Annex and preserves unsupported or approximate behaviour as comments
  rather than silently inventing semantics.

Multiple targets from one model
  AADL text and Python source are both derived from the same AADL model. This
  avoids maintaining separate RoboChart-to-AADL and RoboChart-to-Python mapping
  logic and makes it clearer which concepts are available to downstream
  targets.

Supported Transformations
=========================

The following table describes the implemented transformation paths and their
targets.

.. list-table::
   :header-rows: 1
   :widths: 24 24 52

   * - Source
     - Target
     - Support
   * - RoboChart ``Package`` or ``Store``
     - AADL model objects
     - Supported through ``generate_aadl_model``. Produces one or more
       ``AADLPackage`` objects.
   * - RoboChart ``Package`` or ``Store``
     - AADL text
     - Supported through ``generate_aadl``. Produces a supporting
       ``messages`` package and logical AADL packages.
   * - AADL model objects
     - Python source
     - Supported through ``generate_python_from_aadl``. Produces a runtime
       module and one Python module per AADL package.
   * - RoboChart ``Package`` or ``Store``
     - Python source
     - Supported as a composed pipeline:
       ``generate_aadl_model`` followed by ``generate_python_from_aadl``.
   * - AADL text
     - Python source
     - Not currently supported. The Python generator consumes in-memory
       ``AADLPackage`` objects, not parsed AADL files.
   * - Python source
     - AADL or RoboChart
     - Not supported. Transformations are one-way.

RoboChart To AADL Coverage
==========================

The RoboChart-to-AADL stage is implemented in ``src/robotransform/robochart_to_aadl.py``.
It supports the following mappings.

.. list-table::
   :header-rows: 1
   :widths: 32 32 36

   * - RoboChart input
     - AADL output
     - Notes
   * - Package
     - ``package``
     - Includes ``with Base_Types, messages`` in generated logical packages.
   * - Record type declaration
     - ``data`` component type
     - Local record names are emitted in the logical package; referenced
       message-like types are mapped through the ``messages`` package.
   * - Module
     - ``system`` type and implementation
     - Contains controller, state-machine, and platform subcomponents.
   * - Controller
     - ``process`` type and implementation
     - Contains state-machine thread subcomponents, variable data
       subcomponents, operations, and controller-level connections.
   * - State machine
     - ``thread`` type and implementation
     - Behaviour is emitted with the AADL Behavior Annex.
   * - Robotic platform
     - ``system`` type and implementation
     - Emitted conservatively as a system.
   * - Module/controller/platform references
     - AADL subcomponents
     - References use AADL-qualified names.
   * - Untyped event
     - ``event port``
     - Generated as an ``in out`` port.
   * - Typed event
     - ``event data port``
     - Data type is resolved to a local data type, ``messages::<type>``, or
       ``Base_Types``.
   * - Operation
     - ``subprogram access``
     - Controller operations are emitted as provided subprogram access
       features.
   * - Connection
     - AADL ``connection``
     - Component endpoints are rendered as ``component.port`` where needed.
   * - State
     - Behavior Annex state
     - Top-level and nested states are expanded. Nested states use scoped names
       such as ``Parent__Child``.
   * - Initial node
     - Initial Behavior Annex state selection
     - The converter marks targets of initial transitions as initial. If none
       are found, the first state becomes initial.
   * - Final node
     - Final Behavior Annex state
     - Final nodes are emitted as final states.
   * - Junction and probabilistic junction
     - Behavior Annex state
     - Emitted as intermediate states.
   * - Transition
     - Behavior Annex transition
     - Top-level and nested transitions are emitted when source and target can
       be mapped.
   * - Trigger event
     - Behavior Annex dispatch guard
     - Rendered as ``on dispatch <event>``.
   * - Transition condition
     - Behavior Annex guard expression
     - Supported expressions are rendered by ``BehaviorRenderer``.
   * - State-machine variable
     - Behavior Annex variable
     - Uses the same type resolution as ports and subcomponents.
   * - Controller/platform variable
     - AADL ``data`` subcomponent
     - Variables are structural subcomponents outside state-machine behaviour.

Supported AADL Behavior Rendering
=================================

The Behavior Annex renderer translates common expressions and statements. When
a construct cannot be rendered faithfully, it is emitted as a comment in the
generated AADL.

.. list-table::
   :header-rows: 1
   :widths: 32 24 44

   * - RoboChart construct
     - AADL rendering
     - Notes
   * - Assignment
     - Behavior assignment
     - Example: ``x := 1;``.
   * - Operation call
     - Behavior action call
     - Example: ``op(arg);``.
   * - ``skip``
     - ``null;``
     - Directly rendered.
   * - Communication statement
     - Comment
     - Input, output, and sync communication are preserved as readable
       comments.
   * - ``wait``
     - Comment
     - Preserved as ``-- wait(...);``.
   * - Clock reset
     - Comment
     - Preserved as ``-- reset <clock>;``.
   * - ``if`` statement
     - Comment
     - The condition is rendered, but the full branch structure is not emitted
       as executable Behavior Annex yet.
   * - Entry and exit actions
     - Comments on incoming/outgoing transitions
     - Preserves action text near the relevant transition.
   * - Transition deadline
     - Comment
     - Preserved as ``-- transition deadline: ...;``.
   * - Action deadline
     - Comment
     - Preserved as ``-- action deadline: ...;``.

Type Mapping
============

Primitive and referenced RoboChart types are mapped conservatively.

.. list-table::
   :header-rows: 1
   :widths: 30 30 40

   * - RoboChart type
     - AADL type
     - Notes
   * - ``boolean``
     - ``Base_Types::Boolean``
     - Direct primitive mapping.
   * - ``int``
     - ``Base_Types::Integer``
     - Direct primitive mapping.
   * - ``nat``
     - ``Base_Types::Natural``
     - Direct primitive mapping.
   * - ``real``
     - ``Base_Types::Float``
     - Direct primitive mapping.
   * - Local record type
     - Local AADL ``data`` type
     - Used when the record is declared in the same package.
   * - Other named type
     - ``messages::<type>``
     - Used for referenced message-like data.
   * - Sequence-like ``[T]``
     - ``messages::T`` or local ``T``
     - The container shape is stripped because variable-length arrays are not
       represented directly.
   * - Product-like ``A * B``
     - First element type
     - Current approximation; product structure is not represented as AADL data
       fields yet.

AADL To Python Coverage
=======================

The AADL-to-Python stage is implemented in ``src/robotransform/aadl_to_python.py``.
It generates source strings from ``AADLPackage`` objects or their versioned
``model.aadl.json`` interchange file. See :doc:`conversion` for the stage boundary.

.. list-table::
   :header-rows: 1
   :widths: 32 32 36

   * - AADL input
     - Python output
     - Notes
   * - AADL package
     - Python module
     - The filename is derived from the package name.
   * - Runtime support
     - ``runtime/``
     - Contains ``EventPort``, ``EventDataPort``, ``Transition``,
       ``ThreadStateMachine``, ``Process``, and ``System``.
   * - ``data`` component type
     - ``@dataclass``
     - Generated as an empty dataclass shell.
   * - ``system`` component type
     - Class extending ``System``
     - Initializes the base runtime class, known structural subcomponents, and
       generated connection wiring.
   * - ``process`` component type
     - Class extending ``Process``
     - Initializes ports, subprogram stubs, known structural subcomponents, and
       generated connection wiring.
   * - ``thread`` component type with Behavior Annex
     - Class extending ``ThreadStateMachine``
     - Initializes the current state and transition table.
   * - AADL ``event port``
     - ``EventPort`` field
     - Created in ``__init__``.
   * - AADL ``event data port``
     - ``EventDataPort`` field
     - Created in ``__init__``.
   * - AADL subprogram access
     - Python method stub
     - Raises ``NotImplementedError``.
   * - AADL subcomponent
     - Python attribute
     - Known non-data subcomponents are instantiated. Data or unresolved
       subcomponents remain ``None``.
   * - Behavior transition
     - Runtime ``Transition`` object
     - Preserves source, destination, structured guard specs, and structured
       action specs.

Python Target Limitations
=========================

Generated Python is a runtime skeleton, not a full semantic execution of
RoboChart.

- Guards and actions are represented as structured runtime specs. Simple
  assignment actions are executable; other action kinds are preserved for
  inspection.
- Transition selection is manual through ``ThreadStateMachine.enabled`` and
  ``ThreadStateMachine.step``.
- Data or unresolved subcomponents are declared as attributes but remain
  ``None``.
- AADL text is not parsed back into model objects for Python generation.
- Timing, CSP/tock-CSP refusal semantics, and communication synchronization are
  not executed by the generated runtime.
