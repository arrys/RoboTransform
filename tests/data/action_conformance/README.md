# Actions/Statements comparison harness

From the repository root:

```console
python -m tests.export_actions --output tests/data/action_conformance
python -I tests/data/action_conformance/run_cases.py
python -I tests/data/action_conformance/run_cases.py --plain-only
python -m pytest tests/test_action_conformance.py
```

Copy the exported directory to replay it with Python 3.14+ without installing
RoboTransform or textX. Replay trusted bundles only: the Python column is code.

The 21 cases cover assignment, one-based indexed updates, sequence ordering,
conditional branches, skip, sends, receives, operations, waits, clock resets,
and deadlines. Navigation examples include completion notifications, conditional
processed-data output, model-score updates, and get_directions / directions /
spinConfig. JSON payload fixtures supplement the full navigation integration test.

Statements are parsed in a minimal RoboChart transition, translated to structural
AADL actions, and compiled to ordinary `def execute(_ctx):` Python functions.
The `python` column contains the entire function; identical files are exported
under `actions/<id>.py`. Functions use native branches and sequential statements,
with explicit deadline checks. They do not construct or dispatch `ActionSpec`
objects. Call `execute(machine)` with a production ThreadStateMachine context.

Leaf effects share the deployment generator's expression and target compilation
and use its runtime helpers for ports, operations, indexing and virtual time.
Compiled expression/setter lambdas may remain inside the function. This is
executable Python source, not bytecode or a dependency-free implementation.
Tests compare each function's effects against both independent expectations and
the existing ActionSpec deployment path. The regular module generator still uses
ActionSpec metadata; this export does not claim to be literal RPIO output.

## Additional plain-Python variant

`python_plain` contains an additional `execute(state, operations=None)` function,
also saved under `actions_plain/<id>.py`. The original `python` column and
`actions/` files remain available. Plain functions import nothing and use no
RoboTransform runtime, generated helper module, or ActionSpec. Queue manipulation,
one-based index checks, branching, clock advancement and deadline checks appear
directly in the generated function.

Pass ordinary data and optional operation callbacks:

```python
state = {
    'variables': {'outputData': [1, 2], 'dataToSend': True},
    'ports': {'processedData': []},
    'time': 0.0,
    'resets': {},
}
execute(state, operations={})
assert state['ports']['processedData'] == [[1, 2]]
assert state['variables']['dataToSend'] is False
```

Functions mutate state and raise exceptions normally. Waits advance virtual time;
they do not sleep. The test fixture supplies recording operation callbacks and
captures exceptions to produce `python_plain_output`. Default replay checks both
variants against `python_output` and verifies the plain baseline as well.
`--plain-only` works with the `runtime/` directory removed.

This additional compiler supports the catalogue's expressions plus basic
arithmetic, comparisons, lazy boolean/conditional expressions, collection
literals, field access and explicit multi-index selections. It deliberately
rejects unsupported forms such as quantifiers and expression-level function
calls; it is not a replacement for the full production expression runtime.
The plain results are checked against independent expected effects and the
existing runtime variant, including empty receives, invalid indices and deadlines.

Rows contain `id`, `robochart`, executable `python`, `inputs`, and `python_output`.
Inputs declare variables, initial FIFO event queues, and bound operation names.
Outputs record final variables, remaining queues, ordered operation calls, time,
clock-reset timestamps, and an optional error. Operation fixtures record calls.
Errors retain effects performed before failure, including elapsed time before a
deadline violation. JSON and CSV both include runtime errors; translation failures
abort export.

Independent expected effects live in `tests/action_cases.py`. Add a case there,
run pytest, and regenerate to extend coverage. Replay compares exported results
and exits nonzero on mismatch. Exported observations are not a semantic oracle or
proof of RoboChart equivalence. Coverage is not exhaustive over grammar, inputs,
scheduling, or concurrency.
