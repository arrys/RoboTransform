Mapping rules
=============

RoboTransform translates RoboChart models to AADL in layers. RoboChart is built around
timed state machines with CSP/tock-CSP semantics, mainly for robotic controller modeling
and verification. AADL separates architecture from behavior: components, ports,
processes, threads, deployment properties, and optional annexes such as the Behavior
Annex.

For that reason, the translation is structural first and behavioral second. The
architecture and communication structure is emitted as ordinary AADL. State-machine
behavior is then emitted inside thread implementations with the AADL Behavior Annex.

Current implementation
----------------------

The implementation in ``src/robotransform/frontend/convert.py`` follows the layered
mapping below, with some semantic limitations.

- RoboChart packages become AADL packages.
- RoboChart modules become AADL ``system`` component types and implementations.
- RoboChart controllers become AADL ``process`` component types and
  implementations.

- RoboChart state machines become AADL ``thread`` component types and
  implementations.

- RoboChart states, initial targets, final states, and junctions become Behavior
  Annex states in the thread implementation.

- Transitions between RoboChart states become Behavior Annex transitions.
- Transition triggers are rendered as dispatch guards on the corresponding
  event port.

- RoboChart variables declared in a state machine become Behavior Annex local
  variables.

- Transition assignments are rendered as Behavior Annex assignments where the
  parsed action shape is supported.

- Entry and exit action text is inserted on incoming and outgoing transitions
  respectively as conservative comments when it cannot be rendered as Behavior
  Annex statements.

Limitations:

- Complex expressions, communication actions, waits, clock resets, and timed
  action deadlines are preserved as comments when there is no direct Behavior
  Annex rendering yet.

- RoboChart CSP/tock-CSP refusal and interaction semantics are not fully
  preserved by AADL Behavior Annex syntax.

- Robotic platforms are still emitted conservatively as AADL ``system``
  components unless the source model gives enough information to classify them
  as ``device``, ``bus``, or ``data``.

Core mapping
------------

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - RoboChart concept
     - AADL concept
   * - Module
     - AADL system
   * - Controller
     - AADL process
   * - State machine
     - AADL thread
   * - State
     - Behavior Annex state
   * - Initial state
     - Behavior Annex initial state
   * - Final state
     - Behavior Annex final state
   * - Transition
     - Behavior Annex transition
   * - Guard
     - Behavior Annex guard
   * - Action
     - Behavior Annex action
   * - Event
     - AADL event port or event data port
   * - Operation
     - AADL subprogram
   * - Variable
     - Behavior Annex local variable or AADL data
   * - Clock / timing constraint
     - Timing details in the saved model. See the timing limits below.
   * - Connection between controllers
     - AADL port connection

Translation layers
------------------

Architecture layer
~~~~~~~~~~~~~~~~~~

The architecture layer should establish the AADL component hierarchy before encoding
behavior.

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - RoboChart
     - AADL
   * - Module
     - ``system``
   * - Controller
     - ``process``
   * - State machine
     - ``thread``
   * - Robotic platform or external interface
     - ``device``, ``bus``, ``data``, or external ``system``, depending on the
       modelled resource

Communication layer
~~~~~~~~~~~~~~~~~~~

The communication layer maps RoboChart interfaces and controller connections to AADL
features and connections.

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - RoboChart
     - AADL
   * - ``event e``
     - ``e : in out event port;``
   * - ``event e : T``
     - ``e : in out event data port T;``
   * - Required operation ``op(...)``
     - ``requires subprogram access op``
   * - Provided operation ``op(...)``
     - ``provides subprogram access op``
   * - Controller connection
     - AADL ``connection`` between ports

Behavior layer
~~~~~~~~~~~~~~

The behavior layer should preserve the shape of each RoboChart state machine inside the
AADL thread that represents it.

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - RoboChart
     - AADL Behavior Annex
   * - State
     - Behavior Annex ``state``
   * - Initial state
     - Behavior Annex ``initial state``
   * - Final state
     - Behavior Annex ``final state``
   * - Junction / choice
     - Intermediate Behavior Annex state or guarded transition set
   * - Transition trigger
     - Event-port dispatch or event guard
   * - Transition guard
     - Behavior Annex guard
   * - Transition action
     - Behavior Annex action block
   * - Entry action
     - Action inserted on incoming transitions
   * - Exit action
     - Action inserted on outgoing transitions

Example translation
-------------------

This model starts in ``Idle``. A ``start`` event moves it to ``Moving`` if
the speed is zero. A ``stop`` event sends it back to ``Idle``.

.. literalinclude:: ../../tests/fixtures/models/artificial/04_state_machine_basics.rct
   :language: text

Run the first command in :doc:`../guides/quickstart` under “Make the plan and
the code” to generate ``ArtificialStateMachine.aadl``. The output shows the
ports, states, and transition guards. It shows the speed changes as comments.
The saved JSON model keeps the actions that Python generation uses.

.. code-block:: text

   package ArtificialStateMachine
   public
     with Base_Types;
     thread DriveLoop
       features
         start: in out event port;
         stop: in out event port;
     end DriveLoop;
     thread implementation DriveLoop.impl
       annex behavior_specification {**
         variables
           speed: Base_Types::Integer;

         states
           Idle: initial complete state;
           Moving: complete state;

         transitions
           -- RoboChart action: speed := 10;
           t0: Idle -[on dispatch start and (speed == 0)]-> Moving;
           -- RoboChart action: speed := 0;
           t1: Moving -[on dispatch stop]-> Idle;
       **};
     end DriveLoop.impl;
   end ArtificialStateMachine;

Timing limits
-------------

The saved JSON model keeps timing details such as waits, clocks, and
deadlines. The readable AADL can show some of those details in comments.
The converter does not turn them into AADL scheduling properties such as
``Period`` or ``Deadline``.

Python generation stops with an error when it finds waits, clock resets
or readings, timed guards, deadlines, or ``during`` actions. The rpclpy
interface used by the generator has no scheduler for those features.

Mapping details
---------------

Naming and qualification
~~~~~~~~~~~~~~~~~~~~~~~~

- Qualified names such as ``A::B::C`` are converted to AADL-friendly
  identifiers by using the last segment for local names and replacing
  unsupported characters with ``_``.

- Connection names are derived from ``source_event`` and ``target_event`` to
  keep them deterministic.

Ports and connections
~~~~~~~~~~~~~~~~~~~~~

- Each RoboChart ``event`` becomes an AADL port on the owning component type.
  Typed events map to ``event data port <type>`` and untyped events map to
  ``event port``.

- Connections are emitted in the owning implementation. Endpoints are rendered
  as ``component.port`` when the endpoint refers to a subcomponent; otherwise
  the port name is used directly.

- Bidirectional connections are emitted with ``<->``. Asynchronous flags are
  currently ignored.

States, threads, and transitions
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

- Every state machine becomes a thread type and thread implementation.
- Every state in a state machine becomes a Behavior Annex state in that thread
  implementation.

- Junctions become intermediate Behavior Annex states.
- Final nodes become final Behavior Annex states.
- Nested states are flattened into scoped Behavior Annex states such as
  ``Parent__Child``. On a transition between nested states, entry and exit
  actions follow the boundary the transition crosses. A move between children
  runs the child actions. A move into or out of the parent also runs the
  relevant parent action.

- Transitions between top-level and nested states become
  ``annex behavior_specification`` transitions. If a transition has a trigger
  event, it becomes an ``on dispatch`` guard.

- A transition with a trigger needs that event before its condition can pass.
  An ``else`` transition also needs its trigger, if it has one, and runs only
  when no ordinary transition is enabled.

- Initial states are inferred from transitions that leave ``initial`` nodes. If
  no initial transition is found, the first state is marked initial.

Types and data
~~~~~~~~~~~~~~

- Record types declared in the RoboChart package are emitted as local AADL
  ``data`` component types.

- Variables become ``data`` subcomponents. If the variable type is defined in
  the same package, the local data type name is used; otherwise the type is
  mapped to ``messages::`` or ``Base_Types`` according to
  ``type_to_aadl_type``.
