Expression and statement verification report
============================================

These checks compare examples of generated Python with rules for
RoboChart. An expression gives a value, such as a number. A statement
does something, such as changing a number. Each check uses a small
example with specific inputs.

Follow-up: the :doc:`unsupported-case audit </verification/unsupported>` explains all 76
unsupported expressions, verifies six repaired diagnostic forms, and exposes a RoboTool
transpose defect. These new probes are separate from the 626 cases summarized below; the
original tool verdicts have not been silently changed.

This campaign was consolidated on 2026-10-26 for repository commit
``0e468e5``. It is a historical record, not a fresh run of the current generator.

**626 oracle cases: 452 matched their expected verdict at both prepared and wider
bounds; three passed only the prepared-bounds check; 171 have no oracle verdict because
of unsupported source forms, oracle limitations or CSP errors.** No translator observation in this campaign was refuted by a completed check. Five of the successful statement cases
are deliberately wrong observations: success means FDR rejected them as expected.

Combined results
----------------

.. list-table::
   :header-rows: 1

   * - Outcome
     - Expressions
     - Statements
     - Total
   * - Expected verdict confirmed at both bounds
     - 379
     - 73
     - 452
   * - Confirmed at prepared bounds; wider check timed out
     - 0
     - 3
     - 3
   * - Unsupported source syntax or validation
     - 76
     - 0
     - 76
   * - RoboTool or oracle representation limitation
     - 93
     - 0
     - 93
   * - CSP domain error; no oracle verdict
     - 0
     - 2
     - 2
   * - Refuted current translator observation
     - 0
     - 0
     - 0
   * - **Total cases**
     - **548**
     - **78**
     - **626**

This table distinguishes successful wider-bounds checks from the runner's
``pass,verified`` label, which also includes the three wider-check timeouts. The
machine-readable :download:`combined results
<../../tests/evidence/combined/results.csv>` retain each case's raw status, category,
evidence source, reason and log link.

Evidence and freshness
----------------------

This is a consolidated report, not a new full 626-case rerun.

.. list-table::
   :header-rows: 1

   * - Evidence
     - Cases
     - Provenance
   * - Unchanged expression observations
     - 542
     - Published RoboTool/FDR results, pinned upstream commit below
   * - Corrected descending expression ranges
     - 6
     - Fresh local WSL recheck on 2026-10-26; all passed at both bounds
   * - Upstream statement cases
     - 28
     - Local WSL check on 2026-10-25; all matched expected verdict at both
       bounds
   * - Expanded translator-backed statement cases
     - 50
     - Local WSL campaign on 2026-10-25; 45 both-bounds passes, 3 prepared-only
       passes, 2 domain errors

The published expression baseline is from `robochart-python-testsuite
<https://github.com/twright/robochart-python-testsuite/blob/f1da437d33bbfc5833c8120a1a9057dacedec07f/testsuite-project/verification-results.md>`__
at ``f1da437d33bbfc5833c8120a1a9057dacedec07f``. Comparing all 548 expression IDs showed
identical source and inputs; only the six corrected range outputs differ. The current
exported Python expression bundle was also replayed locally: **576 rows matched, zero
compile-rejected rows**. This replay checks consistency with recorded Python outputs; it
is not an additional independent RoboTool verdict. The 28 extra JSON rows outside the
548-row oracle CSV are not counted as oracle cases.

The latest full Python regression run passed **777 tests**. New-file lint checks passed.
These are separate checks and are not added to the 626 oracle case count. The retained
statement results have not been rerun for this consolidation.

Expressions
-----------

**379 confirmed at both bounds; 76 unsupported source cases; 93 oracle limits.** The six
former translator defects are now resolved and independently rechecked:
``set_range/004``, ``/008``, ``/009``, ``/012``, ``/013``, ``/014``. Each descending
range now evaluates to the empty set. See the :download:`fresh range results
<../../tests/evidence/combined/range-results.csv>` and `logs
<https://git.rys.app/phd/robosapiens/robotransform/-/tree/6832ec621ca70908daf73749aaefa56c21feb345/tests/data/verification_report/range-logs/>`__.

The 76 unsupported source cases comprise 69 unsupported-syntax cases and seven RoboChart
validation errors. The 93 oracle limitations comprise 72 CSP-generator exceptions, ten
FDR cases with no result attributed by the upstream campaign to RoboTool limitations,
and eleven representation limits. They are retained as unverified, not counted as
translator successes or failures.

Statements
----------

**78 cases: 73 confirmed at both bounds, three prepared-only passes and two cases
without a verdict.** This combines the 28 original cases with 50 new cases whose outputs
were actually produced by this repository's translator. The expanded tests cover ranges
in statements, membership boundaries, conditionals, Boolean updates, assignment order,
skip, indexed writes, sequence replacement, record-field updates and output-event order.
They exposed and now guard against the full-model parser rejecting ``{a to b}`` in
statements.

.. list-table::
   :header-rows: 1

   * - Incomplete check
     - Evidence and limitation
   * - ``indexed_write/c1``, ``/c2``, ``/c3``
     - FDR confirmed each initial result; each wider-bounds recheck exceeded 90
       seconds.
   * - ``sequence_replace/append``
     - Generated CSP sequence-update channel receives a value outside its
       finite domain; no refinement verdict.
   * - ``sequence_replace/guarded_append``
     - Same class of CSP domain error even with a source length guard; no
       refinement verdict.

These two CSP errors are not counterexamples to the Python results. They remain visible
rather than being excluded or relabeled as verified. See the `expanded campaign report
<https://git.rys.app/phd/robosapiens/robotransform/-/blob/6832ec621ca70908daf73749aaefa56c21feb345/tests/data/statement_oracle/README.md>`__
and its `case logs
<https://git.rys.app/phd/robosapiens/robotransform/-/tree/6832ec621ca70908daf73749aaefa56c21feb345/tests/data/statement_oracle/verification-logs/>`__.
The original local statement logs are `retained here
<https://git.rys.app/phd/robosapiens/robotransform/-/tree/6832ec621ca70908daf73749aaefa56c21feb345/tests/data/verification_report/upstream-statement-logs/>`__.

Scope and reproduction
----------------------

Tools: RoboTool **1.2.2026062401**, FDR **4.2.7**, generator/runner commit
``c3d54db07f06a077ba234e9b2159e11dec245269``. All local oracle work used WSL.

Successful checks apply to the supplied inputs, finite domains and fixture context. The
statement specification permits termination or deadlock after observation, so this does
not establish termination or correctness of whole systems. Helper equations are supplied
fixture semantics. Timing, arbitrary operation bodies and general loops are not
established by these statement campaigns. The original upstream statement examples
include five intentional mismatches; the new 50 cases record actual translator
executions with separate independent Python expectations.

To run fresh checks, install RoboTool and FDR where you plan to run them.
Put ``testsuite-generator`` and ``testsuite-runner`` on your ``PATH``.
Use the tool versions listed above to match the recorded runs. Set
``ROBOTOOL_DIR`` to your RoboTool folder and ``FDR_EXECUTABLE`` to the
path to FDR’s ``refines`` executable.

From the repository root, run the expanded statement checks using the
saved observations:

.. code-block:: sh

   testsuite-generator tests/evidence/statements/oracle output/statement-check --statements
   testsuite-runner verify output/statement-check --robotool-home "$ROBOTOOL_DIR" --fdr-refines "$FDR_EXECUTABLE" --jobs 3

The recorded run had two CSP errors. To check the corrected expression
subset using the saved observations:

.. code-block:: sh

   testsuite-generator tests/evidence/expressions/conformance/cases.csv output/corrected-range-check set_range/004 set_range/008 set_range/009 set_range/012 set_range/013 set_range/014
   testsuite-runner verify output/corrected-range-check --robotool-home "$ROBOTOOL_DIR" --fdr-refines "$FDR_EXECUTABLE" --jobs 3
