Examples
========

Generate these examples from the maintained test models rather than keeping
copies of generated Python and runtime code in the documentation.

Simple Controller
-----------------

.. literalinclude:: ../../tests/fixtures/models/artificial/04_state_machine_basics.rct
   :language: text
   :caption: A controller with ports, a variable, and guarded transitions

Run each transformation independently:

.. code-block:: console

   rt to-aadl tests/fixtures/models/artificial/04_state_machine_basics.rct --output generated/aadl
   rt to-python generated/aadl/model.aadl.json --output generated/python

Install the generated ``requirements.txt``, configure Redis in ``config.json``,
and run ``main.py``. Node modules live under ``nodes/``. Stage two can run after the original model files
have been removed; this is checked by ``tests/project/test_pipeline.py``.

Navigation
----------

The multi-file example at ``tests/fixtures/models/navigation/Navigation.rct`` exercises
controllers, imported interfaces, messages, nested states, and operation calls:

.. code-block:: console

   rt to-aadl tests/fixtures/models/navigation/Navigation.rct --output generated/navigation-aadl
   rt to-python generated/navigation-aadl/model.aadl.json --operation-placeholders --output generated/navigation-python

Provide implementations inside the generated operation regions and use the same
command to regenerate. Region bodies are preserved by component and operation
name. The readable ``.aadl`` projection and trace sidecars can be inspected beside
the executable ``model.aadl.json`` intermediate model.

The library equivalents are described in :doc:`/reference/pipeline`.
