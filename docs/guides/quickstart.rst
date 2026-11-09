Quick start
===========

RoboTransform turns a RoboChart model into native rpclpy nodes in two stages. First
build the AADL model. Then generate Python from that model.

Install the generator
---------------------

Use Python 3.14 or newer and uv 0.13.7 or newer. From the repository root, run:

.. code-block:: console

   uv sync --locked --no-dev

Generate an application
-----------------------

Choose a root RoboChart file. The first command loads its sibling imports and writes the
AADL model. The second command generates the Python application.

.. code-block:: console

   uv run --locked --no-dev rt to-aadl models/Example.rct --output generated/aadl
   uv run --locked --no-dev rt to-python generated/aadl/model.aadl.json --output generated/python

Use ``--strict-imports`` with ``to-aadl`` to reject missing imports. Both commands
require an output directory.

The first stage writes three kinds of file:

- ``model.aadl.json`` holds the versioned model used by Python generation.
- ``<Package>.aadl`` and ``messages.aadl`` show the readable architecture.
- ``<Package>.trace.json`` links generated elements to their RoboChart source.

Stage two reads ``model.aadl.json``. It can run without the original RoboChart files,
but it does not parse arbitrary AADL text.

Run the output
--------------

Install the generated ``requirements.txt`` in the application's environment. Set the
Redis connection details in ``config.json``, then run:

.. code-block:: console

   python generated/python/main.py

The application uses rpclpy for callbacks, events, and knowledge storage. It does not
need RoboTransform at runtime. See :doc:`/guides/rpclpy` for the generated layout and
framework limits.

Add operation bodies
--------------------

To generate editable operation methods, use:

.. code-block:: console

   uv run --locked --no-dev rt to-python generated/aadl/model.aadl.json --operation-placeholders --output generated/python

Fill in the marked operation regions. Regenerating with the same option keeps those
bodies. Operations can also be supplied as constructor callbacks.

Next, try the :doc:`small controller example </guides/examples>`, read the
:doc:`pipeline API </reference/pipeline>`, or set up the :doc:`development tools
</development/setup>`.
