From RoboChart to Python
========================

The first command reads RoboChart and writes the AADL model. The second
reads that model and writes a Python program.

.. code-block:: console

   rt to-aadl model.rct --output output/aadl
   rt to-python output/aadl --output output/python

Why AADL
--------

AADL gives you a plan you can inspect before generating Python. It shows
the parts, the data they share, and how they connect. Both the readable
AADL files and the Python code come from the same model, so we can test
Python generation separately from the RoboChart parser.

The AADL bundle
---------------

An AADL bundle is a group of files that describe one design.

- ``.aadl`` files show the parts of the design and how they connect.
- ``model.aadl.json`` is a standalone generator input containing the complete
  model, including nested actions, timing, and collection types.
- ``.trace.json`` files point back to the RoboChart source.

Keep the exported AADL files together. The generator reads the parts and
their connections. It reads the ports where each part sends or receives data.
For the six navigation threads, the Behavior Annex also gives it the code
steps to generate.

``RoboTransform_Codegen.aadl`` lists the packages in ``Package_Order`` and
the packages with runnable annex steps in ``Executable_Annexes``.
``Extra_Data`` stores details such as the number of rows and columns in a
matrix. It also stores actions that the exporter cannot write as runnable
annex steps.

Use a fresh output folder if you rename or remove a package. Old AADL files
in that folder can stop Python generation.

See :doc:`mapping` for how RoboChart concepts are translated and
:doc:`/development/source` for where to find the code.

Find where a state came from
----------------------------

``generate_aadl_bundle`` writes one ``<Package>.trace.json`` file for each
package with a state machine. Open that file to find the RoboChart line
that produced a state or a move between states. For example, this entry
points to the ``Attempt`` state inside ``Recovering``::

   {
     "ArtificialNestedTiming::RecoveryLoop.impl.Recovering__Attempt": {
       "kind": "state",
       "source_file": "07_nested_states_timing.rct",
       "source_line": 12,
       "source_column": 5,
       "aadl_name": "Recovering__Attempt",
       "robochart_path": ["Recovering", "Attempt"],
       "parent": "Recovering",
       "parent_path": ["Recovering"],
       "ancestors": ["Recovering"],
       "nesting_depth": 1
     }
   }

The ``state_machines`` summary counts the states and the moves between them.
It also shows how many states are inside other states and how deep they go.

Python functions
----------------

Import APIs from the modules that define them.

- ``robotransform.robochart.convert.generate_aadl_model`` returns AADL packages.
- ``robotransform.robochart.convert.generate_aadl_bundle`` returns named files.
- ``robotransform.codegen.api.generate_python_from_aadl`` accepts packages
  or a path to the exported AADL directory or ``model.aadl.json`` and returns
  named Python files.
- ``robotransform.pipeline.generate_python`` runs both steps.
- ``robotransform.robochart.parser.Store`` loads multiple input files and their imports.
- ``robotransform.output.write_generated_files`` writes a bundle, preserving
  operation implementations.
