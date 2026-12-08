Example robot designs
=====================

Small controller
----------------

The :doc:`quickstart` uses the :ref:`small controller example
<small-controller-mapping>`. It changes state when it receives a signal
and its speed is zero.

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

Navigation case study
---------------------

This RoboSAPIENS case study shows how a robot can avoid obstacles and
adapt when a sensor stops working or its view is blocked. The project
includes RoboChart models, AADL files, and source code. Find them in the
`Navigation Case Study repository <https://github.com/UoY-RoboStar/navigation-case-study>`_.

The case study also includes tests for FDR, a tool for checking how a
model behaves. Open the
`CSP test file <https://github.com/UoY-RoboStar/navigation-case-study/blob/main/Concept/RoboChart/Adaptation_checks.csp>`_
in FDR to run the checks.

You can generate and run Python from the navigation example in this project.
Start Redis and install the generated requirements before running the program.

.. code-block:: console

   rt to-aadl tests/fixtures/models/navigation/Navigation.rct --output output/navigation-aadl
   rt to-python output/navigation-aadl/model.aadl.json --output output/navigation-python
   python -m pip install -r output/navigation-python/requirements.txt
   python output/navigation-python/main.py

For the recognised navigation machines, generation includes Python implementations
of the scan, mask, and rotation subprograms. The settings file gives the range limit, window length, and cutoffs for the
scan. It can also tell the program to ignore part of the scan behind the
robot. The program treats out-of-range readings, infinity, and missing
numbers marked NaN as blocked. The simulated tests use the default settings.

The live tests publish scans on the Control interface topic through rpclpy and
check the commands produced by Execute. They cover direct acceptance and rejection
followed by a full-spin replan. Run them with Redis and rpclpy available:

.. code-block:: console

   python -m pytest tests/codegen/test_navigation.py

Set ``ROBOTRANSFORM_SMOKE_REDIS_HOST`` to enable the Redis cases. The test
environment must be able to import ``rpclpy`` and ``redis``.

Laptop refurbishing case study
------------------------------

This RoboSAPIENS case study includes a robot design for finding screws
in laptops. It has RoboArch and RoboChart models, an AADL design, and
implementation code. Find them in the
`Laptop Refurbishing Case Study repository <https://github.com/UoY-RoboStar/laptop-refurbishing-case-study>`_.

The separate `RPIO screw detection repository <https://github.com/saharnn96/rpio-ScrewDetection>`_
contains Python code that uses rpclpy to find screws and adjust how it
takes pictures. The repo includes a simulation you can run without a
camera or robot.
