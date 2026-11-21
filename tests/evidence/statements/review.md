# Statement generator review

The subsequent [expanded campaign](oracle/README.md) adds 50 cases
whose observations come from executing this translator, with independent
Python regression expectations and retained local oracle results.

Reviewed on 2026-10-25 using:

- robochart-python-testsuite commit `f1da437d33bbfc5833c8120a1a9057dacedec07f`
- robochart-testsuite-generator commit `c3d54db07f06a077ba234e9b2159e11dec245269`

[The upstream fixture](../../fixtures/statements/upstream.csv) contains all
28 upstream cases.
Its Python text includes deliberate faulty translations and is documentation;
the generator checks the recorded observations, not executable translator output.

The recorded run generated 28 models with zero generation failures.

To run a fresh check, install [the verification tools described in the
results page](../../../docs/verification/results.rst). Copy the upstream
fixture to `INPUT_DIR/statement_cases.csv` and the expression export to
`INPUT_DIR/cases.csv`. Choose a folder for `OUTPUT_DIR` and use your
RoboTool folder and FDR `refines` executable in the command:

```text
testsuite-generator INPUT_DIR OUTPUT_DIR --statements
testsuite-runner verify OUTPUT_DIR --robotool-home ROBOTOOL_DIR --fdr-refines FDR_EXECUTABLE
```

Representative generated models were inspected: sequence/pass initializes x=2,
y=4, executes both assignments in order, then emits Obs(x,y). Its CSP check
expects output (3,7) using failures-divergences refinement. conditional/pass
preserves the original condition and branches before emitting the observation.
bounded_scan/three explicitly unrolls indices 1,2,3 and observes i,total,ranges;
this checks a fixed unrolling, not general loop semantics. The observation
specification allows SKIP or STOP afterwards, so it does not prove termination.

The upstream verification-results.csv records all 28 statement cases as pass,
including five deliberate mismatch controls. This was also verified locally
in WSL on 2026-10-25 using RoboTool 1.2.2026062401, FDR 4.2.7 and the
generator commit listed above. All 28 cases passed: 23 expected observations
were confirmed and five deliberately wrong observations were refuted. Every
verdict was unchanged in the wider-bounds recheck. There were no unsupported
cases, translator defects or harness failures in this run.

The [saved logs](../combined/upstream-statement-logs/) record the
checks of the supplied observations against RoboTool semantics. The oracle
does not execute this repository’s Python translator.

`tests/statements/test_upstream.py` replays 17 scalar/sequence cases through this
repository's parser, production compiler and runtime. Three are deliberately
wrong observations and must disagree with the translator's result. The other
11 cases require record, event/driver or helper context and are covered by
the fresh oracle checks of their supplied observations, rather than local
replay through this repository's translator.
The replay adapter supplies the generator's explicit fixed-iteration fixture;
it does not claim native loop translation support. The existing action
conformance tests separately exercise events and timing.
