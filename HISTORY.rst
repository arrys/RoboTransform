=======
History
=======

0.1.2 (2026-10-01)
------------------
* Split the expression compiler and the runtime into their own packages.
* Replace the Jinja runtime template with a copyable ``robotransform.runtime`` package.
* Drop the top-level re-exports; import from ``pipeline``, ``robochart_to_aadl``,
  ``aadl_to_python``, ``expressions``, ``runtime_codegen`` and ``utils`` instead.
  ``MapleKStore``, ``generate_logical_aadl``, ``generate_messages_aadl`` and
  ``write_output`` are no longer provided.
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
