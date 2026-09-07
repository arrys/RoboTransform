# Production expression comparison suite

The active export contains **110 expressions and 576 input/output rows**. Python
code comes from `compile_expression`, the same compiler used for generated guards
and actions. Outputs use the actual deployment helpers. The old 93-expression,
507-row catalogue is preserved unchanged under `historical/`; it is a frozen
syntax-translation baseline, not the current execution profile.

## Generate and replay

From the repository root:

```console
python -m tests.export_expressions --output tests/data/expression_conformance
python tests/data/expression_conformance/run_cases.py
```

Copy the entire exported directory to another machine and run `run_cases.py`
there. It requires only Python 3.14+ and the supplied files, with no RoboTransform,
textX, or source model installation. `python -I run_cases.py` also works. The
`runtime/` files are copied directly from the production runtime package.

Each JSON/CSV row contains `id`, `feature`, `robochart`, `python`, `inputs`, and
`python_output`. There are no reviewer-status fields. The Python column is a
lambda accepting an environment dictionary. `expression_fixtures.py` defines
the data bindings and output encoding; it contains no alternative implementation
of quantifiers, indexing, ranges, or matrix operations.

`{"value": ...}` is an execution result. `{"error": "IndexError"}` records an
execution failure. A null Python column and an output with `"phase": "compile"`
mean the production compiler rejected the expression. These rows cannot be
replayed without the compiler; the standalone runner reports them separately.
The 65 unbounded-quantifier rows are retained for visibility. Their 65 `_bounded`
counterparts declare membership in the finite `domain` input explicitly, rather
than assuming a finite meaning for the type `int`.

## Reviewer workflow

1. Match results using `id`; keep independent review results in a separate file.
2. Declare the data fixtures below, apply `inputs`, and evaluate `robochart`.
3. If `inputs.apply` is present, apply those arguments to the resulting lambda.
4. Compare the result or failure with `python_output`. Compile rejections are
   unsupported cases, not claims about the result of evaluating RoboChart.
5. Agree a numeric tolerance for real values. The replay script compares its
   deterministic Python results exactly; cross-language comparisons should not
   infer integer/real types from JSON numbers alone.

Default fixtures in `expression_fixtures.py`:

- `items = [0, 1, 2]`, `matrix = [[1, 2], [3, 4]]`, and `grid = {(0, 1): 9}`.
  Multi-indexing is nested collection access; the tuple-key dictionary case
  therefore raises `KeyError` under the production profile.
- `obj.value = 4`, `obj.child.value = 5`; `R` constructs records from named fields.
- `pkg::Type` denotes integer, `pkg::value = 7`, `Color::red = "red"`,
  `result = 3`, `to = 4`, and `from = 5`. Qualified bindings use `__` in Python.
- `answer()` returns 42; `add(a, b)` returns their sum.
- The clock fixtures return 7.5 for `since(timer)` and 3.0 for
  `sinceEntry(pkg::state)`. These are supplied readings, not clock simulations.

Sets, tuples, records, intervals, and type values have tagged JSON encodings.
Sequences and matrices use JSON arrays. Set items are sorted by their JSON
encoding for reproducibility, not by a RoboChart ordering relation.

## Coverage and semantics

Execution uses one-based sequence indices, inclusive ascending or descending
set ranges, and quantification over explicit finite membership bounds. The
public expression translator and callable compiler share the same lowering.
Raw AST/source contracts in `expressions/syntax.py` are tested as compiler
internals; they are not a separate supported evaluator.

```console
python -m coverage run --rcfile=tests/expression.coveragerc -m pytest tests/test_expressions.py tests/test_actions.py tests/test_expression_conformance.py
python -m coverage report --rcfile=tests/expression.coveragerc
```

The 100% statement/branch coverage claim is specifically for
`expressions/syntax.py`, including internal AST and error-path tests. It does not
claim full coverage of the compiler, runtime, all input values, compositions,
or verified equivalence with RoboChart. Bounded quantifier outputs are also
checked against the independent historical results. Semantic review remains
an external task.
