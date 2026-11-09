Conversion pipeline
===================

The pipeline has two independent stages: RoboChart -> AADL
intermediate model -> Python. ``pipeline.py`` composes them; the frontend and backend do
not import each other.

.. code-block:: console

   rt to-aadl model.rct --output generated/aadl
   rt to-python generated/aadl/model.aadl.json --output generated/python

``model.aadl.json`` is the executable boundary: a versioned, validated serialization of
the AADL dataclasses in ``aadl/model.py``. It retains nested actions, timing, type shapes,
message classifiers, and traceability. Stage two can run in a separate process after the
RoboChart source is removed. The readable ``.aadl`` files are architecture projections;
they omit some executable behavior extensions. The backend does not parse arbitrary AADL
text or reconstruct behavior from comments.

See :doc:`/reference/design` for the design rationale and the current coverage of each
RoboChart-to-AADL and AADL-to-Python transformation.

Parsing
-------

- The grammar in ``src/robotransform/frontend/robochart.tx`` is loaded with textX.
- The authoritative grammar and metamodel are
  ``docs/reference/language/robochart.xtext`` and ``robochart.ecore``.

- Keyword boundaries and decimal literals follow the original grammar. State
  bodies must parse as nodes, transitions, and actions; there is no opaque-text
  fallback. Files are reread on each conversion.

- Model classes come from ``src/robotransform/frontend/model.py``.
- Each ``.rct`` file is parsed into a ``Package`` object by
  ``robotransform.frontend.parser.parse_robochart``.

Preprocessing
-------------

- ``src/robotransform/frontend/processors.py`` applies small normalizations to the parsed
  model by expanding grouped variable declarations and carrying their modifiers.
  ``frontend/types.py`` reads type shapes directly from the parsed tree.

Conversion
----------

- ``src/robotransform/frontend/convert.py`` walks each ``Package`` and produces an
  ``AADLPackage`` (see ``src/robotransform/aadl/model.py``).

- Each RoboChart concept is mapped to a corresponding AADL concept
  (see :doc:`/reference/mapping` for the rules).

- The converter builds both *types* (e.g., ``system``, ``process``, ``thread``,
  ``data``) and *implementations* (e.g., ``system implementation``), then links
  them via subcomponents and connections.

- The converter emits state-machine behaviour in thread implementations with
  the AADL Behavior Annex.

- The converter infers initial Behavior Annex states from transitions leaving
  ``initial`` nodes. If no explicit initial transition is found, the first state
  becomes initial.

Python generation
-----------------

- ``src/robotransform/codegen/api.py`` consumes ``AADLPackage`` objects or a
  path to ``model.aadl.json`` and emits
  Python source strings.

- ``generate_python_from_aadl`` returns native rpclpy nodes, named knowledge
  objects, model data modules, configuration, a launcher, and requirements.

- Architecture connections are resolved at generation time. RPIO handles
  callbacks, event delivery, object serialization, knowledge storage, and lifecycle.

- ``aadl/io.py`` owns the schema and rejects unknown versions, types, and fields.
- ``expressions/syntax.py`` owns expression parsing and Python AST translation.
- Statements are parsed by ``robochart.tx`` and lowered by ``frontend/behavior.py``
  into structured AADL actions. ``codegen/node.py`` compiles those actions into
  native node callbacks; there is no separate action parser or helper runtime.
  ``expressions/compiler.py`` lowers expressions to Python callables, shared by
  evaluation and rpclpy generation. Shared mathematical helpers live in
  ``expressions/helpers.py``. Deployed code contains no parser or execution engine.

- Schema version 3 stores concrete action nodes: ``Assignment``, ``Send``,
  ``Receive``, ``CallOperation``, ``Wait``, ``ResetClock``, ``If``, ``Sequence``,
  and ``Skip``. Text, source, deadline, and state-action role are common metadata.
  A sequence preserves order and repetition; its deadline covers the whole sequence.

- ``ConditionGuard`` stores an optional condition and explicit dispatch events.
  ``ElseGuard`` stores only dispatch events and is eligible when no ordinary
  transition is enabled. Dispatch events gate the whole condition, including
  disjunctions, and must be available for an else transition too.

- Regenerate version 1 or 2 models using ``rt to-aadl``. There is no automatic
  conversion from the old action wrappers or string-based guard fields.

- Use the named stage modules. Compatibility facades and the positional CLI have
  been removed; the CLI exposes only ``to-aadl`` and ``to-python``.

RPIO reference
--------------

The reference under ``docs/rpio`` separates AADL model parsing, message generation, and
process/component generation, and preserves custom-code regions during regeneration.
RoboTransform uses that workflow: typed AADL is the boundary, message classifiers are
carried with the architecture, and ``output.write_generated_files`` preserves named
operation bodies per component. Generated code imports the installed rpclpy client; it
does not vendor the reference implementation.

Nested states
-------------

RoboChart models sometimes use hierarchical states (a state that contains its own
internal states and transitions). The converter flattens nested states into Behavior
Annex states using scoped names such as ``Parent__Child``.

Nested transitions are collected from the parent state's body and resolved in that local
scope. Entry and exit actions are attached according to the states a transition crosses:
child-to-child transitions use child actions, while transitions entering or leaving a
parent include the parent entry or exit action where applicable.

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

Rendering
---------

``generate_aadl_bundle`` builds the model once, renders each package through
``AADLPackage.to_aadl()``, and serializes that same model to ``model.aadl.json``.
Message classifiers are aliases to the model's data definitions. There are no separate
message templates or RoboChart-based text generators.

Entry points
------------

Import APIs from their owning modules. The root package has no dynamic exports.

- ``robotransform.frontend.convert.generate_aadl_model`` returns AADL packages.
- ``robotransform.frontend.convert.generate_aadl_bundle`` returns named files.
- ``robotransform.codegen.api.generate_python_from_aadl`` accepts packages
  or a path to ``model.aadl.json`` and returns named Python files.

- ``robotransform.pipeline.generate_python`` composes both stages.
- ``robotransform.frontend.parser.Store`` loads multiple input files and their imports.
- ``robotransform.output.write_generated_files`` writes a bundle, preserving
  operation implementations.
