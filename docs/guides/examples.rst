Example robot designs
=====================

Small controller
----------------

The :doc:`quickstart` uses this model. It shows how a controller can use an
input, remember a value, and change what it is doing when a condition is met.

.. literalinclude:: ../../tests/fixtures/models/artificial/04_state_machine_basics.rct
   :language: text

Navigation
----------

This example splits a navigation design across several RoboChart files.
Start with ``Navigation.rct``. RoboTransform loads imports it can find. This
example reports that ``sequence_toolkit.rct`` is missing, then continues.

.. code-block:: console

   uv run --locked --no-dev rt to-aadl tests/fixtures/models/navigation/Navigation.rct --output output/navigation-aadl
   uv run --locked --no-dev rt to-python output/navigation-aadl/model.aadl.json --operation-placeholders --output output/navigation-python

The second command marks places where you can add your own Python code for
actions from the design. If you run the same command again, RoboTransform
keeps the code inside those marked sections.
