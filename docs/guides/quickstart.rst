Try RoboTransform
=================

Start with the small robot controller included in this project. You can make
the Python files without a robot or a running Redis server.

Install the tool
----------------

Install Python 3.14 or newer and uv 0.13.7 or newer. Open a terminal in the
project folder and run the following command. It installs the project's
Python packages.

.. code-block:: console

   uv sync --locked --no-dev

Make the plan and the code
--------------------------

Run these two commands from the same folder.

.. code-block:: console

   uv run --locked --no-dev rt to-aadl tests/fixtures/models/artificial/04_state_machine_basics.rct --output output/aadl
   uv run --locked --no-dev rt to-python output/aadl/model.aadl.json --output output/python

The first command writes the robot's plan to ``output/aadl``. The
``.aadl`` files show the parts and their connections. Trace files point back
to the RoboChart design. Use ``--strict-imports`` if you want the command to
stop when an imported file is missing.

The second command reads ``model.aadl.json`` from that folder and writes a
Python program to ``output/python``. You can use the JSON file on its own to
generate the program again.

Run the program
---------------

Install the packages listed in ``output/python/requirements.txt`` in the
Python environment where you will run the program. Make sure that environment
can install rpclpy. Start Redis, a service that helps the parts share signals
and data, and set its address in ``output/python/config.json``.

.. code-block:: console

   python -m pip install -r output/python/requirements.txt
   python output/python/main.py

Read :doc:`rpclpy` to learn what the files do and which kinds of robot designs
the generator supports.