Design and coverage
===================

Why AADL
--------

AADL gives us a plan of the parts, the data they share, and the links between
them. You can inspect that plan before generating Python.

The same plan feeds both outputs. This keeps the mapping in one place and
lets us test code generation without running the RoboChart parser.

What the tool supports
----------------------

- From RoboChart, you can generate readable AADL files, a saved JSON model,
  and files that point back to the source. See :doc:`mapping` for the rules.
- From the saved model, you can generate Python files that use rpclpy. See
  :doc:`../guides/rpclpy` for runtime limits.
- The tool works in one direction. To change a design, edit the RoboChart
  source and generate it again.

See :doc:`pipeline` for commands and Python entry points.
