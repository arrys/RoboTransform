# RoboTransform

Library to perform model-to-model transformations in the context of RoboSAPIENS.

For installation steps follow [the documentation](https://robotransform-0f96de.pages.rys.one/).
We also provide [the reasoning behind certain decisions](-/jobs/artifacts/main/download?job=typst).

## RoboChart to AADL mapping

RoboTransform emits a layered AADL translation of RoboChart models. Packages
become AADL packages, modules become systems, controllers become processes,
state machines become threads with Behavior Annex state machines, and
events/connections become AADL ports/connections.

The target architecture is documented in [docs/mapping.rst](docs/mapping.rst).
It describes the intended layered mapping: architecture first, communication
second, and state-machine behaviour through the AADL Behavior Annex where the
semantics can be preserved.

Open topics:

- Richer AADL Behavior Annex rendering for complex actions and expressions.
- AADL Contract Annex support for generated assumptions and guarantees.
- Code generation from the resulting AADL model.
