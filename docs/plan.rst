Development Plan
================

1. Fix product and sequence-like types
--------------------------------------


- Decide how bounded sequences map to AADL arrays.
- Document or reject unsupported unbounded sequence cases explicitly.

2. Expand executable Behavior Annex rendering
---------------------------------------------


- Convert supported communication actions, waits, clock resets, deadlines, and
  simple timing constraints into real AADL Behavior Annex where possible.
- Keep comments only for constructs that cannot be represented faithfully.
- Add diagnostics for behavior that is preserved as comments or skipped.

3. Improve generated Python from AADL
-------------------------------------


- Compile supported communication into native rpclpy event callbacks and knowledge
  access. Reject timing constructs until the client provides scheduling support.
- Keep Python generation based on AADL model objects, not direct RoboChart
  concepts.

4. Address CSP/tock-CSP semantic gaps
-------------------------------------


- Define which RoboChart semantics can be preserved exactly, approximated, or
  rejected.
- Add explicit diagnostics for unsupported refusal, synchronization, and timing
  semantics.
- Extend tests with cases that distinguish exact support from documented
  approximations.
