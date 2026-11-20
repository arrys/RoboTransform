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

You can move the JSON file to another machine and generate Python there
without the RoboChart files. The Python generator reads the JSON model or
AADL objects passed in from Python. To update a version 1 or 2 JSON model,
run ``rt to-aadl`` again with the original RoboChart source.

See :doc:`mapping` for how RoboChart concepts are translated and
:doc:`/development/source` for where to find the code.

Traceability sidecars
---------------------

``generate_aadl_bundle`` produces ``model.aadl.json``, the split AADL files, and one
``<Package>.trace.json`` sidecar for every package containing Behavior Annex state
machines. The sidecar keeps source metadata separate from the readable AADL. It maps flattened states
and generated transition identifiers back to their RoboChart source.

Each state entry records its source file, line, column and source offsets, its AADL
name, original hierarchical path, complete ancestor chain, parent path, and zero-based
nesting depth. Each transition entry records the same source location together with its
local scope, original source and target state paths, source and target depths, depth
change, common ancestor, and the exact state paths exited and entered. For example::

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

The sidecar also contains a ``state_machines`` summary for every Behavior Annex
implementation. It reports state and transition counts, maximum nesting depth, and the
number of states at each depth. This makes unexpectedly deep or heavily flattened state
machines visible without walking every element.

Filter the named files returned by ``generate_aadl_bundle`` when only AADL text or trace
sidecars are needed.

Entry points
------------

Import APIs from the modules that define them.

- ``robotransform.frontend.convert.generate_aadl_model`` returns AADL packages.
- ``robotransform.frontend.convert.generate_aadl_bundle`` returns named files.
- ``robotransform.codegen.api.generate_python_from_aadl`` accepts packages
  or a path to ``model.aadl.json`` and returns named Python files.

- ``robotransform.pipeline.generate_python`` composes both stages.
- ``robotransform.frontend.parser.Store`` loads multiple input files and their imports.
- ``robotransform.output.write_generated_files`` writes a bundle, preserving
  operation implementations.
