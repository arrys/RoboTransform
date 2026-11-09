# Recorded verification evidence

These are frozen observations from earlier campaigns, not the current test
implementation. Expression conformance tests also use the recorded expression
outputs as a regression baseline.

| Directory | Evidence |
| --- | --- |
| `combined/` | Combined expression/statement results and range checks |
| `expressions/conformance/` | Expression export snapshot and earlier comparisons |
| `expressions/unsupported/` | Probes, generated CSP, results, and counterexample |
| `statements/actions/` | Action snapshot from the retired backends |
| `statements/oracle/` | Expanded statement campaign and FDR logs |
| `statements/review.md` | Review of the statement witnesses |
| `models/navigation/` | Original RoboTool project resources, generated CSP, and C++ reference files |

Snapshots retain their original contents, including old paths, commands, and
copied runtimes. Those describe the original campaign and are not current
instructions. Current commands are in [`../README.md`](../README.md).

The refactor moved the bundles without changing their contents. They are
excluded from source linting and kept apart from active helpers and inputs.
