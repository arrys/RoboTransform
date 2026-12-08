Where the code lives
====================

.. code-block:: text

   src/robotransform/
     robochart/      Reads RoboChart and builds the AADL model
     aadl/           Defines the AADL model and handles textual and JSON exports
     codegen/        Turns the AADL model into Python for rpclpy
     expressions/    Parses, compiles, and evaluates expressions
     cli.py          Handles terminal commands
     __main__.py     Starts the CLI with python -m robotransform
     pipeline.py     Runs both stages from Python
     output.py       Writes files and keeps edits in marked operation sections

See :doc:`/reference/pipeline` for commands and Python entry points.
