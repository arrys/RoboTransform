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

How parts share data
--------------------

Parts can send a signal by itself or send a signal tied to a stored value.
A part can wait for a signal while other parts keep working.

By default, both port signals and internal steps use rpclpy events. To give
port signals their own channel, pass ``--message-channels`` to ``rt to-python``.
In ``config.json``, set ``Message_Manager_Config`` for the port channels and
``Event_Manager_Config`` for the internal steps.

What to check before using the program
--------------------------------------

- Redis keeps the latest shared value. If a sender writes two values before
  the reader checks, the reader may only see the second one. Signals sent
  while a listener is disconnected can be missed.
- The Python generator stops if the design asks for timed behavior such as
  waits or deadlines. The AADL plan can still describe that behavior.
- Use a fresh output folder if you have files from an older generator.
  RoboTransform leaves extra files in the folder when you generate again.

See the :doc:`conversion reference </reference/pipeline>` for how to call
the generator from Python.