How the generated program works
===============================

RoboTransform makes Python files that use a library called rpclpy. The
library helps the parts of the program send signals and share data. It uses
Redis to deliver those signals and store data.

Find your way around the files
------------------------------

- ``main.py`` starts the program and shuts it down when you stop it.
- ``config.json`` tells the program how to connect to Redis and which signals
  each part sends or receives.
- ``requirements.txt`` lists the Python packages the program needs.
- ``nodes/`` holds the Python code for the parts of the design. Each part
  runs a piece of code when a signal arrives. This is called a callback.

Add your own actions
--------------------

Your design may ask the robot to do something like read a sensor. Use
``--operation-placeholders`` when you run ``rt to-python`` to make marked
sections for those actions. Add your code inside the marks so a later run can
keep it. If you create the nodes from your own Python code, you can also
pass in the functions that carry out those actions.

Generate model-defined operations
---------------------------------

Run ``rt to-python model.aadl.json --output app --fully-generated`` to
compile called RoboChart operations and resolve operation references from the
saved model. The Python API exposes the same mode through
``PythonCodegenOptions(fully_generated=True)``. Regenerate older AADL bundles
from their RoboChart source to include operation bodies.

This mode supports synchronous operations with flat, acyclic control flow
that reaches a final state. Operation methods can use parameters and local
variables, branch, send on the caller's output ports, wait, and call other
model-defined operations. Generation reports unresolved calls, invalid
argument counts, recursion, receives, and timed or event-triggered transitions
inside operation bodies.

Timed state-machine actions
---------------------------

In fully generated mode, ``wait(seconds)`` suspends the current action
sequence while the node continues to receive events. It resumes the
sequence through the same rpclpy event listener. The duration is a finite,
non-negative number of seconds.

The RoboChart converter preserves waits and clock resets as structured actions
in ``model.aadl.json``. The Python generator splits a state action sequence
at each wait and emits a callback for the remaining actions. In a
model-defined operation, the generated Python generator yields the duration,
retaining its local variables until the node resumes it.

The generated bundle includes ``rpio_timing.py``. It starts a Python timer
for the requested delay. When the timer fires, it publishes an internal
event on the node's ``<scope>/timer`` topic through rpclpy and Redis. The
node's event listener checks that the timer is still current, then runs the
next callback or resumes the operation. Incoming port messages can still
update the node's input data while the action sequence is suspended. Node
shutdown cancels pending timers.

``#clock`` records a monotonic timestamp. ``since(clock)`` subtracts
that timestamp from the current monotonic time. The node records state-entry
timestamps for ``sinceEntry(state)`` in the same way. If a clock guard is
false, the generator schedules another check at roughly 10 ms intervals
while any events required by that guard are pending. A clock guard without
an event trigger can therefore become true without new input.

A simple state's during action starts once per activation after its entry
actions, when no outgoing transition is selected. Its waits and receives
suspend independently of the transition action sequence. The event listener
checks outgoing transitions before resuming the during action. An outgoing
transition cancels the suspended action before exit, including when a
self-transition then re-enters the state. Model output uses the configured
rpclpy event or message channel, and action continuations use the node's
event listener.

For example, a transition out of ``Waiting`` with the guard
``sinceEntry(Waiting) >= 1`` can fire on the first guard check at or after
one second. Timer scheduling and Redis delivery affect the actual time.
Generation reports deadlines and ``during`` actions as unsupported.

Install the generated requirements, start Redis, and run ``python main.py``
from the output directory. The generated program needs no operation callbacks
or edits to its source files.

How parts share data
--------------------

Each part can send a signal on its own or send one with a link to a stored
value. One part can wait for a signal while the others keep working.

By default, the program sends all signals on the same kind of channel.
To use a separate channel for signals between parts, add
``--message-channels`` to ``rt to-python``. In ``config.json``, use
``Message_Manager_Config`` for signals between parts and
``Event_Manager_Config`` for signals within a part.

See :doc:`limits` before running the generated program. The
:doc:`conversion reference </reference/pipeline>` shows how to call the
generator from Python.
