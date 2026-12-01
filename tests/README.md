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

The connected-controller tests check the parts and signal path in readable
AADL and saved JSON. They execute the Python generated from RoboChart and
from saved AADL with the in-process client double. Each run must match the
expected state changes, event order, and integer payload.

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

The required GitLab merge request job `test-connected-controller-redis` runs
both connected-controller generation paths and the navigation accept and
reject-then-replan paths against real rpclpy and Redis. With Redis running
locally, reproduce the job's tests from a POSIX shell with:

```console
ROBOTRANSFORM_SMOKE_REDIS_HOST=127.0.0.1 uv run --locked --group dev --with rpclpy==1.0.4 pytest -q \
  tests/codegen/test_behavior.py::test_connected_controller_redis_smoke \
  'tests/codegen/test_navigation.py::test_navigation_scan_to_spin[redis-accept]' \
  'tests/codegen/test_navigation.py::test_navigation_scan_to_spin[redis-reject-then-replan]'
```

The required `test-full-suite-redis` job runs on `main`, `dev`, and merge
requests. It includes all test markers and fails if any test is skipped.
Run the same suite against a local Redis service from a POSIX shell with:

```console
ROBOTRANSFORM_SMOKE_REDIS_HOST=127.0.0.1 uv run --locked --group dev --with rpclpy==1.0.4 python -m tests.run_live_suite
```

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
