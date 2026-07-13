# Artificial RoboChart Fixture Progression

These fixtures are intentionally small and ordered by increasing complexity.
They are meant to showcase supported parser and conversion features without the
domain-specific noise of the Turtlebot and screw datasets.

- `01_minimal_package.rct`: package parsing baseline.
- `02_records_and_collections.rct`: records, primitive fields, sequences,
  products, vectors, and matrices.
- `03_interfaces_functions.rct`: interfaces, typed/untyped events, operation
  signatures, and function contracts.
- `04_state_machine_basics.rct`: state-machine variables, triggers,
  conditions, and assignments.
- `05_controller_connections.rct`: controller-owned state machines and
  controller-level connections.
- `06_module_platform.rct`: module composition, inline controller, robotic
  platform, asynchronous connections, and typed ports.
- `07_nested_states_timing.rct`: nested states, nested initial states, entry and
  exit actions, clock resets, deadlines, and timing guards.
- `08_integrated_architecture.rct`: a compact end-to-end architecture combining
  records, interfaces, module composition, controller connections, typed events,
  and record-valued communication.
