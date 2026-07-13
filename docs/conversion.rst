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
own internal states and transitions). In the current grammar and converter, only
the top-level nodes of a ``StateMachineDef`` are converted into Behavior Annex
states. Nested state content lives inside the parent state's body and is not
expanded into additional AADL components.

As a result, the parent state becomes the single Behavior Annex state
representing that nested behavior. If you need explicit AADL states for nested
states, flatten the state machine or refactor the nested behavior into its own
``stm`` block.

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
