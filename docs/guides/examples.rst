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
