Try RoboTransform
=================

Start with the small robot controller included in this project. You can make
the Python files without a robot or a running Redis server.

Install the tool
----------------

Install Python 3.14 or newer and uv 0.13.7 or newer. uv installs the Python
packages this project needs. Open a terminal in the project folder and run:

.. code-block:: console

   uv sync --locked --no-dev

Make the plan and the code
--------------------------

Run these two commands from the same folder.

.. code-block:: console

   uv run --locked --no-dev rt to-aadl tests/fixtures/models/artificial/04_state_machine_basics.rct --output output/aadl
   uv run --locked --no-dev rt to-python output/aadl --output output/python

The first command saves the plan in ``output/aadl``. You can read the
``.aadl`` files to see how the parts connect. The trace files tell you
where each part of the plan came from in the RoboChart design.
A transition is a step from one state to another. If it names a state
that does not exist, the command points to the problem and stops. Add ``--strict-imports`` to also stop when an
imported file is missing.

The second command reads the exported AADL directory and writes the Python
program to ``output/python``. You can also pass ``output/aadl/model.aadl.json``
as the input. See :doc:`/reference/pipeline` for the bundle format.

Run the program
---------------

Start Redis so the parts of the program can share signals and data. Put
the Redis address in ``output/python/config.json``. Use the same Python
installation for these two commands:

.. code-block:: console

   python -m pip install -r output/python/requirements.txt
   python output/python/main.py

See :doc:`rpclpy` to learn what the files do and :doc:`limits` to see
which features the tool supports.
