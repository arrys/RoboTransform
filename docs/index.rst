RoboTransform
=============

RoboTransform turns a robot design into Python code. Imagine a small robot
that drives until it sees a wall. A design can say when the robot should stop
and which part should send the stop signal.

How it works
------------

1. You write the design in RoboChart, a language for describing how robots
   behave.
2. RoboTransform turns the design into AADL, a plan that shows the parts and
   how they connect. It saves a copy of the plan in a file called
   ``model.aadl.json``.
3. RoboTransform reads that file and writes Python code for the parts.
   The code uses a Python library called rpclpy to pass signals and share
   information.

You supply any actions that depend on your robot, such as how to turn its
motors. You can generate the code on your computer before connecting any
hardware.

.. toctree::
   :maxdepth: 1
   :caption: Get started

   guides/quickstart
   guides/examples
   guides/rpclpy

.. toctree::
   :maxdepth: 1
   :caption: Technical reference

   reference/pipeline
   reference/design
   reference/mapping
   reference/states
   reference/types
   reference/expressions
   reference/grammar

.. toctree::
   :maxdepth: 1
   :caption: Work on the project

   development/setup
   development/writing
   development/source
   development/roadmap
   development/benchmarks

.. toctree::
   :maxdepth: 1
   :caption: Research and test results

   verification/expressions
   verification/results
   verification/unsupported