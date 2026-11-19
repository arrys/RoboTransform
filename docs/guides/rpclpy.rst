Native rpclpy generation
========================

.. code-block:: console

   rt to-aadl models/Example.rct --output generated/aadl
   rt to-python generated/aadl/model.aadl.json --output generated/python
   python generated/python/main.py

rpclpy is the only Python generation target. The Python API accepts
``PythonCodegenOptions(operation_placeholders=True)`` when editable operation regions
are needed. The ``backend`` and ``runtime_module`` options no longer exist.

Generated structure
-------------------

.. code-block:: text

   generated/python/
     main.py                 # Construct, register, initialize, start, shut down nodes
     config.json             # Standard rpclpy manager and interface configuration
     requirements.txt        # rpclpy runtime dependency
     nodes/
       <instance>.py         # A plain rpclpy.node.Node subclass per model instance
     <package>.py            # Model data records
     rpio_knowledge.py       # Named knowledge classes, serialized by rpclpy
     rpio_expressions.py     # Pure mathematical/collection expression helpers

Package names that match Python standard-library modules, ``rpclpy``, or ``redis``
receive a ``robo_`` prefix in generated module names (for example, ``Json`` becomes
``robo_json.py``). This keeps model modules from shadowing application dependencies.
Names that normalize to the same Python identifier within a generated scope (such as
``class`` and ``class_``) are rejected with a collision diagnostic.

There is no deployed execution adapter, worker, polling loop, input queue, custom
serialization codec, or connection resolver. Architecture connections are resolved at
generation time into concrete callbacks and configuration. Subcomponents honor their
explicit AADL implementation selection. Without a selection, a classifier must have a
unique matching implementation; ambiguous roots or subcomponents are rejected instead of
choosing the first definition. Both public and private implementation definitions
participate in selection and architecture traversal. Private data and component
classifiers are available within their owning package. Cross-package references resolve
public classifiers; duplicate names across a package's public and private sections are
rejected. Data aliases may refer to existing records or supported primitive types.
Unresolved alias bases and classifier inheritance with added fields or behavior are
rejected; the generator does not substitute empty classes or discard bases. Send,
receive, and dispatch references must name declared ports. Sends require output or
bidirectional ports; receives and dispatch require input or bidirectional ports. Invalid
references are reported during generation. There is no ``ThreadStateMachine``,
``NodeSupport``, transition-object interpreter, or ``build_nodes`` bootstrap API.

Generate into a fresh directory when migrating from the earlier experimental backend.
The file writer preserves additional user files, so it does not remove an old
``runtime/`` directory automatically. New native output does not import it.

Each generated class follows the client pattern:

.. code-block:: python

   class Example(Node):
       def __init__(self, config, operations=None):
           super().__init__(config=config)
           # Generated application fields and callback continuation references.

       def register_callbacks(self):
           self.register_event_callback(topic, self.on_input)

The launcher loads ``config.json``, constructs all nodes, registers their callbacks,
initializes model knowledge, invokes ``Node.start``, and sends their initial events. Its
sleep loop only keeps the host process alive, as in the RPIO reference. Shutdown invokes
``Node.shutdown``. ``rpclpy`` owns the listeners and event delivery.

Knowledge and data exchange
---------------------------

Every model variable has its own named knowledge class. Generated properties read and
write that object using ``read_knowledge`` and ``write_knowledge``:

.. code-block:: python

   item = knowledge.Variable_Example_count(scope)
   item.value = 3
   node.write_knowledge(item)
   value = node.read_knowledge(lambda: knowledge.Variable_Example_count(scope)).value

The callable provides the instance scope when ``rpclpy`` obtains the object's key; the
client performs its normal object serialization and deserialization. Scope keeps
multiple instances of the same classifier independent. Class names remain importable so
the client's native object serialization works across processes. Records, tuples, sets,
maps, and sequences retain their Python types through that API. There is no tagged JSON
representation or bulk variable snapshot.

Plain event ports use ``publish_event(topic, {})``. Their input callbacks record the
event's arrival, and a receive on such a port yields ``None``.
Outputs that carry data write a native knowledge object and publish a notification,
following the DTI example's knowledge-plus-event structure. Their input callbacks
read the source object through ``read_knowledge``. The generated ``eventIn``,
``eventOut``, ``knowledgeIn``, and ``knowledgeOut`` configuration describes the
interfaces. ``Event_Manager_Config``, ``Message_Manager_Config``, ``Knowledge_Config``,
and ``Logger_Config`` are passed directly to the client. Edit their Redis host, port and
database before launching as necessary.

Separate message channels
-------------------------

Generate a project with model port traffic on the rpclpy message manager:

.. code-block:: console

   rt to-python generated/aadl/model.aadl.json --output generated/python --message-channels

The Python API accepts ``PythonCodegenOptions(message_channels=True)``.
With this option, ``messageIn`` and ``messageOut`` list the port topics in
``config.json``. Set ``Message_Manager_Config`` for the broker that carries port
traffic and ``Event_Manager_Config`` for workflow events. The generated message
callback forwards each valid message to a node-local event topic so that workflow
state and receive continuations run on the event listener.

Use ``publish_message(topic, "{}")`` for a payload-free port. For a port that
carries data, write the named object with ``write_knowledge`` and send a JSON
object with its name in the ``knowledge`` field. The input binding identifies the
expected class and scope. Without the option, model ports use ``publish_event``
and ``register_event_callback``.

Compiled behavior
-----------------

RoboChart control flow is compiled into ordinary Python callback methods. Automatic
steps publish events registered to their generated continuation callbacks. The
framework's event listener performs delivery, including loops; there is no custom
callback selector or scheduler.

A receive records the next generated continuation and returns immediately. The input's
registered callback resumes it when data arrives. It does not block the listener or
replay actions preceding the receive. Input availability and trigger-consumption flags
are fields of native knowledge objects, rather than entries in a private queue. The
current workflow position is also a named knowledge object; changes publish
``<scope>/phase`` events.

Entry/exit effects, guard precedence and duplicate flattened actions are handled at
generation time. Operation implementations remain application code, supplied as
constructor callbacks or preserved ``--operation-placeholders`` regions. The inspected
client has no distributed operation/service API to replace those calls.

Framework limits
----------------

This targets the ``rpclpy.node.Node`` API used by the worked DTI example and the
reference implementation in ``docs/rpio/rpio/clientLibraries/rpclpy/node.py``. That
client provides no timer or periodic callback API. The backend therefore rejects waits,
clocks, timed guards, deadlines, and during actions with a component-specific generation
error. It does not insert a custom timer or execution engine. The AADL stage still
preserves those constructs, but Python generation reports them as unsupported.

Object knowledge is the framework's latest-value store, not a FIFO. Rapid writes can
replace earlier values before a reader runs. Redis pub/sub is asynchronous and is not
durable across disconnects. This backend adopts those native RPIO semantics; it does not
claim equivalence with synchronous RoboChart rendezvous or queued message delivery.
Multi-object writes are separate operations.

Unresolved components and connection endpoints are reported during generation. Missing
source constants and application operations still require implementations. RPIO's own
callback error handling and subscription startup behavior apply.

Dependencies and validation
---------------------------

Install ``rpclpy`` and its dependencies, and run Redis. To use the local reference
checkout, add both ``docs/rpio/rpio/clientLibraries`` and ``docs/rpio`` to
``PYTHONPATH``, along with the generated directory. That checkout also needs ``redis``,
``PyYAML``, and ``paho-mqtt``.

``tests/codegen/test_backend.py`` verifies native event/knowledge exchanges,
request/reply continuations, fan-out through architectural relays, native record and
collection serialization, hierarchy/guard effects, and explicit unsupported feature
errors. It checks that generated files contain none of the removed execution machinery.

For the live test, set ``ROBOTRANSFORM_RPCLPY_PATH`` to the required reference import
paths (using the OS path separator), set ``ROBOTRANSFORM_REDIS_PORT``, and run:

.. code-block:: console

   python -m pytest tests/codegen/test_backend.py

The live test uses actual ``rpclpy`` object knowledge and Redis; the unit tests emulate
those APIs without replacing production code.
