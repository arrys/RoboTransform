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
2. RoboTransform exports a bundle in AADL that describes the parts, their
   connections, and their behaviour.
3. RoboTransform generates Python from the exported AADL directory or its
   ``model.aadl.json`` file. The generated code uses rpclpy to exchange
   signals and share data.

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
