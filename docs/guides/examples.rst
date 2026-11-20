Example robot designs
=====================

Small controller
----------------

The :doc:`quickstart` uses this model. It shows how a controller can use an
input, remember a value, and change what it is doing when a condition is met.

.. literalinclude:: ../../tests/fixtures/models/artificial/04_state_machine_basics.rct
   :language: text

Two state machines
------------------

This model has two state machines in one file. The first sends a ``ready``
signal. The second waits for that signal before it responds. The model
needs no imports.

.. literalinclude:: ../../tests/fixtures/models/artificial/05_controller_connections.rct
   :language: text

From the project folder, run:

.. code-block:: console

   uv run --locked --no-dev rt to-aadl tests/fixtures/models/artificial/05_controller_connections.rct --strict-imports --output output/connected-aadl
   uv run --locked --no-dev rt to-python output/connected-aadl/model.aadl.json --output output/connected-python

The generated ``nodes/`` folder holds the Python code for both state machines.
