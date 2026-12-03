Conversion pipeline
===================

The first command reads RoboChart and writes the AADL model. The second
reads that model and writes a Python program.

.. code-block:: console

   rt to-aadl model.rct --output output/aadl
   rt to-python output/aadl/model.aadl.json --output output/python

Why AADL
--------

AADL gives you a plan you can inspect before generating Python. It shows
the parts, the data they share, and how they connect. Both the readable
AADL files and the Python code come from the same model, so we can test
Python generation separately from the RoboChart parser.

The AADL bundle
---------------

The bundle contains three kinds of files.

- ``.aadl`` files show the parts of the design and how they connect.
- ``model.aadl.json`` is the complete model used to generate Python. It also
  holds details such as nested actions, timing, and collection types.
- ``.trace.json`` files point back to the RoboChart source.

You can also generate Python from a directory containing only the exported
``.aadl`` files::

   rt to-python output/aadl --output output/python

The directory input reads component declarations, ports, subcomponents,
and connections from the exported AADL packages. The six navigation
threads also take their executable transitions and actions from their
Behaviour Annexes.

``RoboTransform_Codegen.aadl`` declares an AADL property set containing
``Package_Order`` and ``Executable_Annexes``. Its ``Extra_Data`` record
constants describe individual values that the declarations and annexes
do not carry, such as collection element types and dimensions. For models
outside the executable navigation annex profile, this includes actions
and operation bodies that the exporter cannot yet emit as executable
annex statements. This input supports the subset emitted by RoboTransform.
The standalone ``model.aadl.json`` input remains supported.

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

Entry points
------------

Import APIs from the modules that define them.

- ``robotransform.robochart.convert.generate_aadl_model`` returns AADL packages.
- ``robotransform.robochart.convert.generate_aadl_bundle`` returns named files.
- ``robotransform.codegen.api.generate_python_from_aadl`` accepts packages
  or a path to ``model.aadl.json`` and returns named Python files.

- ``robotransform.pipeline.generate_python`` composes both stages.
- ``robotransform.robochart.parser.Store`` loads multiple input files and their imports.
- ``robotransform.output.write_generated_files`` writes a bundle, preserving
  operation implementations.
