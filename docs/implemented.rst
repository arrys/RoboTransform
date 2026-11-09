Implementation Summary
======================

The maintained Python target generates native rpclpy nodes. The earlier custom
execution runtime and alternative Python generators have been removed.

Transformation stages
---------------------

- ``robotransform.robochart_to_aadl.generate_aadl_bundle`` emits AADL text, a
  portable ``model.aadl.json`` model, and source traces.
- ``robotransform.aadl_to_python.generate_python_from_aadl`` generates Python
  from that portable model without loading the RoboChart parser.
- ``robotransform.pipeline.generate_python`` composes both stages.
- The CLI exposes ``rt to-aadl`` and ``rt to-python``.
- Import loading supports missing-import reports and strict validation.
- Sequence, product, vector, and matrix metadata is retained in record fields,
  variables, event payloads, and operation parameters across the JSON boundary.
  The textual AADL representation still needs collection classifier improvements.

Generated applications
----------------------

- Nodes use ``rpclpy.node.Node``, registered callbacks, ``publish_event``, and
  the standard client lifecycle.
- State status and exchanged data use named knowledge objects through
  ``read_knowledge`` and ``write_knowledge``.
- Connections are resolved during generation into event and knowledge bindings.
- Supported transitions, guards, assignments, branches, operations, and entry
  and exit actions compile into Python callback bodies.
- Receive actions suspend and resume through callbacks with the client's
  latest-value semantics.
- Operation placeholders have editable regions preserved during regeneration.
- Expression compilation includes inclusive ascending ranges and one-based
  sequence and matrix indexing. Descending ranges produce an empty set.

Current limits
--------------

Waits, clocks, deadlines, and ``during`` actions are rejected by the Python
backend because the client has no scheduling API for them. AADL metadata for a
construct does not imply executable Python support. Generated applications need
rpclpy and Redis; they do not ship a separate RoboChart execution engine.

The regression suite covers conversion, portable model round trips, expression
and statement conformance, generated callbacks, and integration with the real
rpclpy client and Redis when those dependencies are configured.
