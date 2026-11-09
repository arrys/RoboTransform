Future work
===========

The two-stage architecture is in place. Future work should improve the model, its
diagnostics, and the evidence for supported behavior.

Improve AADL output
-------------------

- Define faithful classifiers for bounded sequences, products, and arrays.
- Report unsupported unbounded cases clearly.
- Render more behavior as structured Behavior Annex where the mapping is sound.
- Validate generated AADL with OSATE or Ocarina.

Extend native generation
------------------------

- Add scheduling support when rpclpy provides the required APIs.
- Improve structured diagnostics for unsupported source constructs.
- Extend callback and expression compilation with matching regression cases.

Keep Python generation based on AADL objects. It should remain independent of RoboChart
parsing and should not add a replacement execution engine.

Strengthen semantic evidence
----------------------------

Separate exact support, documented approximations, and rejected behavior. Add cases that
distinguish these outcomes, especially for timing, synchronization, refusal, and
collection semantics.

The :download:`completed architecture plan <../archive/architecture-plan.rst>` records
the earlier migration. Current behavior is described in :doc:`/development/status`.
