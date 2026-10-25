# Statement generator review

The subsequent [expanded campaign](statement_oracle/README.md) adds 50 cases
whose observations come from executing this translator, with independent
Python regression expectations and retained local oracle results.

Reviewed on 2026-10-25 using:

- robochart-python-testsuite commit `f1da437d33bbfc5833c8120a1a9057dacedec07f`
- robochart-testsuite-generator commit `c3d54db07f06a077ba234e9b2159e11dec245269`

`statement_cases.csv` is an unchanged snapshot of the upstream input (28 cases).
Its Python text includes deliberate faulty translations and is documentation;
the generator checks the recorded observations, not executable translator output.

Generation was run locally:

```text
cargo run --release --manifest-path .tmp-testsuite-generator/Cargo.toml --bin testsuite-generator -- .tmp-python-testsuite/data .tmp-statement-project --statements
Generated 28 models and recorded 0 generation failures
```

To reproduce with the retained fixtures, put `statement_cases.csv` and the
expression export's `cases.csv` in a directory and run:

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

The installed tools and generated project are retained under `.tools/`.
Run `bash .tools/check-statements.sh` in WSL to reproduce the checks.
The generated report, CSV and per-case logs are in
`.tools/statement-check/verification-results.md`, `verification-results.csv`
and `verification-logs/`, respectively. These results verify the supplied
observations against RoboTool semantics; the oracle does not itself execute
this repository's Python translator.

`test_upstream_statements.py` replays 17 scalar/sequence cases through this
repository's parser, production compiler and runtime. Three are deliberately
wrong observations and must disagree with the translator's result. The other
11 cases require record, event/driver or helper context and are covered by
the fresh oracle checks of their supplied observations, rather than local
replay through this repository's translator.
The replay adapter supplies the generator's explicit fixed-iteration fixture;
it does not claim native loop translation support. The existing action
conformance tests separately exercise events and timing.
