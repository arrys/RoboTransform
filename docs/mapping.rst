Mapping Rules
#############

The conversion follows a small set of direct mappings from RoboChart concepts to
AADL constructs. The goal is to keep the transformation transparent and easy to
adjust.

Core Mapping
============

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - RoboChart concept
     - AADL concept
   * - State machine
     - Process (type + implementation)
   * - State
     - Mode
   * - State behaviour
     - Thread (one thread per state)
   * - Event
     - Port (event or event data)
   * - Event connection
     - Mode transition guard (event name)
   * - Connection
     - AADL connection
   * - Variable / type
     - Data subcomponent / data type
   * - Module / controller
     - System (type + implementation)

Naming and Qualification
========================

- Qualified names (``A::B::C``) are converted to AADL-friendly identifiers by
  using the last segment for local names and replacing unsupported characters
  with ``_``.
- Connection names are derived from ``source_event`` and ``target_event`` to
  keep them deterministic.

Ports and Connections
=====================

- Each RoboChart ``event`` becomes an AADL port on the owning component type.
  Typed events map to ``event data port <type>`` and untyped events map to
  ``event port``.
- Connections are emitted in the owning implementation (system or module).
  Endpoints are rendered as ``component.port`` when the endpoint refers to a
  subcomponent; otherwise the port name is used directly.
- Bidirectional connections are emitted with ``<->``; asynchronous flags are
  currently ignored.

States, Threads, and Transitions
================================

- Every state in a state machine becomes a mode in the process implementation.
- Each state also yields a dedicated thread subcomponent; the intent is to model
  state behaviour at the thread level.
- Nested (hierarchical) states are treated as internal behaviour: only the
  enclosing state produces a mode and thread, and inner states are not expanded
  into additional AADL elements.
- Transitions between states become ``annex behaviour_specification`` transitions.
  If a transition has a trigger event, the event name becomes the transition guard.
- Initial modes are inferred from transitions that leave ``initial`` nodes.

Types and Data
==============

- Record types declared in the RoboChart package are emitted as local ``data``
  component types in the AADL package.
- Variables become ``data`` subcomponents. If the variable type is defined in the
  same package, the local data type name is used; otherwise the type is mapped to
  ``messages::`` or ``Base_Types`` according to ``type_to_aadl_type``.
