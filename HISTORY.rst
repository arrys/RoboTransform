=======
History
=======

0.1.8 (2026-12-08)
------------------

* Export typed operation calls in the Behavior Annex, including the
  ``calculate(5)`` example.
* Export event dispatch and value checks as separate transitions when needed.
* Declare input payload variables and initialize simple variables in the
  Behavior Annex.

0.1.7 (2026-12-08)
------------------

* Rewrite the guides and reference in plain language.
* Link the README to the published documentation and quickstart.
* Remove the old benchmark tool, its CI job, and archived materials.

0.1.6 (2026-12-07)
------------------

* Export executable Execute and Knowledge Behaviour Annexes in AADL bundles.
* Generate Python directly from exported textual AADL bundles.
* Schedule simple-state during actions through rpclpy and use its public API
  to publish generated messages.

0.1.5 (2026-12-01)
------------------

* Support nonblocking ``wait(...)`` in fully generated state-machine actions
  and model-defined operations.
* Translate clock resets, ``since(clock)``, and ``sinceEntry(state)`` into
  monotonic clock readings and scheduled guard checks.
* Test both RoboChart and saved AADL timing paths against real rpclpy and Redis.
  Require the full live suite on ``main`` and ``dev`` with zero skipped tests.

0.1.4 (2026-12-01)
------------------

* Add ``--fully-generated`` to compile supported model-defined operations into
  Python and report unresolved operations during generation.
* Validate generated Python bundles, launcher bindings, and connected AADL
  port directions and payload types.
* Generate navigation callbacks for scan processing, planning, and plan
  verification. Preserve payload bindings on RoboChart triggers and actions
  on initial transitions.
* Require live rpclpy and Redis smoke tests for both connected-controller
  generation paths and for navigation acceptance and rejection with replanning.
* Document navigation generation and how to reproduce the live smoke tests.

0.1.3 (2026-11-26)
------------------

* Rename the RoboChart parser and converter package to ``robotransform.robochart``.
* Reject broken RoboChart transition references and invalid state references
  in saved AADL models.
* Use absolute imports throughout the source and tests.
* Simplify the guides and link to the navigation and laptop refurbishing case studies.

0.1.2 (2026-10-01)
------------------
* Split the expression compiler and the runtime into their own packages.
* Replace the Jinja runtime template with a copyable ``robotransform.runtime`` package.
* Later replace that standalone runtime with generated rpclpy nodes. The Python
  generator reads the saved AADL model, and the generated nodes use rpclpy for
  events and shared data.
* Remove the old RPIO helpers. Use ``frontend.parser.Store`` to load model
  files, ``frontend.convert.generate_aadl_bundle`` to generate AADL files, and
  ``output.write_generated_files`` to write them.
* Import generators from ``frontend.convert``, ``codegen.api``, or ``pipeline``.
* Preserve ``not`` in negated RoboChart conditions, which was silently dropped.
* De-duplicate imports by file identity so case-insensitive filesystems do not
  yield duplicate packages.

0.1.1 (2026-02-06)
------------------
* Split up generation stages.

0.1.0 (2026-01-26)
------------------
* Release more integrated mapping.
* Include guards.
* Perform level checking.
* Improve docs.

0.0.7 (2025-12-18)
------------------
* Update test cases.

0.0.6 (2025-12-09)
------------------
* Improve template transitions.
* Expand documentation.
* Include examples.

0.0.5 (2025-12-04)
------------------
* Fix incorrect data types.
* Fix missing modes and transitions.

0.0.4 (2025-11-28)
------------------
* Opt for variables instead of variable lists.
* Simplify types in the templates.

0.0.3 (2025-11-24)
------------------
* Export stores and dumps.

0.0.2 (2025-11-18)
------------------
* Improve template generation.

0.0.1 (2025-11-15)
------------------
* Initial version missing some parser features.

0.0.0 (yyyy-mm-dd)
------------------
* No history yet.
