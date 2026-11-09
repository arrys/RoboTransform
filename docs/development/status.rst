Current status
==============

RoboTransform generates native rpclpy nodes from a portable AADL model. The frontend and
Python generator can run separately or through the composed pipeline.

Supported workflow
------------------

- ``rt to-aadl`` writes AADL text, ``model.aadl.json``, and source traces.
- ``rt to-python`` reads the JSON model and writes the Python application.
- The Python APIs support the same stages. See :doc:`/reference/pipeline`.
- Import loading reports missing files and supports strict validation.
- Structured collection types survive the JSON boundary. Their readable AADL
  classifiers still need improvement.

Generated behavior
------------------

Nodes use native rpclpy callbacks, events, and named knowledge objects. Connections are
resolved during generation. Supported guards, transitions, assignments, branches,
operations, and entry and exit actions become callback bodies.

Receives suspend and resume through callbacks. They use the client's latest-value
storage, so they do not provide FIFO input queues. Editable operation regions are
preserved during regeneration.

Expression support includes one-based indexing and inclusive ascending set ranges.
Descending ranges produce an empty set. See :doc:`/reference/expressions` for the limits
of expression-only evaluation.

Limits
------

The Python generator rejects waits, clocks, deadlines, and ``during`` actions. The
client has no scheduling API for these constructs. Keeping timing metadata in AADL does
not make it executable in Python.

The full framework limits are in :doc:`/guides/rpclpy`. Future work is listed in
:doc:`/development/roadmap`. The reports under Verification describe recorded campaigns,
not a fresh proof of the current generator.
