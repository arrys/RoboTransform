# Expanded statement oracle campaign

The recorded campaign added 50 translator-backed statement observations to the 28 upstream
statement cases, for 78 cases across the two suites. The new catalogue is
`tests/statements/oracle_cases.py`. It covers negative/equal/ascending ranges,
membership endpoints, missing-else and nested conditionals, Boolean updates,
dependent and grouped assignments, skip, indexed writes, sequence replacement,
record field updates, conditional events and event order across ports.

Unlike upstream illustrative Python snippets, every new `python` column is
compiled by this repository's real model parser and production action compiler.
`python_output` records the observed effects of the generated code. The adapter supplies
record-shaped fixture values and records output events in order; it does not
implement assignment, indexing, expression or branch semantics. Independent
expected states and traces are checked separately by pytest.

## Results (2026-10-25, WSL)

Tools: RoboTool 1.2.2026062401, FDR 4.2.7 and testsuite-generator/runner commit
`c3d54db07f06a077ba234e9b2159e11dec245269`. All 50 models generated without
failures. The retained [CSV](verification-results.csv) and [logs](verification-logs/)
record the completed run.

| Result | New cases |
| --- | ---: |
| FDR confirmed the observation at both prepared and wider bounds | 45 |
| FDR confirmed at prepared bounds; wider recheck timed out | 3 |
| No FDR verdict because of a generated CSP domain error | 2 |
| FDR refuted an actual translator observation | 0 |

The runner labels the three timeout rows `pass,verified`, but their reason
explicitly says `bounds not rechecked`. They must not be counted as successful
wider-bounds checks. They are `indexed_write/c1`, `c2` and `c3`; each wider run
exceeded the runner's 90-second limit. Their prepared-bounds checks passed.

`sequence_replace/append` and `sequence_replace/guarded_append` both end with
`fdr_no_result`: FDR evaluates generated sequence-update channels with values
outside their declared finite domains. The guarded case produces the same
class of error even though its source checks the length before appending.
Neither error is a counterexample to the Python result. Both observations
remain in the suite and neither is claimed as oracle-verified. Resolving them
needs further work on the RoboTool/CSP context rather than adjusting the
recorded Python result.

The previously checked upstream suite has 28 passing checks, including five
deliberate mismatches, all unchanged under wider bounds. Across both campaigns,
73 cases have completed wider-bounds checks, three have only a prepared-bounds
verdict and two have no oracle verdict. This is finite fixture evidence, not a
proof of all statement behavior or termination. Timing, native iteration and
arbitrary operation bodies are not covered by the expanded oracle campaign.

The Python regression suite passes all 777 tests. The new witnesses exposed
a full-model parser bug: `{a to b}` was rejected in statements because the
literal-set alternative consumed the first expression before the range
alternative was tried. The textX grammar now tries a range first, and the
new statement cases exercise that path end to end.

## Export fresh observations

From the repository root, with its Python environment active:

```sh
python -m tests.statements.export_oracle --output output/statement-oracle
python -m pytest -q tests/statements/test_oracle.py
```

To run the external checks, install the RoboTool and FDR versions listed
above. Put `testsuite-generator` and `testsuite-runner` on your `PATH`. Set
`ROBOTOOL_DIR` to the RoboTool folder and `FDR_EXECUTABLE` to FDR’s
`refines` executable. Then run:

```sh
testsuite-generator output/statement-oracle output/statement-check --statements
testsuite-runner verify output/statement-check --robotool-home "$ROBOTOOL_DIR" --fdr-refines "$FDR_EXECUTABLE" --jobs 3
```

The recorded run had two domain errors. For a new run, check the CSV reasons
and status to tell completed checks from timeouts. The exporter records what
the translator produced. The tests check expected states separately.
