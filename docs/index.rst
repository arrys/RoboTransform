RoboTransform
=============

RoboTransform turns a robot design into Python code. For example, a design
can say that a robot should stop when a sensor spots a wall.

Try the :doc:`small robot example <guides/quickstart>`. You only need a
computer to make the files.

How it works
------------

1. You write the design in RoboChart, a language for describing how robots
   behave.
2. RoboTransform makes a plan of the parts and how they connect. It uses a
   format called AADL and saves the plan in ``model.aadl.json``.
3. RoboTransform reads that file and writes Python code for the parts.
   The code uses a Python library called rpclpy to pass signals and share
   information.

You write the code that controls your own robot's hardware, such as the
code that turns its motors.

.. toctree::
   :maxdepth: 1
   :caption: Get started

   guides/quickstart
   guides/examples
   guides/rpclpy
   guides/limits

.. toctree::
   :maxdepth: 1
   :caption: Technical reference

   reference/pipeline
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
   development/benchmarks

.. toctree::
   :maxdepth: 1
   :caption: Research and test results

   verification/expressions
   verification/results
   verification/unsupported
