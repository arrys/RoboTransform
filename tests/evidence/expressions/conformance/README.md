# Production expression comparison suite

The JSON regression export contains **110 expressions and 576 input/output rows**.
The CSV handoff contains **548 successfully evaluated rows**; its 28 error rows
are omitted. Regeneration applies this filter automatically. Python
code comes from `compile_expression`, the same compiler used for generated guards
and actions. Outputs use the actual deployment helpers. Independent expected
results are maintained in `tests/expressions/test_conformance.py`; no historical
export is needed to run the tests.

## Generate and replay

From the repository root, with the project’s development environment active:

```console
python -m tests.expressions.export --output output/expression-conformance
python -I output/expression-conformance/run_cases.py
```

Copy the entire exported directory to another machine and run `run_cases.py`
there. It requires only Python 3.14+ and the supplied files, with no RoboTransform,
textX, or source model installation. `python -I run_cases.py` also works. The
`expression_helpers.py` is copied from the generator’s expression helpers.

Each JSON/CSV row contains `id`, `feature`, `robochart`, `python`, `inputs`, and
`python_output`. There are no reviewer-status fields. The Python column is a
lambda accepting an environment dictionary. `expression_fixtures.py` defines
the data bindings and output encoding; it contains no alternative implementation
of quantifiers, indexing, ranges, or matrix operations.

`{"value": ...}` is an execution result. `{"error": "IndexError"}` records an
execution failure. Every catalogue expression translates; export fails immediately
if translation fails instead of recording a compile rejection as an expected result.

Typed quantifiers, comprehensions, and definite descriptions retain their declared
types, predicates, and bodies. The 65 rows without explicit membership
bounds use `inputs.domains` as an explicit test interpretation of their types.
Their `_bounded` counterparts use membership in `inputs.domain` instead. A finite
test interpretation of `int` does not establish a result over all integers.
Without a bound or domain provider, evaluation raises `DomainEvaluationError`;
translation still succeeds. Boolean domains are provided by the runtime.

All 576 rows are executable: 548 produce values and 28 intentionally produce
runtime errors, including division/modulo by zero, invalid indexing/casts,
rejected lambda arguments, and non-unique/missing definite descriptions.
Matching an expected error passes JSON replay; it is not a usable expression value
and is excluded from the CSV. A successful value still requires independent
RoboChart semantic review, including the supplied test-domain interpretation.

## Reviewer workflow

1. Match results using `id`; keep independent review results in a separate file.
2. Declare the data fixtures below, apply `inputs`, and evaluate `robochart`.
3. If `inputs.apply` is present, apply those arguments to the resulting lambda.
4. Compare the result or failure with `python_output`, using the same explicit
   test domains where `inputs.domains` is supplied.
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

Execution uses one-based sequence indices and includes both endpoints in an
ascending set range. A descending range gives an empty set. Quantifiers use
explicit membership bounds or supplied type domains. The
public expression translator and callable compiler share the same lowering.
Raw AST/source contracts in `expressions/syntax.py` are tested as compiler
internals; they are not a separate supported evaluator.

```console
python -m coverage run --rcfile=tests/expressions/coverage.ini -m pytest tests/expressions
python -m coverage report --rcfile=tests/expressions/coverage.ini
```

The recorded 100% statement and branch coverage was for
`expressions/syntax.py`, including internal AST and error-path tests. It does not
claim full coverage of the compiler, runtime, all input values, compositions,
or verified equivalence with RoboChart. Bounded quantifier outputs are also
checked against explicit independent expected results. Semantic review remains
an external task.

The original grammar rule inventory and remaining semantic gaps are documented
in [the expression audit](../../../../docs/verification/expressions.rst). Grammar examples live in
`tests/expressions/test_grammar.py`; they supplement this exported catalogue.
