Source layout
=============

The source tree follows the transformation stages. Import stage APIs from their owning
modules. The frontend, AADL, and codegen package initializers do not import other stages
or re-export their APIs. The expressions package retains its small public compilation
and evaluation API.

.. code-block:: text

   src/robotransform/
     frontend/       RoboChart parsing, extraction, and AADL lowering
     aadl/           Portable model, JSON interchange, and message classifiers
     codegen/        Native rpclpy Python generation
     expressions/    Expression parsing, compilation, and mathematical helpers
     cli.py          Command-line argument handling
     __main__.py     python -m robotransform entry point
     pipeline.py     Optional composition of both transformation stages
     output.py       Artifact writing and operation-region preservation

Frontend
--------

``frontend/parser.py`` loads models and sibling imports. Its grammar, ``robochart.tx``,
lives alongside ``model.py`` and ``processors.py``. ``convert.py`` builds AADL packages,
delegating type handling to ``types.py`` and statement lowering to ``behavior.py``.
``extraction.py`` exposes expressions and function contracts with source locations;
``names.py`` handles source naming and slices.

AADL boundary
-------------

``aadl/model.py`` defines the portable architecture and behavior objects. ``aadl/io.py``
validates and serializes them; ``messages.py`` builds supporting message classifiers.
The JSON schema identifier remains ``robotransform.aadl`` at version 3. Moving Python
modules does not change serialized models.

Python generation
-----------------

``codegen/api.py`` owns ``PythonCodegenOptions`` and ``generate_python_from_aadl``.
``generator.py`` resolves architecture instances and creates the configuration, data
modules, knowledge classes, and launcher. ``node.py`` compiles one component's behavior
into callbacks. ``types.py`` owns classifier resolution and Python data types;
``names.py`` owns generated names and collision checks.

Dependencies run from the API to the generator, then to node, type, and naming helpers.
These modules do not import the frontend or import back into the API.

Expressions
-----------

``expressions/syntax.py`` parses expressions, ``compiler.py`` lowers them,
``evaluation.py`` provides interactive evaluation, and ``helpers.py`` contains the
mathematical and collection operations copied into generated applications. See
:doc:`/reference/expressions` for usage and semantics.

Canonical imports
-----------------

.. code-block:: python

   from robotransform.frontend.convert import generate_aadl_bundle, generate_aadl_model
   from robotransform.frontend.parser import Store, parse_robochart
   from robotransform.aadl.io import dumps_aadl, loads_aadl
   from robotransform.aadl.model import AADLPackage
   from robotransform.codegen.api import PythonCodegenOptions, generate_python_from_aadl
   from robotransform.output import write_generated_files

The frontend and Python generator both use AADL objects. The optional
``pipeline.generate_python`` composes them. The Python generator can also consume
``model.aadl.json`` without loading RoboChart, textX, or the frontend.
