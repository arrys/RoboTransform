Conversion Pipeline
###################

This project converts RoboChart packages into AADL packages through a small, explicit
pipeline. The implementation is intentionally simple and keeps the conversion rules
in code rather than in configuration.

See :doc:`design` for the design rationale and the current coverage of each
RoboChart-to-AADL and AADL-to-Python transformation.

Parsing
=======

- The grammar in ``src/robotransform/robochart.tx`` is loaded with textX.
- Model classes come from ``src/robotransform/concepts.py``.
- Each ``.rct`` file is parsed into a ``Package`` object by
  ``robotransform.utils.parse_robochart``.

Pre-processing
==============

- ``src/robotransform/processors.py`` applies small normalizations to the parsed
  model (for example flattening function and product types).

Conversion
==========

- ``src/robotransform/convert.py`` walks each ``Package`` and produces an
  ``AADLPackage`` (see ``src/robotransform/aadl.py``).
- Each RoboChart concept is mapped to a corresponding AADL concept
  (see ``docs/mapping.rst`` for the rules).
- The converter builds both *types* (e.g., ``system``, ``process``, ``thread``,
  ``data``) and *implementations* (e.g., ``system implementation``), then links
  them via subcomponents and connections.
- The converter emits state-machine behaviour in thread implementations with
  the AADL Behavior Annex.
- The converter infers initial Behavior Annex states from transitions leaving
  ``initial`` nodes. If no explicit initial transition is found, the first state
  becomes initial.

Python Generation
=================

- ``src/robotransform/codegen.py`` consumes ``AADLPackage`` objects and emits
  Python source strings.
- ``generate_python_from_aadl`` writes one module per AADL package plus a small
  runtime module.
- The Python target currently represents AADL systems, processes, threads,
  data types, ports, subprogram access features, and Behavior Annex transition
  tables.
- Python generation does not parse AADL text. Use ``generate_aadl_model`` when
  composing the full RoboChart-to-Python path.

Nested States
=============

RoboChart models sometimes use hierarchical states (a state that contains its
own internal states and transitions). The converter flattens nested states into
Behavior Annex states using scoped names such as ``Parent__Child``.

Nested transitions are collected from the parent state's body and resolved in
that local scope. Entry and exit actions are attached according to the states a
transition crosses: child-to-child transitions use child actions, while
transitions entering or leaving a parent include the parent entry or exit action
where applicable.

Traceability Sidecars
=====================

``generate_aadl_bundle`` produces the split AADL files together with one
``<Package>.trace.json`` sidecar for every package containing Behavior Annex
state machines. The AADL remains standard and OSATE-compatible; the JSON maps
flattened states and generated transition identifiers back to their RoboChart
source.

Each state entry records its source file, line, column and source offsets, its
AADL name, original hierarchical path, complete ancestor chain, parent path,
and zero-based nesting depth. Each transition entry records the same source
location together with its local scope, original source and target state paths,
source and target depths, depth change, common ancestor, and the exact state
paths exited and entered. For example::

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

The sidecar also contains a ``state_machines`` summary for every Behavior
Annex implementation. It reports state and transition counts, maximum nesting
depth, and the number of states at each depth. This makes unexpectedly deep or
heavily flattened state machines visible without walking every element.

Use ``generate_aadl_files`` when only AADL model units are wanted, or
``generate_aadl_trace_files`` when only the JSON sidecars are needed.

Rendering
=========

- ``generate_logical_aadl`` renders the in-memory ``AADLPackage`` objects using
  the Jinja template ``src/robotransform/templates/logical.aadl.jinja``.
- ``generate_messages_aadl`` renders the supporting message package using
  ``src/robotransform/templates/messages.aadl.jinja``.
- ``generate_aadl`` returns both outputs as ``(messages, logical)``.
- The template calls ``to_aadl()`` on the AADL model classes, which emit
  concrete AADL syntax.
- The resulting output is a standard AADL package with a ``public`` section
  and optional ``with`` clauses for common packages (e.g., ``Base_Types`` and
  ``messages``).

Entry Points
============

- ``robotransform.convert.generate_aadl`` accepts either a single ``Package`` or
  a ``Store`` and returns ``(messages, logical)`` AADL text.
- ``robotransform.convert.generate_logical_aadl`` returns only the logical AADL
  packages.
- ``robotransform.convert.generate_messages_aadl`` returns only the supporting
  ``messages`` package.
- ``robotransform.utils.Store`` loads one or more ``.rct`` files and resolves
  imports before conversion.
- ``robotransform.codegen.generate_python_from_aadl`` accepts an ``AADLPackage``
  or iterable of ``AADLPackage`` objects and returns generated Python files as a
  ``dict[str, str]``.
