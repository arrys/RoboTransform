Two-Stage Architecture Plan
===========================


Status
------


This plan is complete. RoboTransform uses this two-stage pipeline:

1. Convert RoboChart to AADL.
2. Generate Python code from AADL.

AADL should be the canonical intermediate representation. RoboChart parsing,
normalization, and semantic approximation belong in stage 1. Python generation
must consume AADL model objects, not RoboChart objects.

The remaining work extends validation and runtime fidelity. It does not change
the two-stage architecture.

1. Define The AADL Boundary
---------------------------


- Treat ``AADLPackage`` objects as the in-memory IR between stages.
- Keep AADL text rendering for files, docs, and external tooling.
- Ensure the AADL model contains enough information for code generation:
  systems, processes, threads, ports, connections, Behavior Annex variables,
  states, transitions, actions, and subprogram access.

2. Stage 1: RoboChart To AADL
-----------------------------


- Keep ``generate_aadl(...)``, ``generate_logical_aadl(...)``, and
  ``generate_messages_aadl(...)`` for text output.
- Add a public in-memory API that returns AADL packages.
- Keep this stage responsible for:

  - RoboChart parsing.
  - Type resolution.
  - RoboChart-to-AADL structural mapping.
  - Behavior Annex generation.
  - Timing and semantic approximation comments where exact translation is not
    possible.

3. Make The AADL Model Codegen-Ready
------------------------------------


- Keep expanding ``src/robotransform/aadl.py`` as a real intermediate model, not
  only a renderer.
- Model:
  - Packages.
  - Component types.
  - Component implementations.
  - Ports.
  - Connections.
  - Behavior Annex variables.
  - Behavior Annex states.
  - Behavior Annex transitions.
  - Behavior Annex actions.
  - Subprogram access.

4. Stage 2: AADL To Python
--------------------------


- Add Python code generation in a separate module.
- Input: ``AADLPackage`` or ``list[AADLPackage]``.
- Output: generated Python source strings, keyed by target filename.
- Generate:

  - Python classes from AADL systems, processes, and threads.
  - Runtime state-machine structures from Behavior Annex states and
    transitions.
  - Port fields from AADL event and event-data ports.
  - Data classes from AADL data components.
  - Operation stubs from AADL subprogram access.

5. Define A Small Python Runtime Contract
-----------------------------------------


Introduce lightweight runtime primitives before generating complex code:

- ``EventPort``
- ``EventDataPort``
- ``ThreadStateMachine``
- ``Process``
- ``System``

Generated Python should target this runtime instead of embedding all logic
inline.

6. Mapping To Python
--------------------


- AADL ``system`` -> Python system class.
- AADL ``process`` -> Python process/controller class.
- AADL ``thread`` + Behavior Annex -> Python state-machine class.
- Behavior Annex state -> string or enum state constant.
- Behavior Annex transition -> transition rule.
- AADL event port -> runtime event port field.
- AADL event data port -> typed runtime event port field.
- AADL data -> Python dataclass.
- AADL subprogram access -> Python method or stub.

7. Public API
-------------


- ``generate_aadl_model(robochart_input) -> list[AADLPackage]``
- ``generate_aadl(robochart_input) -> tuple[str, str]``
- ``generate_python_from_aadl(aadl_input) -> dict[str, str]``

Only add a convenience wrapper after both stages are stable:

- ``generate_python(robochart_input)``, implemented as RoboChart -> AADL ->
  Python.

8. Tests
--------


- Stage 1 tests should assert RoboChart produces the expected AADL architecture
  and Behavior Annex.
- Stage 2 tests should construct small ``AADLPackage`` objects directly and
  assert generated Python.
- End-to-end tests should cover RoboChart fixture -> AADL model -> Python code.
- Keep these separate so Python codegen failures do not obscure RoboChart
  mapping failures.

9. Migration Order
------------------


- ``[x]`` Expose the in-memory AADL generation API.
- ``[x]`` Stabilize the AADL model for code generation.
- ``[x]`` Add Python runtime primitives.
- ``[x]`` Implement AADL-to-Python generation for data, ports, and simple Behavior
  Annex state machines.
- ``[x]`` Extend action and expression generation incrementally.

10. Remaining Extensions
------------------------


- Validate generated AADL with OSATE or Ocarina.
- Improve dispatch and scheduling fidelity in the Python runtime.
- Add structured code-generation diagnostics.
- Add runtime support when a new RoboChart action or expression form appears.
