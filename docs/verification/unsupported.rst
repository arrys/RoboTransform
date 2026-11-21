Audit of unsupported expression cases
=====================================

Investigated on 2026-10-26 against RoboTool 1.2.2026062401 and the pinned
generator/runner ``c3d54db07f06a077ba234e9b2159e11dec245269``.

All **76** ``unsupported_case`` rows are expression cases, covering 16 distinct source
strings. The four open-ended interval forms account for 64 rows. There are no
unsupported statement cases in the combined report.

Root causes and repairs
-----------------------

.. list-table::
   :header-rows: 1

   * - Cases
     - Count
     - What is wrong
     - Appropriate action
   * - ``range_*_*_True/*``: ``[a, ]``, ``[a, )``, ``(a, ]``, ``(a, )``
     - 64
     - RoboChart's ``RangeAndParExp`` requires an expression after the comma.
       Python's unbounded interval descriptor is an extension.
     - Keep as extension/parser tests, or add new bounded-interval cases with
       explicit upper bounds. Do not silently invent an upper bound.
   * - ``tuple_empty/000``, ``tuple_single/000``
     - 2
     - Xtext can parse the surface form, but the Ecore ``TupleExp.values``
       reference has ``lowerBound=2``. Direct RoboTool validation rejects both
       cardinalities.
     - Use tuples of at least two values in semantic conformance tests; retain
       these as invalid-model tests.
   * - ``record_empty/000``: ``R(| |)``
     - 1
     - ``RecordExp`` requires at least one field definition; Ecore also
       declares ``definitions.lowerBound=1``. The record type is also absent
       from the original fixture.
     - Declare a record with fields and initialize them. An empty Python record
       is not a RoboChart value.
   * - ``special_real/000``: ``real``
     - 1
     - The test evaluates a Python type object. RoboChart's primitive type name
       is not a standalone value expression.
     - Keep as a translator API extension test, not a native semantic witness;
       test ``a is real`` separately if type tests are intended.
   * - ``since_entry/000``: ``sinceEntry(pkg::state)``
     - 1
     - ``state`` is a reserved word, the named state does not exist in the
       generated model, and an elapsed-time context must be supplied.
     - Use a declared state with a valid name and explicit timing metadata. A
       ``Ready``/three-tick probe passed.
   * - ``boolean_case/000``: ``TRUE``
     - 1
     - RoboChart's Boolean terminal is lowercase ``true`` or ``false``. The log
       treats ``TRUE`` as an unresolved named expression.
     - Use ``true`` for a Boolean literal. A declared constant named ``TRUE``
       would have different semantics from the translator's case-insensitive
       literal handling. Lowercase probe passed.
   * - ``qualified/000``: ``pkg::value``
     - 1
     - RoboChart reads this as an enumeration literal and cannot find
       enumeration ``pkg`` or literal ``value``. The Python fixture instead
       expects an integer constant, ``7``.
     - Use a declared enumeration with an enum observation, or an ordinary
       integer variable/constant if that was intended. This is not proof that
       every ``pkg::value`` expression is illegal.
   * - ``qualified_attribute/000``: ``obj.child::value``
     - 1
     - A field selection takes a member after ``.``, not a package-style ``::``
       chain. The original model also lacks the necessary nested record
       context.
     - ``obj.child.value`` with declared nested records passed.
   * - ``postfix_chain/000``: ``R(| x = <1, 2> |).x[1]``
     - 1
     - RoboChart places optional indexing before field selection in the
       expression grammar, so a bare index cannot follow ``.x``. The original
       context also lacks ``R``.
     - ``(R(| x = <1, 2> |).x)[1]`` with ``R`` declared passed.
   * - ``matrix_index/000``, ``transpose/000``
     - 2
     - ``matrix`` is a type-constructor keyword, so it cannot be used as this
       unescaped value identifier.
     - Rename the operand to ``m`` and declare its matrix type/value. Indexing
       then passed. Transpose reached FDR but exposed an oracle defect,
       detailed below.
   * - ``qualified_type/000``: ``a is pkg::Type``
     - 1
     - The log reports an unresolved ``TypeDecl``, not a syntax rejection.
       There is no declaration of ``pkg::Type``, and the Python fixture treats
       it as an alias of the type of integer ``1``. RoboChart has no primitive
       type-synonym declaration that supplies that interpretation.
     - Provide an actual named type and a value of that type, or use
       ``a is int`` for this integer fixture. The latter control passed; it
       does not establish qualified-type support.

Counts sum to 76. Original sources, recorded outputs and combined verdicts were not
rewritten during this audit. Corrected probes are separate diagnostic cases, not
retroactive passes for the original malformed/context-incomplete inputs.

Fresh checks
------------

Seven corrected diagnostic cases were generated and checked with FDR, including
wider-bounds rechecks. The unedited `tool-generated
report <https://git.rys.app/phd/robosapiens/robotransform/-/blob/6832ec621ca70908daf73749aaefa56c21feb345/tests/data/unsupported_case_audit/verification-results.md>`__
records **six passes and one mismatch**:

- ``true``: pass.
- ``m[2,1]`` with a typed matrix input: pass.
- ``(R(| x = <1,2> |).x)[1]`` with a declared record: pass.
- ``obj.child.value`` with declared nested records: pass.
- ``a is int`` with integer input: pass.
- ``sinceEntry(Ready)`` with three explicit ticks: pass.
- ``transpose(m)`` with an asymmetric matrix: mismatch, attributable to the generated
  oracle implementation below.

Two additional manual model probes embedded empty/singleton tuple comparisons inside
Boolean-valued observations, bypassing the generator's upfront tuple filter. RoboTool
rejected them directly with ``0 values must have at least 2 values`` and
``1 values must have at least 2 values``. Their models and logs are in `additional
evidence <https://git.rys.app/phd/robosapiens/robotransform/-/tree/6832ec621ca70908daf73749aaefa56c21feb345/tests/data/unsupported_case_audit/additional-evidence/>`__.
This verifies the semantic cardinality restriction despite the permissive optional
tuple-list grammar.

Newly exposed RoboTool transpose defect
---------------------------------------

For input ``[[1,2],[3,4]]``, this repository's Python evaluator returns
``[[1,3],[2,4]]`` for ``transpose(m)``. FDR's counterexample emits the unchanged matrix
``(1,2).(3,4)``. RoboTool generated this definition:

.. code-block:: text

   matrix_int_2_2_transpose((a11, a12).(a21, a22)) =
       (a11, a12).(a21, a22)

This is the identity function, not a transpose. The emitted action calls this function,
so the mismatch is explained by the oracle code. The runner's raw ``translator_defect``
attribution is therefore misleading for this probe. The tool report is retained
unchanged; this audit supplies the root-cause evidence. See :download:`generated
CSP <../../tests/evidence/expressions/unsupported/additional-evidence/robochart-instantiations.csp>`
and the :download:`FDR
counterexample <../../tests/evidence/expressions/unsupported/additional-evidence/transpose-counterexample.json>`.
The same file explicitly labels its matrix inverse implementation as not implemented;
that is an adjacent finding, not an inverse verification claim.

Implications for the suite
--------------------------

Most cases are testing permissive Python-side syntax or incomplete synthetic fixtures
rather than legal, well-contextualized RoboChart expressions. They should remain visible
as compatibility or negative-validation tests, separated from positive native semantic
witnesses. The corrected variants above can be added as positive witnesses with their
own IDs and context. The transpose variant must first be classified as an oracle
limitation rather than counted as a proven Python translator defect.

The report wording is also too broad in several places: tuple arity is a metamodel
validation rule, while ``pkg::value`` and ``a is pkg::Type`` can be syntactically
meaningful with appropriate declarations. An unresolved reference inside an expression
is not, on its own, proof that the source form is invalid in every context. This audit
does not alter the original runner classifications.

Grammar evidence is local: ``docs/reference/language/robochart.xtext`` (``BOOLEAN``,
``Selection``, ``ArrayExp``, ``RecordExp``, ``Atomic``, ``RangeAndParExp``) and
``docs/reference/language/robochart.ecore`` (``TupleExp``, ``RecordExp``).
See the :download:`saved audit results
<../../tests/evidence/expressions/unsupported/verification-results.csv>`
and the :download:`saved transpose log
<../../tests/evidence/expressions/unsupported/verification-logs/0006_expression_audit_transpose_renamed.log>`.
