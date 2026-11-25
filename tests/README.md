# Tests

Run the default test suite from the repository root:

```console
uv run --locked --group dev pytest tests
```

The default command leaves out tests marked `long`. To include them, run:

```console
uv run --locked --group dev pytest tests -m "long or not long"
```

The live rpclpy tests skip when `ROBOTRANSFORM_RPCLPY_PATH` is unset.
To run them, configure the client and start Redis as described below.

Each group keeps related cases, helpers, and exporters together.

| Group | Contents |
| --- | --- |
| `robochart/` | RoboChart parsing, enums, and AADL conversion |
| `expressions/` | Syntax, grammar audit, helpers, cases, and export/replay tools |
| `statements/` | Lowering, native observations, upstream cases, and oracle exports |
| `codegen/` | rpclpy behavior, imports, launcher, shared AADL models, and client support |
| `project/` | CLI, complete pipeline, and development-tool checks |
| `fixtures/` | Input models and upstream statement inputs used by current tests |
| `evidence/` | Frozen comparison bundles, oracle results, logs, and historical observations |

The connected-controller test checks that the AADL still has the same
parts, signal path, and state changes as the RoboChart example. It checks
both the readable AADL and the saved JSON model.

`paths.py` defines repository, model, fixture, and evidence paths. Shared code
belongs in the group's helpers rather than a test module. The codegen
`run_python` fixture checks generated imports in an isolated process. Temporary
test output uses pytest's `tmp_path`.

## Run a group

```console
uv run --locked --group dev pytest tests/robochart
uv run --locked --group dev pytest tests/codegen
uv run --locked --group dev coverage run --rcfile=tests/expressions/coverage.ini -m pytest tests/expressions
uv run --locked --group dev coverage report --rcfile=tests/expressions/coverage.ini
```

The real-client check in `codegen/test_backend.py` requires a local rpclpy
checkout and Redis. Set `ROBOTRANSFORM_RPCLPY_PATH` to its import paths (separated
by the platform path separator). If Redis uses a port other than `6379`, set
`ROBOTRANSFORM_REDIS_PORT` to that port.

## Export observations

```console
uv run --locked --group dev python -m tests.expressions.export --output output/expressions
uv run --locked --group dev python -m tests.statements.export --output output/statements
uv run --locked --group dev python -m tests.statements.export_oracle --output output/statement-oracle
```

Expression exports include a replay script and mathematical helpers, so they
can be replayed without this repository. Exported filenames and CSV formats
remain unchanged. Statement observations execute generated rpclpy nodes.
Write new observations to a separate output directory; do not overwrite evidence.
