Conversion Pipeline
###################

This project converts RoboChart packages into AADL packages through a small, explicit
pipeline. The implementation is intentionally simple and keeps the conversion rules
in code rather than in configuration.

Parsing
=======

- The grammar in ``src/robotransform/robochart.tx`` is loaded with textX.
- Model classes come from ``src/robotransform/concepts.py``.
- Each ``.rct`` file is parsed into a ``Package`` object (see ``robotransform.main``).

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
- The converter infers initial modes from transitions leaving ``initial`` nodes.
  If no explicit initial transition is found, the first state becomes initial.

Rendering
=========

- ``dump_aadl`` renders the in-memory ``AADLPackage`` objects using the
  Jinja template ``src/robotransform/templates/aadl.jinja``.
- The template calls ``to_aadl()`` on the AADL model classes, which emit
  concrete AADL syntax.
- The resulting output is a standard AADL package with a ``public`` section
  and optional ``with`` clauses for common packages (e.g., ``Base_Types`` and
  ``messages``).

Entry Points
============

- ``robotransform.convert.dump_aadl`` accepts either a single ``Package`` or a
  ``Store`` and returns (or writes) the generated AADL text.
- ``robotransform.main.Store`` can load a directory of ``.rct`` files and resolve
  imports before conversion.
