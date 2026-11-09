Code generation
===============

RoboTransform uses AADL as the intermediate representation for code generation:

.. code-block:: text

   RoboChart (.rct) -> in-memory AADL model -> Python source
                            |
                            +-------------> AADL text

Step 1: RoboChart to AADL
-------------------------

The converter starts with a root RoboChart (``.rct``) file. It parses that file,
loads referenced packages from sibling files, and normalizes the resulting
RoboChart model. The model is then lowered to typed ``AADLPackage`` objects.

The main structural mappings are:

- packages become AADL packages;
- modules become systems;
- controllers become processes;
- state machines become threads with Behavior Annex state machines;
- events become event or event-data ports;
- operations become subprogram-access features; and
- component references and RoboChart connections become AADL subcomponents
  and connections.

``generate_aadl_model(model)`` returns the in-memory representation used by later
generators. ``generate_aadl_bundle(model)`` renders ``.aadl`` files and includes
the serialized model and traceability sidecars.

See the :doc:`conversion pipeline </reference/pipeline>`, the complete
:doc:`RoboChart-to-AADL mapping rules </reference/mapping>`, and the explanation of
:doc:`nested state-machine lowering </reference/states>` for more detail.

Step 2: AADL to Python code
---------------------------

``generate_python_from_aadl(aadl_packages)`` consumes the in-memory AADL model.
It generates native ``rpclpy.node.Node`` subclasses, named knowledge classes,
model data classes, ``config.json``, ``main.py``, and ``requirements.txt``.
Architecture connections become concrete registrations in ``register_callbacks``;
RPIO owns event delivery, object serialization, knowledge storage, and lifecycle.
Control flow is compiled into callbacks, without a separate execution runtime.

Operations normally delegate to callbacks supplied through the generated
class's ``operations`` mapping. To generate editable methods instead, enable
function placeholders:

.. code-block:: python

   from robotransform.codegen.api import PythonCodegenOptions, generate_python_from_aadl

   files = generate_python_from_aadl(
       aadl_packages,
       PythonCodegenOptions(operation_placeholders=True),
   )

Each editable method contains a marked ``<robotransform:operation ...>`` region
and initially raises ``NotImplementedError``. Replace the statement inside that
region with the application implementation.

See :doc:`design and transformation coverage </reference/design>` for the generated class
structure and current semantic limitations, and :doc:`examples </guides/examples>` for
complete API usage.

Running both steps
------------------

``generate_python(model)`` composes the two stages without writing and reparsing
AADL text:

.. code-block:: python

   from pathlib import Path

   from robotransform.codegen.api import PythonCodegenOptions
   from robotransform.pipeline import generate_python

   files = generate_python(
       Path("model.rct"),
       options=PythonCodegenOptions(operation_placeholders=True),
   )

The returned ``dict[str, str]`` maps each output filename to its generated source.
The caller chooses where to write those files. RoboTransform currently does not
parse standalone AADL text back into its internal model, so an external ``.aadl``
file cannot be passed directly to ``generate_python_from_aadl``.
