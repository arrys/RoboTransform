# RoboTransform

RoboTransform generates Python from RoboChart through two independently runnable
transformations: **RoboChart -> AADL model -> rpclpy nodes**.

The original language definitions are
[`docs/static/models/robochart.xtext`](docs/static/models/robochart.xtext) and
[`robochart.ecore`](docs/static/models/robochart.ecore). The Python/textX adaptation
is [`src/robotransform/robochart.tx`](src/robotransform/robochart.tx).

## Run the two stages

```console
rt to-aadl models/Navigation.rct --output generated/aadl
rt to-python generated/aadl/model.aadl.json --output generated/python
```

Stage one loads sibling RoboChart imports and produces:

- `model.aadl.json`: the versioned, lossless AADL intermediate model consumed by
  stage two, including architecture, message classifiers, type shapes, nested
  actions, clocks, deadlines, and traceability.
- `<Package>.aadl` and `messages.aadl`: readable AADL projections for architecture
  tools. These projections do not carry all executable behavior extensions.
- `<Package>.trace.json`: source locations and state hierarchy mappings.

Stage two needs only `model.aadl.json`. It does not load `.rct` files, textX, or the
RoboChart grammar. **It is not a parser for arbitrary `.aadl` text.** Keeping the
lossless intermediate model avoids reconstructing executable behavior from AADL
comments. The JSON schema is validated before generation; unknown versions,
types, and fields are rejected.

Python generation targets **rpclpy only**. Output contains native `Node` subclasses
under `nodes/`, named knowledge classes, data modules, `config.json`, `main.py`,
`requirements.txt`, and pure expression helpers. Install the generated requirements,
configure Redis, and launch `main.py`. There is no standalone backend or execution
runtime. RoboTransform is needed for generation, not for running the output.

Use `--strict-imports` with `to-aadl` to reject missing imports. Both commands
require an explicit output directory.

## Python API

See [the rpclpy generation guide](docs/rpclpy_backend.md) for dependencies,
launching, event routing, knowledge storage, and execution semantics. The old
`--backend` selector and `runtime_module` option have been removed.

```python
from pathlib import Path
from robotransform.robochart_to_aadl import generate_aadl_bundle
from robotransform.aadl_to_python import generate_python_from_aadl
from robotransform.output import write_generated_files

write_generated_files("generated/aadl", generate_aadl_bundle(Path("models/Navigation.rct")))
# This can run later, in another process, without the RoboChart source.
write_generated_files(
    "generated/python",
    generate_python_from_aadl(Path("generated/aadl/model.aadl.json")),
)
```

For an in-memory workflow, `generate_aadl_model` returns AADL packages accepted by
`generate_python_from_aadl`. `dumps_aadl`, `loads_aadl`, and `load_aadl` provide the
interchange API. `pipeline.generate_python` composes both stages for Python callers.
The legacy `convert` and `codegen` modules, tuple-output APIs, `MapleKStore`,
`write_output`, and positional CLI have been removed. Use `Store` for multiple
input files and `write_generated_files` for named output bundles.

## Operation implementations

```console
rt to-python generated/aadl/model.aadl.json --operation-placeholders --output generated/python
```

Fill the named `<robotransform:operation ...>` regions. Regeneration through the
CLI or `write_generated_files` preserves their bodies, scoped by component and
operation name. Removing or corrupting a region is reported before writing files.
Without placeholders, operations can be provided through constructor callbacks.

The AADL intermediate-model boundary, separate message/component generation, and
preserved custom-code regions follow the workflow in the RPIO reference under
`docs/rpio`. RoboTransform does not import or vendor that reference package, its
transport clients, or deployment dependencies.

## Expression checks

```python
from robotransform.expressions import compile_expression, evaluate_expression

compile_expression("if ready then 1 else 2 end")
# "lambda _env: 1 if _env['ready'] else 2"
evaluate_expression("if ready then 1 else 2 end", {"ready": True})
# 1
```

`expressions/syntax.py` owns expression parsing and Python AST translation;
`expressions/compiler.py` compiles expressions to Python callables, and
`expressions/runtime.py` evaluates them for testing and interactive checks. Shared
mathematical and collection helpers live in `expressions/helpers.py`. Generated
node callbacks contain compiled expressions and actions, with no deployed parser
or AST interpreter. Timed constructs are rejected because the inspected rpclpy
client has no timer API.

Expression evaluation, lowering, and deployment use one-based sequence indices,
inclusive ascending set ranges (descending bounds produce the empty set), and quantification
with explicit finite membership bounds. The raw syntax AST is a compiler internal.
The [expression suite](tests/data/expression_conformance/README.md) exports 576 rows
for 110 expressions through the production compiler, including 65 explicitly
rejected unbounded cases. The exporter supplies a replay script and the shared
expression helpers. The previous 507-row comparison is archived under `historical/`.
Independent RoboChart semantic comparison remains necessary.

The removed standalone and plain-action generators have no production entry points
or runtime dependencies. Historical reports and captured comparison bundles remain
under `tests/data/` as evidence. Current statement observations execute generated
rpclpy nodes using the client test double; the live integration test uses real
rpclpy and Redis.

## Development

```console
python -m pytest
python -m coverage run --rcfile=tests/expression.coveragerc -m pytest tests/test_expressions.py tests/test_expression_conformance.py tests/test_expression_grammar.py
python -m coverage report --rcfile=tests/expression.coveragerc
```

Tests cover serialized model round trips, separate CLI stages, execution after
removing the source model, native rpclpy callbacks and knowledge exchange,
operation preservation, and the existing fixture models. Test discovery is limited to `tests`, excluding the RPIO
reference checkout.

See [the transformation documentation](docs/conversion.rst) for architecture and
scope. DOT generation has been removed.

The intermediate model uses schema version 3. Regenerate older models with
`rt to-aadl`. Guards store dispatch events and conditions explicitly; `ElseGuard`
represents a fallback transition. Actions are concrete nodes rather than wrappers
with a kind and an optional payload. Text and source are display metadata.

```python
from robotransform.aadl import Assignment, ConditionGuard, If, Sequence, Wait

guard = ConditionGuard(condition="ready or override", dispatch_events=["start"])
action = If("ready", then_actions=[Assignment("speed", "10")])
timed_actions = Sequence([Wait("1"), Assignment("speed", "0")], deadline="2")
```

Import APIs from their owning modules; the root `robotransform` package no longer
re-exports them. A sequence preserves action order and repeated actions, and its
deadline describes the total sequence duration in the intermediate model.
The rpclpy generator rejects timed actions because the client has no scheduling
API for executing them.
