Mapping rules
=============

RoboTransform gives each part and connection an AADL name. A state machine
becomes an AADL thread. Its Behavior Annex lists the states and the steps
that move the machine between them.

What each part becomes
----------------------

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - RoboChart
     - AADL
   * - Package
     - Package
   * - Module or robotic platform
     - ``system`` type and implementation
   * - Controller
     - ``process`` type and implementation
   * - State machine
     - ``thread`` type and implementation
   * - State, final node, or junction
     - Behavior Annex state. Final nodes and junctions become final and
       intermediate states. A junction joins paths between states.
   * - Transition
     - Behavior Annex transition. A trigger event becomes an ``on dispatch``
       guard.
   * - Event without data
     - ``in out event port``
   * - Event with data
     - ``in out event data port``
   * - Required or provided operation
     - ``requires subprogram access`` or ``provides subprogram access``
   * - State-machine variable
     - Behavior Annex local variable
   * - Record or component variable
     - AADL ``data`` type or subcomponent
   * - Connection
     - AADL port connection

The Behavior Annex shows simple assignments and port actions as AADL.
The ``Extra_Data`` property keeps actions and timing details that the annex
export cannot express. See :doc:`/guides/limits` for what the generator supports.

Operation calls
---------------

The RoboChart transition ``transition init { from i to Ready action calculate(5) }``
calls ``calculate`` before entering ``Ready``. The export declares a subprogram
with an integer input, adds it to the thread implementation, and writes the
call in the Behavior Annex.

.. code-block:: text

   initialise_values: initialise_variables -[]-> Ready { calculate!(5) };

The AADL call shows where the operation runs and what value it receives.
``Extra_Data`` keeps the RoboChart operation body for code generation.

.. _small-controller-mapping:

Example translation
-------------------

This model starts in ``Idle``. A ``start`` event moves it to ``Moving`` if
the speed is zero. A ``stop`` event sends it back to ``Idle``.

.. literalinclude:: ../../tests/fixtures/models/artificial/04_state_machine_basics.rct
   :language: text

Run the first command in :doc:`../guides/quickstart` under “Make the plan and
the code” to generate ``ArtificialStateMachine.aadl``. The output shows the
ports, states, transition guards, and speed changes. This excerpt shows
the Behaviour Annex.

.. code-block:: text

   package ArtificialStateMachine
   public
     with Base_Types;
     thread DriveLoop
       features
         start: in out event port;
         rc_stop: in out event port;
     end DriveLoop;
     thread implementation DriveLoop.impl
       annex behavior_specification {**
         variables
           speed: Base_Types::Integer;

         states
           initialise_variables: initial state;
           Idle: complete state;
           Moving: complete state;
           dispatch_guard_2: state;

         transitions
           initialise_values: initialise_variables -[]-> Idle { speed := 0 };
           dispatch_0: Idle -[on dispatch start]-> dispatch_guard_2;
           t0: dispatch_guard_2 -[speed = 0]-> Moving { speed := 10 };
           t1: Moving -[on dispatch rc_stop]-> Idle { speed := 0 };
           fallback_0: dispatch_guard_2 -[otherwise]-> Idle;
       **};
     end DriveLoop.impl;
   end ArtificialStateMachine;

The AADL waits for ``start`` before checking the speed. If the check fails,
it returns to ``Idle``. The exported port is called ``rc_stop`` because
AADL gives ``stop`` a special meaning.

Timing limits
-------------

The converter leaves AADL scheduling properties such as ``Period`` and
``Deadline`` unset. See :doc:`/guides/limits` for what the saved model
keeps and which designs can generate Python.

Mapping details
---------------

Names
~~~~~

- Qualified names such as ``A::B::C`` are converted to AADL-friendly
  identifiers by using the last segment for local names and replacing
  unsupported characters with ``_``.

- RoboTransform uses the names of the sending and receiving events to name
  each connection.

Ports and connections
~~~~~~~~~~~~~~~~~~~~~

- Each implementation lists the connections it owns. A port on a smaller
  part uses the name ``component.port``. Other ports use their own name.

- Bidirectional connections are emitted with ``<->``. The exporter ignores flags that mark a connection as asynchronous.

States, threads, and transitions
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

- RoboTransform joins parent and child names in the Behavior Annex. For
  example, Child inside Parent becomes
  ``Parent__Child``. On a transition between nested states, entry and exit
  actions follow the boundary the transition crosses. A move between children
  runs the child actions. A move into or out of the parent also runs the
  relevant parent action.

- A transition with a trigger needs that event before its condition can pass.
  An ``else`` transition also needs its trigger, if it has one, and runs only
  when no ordinary transition is enabled.

- Initial states are inferred from transitions that leave ``initial`` nodes. If
  no initial transition is found, the first state is marked initial.

Types and data
~~~~~~~~~~~~~~

- Record types declared in the RoboChart package are emitted as local AADL
  ``data`` component types.

- Variables become ``data`` subcomponents. RoboTransform uses the local type
  name when the type is defined in the same package. For other types,
  ``type_to_aadl_type`` chooses a name under ``messages::`` or ``Base_Types``.
