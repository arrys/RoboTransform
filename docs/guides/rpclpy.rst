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

An operation is a named task in the model. In this mode, each operation
starts when called and must reach a final state without looping or using
nested states. It can take inputs, store temporary values, choose a path,
send a signal, wait, or call another operation. The generator reports missing
operations and wrong input counts. It also reports calls that loop back to
the same operation, receives, and transitions that wait for a timer or signal.

Timed state-machine actions
---------------------------

In fully generated mode, ``wait(seconds)`` suspends the current action
sequence while the node continues to receive events. It resumes the
sequence through the same rpclpy event listener. The duration is a finite,
non-negative number of seconds.

The saved model records waits and clock resets. The Python generator splits
a list of actions at each wait. It makes a function to run the remaining
actions. An operation keeps its temporary values while it waits.

The file ``rpio_timing.py`` sets a Python timer. When time runs out, rpclpy
and Redis send a signal on the node's ``<scope>/timer`` topic. A node is a
running part of the program. It checks that the timer still applies before
running the next action. The node can receive new data while it waits.
Stopping the node cancels its timers.

``#clock`` records a time on a clock that never goes backward. ``since(clock)`` tells you how
much time has passed since that reset. ``sinceEntry(state)`` tells you how
long ago the node entered a state. A guard is a rule that must pass before
a transition can run. If a time guard is false, the node checks it again
roughly every 10 milliseconds while any signals it needs are pending.
A time guard that needs no signal can pass on its own.

A simple state has no states inside it. Each time the node enters a simple
state, it runs the entry actions first. If the node stays in that state,
it starts the ``during`` action once. That action can pause while it waits
for a signal or a timer. The node checks whether it should leave the state
before it resumes the action. Leaving cancels the paused action, even when
the node returns to the same state. The node sends model output on the
channel chosen in its settings.

For example, a transition out of ``Waiting`` with the guard
``sinceEntry(Waiting) >= 1`` can fire on the first guard check at or after
one second. Timer scheduling and Redis delivery affect the actual time.
See :doc:`limits` for the restrictions on timed actions.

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
