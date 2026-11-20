Mapping rules
=============

RoboTransform first maps the parts of a RoboChart design and their
connections to AADL. It then puts state-machine behavior in each thread’s
Behavior Annex, the section that describes its states and transitions.

Core mapping
------------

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
       intermediate states, respectively.
   * - Transition
     - Behavior Annex transition. A trigger event becomes an ``on dispatch``
       guard.
   * - Untyped or typed event
     - ``in out event port`` or ``in out event data port``, respectively
   * - Required or provided operation
     - ``requires subprogram access`` or ``provides subprogram access``
   * - State-machine variable
     - Behavior Annex local variable
   * - Record or component variable
     - AADL ``data`` type or subcomponent
   * - Connection
     - AADL port connection

The readable AADL uses comments for actions that it cannot express directly.
The saved model keeps the actions for Python generation. AADL also captures
only part of RoboChart’s rules for timing and how components interact.

.. _small-controller-mapping:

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

The converter leaves AADL scheduling properties such as ``Period`` and
``Deadline`` unset. See :doc:`/guides/limits` for what the saved model
keeps and which designs can generate Python.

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

- Connections are emitted in the owning implementation. Endpoints are rendered
  as ``component.port`` when the endpoint refers to a subcomponent; otherwise
  the port name is used directly.

- Bidirectional connections are emitted with ``<->``. Asynchronous flags are
  currently ignored.

States, threads, and transitions
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

- Nested states are flattened into scoped Behavior Annex states such as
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

- Variables become ``data`` subcomponents. If the variable type is defined in
  the same package, the local data type name is used; otherwise the type is
  mapped to ``messages::`` or ``Base_Types`` according to
  ``type_to_aadl_type``.
