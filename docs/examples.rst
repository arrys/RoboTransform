Examples
########

The examples below are intentionally small enough to inspect by hand while still
covering the main translation paths. Each example shows the RoboChart input, the
generated AADL, and the Python emitted from that AADL model.

Simple Controller
=================

This example is a single timed-state-machine style controller. It has two event
ports, one local variable, an initial state, and two triggered transitions with
assignments.

.. literalinclude:: static/examples/simple_controller.rct
   :language: text
   :caption: simple_controller.rct

The first translation step produces the supporting message package and the
logical AADL package:

.. literalinclude:: static/examples/simple_controller_messages.aadl
   :language: text
   :caption: simple_controller_messages.aadl

.. literalinclude:: static/examples/simple_controller_logical.aadl
   :language: text
   :caption: simple_controller_logical.aadl

The second translation step emits Python classes from the AADL model:

.. literalinclude:: static/examples/simple_controller.py
   :language: python
   :caption: simple_controller.py

Turtlebot-Inspired Adaptation
=============================

This example compresses the Turtlebot adaptation pattern into one package. It
models a monitor, analyser, planner, executor, and knowledge component connected
through a top-level controller.

.. literalinclude:: static/examples/turtlebot_adaptation.rct
   :language: text
   :caption: turtlebot_adaptation.rct

The first translation step preserves the architecture as AADL component types,
implementations, ports, subcomponents, connections, and Behavior Annex state
machines:

.. literalinclude:: static/examples/turtlebot_adaptation_messages.aadl
   :language: text
   :caption: turtlebot_adaptation_messages.aadl

.. literalinclude:: static/examples/turtlebot_adaptation_logical.aadl
   :language: text
   :caption: turtlebot_adaptation_logical.aadl

The second translation step emits Python classes for the AADL data types,
threads, and process shell:

.. literalinclude:: static/examples/turtlebot_adaptation.py
   :language: python
   :caption: turtlebot_adaptation.py

Generated Runtime
=================

The generated Python modules share a small runtime support module:

.. literalinclude:: static/examples/runtime.py
   :language: python
   :caption: runtime.py

Regenerating Outputs
====================

Use the same APIs for both examples:

.. code-block:: python

   from pathlib import Path

   from robotransform.codegen import generate_python_from_aadl
   from robotransform.convert import generate_aadl, generate_aadl_model
   from robotransform.utils import parse_robochart

   package = parse_robochart(Path("docs/static/examples/simple_controller.rct"))
   messages_aadl, logical_aadl = generate_aadl(package)
   aadl_model = generate_aadl_model(package)
   python_files = generate_python_from_aadl(aadl_model)

For multi-file examples, use ``Store``:

.. code-block:: python

   from pathlib import Path

   from robotransform.codegen import generate_python_from_aadl
   from robotransform.convert import generate_aadl, generate_aadl_model
   from robotransform.utils import Store

   store = Store([Path("docs/static/examples/turtlebot_adaptation.rct")])
   messages_aadl, logical_aadl = generate_aadl(store)
   aadl_model = generate_aadl_model(store)
   python_files = generate_python_from_aadl(aadl_model)
